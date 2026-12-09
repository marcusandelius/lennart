#!/usr/bin/env python3
"""Lennartfilmen: korta filmer där Lennart hämtar nötter i luckan på matstationen.

Filmerna görs helt av besöksklippen på lennart.cam, utan intro och utan text. Båda är 16:9 och 30 s:

- **tavling** (16:9, 30 s, till bidraget): besöket b0b67570 i helskärm, med kamera 1 som liten bild
  uppe till höger. Bilden zoomar mjukt ut till ett rutnät med 64 besök från olika dagar och sedan in
  på "Lennart (2 nötter)", som avslutar i helskärm innan bilden tonar till svart.
- **reddit**: börjar direkt med "Lennart (2 nötter)", där skärmen visar ACCESS GRANTED och luckan
  öppnas drygt en sekund efter att han landat. Kameran åker sakta in mot skärmen och luckan och
  tillbaka, zoomar ut till rutnätet och sedan in på en annan ruta med samma besök, tidsförskjutet,
  precis innan han hoppar upp. Sista bilden går därför direkt över i
  den första, så att filmen loopar utan skarv (Reddit spelar videor i loop). Ljudet tonas ihop på
  samma sätt.

**Färgbehandling.** Kamerorna ställer själva in vitbalansen, så färgen skiftar mellan besöken och
ibland mitt i ett klipp (blåare när ekorren kommer). Därför mäts väggens färg bakom huset i varje
bild och ställs om till samma varma ton i alla klipp. Sedan får bilden en mjuk S-kurva (mer
kontrast), lite mer färgmättnad och, i helskärm, en svag vinjett.

Ljudet är fågelsång (public domain, se KALLOR.md) med mjukare diskant, på en lugn nivå (−24 LUFS).
Klippen har inget eget ljud.

Användning (kräver Python 3.10+, numpy, Pillow och ffmpeg):

    python3 tools/lennartfilm.py --variant tavling --ut lennartfilm.mp4
    python3 tools/lennartfilm.py --variant reddit --ut lennartfilm-reddit.mp4

Klippen, ljudet och mellanresultaten hamnar i --cache (standard: ./film-cache, som inte ska
committas). Videofilerna läggs inte i repot, bara det här skriptet.

Besöken väljs så här: besöken i varje variants `fasta` är handplockade. Övriga rutor väljs
automatiskt bland godkända besök med video från kamera 2. För varje klipp mäts hur mycket av bilden
som skiljer sig från klippets "tomma" bakgrund (medianbilden), bild för bild. Det ger ett mått på när
ekorren är i bild. Varje ruta får sedan det klipp, och den starttid i klippet, där ekorren syns mest
under tiden rutan är synlig i filmen. Stunder då kameran tillfälligt fått fel vitbalans väljs bort.
"""

import argparse
import json
import math
import subprocess
import sys
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image

SAJT = "https://lennart.cam"
UA = {"User-Agent": "lennartfilm/1.0 (ffmpeg-montage)"}

# Handplockade besök (valda av Marcus 2026-12-09).
B0B6 = "b0b67570685348fd"     # tar en nöt, början på tävlingsfilmen
TVA_NOTTER = "3d61256d36036fc4"   # "Lennart (2 nötter)": ACCESS GRANTED direkt när han landar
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

# Ljudet: diskanten sänks 6 dB från 3,5 kHz och allt över 9 kHz tas bort, så att de höga visslingarna
# inte skär i öronen. Sedan normaliseras ljudet till −24 LUFS, en lugn bakgrundsnivå (EBU R128 för tv
# är −23 LUFS). Marcus tyckte att −16 LUFS var för högt.
LJUD_FARG = "treble=g=-6:f=3500,lowpass=f=9000,loudnorm=I=-24:TP=-3:LRA=11"

FPS = 30
KALLA_FPS = 10          # klippen på lennart.cam har 10 bilder per sekund

