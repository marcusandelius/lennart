"""Loggen: varje ACCESS GRANTED och ACCESS DENIED från stationen, med bild.

Stationen skickar en händelse när vakten har bestämt sig (pi/events.py → POST /api/device/event).
Servern sparar den i DATA_DIR/events: en index-fil med alla händelser och två bilder per händelse
(bilden och delningskortet). Nekade besök får ett ärendenummer, insläppta ett besöksnummer.

Här skrivs också texterna som bygger på loggen, på svenska och engelska: incidentrapporterna,
morgonens briefing och dagens hotnivå. Hotnivån är ett skämt, inte en bedömning.

Tider visas i svensk tid (Europe/Stockholm), oavsett vilken tidszon servern har.
"""

import base64
import json
import os
import re
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import species

MAX_EVENTS = 5000            # äldre händelser och deras bilder tas bort
MAX_IMAGE = 700_000
KINDS = ("granted", "denied")
REASONS = ("", "cooldown", "daylimit", "no_dispense")
GROUPS = ("ekorre", "fågel", "annat djur", "människa")
ID = re.compile(r"^[0-9a-f]{8,32}$")

try:
    from zoneinfo import ZoneInfo
    STOCKHOLM = ZoneInfo("Europe/Stockholm")
except Exception:            # utan tidszonsdata: räkna sommartiden själv (EU:s regel)
    STOCKHOLM = None


def local(t: float) -> datetime:
    if STOCKHOLM is not None:
        return datetime.fromtimestamp(t, STOCKHOLM)
    utc = datetime.fromtimestamp(t, timezone.utc)

    def last_sunday(month: int) -> datetime:
        d = datetime(utc.year, month, 31 if month in (3, 10) else 30, 1, tzinfo=timezone.utc)
        return d - timedelta(days=(d.weekday() + 1) % 7)
    summer = last_sunday(3) <= utc < last_sunday(10)
    return (utc + timedelta(hours=2 if summer else 1)).replace(tzinfo=None)


def midnight(t: float) -> float:
    """Tiden för senaste midnatt i Sverige."""
    d = local(t)
    return t - (d.hour * 3600 + d.minute * 60 + d.second + d.microsecond / 1e6)


# ---------- texter ----------

DAYS = {"sv": ["måndag", "tisdag", "onsdag", "torsdag", "fredag", "lördag", "söndag"],
        "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]}
MONTHS = {"sv": ["januari", "februari", "mars", "april", "maj", "juni", "juli", "augusti", "september",
                 "oktober", "november", "december"],
          "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
                 "October", "November", "December"]}
THREAT = {"sv": {"lag": "Låg", "mattlig": "Måttlig", "forhojd": "Förhöjd", "hog": "Hög", "kritisk": "Kritisk"},
          "en": {"lag": "Low", "mattlig": "Moderate", "forhojd": "Elevated", "hog": "High", "kritisk": "Critical"}}
ORDINAL_SV = {1: "första", 2: "andra", 3: "tredje", 4: "fjärde", 5: "femte", 6: "sjätte", 7: "sjunde",
              8: "åttonde", 9: "nionde", 10: "tionde"}


def clock(t: float, lang: str) -> str:
    d = local(t)
    return f"{d.hour:02d}.{d.minute:02d}" if lang == "sv" else f"{d.hour:02d}:{d.minute:02d}"


def date_text(t: float, lang: str, weekday: bool = True) -> str:
    d = local(t)
    if lang == "sv":
        text = f"{d.day} {MONTHS['sv'][d.month - 1]} {d.year}"
        return f"{DAYS['sv'][d.weekday()].capitalize()} {text}" if weekday else text
    text = f"{d.day} {MONTHS['en'][d.month - 1]} {d.year}"
    return f"{DAYS['en'][d.weekday()]} {text}" if weekday else text


def ordinal(n: int, lang: str) -> str:
    if lang == "sv":
        return ORDINAL_SV.get(n, f"{n}:e")
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def a_name(e: dict, lang: str) -> str:
    """"en skata", "ett rådjur", "a magpie", "an owl" """
    sv, article, en, _ = species.info(e["class"], e["group"])
    if lang == "sv":
        return f"{article} {sv}"
    return f"{'an' if en[:1] in 'aeiou' else 'a'} {en}"


def daily_threat(denied: int) -> str:
    return "lag" if denied == 0 else "mattlig" if denied <= 2 else "forhojd" if denied <= 5 else "hog" if denied <= 9 else "kritisk"


