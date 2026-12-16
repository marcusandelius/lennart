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

MODEL_DIR = Path(__file__).parent / "models"
MODEL_PATH = Path(os.environ.get("LENNART_MODEL", MODEL_DIR / "yolov8n-oiv7.onnx"))


def model_path(name: str) -> Path:
    """Sökvägen till en modell som valts i adminvyn, t.ex. "yolov8s-oiv7". Okänd eller saknad: standardmodellen."""
    path = MODEL_DIR / f"{name}.onnx"
    return path if name.replace("-", "").isalnum() and path.exists() else MODEL_PATH
INPUT_SIZE = 640
CONF_THRESHOLD = 0.25   # lägsta sannolikhet för att en ruta ska räknas
IOU_THRESHOLD = 0.45    # så mycket två rutor får överlappa innan den svagare kastas
SQUIRREL_KEEP = 0.10    # rutor där ekorren har minst så här mycket behålls, även om en annan klass vann

# ---------- Ekorrkoll: en andra bedömning (metoden "ekorrkoll", sedan 2026-11-29) ----------
# En liten bildklassificerare (MobileNetV2, ImageNet, från ONNX Model Zoo, Apache-2.0) tittar på
# djurens rutor, på hela bilden och på bildens mitt, och ger en egen ekorrpoäng. Den hittar ofta
# ekorrar som YOLO är osäker på eller tar för blomkrukor.
CHECK_MODEL = MODEL_DIR / "mobilenetv2-12.onnx"
# ImageNet-klasser som räknas som ekorre: fox squirrel (335) och wood rabbit (330), som klassificeraren
# ofta blandar ihop med ekorrar. Kaniner har inte setts vid stationen [antagande].
CHECK_CLASSES = (335, 330)
CHECK_FRAME_MIN = 0.50  # utan djurruta från YOLO måste klassificeraren vara så här säker på hela bilden eller mitten
# Rutor som räknas som ekorre med ekorrkoll: det har aldrig kommit hundar eller katter till stationen
# (Marcus 2026-11-29), så tror modellen att det är en katt är det nog Lennart.
CANDIDATES = {"Cat", "Dog", "Animal", "Mammal"}
# Men 15 och 16 december 2026 kom en svart katt, och kamera 2 släppte in den två gånger (besök 0243 och 0269).
# Lennart är rödbrun. En kandidatruta där minst DARK_MAX av bildpunkterna är nästan svarta (ljusstyrka under
# DARK_VALUE av 255) räknas därför inte som ekorre utan som annat djur. Provat på 25 rutor med katten (minst 37 %
# mörkt) och 434 rutor med Lennart ur 29 besök med båda kamerorna (högst 19 %, utom en suddig närbild med 40 %).
DARK_VALUE = 39         # under 39 av 255, ungefär 15 %
DARK_MAX = 0.30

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

    def detect(self, rgb: np.ndarray, conf: float = CONF_THRESHOLD) -> list[dict]:
        """Hitta objekt i en RGB-bild (höjd × bredd × 3). Rutorna anges i bildens egna bildpunkter.

        Varje ruta får också "squirrel": ekorrens egen poäng i rutan, även när en annan klass vann.
        Modellen tror ofta att ekorren är en katt, men ger ändå ekorren en del av poängen.
        """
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