# Klipptid i kamera 1 = klipptid i kamera 2 + värdet. Ur klippens tidsstämplar på lennart.cam
# (videos.cam2.start − videos.cam1.start), kontrollerat bild för bild: när Lennart hoppar upp på
# huset syns det i båda kamerorna samtidigt.
CAM1_FORE = {B0B6: -3.4, TVA_NOTTER: -5.5}

# Färgbehandlingen
VAGG_MAL = (228, 222, 210)     # väggens färg efter vitbalansen: ljus och lite varm
KURVA_STYRKA = 0.32            # S-kurvans styrka, 0 = ingen
SVART_PUNKT = 9                # svartare svärta
GAMMA = 1.06                   # lite mörkare mellantoner
MATTNAD = 1.14                 # 14 % mer färgmättnad
FORST_GRANS = (0.85, 1.25)     # vitbalansen får ändra varje färgkanal högst så här mycket
VINJETT = 0.14                 # kanterna så här mycket mörkare i helskärm

BAKGRUND = (14, 14, 14)
SPRINGA_PX = 4          # mellanrum mellan rutorna i pixlar när rutnätet syns


# ---------------------------------------------------------------- varianterna
#
# Rutnätet har `kol` × `rad` rutor i 16:9. Lägen räknas i rutor: (0, 0) är övre vänstra hörnet av
# rutnätet och (2.5, 4.5) är mitten av rutan (2, 4). Kamerans zoom z är hur många rutor som ryms
# över bildens bredd, så att helskärm är z = 1 (`z_hel`) och z < 1 är närmare än helskärm.
#
# Kameran styrs av nyckelbilder (tid, z, mitt x, mitt y). Mellan två nyckelbilder ändras zoomen
# logaritmiskt (2×2, 4×4 och 8×8 får lika mycket tid) med mjuk start och mjukt slut. Den punkt som
# är i mitten av bilden när kameran är som närmast glider jämnt till sin plats, så att kameran
# verkar dra sig bakåt från den, eller åka fram mot den.

@dataclass
class Variant:
    W: int
    H: int
    langd: float
    kol: int
    rad: int
    z_hel: float                      # zoom i helskärm
    nyckel: list                      # [(t, z, cx, cy), ...]
    fasta: dict                       # (kol, rad) -> {"id": ..., "forskj": s} eller {"id": ..., "vid_synlig": klipptid}
    pip: list                         # liten bild från kamera 1: ruta, läge, när den tonas in och ut (0,7 s)
    loop: bool = False
    svart_start: float | None = None
    nara: list = field(default_factory=list)   # rutor som avkodas i full upplösning (1280 × 720)
    plan_slut: float | None = None    # rutorna ska visa en ekorre fram till den här tiden (standard: hela filmen)


def _tavling() -> Variant:
    hj, sl = (3.5, 3.5), (4.5, 4.5)
    return Variant(
        W=1920, H=1080, langd=30.0, kol=8, rad=8, z_hel=1.0,
        nyckel=[(0.0, 1, *hj), (9.0, 1, *hj), (15.0, 8, 4, 4), (17.5, 8, 4, 4), (21.0, 1, *sl), (30.0, 1, *sl)],
        fasta={
            (3, 3): {"id": B0B6, "forskj": 3.0},         # tomt hus 1,5 s, sedan hoppar Lennart upp och tar en nöt
            (4, 3): {"id": TAK, "forskj": -1.0},         # klättrar på taket när rutnätet börjar växa fram
            (4, 4): {"id": TVA_NOTTER, "forskj": -5.0},  # två nötter, hoppar iväg vid 29 s
        },
        pip=[{"cell": (3, 3), "lage": "ruta", "in": None, "ut": 9.0, "ut_tid": 0.8},
             {"cell": (4, 4), "lage": "ruta", "in": 21.0, "ut": None}],
        svart_start=29.3, nara=[(3, 3), (4, 4)], plan_slut=21.0,   # efter 21 s syns bara slutbesöket
    )


