"""Videoströmmen till lennart.cam: H.264 i korta HLS-bitar, hela tiden.

Hur det fungerar:
1. En tråd tar kamerans senaste bild (redan roterad) tio gånger i sekunden och skickar
   den som råa bildpunkter till ffmpeg. Bildtakten är fast, vilket HLS kräver.
2. ffmpeg kodar H.264 (libx264, Pi 5 har ingen hårdvarukodare) och delar videon i bitar
   på två sekunder i /dev/shm, som ligger i minnet och inte sliter på minneskortet.
3. En annan tråd laddar upp varje färdig bit till servern med HTTPS och enhetsnyckeln,
   samma väg som allt annat. Servern bygger spellistan och delar ut bitarna (server/hls.py).

Automatisk kvalitet: uppladdningstiden för varje bit mäts. Hinner uppladdningen inte med,
hinner kodningen inte med eller blir Pi:n för varm, sänks nivån ett steg direkt. När allt
gått lätt i en minut höjs den ett steg. Byte av nivå startar om ffmpeg, och servern märker
det i spellistan så att spelaren hänger med.

Mättest 2026-11-28 på Pi 5 (rörelseklipp, 10 bilder/s): 1280 × 720 tog ca 53 % av en kärna
och ca 1,6 Mbit/s, 640 × 360 ca 28 % och ca 0,4 Mbit/s.
"""

import csv
import http.client
import os
import shutil
import subprocess
import threading
import time
import uuid
from collections import deque
from pathlib import Path
from urllib.parse import urlparse

SEGMENT_S = 2
WORK_DIR = Path(os.environ.get("LENNART_HLS_DIR", "/dev/shm/lennart-hls"))
MAX_AGE_S = 20          # äldre bitar som inte hunnit upp kastas: det är en livebild
# Nivåerna för automatisk kvalitet, bäst först. maxrate är taket för bithastigheten i kbit/s.
LEVELS = (
    {"name": "720p", "width": 1280, "height": 720, "fps": 10, "maxrate": 2000},
    {"name": "540p", "width": 960, "height": 540, "fps": 10, "maxrate": 1200},
    {"name": "360p", "width": 640, "height": 360, "fps": 10, "maxrate": 600},
    {"name": "360p-5", "width": 640, "height": 360, "fps": 5, "maxrate": 300},
)
LEVEL_NAMES = tuple(level["name"] for level in LEVELS)
UP_AFTER_S = 60          # så länge allt måste gå lätt innan nivån höjs
HOT_C, COOL_C = 80.0, 75.0   # sänk vid så här varmt, höj inte förrän det är svalare


def cpu_temp_c() -> float | None:
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
    except (OSError, ValueError):
        return None


