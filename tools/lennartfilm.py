#!/usr/bin/env python3
"""Lennartfilmen: en kort film (ca 30 s) där Lennart hämtar nötter i luckan på matstationen.

Filmen görs helt av besöksklippen på lennart.cam, utan intro och utan text:

1. **Helskärm (början).** Ett besök från kamera 2 fyller bilden, och kamera 1 (inifrån huset) syns
   som en liten bild uppe till höger. Båda vinklarna går i takt.
2. **Rutnätet.** Bilden zoomar mjukt ut i en enda rörelse: besöket blir en ruta bland 4, 16 och till
   sist 64 besök från olika dagar, som alla spelas samtidigt. Varje ruta är ett eget besök.
3. **Helskärm (slutet).** Kameran zoomar in på ett annat besök, som avslutar filmen i helskärm med
   kamera 1 som liten bild igen. Lennart går med nöten och huset står tomt.

Ljudet är fågelsång (public domain, se KALLOR.md). Klippen har inget eget ljud.

Användning (kräver Python 3.10+, numpy, Pillow och ffmpeg):

    python3 tools/lennartfilm.py --ut lennartfilm.mp4

Klippen, ljudet och mellanresultaten hamnar i --cache (standard: ./film-cache, som inte ska
committas). Videofilen läggs inte i repot, bara det här skriptet.

Besöken som används väljs så här: de tre besöken i HJALTE, SLUT och TAK är handplockade. Övriga
rutor väljs automatiskt bland godkända besök med video från kamera 2. För varje klipp mäts hur
mycket av bilden som skiljer sig från klippets "tomma" bakgrund (medianbilden), bild för bild.
Det ger ett mått på när ekorren är i bild. Varje ruta får sedan det klipp, och den starttid i
klippet, där ekorren syns mest under tiden rutan är synlig i filmen.
"""

import argparse
import json
import math
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image

SAJT = "https://lennart.cam"
UA = {"User-Agent": "lennartfilm/1.0 (ffmpeg-montage)"}

# Handplockade besök (valda av Marcus 2026-12-09).
HJALTE = "3decdfd6f9138ed1"   # helskärm i början
SLUT = "b0b67570685348fd"     # helskärm i slutet
TAK = "5b07fc064de8fb4d"      # klättrar upp på taket, syns tidigt när rutnätet växer fram
# Besök som aldrig används. Alla klipp har gåtts igenom bild för bild (varannan sekund) 2026-12-09.
UTESLUT = {
    "f61ee0cc6c5a2a97",   # påfyllning av nötter (taket av, inte ett besök)
    # En människa syns i klippet, oftast en arm som fyller på nötter efter besöket (CLAUDE.md, regel 7).
    "0b39613b9b4326c1", "63bbc6295d8ce50f", "ab3da0756b0a62e3", "cd30d6ea4fe57f81",
    "e5447ba18df58ba2", "f33ba0d68ddcb42d",
    "d50adb652c726b09",   # klippet slutar med en svart bild
}

LJUD_URL = "https://upload.wikimedia.org/wikipedia/commons/7/75/Birdsong_mild_sunny_day.ogg"

# Utdata
W, H, FPS = 1920, 1080, 30
LANGD = 30.0
KALLA_FPS = 10          # klippen på lennart.cam har 10 bilder per sekund

# Rutnätet: 8 × 8 rutor. Rutornas koordinater räknas i "rutor", (0, 0) är övre vänstra hörnet.
N = 8
HJALTE_CELL = (3, 3)
TAK_CELL = (4, 3)        # direkt till höger om början, så att den syns bland de första rutorna
SLUT_CELL = (4, 4)       # snett nedanför, nära mitten

# Tidslinjen i sekunder
UT_START, UT_SLUT = 10.5, 17.5      # zoomar ut från helskärm till hela rutnätet
IN_START, IN_SLUT = 20.5, 24.5      # zoomar in på slutbesöket
SVART_START = 29.0                  # tonar till svart

