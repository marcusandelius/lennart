"""Livebilden som HLS: tar emot stationens videobitar och delar ut dem till webbläsarna.

Stationen laddar upp varje bit (H.264 i MPEG-TS, ca 2 s) med enhetsnyckeln, se pi/stream.py.
Servern sparar de senaste bitarna i minnet och bygger spellistan själv. Då kan
numreringen fortsätta uppåt även när stationen startar om sin kodare (ny kvalitetsnivå
eller omstart), och spellistan märker bytet med EXT-X-DISCONTINUITY så att spelaren hänger med.

"Tittar nu" räknas på spellistan: varje spelare hämtar den med några sekunders mellanrum,
med sidans slumpade id (se server/stats.py). Inget sparas om besökaren.
"""

import re
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone

KEEP = 45                 # så många bitar sparas (ca 90 s), så att händelsernas klipp hinner tas även när bitarna kommer sent (eventvideo.py)
IN_PLAYLIST = 6           # så många bitar står i spellistan
MAX_SEGMENT = 4 * 1024 * 1024
STALE_S = 20              # ingen ny bit på så här länge = strömmen räknas som borta
VIEWER_TTL_S = 15         # en spelare som inte hämtat spellistan på så här länge tittar inte längre
RUN_RE = re.compile(r"^[0-9a-f]{8}$")
LEVEL_RE = re.compile(r"^[0-9a-z-]{2,10}$")


class HlsRelay:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.boot = uuid.uuid4().hex[:6]     # i bitarnas namn, så att en cache aldrig blandar ihop omstarter
        self.segments: deque = deque(maxlen=KEEP)
        self.next_seq = 0
        self.last_run = None
        self.discontinuities = 0             # hur många byten som fallit ur spellistan (EXT-X-DISCONTINUITY-SEQUENCE)
        self.received_at = 0.0
        self.viewers: dict[str, float] = {}

    def add(self, run: str, start: float, duration: float, level: str, data: bytes) -> int:
        if not RUN_RE.match(run or "") or not LEVEL_RE.match(level or ""):
            raise ValueError("Ogiltig körning eller nivå")
        if not 0.1 <= duration <= 10 or not data or len(data) > MAX_SEGMENT:
            raise ValueError("Ogiltig bit")
        with self.lock:
            seg = {"seq": self.next_seq, "run": run, "start": start, "duration": duration, "level": level,
                   "data": data, "disc": self.last_run is not None and run != self.last_run}
            if len(self.segments) == KEEP and self.segments[0]["disc"]:
                self.discontinuities += 1
            self.segments.append(seg)
            self.next_seq += 1
            self.last_run = run
            self.received_at = time.time()
            return seg["seq"]

    def available(self) -> bool:
        return bool(self.segments) and time.time() - self.received_at < STALE_S

    def playlist(self) -> str:
        with self.lock:
            segs = list(self.segments)[-IN_PLAYLIST:]
            # Byten som ligger före spellistans första bit räknas in i DISCONTINUITY-SEQUENCE.
            earlier = [s for s in list(self.segments)[:-IN_PLAYLIST] if s["disc"]]
            # Ett byte på spellistans första bit skrivs inte ut och räknas därför också in.
            disc_seq = self.discontinuities + len(earlier) + (1 if segs and segs[0]["disc"] else 0)
        target = max([3] + [int(s["duration"] + 0.999) for s in segs])
        lines = ["#EXTM3U", "#EXT-X-VERSION:3", f"#EXT-X-TARGETDURATION:{target}",
                 f"#EXT-X-MEDIA-SEQUENCE:{segs[0]['seq'] if segs else 0}",
                 f"#EXT-X-DISCONTINUITY-SEQUENCE:{disc_seq}"]
        for i, s in enumerate(segs):
            if s["disc"] and i > 0:
                lines.append("#EXT-X-DISCONTINUITY")
            when = datetime.fromtimestamp(s["start"], timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
            lines += [f"#EXT-X-PROGRAM-DATE-TIME:{when}", f"#EXTINF:{s['duration']:.3f},",
                      f"/hls/{self.boot}-{s['seq']}.ts"]
        return "\n".join(lines) + "\n"

    def latest(self) -> tuple[str, bytes] | None:
        """Den senaste biten: (namn, bytes). För stillbilden, se server/stills.py."""
        with self.lock:
            if not self.segments:
                return None
            s = self.segments[-1]
            return f"{self.boot}-{s['seq']}", s["data"]

    def segment(self, name: str) -> bytes | None:
        m = re.match(r"^([0-9a-f]{6})-(\d+)\.ts$", name)
        if not m or m.group(1) != self.boot:
            return None
        seq = int(m.group(2))
        with self.lock:
            for s in self.segments:
                if s["seq"] == seq:
                    return s["data"]
        return None

    def seen(self, sid: str | None) -> bool:
        """Spelaren med det här id:t hämtade spellistan. Svarar True första gången (en ny visning)."""
        if not sid:
            return False
        with self.lock:
            now = time.time()
            self.viewers = {k: t for k, t in self.viewers.items() if now - t < VIEWER_TTL_S}
            new = sid not in self.viewers
            self.viewers[sid] = now
            return new

    def viewer_ids(self) -> set[str]:
        """Id:na för spelarna som hämtat spellistan de senaste VIEWER_TTL_S sekunderna."""
        with self.lock:
            now = time.time()
            return {k for k, t in self.viewers.items() if now - t < VIEWER_TTL_S}

    def viewer_count(self) -> int:
        with self.lock:
            now = time.time()
            return sum(1 for t in self.viewers.values() if now - t < VIEWER_TTL_S)

    def info(self) -> dict:
        with self.lock:
            last = self.segments[-1] if self.segments else None
            total = sum(len(s["data"]) for s in self.segments)
            secs = sum(s["duration"] for s in self.segments)
        return {
            "available": self.available(),
            "level": last["level"] if last else None,
            "age_s": round(time.time() - self.received_at) if self.received_at else None,
            "kbps": round(total * 8 / 1000 / secs) if secs else None,
        }