# Reddit-versionen: samma format och längd som tävlingsversionen, men den börjar direkt med "Lennart
# (2 nötter)" och loopar. Där hoppar han in vid 11,35 s, landar vid luckan vid 11,6 s, skärmen blir
# grön vid 12,35 s och luckan är öppen vid 12,85 s. Filmen börjar vid 10,8 s, med tomt hus.
REDDIT_START = 10.8
# Inåkningen: mot punkten mellan skärmen och luckan (650, 420 i klippets 1280 × 720), 1,35 gånger närmare.
REDDIT_NARA = (650 / 1280, 420 / 720)
REDDIT_Z_NARA = 1 / 1.35


def _reddit() -> Variant:
    hjalte, slut = (3, 3), (4, 4)          # slut: samma besök igen, snett nedanför till höger
    f = (hjalte[0] + 0.5, hjalte[1] + 0.5)
    n = (hjalte[0] + REDDIT_NARA[0], hjalte[1] + REDDIT_NARA[1])
    s = (slut[0] + 0.5, slut[1] + 0.5)
    return Variant(
        W=1920, H=1080, langd=30.0, kol=8, rad=8, z_hel=1.0,
        nyckel=[(0.0, 1, *f), (1.0, 1, *f),                                  # han hoppar upp, skärmen blir grön
                (2.6, REDDIT_Z_NARA, *n), (6.0, REDDIT_Z_NARA, *n),          # närmare skärmen och luckan
                (7.5, 1, *f), (11.5, 1, *f),                                 # tillbaka till helskärm
                (18.0, 8, 4, 4), (23.0, 7.5, 4, 4),                          # rutnätet, sakta närmare
                (27.8, 1, *s), (30.0, 1, *s)],                               # samma besök igen, precis innan han kommer
        fasta={
            hjalte: {"id": TVA_NOTTER, "forskj": REDDIT_START},
            # Samma besök igen: vid filmens sista bild är det 1/30 s före filmens första bild.
            slut: {"id": TVA_NOTTER, "forskj": REDDIT_START - 30.0},
            (4, 3): {"id": TAK, "vid_synlig": 9.0},      # klättrar upp på taket
            (2, 3): {"id": B0B6, "vid_synlig": 6.5},     # vid luckan
        },
        pip=[{"cell": hjalte, "lage": "skarm", "in": None, "ut": 11.5},
             {"cell": slut, "lage": "skarm", "in": 29.0, "ut": None}],
        loop=True, nara=[hjalte, slut],
    )


VARIANTER = {"tavling": _tavling, "reddit": _reddit}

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


# ---------------------------------------------------------------- färgbehandling

def vaggfarg(klipp: Path, cache: Path) -> np.ndarray:
    """Väggens färg bakom huset (RGB) i varje bild av ett klipp från kamera 2, utjämnad över ca 1 s.

    Väggen mäts uppe till höger i bilden, där den syns i alla klipp. Bara de ljusaste 40 % av
    punkterna räknas, så att en svans framför väggen inte drar ned värdet."""
    fil = cache / "vagg" / (klipp.stem + ".json")
    if fil.exists():
        return np.asarray(json.loads(fil.read_text()), np.float32)
    w, h = 160, 90
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(klipp), "-vf", f"scale={w}:{h}",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    f = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)
    yta = f[:, int(0.05 * h):int(0.45 * h), int(0.60 * w):int(0.95 * w)].reshape(len(f), -1, 3)
    ljus = yta.sum(-1)
    farger = []
    for bild, l in zip(yta, ljus):
        farger.append(np.median(bild[l >= np.percentile(l, 60)], axis=0))
    farger = np.asarray(farger)
    # Kort utjämning över tiden (gaussisk, σ = 0,15 s): tar bort fladder men följer kamerans
    # egna byten av vitbalans, som sker på några tiondels sekunder.
    k = np.exp(-0.5 * (np.arange(-5, 6) / 1.5) ** 2)
    k /= k.sum()
    pad = np.pad(farger, ((5, 5), (0, 0)), mode="edge")
    farger = np.stack([np.convolve(pad[:, c], k, mode="valid") for c in range(3)], axis=1)
    fil.parent.mkdir(parents=True, exist_ok=True)
    fil.write_text(json.dumps(farger.round(2).tolist()))
    return farger


