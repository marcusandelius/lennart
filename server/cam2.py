"""Kamera 2: en webbkamera i en webbläsare på en annan dator, som filmar från en annan vinkel.

Hur det fungerar:
1. Admin skapar en kopplingslänk (/kamera2#<kod>). Koden ger bara rätt att skicka bild och
   rörelse, inte att styra stationen. Servern sparar bara kodens SHA-256, och admin kan återkalla den.
2. Sidan /kamera2 filmar med webbläsarens MediaRecorder och skickar en bit varannan sekund.
   Bitarna hör ihop till en obruten ström (WebM). Servern skickar dem i ordning till ffmpeg,
   som kodar om till H.264 och skriver HLS-bitar på 2 s, samma sorts video som huvudkameran.
3. De senaste tio minuterna sparas. Ett klipp klipps ut därifrån när stationen spelar in ett klipp
   (paras ihop med stationens klipp) och när sidan själv ser rörelse.

Tiderna i HLS-listan (PROGRAM-DATE-TIME) är serverns klocka när biten blev klar, alltså lite efter
att bilden togs. Därför tas några sekunder extra med före och efter.

Igenkänning (inställningen cam2_recog, sedan 2026-11-29): modellen som letar människor att sudda
bedömer också om Lennart syns, med samma metod och trösklar som stationen (detect.judge). Varje titt
där en ekorre syns skickas till stationen som ett kommando (cam2_look), och vakten räknar den som en
titt (pi/guard.py). Sedan 2026-12-09 kan kamera 2 också neka: en titt där modellen är säker nog på en
fågel eller ett annat djur (samma regel som stationen, guard_other_pct) skickas som kommandot cam2_other,
och vakten räknar den som en nekad titt. Skator som bara syntes från kamera 2 släpptes förut förbi.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

KEEP_SEGMENTS = 300            # 10 minuter med bitar på 2 s
# Klockslaget i HLS-listan sätts när biten är klar. Bilden togs så här mycket tidigare: webbläsaren
# skickar en bit varannan sekund, ffmpeg gör 2-sekundersbitar, och klockslaget sätts när biten är klar.
# Uppmätt 2026-11-30 på tre besök (rörelsen i båda kamerorna jämförd): 4,6–5,0 s. Används för klippen
# (shot i segments()), händelsevideon (eventvideo.py) och livevyn (CAM2_LAG_S i static/lss.js).
CAM2_LAG_S = 4.8
# ffmpeg sätter inte klockslaget när biten är klar, utan räknar fram det: klockan när strömmen började plus
# bitarnas längd. Det kan glida. 2026-12-23 låg klockslagen 11 s före verkligheten efter åtta timmar i samma
# ström, så kamera 2 kom 11 s efter kamera 1 i varje besök. Därför används nu när biten skrevs klart (filens
# ändringstid), om den är tidigare än ffmpegs klockslag. Se segments().
LIVE_SEGMENTS = 6              # så många bitar står i spellistan för livebilden
MAX_CHUNK = 4 * 1024 * 1024
STALE_S = 15                   # ingen bit på så här länge = kamera 2 räknas som frånkopplad
PRODUCING_S = 60               # ingen färdig bit med bild på så här länge = kamera 2 ger ingen bild (vakten laddar om)
PRE_S, POST_S = 4.0, 3.0       # extra tid före och efter ett klipp (se ovan)
MAX_CLIP_S = 120
TEST_MAX_S = 320
PART_S = 300                   # testinspelningen delas i klipp på högst 5 minuter, som på stationen
SESSION_RE = re.compile(r"^[0-9a-f]{8,32}$")
# Suddning av människor (inställningen cam2_blur): bilderna packas upp, modellen tittar en gång i
# sekunden, och människor pixlas bort innan videon kodas. Samma marginal och eftersläp som stationen.
BLUR_W, BLUR_H = 1280, 720     # bilderna skalas och fylls ut till den här storleken

LOOK_EVERY_S = 1.0
PERSON_MIN = 0.35
BLUR_HOLD_S = 3.0
BLUR_MARGIN = 0.15
BLOCK = 24


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _share(box) -> list[float]:
    """Rutan i bildpunkter i den utfyllda bilden (BLUR_W × BLUR_H) som andelar 0–1. Skickas till Pi:n med omdömet,
    så att besöket får rutan där kamera 2 såg djuret och inte en platshållare (2026-12-14)."""
    x1, y1, x2, y2 = (float(v) for v in box)
    return [round(min(1.0, max(0.0, v)), 4) for v in (x1 / BLUR_W, y1 / BLUR_H, x2 / BLUR_W, y2 / BLUR_H)]


class Cam2:
    def __init__(self, data_dir: str, clips, get_detector=None, get_checker=None, on_squirrel=None, on_other=None) -> None:
        self.dir = Path(data_dir) / "cam2"
        self.hls = self.dir / "hls"
        self.clips = clips
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None
        self.session = None
        self.next_seq = 0
        self.pending: dict[int, bytes] = {}
        self.last_chunk = 0.0
        self.bytes_window: list[tuple[float, int]] = []
        self.client_info = ""
        self.error = ""
        self.motion_since: float | None = None
        self.motion_level = 0
        self.recent_clips: list[str] = []
        self.tests: list[dict] = []    # testklipp: {"start", "id", "pair"} för att para ihop med stationens
        # Pågående testinspelning: sluttiden sparas, så att den fortsätter efter en omstart av servern.
        try:
            self.test_until = json.loads((self.dir / "testinspelning.json").read_text())["until"]
        except (OSError, ValueError, KeyError):
            self.test_until = 0.0
        self.test_current: dict | None = None   # delen som spelas in nu: {"start", "end", "id", "pair"}
        threading.Thread(target=self._test_loop, name="kamera2-test", daemon=True).start()
        self.get_detector = get_detector   # ger modellen (samma som klipptestet), för suddningen
        self.get_checker = get_checker     # ger ekorrkollen (MobileNetV2), för metoden ekorrkoll
        self.on_squirrel = on_squirrel     # anropas med {"squirrel": poäng, "t": tid} när Lennart syns
        self.on_other = on_other           # anropas med {"group", "class", "other": poäng, "t"} när ett annat djur syns
        self.other_seen: deque = deque(maxlen=120)   # tider då ett annat djur setts, för adminvyn
        self.blur = False              # suddar den pågående omkodningen människor?
        self.recog = False             # letar modellen efter Lennart i den pågående strömmen?
        self.recog_cfg: dict = {}      # metod och trösklar från adminvyn, samma som stationens
        self.squirrel_seen: deque = deque(maxlen=120)   # tider då Lennart setts, för adminvyn
        self.decoder: subprocess.Popen | None = None
        self.people: deque = deque(maxlen=50)   # (tid, ruta i andelar) för människor som modellen sett
        self.blur_info = ""
        self._latest_frame = None
        self._look_wake = threading.Event()
        self.rotation = 0              # vridningen som den pågående omkodningen använder
        self.restart_wanted = False    # inställningarna ändrades: sidan ska börja om strömmen
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            shutil.rmtree(self.hls, ignore_errors=True)
            self.hls.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass

    # ---------- kopplingskoden ----------

    def _token_file(self) -> Path:
        return self.dir / "token.json"

    def create_token(self) -> str:
        token = secrets.token_urlsafe(24)
        data = {"sha256": hashlib.sha256(token.encode()).hexdigest(), "created": iso(time.time())}
        tmp = self._token_file().with_suffix(".tmp")
        tmp.write_text(json.dumps(data))
        os.replace(tmp, self._token_file())
        return token

    def revoke(self) -> None:
        self._token_file().unlink(missing_ok=True)
        self.stop()

    def paired(self) -> dict | None:
        try:
            return json.loads(self._token_file().read_text())
        except (OSError, ValueError):
            return None

    def check(self, header: str) -> bool:
        info = self.paired()
        if not info or not header.startswith("Bearer "):
            return False
        sent = hashlib.sha256(header[7:].strip().encode()).hexdigest()
        return hmac.compare_digest(sent, info["sha256"])

    # ---------- videon ----------

    ROTATE = {0: "", 90: "transpose=1,", 180: "hflip,vflip,", 270: "transpose=2,"}

    def configure(self, cfg: dict) -> None:
        """Ny vridning från adminvyn: strömmen börjar om med den (ffmpeg behöver strömmens början)."""
        rotation, blur = cfg.get("cam2_rotation", 0), bool(cfg.get("cam2_blur", True))
        recog = bool(cfg.get("cam2_recog", True))
        if (rotation != self.rotation or blur != self.blur or recog != self.recog) and self.proc is not None:
            self.restart_wanted = True
        self.wanted_rotation, self.wanted_blur, self.wanted_recog = rotation, blur, recog
        self.recog_cfg = {k: cfg[k] for k in ("recog_method", "recog_squirrel_min_pct", "guard_squirrel_pct",
                                               "guard_other_pct") if k in cfg}

    def _start_ffmpeg(self, session: str) -> None:
        self.stop()
        self.rotation = getattr(self, "wanted_rotation", 0)
        self.blur = getattr(self, "wanted_blur", True) and self.get_detector is not None
        self.recog = getattr(self, "wanted_recog", True) and self.get_detector is not None and self.on_squirrel is not None
        self.restart_wanted = False
        rotate = self.ROTATE.get(self.rotation, "")
        log = open(self.dir / "ffmpeg.log", "ab")
        if self.blur or self.recog:
            # Två steg: avkodaren ger råa bilder (vridna, 1280 × 720), Python suddar och modellen tittar,
            # kodaren gör HLS.
            dec = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-fflags", "+genpts", "-i", "pipe:0", "-an",
                   "-vf", f"fps=10,{rotate}scale={BLUR_W}:{BLUR_H}:force_original_aspect_ratio=decrease,"
                          f"pad={BLUR_W}:{BLUR_H}:(ow-iw)/2:(oh-ih)/2",
                   "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"]
            self.decoder = subprocess.Popen(dec, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log)
            source = ["-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{BLUR_W}x{BLUR_H}", "-r", "10", "-i", "pipe:0"]
            vf = "format=yuv420p"
        else:
            self.decoder = None
            source = ["-fflags", "+genpts", "-i", "pipe:0", "-an"]
            vf = f"fps=10,{rotate}scale=-2:'min(720,ih)',format=yuv420p"
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", *source,
               "-vf", vf,
               "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-crf", "28",
               "-maxrate", "2000k", "-bufsize", "4000k", "-g", "20", "-keyint_min", "20", "-sc_threshold", "0",
               "-f", "hls", "-hls_time", "2", "-hls_list_size", str(KEEP_SEGMENTS),
               "-hls_flags", "delete_segments+program_date_time+independent_segments+omit_endlist",
               "-hls_segment_filename", str(self.hls / f"{session}_%05d.ts"), str(self.hls / "full.m3u8")]
        encoder = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
        if self.decoder is not None:
            self.encoder = encoder
            self.proc = self.decoder        # bitarna från webbläsaren går till avkodaren
            threading.Thread(target=self._blur_loop, args=(self.decoder, encoder), name="kamera2-suddning", daemon=True).start()
            threading.Thread(target=self._look_loop, args=(self.decoder,), name="kamera2-modell", daemon=True).start()
        else:
            self.encoder = None
            self.proc = encoder
        self.session, self.next_seq, self.pending = session, 0, {}
        extras = [x for x, on in (("suddning av människor", self.blur), ("igenkänning av Lennart", self.recog)) if on]
        print(f"Kamera 2: ny ström {session}{' med ' + ' och '.join(extras) if extras else ''}", flush=True)

    def stop(self) -> None:
        proc, self.proc = self.proc, None
        encoder, self.encoder = getattr(self, "encoder", None), None
        for p in (proc, encoder):
            if p is None:
                continue
            try:
                p.stdin.close()
                p.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                p.kill()

    # ---------- suddning ----------

    def _blur_loop(self, decoder: subprocess.Popen, encoder: subprocess.Popen) -> None:
        """Läs råa bilder från avkodaren, sudda människor och skicka vidare till kodaren."""
        size = BLUR_W * BLUR_H * 3
        try:
            import numpy as np
        except ImportError:
            np = None
        try:
            while True:
                buf = decoder.stdout.read(size)
                if not buf or len(buf) < size:
                    break
                if np is not None:
                    frame = np.frombuffer(buf, np.uint8).reshape(BLUR_H, BLUR_W, 3)
                    self._latest_frame = frame
                    self._look_wake.set()
                    if self.blur:
                        buf = self._pixelate(frame, np)
                encoder.stdin.write(buf)
        except (BrokenPipeError, OSError, ValueError):
            pass
        finally:
            try:
                encoder.stdin.close()
            except OSError:
                pass
            if decoder.poll() is None:
                decoder.kill()      # kodaren stannade: stoppa avkodaren också, så att inget fastnar

    def _judge(self, frame, found: list[dict], started: float) -> None:
        """Syns Lennart? Samma bedömning som vakten på stationen gör för kamera 1 (detect.judge)."""
        try:
            from detect import judge
            cfg = self.recog_cfg
            frame_check = 0.0
            if cfg.get("recog_method", "ekorrkoll") == "ekorrkoll" and self.get_checker is not None:
                checker = self.get_checker()
                if checker is not None:
                    frame_check = checker.check(frame, found)
            j = judge(found, cfg, frame_check)
        except Exception as e:
            self.blur_info = f"Igenkänningen: {type(e).__name__}: {e}"[:150]
            return
        if j["squirrel_ok"]:
            self.squirrel_seen.append(started)
            best = max((d for d in found if d["group"] == "ekorre"), key=lambda d: d["score"], default=None)
            try:
                self.on_squirrel({"squirrel": round(float(j["squirrel"]), 3), "t": round(started, 3),
                                  **({"box": _share(best["box"])} if best else {})})
            except Exception as e:
                print(f"Kamera 2: omdömet kunde inte skickas till stationen: {type(e).__name__}: {e}", flush=True)
        elif j["other_ok"] and self.on_other is not None:
            # Fågel eller annat djur, säkert nog och ingen människa i bild: vakten räknar det som en nekad titt.
            group = j["other_group"]
            best = max((d for d in found if d["group"] == group), key=lambda d: d["score"], default=None)
            self.other_seen.append(started)
            try:
                self.on_other({"group": group, "class": best["class"] if best else ("Bird" if group == "fågel" else "Animal"),
                               "other": round(float(j["other"]), 3), "t": round(started, 3),
                               **({"box": _share(best["box"])} if best else {})})
            except Exception as e:
                print(f"Kamera 2: omdömet kunde inte skickas till stationen: {type(e).__name__}: {e}", flush=True)

    def _pixelate(self, frame, np) -> bytes:
        now = time.time()
        boxes = [box for t, box in list(self.people) if now - t < BLUR_HOLD_S]
        if not boxes:
            return frame.tobytes()
        out = frame.copy()
        for x1, y1, x2, y2 in boxes:
            mx, my = (x2 - x1) * BLUR_MARGIN, (y2 - y1) * BLUR_MARGIN
            a, b = int(max(0, (x1 - mx) * BLUR_W)), int(min(BLUR_W, (x2 + mx) * BLUR_W))
            c, d = int(max(0, (y1 - my) * BLUR_H)), int(min(BLUR_H, (y2 + my) * BLUR_H))
            if b - a < 2 or d - c < 2:
                continue
            small = out[c:d:BLOCK, a:b:BLOCK]
            out[c:d, a:b] = np.repeat(np.repeat(small, BLOCK, axis=0), BLOCK, axis=1)[:d - c, :b - a]
        return out.tobytes()

    def _look_loop(self, decoder: subprocess.Popen) -> None:
        """Modellen tittar på senaste bilden ungefär en gång i sekunden och sparar var människor står."""
        try:
            detector = self.get_detector()
        except Exception as e:
            self.blur_info = f"Modellen kunde inte laddas: {type(e).__name__}: {e}"[:150]
            print(f"Kamera 2: {self.blur_info}", flush=True)
            return
        seen = deque(maxlen=60)
        while decoder.poll() is None and self.proc is decoder:
            self._look_wake.wait(timeout=5)
            self._look_wake.clear()
            frame = self._latest_frame
            if frame is None:
                continue
            started = time.time()
            try:
                found = detector.detect(frame)
            except Exception as e:
                self.blur_info = f"Modellen: {type(e).__name__}: {e}"[:150]
                time.sleep(5)
                continue
            people = [d for d in found if d["group"] == "människa" and d["score"] >= PERSON_MIN]
            for d in people:
                x1, y1, x2, y2 = d["box"]
                self.people.append((started, [x1 / BLUR_W, y1 / BLUR_H, x2 / BLUR_W, y2 / BLUR_H]))
            seen.append((started, len(people)))
            if self.recog:
                self._judge(frame, found, started)
            took = time.time() - started
            recent = sum(1 for t, n in seen if n and started - t < 60)
            parts = [f"modellen {took:.1f} s per bild"]
            if self.blur:
                parts.insert(0, "Suddning på")
                parts.append(f"människor i {recent} bilder senaste minuten")
            if self.recog:
                parts.append(f"Lennart sedd i {sum(1 for t in self.squirrel_seen if started - t < 60)} bilder senaste minuten")
                others = sum(1 for t in self.other_seen if started - t < 60)
                if others:
                    parts.append(f"annat djur i {others}")
            self.blur_info = " · ".join(parts)
            time.sleep(max(0.0, LOOK_EVERY_S - took))

    def chunk(self, session: str, seq: int, data: bytes, info: str) -> None:
        if not SESSION_RE.match(session or "") or seq < 0 or not data:
            raise ValueError("Ogiltig bit")
        with self.lock:
            if self.restart_wanted and session == self.session:
                self.session = None
                raise LookupError("Börja om strömmen")   # ny vridning
            if session != self.session or self.proc is None or self.proc.poll() is not None:
                if seq != 0:
                    # Servern har startat om mitt i en ström: sidan måste börja om, så att ffmpeg får strömmens början.
                    raise LookupError("Börja om strömmen")
                self._start_ffmpeg(session)
            self.pending[seq] = data
            while self.next_seq in self.pending:
                try:
                    self.proc.stdin.write(self.pending.pop(self.next_seq))
                    self.proc.stdin.flush()
                except (BrokenPipeError, OSError):
                    self.error = "Omkodningen stannade. Sidan på kamera 2 börjar om strömmen."
                    self.proc = None
                    raise LookupError("Börja om strömmen")
                self.next_seq += 1
            if len(self.pending) > 20:
                self.pending.clear()          # en bit kom aldrig: börja om
                raise LookupError("Börja om strömmen")
            now = time.time()
            self.last_chunk = now
            self.client_info = info[:120]
            self.bytes_window = [(t, n) for t, n in self.bytes_window if now - t < 20] + [(now, len(data))]
            self.error = ""

    def connected(self) -> bool:
        return time.time() - self.last_chunk < STALE_S

    def last_segment_age(self) -> float | None:
        """Sekunder sedan ffmpeg blev klar med en bit med bild i, eller None om ingen finns."""
        segs = self.segments()
        path = self.segment_path(segs[-1]["name"]) if segs else None
        try:
            return time.time() - path.stat().st_mtime if path else None
        except OSError:
            return None

    def producing(self) -> bool:
        """Kommer det bild från kamera 2, inte bara bitar? (2026-12-11)

        Sidan kan skicka bitar utan bilder i, till exempel om kameran slutar leverera när strömmen börjar om.
        Då är connected() sant men ffmpeg gör inga bitar, och livebilden står still. Så var det 2026-12-11 från
        kl. 14.56: en tom bit på 0 sekunder och sedan inget, medan sidan fortsatte skicka."""
        age = self.last_segment_age()
        return self.connected() and age is not None and age < PRODUCING_S

    def segments(self) -> list[dict]:
        """Bitarna i ffmpegs fullständiga lista: namn, längd och starttid."""
        try:
            lines = (self.hls / "full.m3u8").read_text().splitlines()
        except OSError:
            return []
        out, pdt, dur = [], None, None
        for line in lines:
            if line.startswith("#EXT-X-PROGRAM-DATE-TIME:"):
                try:
                    pdt = datetime.fromisoformat(line.split(":", 1)[1].strip().replace("Z", "+00:00")).timestamp()
                except ValueError:
                    pdt = None
            elif line.startswith("#EXTINF:"):
                try:
                    dur = float(line[8:].split(",")[0])
                except ValueError:
                    dur = None
            elif line and not line.startswith("#"):
                if dur:
                    start = pdt if pdt is not None else (out[-1]["start"] + out[-1]["dur"] if out else time.time())
                    # Klockslaget i listan kan ligga före verkligheten (se CAM2_LAG_S). När biten skrevs klart
                    # går före. Ligger ffmpegs klockslag tidigare, till exempel när bitar kommit fram i en klump
                    # efter ett nätavbrott, gäller det.
                    try:
                        start = min(start, (self.hls / line.strip()).stat().st_mtime)
                    except OSError:
                        pass
                    if out:
                        start = max(start, out[-1]["start"] + 0.1)   # klockslagen får aldrig gå bakåt
                    # start: ungefär när biten blev klar. shot: ungefär när bilden i bitens början togs.
                    out.append({"name": line.strip(), "dur": dur, "start": start, "shot": start - CAM2_LAG_S})
                pdt, dur = None, None
        return out

    def live_playlist(self) -> str | None:
        """Spellistan för livebilden: bara de senaste bitarna, med rätt löpnummer."""
        try:
            lines = (self.hls / "full.m3u8").read_text().splitlines()
        except OSError:
            return None
        header, segs, cur = [], [], []
        media_seq = 0
        for line in lines:
            if line.startswith("#EXT-X-MEDIA-SEQUENCE:"):
                media_seq = int(line.split(":", 1)[1])
            elif line.startswith(("#EXTM3U", "#EXT-X-VERSION", "#EXT-X-TARGETDURATION", "#EXT-X-INDEPENDENT")):
                header.append(line)
            elif line.startswith("#EXT"):
                cur.append(line)
            elif line.strip():
                segs.append(cur + [f"/cam2/{line.strip()}"])
                cur = []
        if not segs:
            return None
        tail = segs[-LIVE_SEGMENTS:]
        # Samma klockslag som segments(), så att livevyn håller kamerorna i takt även när ffmpegs klockslag glidit.
        starts = {seg["name"]: seg["start"] for seg in self.segments()[-LIVE_SEGMENTS:]}
        out = header + [f"#EXT-X-MEDIA-SEQUENCE:{media_seq + len(segs) - len(tail)}"]
        for seg in tail:
            start = starts.get(seg[-1].rsplit("/", 1)[-1])
            if start is not None:
                when = datetime.fromtimestamp(start, timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
                seg = [f"#EXT-X-PROGRAM-DATE-TIME:{when}" if line.startswith("#EXT-X-PROGRAM-DATE-TIME:") else line for line in seg]
            out += seg
        return "\n".join(out) + "\n"

    def latest_segment(self) -> Path | None:
        """Den senaste färdiga biten, för stillbilden (server/stills.py)."""
        segs = self.segments()
        return self.segment_path(segs[-1]["name"]) if segs and self.connected() else None

    def segment_path(self, name: str) -> Path | None:
        if not re.match(r"^[0-9a-f]{8,32}_\d{5}\.ts$", name):
            return None
        path = self.hls / name
        return path if path.exists() else None

    def info(self) -> dict:
        now = time.time()
        rate = sum(n for t, n in self.bytes_window if now - t < 20) * 8 / 1000 / 20 if self.bytes_window else 0
        segs = self.segments()
        return {"paired": self.paired() is not None, "paired_at": (self.paired() or {}).get("created"),
                "connected": self.connected(), "last_chunk_age_s": round(now - self.last_chunk) if self.last_chunk else None,
                "producing": self.producing(), "last_segment_age_s": None if (a := self.last_segment_age()) is None else round(a),
                "kbps_in": round(rate), "client": self.client_info, "error": self.error,
                "buffer_s": round(sum(s["dur"] for s in segs)), "motion": self.motion_since is not None,
                "motion_level": self.motion_level, "recent_clips": self.recent_clips[-5:],
                "blur": self.blur, "blur_info": self.blur_info if self.blur else ""}

    # ---------- rörelse och klipp ----------

    def motion(self, state: str, level: int, cfg: dict) -> None:
        self.motion_level = max(0, min(1000, int(level or 0)))
        now = time.time()
        if state == "start" and self.motion_since is None:
            self.motion_since = now
        elif state == "end" and self.motion_since is not None:
            start, self.motion_since = self.motion_since, None
            if cfg.get("cam2_motion", True):
                self.record(start, now, "egen rörelse")

    def record(self, start: float, end: float, trigger: str, pair: str | None = None, test: dict | None = None) -> None:
        """Klipp ut [start, slut] (plus marginaler) ur bufferten och spara det i klippbiblioteket, i bakgrunden."""
        end = min(end, start + (TEST_MAX_S if test else MAX_CLIP_S))
        threading.Thread(target=self._record, args=(start, end, trigger, pair, test), name="kamera2-klipp", daemon=True).start()

    def record_test(self, seconds: int) -> None:
        """Testinspelning från adminvyn: från nu, i klipp på högst 5 minuter. 0 stoppar.
        Varje del paras ihop med stationens del som började ungefär samtidigt."""
        now = time.time()
        # Pågår en del avslutas den nu, både vid stopp och vid en ny start (då börjar en ny del direkt).
        current = self.test_current
        if current is not None and current["end"] > now:
            current["end"] = now
        self.test_until = now + seconds if seconds > 0 else 0.0
        try:
            (self.dir / "testinspelning.json").write_text(json.dumps({"until": self.test_until}))
        except OSError:
            pass

    def _test_loop(self) -> None:
        while True:
            time.sleep(1)
            now = time.time()
            current = self.test_current
            if now >= self.test_until or (current is not None and current["end"] > now) or not self.connected():
                continue
            entry = {"start": now, "end": min(now + PART_S, self.test_until), "id": None, "pair": None}
            self.test_current = entry
            self.tests = [t for t in self.tests if now - t["start"] < 7200] + [entry]
            self.record(now, entry["end"], "testklipp", test=entry)

    def test_info(self) -> dict:
        """Testinspelningens läge för adminvyn. Servern håller sluttiden, så att knapparna svarar direkt."""
        now = time.time()
        current = self.test_current
        return {"left_s": max(0, round(self.test_until - now)), "cam2_connected": self.connected(),
                "cam2_recording": current is not None and current["end"] > now}

    def pair_test(self, station_id: str, station_start: float) -> bool:
        """Stationens testklipp kom: para ihop med kamera 2:s testklipp som började ungefär samtidigt."""
        for t in self.tests:
            if abs(t["start"] - station_start) < 60 and not t["pair"]:
                t["pair"] = station_id
                if t["id"]:
                    self.clips.set_extra(t["id"], {"pair": station_id})
                    self.clips.set_extra(station_id, {"pair": t["id"]})
                return True
        return False

    def _record(self, start: float, end: float, trigger: str, pair: str | None, test: dict | None = None) -> None:
        # Vänta tills bitarna som täcker slutet har skrivits.
        if test is not None:
            # Testdelar kan avslutas i förtid (Stoppa i adminvyn): vänta på den sluttid som gäller.
            while time.time() < test["end"] + POST_S + 3 + CAM2_LAG_S:
                time.sleep(1)
            end = min(end, test["end"])
        else:
            time.sleep(max(0.0, end + POST_S + 3 + CAM2_LAG_S - time.time()))
        segs = [s for s in self.segments() if s["shot"] + s["dur"] > start - PRE_S and s["shot"] < end + POST_S]
        if not segs:
            print(f"Kamera 2: inget att klippa ut för {iso(start)} ({trigger}), bufferten räcker inte bakåt", flush=True)
            return
        clip_id = datetime.fromtimestamp(segs[0]["shot"], timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
        work = self.dir / f"{clip_id}.work"
        work.mkdir(exist_ok=True)
        try:
            listing = work / "list.txt"
            listing.write_text("".join(f"file '{(self.hls / s['name']).as_posix()}'\n" for s in segs if (self.hls / s["name"]).exists()))
            mp4, jpg = work / "clip.mp4", work / "thumb.jpg"
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                            "-c", "copy", "-movflags", "+faststart", "-y", str(mp4)], check=True, timeout=120)
            duration = sum(s["dur"] for s in segs)
            subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", f"{duration / 2:.1f}", "-i", str(mp4),
                            "-frames:v", "1", "-vf", "scale=640:-2", "-y", str(jpg)], timeout=60)
            probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                                    "-of", "csv=p=0", str(mp4)], capture_output=True, text=True, timeout=20).stdout.strip()
            width, height = (int(v) for v in probe.split(",")[:2]) if "," in probe else (0, 0)
            meta = {"started": iso(segs[0]["shot"]), "started_ts": round(segs[0]["shot"], 3), "duration_s": round(duration, 1),
                    "fps": 10, "width": width, "height": height}
            with open(mp4, "rb") as f:
                self.clips.save(clip_id, meta, f, mp4.stat().st_size)
            if jpg.exists():
                self.clips.save_thumb(clip_id, jpg.read_bytes())
            self.clips.set_extra(clip_id, {"camera": "kamera2", "trigger": trigger, "pair": pair, "lag_s": CAM2_LAG_S})
            if pair:
                self.clips.set_extra(pair, {"pair": clip_id})
            if test is not None:
                test["id"] = clip_id
                if test["pair"]:   # stationens testklipp kom redan
                    self.clips.set_extra(clip_id, {"pair": test["pair"]})
                    self.clips.set_extra(test["pair"], {"pair": clip_id})
            self.recent_clips.append(clip_id)
            print(f"Kamera 2: sparade klipp {clip_id} ({duration:.0f} s, {trigger})", flush=True)
        except Exception as e:
            print(f"Kamera 2: klippet kunde inte sparas: {type(e).__name__}: {e}", flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
