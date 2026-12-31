"""Nyårsskärmen på huset (Marcus 2026-12-31).

Från 23.50 på nyårsafton visar skärmen en nedräkning i stället för VÄNTAR PÅ BESÖKARE…: minuter och sekunder,
bara sekunderna under sista minuten och de sista tio sekunderna en stor siffra i en ring som töms. Vid tolvslaget
blir det fyrverkerier och GOTT NYTT ÅR! fram till 03.00. ACCESS-bilderna går före som vanligt när Lennart eller
någon annan kommer. Tiden är svensk tid (Europe/Stockholm), oavsett vilken tidszon Pi:n är inställd på.

Bilderna ritas i en egen tråd (NewYearScreen), så att huvudslingan med kameran bara skickar färdiga bilder till
skärmen. Under nedräkningen byts bilden en gång i sekunden, de sista tio sekunderna och under fyrverkerierna
några gånger i sekunden. Mitt i natten kommer inga ekorrar, så den lägre bildtakten för kameran gör inget.

Ringen och texten ritas i tre gångers storlek och skalas ner, så att kanterna blir mjuka på den lilla skärmen.
"""
import math
import random
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

try:
    TZ = ZoneInfo("Europe/Stockholm")
except Exception:
    # Utan tidszonsfiler: svensk vintertid (UTC+1), som gäller på nyårsnatten. Programmet får aldrig stoppa här.
    TZ = timezone(timedelta(hours=1))
BEFORE_S = 600                 # nedräkningen börjar tio minuter före tolvslaget
AFTER_S = 3 * 3600             # GOTT NYTT ÅR! till 03.00
TEST_LEAD_S = 20               # provet från adminvyn börjar 20 s före ett låtsat tolvslag
FPS = {"countdown": 1, "ring": 12, "fireworks": 8}

W, H, SS = 320, 240, 3
FONT_DIR = Path(__file__).parent / "fonts"
GOLD = (255, 196, 84)
GOLD_LIGHT = (255, 232, 170)
LAVENDER = (150, 150, 200)
TRACK = (38, 36, 70)
_fonts = {}


def font(kind, size):
    """Liberation Mono Bold (som ACCESS-bilderna) till rubrikerna, DejaVu Sans Bold till de stora siffrorna.
    Storleken avrundas till hela pixlar: Pillow 9.4 på Pi:n tar bara heltal (2026-12-24)."""
    size = max(6, int(round(size)))
    key = (kind, size)
    if key not in _fonts:
        mono = FONT_DIR / "LiberationMono-Bold.ttf"
        paths = [mono] if kind == "mono" else [Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"), mono]
        for path in paths:
            try:
                _fonts[key] = ImageFont.truetype(str(path), size)
                break
            except OSError:
                continue
        else:
            _fonts[key] = ImageFont.load_default()
    return _fonts[key]


def _sky_base():
    """Natthimmel: mörkblå upptill, lite violett nertill, och svaga stjärnor."""
    im = Image.new("RGB", (W, H))
    px = im.load()
    for y in range(H):
        f = y / (H - 1)
        c = (int(4 + 14 * f), int(6 + 6 * f), int(20 + 22 * f))
        for x in range(W):
            px[x, y] = c
    return im


SKY = _sky_base()
_rng = random.Random(2027)
STARS = [(_rng.randrange(W), _rng.randrange(H - 40), _rng.random() * 6.28, _rng.random()) for _ in range(55)]


def sky(t):
    im = SKY.copy()
    d = ImageDraw.Draw(im)
    for x, y, ph, big in STARS:
        v = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 0.8 + ph))
        c = (int(150 * v), int(150 * v), int(190 * v))
        d.point((x, y), fill=c)
        if big > 0.85:
            d.point([(x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)], fill=tuple(int(k * 0.45) for k in c))
    return im