def _kurva() -> np.ndarray:
    x = np.linspace(0, 1, 256)
    y = (1 - KURVA_STYRKA) * x + KURVA_STYRKA * x * x * (3 - 2 * x)     # mjuk S-kurva
    y = np.clip((y * 255 - SVART_PUNKT) / (255 - SVART_PUNKT), 0, 1) ** GAMMA
    return (y * 255).round().astype(np.uint8)


KURVA = _kurva()
LUMA = np.array([0.299, 0.587, 0.114], np.float32)


def gradera(bild: np.ndarray, forstarkning) -> np.ndarray:
    """Vitbalans (förstärkning per färgkanal), mättnad och S-kurva."""
    x = bild.astype(np.float32) * np.asarray(forstarkning, np.float32)
    np.clip(x, 0, 255, out=x)
    l = (x @ LUMA)[..., None]
    x = l + (x - l) * MATTNAD
    np.clip(x, 0, 255, out=x)
    return KURVA[x.astype(np.uint8)]


# ---------------------------------------------------------------- kameraåkningen

def mjuk(s: float) -> float:
    s = min(1.0, max(0.0, s))
    return s * s * s * (s * (6 * s - 15) + 10)     # smootherstep: mjuk start och mjukt slut


def _proj(V: Variant, ax, ay, z, cx, cy):
    """Punkten (ax, ay) i rutnätet: dess läge på skärmen i pixlar, räknat från bildens mitt."""
    s = V.W / z
    return (ax - cx) * s, (ay - cy) * s * 9 / 16


def kamera(V: Variant, t: float):
    k = V.nyckel
    if t <= k[0][0]:
        return k[0][1:]
    if t >= k[-1][0]:
        return k[-1][1:]
    i = max(j for j in range(len(k) - 1) if k[j][0] <= t)
    (t0, z0, x0, y0), (t1, z1, x1, y1) = k[i], k[i + 1]
    u = mjuk((t - t0) / (t1 - t0))
    if abs(z1 - z0) < 1e-9:
        return z0, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
    z = math.exp(math.log(z0) + (math.log(z1) - math.log(z0)) * u)
    ax, ay = (x0, y0) if z0 < z1 else (x1, y1)      # punkten i mitten när kameran är som närmast
    p0, p1 = _proj(V, ax, ay, z0, x0, y0), _proj(V, ax, ay, z1, x1, y1)
    a = (z - z0) / (z1 - z0)
    px, py = p0[0] + (p1[0] - p0[0]) * a, p0[1] + (p1[1] - p0[1]) * a
    s = V.W / z
    return z, ax - px / s, ay - py / (s * 9 / 16)


def cell_rekt(V: Variant, cell, z, cx, cy):
    """Rutans rektangel på skärmen i pixlar (flyttal), utan mellanrum."""
    s = V.W / z
    x0 = (cell[0] - cx) * s + V.W / 2
    y0 = (cell[1] - cy) * s * 9 / 16 + V.H / 2
    return x0, y0, x0 + s, y0 + s * 9 / 16


def synlig(V: Variant, r) -> bool:
    return r[2] > 0 and r[0] < V.W and r[3] > 0 and r[1] < V.H


def synlig_fran(V: Variant) -> dict:
    """Första filmtiden då varje ruta syns."""
    fran = {}
    for i in range(int(V.langd * FPS)):
        t = i / FPS
        z, cx, cy = kamera(V, t)
        for gx in range(V.kol):
            for gy in range(V.rad):
                if (gx, gy) not in fran and synlig(V, cell_rekt(V, (gx, gy), z, cx, cy)):
                    fran[(gx, gy)] = t
    return fran


def vinjettmask(V: Variant) -> np.ndarray:
    yy, xx = np.mgrid[0:V.H, 0:V.W].astype(np.float32)
    r = np.sqrt(((xx - V.W / 2) / (V.W / 2)) ** 2 + ((yy - V.H / 2) / (V.H / 2)) ** 2) / math.sqrt(2)
    return (np.clip((r - 0.45) / 0.55, 0, 1) ** 2)[..., None]       # 0 i mitten, 1 i hörnen


