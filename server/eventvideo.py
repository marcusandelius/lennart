"""Ett videoklipp till varje händelse i loggen, från båda kamerorna om båda var igång.

När stationen skickar en händelse (events.py) väntar servern tills videon efter händelsen har
kommit in, och klipper sedan ut [händelsen − PRE_S, händelsen + POST_S] ur:

- **kamera 1**: stationens HLS-bitar, som servern har i minnet (hls.py). Bitarnas tider är stationens
  klocka när bilden togs, samma klocka som händelsen.
- **kamera 2**: bitarna från webbkameran, som servern sparar de senaste tio minuterna av (cam2.py).
  Deras tider är serverns klocka när biten blev klar, alltså lite efter bilden, så där tas lite mer med.

Bitarna sätts ihop med ffmpeg utan omkodning till en MP4 per kamera (DATA_DIR/events/<id>-cam1.mp4
och <id>-cam2.mp4). Kamera 2 får dessutom en lätt kopia i 360p (<id>-cam2s.mp4) för den lilla bilden i
hörnet (2026-12-01). Den görs ur samma fil med samma bilder och tider, bara mindre, så att den går i takt
med kamera 1 precis som originalet. Originalet i 720p används när kamera 2 är den stora bilden. Människor är redan suddade i videon om inställningen är på (stationen och
cam2_blur). Klippen sparas för alltid: inga klipp tas bort från loggen (Marcus 2026-12-11). Förut sparades bara
de 150 senaste, och klippen från 30 november och början av 1 december raderades så.
"""

import json
import shutil
import subprocess
import threading
import time
from pathlib import Path

PRE_S = 5.0          # så här långt före händelsen
POST_S = 15.0        # och efter (luckan står öppen 20 s, nöten och Lennart syns i början)
CAM2_EXTRA_S = 5.0   # kamera 2:s klockslag ligger ca 4,8 s efter bilden (CAM2_LAG_S i cam2.py), så bitarna väntas in
WAIT_EXTRA_S = 6.0   # bitarna kommer in några sekunder efter att de spelats in
# Kamera 1:s bitar kan komma upp till 20 s sent när uppladdningen inte hinner med (MAX_AGE_S i
# pi/stream.py). Då väntar klippet in dem, högst så här länge efter händelsens slut (2026-11-30).
CAM1_WAIT_MAX_S = 40.0
CAMS = ("cam1", "cam2")
RESTORE_DIR = Path(__file__).resolve().parent / "aterstall"   # klipp som läggs tillbaka, se _restore


