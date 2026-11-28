"""Förbindelsen med lennart.cam: livebild, inställningar och kommandon.

Livebilden skickas bara när någon tittar, och bara en ström hur många som än tittar:
servern delar ut den. När inget rör sig framför kameran skickas en bild med några
sekunders mellanrum i lägre kvalitet, och full takt så fort något rör sig.

Pi:n håller ett anrop öppet mot /api/live/wait. Servern svarar så fort en
besökare öppnar livebilden, och då skickar Pi:n JPEG-bilder till
/api/live/frame tills servern säger att ingen tittar längre.

Samma väntande anrop ger också nya inställningar (t.ex. kamerans rotation) och
kommandon (t.ex. "flytta servot") direkt när de ändras i adminvyn.

Anslutningen till servern återanvänds mellan bilderna (keep-alive), så att
varje bild inte kostar en ny krypterad uppkoppling. Det sparar data över 4G.
"""

import http.client
import io
import json
import os
import threading
import time
from urllib.parse import urlparse

from PIL import Image

import settings_backup

ACTIVE_HOLD_S = 5.0   # så länge full takt behålls efter senaste rörelsen


class LiveSender:
    def __init__(self, get_frame, on_config, on_commands, is_moving=None) -> None:
        url = urlparse(os.environ.get("LENNART_SERVER_URL", ""))
        self.secure = url.scheme == "https"
        self.host = url.netloc
        self.token = os.environ.get("LENNART_DEVICE_TOKEN", "")
        self.get_frame = get_frame       # ger senaste kamerabilden (RGB, numpy) eller None
        self.on_config = on_config       # anropas med nya inställningar från adminvyn
        self.on_commands = on_commands   # anropas med kommandon från adminvyn
        self.is_moving = is_moving       # True när något rör sig framför kameran
        self._stats_sent = False         # har kopian av tittarsiffrorna skickats till servern?
        self.config_version = 0          # vilken version av inställningarna Pi:n har
        self._backup_sent = False        # har kopian av inställningarna skickats till servern?
        self.active = False              # True medan någon tittar
        self.fps = 2.0
        self._conn = None
        self._stop = threading.Event()

    @property
    def enabled(self) -> bool:
        return bool(self.host and self.token)

    def _connection(self, timeout: float) -> http.client.HTTPConnection:
        if self._conn is None:
            cls = http.client.HTTPSConnection if self.secure else http.client.HTTPConnection
            self._conn = cls(self.host, timeout=timeout)
        self._conn.timeout = timeout
        if self._conn.sock is not None:
            self._conn.sock.settimeout(timeout)
        return self._conn

    def _request(self, method: str, path: str, body: bytes | None, content_type: str, timeout: float) -> dict:
        headers = {"Authorization": f"Bearer {self.token}", "User-Agent": "lennart-pi"}
        if body is not None:
            headers["Content-Type"] = content_type
        try:
            conn = self._connection(timeout)
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            data = resp.read()
        except (OSError, http.client.HTTPException):
            if self._conn is not None:
                self._conn.close()
            self._conn = None
            raise
        if resp.status != 200:
            raise RuntimeError(f"servern svarade {resp.status}: {data[:120]!r}")
        return json.loads(data)

    def _handle(self, reply: dict) -> None:
        """Ta hand om inställningar och kommandon som kom med ett svar från servern."""
        if "config" in reply and reply.get("config_version") != self.config_version:
            self.config_version = reply.get("config_version", 0)
            self.on_config(reply["config"])
        if reply.get("commands"):
            self.on_commands(reply["commands"])
        # Spara en kopia av alla inställningar, och ge den till servern om den saknar egna.
        if isinstance(reply.get("backup"), dict) and not reply.get("needs_backup"):
            settings_backup.save(reply["backup"])
        if not reply.get("needs_backup"):
            self._backup_sent = False    # nästa gång servern saknar inställningar skickas kopian igen
        elif not self._backup_sent:
            self._send_backup()
        # Samma sak för tittarsiffrorna på startsidan.
        if isinstance(reply.get("stats"), dict) and not reply.get("needs_stats"):
            settings_backup.save_stats(reply["stats"])
            self._stats_sent = False
        elif reply.get("needs_stats") and not self._stats_sent:
            self._send_stats()

    def _send_stats(self) -> None:
        saved = settings_backup.load_stats()
        self._stats_sent = True          # ett försök per gång servern ber om dem
        if not saved:
            return
        try:
            answer = self._request("POST", "/api/device/stats", json.dumps(saved).encode(), "application/json", timeout=10)
            if answer.get("adopted"):
                print("Servern saknade tittarsiffror och fick stationens kopia", flush=True)
        except Exception as e:
            print(f"Kopian av tittarsiffrorna kunde inte skickas: {type(e).__name__}: {e}", flush=True)

    def _send_backup(self) -> None:
        saved = settings_backup.load()
        if not saved:
            return                       # ingen kopia än, till exempel innan något har ställts in
        try:
            answer = self._request("POST", "/api/device/settings", json.dumps(saved).encode(), "application/json", timeout=10)
            self._backup_sent = True
            if answer.get("adopted"):
                print("Servern saknade inställningar och fick stationens kopia", flush=True)
        except Exception as e:
            print(f"Kopian av inställningarna kunde inte skickas: {type(e).__name__}: {e}", flush=True)

    @staticmethod
    def encode(rgb, width: int, height: int, quality: int) -> bytes:
        img = Image.fromarray(rgb)
        if img.height > img.width and width > height:
            width, height = height, width  # bilden är vriden 90°, så livebilden blir stående
        if img.size != (width, height):
            img = img.resize((width, height), Image.BILINEAR)
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=quality)
        return buf.getvalue()

    def _moving(self) -> bool:
        try:
            return bool(self.is_moving()) if self.is_moving else True
        except Exception:
            return True

    def _stream(self, cfg: dict) -> None:
        """Skicka bilder tills servern säger att ingen tittar längre.

        Full takt och kvalitet när något rör sig (och några sekunder efteråt), annars en bild
        med idle_s sekunders mellanrum i idle_quality. En äldre server utan de värdena får alltid full takt.
        """
        self.active = True
        print(f"Livebild: någon tittar, skickar {cfg['width']}×{cfg['height']} i {cfg['fps']} bilder/s", flush=True)
        sent, active_until = 0, 0.0
        try:
            while not self._stop.is_set():
                started = time.monotonic()
                if self._moving() or "idle_s" not in cfg:
                    active_until = started + ACTIVE_HOLD_S
                active = sent == 0 or started < active_until
                self.fps = float(cfg["fps"]) if active else 1 / cfg["idle_s"]
                rgb = self.get_frame()
                if rgb is None:
                    time.sleep(0.5)  # kameran har inte levererat någon bild än
                    continue
                quality = cfg["quality"] if active else cfg.get("idle_quality", cfg["quality"])
                jpeg = self.encode(rgb, cfg["width"], cfg["height"], quality)
                reply = self._request("POST", "/api/live/frame", jpeg, "image/jpeg", timeout=10)
                self._handle(reply)
                sent += 1
                if not reply.get("continue"):
                    break
                cfg = reply  # admin kan ha ändrat upplösning eller bilder per sekund
                # Vänta till nästa bild. Utan rörelse kollas det ofta om något börjar röra sig,
                # så att full takt kommer direkt i stället för efter flera sekunder.
                next_at = started + 1 / self.fps
                while not self._stop.is_set() and time.monotonic() < next_at:
                    if not active and self._moving():
                        break
                    time.sleep(min(0.2, max(0.0, next_at - time.monotonic())))
        finally:
            self.active = False
            print(f"Livebild: ingen tittar längre ({sent} bilder skickade)", flush=True)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                reply = self._request("GET", f"/api/live/wait?v={self.config_version}", None, "", timeout=70)
                self._handle(reply)
                if reply.get("live"):
                    self._stream(reply)
            except Exception as e:
                print(f"Livebild: {type(e).__name__}: {e}", flush=True)
                self._stop.wait(10)  # vänta lite innan nästa försök, t.ex. om nätet är borta

    def start(self) -> None:
        if not self.enabled:
            print("Livebild avstängd: LENNART_SERVER_URL eller LENNART_DEVICE_TOKEN saknas i .env", flush=True)
            return
        threading.Thread(target=self._run, name="live", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