REPORTS = {
    "sv": {
        "denied": [
            "Kl. {time} landade {a} på plattformen och inspekterade luckan med tydlig avsikt. Kameran identifierade {a} med {pct} % säkerhet. Stationen förhandlar inte. Tillträde nekades.",
            "Kl. {time} närmade sig {a} matskålen. Igenkänningen var {pct} % säker: inte Lennart. Luckan förblev stängd och individen avvek utan hasselnöt.",
            "Kl. {time} försökte {a} ta sig förbi säkerhetskontrollen. Försöket registrerades, bedömdes och avslogs inom några sekunder. Säkerhet i bedömningen: {pct} %.",
            "Kl. {time} uppträdde {a} vid stationen utan giltig behörighet. Ärendet hanterades enligt protokollet: ACCESS DENIED. Inga nötter lämnade förrådet.",
        ],
        "granted": "Kl. {time} identifierades Lennart med {pct} % säkerhet. Luckan öppnades och en hasselnöt delades ut. Allt enligt protokollet.",
        "cooldown": "Kl. {time} identifierades Lennart med {pct} % säkerhet, bara en kort stund efter förra nöten. Han släpptes in, men spärrtiden gäller även honom. Ingen ny nöt.",
        "daylimit": "Kl. {time} identifierades Lennart med {pct} % säkerhet. Dagens nötter är slut. ACCESS GRANTED, men ingen nöt. Ett hårt men rättvist beslut.",
        "no_dispense": "Kl. {time} identifierades Lennart med {pct} % säkerhet. Utmatningen var inte inställd, så ingen nöt kom ut. Teknikavdelningen är underrättad.",
    },
    "en": {
        "denied": [
            "At {time}, {a} landed on the platform and inspected the hatch with clear intent. The camera identified {a} with {pct}% confidence. The station does not negotiate. Access denied.",
            "At {time}, {a} approached the food bowl. Recognition was {pct}% certain: not Lennart. The hatch stayed shut and the individual left without a hazelnut.",
            "At {time}, {a} attempted to get past security. The attempt was registered, assessed and rejected within seconds. Confidence: {pct}%.",
            "At {time}, {a} appeared at the station without valid clearance. The case was handled by the book: ACCESS DENIED. No nuts left the vault.",
        ],
        "granted": "At {time}, Lennart was identified with {pct}% confidence. The hatch opened and one hazelnut was dispensed. All according to protocol.",
        "cooldown": "At {time}, Lennart was identified with {pct}% confidence, shortly after his last nut. He was let in, but the cooldown applies to him too. No new nut.",
        "daylimit": "At {time}, Lennart was identified with {pct}% confidence. Today's nuts are gone. ACCESS GRANTED, but no nut. Harsh but fair.",
        "no_dispense": "At {time}, Lennart was identified with {pct}% confidence. The dispenser was not set up, so no nut came out. Engineering has been notified.",
    },
}


def report(e: dict, lang: str) -> str:
    texts = REPORTS[lang]
    values = {"time": clock(e["t"], lang), "pct": round(e["score"] * 100), "a": a_name(e, lang)}
    if e["kind"] == "denied":
        variants = texts["denied"]
        return variants[int(e["id"][:8], 16) % len(variants)].format(**values)
    return texts[e["reason"] or "granted"].format(**values)


# ---------- lagringen ----------