class EventVideos:
    def __init__(self, store, hls, cam2) -> None:
        self.store = store           # events.EventStore
        self.hls = hls               # hls.HlsRelay
        self.cam2 = cam2             # cam2.Cam2
        self.dir: Path = store.dir

        # Kamera 2:s bild till loggens kort, för händelser som fick klipp innan bilden fanns (2026-11-30).
        threading.Thread(target=self._backfill_images, name="händelsebilder", daemon=True).start()
        # Klipp som raderades av den gamla gränsen på 150 händelser läggs tillbaka (2026-12-11).
        threading.Thread(target=self._restore, name="återställ-klipp", daemon=True).start()
        # Den lätta kopian av kamera 2 för äldre händelser (2026-12-01).
        threading.Thread(target=self._backfill_small, name="kamera2-kopior", daemon=True).start()

    def _restore(self) -> None:
        """Lägg tillbaka klipp ur server/aterstall/ för händelser som saknar klipp (2026-12-11).

        Den gamla gränsen på 150 händelser raderade klippen från 29 november till 1 december. Sju besök
        fanns kvar med båda kamerorna i nedladdningar som gjordes när synken felsöktes, tillsammans med
        klippens starttider. Bara händelser som finns och helt saknar klipp får dem, så inget skrivs över.
        Kamera 2:s starttider är redan rättade för fördröjningen och märks därför med "lag"."""
        try:
            todo = json.loads((RESTORE_DIR / "manifest.json").read_text())
        except (OSError, ValueError):
            return
        done = 0
        for item in todo:
            eid, videos = item.get("id", ""), item.get("videos") or {}
            with self.store.lock:
                e = self.store.by_id.get(eid)
                if e is None or e.get("videos") or not videos:
                    continue
            if not all((RESTORE_DIR / f"{eid}-{cam}.mp4").exists() for cam in videos):
                continue
            try:
                for cam in videos:
                    tmp = self.dir / f"{eid}-{cam}.mp4.tmp"
                    shutil.copyfile(RESTORE_DIR / f"{eid}-{cam}.mp4", tmp)
                    tmp.replace(self.dir / f"{eid}-{cam}.mp4")
            except OSError as err:
                print(f"Återställ klipp {eid}: {type(err).__name__}: {err}", flush=True)
                continue
            self.store.set_videos(eid, {cam: dict(v) for cam, v in videos.items()})
            if "cam2" in videos:
                self._small(eid)
                if not e.get("img2"):
                    self._cam2_image(eid, e["t"], videos["cam2"]["start"])
            done += 1
        if done:
            print(f"Händelsevideo: klippen återställda för {done} händelser", flush=True)

    def _backfill_small(self) -> None:
        time.sleep(20)
        with self.store.lock:
            todo = [e["id"] for e in self.store.events if (e.get("videos") or {}).get("cam2") and not e["videos"]["cam2"].get("small")]
        made = sum(1 for eid in todo if self._small(eid))
        if made:
            print(f"Händelsevideo: lätt kopia av kamera 2 gjord för {made} äldre händelser", flush=True)

    def _small(self, eid: str) -> bool:
        """Gör den lätta kopian av kamera 2: 360p, samma bilder och tider som originalet (bara omskalad),
        en nyckelbild i sekunden så att den lilla bilden kan hoppa exakt när den hålls i takt."""
        src, out, tmp = (self.dir / f"{eid}-cam2{x}.mp4" for x in ("", "s", "s.tmp"))
        if not src.exists():
            return False
        try:
            subprocess.run(["nice", "-n", "10", "ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(src), "-map", "0:v:0",
                            "-vf", "scale=-2:360", "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-g", "10", "-keyint_min", "10",
                            "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-profile:v", "main", "-an", "-movflags", "+faststart",
                            "-y", str(tmp)], check=True, timeout=180)
            tmp.replace(out)
        except (OSError, subprocess.SubprocessError) as e:
            tmp.unlink(missing_ok=True)
            print(f"Händelsevideo {eid}: den lätta kopian av kamera 2 gick inte att göra: {type(e).__name__}", flush=True)
            return False
        return self.store.set_small(eid)

    def _backfill_images(self) -> None:
        time.sleep(5)
        with self.store.lock:
            todo = [(e["id"], e["t"], e["videos"]["cam2"]["start"]) for e in self.store.events
                    if (e.get("videos") or {}).get("cam2") and not e.get("img2") and e.get("img")
                    # ärenden i efterhand ur kamera 2 (efterhand.py): huvudbilden är redan kamera 2:s
                    and not (e.get("late") and e.get("via") == "cam2")]
        made = sum(1 for eid, t, start in todo if self._cam2_image(eid, t, start))
        if made:
            print(f"Händelsebilder: kamera 2:s bild gjord för {made} äldre händelser", flush=True)

    def _cam2_image(self, eid: str, t: float, start: float) -> bool:
        """Ta kamera 2:s bild i beslutets ögonblick ur klippet."""
        clip = self.dir / f"{eid}-cam2.mp4"
        if not clip.exists():
            return False
        try:
            jpeg = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, t - start):.2f}", "-i", str(clip),
                                   "-frames:v", "1", "-vf", "scale=480:-2", "-q:v", "5", "-f", "image2", "-c:v", "mjpeg", "pipe:1"],
                                  capture_output=True, timeout=60).stdout
        except (OSError, subprocess.TimeoutExpired):
            return False
        if not jpeg:
            return False
        full = None
        if self.store.wants_cam2_face(eid):
            # Affischen i Efterlysta görs ur kamera 2:s bild i full storlek (events.set_cam2_image, 2026-12-14).
            try:
                full = subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{max(0.0, t - start):.2f}", "-i", str(clip),
                                       "-frames:v", "1", "-q:v", "3", "-f", "image2", "-c:v", "mjpeg", "pipe:1"],
                                      capture_output=True, timeout=60).stdout or None
            except (OSError, subprocess.TimeoutExpired):
                full = None
        self.store.set_cam2_image(eid, jpeg, full)
        return True

    def schedule(self, eid: str, t: float) -> None:
        threading.Thread(target=self._make, args=(eid, t), name="händelsevideo", daemon=True).start()

    # ---------- arbetet ----------

    def _make(self, eid: str, t: float) -> None:
        time.sleep(max(0.0, t + POST_S + CAM2_EXTRA_S + WAIT_EXTRA_S - time.time()))
        deadline = t + POST_S + CAM1_WAIT_MAX_S
        while not self._cam1_complete(t) and time.time() < deadline:
            time.sleep(2)
        videos = {}
        for cam, make in (("cam1", self._cam1), ("cam2", self._cam2)):
            try:
                info = make(eid, t)
                if info:
                    videos[cam] = info
            except Exception as e:
                print(f"Händelsevideo {eid} {cam}: {type(e).__name__}: {e}", flush=True)
        if videos:
            self.store.set_videos(eid, videos)
            if "cam2" in videos:
                self._small(eid)
                self._cam2_image(eid, t, videos["cam2"]["start"])
            print(f"Händelsevideo {eid}: {', '.join(f'{c} {v['dur']:.0f} s' for c, v in videos.items())}", flush=True)
        else:
            print(f"Händelsevideo {eid}: ingen video fanns för händelsen", flush=True)

    def _concat(self, eid: str, cam: str, files: list[Path]) -> Path:
        """Sätt ihop bitarna till en MP4 utan omkodning. Spelas direkt i webbläsaren (faststart)."""
        out = self.dir / f"{eid}-{cam}.mp4"
        tmp = self.dir / f"{eid}-{cam}.tmp.mp4"
        listing = self.dir / f"{eid}-{cam}.txt"
        listing.write_text("".join(f"file '{f.as_posix()}'\n" for f in files))
        try:
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                            "-c", "copy", "-an", "-movflags", "+faststart", "-y", str(tmp)], check=True, timeout=120)
            tmp.replace(out)
        finally:
            listing.unlink(missing_ok=True)
            tmp.unlink(missing_ok=True)
        return out

    def _cam1_complete(self, t: float) -> bool:
        """Har kamera 1:s bitar fram till händelsens slut kommit in?"""
        with self.hls.lock:
            return any(s["start"] + s["duration"] >= t + POST_S for s in self.hls.segments)

    def _cam1(self, eid: str, t: float) -> dict | None:
        with self.hls.lock:
            have = list(self.hls.segments)
        segs = [s for s in have if s["start"] + s["duration"] > t - PRE_S and s["start"] < t + POST_S]
        if not segs:
            span = (f"{time.strftime('%H:%M:%S', time.localtime(have[0]['start']))}–"
                    f"{time.strftime('%H:%M:%S', time.localtime(have[-1]['start'] + have[-1]['duration']))}") if have else "tom"
            print(f"Händelsevideo {eid} cam1: inga bitar för {time.strftime('%H:%M:%S', time.localtime(t - PRE_S))}–"
                  f"{time.strftime('%H:%M:%S', time.localtime(t + POST_S))}, bufferten {span}", flush=True)
            return None
        work = self.dir / f"{eid}-cam1.work"
        work.mkdir(exist_ok=True)
        try:
            files = []
            for i, s in enumerate(segs):
                f = work / f"{i:03d}.ts"
                f.write_bytes(s["data"])
                files.append(f)
            self._concat(eid, "cam1", files)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        return {"start": round(segs[0]["start"], 3), "dur": round(sum(s["duration"] for s in segs), 2)}

    def _cam2(self, eid: str, t: float) -> dict | None:
        if self.cam2 is None:
            return None
        segs = [s for s in self.cam2.segments() if s["shot"] + s["dur"] > t - PRE_S and s["shot"] < t + POST_S]
        files = [self.cam2.hls / s["name"] for s in segs if (self.cam2.hls / s["name"]).exists()]
        if not files:
            return None
        self._concat(eid, "cam2", files)
        # shot: när bilden togs (klockslaget i listan minus CAM2_LAG_S, se cam2.py).
        return {"start": round(segs[0]["shot"], 3), "dur": round(sum(s["dur"] for s in segs), 2), "lag": True}