# Klipptid = filmtid + förskjutning, för de handplockade besöken.
HJALTE_FORSKJ = 1.0    # tomt hus 1,5 s, sedan hoppar Lennart upp
TAK_FORSKJ = -2.0      # klättrar på taket när rutnätet börjar växa fram
SLUT_FORSKJ = -10.5    # äter vid luckan när kameran zoomar in, går vid ca 28 s

# Kamera 1 ligger så här många sekunder före kamera 2 i klippen (uppmätt genom att jämföra rörelsen
# i båda kamerorna bild för bild; klippens egna tidsstämplar ger nästan samma värde).
CAM1_FORE = {HJALTE: 0.8, SLUT: -3.4}

BAKGRUND = (14, 14, 14)
SPRINGA_PX = 4          # mellanrum mellan rutorna i pixlar när rutnätet syns


# ---------------------------------------------------------------- hämtning

def hamta(url: str, fil: Path) -> Path:
    if fil.exists() and fil.stat().st_size > 0:
        return fil
    fil.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        data = r.read()
    tmp = fil.with_suffix(fil.suffix + ".part")
    tmp.write_bytes(data)
    tmp.rename(fil)
    return fil


def hamta_besok(cache: Path) -> list[dict]:
    fil = cache / "besok.json"
    if fil.exists():
        return json.loads(fil.read_text())
    besok, fore = [], None
    while True:
        url = f"{SAJT}/api/events?limit=100" + (f"&before={fore}" if fore else "")
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            d = json.load(r)
        besok += d["events"]
        if not d.get("more") or not d["events"]:
            break
        fore = d["events"][-1]["t"]
    fil.write_text(json.dumps(besok, ensure_ascii=False))
    return besok


# ---------------------------------------------------------------- närvaro

def narvaro(klipp: Path, cache: Path) -> list[float]:
    """Andel av bilden som skiljer sig från klippets medianbild, en siffra per bild (10 per sekund)."""
    fil = cache / "narvaro" / (klipp.stem + ".json")
    if fil.exists():
        return json.loads(fil.read_text())
    w, h = 160, 90
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(klipp), "-vf", f"scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.int16)
    andel = (np.abs(f - np.median(f, axis=0)).sum(-1) > 60).mean(axis=(1, 2))
    andel = (andel - andel.min()).round(4).tolist()      # ljusskiftningar ger en jämn grundnivå
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(json.dumps(andel))
    return andel


# ---------------------------------------------------------------- kameraåkningen

def mjuk(s: float) -> float:
    s = min(1.0, max(0.0, s))
    return s * s * s * (s * (6 * s - 15) + 10)     # smootherstep: mjuk start och mjukt slut


def kamera_mot(cell, u: float):
    """Zoom z (antal rutor över bredden) och mittpunkt när kameran är på väg från helskärm på `cell` (u=0)
    till hela rutnätet (u=1). Zoomen ändras logaritmiskt, så att 2×2, 4×4 och 8×8 får lika mycket tid."""
    z = N ** u
    hx, hy = cell[0] + 0.5, cell[1] + 0.5
    # Rutans läge på skärmen (relativt mitten) går från mitten till sitt läge i hela rutnätet.
    k = (z - 1) / (N - 1)
    px, py = (hx - N / 2) / N * k, (hy - N / 2) / N * k
    return z, hx - px * z, hy - py * z


def kamera(t: float):
    if t < UT_START:
        return kamera_mot(HJALTE_CELL, 0.0)
    if t < UT_SLUT:
        return kamera_mot(HJALTE_CELL, mjuk((t - UT_START) / (UT_SLUT - UT_START)))
    if t < IN_START:
        return kamera_mot(HJALTE_CELL, 1.0)
    if t < IN_SLUT:
        return kamera_mot(SLUT_CELL, 1.0 - mjuk((t - IN_START) / (IN_SLUT - IN_START)))
    return kamera_mot(SLUT_CELL, 0.0)


