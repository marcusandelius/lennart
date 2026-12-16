"""Gör om ett insläppt besök till ett nekat, en gång, när servern startar (2026-12-15, igen 2026-12-16).

Natten mot 15 december kom en katt till stationen. Kamera 2 tog den för Lennart, så skärmen visade
ACCESS GRANTED och luckan öppnades (besök 0243). Katten åt inget. Marcus ville att besöket skulle visas
som ACCESS DENIED i loggen i stället, "en väldigt ofarlig fuling som bara gör incidentloggen lite gulligare".

För varje besök i OMGJORDA görs följande, bara om besöket fortfarande är insläppt:

1. Kamera 2:s klipp kortas så att det slutar precis innan skärmen i huset blir grön (cam2_end sekunder in i
   klippet). Både originalet och den lätta kopian kortas, utan omkodning. Det hela klippet sparas som
   <id>-cam2-hel.mp4, som inte visas publikt. Inga klipp tas bort (Marcus 2026-12-11).
2. Besökets bild blir kamera 2:s bild vid frame_at sekunder, där djuret syns. Samma modell som stationen letar
   rutan, som i efterhand.py. Kamera 1:s bild och delningskortet med ACCESS GRANTED sparas som
   <id>-fore.jpg och <id>-card-fore.jpg och visas inte längre.
3. Besöket blir nekat: nästa ärendenummer, djuret som Marcus angav, ingen nöt. Insläppta besök efter det får
   ett nummer lägre, så att numren fortsätter utan lucka. Modellens gissning sparas i "late.seen_as".
4. Kamera 1:s klipp kortas så att det slutar i samma ögonblick som kamera 2:s (2026-12-16). Det var 22 s och
   kamera 2:s bara 6 s, så den lilla bilden stod still medan den stora spelade vidare. Det hela klippet sparas
   som <id>-cam1-hel.mp4. Steget görs också för besök som redan gjorts om.
"""

import io
import shutil
import subprocess

FIND_CONF = 0.05    # låg gräns som i efterhand.py: djuret finns där, Marcus har sett det

OMGJORDA = [
    {"id": "c75ca27327256715", "no": 243, "class": "Cat", "group": "annat djur",
     "frame_at": 1.6,    # katten tittar in i kameran
     "cam2_end": 6.0,    # skärmen börjar bli grön vid 6,1 s i kamera 2:s klipp
     "date": "2026-12-15"},
    # Katten igen 2026-12-16 kl. 09.30, innan mörkerspärren i detect.py fanns (Marcus: "klipp videon precis
    # innan luckan öppnas").
    {"id": "d4f2f96b3a41f27e", "no": 269, "class": "Cat", "group": "annat djur",
     "frame_at": 4.0,    # katten vänder ansiktet mot kameran
     "cam2_end": 6.2,    # luckan börjar öppnas och skärmen blir grön vid 6,3 s i kamera 2:s klipp
     "date": "2026-12-16"},
]


def run(store, get_detector) -> None:
    for item in OMGJORDA:
        _new_address(store, item["id"])
        try:
            if _convert(store, get_detector, item):
                print(f"Omgjort: besök {item['no']:04d} ({item['id']}) är nu nekat ({item['class']})", flush=True)
        except Exception as e:
            print(f"Omgjort {item['id']}: {type(e).__name__}: {e}", flush=True)
        try:
            if _trim_cam1(store, item):
                print(f"Omgjort: kamera 1:s klipp i besök {item['id']} slutar nu med kamera 2:s", flush=True)
        except Exception as e:
            print(f"Omgjort {item['id']} kamera 1: {type(e).__name__}: {e}", flush=True)


def _new_address(store, eid: str) -> None:
    """Omgjorda besök får nya adresser till bilder och klipp (events.rev). Den första omgjorda versionen
    2026-12-15 hade inga, och då visade Cloudflare kamera 1:s gamla bild och webbläsarna det hela klippet."""
    with store.lock:
        e = store.by_id.get(eid)
        if e is not None and (e.get("late") or {}).get("from") and not e.get("rev"):
            e["rev"] = 1
            store._save()


def _ffmpeg(*args) -> bytes:
    return subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", *args],
                          capture_output=True, check=True, timeout=120).stdout


def _ffmpeg_fps(path) -> float:
    """Bilder per sekund i klippet (kamera 2:s klipp har 10)."""
    rate = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate",
                           "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True, timeout=30).stdout.strip()
    num, _, den = rate.partition("/")
    return float(num) / float(den or 1)


