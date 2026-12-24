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

# Besöket där Lennart bänder upp luckan (2026-12-01). Rapporten får avsnittet Incident: luckan, spelaren börjar
# med kamera 2, och kortet i loggen märks INCIDENT (webbplats.case_values, static/lss.js).
INCIDENT_EVENT = "63bbc6295d8ce50f"

MAX_EVENTS = 5000            # äldre händelser och deras bilder tas bort
MAX_IMAGE = 700_000
KINDS = ("granted", "denied")
REASONS = ("", "cooldown", "daylimit", "no_dispense")
GROUPS = ("ekorre", "fågel", "annat djur", "människa")
ID = re.compile(r"^[0-9a-f]{8,32}$")
# Händelser som tas bort när servern startar: Marcus tester med en ekorrbild i mobilen 2026-11-28
# (modellen gissade katt). Bort med bilder, och räknarna räknas om, så att loggen börjar på nr 0001.
REMOVED = {"e90ef91ed491a972", "b08554cd031b9fbc"}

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
            "Kl. {time} landade {a} på plattformen och inspekterade luckan med tydlig avsikt. Kameran identifierade {a}. Stationen förhandlar inte. Tillträde nekades.",
            "Kl. {time} närmade sig {a} matskålen. Igenkänningen var tydlig: inte Lennart. Luckan förblev stängd och individen avvek utan hasselnöt.",
            "Kl. {time} försökte {a} ta sig förbi säkerhetskontrollen. Försöket registrerades, bedömdes och avslogs inom några sekunder.",
            "Kl. {time} uppträdde {a} vid stationen utan giltig behörighet. Ärendet hanterades enligt protokollet: ACCESS DENIED. Inga nötter lämnade förrådet.",
        ],
        "granted": "Kl. {time} identifierades Lennart. Luckan öppnades och en hasselnöt delades ut. Allt enligt protokollet.",
        "cooldown": "Kl. {time} identifierades Lennart, bara en kort stund efter förra nöten. Han släpptes in, men spärrtiden gäller även honom. Ingen ny nöt.",
        "daylimit": "Kl. {time} identifierades Lennart. Nötstopp: dagens nötter är slut. Luckan öppnades så att han fick se den tomma skålen. Ett hårt men rättvist beslut.",
        "no_dispense": "Kl. {time} identifierades Lennart. Utmatningen var inte inställd, så ingen nöt kom ut. Teknikavdelningen är underrättad.",
    },
    "en": {
        "denied": [
            "At {time}, {a} landed on the platform and inspected the hatch with clear intent. The camera identified {a}. The station does not negotiate. Access denied.",
            "At {time}, {a} approached the food bowl. Recognition was clear: not Lennart. The hatch stayed shut and the individual left without a hazelnut.",
            "At {time}, {a} attempted to get past security. The attempt was registered, assessed and rejected within seconds.",
            "At {time}, {a} appeared at the station without valid clearance. The case was handled by the book: ACCESS DENIED. No nuts left the vault.",
        ],
        "granted": "At {time}, Lennart was identified. The hatch opened and one hazelnut was dispensed. All according to protocol.",
        "cooldown": "At {time}, Lennart was identified, shortly after his last nut. He was let in, but the cooldown applies to him too. No new nut.",
        "daylimit": "At {time}, Lennart was identified. Nut stop: today's nuts are gone. The hatch opened so he could see the empty bowl. Harsh but fair.",
        "no_dispense": "At {time}, Lennart was identified. The dispenser was not set up, so no nut came out. Engineering has been notified.",
    },
}


def report(e: dict, lang: str) -> str:
    texts = REPORTS[lang]
    values = {"time": clock(e["t"], lang), "pct": round((e["score"] or 0) * 100), "a": a_name(e, lang)}
    if e["kind"] == "denied":
        variants = texts["denied"]
        return variants[int(e["id"][:8], 16) % len(variants)].format(**values)
    return texts[e["reason"] or "granted"].format(**values)


# Från 2026-12-24 00.00 svensk tid (23.00 UTC dagen före) har besöken dagens nötter (nuts). Gränsen var 18 hela dagen.
NUTS_FROM, NUTS_FROM_LIMIT = 1798066800, 18

# Kamera 2:s klockslag hade glidit 11 s (se EventStore). Från, till (Unix-tid för besöket) och sekunder.
# 1797998400 = 2026-12-23 04.00 UTC, 1798027500 = 12.05 UTC (efter sista besöket före deployen, före den nya strömmen).
CAM2_DRIFT_FIX = (1797998400, 1798027500, 11.0)