def cell_rekt(cell, z, cx, cy):
    """Rutans rektangel på skärmen i pixlar (flyttal), utan mellanrum."""
    s = W / z                                    # en ruta är s pixlar bred
    x0 = (cell[0] - cx) * s + W / 2
    y0 = (cell[1] - cy) * (s * H / W) + H / 2
    return x0, y0, x0 + s, y0 + s * H / W


def synlig(r) -> bool:
    return r[2] > 0 and r[0] < W and r[3] > 0 and r[1] < H


def synlig_fran() -> dict:
    """Första filmtiden då varje ruta syns."""
    fran = {}
    for i in range(int(LANGD * FPS)):
        t = i / FPS
        z, cx, cy = kamera(t)
        for gx in range(N):
            for gy in range(N):
                if (gx, gy) not in fran and synlig(cell_rekt((gx, gy), z, cx, cy)):
                    fran[(gx, gy)] = t
    return fran


# ---------------------------------------------------------------- val av rutor

def planera(besok: list[dict], cache: Path) -> dict:
    kandidater = {e["id"]: e for e in besok
                  if e["kind"] == "granted" and (e.get("videos") or {}).get("cam2") and e["id"] not in UTESLUT}
    for i in (HJALTE, SLUT, TAK):
        if i not in kandidater:
            sys.exit(f"Besöket {i} saknar video på lennart.cam (klippen sparas bara för de senaste besöken).")
    print(f"{len(kandidater)} besök med video från kamera 2. Hämtar klippen …")
    for i, e in kandidater.items():
        hamta(SAJT + e["videos"]["cam2"]["url"], cache / "klipp" / f"{i}-cam2.mp4")
    for i in (HJALTE, SLUT):
        hamta(SAJT + kandidater[i]["videos"]["cam1"]["url"], cache / "klipp" / f"{i}-cam1.mp4")
    print("Mäter när ekorren syns i varje klipp …")
    narv = {i: narvaro(cache / "klipp" / f"{i}-cam2.mp4", cache) for i in kandidater}

    fran = synlig_fran()
    plan = {"rutor": {}}
    plan["rutor"][f"{HJALTE_CELL[0]},{HJALTE_CELL[1]}"] = {"id": HJALTE, "forskj": HJALTE_FORSKJ}
    plan["rutor"][f"{TAK_CELL[0]},{TAK_CELL[1]}"] = {"id": TAK, "forskj": TAK_FORSKJ}
    plan["rutor"][f"{SLUT_CELL[0]},{SLUT_CELL[1]}"] = {"id": SLUT, "forskj": SLUT_FORSKJ}
    kvar = set(kandidater) - {HJALTE, SLUT, TAK}
    celler = sorted((c for c in fran if c not in (HJALTE_CELL, TAK_CELL, SLUT_CELL)), key=lambda c: fran[c])
    for c in celler:
        # Rutan ska visa en ekorre från att den syns tills kameran zoomat in på slutet.
        a, b = fran[c] + 0.3, IN_SLUT
        ia, langd = int(a * KALLA_FPS), int((b - a) * KALLA_FPS)
        bast = None
        for i in sorted(kvar):
            p = np.asarray(narv[i])
            if len(p) <= langd:
                continue
            summa = np.r_[0.0, np.cumsum(p)]
            medel = (summa[langd:] - summa[:-langd]) / langd     # medel[j] = medelvärdet av p[j:j+langd]
            j = int(np.argmax(medel))
            if bast is None or medel[j] > bast[0]:
                bast = (float(medel[j]), i, (j - ia) / KALLA_FPS)   # klipptid = filmtid + förskjutning
        plan["rutor"][f"{c[0]},{c[1]}"] = {"id": bast[1], "forskj": bast[2], "poang": round(bast[0], 4)}
        kvar.discard(bast[1])
    plan["cam1_fore"] = CAM1_FORE
    return plan


