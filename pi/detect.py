"""Objektdetektering med YOLOv8n tränad på Open Images V7 (601 klasser, bl.a. ekorre).

Modellen körs lokalt på Pi:ns processor med ONNX Runtime. PyTorch och Ultralytics
behövs inte på Pi:n: modellen exporterades till ONNX i förväg (se docs/igenkanning.md).

Så här går det till:
1. **Förbehandling:** bilden skalas ner så att den ryms i 640 × 640 med bibehållna
   proportioner, och resten fylls med grått ("letterbox"), precis som vid träningen.
2. **Modellen** ger 8 400 förslag på rutor, var och en med en sannolikhet per klass.
3. **Efterbearbetning:** förslag under tröskeln kastas, och överlappande rutor för
   samma klass slås ihop (NMS), så att varje djur bara får en ruta.

Klasserna grupperas sedan i det som spelar roll för stationen: ekorre, fågel,
människa och annat djur.

Testa på inspelade klipp från kommandoraden (kräver ffmpeg):
    python3 detect.py                    # alla klipp i ~/lennart-data/clips
    python3 detect.py --limit 20         # de 20 senaste
    python3 detect.py klipp.mp4 bild.jpg # enskilda filer
"""

import argparse
import ast
import csv
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

MODEL_PATH = Path(os.environ.get("LENNART_MODEL", Path(__file__).parent / "models" / "yolov8n-oiv7.onnx"))
INPUT_SIZE = 640
CONF_THRESHOLD = 0.25   # lägsta sannolikhet för att en ruta ska räknas
IOU_THRESHOLD = 0.45    # så mycket två rutor får överlappa innan den svagare kastas
SQUIRREL_KEEP = 0.10    # rutor där ekorren har minst så här mycket behålls, även om en annan klass vann

# Open Images-klasser grupperade efter vad stationen behöver veta.
GROUPS = {
    "ekorre": {"Squirrel"},
    "fågel": {"Bird", "Magpie", "Sparrow", "Raven", "Woodpecker", "Owl", "Blue jay", "Canary", "Duck",
              "Goose", "Eagle", "Falcon", "Parrot", "Swan", "Penguin", "Ostrich", "Turkey", "Chicken"},
    "människa": {"Person", "Man", "Woman", "Boy", "Girl", "Human face", "Human body", "Human head",
                 "Human hand", "Human arm", "Human leg", "Human foot", "Human eye", "Human ear",
                 "Human nose", "Human mouth", "Human hair", "Human beard"},
    "annat djur": {"Cat", "Dog", "Hedgehog", "Mouse", "Hamster", "Raccoon", "Fox", "Rabbit", "Skunk",
                   "Otter", "Animal", "Mammal", "Deer", "Horse", "Bat (Animal)", "Frog", "Lizard",
                   "Snake", "Tortoise", "Insect", "Butterfly", "Moths and butterflies", "Bee", "Spider"},
}


def group_of(name: str) -> str | None:
    for group, names in GROUPS.items():
        if name in names:
            return group
    return None


