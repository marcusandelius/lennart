"""Tittarsiffror för startsidan: besökare nu, unika besökare och rekord samtidigt.

Besökare nu (sedan 2026-11-30): hur många som har startsidan öppen och synlig. Sidan hör av sig var
10:e sekund med sitt slumpade sid-id, och den som varit tyst i 25 sekunder räknas inte längre.
Räknas även när stationen vilar och reprisen visas. Id:na finns bara i minnet. När sidan stängs,
laddas om eller göms säger den till (/api/live/leave), så att en omladdning inte räknas två gånger.

Ingen spårning: inget sparas om besökaren, ingen cookie och ingen IP-adress.

Unika besökare (sedan 2026-11-30, Marcus beslut): räknas en gång per besökare och dygn. Sedan 2026-12-01
när någon sida på lennart.cam öppnas (/api/hello), förut bara när livebilden startade. Servern gör en kod av IP-adressen och webbläsarens namn (User-Agent) blandade
med ett slumpvärde som bara finns i minnet och byts vid midnatt. Samma besökare samma dygn ger
samma kod och räknas en gång. Koden går inte att räkna tillbaka till en IP-adress, och vid
midnatt slängs både slumpvärdet och koderna. Den som kommer tillbaka en annan dag räknas igen.
Sedan 2026-12-02 räknas samma besökare inte en gång till när servern startar om (deploy) mitt på dagen:
slumpvärdet tas fram ur en hemlig nyckel på servern och datumet, och dygnets koder sparas i
DATA_DIR/stats_today.json tills dygnet är slut. Koderna går fortfarande inte att räkna tillbaka till en
IP-adress utan nyckeln, som inte finns i filen. En och samma IP-adress räknas som högst MAX_PER_IP besökare
per dygn (till exempel flera telefoner i samma hem), så att ingen kan blåsa upp siffran genom att byta
webbläsarnamn. Marcus räknas som alla andra, även inloggad.

En visning är en sidvisning där livebilden startade. Den räknas fortfarande men visas inte. Sidan skickar med ett slumpat
id som bara finns i sidans minne (inte i webbläsarens lagring), så att bilden kan
pausas och startas igen i samma flik utan att räknas två gånger. Id:t sparas inte på
disk och glöms efter några timmar.

Siffrorna sparas i DATA_DIR/stats.json. Stationen har en kopia, på samma sätt som
inställningarna (se pi/settings_backup.py), så att siffrorna inte nollställs vid en
deploy utan volym.
"""

import hashlib
import hmac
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
PRESENT_S = 25                # startsidan hör av sig var 10:e sekund; tyst längre än så = har gått
# Räkningen startar på 10: så många Marcus vet har tittat innan unika besökare började räknas (2026-11-30).
# Gäller bara när inga unika besökare är sparade, alltså en gång.
START_VISITORS = 10
MAX_VISITORS_PER_DAY = 200000  # skydd för minnet; fler än så räknas inte samma dygn
MAX_PER_IP = 5                 # högst så många besökare per IP-adress och dygn

try:
    from zoneinfo import ZoneInfo
    STOCKHOLM = ZoneInfo("Europe/Stockholm")
except Exception:            # utan tidszonsdata räcker UTC för att byta slumpvärde en gång per dygn
    STOCKHOLM = None