def _text_layer(items):
    """Text i tre gångers storlek, nerskalad. items: (text, typsnitt, storlek, färg, (cx, cy)), där cx, cy är
    bläckets mitt. Ger (färglager för skenet, lista med (färg, mask) för skarp text)."""
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    parts = []
    for text, kind, size, color, (cx, cy) in items:
        big = Image.new("L", (W * SS, H * SS), 0)
        d = ImageDraw.Draw(big)
        f = font(kind, size * SS)
        if text and all(c in "0123456789:" for c in text):
            # Siffror står still när de byts (Marcus 2026-12-31): bredden är teckenbredden, som är lika för alla
            # siffror, och höjden mäts på en nolla. Annars flyttar sig talet lite när till exempel en etta kommer.
            width = d.textlength(text, font=f)
            l, t, r, b = d.textbbox((0, 0), "0", font=f)
            d.text((cx * SS - width / 2, cy * SS - (t + b) / 2), text, font=f, fill=255)
        else:
            l, t, r, b = d.textbbox((0, 0), text, font=f)
            d.text((cx * SS - (l + r) / 2, cy * SS - (t + b) / 2), text, font=f, fill=255)
        mask = big.resize((W, H), Image.LANCZOS)
        parts.append((color, mask))
        layer.paste(color, (0, 0), mask)
    return layer, parts


def _light(base, text, glow, strength=0.55, fade=1.0):
    """Skenet först (suddigt, svagt, adderat som ljus), sedan texten skarp ovanpå i sin egen färg."""
    layer, parts = text
    if glow:
        halo = layer.filter(ImageFilter.GaussianBlur(glow)).point(lambda v: int(v * strength * fade))
        base = ImageChops.add(base, halo)
    for color, mask in parts:
        if fade < 1:
            mask = mask.point(lambda v: int(v * fade))
        base.paste(color, (0, 0), mask)
    return base


def _spaced(text, n=1):
    return (" " * n).join(text)


def _header(items, year):
    items.append((_spaced("NEDRÄKNING TILL"), "mono", 10, LAVENDER, (W / 2, 22)))
    items.append((str(year), "mono", 22, GOLD_LIGHT, (W / 2, 46)))


def _ring(base, frac, pulse=0.0):
    """Ring som töms medurs från klockan tolv. frac: andel kvar (1 → 0)."""
    big = Image.new("RGB", (W * SS, H * SS), (0, 0, 0))
    d = ImageDraw.Draw(big)
    cx, cy, r, w = W / 2 * SS, 132 * SS, 78 * SS, 7 * SS
    box = [cx - r, cy - r, cx + r, cy + r]
    d.ellipse(box, outline=TRACK, width=w)
    if frac > 0:
        d.arc(box, -90, -90 + 360 * frac, fill=GOLD, width=w)
        # Runda ändar
        for a in (-90, -90 + 360 * frac):
            rad = math.radians(a)
            ex, ey = cx + (r - w / 2) * math.cos(rad), cy + (r - w / 2) * math.sin(rad)
            d.ellipse([ex - w / 2, ey - w / 2, ex + w / 2, ey + w / 2], fill=GOLD)
    ring = big.resize((W, H), Image.LANCZOS)
    glow = ring.filter(ImageFilter.GaussianBlur(4)).point(lambda v: int(v * (0.45 + 0.3 * pulse)))
    return ImageChops.lighter(ImageChops.add(base, glow), ring)


def screen(left, year):
    """Bilden när det är left sekunder kvar till tolvslaget (600 → 0), med året som börjar."""
    t = 600 - left
    im = sky(t)
    items = []
    whole = math.ceil(left)
    if whole > 60:
        _header(items, year)
        m, s = divmod(whole, 60)
        colon = GOLD if whole % 2 == 0 else (165, 122, 56)
        # Siffrorna för sig, så att kolonet kan blinka utan att något flyttar sig
        items += [(f"{m:02d}", "sans", 66, GOLD, (W / 2 - 66, 120)), (":", "sans", 66, colon, (W / 2, 120)),
                  (f"{s:02d}", "sans", 66, GOLD, (W / 2 + 66, 120))]
        items.append((_spaced("MINUTER KVAR" if whole > 120 else "MINUT KVAR"), "mono", 9, LAVENDER, (W / 2, 178)))
        im = _light(im, _text_layer(items), 5)
        d = ImageDraw.Draw(im)
        lit = math.ceil(whole / 60)
        for i in range(10):
            x = 48 + i * 23
            d.rounded_rectangle([x, 200, x + 16, 205], radius=2, fill=GOLD if i < lit else TRACK)
    elif whole > 10:
        _header(items, year)
        items.append((str(whole), "sans", 96, GOLD, (W / 2, 122)))
        items.append((_spaced("SEKUNDER KVAR"), "mono", 9, LAVENDER, (W / 2, 184)))
        im = _light(im, _text_layer(items), 6)
        d = ImageDraw.Draw(im)
        # En tunn linje som krymper mot mitten under den sista minuten
        half = int(112 * left / 60)
        d.rounded_rectangle([W / 2 - 112, 201, W / 2 + 112, 204], radius=2, fill=TRACK)
        if half > 0:
            d.rounded_rectangle([W / 2 - half, 201, W / 2 + half, 204], radius=2, fill=GOLD)
    else:
        # De sista tio sekunderna: siffran mitt i ringen, och den slår till lite när den byts
        n = max(1, whole)
        since = whole - left              # 0 när siffran just byttes, nära 1 strax före nästa
        pulse = max(0.0, 1 - since / 0.35)
        size = (70 if n == 10 else 88) * (1 + 0.12 * pulse)
        im = _ring(im, left / 10, pulse)
        items.append((str(n), "sans", size, GOLD_LIGHT, (W / 2, 132)))
        items.append((_spaced("GOTT NYTT OM"), "mono", 9, LAVENDER, (W / 2, 30)))
        im = _light(im, _text_layer(items), 6, 0.5 + 0.25 * pulse)
    return im