def rev(e: dict) -> str:
    """?r=<n> på adresserna till ett besöks bilder och klipp när filerna bytts ut (omklassa.py, 2026-12-15).
    Cloudflare och webbläsarna sparar bilder och klipp i timmar, och visade annars de gamla filerna."""
    return f"?r={e['rev']}" if e.get("rev") else ""


# ---------- närbilden till Efterlysta ----------

def face_jpeg(photo: bytes, box: list[float], padded: bool = False) -> bytes | None:
    """Närbild på djuret till affischen under Efterlysta (2026-12-09): rutan med marginal, i 4:3 som affischens
    bild, högst 640 punkter bred. Ger None om Pillow saknas eller bilden inte går att läsa.

    padded: rutan kommer från kamera 2, där modellen tittar på bilden utfylld till 16:9 (cam2.py). Den räknas då
    om till bildens egna mått."""
    try:
        import io
        from PIL import Image
        image = Image.open(io.BytesIO(photo)).convert("RGB")
    except Exception:
        return None
    w, h = image.size
    if padded:
        scale = min(16 / w, 9 / h)
        ox, oy = (16 - w * scale) / 2, (9 - h * scale) / 2
        x1, y1, x2, y2 = ((box[0] * 16 - ox) / scale, (box[1] * 9 - oy) / scale,
                          (box[2] * 16 - ox) / scale, (box[3] * 9 - oy) / scale)
    else:
        x1, y1, x2, y2 = box[0] * w, box[1] * h, box[2] * w, box[3] * h
    if x2 - x1 < 4 or y2 - y1 < 4 or (x2 - x1 > w * 0.98 and y2 - y1 > h * 0.98):
        return None                          # ingen riktig ruta (till exempel när bara kamera 2 såg djuret)
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    cw = max((x2 - x1) * 1.8, (y2 - y1) * 1.8 * 4 / 3, 200)
    cw = min(cw, w, h * 4 / 3)
    ch = cw * 3 / 4
    left = min(max(0, cx - cw / 2), w - cw)
    top = min(max(0, cy - ch / 2), h - ch)
    crop = image.crop((round(left), round(top), round(left + cw), round(top + ch)))
    if crop.width > 640:
        crop = crop.resize((640, 480), Image.LANCZOS)
    out = io.BytesIO()
    crop.save(out, "JPEG", quality=88)
    return out.getvalue()


# ---------- lagringen ----------