def _day() -> str:
    from datetime import datetime, timezone
    return datetime.now(STOCKHOLM or timezone.utc).strftime("%Y-%m-%d")


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _clean(raw: dict) -> dict:
    """Bara kända fält med rimliga värden (från fil eller från stationens kopia)."""
    out = {}
    for key in ("sessions", "peak", "visitors", "vote_clicks", "vote_unique", "peak_rev"):
        v = raw.get(key)
        if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 10 ** 9:
            out[key] = v
    days = raw.get("vote_days")
    if isinstance(days, dict):
        out["vote_days"] = {d: n for d, n in days.items()
                            if isinstance(d, str) and re.match(r"^\d{4}-\d\d-\d\d$", d)
                            and isinstance(n, int) and not isinstance(n, bool) and 0 <= n < 10 ** 9}
    for key in ("peak_at", "since", "visitors_since"):
        v = raw.get(key)
        if isinstance(v, str) and re.match(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$", v):
            out[key] = v
    return out


class ViewerStats:
    def __init__(self, data_dir: str, secret: str = "") -> None:
        self.path = Path(data_dir) / "stats.json"
        self.today_path = Path(data_dir) / "stats_today.json"
        self._secret = secret.encode()
        self._ip_n: dict[bytes, int] = {}
        self.lock = threading.Lock()
        self.values = {"sessions": 0, "peak": 0, "peak_at": None, "since": _now(), "visitors": START_VISITORS, "visitors_since": _now()}
        self.fresh = True            # inga sparade siffror: ta gärna över stationens kopia
        self._recent: dict[str, float] = {}
        self._present: dict[str, float] = {}
        self._salt_day, self._salt, self._seen, self._seen_vote = "", b"", set(), set()
        try:
            saved = _clean(json.loads(self.path.read_text()))
            if saved:
                self.values.update(saved)
                self.fresh = False
        except (OSError, ValueError, AttributeError):
            pass
        # 2026-12-02: rekordet Flest samtidigt (33) var för högt, från tiden då omladdningar räknades som nya
        # besökare. Det nollställs en gång och mäts om från början (Marcus). peak_rev gör att det bara sker en gång.
        if not self.fresh and self.values.get("peak_rev", 0) < 1:
            self.values["peak"], self.values["peak_at"], self.values["peak_rev"] = 0, None, 1
            self._write()

    def session(self, sid: str | None) -> None:
        """Räkna en visning, en gång per sid-id."""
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

    def _new_day(self) -> None:
        """Nytt dygn: nytt slumpvärde, och koderna från i går glöms (anropas med låset taget).
        Med en hemlig nyckel blir slumpvärdet detsamma hela dygnet även om servern startar om, och dygnets
        koder läses in från stats_today.json. Utan nyckel är det slumpat och bara i minnet, som förut."""
        day = _day()
        if day == self._salt_day:
            return
        self._salt_day, self._seen, self._seen_vote, self._ip_n = day, set(), set(), {}
        if not self._secret:
            self._salt = os.urandom(32)
            return
        self._salt = hmac.new(self._secret, f"lennart-besokare\n{day}".encode(), hashlib.sha256).digest()
        try:
            saved = json.loads(self.today_path.read_text())
            if saved.get("day") == day:
                self._seen = {bytes.fromhex(c) for c in saved.get("seen", [])}
                self._seen_vote = {bytes.fromhex(c) for c in saved.get("seen_vote", [])}
                self._ip_n = {bytes.fromhex(k): int(n) for k, n in saved.get("ip_n", {}).items()}
        except (OSError, ValueError, AttributeError, TypeError):
            pass

    def _write_today(self) -> None:
        """Dygnets koder på disk, så att en omstart inte räknar någon två gånger. Bara med hemlig nyckel."""
        if not self._secret:
            return
        try:
            fd, tmp = tempfile.mkstemp(dir=self.today_path.parent)
            with os.fdopen(fd, "w") as f:
                json.dump({"day": self._salt_day, "seen": [c.hex() for c in self._seen],
                           "seen_vote": [c.hex() for c in self._seen_vote],
                           "ip_n": {k.hex(): n for k, n in self._ip_n.items()}}, f)
            os.replace(tmp, self.today_path)
        except OSError as e:
            print(f"Dygnets besökarkoder kunde inte sparas: {e}", flush=True)

    def vote_click(self, ip: str, user_agent: str) -> None:
        """Någon klickade på Rösta på Lennart (startsidan, sedan 2026-11-30). Räknas totalt, per dygn och
        unikt per dygn med samma engångskod som unika besökare. Inget om besökaren sparas."""
        with self.lock:
            self._new_day()
            v = self.values
            v["vote_clicks"] = v.get("vote_clicks", 0) + 1
            days = v.setdefault("vote_days", {})
            days[self._salt_day] = days.get(self._salt_day, 0) + 1
            for old in sorted(days)[:-60]:       # högst 60 dygn
                del days[old]
            if ip:
                code = hmac.new(self._salt, f"rosta\n{ip}\n{user_agent[:300]}".encode(), hashlib.sha256).digest()[:16]
                if code not in self._seen_vote and len(self._seen_vote) < MAX_VISITORS_PER_DAY:
                    self._seen_vote.add(code)
                    v["vote_unique"] = v.get("vote_unique", 0) + 1
                    self._write_today()
            self.fresh = False
            self._write()

    def visitor(self, ip: str, user_agent: str) -> None:
        """Räkna en unik besökare, en gång per dygn. Se överst i filen."""
        if not ip:
            return
        with self.lock:
            self._new_day()
            code = hmac.new(self._salt, f"{ip}\n{user_agent[:300]}".encode(), hashlib.sha256).digest()[:16]
            if code in self._seen or len(self._seen) >= MAX_VISITORS_PER_DAY:
                return
            ipc = hmac.new(self._salt, f"ip\n{ip}".encode(), hashlib.sha256).digest()[:12]
            if self._ip_n.get(ipc, 0) >= MAX_PER_IP:
                return
            self._ip_n[ipc] = self._ip_n.get(ipc, 0) + 1
            self._seen.add(code)
            self._write_today()
            self.values["visitors"] += 1
            self.fresh = False
            self._write()

    def present(self, sid: str | None) -> None:
        """Startsidan säger till var 10:e sekund medan den är öppen och syns (samma slumpade sid-id som
        ovan, bara i minnet). Används för Besökare nu. Inget sparas på disk."""
        if not sid or not SESSION_RE.match(sid):
            return
        with self.lock:
            now = time.time()
            self._present[sid] = now
            if len(self._present) > MAX_SESSIONS:
                self._present = {k: t for k, t in self._present.items() if now - t < PRESENT_S}

    def leave(self, sid: str | None) -> None:
        """Startsidan stängdes, laddades om eller göms: sluta räkna den direkt i stället för efter PRESENT_S."""
        if sid and SESSION_RE.match(sid):
            with self.lock:
                self._present.pop(sid, None)

    def online_now(self) -> int:
        """Hur många som har startsidan öppen just nu (hört av sig de senaste PRESENT_S sekunderna)."""
        return len(self.present_ids())

    def present_ids(self) -> set[str]:
        """Id:na för de sidor som är öppna just nu (startsidan och TV-läget). Bara i minnet."""
        with self.lock:
            now = time.time()
            self._present = {k: t for k, t in self._present.items() if now - t < PRESENT_S}
            return set(self._present)

    def viewers(self, n: int) -> None:
        """Anropas när antalet tittare ändras. Sparar rekordet."""
        with self.lock:
            if n > self.values["peak"]:
                self.values["peak"], self.values["peak_at"] = n, _now()
                self.fresh = False
                self._write()

    def correct(self, peak: int | None = None, reset_votes: bool = False, visitors: int | None = None) -> None:
        """Admin rättar siffrorna i kontrollrummet: rekordet Flest samtidigt (till exempel efter att
        omladdningar räknats dubbelt före 2026-11-30 kl. 21) och klicken på Rösta (till exempel testklick)."""
        with self.lock:
            if peak is not None:
                self.values["peak"], self.values["peak_at"] = peak, _now()
            if visitors is not None:            # unika besökare, till exempel efter dubbelräkning vid omstarter (2026-12-02)
                self.values["visitors"] = visitors
            if reset_votes:
                for key in ("vote_clicks", "vote_unique", "vote_days"):
                    self.values.pop(key, None)
                self._seen_vote = set()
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
            if self.fresh and saved.get("vote_clicks", 0) > self.values.get("vote_clicks", 0):
                for key in ("vote_clicks", "vote_unique", "vote_days"):
                    if key in saved:
                        self.values[key] = saved[key]
            if saved.get("visitors", 0) > self.values["visitors"]:
                self.values["visitors"] = saved["visitors"]
                self.values["visitors_since"] = saved.get("visitors_since", self.values["visitors_since"])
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