# ---------------------------------------------------------------- val av rutor

def planera(V: Variant, besok: list[dict], cache: Path) -> dict:
    kandidater = {e["id"]: e for e in besok
                  if e["kind"] == "granted" and (e.get("videos") or {}).get("cam2") and e["id"] not in UTESLUT}
    fasta_id = {v["id"] for v in V.fasta.values()}
    for i in fasta_id:
        if i not in kandidater:
            sys.exit(f"Besöket {i} saknar video på lennart.cam (klippen sparas bara för de senaste besöken).")
    print(f"{len(kandidater)} besök med video från kamera 2. Hämtar klippen …")
    for i, e in kandidater.items():
        hamta(SAJT + e["videos"]["cam2"]["url"], cache / "klipp" / f"{i}-cam2.mp4")
    for p in V.pip:
        i = V.fasta[p["cell"]]["id"]
        hamta(SAJT + kandidater[i]["videos"]["cam1"]["url"], cache / "klipp" / f"{i}-cam1.mp4")
    print("Mäter när ekorren syns i varje klipp …")
    narv = {i: narvaro(cache / "klipp" / f"{i}-cam2.mp4", cache) for i in kandidater}
    # Bilder där kameran tillfälligt fått fel vitbalans (väggen plötsligt blå eller lila) används
    # inte: väggens färg får avvika högst 12 % från klippets vanliga färg i någon färgkanal.
    fel = {}
    for i in kandidater:
        v = vaggfarg(cache / "klipp" / f"{i}-cam2.mp4", cache)
        fel[i] = np.abs(np.log(np.maximum(v, 1.0) / np.median(v, axis=0))).max(axis=1) > 0.12

    fran = synlig_fran(V)
    plan = {"rutor": {}}
    for c, v in V.fasta.items():
        forskj = v["forskj"] if "forskj" in v else v["vid_synlig"] - fran.get(c, 0.0)
        plan["rutor"][f"{c[0]},{c[1]}"] = {"id": v["id"], "forskj": round(forskj, 3)}
    kvar = set(kandidater) - fasta_id
    celler = sorted((c for c in fran if c not in V.fasta), key=lambda c: fran[c])
    for c in celler:
        # Rutan ska visa en ekorre hela tiden den syns.
        a, b = fran[c] + 0.3, V.plan_slut or V.langd
        ia, langd = int(a * KALLA_FPS), int((b - a) * KALLA_FPS)
        bast = None
        for i in sorted(kvar):
            p = np.asarray(narv[i])
            n = min(len(p), len(fel[i]))
            if n <= langd:
                continue
            p, f = p[:n], fel[i][:n]
            summa = np.r_[0.0, np.cumsum(p)]
            medel = (summa[langd:] - summa[:-langd]) / langd     # medel[j] = medelvärdet av p[j:j+langd]
            fsumma = np.r_[0, np.cumsum(f)]
            medel[(fsumma[langd:] - fsumma[:-langd]) > 0] = -1.0   # fönster med fel vitbalans
            j = int(np.argmax(medel))
            if bast is None or medel[j] > bast[0]:
                bast = (float(medel[j]), i, (j - ia) / KALLA_FPS)   # klipptid = filmtid + förskjutning
        if bast is None:
            sys.exit("Det finns inte tillräckligt många besök för rutnätet.")
        plan["rutor"][f"{c[0]},{c[1]}"] = {"id": bast[1], "forskj": bast[2], "poang": round(bast[0], 4)}
        kvar.discard(bast[1])
    return plan


# ---------------------------------------------------------------- avkodning