class Fireworks:
    """Raketer med svans som smäller i gnistor med sken. Samma slump varje gång (seed)."""
    COLORS = [(255, 90, 80), GOLD, (110, 190, 255), (200, 120, 255), (95, 224, 143), (255, 255, 255), (255, 140, 200)]

    def __init__(self, seed=1):
        self.r = random.Random(seed)
        self.rockets, self.sparks, self.next = [], [], 0.0

    def step(self, t, dt):
        r = self.r
        if self.next < t - 2:
            self.next = t          # startade mitt i (till exempel efter en omstart): inga uppsparade raketer
        while t >= self.next:
            self.next += r.uniform(0.18, 0.5)
            self.rockets.append({"x": r.uniform(40, W - 40), "y": H + 2, "vx": r.uniform(-14, 14), "vy": r.uniform(-185, -150),
                                 "fuse": r.uniform(0.9, 1.3), "c": r.choice(self.COLORS), "trail": []})
        for k in self.rockets[:]:
            k["trail"] = ([(k["x"], k["y"])] + k["trail"])[:6]
            k["x"] += k["vx"] * dt; k["y"] += k["vy"] * dt; k["vy"] += 70 * dt; k["fuse"] -= dt
            if k["fuse"] <= 0:
                self.rockets.remove(k)
                n, ring = r.randint(40, 60), r.random() < 0.3
                c2 = r.choice(self.COLORS)
                for i in range(n):
                    a = 2 * math.pi * i / n + r.uniform(-.06, .06)
                    s = 80 if ring else r.uniform(40, 95)
                    self.sparks.append([k["x"], k["y"], math.cos(a) * s, math.sin(a) * s, r.uniform(1.4, 2.1),
                                        k["c"] if i % 3 else c2, r.random()])
        for s in self.sparks[:]:
            s[0] += s[2] * dt; s[1] += s[3] * dt; s[2] *= 0.965; s[3] = s[3] * 0.965 + 45 * dt; s[4] -= dt
            if s[4] <= 0:
                self.sparks.remove(s)

    def draw(self, t):
        layer = Image.new("RGB", (W, H), (0, 0, 0))
        d = ImageDraw.Draw(layer)
        for k in self.rockets:
            for i, (x, y) in enumerate(k["trail"]):
                v = int(220 * (1 - i / 6))
                d.point((x, y), fill=(v, int(v * 0.85), int(v * 0.6)))
            d.rectangle([k["x"] - 1, k["y"] - 1, k["x"], k["y"]], fill=(255, 240, 210))
        for x, y, _, _, life, c, ph in self.sparks:
            f = min(1.0, life / 0.9)
            if life < 0.6:                       # gnistrar på slutet
                f *= 0.5 + 0.5 * math.sin(t * 40 + ph * 10)
            col = tuple(int(v * f) for v in c)
            d.rectangle([x - 1, y - 1, x, y], fill=col)
        return layer