class SquirrelCheck:
    """Ekorrkoll: klassificeraren som ger en andra ekorrpoäng. Se CHECK_MODEL ovan."""

    MEAN = np.array([0.485, 0.456, 0.406], np.float32)
    STD = np.array([0.229, 0.224, 0.225], np.float32)

    def __init__(self, path: Path = CHECK_MODEL, threads: int | None = None) -> None:
        import onnxruntime as ort
        options = ort.SessionOptions()
        if threads:
            options.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name

    def _score(self, crop: Image.Image) -> float:
        a = (np.asarray(crop.convert("RGB").resize((224, 224), Image.BILINEAR), np.float32) / 255 - self.MEAN) / self.STD
        z = self.session.run(None, {self.input_name: a.transpose(2, 0, 1)[None]})[0][0]
        p = np.exp(z - z.max())
        p /= p.sum()
        return round(float(sum(p[i] for i in CHECK_CLASSES)), 3)

    def check(self, rgb: np.ndarray, found: list[dict]) -> float:
        """Ge varje djurruta (utom fåglar) en ekorrpoäng i d["check"]. Returnerar den högsta poängen för
        hela bilden och bildens mitt (75 %), som fångar ekorrar som YOLO inte ritat någon ruta runt."""
        image = Image.fromarray(rgb)
        w, h = image.size
        for d in found:
            if d["class"] in CANDIDATES:
                d["dark"] = dark_share(rgb, d["box"])
            if d["group"] in ("ekorre", "annat djur") or d["class"] in CANDIDATES:
                x1, y1, x2, y2 = d["box"]
                mx, my = (x2 - x1) * 0.1, (y2 - y1) * 0.1
                box = (max(0, int(x1 - mx)), max(0, int(y1 - my)), min(w, int(x2 + mx)), min(h, int(y2 + my)))
                if box[2] - box[0] >= 16 and box[3] - box[1] >= 16:
                    d["check"] = self._score(image.crop(box))
        side = int(min(w, h) * 0.75)
        middle = image.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
        return max(self._score(image), self._score(middle))


def dark_share(rgb: np.ndarray, box) -> float:
    """Andelen nästan svarta bildpunkter i rutan (0–1). Hög för den svarta katten, låg för rödbruna Lennart."""
    h, w = rgb.shape[:2]
    x1, y1, x2, y2 = (int(round(v)) for v in box)
    crop = rgb[max(0, y1):min(h, y2), max(0, x1):min(w, x2)]
    if crop.size == 0:
        return 0.0
    return round(float((crop.max(axis=2) < DARK_VALUE).mean()), 3)


def squirrel_score(d: dict, method: str) -> float:
    """Hur mycket en ruta räknas som ekorre med metoden."""
    own = d.get("squirrel", d["score"] if d["group"] == "ekorre" else 0.0)
    if method != "ekorrkoll":
        return own
    # Katt, hund och allmänna djur räknas som ekorre, utom när rutan är mörk som den svarta katten (2026-12-16).
    candidate = d["score"] if d["class"] in CANDIDATES and d.get("dark", 0.0) < DARK_MAX else 0.0
    return max(own, d.get("check", 0.0), candidate)


def as_squirrels(found: list[dict], cfg: dict) -> None:
    """Med ekorrkoll: rutor som räknas som ekorre visas som ekorre (LENNART · EKORRE) på lennart.cam
    och i loggen, med den poäng som avgjorde. Modellens egen gissning sparas i "seen_as"."""
    if cfg.get("recog_method", "ekorrkoll") != "ekorrkoll":
        return
    least = cfg.get("recog_squirrel_min_pct", 25) / 100
    for d in found:
        sq = squirrel_score(d, "ekorrkoll")
        if sq >= least and d["group"] != "ekorre":
            d["seen_as"] = d["class"]
            d.update({"class": "Squirrel", "group": "ekorre", "score": round(sq, 3), "squirrel": round(sq, 3)})
        elif d["group"] == "ekorre":
            d["score"] = d["squirrel"] = round(max(d["score"], sq), 3)