class HlsStreamer:
    def __init__(self, get_frame) -> None:
        url = urlparse(os.environ.get("LENNART_SERVER_URL", ""))
        self.secure = url.scheme == "https"
        self.host = url.netloc
        self.token = os.environ.get("LENNART_DEVICE_TOKEN", "")
        self.get_frame = get_frame
        self.ffmpeg = shutil.which("ffmpeg")
        self.config = {"stream_enabled": True, "stream_quality": "auto"}
        self.level = 0                      # index i LEVELS
        self.level_since = time.monotonic()
        self.error = ""
        self.lag_s = 0.0                    # hur långt efter kodningen ligger, i sekunder
        self.lag_strikes = 0                # så många bitar i rad som kodningen legat efter
        self.started = time.monotonic()
        self.last_change = ""               # varför nivån senast byttes, visas i adminvyn
        self.ratios: deque = deque(maxlen=15)   # uppladdningstid / bitens längd
        self.kbps = 0.0
        self.uploaded = 0
        self.dropped = 0
        self._runs: list[dict] = []         # körningar av ffmpeg vars bitar ska laddas upp
        self._lock = threading.Lock()
        self._restart = threading.Event()
        self._stop = threading.Event()
        self._conn = None

    @property
    def enabled(self) -> bool:
        return bool(self.host and self.token and self.ffmpeg)

    @property
    def wants_frames(self) -> bool:
        return self.enabled and bool(self.config["stream_enabled"])

    @property
    def ok(self) -> bool:
        return self.enabled and not self.error and self.uploaded > 0

    def configure(self, config: dict) -> None:
        changed = False
        for key in ("stream_enabled", "stream_quality"):
            if key in config and config[key] != self.config.get(key):
                self.config[key] = config[key]
                changed = True
        if not changed:
            return
        quality = self.config["stream_quality"]
        if quality in LEVEL_NAMES:
            self._set_level(LEVEL_NAMES.index(quality), "vald i adminvyn")
        else:
            self._restart.set()

    def info(self) -> str:
        if not self.ffmpeg:
            return "ffmpeg saknas på Pi:n. Kör: sudo apt install ffmpeg"
        if not self.config["stream_enabled"]:
            return "Avstängd i adminvyn"
        level = LEVELS[self.level]
        mode = "automatisk" if self.config["stream_quality"] not in LEVEL_NAMES else "fast"
        parts = [f"{level['width']} × {level['height']} i {level['fps']} bilder/s ({mode})"]
        if self.uploaded:
            parts.append(f"{self.kbps:.0f} kbit/s")
        if self.ratios:
            parts.append(f"uppladdning {sum(self.ratios) / len(self.ratios) * 100:.0f} % av realtid")
        if self.dropped:
            parts.append(f"{self.dropped} bitar kastade")
        if self.last_change:
            parts.append(f"senaste byte: {self.last_change}")
        if self.error:
            parts.append(f"Fel: {self.error}")
        return " · ".join(parts)

    # ---------- nivåer ----------

    def _set_level(self, index: int, why: str) -> None:
        index = max(0, min(len(LEVELS) - 1, index))
        if index == self.level:
            return
        print(f"Videoström: {LEVELS[self.level]['name']} → {LEVELS[index]['name']} ({why})", flush=True)
        self.level, self.level_since = index, time.monotonic()
        self.ratios.clear()
        self.lag_strikes = 0
        self.last_change = why
        self._restart.set()

    def _adapt(self, pending: int) -> None:
        """Automatisk kvalitet. Anropas efter varje lyckad uppladdning."""
        if self.config["stream_quality"] in LEVEL_NAMES:
            return
        if time.monotonic() - self.started < 30:
            return                          # starten: kön kan vara lång innan servern svarat
        temp = cpu_temp_c()
        avg = sum(list(self.ratios)[-5:]) / min(5, len(self.ratios)) if self.ratios else 0.0
        # Kodningen kan ligga efter en kort stund när igenkänningen räknar. Bara när det håller i sig sänks nivån.
        self.lag_strikes = self.lag_strikes + 1 if self.lag_s > 2 else 0
        if (pending >= 3 and avg > 0.5) or (len(self.ratios) >= 3 and avg > 0.8):
            self._set_level(self.level + 1, "uppladdningen hinner inte med")
        elif self.lag_strikes >= 3:
            self._set_level(self.level + 1, "kodningen hinner inte med")
        elif temp is not None and temp >= HOT_C:
            self._set_level(self.level + 1, f"för varm ({temp:.0f} °C)")
        elif (self.level > 0 and time.monotonic() - self.level_since >= UP_AFTER_S
              and len(self.ratios) == self.ratios.maxlen and max(self.ratios) < 0.35
              and pending <= 1 and self.lag_s < 0.5 and (temp is None or temp < COOL_C)):
            self._set_level(self.level - 1, "allt har gått lätt en minut")

    # ---------- kodning ----------

    def _encoder(self, width: int, height: int, level: dict) -> tuple[subprocess.Popen, dict]:
        run = uuid.uuid4().hex[:8]
        out_w, out_h = level["width"], level["height"]
        if height > width:                  # kameran vriden 90°: stående bild
            out_w, out_h = out_h, out_w
        fps, gop = level["fps"], level["fps"] * SEGMENT_S
        listing = WORK_DIR / f"{run}.csv"
        cmd = [self.ffmpeg, "-hide_banner", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", str(fps), "-i", "pipe:0",
               "-vf", f"scale={out_w}:{out_h},format=yuv420p" if (out_w, out_h) != (width, height) else "format=yuv420p",
               "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-crf", "28",
               "-maxrate", f"{level['maxrate']}k", "-bufsize", f"{level['maxrate'] * 2}k",
               "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0",
               "-f", "segment", "-segment_time", str(SEGMENT_S), "-segment_format", "mpegts",
               # Varje bit börjar med en markerad skarv, annars ser spelaren trasiga paket vid varje byte av bit.
               "-segment_format_options", "mpegts_flags=+initial_discontinuity",
               "-segment_list", str(listing), "-segment_list_type", "csv", "-reset_timestamps", "0",
               str(WORK_DIR / f"{run}_%05d.ts")]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        info = {"run": run, "csv": listing, "t0": None, "offset": 0, "level": level["name"],
                "done": False, "proc": proc}
        with self._lock:
            self._runs.append(info)
        return proc, info

    def _feed(self) -> None:
        """Skicka bilder till ffmpeg i fast takt. Startar om ffmpeg vid ny nivå eller ny bildstorlek."""
        while not self._stop.is_set():
            if not self.config["stream_enabled"]:
                self._stop.wait(2)
                continue
            frame = self.get_frame()
            if frame is None:
                self._stop.wait(0.5)        # kameran har inte levererat någon bild än
                continue
            height, width = frame.shape[:2]
            level = LEVELS[self.level]
            self._restart.clear()
            proc, info = self._encoder(width, height, level)
            fps = level["fps"]
            n, t0 = 0, time.time()
            info["t0"] = t0
            try:
                while not self._stop.is_set() and not self._restart.is_set() and self.config["stream_enabled"]:
                    frame = self.get_frame()
                    if frame is None or frame.shape[:2] != (height, width):
                        break               # kameran borta eller ny rotation: starta om
                    # Skriv en bild för varje bildruta som borde ha skickats. Ligger kodningen efter
                    # skickas samma bild flera gånger, så att videons tid följer klockan.
                    due = int((time.time() - t0) * fps) + 1
                    while n < due:
                        proc.stdin.write(frame.tobytes())
                        n += 1
                    self.lag_s = max(0.0, time.time() - t0 - n / fps)
                    if self.lag_s > 5:
                        break               # långt efter: börja om
                    self._stop.wait(max(0.0, t0 + n / fps - time.time()))
                if proc.poll() is not None:
                    raise BrokenPipeError
            except (BrokenPipeError, OSError):
                err = proc.stderr.read(500).decode("utf-8", "replace").strip() if proc.stderr else ""
                self.error = f"ffmpeg stannade: {err or 'okänt fel'}"[:150]
                print(f"Videoström: {self.error}", flush=True)
                self._stop.wait(5)
            finally:
                try:
                    proc.stdin.close()      # ffmpeg skriver klart sista biten
                except OSError:
                    pass
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                info["done"] = True

    # ---------- uppladdning ----------

    def _connection(self) -> http.client.HTTPConnection:
        if self._conn is None:
            cls = http.client.HTTPSConnection if self.secure else http.client.HTTPConnection
            self._conn = cls(self.host, timeout=15)
        return self._conn

    def _post(self, body: bytes, headers: dict) -> None:
        headers = {"Authorization": f"Bearer {self.token}", "User-Agent": "lennart-pi",
                   "Content-Type": "video/mp2t", **headers}
        try:
            conn = self._connection()
            conn.request("POST", "/api/hls/segment", body=body, headers=headers)
            resp = conn.getresponse()
            text = resp.read(300)
        except (OSError, http.client.HTTPException):
            if self._conn is not None:
                self._conn.close()
            self._conn = None
            raise
        if resp.status != 200:
            raise RuntimeError(f"servern svarade {resp.status}: {text[:120]!r}")

    def _pending(self) -> list[tuple[dict, str, float, float]]:
        """Färdiga bitar som inte laddats upp: (körning, filnamn, start, slut)."""
        found = []
        with self._lock:
            runs = list(self._runs)
        for info in runs:
            try:
                with open(info["csv"], newline="") as f:
                    f.seek(info["offset"])
                    for row in csv.reader(f):
                        if len(row) >= 3:
                            found.append((info, row[0], float(row[1]), float(row[2])))
                    info["offset"] = f.tell()
            except (OSError, ValueError):
                pass
            if info["done"] and info.get("listed"):
                with self._lock:          # körningen är slut och alla bitar har lästs
                    if info in self._runs:
                        self._runs.remove(info)
                info["csv"].unlink(missing_ok=True)
            elif info["done"]:
                info["listed"] = True     # läs en gång till efter att ffmpeg stängts
        return found

    def _upload_loop(self) -> None:
        queue: deque = deque()
        while not self._stop.is_set():
            queue.extend(self._pending())
            if not queue:
                self._stop.wait(0.3)
                continue
            info, name, start, end = queue[0]
            path = WORK_DIR / name
            wall_start = (info["t0"] or time.time()) + start
            if time.time() - (wall_start + (end - start)) > MAX_AGE_S:
                queue.popleft()           # för gammal för en livebild
                path.unlink(missing_ok=True)
                self.dropped += 1
                continue
            try:
                body = path.read_bytes()
            except OSError:
                queue.popleft()
                continue
            duration = max(0.1, end - start)
            began = time.monotonic()
            try:
                self._post(body, {"X-Run": info["run"], "X-Start": f"{wall_start:.3f}",
                                  "X-Duration": f"{duration:.3f}", "X-Level": info["level"]})
            except Exception as e:
                self.error = f"Uppladdningen misslyckades: {type(e).__name__}: {e}"[:150]
                self._stop.wait(2)
                continue
            took = time.monotonic() - began
            queue.popleft()
            path.unlink(missing_ok=True)
            self.error = ""
            self.uploaded += 1
            self.ratios.append(took / duration)
            self.kbps = self.kbps * 0.8 + (len(body) * 8 / 1000 / duration) * 0.2 if self.kbps else len(body) * 8 / 1000 / duration
            self._adapt(len(queue))

    def start(self) -> None:
        if not self.host or not self.token:
            print("Videoströmmen avstängd: LENNART_SERVER_URL eller LENNART_DEVICE_TOKEN saknas i .env", flush=True)
            return
        if not self.ffmpeg:
            print("Videoströmmen avstängd: ffmpeg saknas på Pi:n", flush=True)
            return
        shutil.rmtree(WORK_DIR, ignore_errors=True)
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        threading.Thread(target=self._feed, name="hls-kodning", daemon=True).start()
        threading.Thread(target=self._upload_loop, name="hls-uppladdning", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