class Detector:
    def __init__(self, model_path: Path = MODEL_PATH, threads: int | None = None) -> None:
        import onnxruntime as ort

        options = ort.SessionOptions()
        if threads:
            options.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        # Ultralytics sparar klassnamnen i modellfilens metadata, som en Python-ordbok i text.
        meta = self.session.get_modelmeta().custom_metadata_map
        self.names = {int(k): v for k, v in ast.literal_eval(meta["names"]).items()}
        self.squirrel_idx = next((i for i, n in self.names.items() if n == "Squirrel"), None)

    def _letterbox(self, rgb: np.ndarray) -> tuple[np.ndarray, float, int, int]:
        h, w = rgb.shape[:2]
        scale = min(INPUT_SIZE / h, INPUT_SIZE / w)
        nh, nw = round(h * scale), round(w * scale)
        resized = np.asarray(Image.fromarray(rgb).resize((nw, nh), Image.BILINEAR))
        canvas = np.full((INPUT_SIZE, INPUT_SIZE, 3), 114, np.uint8)  # grått, som vid träningen
        top, left = (INPUT_SIZE - nh) // 2, (INPUT_SIZE - nw) // 2
        canvas[top:top + nh, left:left + nw] = resized
        return canvas, scale, left, top

    def detect(self, rgb: np.ndarray, conf: float = CONF_THRESHOLD, roi=None) -> list[dict]:
        """Hitta objekt i en RGB-bild (höjd × bredd × 3). Rutorna anges i bildens egna bildpunkter.

        roi = (x1, y1, x2, y2) i andelar av bilden: titta bara på det området. Det skalas upp till
        modellens 640 punkter, så ett djur där blir större än om hela bilden krymps. Rutorna räknas
        tillbaka till hela bildens bildpunkter.

        Varje ruta får också "squirrel": ekorrens egen poäng i rutan, även när en annan klass vann.
        Modellen tror ofta att ekorren är en katt, men ger ändå ekorren en del av poängen.
        """
        if roi is not None:
            h, w = rgb.shape[:2]
            ox, oy = int(roi[0] * w), int(roi[1] * h)
            crop = rgb[oy:int(roi[3] * h), ox:int(roi[2] * w)]
            found = self.detect(crop, conf)
            for d in found:
                d["box"] = [d["box"][0] + ox, d["box"][1] + oy, d["box"][2] + ox, d["box"][3] + oy]
            return found
        canvas, scale, left, top = self._letterbox(rgb)
        x = canvas.transpose(2, 0, 1)[None].astype(np.float32) / 255.0
        out = self.session.run(None, {self.input_name: x})[0][0]   # (4 + klasser, 8400)
        boxes, scores = out[:4].T, out[4:].T                        # (8400, 4), (8400, klasser)
        cls = scores.argmax(1)
        best = scores[np.arange(len(cls)), cls]
        squirrel = scores[:, self.squirrel_idx] if self.squirrel_idx is not None else np.zeros(len(cls))
        keep = (best >= conf) | (squirrel >= SQUIRREL_KEEP)
        boxes, cls, best, squirrel = boxes[keep], cls[keep], best[keep], squirrel[keep]
        if not len(best):
            return []
        # Från mittpunkt, bredd och höjd i 640-bilden till hörn i originalbilden.
        cx, cy, bw, bh = boxes.T
        h, w = rgb.shape[:2]
        x1 = np.clip((cx - bw / 2 - left) / scale, 0, w)
        y1 = np.clip((cy - bh / 2 - top) / scale, 0, h)
        x2 = np.clip((cx + bw / 2 - left) / scale, 0, w)
        y2 = np.clip((cy + bh / 2 - top) / scale, 0, h)
        corners = np.stack([x1, y1, x2, y2], 1)
        result = []
        for c in np.unique(cls):
            idx = np.where(cls == c)[0]
            for i in _nms(corners[idx], best[idx], IOU_THRESHOLD):
                j = idx[i]
                name = self.names[int(c)]
                result.append({"class": name, "group": group_of(name), "score": round(float(best[j]), 3),
                               "squirrel": round(float(squirrel[j]), 3),
                               "box": [round(float(v)) for v in corners[j]]})
        return sorted(result, key=lambda d: -d["score"])


PERSON_THRESHOLD = 0.45  # syns en människa så här säkert blir det ingen ACCESS DENIED


def roi_of(cfg: dict):
    """Området runt skålen ur inställningarna, som andelar av bilden, eller None för hela bilden."""
    roi = [cfg.get(k, d) / 1000 for k, d in (("recog_roi_x1", 0), ("recog_roi_y1", 0),
                                              ("recog_roi_x2", 1000), ("recog_roi_y2", 1000))]
    return None if roi == [0.0, 0.0, 1.0, 1.0] else roi