class EventStore:
    def __init__(self, data_dir: str) -> None:
        self.dir = Path(data_dir) / "events"
        self.index = self.dir / "index.json"
        self.lock = threading.Lock()
        self.events: list[dict] = []          # äldst först
        self.counters = {"granted": 0, "denied": 0}
        try:
            data = json.loads(self.index.read_text(encoding="utf-8"))
            self.events = [e for e in data.get("events", []) if isinstance(e, dict) and ID.match(str(e.get("id", "")))]
            self.counters.update({k: int(v) for k, v in data.get("counters", {}).items() if k in KINDS})
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            print(f"Loggen kunde inte läsas, börjar tom: {e}", flush=True)
        self.by_id = {e["id"]: e for e in self.events}

    def _save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.index.with_suffix(".tmp")
        tmp.write_text(json.dumps({"counters": self.counters, "events": self.events}, ensure_ascii=False),
                       encoding="utf-8")
        os.replace(tmp, self.index)

    @staticmethod
    def _image(raw) -> bytes | None:
        if not isinstance(raw, str) or len(raw) > MAX_IMAGE * 4 // 3 + 8:
            return None
        try:
            data = base64.b64decode(raw, validate=True)
        except ValueError:
            return None
        return data if data[:3] == b"\xff\xd8\xff" and len(data) <= MAX_IMAGE else None

    def add(self, raw: dict) -> tuple[bool, str]:
        eid, t, kind = raw.get("id"), raw.get("t"), raw.get("kind")
        name, group, score, box = raw.get("class"), raw.get("group"), raw.get("score"), raw.get("box")
        if not (isinstance(eid, str) and ID.match(eid)):
            return False, "Ogiltigt id"
        if not isinstance(t, (int, float)) or isinstance(t, bool) or abs(t - time.time()) > 86400:
            return False, "Ogiltig tid"
        if kind not in KINDS:
            return False, "Ogiltig typ"
        if not isinstance(name, str) or not 0 < len(name) <= 60:
            return False, "Ogiltig klass"
        if group not in GROUPS:
            group = None
        if not isinstance(score, (int, float)) or isinstance(score, bool) or not 0 <= score <= 1:
            return False, "Ogiltig säkerhet"
        if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in box)
                and box[2] > box[0] and box[3] > box[1]):
            return False, "Ogiltig ruta"
        reason = raw.get("reason", "")
        if reason not in REASONS:
            reason = ""
        photo, card = self._image(raw.get("jpeg")), self._image(raw.get("card"))
        with self.lock:
            if eid in self.by_id:
                return True, ""                  # samma händelse skickad igen efter ett nätfel
            self.dir.mkdir(parents=True, exist_ok=True)
            if photo:
                (self.dir / f"{eid}.jpg").write_bytes(photo)
            if card:
                (self.dir / f"{eid}-card.jpg").write_bytes(card)
            self.counters[kind] += 1
            event = {"id": eid, "t": round(float(t), 3), "kind": kind, "no": self.counters[kind],
                     "class": name, "group": group, "score": round(float(score), 3),
                     "box": [round(float(v), 4) for v in box], "nut": bool(raw.get("nut")) and kind == "granted",
                     "reason": reason if kind == "granted" else "", "person": bool(raw.get("person")),
                     "img": bool(photo), "card": bool(card)}
            self.events.append(event)
            self.events.sort(key=lambda e: e["t"])
            self.by_id[eid] = event
            for old in self.events[:-MAX_EVENTS]:
                self._remove_files(old["id"])
                self.by_id.pop(old["id"], None)
            self.events = self.events[-MAX_EVENTS:]
            self._save()
        return True, ""

    def _remove_files(self, eid: str) -> None:
        for name in (f"{eid}.jpg", f"{eid}-card.jpg"):
            try:
                (self.dir / name).unlink()
            except FileNotFoundError:
                pass

    def delete(self, eid: str) -> bool:
        with self.lock:
            if eid not in self.by_id:
                return False
            self.events = [e for e in self.events if e["id"] != eid]
            del self.by_id[eid]
            self._remove_files(eid)
            self._save()
        return True

    def image(self, eid: str, card: bool) -> bytes | None:
        if not ID.match(eid) or eid not in self.by_id:
            return None
        try:
            return (self.dir / (f"{eid}-card.jpg" if card else f"{eid}.jpg")).read_bytes()
        except OSError:
            return None

    # ---------- för sidorna ----------

    @staticmethod
    def public(e: dict) -> dict:
        names = species.names(e["class"], e["group"])
        squirrel = e["group"] == "ekorre" or e["class"] == "Squirrel"
        return {"id": e["id"], "t": e["t"], "kind": e["kind"], "no": e["no"], "group": e["group"],
                "species": names, "who": {"sv": "Lennart", "en": "Lennart"} if squirrel else names,
                "score": e["score"], "box": e["box"], "nut": e["nut"], "reason": e["reason"],
                "img": f"/media/e/{e['id']}.jpg" if e.get("img") else None,
                "card": f"/media/e/{e['id']}-card.jpg" if e.get("card") else None,
                "blocked": bool(e.get("person")) and not e.get("img"),
                "threat": species.info(e["class"], e["group"])[3]}

    def get(self, eid: str) -> dict | None:
        with self.lock:
            e = self.by_id.get(eid)
            if e is None:
                return None
            attempt = sum(1 for x in self.events if x["kind"] == e["kind"] and x["class"] == e["class"] and x["t"] <= e["t"])
        out = self.public(e)
        out["attempt"] = attempt
        out["report"] = {lang: report(e, lang) for lang in ("sv", "en")}
        return out

    def page(self, before: float | None = None, limit: int = 50, kind: str | None = None) -> list[dict]:
        with self.lock:
            found = []
            for e in reversed(self.events):
                if before is not None and e["t"] >= before:
                    continue
                if kind and e["kind"] != kind:
                    continue
                found.append(self.public(e))
                if len(found) >= limit:
                    break
        return found

    def today(self, max_per_day: int, now: float | None = None) -> dict:
        now = time.time() if now is None else now
        start = midnight(now)
        with self.lock:
            day = [e for e in self.events if e["t"] >= start]
            totals = {"visits": sum(1 for e in self.events if e["kind"] == "granted"),
                      "nuts": sum(1 for e in self.events if e["nut"]),
                      "denied": sum(1 for e in self.events if e["kind"] == "denied"),
                      "since": self.events[0]["t"] if self.events else None}
            last = self.public(self.events[-1]) if self.events else None
            recent = [self.public(e) for e in reversed(self.events[-5:]) if e["t"] >= start]
        granted = [e for e in day if e["kind"] == "granted"]
        denied = [e for e in day if e["kind"] == "denied"]
        night = [e for e in day if local(e["t"]).hour < 6]
        return {"now": round(now, 3), "date": {lang: date_text(now, lang) for lang in ("sv", "en")},
                "nuts": sum(1 for e in day if e["nut"]), "max": max_per_day,
                "granted": len(granted), "denied": len(denied), "threat": daily_threat(len(denied)),
                "last": last, "recent": recent, "first_lennart": granted[0]["t"] if granted else None,
                "briefing": {lang: briefing(night, granted, now, lang) for lang in ("sv", "en")},
                "totals": totals}

    def wanted(self) -> list[dict]:
        by_class: dict[str, dict] = {}
        with self.lock:
            for e in self.events:
                if e["kind"] != "denied":
                    continue
                w = by_class.setdefault(e["class"], {"class": e["class"], "group": e["group"], "count": 0,
                                                     "first": e["t"], "last": e["t"], "img": None, "id": e["id"]})
                w["count"] += 1
                w["last"] = e["t"]
                w["id"] = e["id"]
                if e.get("img"):
                    w["img"] = f"/media/e/{e['id']}.jpg"
        out = []
        for w in by_class.values():
            out.append({"species": species.names(w["class"], w["group"]), "count": w["count"], "first": w["first"],
                        "last": w["last"], "img": w["img"], "id": w["id"],
                        "threat": species.info(w["class"], w["group"])[3]})
        return sorted(out, key=lambda w: (-w["count"], -w["last"]))


