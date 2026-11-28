"""Tittarsiffror för startsidan: tittar nu, tittningar totalt och rekord samtidigt.

Ingen spårning: inget sparas om besökaren, ingen cookie och ingen IP-adress.
En tittning är en sidvisning där livebilden startade. Sidan skickar med ett slumpat
id som bara finns i sidans minne (inte i webbläsarens lagring), så att bilden kan
pausas och startas igen i samma flik utan att räknas två gånger. Id:t sparas inte på
disk och glöms efter några timmar.

Siffrorna sparas i DATA_DIR/stats.json. Stationen har en kopia, på samma sätt som
inställningarna (se pi/settings_backup.py), så att siffrorna inte nollställs vid en
deploy utan volym.
"""

import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path

SESSION_RE = re.compile(r"^[a-z0-9]{8,32}$")
SESSION_TTL_S = 6 * 3600      # så länge ett sid-id kommer ihåg, i minnet
MAX_SESSIONS = 20000


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _clean(raw: dict) -> dict:
    """Bara kända fält med rimliga värden (från fil eller från stationens kopia)."""
    out = {}
    for key in ("sessions", "peak"):
        v = raw.get(key)
        if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 10 ** 9:
            out[key] = v
    for key in ("peak_at", "since"):
        v = raw.get(key)
        if isinstance(v, str) and re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", v):
            out[key] = v
    return out


class ViewerStats:
    def __init__(self, data_dir: str) -> None:
        self.path = Path(data_dir) / "stats.json"
        self.lock = threading.Lock()
        self.values = {"sessions": 0, "peak": 0, "peak_at": None, "since": _now()}
        self.fresh = True            # inga sparade siffror: ta gärna över stationens kopia
        self._recent: dict[str, float] = {}
        try:
            saved = _clean(json.loads(self.path.read_text()))
            if saved:
                self.values.update(saved)
                self.fresh = False
        except (OSError, ValueError, AttributeError):
            pass

    def session(self, sid: str | None) -> None:
        """Räkna en tittning, en gång per sid-id."""
        if not sid or not SESSION_RE.match(sid):
            return
        with self.lock:
            now = time.time()
            if len(self._recent) > MAX_SESSIONS or len(self._recent) % 500 == 0:
                self._recent = {k: t for k, t in self._recent.items() if now - t < SESSION_TTL_S}
            if sid in self._recent:
                return
            self._recent[sid] = now
            self.values["sessions"] += 1
            self.fresh = False
            self._write()

    def viewers(self, n: int) -> None:
        """Anropas när antalet tittare ändras. Sparar rekordet."""
        with self.lock:
            if n > self.values["peak"]:
                self.values["peak"], self.values["peak_at"] = n, _now()
                self.fresh = False
                self._write()

    def adopt(self, saved: dict) -> bool:
        """Ta över stationens kopia om servern saknar egna siffror (deploy utan volym).
        Det högsta värdet gäller, så att inget räknas bort."""
        saved = _clean(saved) if isinstance(saved, dict) else {}
        if not saved:
            return False
        with self.lock:
            if not self.fresh and self.values["sessions"] >= saved.get("sessions", 0):
                return False
            self.values["sessions"] = max(self.values["sessions"], saved.get("sessions", 0))
            if saved.get("peak", 0) > self.values["peak"]:
                self.values["peak"], self.values["peak_at"] = saved["peak"], saved.get("peak_at")
            if saved.get("since") and saved["since"] < self.values["since"]:
                self.values["since"] = saved["since"]
            self.fresh = False
            self._write()
            return True

    def snapshot(self) -> dict:
        with self.lock:
            return dict(self.values)

    def _write(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent)
            with os.fdopen(fd, "w") as f:
                json.dump(self.values, f)
            os.replace(tmp, self.path)
        except OSError as e:
            print(f"Tittarsiffrorna kunde inte sparas: {e}", flush=True)