def fireworks_frame(fw, t, dt):
    fw.step(t, dt)
    im = sky(600 + t)
    sparks = fw.draw(t)
    im = ImageChops.add(im, sparks.filter(ImageFilter.GaussianBlur(3)).point(lambda v: min(255, int(v * 1.4))))
    im = ImageChops.lighter(im, sparks)
    if t < 0.25:                                 # en vit blixt precis vid tolvslaget
        im = Image.blend(im, Image.new("RGB", (W, H), (255, 250, 235)), 1 - t / 0.25)
    fade = min(1.0, max(0.0, (t - 0.3) / 0.6))
    if fade > 0:
        shimmer = 0.5 + 0.5 * math.sin(t * 4)            # skiftar mjukt mellan guld och ljust guld
        gold = tuple(int(a + (b - a) * shimmer) for a, b in zip(GOLD, GOLD_LIGHT))
        items = [("GOTT NYTT", "sans", 40, (255, 255, 255), (W / 2, 82)), ("ÅR!", "sans", 78, gold, (W / 2, 150))]
        im = _light(im, _text_layer(items), 6, 0.5, fade)
    return im


def seconds_from_midnight(now: datetime | None = None) -> tuple[float, int]:
    """Sekunder från närmaste nyårsnatt (negativt före tolvslaget) och året som börjar."""
    now = now or datetime.now(TZ)
    year = now.year + 1 if now.month == 12 else now.year
    return (now - datetime(year, 1, 1, tzinfo=TZ)).total_seconds(), year


def active(now: datetime | None = None) -> bool:
    rel, _ = seconds_from_midnight(now)
    return -BEFORE_S <= rel < AFTER_S


def render(rel: float, year: int, fw: "Fireworks", dt: float) -> Image.Image:
    """Bilden rel sekunder från tolvslaget."""
    if rel < 0:
        return screen(-rel, year)
    return fireworks_frame(fw, rel, dt)


class NewYearScreen:
    """Ritar nyårsskärmen i en egen tråd. Huvudslingan anropar want() varje varv medan skärmen ska synas och
    hämtar senaste bilden med latest(). Utan want() på en sekund vilar tråden."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.frame: np.ndarray | None = None
        self.frame_id = 0
        self.wanted_until = 0.0
        self.test_from: float | None = None
        self.thread: threading.Thread | None = None
        self.failed = False

    def want(self, test_from: float | None = None) -> None:
        """test_from: monotonic-tiden då provet från adminvyn startade, None för den riktiga nyårsnatten."""
        with self.lock:
            if test_from != self.test_from:
                self.frame = None                      # börja om, så att provet inte visar en gammal bild
            self.test_from = test_from
            self.wanted_until = time.monotonic() + 1.0
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._run, name="nyår", daemon=True)
            self.thread.start()

    def latest(self) -> tuple[int, np.ndarray | None]:
        with self.lock:
            return self.frame_id, self.frame

    def _clock(self) -> tuple[float, int]:
        with self.lock:
            test_from = self.test_from
        if test_from is not None:
            return time.monotonic() - test_from - TEST_LEAD_S, datetime.now(TZ).year + 1
        return seconds_from_midnight()

    def _run(self) -> None:
        fw, fw_key, last_key = Fireworks(seed=2027), None, None
        while True:
            if time.monotonic() > self.wanted_until:
                time.sleep(0.3)
                continue
            started = time.monotonic()
            rel, year = self._clock()
            phase = "countdown" if rel < -10 else "ring" if rel < 0 else "fireworks"
            key = (math.ceil(-rel), year) if phase == "countdown" else None
            if phase == "fireworks" and fw_key != (self.test_from, year):
                fw, fw_key = Fireworks(seed=year), (self.test_from, year)
            if key is None or key != last_key:
                try:
                    img = np.asarray(render(rel, year, fw, 1 / FPS[phase]))
                except Exception as e:
                    if not self.failed:
                        print(f"Nyårsskärmen: {type(e).__name__}: {e}", flush=True)
                    self.failed = True
                    time.sleep(1)
                    continue
                with self.lock:
                    self.frame, self.frame_id = img, self.frame_id + 1
                last_key = key
            # Nedräkningen: vakna strax efter nästa hela sekund. Annars: i bildtakten för fasen.
            wait = (-rel) % 1 + 0.02 if phase == "countdown" else 1 / FPS[phase] - (time.monotonic() - started)
            time.sleep(max(0.01, wait))