# ---------------------------------------------------------------- avkodning

class Lasare:
    """Läser ett klipp bild för bild med ffmpeg. Tiden får bara gå framåt."""

    def __init__(self, fil: Path, w: int, h: int) -> None:
        self.fil, self.w, self.h = fil, w, h
        self.proc = None
        self.index = -1
        self.bild = None

    def hamta(self, klipptid: float) -> np.ndarray:
        mal = max(0, int(klipptid * KALLA_FPS + 1e-6))
        if self.proc is None:
            self.proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(self.fil), "-vf",
                                          f"scale={self.w}:{self.h}:flags=lanczos", "-f", "rawvideo",
                                          "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        storlek = self.w * self.h * 3
        while self.index < mal:
            data = self.proc.stdout.read(storlek)
            if len(data) < storlek:          # klippet är slut: behåll sista bilden
                break
            self.bild = np.frombuffer(data, np.uint8).reshape(self.h, self.w, 3)
            self.index += 1
        return self.bild

    def stang(self) -> None:
        if self.proc:
            self.proc.kill()
            self.proc.wait()


# ---------------------------------------------------------------- rendering

def rita(duk: np.ndarray, kalla: np.ndarray, r, alfa: float = 1.0) -> None:
    """Skala `kalla` till rektangeln r (flyttal, delpixelnoggrant) och rita den på duken."""
    x0, y0, x1, y1 = r
    dx0, dy0 = max(0, math.floor(x0)), max(0, math.floor(y0))
    dx1, dy1 = min(W, math.ceil(x1)), min(H, math.ceil(y1))
    if dx1 <= dx0 or dy1 <= dy0:
        return
    kh, kw = kalla.shape[:2]
    sx, sy = kw / (x1 - x0), kh / (y1 - y0)
    box = ((dx0 - x0) * sx, (dy0 - y0) * sy, (dx1 - x0) * sx, (dy1 - y0) * sy)
    box = (max(0.0, box[0]), max(0.0, box[1]), min(kw, box[2]), min(kh, box[3]))
    bild = Image.fromarray(kalla).resize((dx1 - dx0, dy1 - dy0), Image.LANCZOS, box=box)
    del_ = np.asarray(bild)
    if alfa >= 1.0:
        duk[dy0:dy1, dx0:dx1] = del_
    else:
        yta = duk[dy0:dy1, dx0:dx1].astype(np.float32)
        duk[dy0:dy1, dx0:dx1] = (yta + (del_ - yta) * alfa).astype(np.uint8)


def fyll(duk, r, farg, alfa=1.0) -> None:
    x0, y0, x1, y1 = (int(round(v)) for v in r)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 > x0 and y1 > y0:
        yta = duk[y0:y1, x0:x1].astype(np.float32)
        duk[y0:y1, x0:x1] = (yta + (np.array(farg, np.float32) - yta) * alfa).astype(np.uint8)


