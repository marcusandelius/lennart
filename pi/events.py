"""Händelser till lennart.cam: varje ACCESS GRANTED och ACCESS DENIED som vakten bestämmer.

Vakten (guard.py) anropar report() när den har bestämt sig. Då skickas till servern:

- vad som hände (insläppt eller nekad), vilket djur, hur säker modellen var och var i bilden;
- om det blev en nöt, och annars varför inte;
- bilden som beslutet togs på, 960 punkter bred;
- ett delningskort (1200 × 630) med rutan och stämpeln inritade, som visas när någon delar
  händelsen i sociala medier.

Människor: syns en människa i bilden skickas händelsen **utan bild och utan kort**, i linje med
regeln att en bild där en människa syns aldrig publiceras (docs/igenkanning.md). Bilden suddas
dessutom alltid där en människa har synts den senaste stunden, även om inställningen
Sudda människor är av, ifall modellen missar en människa i just den bilden.

Skicka sker i en egen tråd, så att vakten aldrig väntar på nätet. Misslyckas det försöker
den igen en stund. Kön är liten, så att en lång avbrott inte fyller minnet.
"""

import base64
import http.client
import io
import json
import os
import queue
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import numpy as np

PERSON_MIN = 0.25        # lägre än suddningens gräns: hellre en bild för lite än en för mycket
PERSON_MARGIN = 0.2
PHOTO_WIDTH = 960
CARD_W, CARD_H = 1200, 630
RETRY_FOR_S = 15 * 60
MAX_QUEUE = 20
FONT_BOLD = Path(__file__).parent / "fonts" / "LiberationMono-Bold.ttf"

# Trailerns färger, samma som på stationens skärm (ACCESS_SCREENS i main.py).
GRANTED = {"bg": (13, 58, 31), "fg": (92, 255, 143), "ink": (6, 18, 11)}
DENIED = {"bg": (58, 13, 13), "fg": (255, 107, 92), "ink": (26, 8, 6)}


def _font(size: int):
    from PIL import ImageFont
    try:
        return ImageFont.truetype(str(FONT_BOLD), size)
    except OSError:
        return ImageFont.load_default()


def pixelate(rgb: np.ndarray, boxes: list[list[float]], block: int = 24) -> np.ndarray:
    """Gör rutorna (andelar av bilden) grovt pixliga. Returnerar en kopia."""
    out = rgb.copy()
    h, w = rgb.shape[:2]
    for x1, y1, x2, y2 in boxes:
        mx, my = (x2 - x1) * PERSON_MARGIN, (y2 - y1) * PERSON_MARGIN
        a, b = int(max(0, (x1 - mx) * w)), int(min(w, (x2 + mx) * w))
        c, d = int(max(0, (y1 - my) * h)), int(min(h, (y2 + my) * h))
        if b - a < 2 or d - c < 2:
            continue
        small = out[c:d:block, a:b:block]
        out[c:d, a:b] = np.repeat(np.repeat(small, block, axis=0), block, axis=1)[:d - c, :b - a]
    return out