def judge(found: list[dict], cfg: dict) -> dict:
    """Vad en titt betyder för vakten, enligt metoden i adminvyn. Används av guard.py och av utvärderingen.

    - "topp": en ruta räknas som ekorre bara om modellens högsta klass är Squirrel (som från början).
    - "ekorrpoang": ekorrens egen poäng i varje ruta räknas, även när till exempel katt vann.
      En sådan ruta räknas då inte heller som "annat djur", så den ger aldrig ACCESS DENIED.
    """
    method = cfg.get("recog_method", "topp")
    squirrel_min = (cfg.get("recog_squirrel_min_pct", 25) if method == "ekorrpoang"
                    else cfg.get("guard_squirrel_pct", 50)) / 100
    best: dict[str, float] = {}
    squirrel = 0.0
    for d in found:
        if method == "ekorrpoang":
            sq = d.get("squirrel", d["score"] if d["group"] == "ekorre" else 0.0)
            squirrel = max(squirrel, sq)
            if sq >= squirrel_min:
                continue              # en möjlig ekorre räknas inte som annat djur
        elif d["group"] == "ekorre":
            squirrel = max(squirrel, d["score"])
        if d["group"]:
            best[d["group"]] = max(best.get(d["group"], 0.0), d["score"])
    other_group = max(("fågel", "annat djur"), key=lambda g: best.get(g, 0.0))
    other = best.get(other_group, 0.0)
    person = best.get("människa", 0.0) >= PERSON_THRESHOLD
    squirrel_ok = squirrel >= squirrel_min          # även med en människa i bild (Marcus beslut 2026-11-28)
    other_ok = not person and not squirrel_ok and other >= cfg.get("guard_other_pct", 45) / 100
    return {"squirrel": squirrel, "squirrel_ok": squirrel_ok, "other_group": other_group, "other": other,
            "other_ok": other_ok, "person": person}


def _nms(boxes: np.ndarray, scores: np.ndarray, iou: float) -> list[int]:
    """Behåll den säkraste rutan och kasta de som överlappar den för mycket. Upprepa."""
    order = scores.argsort()[::-1]
    keep = []
    area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
    while len(order):
        i = order[0]
        keep.append(int(i))
        xx1 = np.maximum(boxes[i, 0], boxes[order[1:], 0])
        yy1 = np.maximum(boxes[i, 1], boxes[order[1:], 1])
        xx2 = np.minimum(boxes[i, 2], boxes[order[1:], 2])
        yy2 = np.minimum(boxes[i, 3], boxes[order[1:], 3])
        inter = np.clip(xx2 - xx1, 0, None) * np.clip(yy2 - yy1, 0, None)
        overlap = inter / (area[i] + area[order[1:]] - inter + 1e-9)
        order = order[1:][overlap < iou]
    return keep


# ---------- test på inspelade klipp ----------

def video_frames(path: Path, every_s: float):
    """Läs bilder ur en video med ffmpeg, en bild per every_s sekunder."""
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=width,height", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True, check=True)
    w, h = map(int, probe.stdout.strip().split(",")[:2])
    proc = subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"fps=1/{every_s}",
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    size = w * h * 3
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    finally:
        proc.stdout.close()
        proc.wait()


# ---------- utvärdering mot märkta klipp ----------

TRUTH = {"ekorre": "ekorre", "skata": "fågel", "annan_fagel": "fågel", "annat_djur": "annat djur",
         "manniska": "människa", "tomt": "tomt"}      # klipparkivets märkningar → vaktens grupper
OUTCOMES = ("ekorre", "fågel", "annat djur", "människa", "tomt")


