"""Lägg in ett nekat besök i efterhand ur ett klipp i klippbiblioteket (2026-12-09).

Vakten på stationen missade ibland fåglar, till exempel skator som bara syntes från kamera 2 eller
som modellen var för osäker på. Admin pausar klippet där fågeln syns tydligt och trycker
**Lägg in som ACCESS DENIED**. Servern:

1. tar ut bilden vid den tiden ur klippet med ffmpeg;
2. kör samma modell som stationen (yolov8n-oiv7) med låg gräns och tar den säkraste fågelrutan. Hittas ingen
   fågel provas samma ögonblick i klippets andra vinkel, som då blir ärendets bild.
   Hittar modellen ingen fågel blir det inget ärende, så att varje ärende har en ruta från modellen;
3. sparar ärendet i loggen (events.add_late) med närbild till Efterlysta. Publikt ser det ut som andra
   nekade besök (Marcus 2026-12-09). Att det lades in i efterhand syns bara i datan ("late");
4. kopierar klippen (båda vinklarna om klippet har ett par) till loggens egen mapp. Loggen har sina egna
   kopior, så de finns kvar när klippbiblioteket rensas.

Arten är modellens. Säger modellen bara "fågel" men admin har märkt klippet Skata blir det en skata.
"""

import io
import shutil
import subprocess
import threading
from datetime import datetime

MODEL = "yolov8n-oiv7"
FIND_CONF = 0.05      # låg gräns: fågeln finns där, admin har sett den. Poängen sparas som den är.


def _start(meta: dict) -> float:
    if isinstance(meta.get("started_ts"), (int, float)):
        return float(meta["started_ts"])
    return datetime.fromisoformat(meta["started"].replace("Z", "+00:00")).timestamp()


def _frame(path, at: float) -> bytes:
    """Bilden vid at sekunder i klippet, som JPEG i full storlek."""
    jpeg = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, at):.2f}", "-i", str(path),
                           "-frames:v", "1", "-q:v", "2", "-f", "image2", "-c:v", "mjpeg", "pipe:1"],
                          capture_output=True, timeout=60).stdout
    if not jpeg:
        raise ValueError("Bilden gick inte att ta ut ur klippet.")
    return jpeg


def deny_from_clip(clip_id: str, at: float, clips, store, videos, clipdetect) -> dict:
    """Gör ett ärende av bilden vid at sekunder i klippet. Ger händelsen, eller ValueError med förklaring."""
    import numpy as np
    from PIL import Image

    meta = clips.meta(clip_id)
    duration = float(meta.get("duration_s") or 0)
    if at < 0 or (duration and at > duration + 1):
        raise ValueError("Tiden ligger utanför klippet.")
    pair = None
    if meta.get("pair") and clips.valid_id(meta["pair"]):
        try:
            pair = clips.meta(meta["pair"])
        except (OSError, ValueError):
            pair = None
    detector = clipdetect._model(MODEL)

    def look(m: dict, when: float):
        """Bilden vid when sekunder i klippet m och den säkraste fågeln i den, eller (bild, None)."""
        image = Image.open(io.BytesIO(_frame(clips.path(m["id"], ".mp4"), when))).convert("RGB")
        birds = [d for d in detector.detect(np.asarray(image), conf=FIND_CONF) if d["group"] == "fågel"]
        return image, max(birds, key=lambda d: d["score"], default=None)

    image, bird = look(meta, at)
    if bird is None and pair and pair.get("id"):
        # Ingen fågel i den här vinkeln, till exempel en suddig närbild i kamera 1: prova samma ögonblick
        # i den andra vinkeln (2026-12-09). Den blir då ärendets bild.
        other_at = _start(meta) + at - _start(pair)
        if 0 <= other_at <= float(pair.get("duration_s") or 0) + 1:
            image, bird = look(pair, other_at)
            if bird is not None:
                meta, pair, at, clip_id = pair, meta, other_at, pair["id"]
    if bird is None:
        raise ValueError("Modellen hittar ingen fågel i den här bilden, inte heller i den andra vinkeln. "
                         "Pausa där fågeln syns tydligt och försök igen.")
    name = bird["class"]
    if name == "Bird" and "skata" in (meta.get("label"), (pair or {}).get("label")):
        name = "Magpie"
    w, h = image.size
    box = [bird["box"][0] / w, bird["box"][1] / h, bird["box"][2] / w, bird["box"][3] / h]
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)
    t = _start(meta) + at
    is_cam2 = meta.get("camera") == "kamera2"
    clip_ids = [clip_id] + ([pair["id"]] if pair and pair.get("id") else [])
    event = store.add_late(t, name, "fågel", bird["score"], box, "cam2" if is_cam2 else "cam1", out.getvalue(),
                           {"clips": clip_ids, "seen_as": bird["class"], "at": round(at, 2)})
    print(f"Efterhand: ärende {event['no']:04d} ({name}, {bird['score']:.2f}) ur klipp {clip_id} vid {at:.1f} s", flush=True)

    # Klippen till loggen: egna kopior, i bakgrunden (den lätta kopian av kamera 2 tar en stund).
    cams = {("cam2" if is_cam2 else "cam1"): meta}
    if pair:
        cams["cam1" if is_cam2 else "cam2"] = pair
    threading.Thread(target=_copy_videos, args=(event["id"], t, cams, clips, store, videos, not is_cam2),
                     name="efterhand-klipp", daemon=True).start()
    return event


def _copy_videos(eid: str, t: float, cams: dict, clips, store, videos, cam2_picture: bool) -> None:
    got = {}
    for cam, meta in cams.items():
        try:
            shutil.copyfile(clips.path(meta["id"], ".mp4"), store.dir / f"{eid}-{cam}.mp4")
            got[cam] = {"start": round(_start(meta), 3), "dur": round(float(meta.get("duration_s") or 0), 2)}
            if cam == "cam2":
                got[cam]["lag"] = True     # starttiden är redan rättad (cam2.CAM2_LAG_S), ska inte flyttas igen
        except (OSError, ValueError, KeyError) as e:
            print(f"Efterhand {eid}: {cam} kunde inte kopieras: {type(e).__name__}: {e}", flush=True)
    if not got:
        return
    store.set_videos(eid, got)
    if "cam2" in got:
        videos._small(eid)
        if cam2_picture:          # huvudbilden är kamera 1: kamera 2:s bild i hörnet, som för vanliga händelser
            videos._cam2_image(eid, t, got["cam2"]["start"])
