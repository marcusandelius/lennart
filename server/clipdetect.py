"""Testa igenkänningen på ett klipp i klippbiblioteket, på servern.

Admin väljer modell i klippets spelare och trycker Kör igenkänning. Servern plockar ut två
bilder per sekund ur klippet med ffmpeg, kör modellen och sparar fynden med tiden i klippet.
Sidan ritar rutorna ovanpå videon medan den spelar, även medan resten räknas.

Modellen och beslutsregeln är desamma som på stationen: detect.py är en kopia av pi/detect.py
(håll dem lika). Modellfilerna hämtas från det publika repot första gången de behövs och
kontrolleras med SHA-256, så att de inte behöver ligga två gånger i repot.

Allt körs i bakgrunden, ett klipp i taget, så att servern inte tyngs. Resultatet sparas i
DATA_DIR/clipdetect och visas direkt nästa gång.
"""

import hashlib
import json
import os
import threading
import time
import urllib.request
from pathlib import Path

EVERY_S = 0.5            # två bilder per sekund
THREADS = 4              # servern delas med annat, så modellen får fyra trådar
MODEL_BASE = os.environ.get("LENNART_MODEL_BASE",
                            "https://raw.githubusercontent.com/marcusandelius/lennart/main/pi/models")
# Modellerna som kan testas, med kontrollsummor (samma som i docs/igenkanning.md).
MODELS = {
    "yolov8n-oiv7": "33b2922ca0018e3051208e59d1eb9592aaf133d033f7b380bc2572b3ac62d785",
    "yolov8s-oiv7": "2ae14f0423eecbef25a7d3814f5922a18812319610aec34432cb52ea20bd6f5a",
}
# Ekorrkollens klassificerare (detect.SquirrelCheck), hämtas och kontrolleras som modellerna ovan.
CHECK_NAME = "mobilenetv2-12"
CHECK_SHA256 = "c0c3f76d93fa3fd6580652a45618618a220fced18babf65774ed169de0432ad5"
# Metoderna som vakten kan använda, för en sammanfattning av vad den hade beslutat.
RULES = (("Toppklass", {"recog_method": "topp"}),
         ("Ekorrpoäng 25 %", {"recog_method": "ekorrpoang", "recog_squirrel_min_pct": 25}),
         ("Ekorrkoll 25 %", {"recog_method": "ekorrkoll", "recog_squirrel_min_pct": 25}))


