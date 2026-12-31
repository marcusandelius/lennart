"""Skickar en livstecken-rapport ("heartbeat") till webbdelen på lennart.cam.

Pi:n tar bara kontakt utåt, så det fungerar likadant på wifi och 4G.
Rapporten innehåller inga bilder, bara status. Enhetsnyckeln skickas så att
servern vet att rapporten kommer från just den här Pi:n.
"""

import json
import os
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

INTERVAL_S = 30


def cpu_temp_c() -> float | None:
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
    except (OSError, ValueError):
        return None


def uptime_s() -> float | None:
    try:
        return float(Path("/proc/uptime").read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def throttled() -> str | None:
    """Pi:ns strypningsstatus från vcgencmd, t.ex. "0x0" (aldrig strypt) eller "0x80008".

    Bitarna betyder bland annat: för låg spänning, sänkt klockfrekvens och
    temperaturgräns, både "just nu" och "har hänt sedan start".
    """
    try:
        out = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=3).stdout
        return out.strip().split("=", 1)[1] if "=" in out else None
    except (OSError, subprocess.SubprocessError):
        return None


def default_interface() -> str:
    """Vilket nätverkskort som används för internet, t.ex. wlan0 (wifi) eller ett 4G-modem."""
    try:
        for line in Path("/proc/net/route").read_text().splitlines()[1:]:
            fields = line.split()
            if len(fields) > 1 and fields[1] == "00000000":
                return fields[0]
    except OSError:
        pass
    return "okänd"


def read_version() -> str:
    path = Path(__file__).parent / "VERSION"
    try:
        return path.read_text().strip()[:7] or "okänd"
    except OSError:
        return "okänd"


class Heartbeat:
    def __init__(self, status_fn) -> None:
        self.url = os.environ.get("LENNART_SERVER_URL", "").rstrip("/")
        self.token = os.environ.get("LENNART_DEVICE_TOKEN", "")
        self.status_fn = status_fn          # funktion som ger kamera- och displaystatus
        self.version = read_version()
        self.last_ok: bool | None = None    # None = inte försökt än
        self._stop = threading.Event()

    @property
    def enabled(self) -> bool:
        return bool(self.url and self.token)

    def report(self) -> dict:
        data = {
            "host": socket.gethostname(),
            "version": self.version,
            "uptime_s": uptime_s(),
            "cpu_temp_c": cpu_temp_c(),
            "network": default_interface(),
            "throttled": throttled(),
            # Pi:ns klocka när rapporten skickas. Servern jämför med sin egen, och Kontrollrum visar
            # stationens klocka överst (2026-12-31): nyårsskärmen, besökens tider och klippen bygger på den.
            "clock": round(time.time(), 2),
        }
        data.update(self.status_fn())
        return {k: v for k, v in data.items() if v is not None}

    def post(self, path: str, data: dict) -> bool:
        """Skicka JSON till servern med enhetsnyckeln. Används även av wifi.py."""
        if not self.enabled:
            return False
        req = urllib.request.Request(
            f"{self.url}{path}",
            data=json.dumps(data).encode(),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.token}",
                "User-Agent": "lennart-pi",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status == 200
        except urllib.error.HTTPError as e:
            print(f"Servern nekade {path}: {e.code}", flush=True)
        except (urllib.error.URLError, OSError) as e:
            print(f"Nådde inte servern ({path}): {e}", flush=True)
        return False

    def send_once(self) -> bool:
        ok = self.post("/api/heartbeat", self.report())
        if ok and self.last_ok is not True:
            print("Heartbeat: kontakt med servern", flush=True)
        self.last_ok = ok
        return ok

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                self.send_once()
            except Exception as e:
                # Ett fel i en rapport får aldrig stoppa heartbeaten, annars syns stationen inte alls.
                print(f"Heartbeat: rapporten kunde inte byggas: {type(e).__name__}: {e}", flush=True)
            self._stop.wait(INTERVAL_S)

    def start(self) -> None:
        if not self.enabled:
            print("Heartbeat avstängd: LENNART_SERVER_URL eller LENNART_DEVICE_TOKEN saknas i .env", flush=True)
            return
        threading.Thread(target=self._run, name="heartbeat", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()


if __name__ == "__main__":
    # Testa från kommandoraden: skickar en rapport och skriver ut svaret.
    hb = Heartbeat(lambda: {"message": "test från kommandoraden"})
    if not hb.enabled:
        raise SystemExit("Sätt LENNART_SERVER_URL och LENNART_DEVICE_TOKEN först.")
    print(json.dumps(hb.report(), ensure_ascii=False))
    raise SystemExit(0 if hb.send_once() else 1)