TITLE_MAX = 80                 # så långt ett namn på ett besök får vara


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
        # Kamera 2:s klipp före 2026-11-30 fick starttiden klockslaget minus 2 s. Bilden togs ca 4,8 s före
        # klockslaget (CAM2_LAG_S i cam2.py), så de flyttas 2,8 s bakåt en gång och märks med "lag".
        fixed = 0
        for e in self.events:
            v = (e.get("videos") or {}).get("cam2")
            if isinstance(v, dict) and not v.get("lag") and isinstance(v.get("start"), (int, float)):
                v["start"], v["lag"] = round(v["start"] - 2.8, 3), True
                fixed += 1
        if fixed:
            self._save()
            print(f"Loggen: kamera 2:s starttid rättad i {fixed} händelser", flush=True)
        # 2026-12-23: ffmpegs klockslag för kamera 2 låg 11 s före verkligheten i strömmen som gick från ca kl. 05.10
        # till deployen samma dag strax efter kl. 13 (svensk tid, uppskattat ur listans löpnummer). Rörelsen i klippen jämfördes i besök 0329–0360: kamera 2 kom 11,0 s
        # efter kamera 1 i nästan alla. Starttiden flyttas 11 s bakåt en gång och märks med "drift". Kamera 2:s bild
        # i kortets hörn görs om (img2 tas bort, _backfill_images i eventvideo.py gör en ny ur klippet), och rev
        # räknas upp så att webbläsare och Cloudflare hämtar de nya filerna. Se docs/kamera2.md.
        drifted = 0
        for e in self.events:
            v = (e.get("videos") or {}).get("cam2")
            if (isinstance(v, dict) and not v.get("drift") and isinstance(v.get("start"), (int, float))
                    and CAM2_DRIFT_FIX[0] <= e.get("t", 0) <= CAM2_DRIFT_FIX[1]):
                v["start"], v["drift"] = round(v["start"] - CAM2_DRIFT_FIX[2], 3), CAM2_DRIFT_FIX[2]
                e.pop("img2", None)
                e["rev"] = int(e.get("rev") or 0) + 1
                drifted += 1
        if drifted:
            self._save()
            print(f"Loggen: kamera 2 flyttad {CAM2_DRIFT_FIX[2]:g} s i {drifted} händelser (klockslagen hade glidit)", flush=True)
        # 2026-12-24: dagens nötter per besök (nuts) skickas av stationen från och med i dag. Besöken i dag före det
        # får siffran räknad ur loggen, med gränsen som gällde hela dagen (18). Äldre dagar visas som förut.
        filled, fed = 0, 0
        for e in self.events:
            if not NUTS_FROM <= e["t"] < NUTS_FROM + 86400:
                continue
            if e["kind"] != "granted":
                continue
            fed += 1 if e["nut"] else 0
            if "nuts" not in e:
                e["nuts"] = [fed, NUTS_FROM_LIMIT]
                filled += 1
            else:
                fed = e["nuts"][0]
        if filled:
            self._save()
            print(f"Loggen: dagens nötter ifyllda i {filled} besök", flush=True)
        # Alla fåglar är skator (Marcus 2026-12-17, se _magpie). Gäller också besöken från före regeln.
        renamed = sum(_magpie(e) for e in self.events)
        if renamed:
            self._save()
            print(f"Loggen: {renamed} fåglar ändrade till skata", flush=True)
        faces = 0
        for e in self.events:
            if e["kind"] == "denied" and e.get("img") and not e.get("face") and self._make_face(e):
                faces += 1
        if faces:
            self._save()
            print(f"Loggen: närbild till Efterlysta gjord för {faces} nekade besök", flush=True)
        gone = [e["id"] for e in self.events if e["id"] in REMOVED]
        if gone:
            for eid in gone:
                self._remove_files(eid)
                del self.by_id[eid]
            self.events = [e for e in self.events if e["id"] not in REMOVED]
            for kind in KINDS:
                self.counters[kind] = max((e["no"] for e in self.events if e["kind"] == kind), default=0)
            self._save()
            print(f"Loggen: tog bort testhändelserna {', '.join(gone)}", flush=True)

    def _save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.index.with_suffix(".tmp")
        tmp.write_text(json.dumps({"counters": self.counters, "events": self.events}, ensure_ascii=False),
                       encoding="utf-8")
        os.replace(tmp, self.index)

    def _make_face(self, e: dict) -> bool:
        """Spara närbilden <id>-face.jpg och märk händelsen. Anropas med låset taget eller vid start.
        En handplockad affischbild (affischer.py) skrivs aldrig över."""
        if e.get("poster"):
            return True
        try:
            face = face_jpeg((self.dir / f"{e['id']}.jpg").read_bytes(), e["box"])
        except OSError:
            return False
        if not face:
            return False
        (self.dir / f"{e['id']}-face.jpg").write_bytes(face)
        e["face"] = True
        return True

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
        # box2: rutan i kamera 2:s bild när bara kamera 2 såg djuret (2026-12-14). Saknas den gör det inget.
        box2 = raw.get("box2")
        if not (raw.get("via") == "cam2" and isinstance(box2, list) and len(box2) == 4
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1 for v in box2)
                and box2[2] > box2[0] and box2[3] > box2[1]):
            box2 = None
        reason = raw.get("reason", "")
        if reason not in REASONS:
            reason = ""
        # nuts: [dagens nötter efter besöket, gränsen för timeouten], från vakten på stationen (2026-12-24).
        nuts = raw.get("nuts")
        if not (kind == "granted" and isinstance(nuts, list) and len(nuts) == 2
                and all(isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 1000 for v in nuts)):
            nuts = None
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
                     "via": "cam2" if raw.get("via") == "cam2" else "cam1",
                     "img": bool(photo), "card": bool(card)}
            if box2:
                event["box2"] = [round(float(v), 4) for v in box2]
            if nuts:
                event["nuts"] = list(nuts)
            _magpie(event)
            if kind == "denied" and photo:
                self._make_face(event)
            self.events.append(event)
            self.events.sort(key=lambda e: e["t"])
            self.by_id[eid] = event
            for old in self.events[:-MAX_EVENTS]:
                self._remove_files(old["id"])
                self.by_id.pop(old["id"], None)
            self.events = self.events[-MAX_EVENTS:]
            self._save()
        return True, ""

    def add_late(self, t: float, name: str, group: str, score: float | None, box: list[float], via: str, photo: bytes,
                 late: dict) -> dict:
        """Ett nekat besök som vakten missade, inlagt i efterhand av admin ur ett klipp (2026-12-09, efterhand.py).
        late: {"clips": [klippens id], "seen_as": modellens klass eller None, "chosen": admin valde djuret}.
        score är None och box [0, 0, 0, 0] när modellen inte hittade djuret (admin valde det). Ärendenumren för nekade
        räknas om i tidsordning, så att ärendet hamnar på rätt plats även om det är äldre än de senaste."""
        with self.lock:
            for e in self.events:
                if set((e.get("late") or {}).get("clips", [])) & set(late["clips"]):
                    raise ValueError(f"Klippet är redan inlagt som ärende {e['no']:04d}.")
            eid = os.urandom(8).hex()
            self.dir.mkdir(parents=True, exist_ok=True)
            (self.dir / f"{eid}.jpg").write_bytes(photo)
            event = {"id": eid, "t": round(float(t), 3), "kind": "denied", "no": 0, "class": name, "group": group,
                     "score": None if score is None else round(float(score), 3), "box": [round(float(v), 4) for v in box],
                     "nut": False, "reason": "", "person": False, "via": "cam2" if via == "cam2" else "cam1",
                     "img": True, "card": False, "late": late}
            self._make_face(event)
            self.events.append(event)
            self.events.sort(key=lambda e: e["t"])
            self.by_id[eid] = event
            denied = [e for e in self.events if e["kind"] == "denied"]
            for n, e in enumerate(denied, 1):
                e["no"] = n
            self.counters["denied"] = len(denied)
            self._save()
            return event

    def _remove_files(self, eid: str) -> None:
        for name in (f"{eid}.jpg", f"{eid}-card.jpg", f"{eid}-face.jpg", f"{eid}-cam2.jpg", f"{eid}-cam1.mp4", f"{eid}-cam2.mp4", f"{eid}-cam2s.mp4"):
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

    # ---------- videoklippen (eventvideo.py) ----------

    def set_videos(self, eid: str, videos: dict) -> None:
        """Klippen till en händelse: {"cam1": {"start", "dur"}, "cam2": {...}}."""
        with self.lock:
            e = self.by_id.get(eid)
            if e is None:                    # borttagen medan klippet gjordes
                for cam in (*videos, "cam2s"):
                    (self.dir / f"{eid}-{cam}.mp4").unlink(missing_ok=True)
                return
            e["videos"] = videos
            self._save()

    def set_wrong(self, eid: str, wrong: bool, note: str = "") -> bool:
        """Admin markerar att stationen beslutade fel (falsk ekorre, missad Lennart med mera).
        Markeringen syns bara för admin och används som testmaterial för igenkänningen."""
        with self.lock:
            e = self.by_id.get(eid)
            if e is None:
                return False
            if wrong:
                e["wrong"] = {"t": round(time.time(), 3), "note": note[:200]}
            else:
                e.pop("wrong", None)
            self._save()
            return True

    def wrong_list(self) -> list[dict]:
        """Händelser som admin har markerat som fel beslut, nyast först."""
        with self.lock:
            return [{**self.public(e), "wrong": e["wrong"]} for e in reversed(self.events) if e.get("wrong")]

    def set_featured(self, eid: str, featured: bool) -> bool:
        """Admin väljer händelser till fliken Highlights i loggen (sedan 2026-11-30)."""
        with self.lock:
            e = self.by_id.get(eid)
            if e is None:
                return False
            if featured:
                e.setdefault("featured", round(time.time(), 3))
            else:
                e.pop("featured", None)
            self._save()
            return True

    def set_hidden(self, eid: str, hidden: bool) -> bool:
        """Admin döljer ett besök för besökarna en tid (2026-12-16). Besöket finns kvar med sitt nummer och sina
        klipp, och syns för admin med märket DOLT. Inget tas bort (Marcus 2026-12-11)."""
        with self.lock:
            e = self.by_id.get(eid)
            if e is None:
                return False
            if hidden:
                e.setdefault("hidden", round(time.time(), 3))
            else:
                e.pop("hidden", None)
            self._save()
            return True

    def is_hidden(self, eid: str) -> bool:
        with self.lock:
            e = self.by_id.get(eid)
            return bool(e and e.get("hidden"))

    def featured_list(self, admin: bool = False) -> list[dict]:
        """Händelserna i Highlights, senaste besöket först (2026-12-10). Förut i den ordning de valdes, först vald överst."""
        with self.lock:
            picked = sorted((e for e in self.events if e.get("featured") and (admin or not e.get("hidden"))),
                            key=lambda e: e["t"], reverse=True)
            return [self.public(e) for e in picked]

    def set_title(self, eid: str, title: str) -> bool:
        """Admin namnger besöket (2026-12-01), till exempel "Lennart tar sats". Tom text tar bort namnet."""
        title = re.sub(r"[\x00-\x1f\x7f]", "", title).strip()[:TITLE_MAX]
        with self.lock:
            e = self.by_id.get(eid)
            if e is None:
                return False
            if title:
                e["title"] = title
            else:
                e.pop("title", None)
            self._save()
            return True

    def set_small(self, eid: str) -> bool:
        """Den lätta kopian av kamera 2 finns (eventvideo.py): den lilla bilden använder den."""
        with self.lock:
            v = ((self.by_id.get(eid) or {}).get("videos") or {}).get("cam2")
            if v is None:
                (self.dir / f"{eid}-cam2s.mp4").unlink(missing_ok=True)
                return False
            v["small"] = True
            self._save()
            return True

    def video_path(self, eid: str, cam: str) -> Path | None:
        e = self.by_id.get(eid) if ID.match(eid) else None
        videos = (e or {}).get("videos") or {}
        if cam == "cam2s":       # den lätta kopian av kamera 2
            if not (videos.get("cam2") or {}).get("small"):
                return None
        elif e is None or cam not in videos:
            return None
        path = self.dir / f"{eid}-{cam}.mp4"
        return path if path.exists() else None

    def image(self, eid: str, card: bool, which: str = "") -> bytes | None:
        """Bilden (eller delningskortet, eller kamera 2:s bild med which="cam2")."""
        if not ID.match(eid) or eid not in self.by_id:
            return None
        name = (f"{eid}-cam2.jpg" if which == "cam2" else f"{eid}-face.jpg" if which == "face"
                else f"{eid}-card.jpg" if card else f"{eid}.jpg")
        try:
            return (self.dir / name).read_bytes()
        except OSError:
            return None

    def wants_cam2_face(self, eid: str) -> bool:
        """Ska affischen göras ur kamera 2:s bild? Nekade besök som bara kamera 2 såg, med rutan där (box2)."""
        with self.lock:
            e = self.by_id.get(eid)
            return bool(e and e["kind"] == "denied" and e.get("box2") and not e.get("face"))

    def set_cam2_image(self, eid: str, jpeg: bytes, full: bytes | None = None) -> None:
        """Kamera 2:s bild i beslutets ögonblick, ur klippet (eventvideo.py). Visas i hörnet på loggens kort.

        full: samma bild i full storlek. Har besöket en ruta i kamera 2:s bild (box2) blir närbilden till
        Efterlysta gjord ur den, eftersom kamera 1:s bild då saknar ruta (2026-12-14)."""
        with self.lock:
            e = self.by_id.get(eid)
            if e is None:
                return
            (self.dir / f"{eid}-cam2.jpg").write_bytes(jpeg)
            e["img2"] = True
            if full and e["kind"] == "denied" and e.get("box2") and not e.get("face"):
                face = face_jpeg(full, e["box2"], padded=True)
                if face:
                    (self.dir / f"{eid}-face.jpg").write_bytes(face)
                    e["face"] = True
            self._save()

    # ---------- för sidorna ----------

    @staticmethod
    def public(e: dict) -> dict:
        names = species.names(e["class"], e["group"])
        squirrel = e["group"] == "ekorre" or e["class"] == "Squirrel"
        return {"id": e["id"], "t": e["t"], "kind": e["kind"], "no": e["no"], "group": e["group"],
                "species": names, "who": {"sv": "Lennart", "en": "Lennart"} if squirrel else names,
                "score": e["score"], "box": e["box"], "nut": e["nut"], "reason": e["reason"], "nuts": e.get("nuts"),
                "img": f"/media/e/{e['id']}.jpg{rev(e)}" if e.get("img") else None,
                "card": f"/media/e/{e['id']}-card.jpg{rev(e)}" if e.get("card") else None,
                "img2": f"/media/e/{e['id']}-cam2.jpg{rev(e)}" if e.get("img2") and e.get("img") else None,
                "blocked": bool(e.get("person")) and not e.get("img"),
                "via": e.get("via", "cam1"),
                "box2": e.get("box2"),
                "title": e.get("title", ""),
                "featured": bool(e.get("featured")),
                "hidden": bool(e.get("hidden")),
                "incident": e["id"] == INCIDENT_EVENT,
                # pip: den lätta kopian för den lilla bilden (bara kamera 2, när den finns).
                # Adresserna saknar .mp4, så att Cloudflare släpper igenom Range (se MEDIA_VIDEO i app.py).
                "videos": {cam: {"url": f"/media/e/{e['id']}-{cam}{rev(e)}", "start": v["start"], "dur": v["dur"],
                                 **({"pip": f"/media/e/{e['id']}-{cam}s{rev(e)}"} if v.get("small") else {})}
                           for cam, v in (e.get("videos") or {}).items()},
                "threat": species.info(e["class"], e["group"])[3]}

    def neighbors(self, eid: str, admin: bool = False) -> tuple[str | None, str | None]:
        """Händelsen före och efter i tid (äldre, nyare), för pilarna på rapportsidan. Dolda besök hoppas över
        för besökare."""
        with self.lock:
            ids = [e["id"] for e in self.events if admin or not e.get("hidden") or e["id"] == eid]      # äldst först
        try:
            i = ids.index(eid)
        except ValueError:
            return None, None
        return (ids[i - 1] if i > 0 else None), (ids[i + 1] if i + 1 < len(ids) else None)

    def get(self, eid: str, admin: bool = False) -> dict | None:
        """Ett besök, eller None om det inte finns. Ett dolt besök finns bara för admin."""
        with self.lock:
            e = self.by_id.get(eid)
            if e is None or (e.get("hidden") and not admin):
                return None
            attempt = sum(1 for x in self.events if x["kind"] == e["kind"] and x["class"] == e["class"] and x["t"] <= e["t"])
        out = self.public(e)
        out["attempt"] = attempt
        out["report"] = {lang: report(e, lang) for lang in ("sv", "en")}
        return out

    def page(self, before: float | None = None, limit: int = 50, kind: str | None = None, admin: bool = False) -> list[dict]:
        with self.lock:
            found = []
            for e in reversed(self.events):
                if before is not None and e["t"] >= before:
                    continue
                if e.get("hidden") and not admin:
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
            # Dolda besök visas inte som senaste besöket, men räknas (nötterna åts ändå).
            shown = [e for e in self.events if not e.get("hidden")]
            last = self.public(shown[-1]) if shown else None
            recent = [self.public(e) for e in reversed(shown[-5:]) if e["t"] >= start]
        granted = [e for e in day if e["kind"] == "granted"]
        denied = [e for e in day if e["kind"] == "denied"]
        night = [e for e in day if local(e["t"]).hour < 6]
        return {"now": round(now, 3), "date": {lang: date_text(now, lang) for lang in ("sv", "en")},
                "nuts": sum(1 for e in day if e["nut"]), "max": max_per_day,
                "granted": len(granted), "denied": len(denied), "threat": daily_threat(len(denied)),
                "last": last, "recent": recent, "first_lennart": granted[0]["t"] if granted else None,
                "briefing": {lang: briefing(night, granted, now, lang) for lang in ("sv", "en")},
                "sun": sun_info(now),
                "totals": totals, "habits": self.habits(now)}

    def habits(self, now: float) -> dict:
        """Lennarts vanor ur loggen: besök per timme (svensk tid) och hur många dagar i rad han kommit."""
        hours = [0] * 24
        days: set = set()
        with self.lock:
            for e in self.events:
                if e["kind"] != "granted":
                    continue
                lt = local(e["t"])
                hours[lt.hour] += 1
                days.add(lt.date())
        streak = 0
        day = local(now).date()
        if day not in days:                 # i dag räknas inte bort förrän dagen är slut
            day -= timedelta(days=1)
        while day in days:
            streak += 1
            day -= timedelta(days=1)
        return {"hours": hours, "days": len(days), "streak": streak,
                "best_hour": hours.index(max(hours)) if any(hours) else None}

    def wanted(self) -> dict:
        """Efterlysta: en affisch per nekat besök, senaste först, och antalet per art (2026-12-14).

        Förut en affisch per art. Igenkänningen kallar nästan alla fåglar bara "Fågel", så 13 av 14 nekade
        besök hamnade på samma affisch och sidan såg tom ut. Affischens bild är närbilden från besöket om den
        finns (efterhand.py), annars besökets bild."""
        visits, by_class = [], {}
        with self.lock:
            for e in reversed(self.events):
                if e["kind"] != "denied" or e.get("hidden"):
                    continue
                names = species.names(e["class"], e["group"])
                # p=: ny adress när affischbilden handplockats (affischer.py), så att ingen cache visar den gamla
                poster = (("&" if rev(e) else "?") + f"p={e['poster']}") if e.get("poster") else ""
                img = (f"/media/e/{e['id']}-face.jpg{rev(e)}{poster}" if e.get("face")
                       else f"/media/e/{e['id']}.jpg{rev(e)}" if e.get("img") else None)
                visits.append({"id": e["id"], "no": e["no"], "t": e["t"], "species": names, "img": img,
                               "title": e.get("title") or "", "video": bool(e.get("videos")),
                               # rutan där djuret hittades, för att zooma affischen (bara när närbilden saknas)
                               "box": None if e.get("face") else e.get("box"),
                               "threat": species.info(e["class"], e["group"])[3]})
                c = by_class.setdefault(e["class"], {"species": names, "count": 0})
                c["count"] += 1
        return {"wanted": visits, "species": sorted(by_class.values(), key=lambda c: -c["count"])}