class ClipDetector:
    def __init__(self, data_dir: str, clip_path) -> None:
        self.dir = Path(data_dir) / "clipdetect"
        self.model_dir = Path(data_dir) / "models"
        self.clip_path = clip_path          # clip_path(id, ".mp4") ger klippets fil
        self.lock = threading.Lock()
        self.jobs: dict[tuple, dict] = {}
        self.queue: list[tuple] = []
        self.detectors: dict[str, object] = {}
        self._wake = threading.Event()
        threading.Thread(target=self._run, name="klipptest", daemon=True).start()

    def available(self) -> tuple[bool, str]:
        try:
            import numpy  # noqa: F401
            import onnxruntime  # noqa: F401
            from PIL import Image  # noqa: F401
        except ImportError as e:
            return False, f"Servern saknar {e.name}. Den behöver byggas om med den nya Dockerfile."
        return True, ""

    def _file(self, clip_id: str, model: str) -> Path:
        return self.dir / f"{clip_id}-{model}.json"

    def start(self, clip_id: str, model: str) -> dict:
        if model not in MODELS:
            raise ValueError("Okänd modell")
        ok, why = self.available()
        if not ok:
            raise ValueError(why)
        key = (clip_id, model)
        with self.lock:
            if key in self.jobs and self.jobs[key]["status"] in ("väntar", "räknar"):
                return self.status(clip_id, model)
            if self._file(clip_id, model).exists():
                return self.status(clip_id, model)
            self.jobs[key] = {"status": "väntar", "progress": 0.0, "frames": [], "error": "", "started": time.time()}
            self.queue.append(key)
        self._wake.set()
        return self.status(clip_id, model)

    def status(self, clip_id: str, model: str, since: int = 0) -> dict:
        key = (clip_id, model)
        job = self.jobs.get(key)
        if job is None:
            path = self._file(clip_id, model)
            if not path.exists():
                return {"status": "inte körd"}
            try:
                job = json.loads(path.read_text())
            except (OSError, ValueError):
                return {"status": "inte körd"}
            self.jobs[key] = job
        out = {k: v for k, v in job.items() if k != "frames"}
        out["frames"] = job["frames"][since:]
        out["total_frames"] = len(job["frames"])
        if job["status"] in ("väntar",):
            with self.lock:
                out["queue_position"] = self.queue.index(key) + 1 if key in self.queue else 0
        return out

    # ---------- arbetet ----------

    def _fetch(self, name: str, sha256: str) -> Path:
        """Modellfilen i DATA_DIR/models, hämtad från repot om den saknas eller inte stämmer med kontrollsumman."""
        self.model_dir.mkdir(parents=True, exist_ok=True)
        path = self.model_dir / f"{name}.onnx"
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != sha256:
            tmp = path.with_suffix(".part")
            with urllib.request.urlopen(f"{MODEL_BASE}/{name}.onnx", timeout=120) as resp, open(tmp, "wb") as f:
                while chunk := resp.read(1 << 20):
                    f.write(chunk)
            if hashlib.sha256(tmp.read_bytes()).hexdigest() != sha256:
                tmp.unlink(missing_ok=True)
                raise RuntimeError("Modellfilen stämmer inte med kontrollsumman")
            os.replace(tmp, path)
            print(f"Klipptest: hämtade {path.name}", flush=True)
        return path

    def _checker(self):
        """Ekorrkollen. Går den inte att hämta räknas metoden utan klassificeraren."""
        if "check" not in self.detectors:
            try:
                from detect import SquirrelCheck
                self.detectors["check"] = SquirrelCheck(self._fetch(CHECK_NAME, CHECK_SHA256), threads=THREADS)
            except Exception as e:
                print(f"Klipptest: ekorrkollen kunde inte laddas: {type(e).__name__}: {e}", flush=True)
                self.detectors["check"] = None
        return self.detectors["check"]

    def _model(self, name: str):
        if name in self.detectors:
            return self.detectors[name]
        from detect import Detector
        self.model_dir.mkdir(parents=True, exist_ok=True)
        path = self.model_dir / f"{name}.onnx"
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != MODELS[name]:
            tmp = path.with_suffix(".part")
            with urllib.request.urlopen(f"{MODEL_BASE}/{name}.onnx", timeout=120) as resp, open(tmp, "wb") as f:
                while chunk := resp.read(1 << 20):
                    f.write(chunk)
            if hashlib.sha256(tmp.read_bytes()).hexdigest() != MODELS[name]:
                tmp.unlink(missing_ok=True)
                raise RuntimeError("Modellfilen stämmer inte med kontrollsumman")
            os.replace(tmp, path)
            print(f"Klipptest: hämtade {path.name}", flush=True)
        self.detectors[name] = Detector(path, threads=THREADS)
        return self.detectors[name]

    def _run(self) -> None:
        while True:
            self._wake.wait()
            with self.lock:
                if not self.queue:
                    self._wake.clear()
                    continue
                key = self.queue.pop(0)
            clip_id, model = key
            job = self.jobs[key]
            job["status"] = "räknar"
            try:
                self._process(clip_id, model, job)
                job["status"] = "klar"
                self.dir.mkdir(parents=True, exist_ok=True)
                tmp = self._file(clip_id, model).with_suffix(".tmp")
                tmp.write_text(json.dumps(job))
                os.replace(tmp, self._file(clip_id, model))
            except Exception as e:
                job["status"] = "fel"
                job["error"] = f"{type(e).__name__}: {e}"[:300]
                print(f"Klipptest {clip_id} med {model} misslyckades: {job['error']}", flush=True)

    def _process(self, clip_id: str, model: str, job: dict) -> None:
        import subprocess
        from detect import as_squirrels, clip_verdict, frame_verdict, judge, video_frames
        from sightings import swedish
        detector = self._model(model)
        path = self.clip_path(clip_id, ".mp4")
        try:
            duration = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                             "-of", "csv=p=0", str(path)], capture_output=True, text=True,
                                            timeout=20).stdout.strip() or 0)
        except (ValueError, subprocess.SubprocessError):
            duration = 0.0
        verdicts = {name: [] for name, _ in RULES}
        times = []
        for i, rgb in enumerate(video_frames(path, EVERY_S)):
            started = time.perf_counter()
            found = detector.detect(rgb)
            checker = self._checker()
            frame_check = checker.check(rgb, found) if checker is not None else 0.0   # sätter d["check"] på djurrutorna
            times.append(time.perf_counter() - started)
            h, w = rgb.shape[:2]
            items = [{"class": d["class"], "label": swedish(d["class"], d["group"]), "group": d["group"], "score": d["score"], "squirrel": max(d.get("squirrel", 0.0), d.get("check", 0.0)),
                      "box": [round(d["box"][0] / w, 4), round(d["box"][1] / h, 4),
                              round(d["box"][2] / w, 4), round(d["box"][3] / h, 4)]} for d in found[:20]]
            # ffmpeg:s fps-filter tar bilden mitt i varje intervall.
            job["frames"].append({"t": round((i + 0.5) * EVERY_S, 2), "items": items})
            for name, cfg in RULES:
                if cfg["recog_method"] == "ekorrkoll":
                    marked = [dict(d) for d in found]
                    as_squirrels(marked, cfg)
                    verdicts[name].append(frame_verdict(judge(marked, cfg, frame_check)))
                else:
                    verdicts[name].append(frame_verdict(judge(found, cfg)))
            if duration:
                job["progress"] = min(0.99, (i + 1) * EVERY_S / duration)
        job["progress"] = 1.0
        job["seconds_per_frame"] = round(sum(times) / len(times), 3) if times else None
        # Vad vakten hade beslutat med varje metod: två av tre bilder i följd, som på stationen (där tittar den en gång i sekunden).
        job["verdicts"] = {name: clip_verdict(v[::2]) for name, v in verdicts.items()}
