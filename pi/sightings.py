"""Vad igenkänningen ser: rutorna till lennart.cam, och suddning av människor i livebilden.

Efter varje titt (ungefär en gång i sekunden, se guard.py) skickas rutorna till servern
med tiden när bilden togs. Startsidan ritar dem ovanpå videon i takt med bilden, och
översikten i adminvyn visar allt modellen hittar.

Suddning: när modellen ser en människa (och inställningen Sudda människor är på) görs den
delen av bilden grovt pixlig, innan bilden går till videoströmmen och de enskilda bilderna.
Rutan görs lite större och ligger kvar en stund efter att människan senast syntes, eftersom
modellen bara tittar ungefär en gång i sekunden och en människa hinner röra sig. Igenkänningen
får alltid den osuddade bilden, annars skulle den sluta se människan och suddningen blinka.
"""

import http.client
import json
import os
import threading
import time
from urllib.parse import urlparse

import numpy as np

PERSON_MIN = 0.35        # så säker måste modellen vara för att sudda
BLUR_HOLD_S = 3.0        # så länge en suddning ligger kvar efter att människan senast syntes
BLUR_MARGIN = 0.15       # rutan görs så här mycket större åt varje håll
BLOCK = 24               # pixelstorlek i suddningen


class Sightings:
    def __init__(self, get_motion=None) -> None:
        self.get_motion = get_motion      # rörelsen just nu i promille (recorder.motion)
        url = urlparse(os.environ.get("LENNART_SERVER_URL", ""))
        self.secure = url.scheme == "https"
        self.host = url.netloc
        self.token = os.environ.get("LENNART_DEVICE_TOKEN", "")
        self.blur_enabled = True
        self._latest = None               # senaste titten, väntar på att skickas
        self._people: list[tuple[float, list[float]]] = []   # (tid, ruta i andelar av bilden)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._conn = None
        if self.host and self.token:
            threading.Thread(target=self._send_loop, name="rutor", daemon=True).start()

    def configure(self, config: dict) -> None:
        if "blur_people" in config:
            self.blur_enabled = bool(config["blur_people"])

    # ---------- från vakten ----------

    def on_look(self, found: list[dict], t: float, width: int, height: int) -> None:
        items = [{"class": d["class"], "group": d["group"], "score": d["score"], "box": d["box"],
                  "squirrel": d.get("squirrel", 0.0)} for d in found[:20]]
        now = time.time()
        with self._lock:
            self._latest = {"t": round(t, 3), "w": width, "h": height, "items": items}
            if self.get_motion is not None:
                self._latest["motion"] = int(round(self.get_motion()))
            self._people = [(pt, box) for pt, box in self._people if now - pt < BLUR_HOLD_S]
            for d in found:
                if d["group"] == "människa" and d["score"] >= PERSON_MIN:
                    x1, y1, x2, y2 = d["box"]
                    self._people.append((now, [x1 / width, y1 / height, x2 / width, y2 / height]))
        self._wake.set()

    # ---------- suddning ----------

    def blur(self, rgb: np.ndarray, force: bool = False) -> np.ndarray:
        """Bilden med människor pixliga. Utan människor (eller med suddningen av) samma bild, utan kopia.

        force: sudda även om inställningen är av (bilderna i loggen på lennart.cam)."""
        if not (self.blur_enabled or force):
            return rgb
        now = time.time()
        with self._lock:
            boxes = [box for t, box in self._people if now - t < BLUR_HOLD_S]
        if not boxes:
            return rgb
        out = rgb.copy()
        h, w = rgb.shape[:2]
        for x1, y1, x2, y2 in boxes:
            mx, my = (x2 - x1) * BLUR_MARGIN, (y2 - y1) * BLUR_MARGIN
            a, b = int(max(0, (x1 - mx) * w)), int(min(w, (x2 + mx) * w))
            c, d = int(max(0, (y1 - my) * h)), int(min(h, (y2 + my) * h))
            if b - a < 2 or d - c < 2:
                continue
            region = out[c:d, a:b]
            small = region[::BLOCK, ::BLOCK]
            big = np.repeat(np.repeat(small, BLOCK, axis=0), BLOCK, axis=1)[:d - c, :b - a]
            out[c:d, a:b] = big
        return out

    # ---------- till servern ----------

    def _post(self, data: dict) -> None:
        body = json.dumps(data).encode()
        headers = {"Authorization": f"Bearer {self.token}", "User-Agent": "lennart-pi",
                   "Content-Type": "application/json"}
        try:
            if self._conn is None:
                cls = http.client.HTTPSConnection if self.secure else http.client.HTTPConnection
                self._conn = cls(self.host, timeout=10)
            self._conn.request("POST", "/api/device/sightings", body=body, headers=headers)
            resp = self._conn.getresponse()
            resp.read(200)
        except (OSError, http.client.HTTPException):
            if self._conn is not None:
                self._conn.close()
            self._conn = None
            raise
        if resp.status != 200:
            raise RuntimeError(f"servern svarade {resp.status}")

    def _send_loop(self) -> None:
        failed_at = 0.0
        while True:
            self._wake.wait()
            self._wake.clear()
            with self._lock:
                data, self._latest = self._latest, None
            if data is None:
                continue
            try:
                self._post(data)
            except Exception as e:
                if time.time() - failed_at > 300:   # skriv inte ut samma fel varje sekund
                    print(f"Rutorna kunde inte skickas: {type(e).__name__}: {e}", flush=True)
                    failed_at = time.time()