class Lasare:
    """Läser ett klipp bild för bild med ffmpeg. Tiden får bara gå framåt."""

    def __init__(self, fil: Path, w: int, h: int, vagg=None, fast=(1.0, 1.0, 1.0)) -> None:
        self.fil, self.w, self.h = fil, w, h
        self.vagg = vagg          # väggens färg per bild (kamera 2), eller None
        self.fast = fast          # fast vitbalans när väggen inte syns (kamera 1)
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
        ny = None
        while self.index < mal:
            data = self.proc.stdout.read(storlek)
            if len(data) < storlek:          # klippet är slut: behåll sista bilden
                break
            ny = data
            self.index += 1
        if ny is not None:                   # gradera bara bilden som faktiskt visas
            bild = np.frombuffer(ny, np.uint8).reshape(self.h, self.w, 3)
            if self.vagg is not None:
                vagg = self.vagg[min(self.index, len(self.vagg) - 1)]
                forst = np.clip(np.asarray(VAGG_MAL, np.float32) / np.maximum(vagg, 1.0), *FORST_GRANS)
            else:
                forst = self.fast
            self.bild = gradera(bild, forst)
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


def rendera(V: Variant, plan: dict, cache: Path, ut: Path, ljud: Path) -> None:
    global W, H
    W, H = V.W, V.H                      # rita() och fyll() klipper mot bildens kanter
    rutor = {tuple(int(v) for v in k.split(",")): v for k, v in plan["rutor"].items()}
    nara = {(x + dx, y + dy) for (x, y) in V.nara for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    lasare = {}
    for c, v in rutor.items():
        klipp = cache / "klipp" / f"{v['id']}-cam2.mp4"
        lasare[c] = Lasare(klipp, *((1280, 720) if c in nara else (640, 360)), vagg=vaggfarg(klipp, cache))
    # Kamera 1 ser ut mot uteplatsen, där väggen inte syns: en fast, lite varmare vitbalans.
    # En egen läsare per liten bild, så att varje bild går framåt i sin egen takt.
    pips = []
    for p in V.pip:
        v = rutor[p["cell"]]
        pips.append((p, v, Lasare(cache / "klipp" / f"{v['id']}-cam1.mp4", 640, 360, fast=(1.03, 1.0, 0.95))))
    vinjett = vinjettmask(V)

    L = V.langd
    if V.loop:
        # Sömlös loop: filmens början blandas med ljudet som följer efter slutet (1,5 s), så att
        # sista och första ljudet hänger ihop när Reddit spelar filmen om och om igen.
        x = 1.5
        # Ljudfilen läses två gånger (indata 1 och 2), eftersom ffmpeg inte kan dela en ström och
        # läsa de två delarna i olika takt.
        ljudfilter = (f"[1:a]atrim=0:{L},highpass=f=150,afade=t=in:st=0:d={x}:curve=qsin[a1];"
                      f"[2:a]atrim={L}:{L + x},asetpts=PTS-STARTPTS,highpass=f=150,"
                      f"afade=t=out:st=0:d={x}:curve=qsin[b1];"
                      f"[a1][b1]amix=inputs=2:duration=first:normalize=0,"
                      f"{LJUD_FARG},aresample=48000[ut]")
    else:
        # Bort med muller under 150 Hz, mjukare diskant, normalisera, tona in och ut.
        ljudfilter = (f"[1:a]atrim=0:{L},highpass=f=150,{LJUD_FARG},"
                      f"afade=t=in:st=0:d=1.5,afade=t=out:st={L - 2.0}:d=2.0,aresample=48000[ut]")
    koda = subprocess.Popen([
        "ffmpeg", "-v", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-i", str(ljud), "-i", str(ljud), "-filter_complex", ljudfilter, "-map", "0:v", "-map", "[ut]",
        "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", str(L), str(ut)],
        stdin=subprocess.PIPE)

    antal = int(round(L * FPS))
    for i in range(antal):
        t = i / FPS
        z, cx, cy = kamera(V, t)
        duk = np.empty((H, W, 3), np.uint8)
        duk[:] = BAKGRUND
        springa = SPRINGA_PX * min(1.0, max(0.0, z / V.z_hel - 1.0))      # inget mellanrum i helskärm
        for c, v in rutor.items():
            r = cell_rekt(V, c, z, cx, cy)
            if not synlig(V, r):
                continue
            r = (r[0] + springa / 2, r[1] + springa / 2, r[2] - springa / 2, r[3] - springa / 2)
            rita(duk, lasare[c].hamta(t + v["forskj"]), r)

        # Kamera 1 som liten bild i helskärmsbesöken, uppe till höger: i rutan (följer rutan när kameran
        # zoomar) eller fast i bilden (står still när kameran åker in mot skärmen och luckan).
        for p, v, las in pips:
            alfa = 1.0
            if p["ut"] is not None:
                alfa = min(alfa, 1.0 - mjuk((t - p["ut"]) / p.get("ut_tid", 0.7)))
            if p["in"] is not None:
                alfa = min(alfa, mjuk((t - (p["in"] - 0.7)) / 0.7))
            if alfa <= 0:
                continue
            if p["lage"] == "ruta":
                r = cell_rekt(V, p["cell"], z, cx, cy)
                sk = (r[2] - r[0]) / W                      # rutans skala jämfört med helskärm
                bw, mx, my, kant = 576 * sk, 48 * sk, 48 * sk, 3 * sk
                pr = (r[2] - mx - bw, r[1] + my, r[2] - mx, r[1] + my + bw * 9 / 16)
            else:
                bw, m, kant = 0.3 * W, 0.025 * W, 3          # lika stor som i tävlingsversionen
                pr = (W - m - bw, m, W - m, m + bw * 9 / 16)
            ram = (pr[0] - kant, pr[1] - kant, pr[2] + kant, pr[3] + kant)
            # Kant och bild ritas på en kopia och tonas sedan in tillsammans, som en enda bild.
            lager = duk if alfa >= 1.0 else duk.copy()
            fyll(lager, ram, (245, 245, 240))
            rita(lager, las.hamta(t + v["forskj"] + CAM1_FORE[v["id"]]), pr)
            if lager is not duk:
                x0, y0 = max(0, math.floor(ram[0])), max(0, math.floor(ram[1]))
                x1, y1 = min(W, math.ceil(ram[2])), min(H, math.ceil(ram[3]))
                if x1 > x0 and y1 > y0:
                    yta = duk[y0:y1, x0:x1].astype(np.float32)
                    duk[y0:y1, x0:x1] = (yta + (lager[y0:y1, x0:x1] - yta) * alfa).astype(np.uint8)

        # Vinjett i helskärm, som tonar bort när rutnätet syns.
        vs = VINJETT * min(1.0, max(0.0, 2.0 - z / V.z_hel))
        if vs > 0:
            duk = (duk.astype(np.float32) * (1.0 - vs * vinjett)).astype(np.uint8)
        if V.svart_start is not None and t >= V.svart_start:
            duk = (duk.astype(np.float32) * (1.0 - mjuk((t - V.svart_start) / (L - V.svart_start)))).astype(np.uint8)
        koda.stdin.write(duk.tobytes())
        if i % FPS == 0:
            print(f"\r  {t:4.0f} / {L:.0f} s", end="", flush=True)

    koda.stdin.close()
    koda.wait()
    for las in [*lasare.values(), *(x[2] for x in pips)]:
        las.stang()
    print(f"\nKlart: {ut}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Gör Lennartfilmen av besöksklippen på lennart.cam.")
    ap.add_argument("--variant", choices=sorted(VARIANTER), default="tavling", help="vilken film som görs")
    ap.add_argument("--ut", default=None, help="videofilen som skapas (standard: lennartfilm-<variant>.mp4)")
    ap.add_argument("--cache", default="film-cache", help="mapp för klipp, ljud och mellanresultat")
    a = ap.parse_args()
    V = VARIANTER[a.variant]()
    cache = Path(a.cache)
    cache.mkdir(parents=True, exist_ok=True)

    besok = hamta_besok(cache)
    plan = planera(V, besok, cache)
    (cache / f"plan-{a.variant}.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    ljud = hamta(LJUD_URL, cache / "ljud" / "Birdsong_mild_sunny_day.ogg")
    print("Renderar …")
    rendera(V, plan, cache, Path(a.ut or f"lennartfilm-{a.variant}.mp4"), ljud)


if __name__ == "__main__":
    main()