def _convert(store, get_detector, item: dict) -> bool:
    eid = item["id"]
    with store.lock:
        e = store.by_id.get(eid)
        if e is None or e["kind"] != "granted" or e["no"] != item["no"] or "cam2" not in (e.get("videos") or {}):
            return False
    d = store.dir
    clip, whole = d / f"{eid}-cam2.mp4", d / f"{eid}-cam2-hel.mp4"
    if not whole.exists():
        shutil.copyfile(clip, whole)

    # 1. Kamera 2:s klipp, kortat ur det hela klippet (samma resultat om servern startar om mitt i).
    # Räknat i bilder, inte sekunder: -t gav den lätta kopian en bild för mycket, och den bilden var grön.
    # Originalet har inga B-bilder och kortas utan omkodning. Den lätta kopian har B-bilder, där bilderna
    # ligger i en annan ordning i filen än de visas. Kortad utan omkodning fick den med en bild där luckan
    # öppnas (0269, 2026-12-16). Den görs därför om ur det kortade originalet, som eventvideo._small gör den.
    fps = _ffmpeg_fps(whole)
    frames = str(int(round(item["cam2_end"] * fps)))
    tmp = clip.with_suffix(".tmp.mp4")
    _ffmpeg("-i", str(whole), "-frames:v", frames, "-map", "0:v:0", "-c", "copy", "-movflags", "+faststart", "-y", str(tmp))
    tmp.replace(clip)
    small = d / f"{eid}-cam2s.mp4"
    if small.exists():
        keep = d / f"{eid}-cam2s-hel.mp4"
        if not keep.exists():
            shutil.copyfile(small, keep)
        tmp = small.with_suffix(".tmp.mp4")
        _ffmpeg("-i", str(clip), "-map", "0:v:0", "-vf", "scale=-2:360", "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "27", "-g", "10", "-keyint_min", "10", "-sc_threshold", "0", "-pix_fmt", "yuv420p",
                "-profile:v", "main", "-an", "-movflags", "+faststart", "-y", str(tmp))
        tmp.replace(small)

    # 2. Bilden där djuret syns, och rutan runt det.
    from PIL import Image
    photo = _ffmpeg("-ss", f"{item['frame_at']:.2f}", "-i", str(whole), "-frames:v", "1", "-q:v", "2",
                    "-f", "image2", "-c:v", "mjpeg", "pipe:1")
    image = Image.open(io.BytesIO(photo)).convert("RGB")
    box, score, seen = [0.0, 0.0, 0.0, 0.0], None, None
    try:
        import numpy as np
        detector = get_detector()
        found = [f for f in detector.detect(np.asarray(image), conf=FIND_CONF) if f["group"] == item["group"]]
        best = max(found, key=lambda f: f["score"], default=None)
        if best is not None:
            w, h = image.size
            box = [best["box"][0] / w, best["box"][1] / h, best["box"][2] / w, best["box"][3] / h]
            score, seen = best["score"], best["class"]
    except Exception as err:
        print(f"Omgjort {eid}: modellen hittade ingen ruta ({type(err).__name__}: {err})", flush=True)
    out = io.BytesIO()
    image.save(out, "JPEG", quality=85)

    # 3. Besöket blir nekat.
    with store.lock:
        e = store.by_id.get(eid)
        if e is None or e["kind"] != "granted":
            return False
        for name in ("", "-card"):
            old, keep = d / f"{eid}{name}.jpg", d / f"{eid}{name}-fore.jpg"
            if old.exists() and not keep.exists():
                old.replace(keep)
        (d / f"{eid}.jpg").write_bytes(out.getvalue())
        for other in store.events:
            if other["kind"] == "granted" and other["no"] > e["no"]:
                other["no"] -= 1
        store.counters["granted"] = max((x["no"] for x in store.events if x["kind"] == "granted" and x is not e), default=0)
        store.counters["denied"] += 1
        e.update({"kind": "denied", "no": store.counters["denied"], "class": item["class"], "group": item["group"],
                  "score": None if score is None else round(float(score), 3), "box": [round(float(v), 4) for v in box],
                  "nut": False, "reason": "", "via": "cam2", "img": True, "card": False, "img2": False,
                  # late + via cam2: huvudbilden är kamera 2:s, så eventvideo gör ingen bild till hörnet.
                  "late": {"clips": [], "seen_as": e["class"], "chosen": True, "at": item["frame_at"],
                           "from": f"granted {item['no']:04d}", "model": seen, "set_by": f"admin {item['date']}"}})
        e["rev"] = 1                 # nya adresser, så att inga sparade kopior av de gamla filerna visas
        e.pop("box2", None)
        e.pop("face", None)
        e["videos"]["cam2"]["dur"] = round(float(item["cam2_end"]), 2)
        store._make_face(e)
        store._save()
    return True


def _trim_cam1(store, item: dict) -> bool:
    """Steg 4: kamera 1 slutar när kamera 2 slutar, räknat i klocktid (klippen börjar inte exakt samtidigt).
    Kamera 1:s klipp har inga B-bilder (kontrollerat med ffprobe 2026-12-16) och kortas utan omkodning."""
    eid = item["id"]
    with store.lock:
        e = store.by_id.get(eid)
        if e is None or e["kind"] != "denied" or not (e.get("late") or {}).get("from"):
            return False
        videos = e.get("videos") or {}
        if "cam1" not in videos or "cam2" not in videos:
            return False
        end = videos["cam2"]["start"] + item["cam2_end"] - videos["cam1"]["start"]
        if videos["cam1"].get("dur", 0) <= end + 0.05:
            return False                    # redan kortat
    d = store.dir
    clip, whole = d / f"{eid}-cam1.mp4", d / f"{eid}-cam1-hel.mp4"
    if not whole.exists():
        shutil.copyfile(clip, whole)
    fps = _ffmpeg_fps(whole)
    frames = int(round(end * fps))
    tmp = clip.with_suffix(".tmp.mp4")
    _ffmpeg("-i", str(whole), "-frames:v", str(frames), "-map", "0:v:0", "-c", "copy", "-movflags", "+faststart", "-y", str(tmp))
    tmp.replace(clip)
    with store.lock:
        e = store.by_id.get(eid)
        if e is None:
            return False
        e["videos"]["cam1"]["dur"] = round(frames / fps, 2)
        e["rev"] = 2                         # nya adresser: webbläsarna har det långa klippet sparat
        store._save()
    return True