def judge(found: list[dict], cfg: dict, frame_check: float = 0.0) -> dict:
    """Vad en titt betyder för vakten, enligt metoden i adminvyn. Används av guard.py och av utvärderingen.

    - "topp": en ruta räknas som ekorre bara om modellens högsta klass är Squirrel (som från början).
    - "ekorrpoang": ekorrens egen poäng i varje ruta räknas, även när till exempel katt vann.
      En sådan ruta räknas då inte heller som "annat djur", så den ger aldrig ACCESS DENIED.
    - "ekorrkoll": som ekorrpoäng, men även klassificerarens poäng (SquirrelCheck, frame_check för hela
      bilden och mitten) räknas, och katt, hund och allmänna djurrutor räknas som ekorre.
    """
    method = cfg.get("recog_method", "ekorrkoll")
    squirrel_min = (cfg.get("recog_squirrel_min_pct", 25) if method in ("ekorrpoang", "ekorrkoll")
                    else cfg.get("guard_squirrel_pct", 50)) / 100
    best: dict[str, float] = {}
    squirrel = frame_check if method == "ekorrkoll" and frame_check >= CHECK_FRAME_MIN else 0.0
    for d in found:
        if method in ("ekorrpoang", "ekorrkoll"):
            sq = squirrel_score(d, method)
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


def clip_verdict(frames: list[str], need: int = 2, window: int = 3) -> str:
    """Som vakten: samma sak i två av tre bilder i följd (guard.py). Ekorre går före allt annat."""
    for wanted in ("ekorre", "fågel", "annat djur", "människa"):
        if any(frames[max(0, i - window + 1):i + 1].count(wanted) >= need for i in range(len(frames))):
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
    base = {k: saved.get(k, d) for k, d in (("guard_squirrel_pct", 50), ("guard_other_pct", 45))}
    # Metoderna som jämförs. Varje bild körs genom modellen en gång, och alla metoder bedömer samma fynd.
    rules = [("Toppklass", {"recog_method": "topp"})]
    for pct in (15, 25, 35):
        rules.append((f"Ekorrpoäng {pct} %", {"recog_method": "ekorrpoang", "recog_squirrel_min_pct": pct}))
    # Varje modell körs på varje bild en gång, och alla metoder bedömer samma fynd.
    names = [m.strip() for m in args.modeller.split(",") if m.strip()]
    detectors = {}
    for name in names:
        path = MODEL_DIR / f"{name}.onnx"
        if path.exists():
            detectors[name] = Detector(path, threads=2)
        else:
            print(f"Modellen {name} finns inte i {MODEL_DIR}, hoppar över den.")
    short = {name: name.replace("-oiv7", "") for name in detectors}
    methods = [(f"{short[m]} {r}" if len(detectors) > 1 else r, m, cfg) for m in detectors for r, cfg in rules]
    print(f"Modeller: {', '.join(detectors)}. En bild per {args.every:g} s.\n")
    results = {name: [] for name, _, _ in methods}
    rows, times, cat_hits, squirrel_frames = [], {m: [] for m in detectors}, {m: 0 for m in detectors}, 0
    for path, truth in clips:
        per_method = {name: [] for name, _, _ in methods}
        for rgb in video_frames(path, args.every):
            found_by_model = {}
            for m, det in detectors.items():
                started = time.perf_counter()
                found_by_model[m] = det.detect(rgb)
                times[m].append((time.perf_counter() - started) * 1000)
                if truth == "ekorre":
                    top = max(found_by_model[m], key=lambda d: d["score"], default=None)
                    cat_hits[m] += top is not None and top["class"] == "Cat"
            if truth == "ekorre":
                squirrel_frames += 1
            for name, m, cfg in methods:
                per_method[name].append(frame_verdict(judge(found_by_model[m], {**base, **cfg})))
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
    print()
    for m in detectors:
        if squirrel_frames:
            print(f"{m}: i ekorrklippen var den säkraste rutan en katt i {cat_hits[m]} av {squirrel_frames} bilder.")
        if times[m]:
            print(f"{m}: tid per bild median {np.median(np.array(times[m])):.0f} ms")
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
    parser.add_argument("--modeller", default="yolov8n-oiv7,yolov8s-oiv7",
                        help="modeller att jämföra med --eval, kommaseparerade (filer i models/)")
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