# Alla fåglar är skator (Marcus 2026-12-17: "Kör på skata för alla fåglar"). Modellen säger oftast bara "Bird", men
# fåglarna vid stationen har hittills varit skator (de 13 första bekräftade av Marcus 2026-12-14). En fågel blir
# därför skata när den kommer in, och modellens gissning sparas i "seen_as", så att det går att redovisa vad
# stationen själv såg. En fågel som admin själv valt i rullistan (efterhand.py, late.chosen) ändras inte.
MAGPIE_RULE = "regel 2026-12-17: alla fåglar är skator"


def _magpie(e: dict) -> bool:
    """Gör en fågel till skata. Sant om händelsen ändrades."""
    if e.get("group") != "fågel" or e.get("class") == "Magpie" or (e.get("late") or {}).get("chosen"):
        return False
    e["seen_as"], e["class"], e["set_by"] = e.get("class"), "Magpie", MAGPIE_RULE
    return True


# Ungefärlig plats för solens tider: en ort, aldrig stationens exakta position.
SUN_PLACE = {"lat": 58.41, "lon": 15.62}       # Linköping (Marcus, 2026-11-29)


def sun_times(t: float, lat: float = SUN_PLACE["lat"], lon: float = SUN_PLACE["lon"]) -> tuple:
    """Soluppgång och solnedgång (unixtid) för det svenska dygn som t ligger i.

    Solekvationen (som i NOAA:s förenklade beräkning), noggrann på ett par minuter. Solen räknas
    som uppe när dess övre kant syns över horisonten (−0,833°). Ger (None, None) vid midnattssol
    eller polarnatt, vilket aldrig händer i Mellansverige.
    """
    import math
    noon = midnight(t) + 12 * 3600
    n = math.ceil(noon / 86400 + 2440587.5 - 2451545.0 + 0.0008)
    j_star = n - lon / 360
    m = math.radians((357.5291 + 0.98560028 * j_star) % 360)
    c = 1.9148 * math.sin(m) + 0.02 * math.sin(2 * m) + 0.0003 * math.sin(3 * m)
    lam = math.radians((math.degrees(m) + c + 180 + 102.9372) % 360)
    transit = 2451545.0 + j_star + 0.0053 * math.sin(m) - 0.0069 * math.sin(2 * lam)
    dec = math.asin(math.sin(lam) * math.sin(math.radians(23.4397)))
    phi = math.radians(lat)
    cos_w = (math.sin(math.radians(-0.833)) - math.sin(phi) * math.sin(dec)) / (math.cos(phi) * math.cos(dec))
    if not -1 <= cos_w <= 1:
        return None, None
    w = math.degrees(math.acos(cos_w)) / 360
    to_unix = lambda jd: (jd - 2440587.5) * 86400
    return to_unix(transit - w), to_unix(transit + w)


