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
from datetime import datetime, timezone
from pathlib import Path

KEEP_SEGMENTS = 300            # 10 minuter med bitar på 2 s
LIVE_SEGMENTS = 6              # så många bitar står i spellistan för livebilden
MAX_CHUNK = 4 * 1024 * 1024
STALE_S = 15                   # ingen bit på så här länge = kamera 2 räknas som frånkopplad
PRE_S, POST_S = 4.0, 3.0       # extra tid före och efter ett klipp (se ovan)
MAX_CLIP_S = 120
SESSION_RE = re.compile(r"^[0-9a-f]{8,32}$")


def iso(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Cam2:
    def __init__(self, data_dir: str, clips) -> None:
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
        rotation = cfg.get("cam2_rotation", 0)
        if rotation != self.rotation and self.proc is not None:
            self.restart_wanted = True
        self.wanted_rotation = rotation

    def _start_ffmpeg(self, session: str) -> None:
        self.stop()
        self.rotation = getattr(self, "wanted_rotation", 0)
        self.restart_wanted = False
        vf = f"fps=10,{self.ROTATE.get(self.rotation, '')}scale=-2:'min(720,ih)',format=yuv420p"
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-fflags", "+genpts", "-i", "pipe:0", "-an",
               "-vf", vf,
               "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-crf", "28",
               "-maxrate", "2000k", "-bufsize", "4000k", "-g", "20", "-keyint_min", "20", "-sc_threshold", "0",
               "-f", "hls", "-hls_time", "2", "-hls_list_size", str(KEEP_SEGMENTS),
               "-hls_flags", "delete_segments+program_date_time+independent_segments+omit_endlist",
               "-hls_segment_filename", str(self.hls / f"{session}_%05d.ts"), str(self.hls / "full.m3u8")]
        log = open(self.dir / "ffmpeg.log", "ab")
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log)
        self.session, self.next_seq, self.pending = session, 0, {}
        print(f"Kamera 2: ny ström {session}", flush=True)

    def stop(self) -> None:
        proc, self.proc = self.proc, None
        if proc is not None:
            try:
                proc.stdin.close()
                proc.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                proc.kill()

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
                    out.append({"name": line.strip(), "dur": dur, "start": start})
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
        out = header + [f"#EXT-X-MEDIA-SEQUENCE:{media_seq + len(segs) - len(tail)}"]
        for seg in tail:
            out += seg
        return "\n".join(out) + "\n"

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
                "kbps_in": round(rate), "client": self.client_info, "error": self.error,
                "buffer_s": round(sum(s["dur"] for s in segs)), "motion": self.motion_since is not None,
                "motion_level": self.motion_level, "recent_clips": self.recent_clips[-5:]}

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

    def record(self, start: float, end: float, trigger: str, pair: str | None = None) -> None:
        """Klipp ut [start, slut] (plus marginaler) ur bufferten och spara det i klippbiblioteket, i bakgrunden."""
        end = min(end, start + MAX_CLIP_S)
        threading.Thread(target=self._record, args=(start, end, trigger, pair), name="kamera2-klipp", daemon=True).start()

    def _record(self, start: float, end: float, trigger: str, pair: str | None) -> None:
        # Vänta tills bitarna som täcker slutet har skrivits.
        time.sleep(max(0.0, end + POST_S + 3 - time.time()))
        segs = [s for s in self.segments() if s["start"] + s["dur"] > start - PRE_S and s["start"] < end + POST_S]
        if not segs:
            print(f"Kamera 2: inget att klippa ut för {iso(start)} ({trigger}), bufferten räcker inte bakåt", flush=True)
            return
        clip_id = datetime.fromtimestamp(segs[0]["start"], timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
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
            meta = {"started": iso(segs[0]["start"]), "duration_s": round(duration, 1), "fps": 10,
                    "width": width, "height": height}
            with open(mp4, "rb") as f:
                self.clips.save(clip_id, meta, f, mp4.stat().st_size)
            if jpg.exists():
                self.clips.save_thumb(clip_id, jpg.read_bytes())
            self.clips.set_extra(clip_id, {"camera": "kamera2", "trigger": trigger, "pair": pair})
            if pair:
                self.clips.set_extra(pair, {"pair": clip_id})
            self.recent_clips.append(clip_id)
            print(f"Kamera 2: sparade klipp {clip_id} ({duration:.0f} s, {trigger})", flush=True)
        except Exception as e:
            print(f"Kamera 2: klippet kunde inte sparas: {type(e).__name__}: {e}", flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