def photo_jpeg(rgb: np.ndarray) -> bytes:
    from PIL import Image
    img = Image.fromarray(rgb)
    if img.width > PHOTO_WIDTH:
        img = img.resize((PHOTO_WIDTH, round(img.height * PHOTO_WIDTH / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82, optimize=True, progressive=True)
    return buf.getvalue()


def card_jpeg(rgb: np.ndarray, kind: str, box: list[float], score: float, squirrel: bool, t: float) -> bytes:
    """Delningskortet: bilden med rutan i samma stil som på lennart.cam och stämpeln under."""
    from PIL import Image, ImageDraw
    colors = GRANTED if kind == "granted" else DENIED
    band = 132
    photo_h = CARD_H - band
    img = Image.fromarray(rgb)
    # Fyll bildytan (beskär som object-fit: cover) och kom ihåg hur rutan flyttas.
    scale = max(CARD_W / img.width, photo_h / img.height)
    sw, sh = round(img.width * scale), round(img.height * scale)
    ox, oy = (sw - CARD_W) // 2, (sh - photo_h) // 2
    img = img.resize((sw, sh), Image.LANCZOS).crop((ox, oy, ox + CARD_W, oy + photo_h))
    card = Image.new("RGB", (CARD_W, CARD_H), colors["bg"])
    card.paste(img, (0, 0))
    draw = ImageDraw.Draw(card)

    x1, y1 = box[0] * sw - ox, box[1] * sh - oy
    x2, y2 = box[2] * sw - ox, box[3] * sh - oy
    x1, x2 = max(3, x1), min(CARD_W - 3, x2)
    y1, y2 = max(3, y1), min(photo_h - 3, y2)
    if x2 - x1 > 10 and y2 - y1 > 10:
        draw.rectangle((x1, y1, x2, y2), outline=colors["fg"], width=5)
        label = "LENNART" if squirrel else "OKÄND"   # utan procent, som i loggen på lennart.cam
        font = _font(30)
        tw = draw.textlength(label, font=font)
        ly = y1 - 44 if y1 >= 46 else y1 + 5
        draw.rectangle((x1 - 2, ly, x1 + tw + 22, ly + 40), fill=colors["fg"])
        draw.text((x1 + 10, ly + 4), label, font=font, fill=colors["ink"])

    draw.rectangle((0, photo_h, CARD_W, CARD_H), fill=colors["bg"])
    stamp = "ACCESS GRANTED" if kind == "granted" else "ACCESS DENIED"
    draw.text((44, photo_h + 26), stamp, font=_font(72), fill=colors["fg"])
    small = _font(28)
    when = time.strftime("%d.%m.%Y %H.%M", time.localtime(t))
    for text, y in (("lennart.cam", photo_h + 30), (when, photo_h + 72)):
        draw.text((CARD_W - 44 - draw.textlength(text, font=small), y), text, font=small, fill=colors["fg"])
    buf = io.BytesIO()
    card.save(buf, "JPEG", quality=85, optimize=True)
    return buf.getvalue()


class EventSender:
    def __init__(self, extra_blur=None) -> None:
        url = urlparse(os.environ.get("LENNART_SERVER_URL", ""))
        self.secure = url.scheme == "https"
        self.host = url.netloc
        self.token = os.environ.get("LENNART_DEVICE_TOKEN", "")
        # extra_blur(rgb): suddar där en människa synts den senaste stunden (sightings.py).
        self.extra_blur = extra_blur
        self.queue: queue.Queue = queue.Queue(MAX_QUEUE)
        self.sent = 0
        self.last_error = ""
        self.enabled = bool(self.host and self.token)
        if self.enabled:
            threading.Thread(target=self._loop, name="händelser", daemon=True).start()

    def report(self, kind: str, item: dict, found: list[dict], rgb, t: float, nut: bool, reason: str = "") -> None:
        """Anropas av vakten. Bilden förbereds här (snabbt), resten görs i tråden."""
        if not self.enabled or rgb is None:
            return
        h, w = rgb.shape[:2]
        box = [item["box"][0] / w, item["box"][1] / h, item["box"][2] / w, item["box"][3] / h]
        people = [[d["box"][0] / w, d["box"][1] / h, d["box"][2] / w, d["box"][3] / h]
                  for d in found if d.get("group") == "människa" and d.get("score", 0) >= PERSON_MIN]
        event = {"id": secrets.token_hex(8), "t": round(t, 3), "kind": kind, "class": item["class"],
                 "group": item.get("group"), "score": round(float(item["score"]), 3),
                 "box": [round(min(1.0, max(0.0, v)), 4) for v in box], "nut": bool(nut), "reason": reason,
                 "person": bool(people), "via": "cam2" if item.get("via") == "cam2" else "cam1"}
        if isinstance(item.get("nuts"), list):
            event["nuts"] = item["nuts"]     # [dagens nötter efter besöket, gränsen för timeouten]
        if item.get("via") == "cam2" and item.get("box2"):
            # Rutan i kamera 2:s bild, redan i andelar (server/cam2.py). Ritas inte på kamera 1:s bild (2026-12-14).
            event["box2"] = [round(min(1.0, max(0.0, float(v))), 4) for v in item["box2"]]
        frame = None
        if not people:
            frame = self.extra_blur(rgb) if self.extra_blur else rgb
            if frame is rgb:
                frame = rgb.copy()     # kameran fortsätter skriva; behåll just den här bilden
        try:
            self.queue.put_nowait((event, frame, time.time()))
        except queue.Full:
            self.last_error = "kön är full, händelsen slängdes"

    def info(self) -> str:
        parts = [f"händelser skickade {self.sent}"]
        if self.last_error:
            parts.append(self.last_error)
        return " · ".join(parts)

    # ---------- tråden ----------

    def _build(self, event: dict, frame) -> bytes:
        data = dict(event)
        if frame is not None:
            data["jpeg"] = base64.b64encode(photo_jpeg(frame)).decode()
            data["card"] = base64.b64encode(card_jpeg(frame, event["kind"], event["box"], event["score"],
                                                      event["group"] == "ekorre", event["t"])).decode()
        return json.dumps(data).encode()

    def _post(self, body: bytes) -> None:
        cls = http.client.HTTPSConnection if self.secure else http.client.HTTPConnection
        conn = cls(self.host, timeout=20)
        try:
            conn.request("POST", "/api/device/event", body=body, headers={
                "Authorization": f"Bearer {self.token}", "User-Agent": "lennart-pi",
                "Content-Type": "application/json"})
            resp = conn.getresponse()
            text = resp.read(300)
        finally:
            conn.close()
        if resp.status != 200:
            raise RuntimeError(f"servern svarade {resp.status}: {text[:120]!r}")

    def _loop(self) -> None:
        while True:
            event, frame, queued = self.queue.get()
            try:
                body = self._build(event, frame)
            except Exception as e:
                self.last_error = f"bilden kunde inte göras: {type(e).__name__}: {e}"[:150]
                print(f"Händelsen: {self.last_error}", flush=True)
                continue
            delay = 5
            while True:
                try:
                    self._post(body)
                    self.sent += 1
                    self.last_error = ""
                    break
                except Exception as e:
                    self.last_error = f"kunde inte skickas: {type(e).__name__}: {e}"[:150]
                    if time.time() - queued > RETRY_FOR_S:
                        print(f"Händelsen gavs upp: {self.last_error}", flush=True)
                        break
                    time.sleep(delay)
                    delay = min(delay * 2, 60)