def fetch_labels() -> dict[str, str]:
    """Märkningarna från klipparkivet på lennart.cam, med stationens enhetsnyckel."""
    import json
    import urllib.request
    url, token = os.environ.get("LENNART_SERVER_URL", "").rstrip("/"), os.environ.get("LENNART_DEVICE_TOKEN", "")
    if not url or not token:
        raise SystemExit("LENNART_SERVER_URL och LENNART_DEVICE_TOKEN saknas. Kör först: set -a; . ~/.config/lennart/.env; set +a")
    req = urllib.request.Request(f"{url}/api/device/clip-labels",
                                 headers={"Authorization": f"Bearer {token}", "User-Agent": "lennart-pi"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read())["labels"]


def frame_verdict(j: dict) -> str:
    if j["squirrel_ok"]:
        return "ekorre"
    if j["other_ok"]:
        return j["other_group"]
    return "människa" if j["person"] else "tomt"


def clip_verdict(frames: list[str]) -> str:
    """Som vakten: två bilder i rad krävs. Ekorre går före allt annat."""
    for wanted in ("ekorre", "fågel", "annat djur", "människa"):
        if any(a == b == wanted for a, b in zip(frames, frames[1:])):
            return wanted
    return "tomt"


def evaluate(args) -> int:
    import json
    labels = {k: TRUTH[v] for k, v in fetch_labels().items() if v in TRUTH}
    clip_dir = Path.home() / "lennart-data" / "clips"
    clips = [(clip_dir / f"{cid}.mp4", truth) for cid, truth in sorted(labels.items()) if (clip_dir / f"{cid}.mp4").exists()]
    if args.limit:
        clips = clips[-args.limit:]
    print(f"{len(labels)} märkta klipp på servern, {len(clips)} finns kvar på stationen.")
    if not clips:
        print("Märk klipp i klipparkivet (lennart.cam/admin/klipp) och kör igen.")
        return 1
    import settings_backup
    saved = settings_backup.load() or {}
    base = {k: saved.get(k, d) for k, d in (("guard_squirrel_pct", 50), ("guard_other_pct", 45),
                                            ("recog_roi_x1", 0), ("recog_roi_y1", 0), ("recog_roi_x2", 1000), ("recog_roi_y2", 1000))}
    roi = roi_of(base)
    # Metoderna som jämförs. Varje bild körs genom modellen en gång per synfält (hela bilden och området).
    methods = [("Toppklass", "hel", {"recog_method": "topp"})]
    for pct in (15, 25, 35):
        methods.append((f"Ekorrpoäng {pct} %", "hel", {"recog_method": "ekorrpoang", "recog_squirrel_min_pct": pct}))
    if roi is not None:
        methods += [(f"{name} + område", "område", cfg) for name, _, cfg in list(methods)]
    detector = Detector(threads=2)
    print(f"Modell: {MODEL_PATH.name}. Område runt skålen: {'inget' if roi is None else roi}. "
          f"En bild per {args.every:g} s.\n")
    results = {name: [] for name, _, _ in methods}
    rows, times, cat_hits, squirrel_frames = [], [], 0, 0
    for path, truth in clips:
        per_method = {name: [] for name, _, _ in methods}
        for rgb in video_frames(path, args.every):
            views = {"hel": None, "område": roi} if roi is not None else {"hel": None}
            found_by_view = {}
            for view, r in views.items():
                started = time.perf_counter()
                found_by_view[view] = detector.detect(rgb, roi=r)
                times.append((time.perf_counter() - started) * 1000)
            if truth == "ekorre":
                top = max(found_by_view["hel"], key=lambda d: d["score"], default=None)
                if top is not None:
                    squirrel_frames += 1
                    cat_hits += top["class"] == "Cat"
            for name, view, cfg in methods:
                per_method[name].append(frame_verdict(judge(found_by_view[view], {**base, **cfg})))
        row = {"klipp": path.stem, "märkt": truth}
        for name, _, _ in methods:
            verdict = clip_verdict(per_method[name])
            results[name].append((truth, verdict))
            row[name] = verdict
        rows.append(row)
        print(f"{path.stem} ({truth}): " + " · ".join(f"{n}: {row[n]}" for n, _, _ in methods))

    print("\nResultat per metod (klipp):")
    for name, _, _ in methods:
        pairs = results[name]
        right = sum(t == v for t, v in pairs)
        sq_total = sum(t == "ekorre" for t, _ in pairs)
        sq_found = sum(t == v == "ekorre" for t, v in pairs)
        wrong_nut = sum(t != "ekorre" and v == "ekorre" for t, v in pairs)
        print(f"  {name:28} rätt {right}/{len(pairs)} · ekorrar hittade {sq_found}/{sq_total}"
              f" · fel nöt (inte ekorre men nöt) {wrong_nut}")
    if squirrel_frames:
        print(f"\nI ekorrklippen var modellens säkraste ruta en katt i {cat_hits} av {squirrel_frames} bilder.")
    if times:
        t = np.array(times)
        print(f"Tid per bild och synfält: median {np.median(t):.0f} ms ({len(t)} körningar)")
    out = args.csv.with_name("utvardering.csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Varje klipp sparades i {out}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Testa objektdetekteringen på klipp eller bilder.")
    parser.add_argument("files", nargs="*", type=Path, help="MP4- eller bildfiler. Standard: klippen på Pi:n.")
    parser.add_argument("--limit", type=int, default=0, help="bara de N senaste klippen")
    parser.add_argument("--every", type=float, default=0.5, help="sekunder mellan bilderna som testas (standard 0,5)")
    parser.add_argument("--csv", type=Path, default=Path.home() / "lennart-data" / "detektering-test.csv")
    parser.add_argument("--eval", action="store_true",
                        help="jämför vaktens metoder på klippen som är märkta i klipparkivet på lennart.cam")
    args = parser.parse_args()
    if args.eval:
        if args.every == 0.5:
            args.every = 1.0          # en bild per sekund, som vakten
        return evaluate(args)

    files = args.files or sorted((Path.home() / "lennart-data" / "clips").glob("*.mp4"))
    if args.limit:
        files = files[-args.limit:]
    if not files:
        print("Inga filer att testa.")
        return 1

    detector = Detector()
    print(f"Modell: {MODEL_PATH.name}, {len(detector.names)} klasser. Testar {len(files)} filer.\n")
    rows, times = [], []
    for path in files:
        frames = [np.asarray(Image.open(path).convert("RGB"))] if path.suffix.lower() in (".jpg", ".jpeg", ".png") \
            else video_frames(path, args.every)
        best: dict[str, float] = {}          # högsta sannolikhet per grupp i hela klippet
        top: dict[str, float] = {}           # högsta sannolikhet per klass
        n = 0
        for rgb in frames:
            started = time.perf_counter()
            found = detector.detect(rgb)
            times.append((time.perf_counter() - started) * 1000)
            n += 1
            for d in found:
                if d["group"]:
                    best[d["group"]] = max(best.get(d["group"], 0), d["score"])
                top[d["class"]] = max(top.get(d["class"], 0), d["score"])
        classes = ", ".join(f"{c} {s:.2f}" for c, s in sorted(top.items(), key=lambda kv: -kv[1])[:4]) or "inget"
        print(f"{path.stem}: {n} bilder · ekorre {best.get('ekorre', 0):.2f} · fågel {best.get('fågel', 0):.2f}"
              f" · människa {best.get('människa', 0):.2f} · annat djur {best.get('annat djur', 0):.2f} · {classes}")
        rows.append({"klipp": path.stem, "bilder": n, **{g: round(best.get(g, 0), 3) for g in GROUPS},
                     "klasser": classes})

    if times:
        t = np.array(times)
        print(f"\nTid per bild: median {np.median(t):.0f} ms, snabbast {t.min():.0f} ms, långsammast {t.max():.0f} ms"
              f" ({len(t)} bilder)")
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with open(args.csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Resultatet sparades i {args.csv}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
