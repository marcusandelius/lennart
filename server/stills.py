"""Stillbilder ur videoströmmarna, för skärmar som bara kan spela en video åt gången.

Många TV-apparaters webbläsare har en enda videoavkodare. Då kan sidan inte visa båda kamerorna
som video samtidigt: den lilla bilden visar i stället en stillbild av den andra kameran som byts
med några sekunders mellanrum. Bilden tas ur den senaste videobiten (MPEG-TS) med ffmpeg och sparas
tills nästa bit kommer, så ffmpeg körs högst en gång per bit och kamera, hur många som än tittar.
"""

import subprocess
import threading

WIDTH = 640


class StillCache:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.key: str | None = None
        self.jpeg: bytes | None = None

    def get(self, key: str, load) -> bytes | None:
        """key = videobitens namn, load() ger bitens bytes. Svarar med en JPEG, eller None."""
        with self.lock:            # en i taget: övriga väntar och får samma bild
            if key == self.key:
                return self.jpeg
            data = load()
            if not data:
                return self.jpeg
            jpeg = still_from_ts(data)
            if jpeg:
                self.key, self.jpeg = key, jpeg
            return self.jpeg


def still_from_ts(data: bytes) -> bytes | None:
    """Första bilden i en videobit som JPEG (bitarna börjar med en nyckelbild)."""
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "mpegts", "-i", "pipe:0",
           "-frames:v", "1", "-vf", f"scale='min({WIDTH},iw)':-2", "-q:v", "6", "-f", "image2", "-c:v", "mjpeg", "pipe:1"]
    try:
        out = subprocess.run(cmd, input=data, capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 and out.stdout[:2] == b"\xff\xd8" else None
