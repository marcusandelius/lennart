"""Handplockade bilder till affischerna under Efterlysta (2026-12-16).

Marcus bad om en bättre bild för varje nekat besök: "Ok att använda från valfri kameravinkel. Viktigast att det
ser bra ut i överblicken." Förut var affischens bild närbilden kring modellens ruta i beslutets ögonblick, eller hela
bilden när rutan saknades (kamera 2:s besök), och då syntes ofta bara uteplatsen med en liten fågel, eller en vägg.

Bilderna valdes så här: båda kamerornas klipp gicks igenom med två bilder i sekunden, samma modell som stationen
(yolov8n-oiv7) letade djuret, och de bästa bilderna (stort, skarpt, hela djuret) jämfördes för hand. För varje besök
anges kameran, tiden i klippet (sekunder) och utsnittet i 4:3 (andelar av bildens bredd och höjd). Besök 0001 har
inga klipp, och där görs utsnittet ur besökets bild.

När servern startar görs bilden <id>-face.jpg om ur klippet, en gång per version (POSTER_VERSION). Den gamla
närbilden sparas som <id>-face-fore.jpg. Ett nekat besök som kommer senare får sin närbild som förut (events._make_face).
"""

import io
import subprocess

POSTER_VERSION = 1      # höjs när urvalet ändras, så att bilderna görs om och får en ny adress

VALDA = [
    {"id": "d4f2f96b3a41f27e", "no": 20, "cam": "cam2", "t": 1.8, "crop": [0.31, 0.08, 1.0, 1.0]},
    {"id": "e6ce2ead1a48fb50", "no": 19, "cam": "cam1", "t": 4.5, "crop": [0.0, 0.0, 0.55, 0.7333]},
    {"id": "a2f20c6e1cfd140b", "no": 18, "cam": "cam1", "t": 7.5, "crop": [0.4478, 0.1728, 0.7928, 0.6328]},
    {"id": "c75ca27327256715", "no": 16, "cam": "cam2", "t": 0.5, "crop": [0.3504, 0.1917, 0.9566, 1.0]},
    {"id": "73eeb181e4137b4d", "no": 15, "cam": "cam2", "t": 1.0, "crop": [0.6317, 0.0, 1.0, 0.4911]},
    {"id": "bd9d1646bd15f59d", "no": 14, "cam": "cam2", "t": 7.0, "crop": [0.3885, 0.2092, 0.8873, 0.8742]},
    {"id": "3d8ddb91e6cdedab", "no": 13, "cam": "cam1", "t": 2.0, "crop": [0.0, 0.0167, 0.5, 0.6833]},
    {"id": "cac0d9d0302bcffa", "no": 12, "cam": "cam1", "t": 1.0, "crop": [0.0, 0.0, 0.45, 0.6]},
    {"id": "da810aa3a1452509", "no": 11, "cam": "cam1", "t": 8.0, "crop": [0.4364, 0.1822, 0.7839, 0.6456]},
    {"id": "b7f90fac4c67dea9", "no": 10, "cam": "cam1", "t": 4.5, "crop": [0.0494, 0.1575, 0.2694, 0.4508]},
    {"id": "2811516035b5ad6b", "no": 9, "cam": "cam2", "t": 0.5, "crop": [0.5517, 0.0, 1.0, 0.5978]},
    {"id": "488c88ea65447d85", "no": 8, "cam": "cam1", "t": 5.0, "crop": [0.0, 0.0, 0.5675, 0.7567]},
    {"id": "add102fbf61134f9", "no": 7, "cam": "cam2", "t": 8.0, "crop": [0.4083, 0.2479, 0.8167, 0.7924]},
    # 0006: skatan med en nöt i näbben vid huset.
    {"id": "599d49675bce1cce", "no": 6, "cam": "cam2", "t": 8.2, "crop": [0.32, 0.2333, 0.78, 0.8467]},
    {"id": "f38df030bc20f781", "no": 4, "cam": "cam2", "t": 25.0, "crop": [0.3904, 0.2317, 0.9666, 1.0]},
    {"id": "146c4ecc19af91c3", "no": 3, "cam": "cam2", "t": 38.5, "crop": [0.5717, 0.0, 1.0, 0.5711]},
    {"id": "0127a1e45a4f9eb8", "no": 2, "cam": "cam1", "t": 22.0, "crop": [0.495, 0.2533, 0.745, 0.5867]},
    # 0001: en skata på ett foto på en datorskärm, inga klipp. Utsnittet är fotot på skärmen.
    {"id": "35f36d66f9e8a5ab", "no": 1, "cam": None, "t": None, "crop": [0.25, 0.0, 0.63, 0.5067]},
]


def frame(clip, t: float) -> bytes:
    """En bild ur klippet vid t sekunder, som PNG."""
    return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(clip), "-frames:v", "1",
                           "-f", "image2", "-c:v", "png", "pipe:1"], capture_output=True, check=True, timeout=60).stdout


def poster_jpeg(photo: bytes, crop: list) -> bytes:
    """Utsnittet i 4:3, 640 × 480 punkter, som affischens andra bilder."""
    from PIL import Image
    image = Image.open(io.BytesIO(photo)).convert("RGB")
    w, h = image.size
    box = (round(crop[0] * w), round(crop[1] * h), round(crop[2] * w), round(crop[3] * h))
    out = io.BytesIO()
    image.crop(box).resize((640, 480), Image.LANCZOS).save(out, "JPEG", quality=88)
    return out.getvalue()


def run(store) -> None:
    made = 0
    for item in VALDA:
        try:
            made += _make(store, item)
        except Exception as e:
            print(f"Affisch {item['id']}: {type(e).__name__}: {e}", flush=True)
    if made:
        print(f"Efterlysta: {made} handplockade affischbilder gjorda", flush=True)


def _make(store, item: dict) -> bool:
    eid = item["id"]
    with store.lock:
        e = store.by_id.get(eid)
        if e is None or e["kind"] != "denied" or e.get("poster") == POSTER_VERSION:
            return False
        if item["cam"] and item["cam"] not in (e.get("videos") or {}):
            return False
    d = store.dir
    if item["cam"]:
        photo = frame(d / f"{eid}-{item['cam']}.mp4", item["t"])
    else:
        photo = (d / f"{eid}.jpg").read_bytes()
    jpeg = poster_jpeg(photo, item["crop"])
    with store.lock:
        e = store.by_id.get(eid)
        if e is None:
            return False
        face, keep = d / f"{eid}-face.jpg", d / f"{eid}-face-fore.jpg"
        if face.exists() and not keep.exists():
            face.replace(keep)
        face.write_bytes(jpeg)
        e["face"] = True
        e["poster"] = POSTER_VERSION
        store._save()
    return True