def sun_info(now: float) -> dict:
    rise, sset = sun_times(now)
    tomorrow, _ = sun_times(now + 86400)
    up = rise is not None and rise <= now < sset
    return {"up": up, "rise": rise and round(rise), "set": sset and round(sset), "next_rise": tomorrow and round(tomorrow),
            "place": "Linköping"}


def briefing(night: list[dict], granted_today: list[dict], now: float, lang: str) -> str:
    """Raden överst på startsidan: solen, natten och Lennart.

    Ekorrar är dagdjur och ser dåligt i mörker, så när solen är nere sover Lennart.
    """
    sun = sun_info(now)
    rise, sset, nxt = sun["rise"], sun["set"], sun["next_rise"]
    before_sunrise = rise is not None and now < rise
    after_sunset = sset is not None and now >= sset
    night_denied = [e for e in night if e["kind"] == "denied"]
    n = len(granted_today)
    parts = []
    if lang == "sv":
        if after_sunset:
            parts.append(f"Solen gick ner kl. {clock(sset, 'sv')}. Ekorrar ser dåligt i mörker, så Lennart har gått och lagt sig.")
            if n:
                parts.append(f"Idag kom han {'en gång' if n == 1 else f'{n} gånger'}.")
            else:
                parts.append("Han syntes inte idag.")
            if nxt:
                parts.append(f"Solen går upp igen kl. {clock(nxt, 'sv')}.")
            return " ".join(parts)
        if not night_denied:
            parts.append("Natten var lugn. Inga incidenter.")
        elif len(night_denied) == 1:
            e = night_denied[0]
            parts.append(f"I natt avvisades {a_name(e, 'sv')} kl. {clock(e['t'], 'sv')}.")
        else:
            parts.append(f"I natt avvisades {len(night_denied)} obehöriga. Senast kl. {clock(night_denied[-1]['t'], 'sv')}.")
        if before_sunrise:
            parts.append(f"Det är fortfarande mörkt, och ekorrar ser dåligt i mörker. Lennart sover nog i boet. "
                         f"Solen går upp kl. {clock(rise, 'sv')}.")
        elif n and local(granted_today[0]["t"]).hour < 11:
            parts.append(f"Lennart åt frukost kl. {clock(granted_today[0]['t'], 'sv')}. Solen är uppe till kl. {clock(sset, 'sv')}.")
        elif n:
            parts.append(f"Lennart har varit här {'en gång' if n == 1 else f'{n} gånger'} idag, senast kl. "
                         f"{clock(granted_today[-1]['t'], 'sv')}. Solen är uppe till kl. {clock(sset, 'sv')}.")
        elif rise is not None:
            parts.append(f"Solen gick upp kl. {clock(rise, 'sv')} och Lennart har inte synts än. Det är ljust till kl. {clock(sset, 'sv')}.")
        else:
            parts.append("Lennart har inte synts idag.")
    else:
        if after_sunset:
            parts.append(f"The sun set at {clock(sset, 'en')}. Squirrels see poorly in the dark, so Lennart has gone to bed.")
            parts.append(f"He came {'once' if n == 1 else f'{n} times'} today." if n else "He was not seen today.")
            if nxt:
                parts.append(f"The sun rises again at {clock(nxt, 'en')}.")
            return " ".join(parts)
        if not night_denied:
            parts.append("The night was quiet. No incidents.")
        elif len(night_denied) == 1:
            e = night_denied[0]
            parts.append(f"Overnight, {a_name(e, 'en')} was turned away at {clock(e['t'], 'en')}.")
        else:
            parts.append(f"Overnight, {len(night_denied)} intruders were turned away. Latest at {clock(night_denied[-1]['t'], 'en')}.")
        if before_sunrise:
            parts.append(f"It is still dark, and squirrels see poorly in the dark. Lennart is probably asleep in his nest. "
                         f"The sun rises at {clock(rise, 'en')}.")
        elif n and local(granted_today[0]["t"]).hour < 11:
            parts.append(f"Lennart had breakfast at {clock(granted_today[0]['t'], 'en')}. The sun is up until {clock(sset, 'en')}.")
        elif n:
            parts.append(f"Lennart has been here {'once' if n == 1 else f'{n} times'} today, latest at "
                         f"{clock(granted_today[-1]['t'], 'en')}. The sun is up until {clock(sset, 'en')}.")
        elif rise is not None:
            parts.append(f"The sun rose at {clock(rise, 'en')} and Lennart has not shown up yet. It is light until {clock(sset, 'en')}.")
        else:
            parts.append("Lennart has not been seen today.")
    return " ".join(parts)