def rendera(plan: dict, cache: Path, ut: Path, ljud: Path) -> None:
    rutor = {tuple(int(v) for v in k.split(",")): v for k, v in plan["rutor"].items()}
    nara = {(x + dx, y + dy) for (x, y) in (HJALTE_CELL, SLUT_CELL) for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    lasare = {c: Lasare(cache / "klipp" / f"{v['id']}-cam2.mp4", *((1280, 720) if c in nara else (640, 360)))
              for c, v in rutor.items()}
    pip = {HJALTE: Lasare(cache / "klipp" / f"{HJALTE}-cam1.mp4", 640, 360),
           SLUT: Lasare(cache / "klipp" / f"{SLUT}-cam1.mp4", 640, 360)}

    koda = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(ljud),
        "-filter_complex",
        # Fågelsången: bort med muller under 150 Hz, normalisera, tona in och ut.
        f"[1:a]atrim=0:{LANGD},highpass=f=150,loudnorm=I=-23:TP=-2,"
        f"afade=t=in:st=0:d=1.5,afade=t=out:st={LANGD - 2.0}:d=2.0,aresample=48000[a]",
        "-map", "0:v", "-map", "[a]",
        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", str(LANGD), str(ut)],
        stdin=subprocess.PIPE)

    antal = int(LANGD * FPS)
    for i in range(antal):
        t = i / FPS
        z, cx, cy = kamera(t)
        duk = np.empty((H, W, 3), np.uint8)
        duk[:] = BAKGRUND
        springa = SPRINGA_PX * min(1.0, max(0.0, z - 1.0))      # inget mellanrum i helskärm
        for c, v in rutor.items():
            r = cell_rekt(c, z, cx, cy)
            if not synlig(r):
                continue
            r = (r[0] + springa / 2, r[1] + springa / 2, r[2] - springa / 2, r[3] - springa / 2)
            rita(duk, lasare[c].hamta(t + v["forskj"]), r)

        # Kamera 1 som liten bild uppe till höger i helskärmsbesöken. Den sitter fast i sin ruta.
        for besok, cell, forskj, synlig_ut in (
                (HJALTE, HJALTE_CELL, HJALTE_FORSKJ, 1.0 - mjuk((t - UT_START) / 0.8)),
                (SLUT, SLUT_CELL, SLUT_FORSKJ, mjuk((t - (IN_SLUT - 0.7)) / 0.7))):
            if synlig_ut <= 0:
                continue
            r = cell_rekt(cell, z, cx, cy)
            s = (r[2] - r[0]) / W                      # rutans skala jämfört med helskärm
            bw, mx, my, kant = 576 * s, 48 * s, 48 * s, 3 * s
            pr = (r[2] - mx - bw, r[1] + my, r[2] - mx, r[1] + my + bw * 9 / 16)
            ram = (pr[0] - kant, pr[1] - kant, pr[2] + kant, pr[3] + kant)
            # Kant och bild ritas på en kopia och tonas sedan in tillsammans, som en enda bild.
            lager = duk if synlig_ut >= 1.0 else duk.copy()
            fyll(lager, ram, (245, 245, 240))
            rita(lager, pip[besok].hamta(t + forskj + CAM1_FORE[besok]), pr)
            if lager is not duk:
                x0, y0 = max(0, math.floor(ram[0])), max(0, math.floor(ram[1]))
                x1, y1 = min(W, math.ceil(ram[2])), min(H, math.ceil(ram[3]))
                if x1 > x0 and y1 > y0:
                    yta = duk[y0:y1, x0:x1].astype(np.float32)
                    duk[y0:y1, x0:x1] = (yta + (lager[y0:y1, x0:x1] - yta) * synlig_ut).astype(np.uint8)

        if t >= SVART_START:
            duk = (duk.astype(np.float32) * (1.0 - mjuk((t - SVART_START) / (LANGD - SVART_START)))).astype(np.uint8)
        koda.stdin.write(duk.tobytes())
        if i % FPS == 0:
            print(f"\r  {t:4.0f} / {LANGD:.0f} s", end="", flush=True)

    koda.stdin.close()
    koda.wait()
    for l in [*lasare.values(), *pip.values()]:
        l.stang()
    print(f"\nKlart: {ut}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Gör Lennartfilmen av besöksklippen på lennart.cam.")
    ap.add_argument("--ut", default="lennartfilm.mp4", help="videofilen som skapas")
    ap.add_argument("--cache", default="film-cache", help="mapp för klipp, ljud och mellanresultat")
    a = ap.parse_args()
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)

    besok = hamta_besok(cache)
    plan = planera(besok, cache)
    (cache / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    ljud = hamta(LJUD_URL, cache / "ljud" / "Birdsong_mild_sunny_day.ogg")
    print("Renderar …")
    rendera(plan, cache, Path(a.ut), ljud)


if __name__ == "__main__":
    main()