def briefing(night: list[dict], granted_today: list[dict], now: float, lang: str) -> str:
    """Morgonens rad överst på startsidan: natten, och om Lennart har ätit frukost."""
    parts = []
    night_denied = [e for e in night if e["kind"] == "denied"]
    if lang == "sv":
        if not night_denied:
            parts.append("Natten var lugn. Inga incidenter.")
        elif len(night_denied) == 1:
            e = night_denied[0]
            parts.append(f"I natt avvisades {a_name(e, 'sv')} kl. {clock(e['t'], 'sv')}.")
        else:
            parts.append(f"I natt avvisades {len(night_denied)} obehöriga. Senast kl. {clock(night_denied[-1]['t'], 'sv')}.")
        if granted_today and local(granted_today[0]["t"]).hour < 11:
            parts.append(f"Lennart åt frukost kl. {clock(granted_today[0]['t'], 'sv')}.")
        elif granted_today:
            n = len(granted_today)
            times = "en gång" if n == 1 else f"{n} gånger"
            parts.append(f"Lennart har varit här {times} i dag, senast kl. {clock(granted_today[-1]['t'], 'sv')}.")
        elif local(now).hour < 12:
            parts.append("Lennart har inte ätit frukost än.")
        else:
            parts.append("Lennart har inte synts i dag.")
    else:
        if not night_denied:
            parts.append("The night was quiet. No incidents.")
        elif len(night_denied) == 1:
            e = night_denied[0]
            parts.append(f"Overnight, {a_name(e, 'en')} was turned away at {clock(e['t'], 'en')}.")
        else:
            parts.append(f"Overnight, {len(night_denied)} intruders were turned away. Latest at {clock(night_denied[-1]['t'], 'en')}.")
        if granted_today and local(granted_today[0]["t"]).hour < 11:
            parts.append(f"Lennart had breakfast at {clock(granted_today[0]['t'], 'en')}.")
        elif granted_today:
            n = len(granted_today)
            times = "once" if n == 1 else f"{n} times"
            parts.append(f"Lennart has been here {times} today, latest at {clock(granted_today[-1]['t'], 'en')}.")
        elif local(now).hour < 12:
            parts.append("Lennart has not had breakfast yet.")
        else:
            parts.append("Lennart has not been seen today.")
    return " ".join(parts)
