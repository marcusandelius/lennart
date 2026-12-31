"""Webbdelen för Lennarts matstation.

Adresser:
  GET  /  /logg  /logg/<id>  /efterlysta  /om-lennart
                         Den publika webbplatsen på svenska (se webbplats.py). Engelska under /en.
  GET  /status  /dossier  Flyttade till /om-lennart (den tekniska statusen ligger under #station).
  GET  /demo             Demo av besöksliggaren med AI-genererade bilder.
  GET  /api/events       Loggen som JSON (?kind=granted|denied|featured, ?before=tid, ?limit=).
  GET  /api/today        Dagens läge: senaste händelsen, nötter, nekade, hotnivå, briefing.
  GET  /api/wanted       Nekade besök, senaste först, och antalet per art.
  GET  /media/e/<id>.jpg Bilden till en händelse (och -card.jpg, delningskortet, och -face.jpg, närbilden till Efterlysta).
  POST /api/device/event Stationen skickar en händelse med bild (kräver enhetsnyckel).
  POST /api/admin/events/<id>/delete  Ta bort en händelse och dess bilder (kräver inloggning).
  POST /api/admin/events/<id>/wrong   Markera eller avmarkera fel beslut ({"wrong": bool, "note": text}).
  POST /api/admin/events/<id>/title  Namnge besöket ({"title": text, högst 80 tecken, tom = ta bort}).
  POST /api/admin/events/<id>/featured  Lägg till eller ta bort i loggens Highlights ({"featured": bool}).
  POST /api/admin/events/<id>/hidden    Dölj besöket för besökare, eller visa det igen ({"hidden": bool}).
  POST /api/admin/clips/<id>/keep  Spara klippet, så att det inte rensas efter 48 h ({"keep": bool}).
  GET  /api/cam2/alive         Ger kamera 2 bild? {"connected": true/false}, för vakten på datorn.
  POST /api/admin/clips/<id>/deny  Lägg in ett nekat besök i efterhand ur bilden vid {"at": sekunder, "species": klass} (efterhand.py).
  GET  /api/admin/wrong  Händelserna som markerats som fel beslut (kräver inloggning).
  GET  /live.mjpg        Livebilden som bildström (startar när besökaren klickar).
  GET  /api/status       Senaste rapporten från Pi:n som JSON.
  POST /api/hello       En sida öppnades: räknas som unik besökare (en gång per dygn, inget sparas).
  POST /api/kontakt     Kontaktformuläret på Om Lennart: sparas och visas i adminvyn (kontakt.py).
  GET  /api/admin/kontakt  Meddelandena från kontaktformuläret (kräver inloggning).
  POST /api/admin/kontakt/<id>  Markera som läst eller oläst ({"read": bool}) eller radera ({"delete": true}).
  POST /api/vote-click  Någon klickade på Rösta på Lennart (räknas, visas i adminvyn).
  POST /api/live/leave?s=  Startsidan stängs: räknas inte längre i Besökare nu.
  GET  /api/live/info    Om livebilden är på, antal tittare med mera.
  GET  /admin            Adminvyn (kräver inloggning).
  GET  /admin/login      Inloggningssidan.
  POST /admin/login      Logga in.
  POST /admin/logout     Logga ut.
  GET  /api/admin/state  Inställningar och läge för adminvyn (kräver inloggning).
  GET  /api/admin/session  Om webbläsaren är inloggad, så att statussidan vet om testknapparna ska visas.
  POST /api/admin/settings  Ändra inställningar (kräver inloggning).
  POST /api/admin/stats  Rätta statistiken: rekordet Flest samtidigt och klicken på Rösta (kräver inloggning).
  POST /api/admin/servo  Skicka ett kommando till Pi:n: servona, en kort skärmbild eller omstart av skärmen (kräver inloggning).
  POST /api/heartbeat    Pi:n rapporterar att den lever (kräver enhetsnyckel).
  GET  /api/live/wait    Pi:n väntar på tittare, kommandon eller nya inställningar (kräver enhetsnyckel).
  POST /api/device/settings  Pi:n skickar sin kopia av inställningarna, om servern saknar egna (kräver enhetsnyckel).
  POST /api/live/frame   Pi:n skickar en bild till livebilden (kräver enhetsnyckel).
  GET  /static/...       Logotyp, typsnitt, stilmall och demobilder.
  GET  /healthz          För Coolifys hälsokontroll.

Bara Pythons standardbibliotek, så att varje rad går att förstå och inget
behöver installeras.

Miljövariabler (sätts i Coolify, aldrig i repot):
  LENNART_DEVICE_TOKEN  delad nyckel som Pi:n skickar med. Samma värde i Pi:ns .env.
  ADMIN_PASSWORD        lösenord till adminvyn. Saknas det är adminvyn avstängd.
  DATA_DIR              mapp där inställningarna sparas (standard /data, en volym i Coolify).
  PORT                  port att lyssna på (standard 8000).
  SOURCE_COMMIT         commit som Coolify byggde, om Coolify skickar med den.
"""

import hmac
from datetime import datetime
import json
import os
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import re

import admin
import webbplats
from clips import LABELS, MAX_CLIP_BYTES, MAX_THUMB_BYTES, ClipStore
from hls import MAX_SEGMENT, HlsRelay
from events import CAM2_DRIFT_FIX, EventStore
from kontakt import ContactStore
import efterhand
import omklassa
import affischer
from eventvideo import EventVideos
from sightings import SightingStore
from clipdetect import MODELS as CLIP_MODELS, ClipDetector
from cam2 import MAX_CHUNK as CAM2_MAX_CHUNK, CAM2_LAG_S, Cam2
from stats import ViewerStats
from stills import StillCache
from live import (CAMERA_ROTATIONS, DISPLAY_MODES, LCD_SPI_MHZ, LIMITS, NO_FRAME_GIVE_UP_S, REC_RESOLUTIONS,
                  RESOLUTIONS, LiveRelay, Settings, clean_wifi, masked, validate_command)

PORT = int(os.environ.get("PORT", "8000"))
DEVICE_TOKEN = os.environ.get("LENNART_DEVICE_TOKEN", "")
SERVER_VERSION = os.environ.get("SOURCE_COMMIT", "")[:7] or "okänd"
DATA_DIR = os.environ.get("DATA_DIR", "/data")
MAX_BODY = 16 * 1024          # en heartbeat är några hundra byte
MAX_FRAME = 1_500_000         # en JPEG på 1280 × 720 är normalt långt mindre
STALE_AFTER_S = 120           # ingen kontakt på två minuter = Pi:n räknas som tyst
LIVE_WAIT_S = 50              # så länge Pi:ns väntande anrop hålls öppet
BOUNDARY = b"lennartbild"

# Fält som Pi:n får rapportera. Allt annat ignoreras, så att inget oväntat visas publikt.
ALLOWED_FIELDS = {
    "host": str,
    "version": str,
    "uptime_s": (int, float),
    "cpu_temp_c": (int, float),
    "network": str,
    "camera_ok": bool,
    "display_ok": bool,
    "fps": (int, float),
    "message": str,
    "throttled": str,
    "clock": (int, float),
    "camera_rotation": int,
    "display_mode": str,
    "display_info": str,
    "demo_info": str,
    "servo_ok": bool,
    "servo_info": str,
    "guard_info": str,
    "nuts_today": int,       # dagens nötter enligt vakten på stationen (timeouten räknar på den)
    "recording_ok": bool,
    "recording_info": str,
    "stream_ok": bool,
    "stream_info": str,
    "wifi": str,
    "runner": str,
    "runner_info": str,
}
LONG_FIELDS = ("message", "servo_info", "guard_info", "recording_info", "display_info", "demo_info", "runner_info", "stream_info")
# Visas bara i adminvyn. Wifinätets namn kan avslöja var stationen står.
PRIVATE_FIELDS = ("wifi", "runner", "runner_info", "throttled", "clock")   # strypningen bara i adminvyn (2026-12-02)

HERE = Path(__file__).parent
PAGES = {name: (HERE / f"{name}.html").read_text(encoding="utf-8") for name in ("demo", "admin", "login", "clips", "kamera2", "tv")}

# Statiska filer läses in en gång vid start. Bara filer som finns här kan hämtas,
# så en adress som /static/../app.py ger 404 i stället för att läsa utanför mappen.
CONTENT_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".jpg": "image/jpeg",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".bin": "application/octet-stream",
    ".png": "image/png",
}
STATIC_DIR = HERE / "static"
STATIC_FILES = {
    "/static/" + f.relative_to(STATIC_DIR).as_posix(): (f.read_bytes(), CONTENT_TYPES[f.suffix])
    for f in sorted(STATIC_DIR.rglob("*"))
    if f.is_file() and f.suffix in CONTENT_TYPES
}
# Stora filer ligger färdigkomprimerade (three.js och 3D-modellen). De hämtas utan .gz och skickas
# med Content-Encoding: gzip, som alla webbläsare packar upp själva.
STATIC_GZ = {
    "/static/" + f.relative_to(STATIC_DIR).as_posix()[:-3]: (f.read_bytes(), CONTENT_TYPES[Path(f.stem).suffix])
    for f in sorted(STATIC_DIR.rglob("*.gz"))
    if f.is_file() and Path(f.stem).suffix in CONTENT_TYPES
}

_lock = threading.Lock()
_history: deque = deque(maxlen=50)  # i minnet: nollställs vid omstart
_wifi: dict = {}                    # stationens senaste wifirapport, bara för adminvyn

settings = Settings(DATA_DIR)
relay = LiveRelay(settings)
clips = ClipStore(DATA_DIR)
clips.prune_start()                 # första starten med rensningen: fristen börjar nu (clips.py)
stats = ViewerStats(DATA_DIR, secret=DEVICE_TOKEN)   # nyckeln gör dygnets besökarkoder stabila över omstarter
hls = HlsRelay()
still1, still2 = StillCache(), StillCache()   # stillbilder för skärmar med en videoavkodare (server/stills.py)
sightings = SightingStore()
clipdetect = ClipDetector(DATA_DIR, clips.path)
# Kamera 2: samma modell som klipptestet, för suddningen och för igenkänningen. Ser den Lennart, eller en
# fågel eller ett annat djur, skickas det till stationen som ett kommando, som vakten räknar som en titt (pi/guard.py).
cam2 = Cam2(DATA_DIR, clips, get_detector=lambda: clipdetect._model("yolov8n-oiv7"),
            get_checker=lambda: clipdetect._checker(),
            on_squirrel=lambda look: relay.add_command({"action": "cam2_look", **look}),
            on_other=lambda look: relay.add_command({"action": "cam2_other", **look}))
cam2.configure(settings.values)
_fixed = clips.fix_cam2_lag(CAM2_LAG_S)
if _fixed:
    print(f"Klippen: kamera 2:s starttid rättad i {_fixed} klipp", flush=True)
_fixed = clips.fix_cam2_drift(*CAM2_DRIFT_FIX)
if _fixed:
    print(f"Klippen: kamera 2 flyttad {CAM2_DRIFT_FIX[2]:g} s i {_fixed} klipp (klockslagen hade glidit)", flush=True)
events = EventStore(DATA_DIR)
contacts = ContactStore(DATA_DIR)     # kontaktformuläret på Om Lennart (kontakt.py)
_cam2_motion_sent = 0.0       # när rörelse i kamera 2 senast skickades till stationen
event_videos = EventVideos(events, hls, cam2)     # ett klipp från varje kamera till varje händelse
# Besök 0243 var en katt, inte Lennart: görs om till nekat en gång (omklassa.py, Marcus 2026-12-15).
# Efter det: handplockade bilder till affischerna under Efterlysta (affischer.py, Marcus 2026-12-16). I samma tråd,
# så att kattbesökens bilder görs efter omgörningen.
def _omklassa_och_affischer() -> None:
    omklassa.run(events, lambda: clipdetect._model("yolov8n-oiv7"))
    affischer.run(events)


threading.Thread(target=_omklassa_och_affischer, name="omklassa", daemon=True).start()
_today_cache: dict = {"at": 0.0, "data": None}
MAX_EVENT = 2_200_000         # händelse med bild och delningskort, base64
MEDIA = re.compile(r"^/media/e/([0-9a-f]{8,32})(-card|-cam2|-face)?\.jpg$")
# Klippen har adresser utan .mp4 sedan 2026-12-16 (events.py). Cloudflare ser en .mp4-adress som en fil att spara:
# första frågorna från varje Cloudflare-nod fick då hela filen (200, utan Accept-Ranges) i stället för den bit som
# efterfrågades (206), och ett sådant klipp går inte att spola i. Kamera 2 i Lennarts dag hoppade tillbaka till
# början om och om igen. En adress utan filändelse skickar Cloudflare rakt hit (DYNAMIC), med Range orörd.
# Gamla adresser med .mp4 fungerar fortfarande, till exempel i sidor som redan ligger i någons webbläsare.
MEDIA_VIDEO = re.compile(r"^/media/e/([0-9a-f]{8,32})-(cam1|cam2|cam2s)(?:\.mp4)?$")
EVENT_ONE = re.compile(r"^/api/event/([0-9a-f]{8,32})$")
EVENT_DELETE = re.compile(r"^/api/admin/events/([0-9a-f]{8,32})/delete$")
EVENT_WRONG = re.compile(r"^/api/admin/events/([0-9a-f]{8,32})/wrong$")
EVENT_FEATURED = re.compile(r"^/api/admin/events/([0-9a-f]{8,32})/featured$")
VIEW_COOKIE = "lss_vy"     # "besokare" när admin ser sidan som en besökare (lss.js)
EVENT_HIDDEN = re.compile(r"^/api/admin/events/([0-9a-f]{8,32})/hidden$")
CONTACT_ONE = re.compile(r"^/api/admin/kontakt/([0-9a-f]{16})$")
EVENT_TITLE = re.compile(r"^/api/admin/events/([0-9a-f]{8,32})/title$")
# Sökrobotar, förhandsvisningar och automatiska webbläsare räknas inte som besökare.
BOT_UA = re.compile(r"bot|crawl|spider|slurp|preview|facebookexternalhit|embedly|headless|lighthouse|python|curl|wget", re.I)
HOST_OK = re.compile(r"^[a-z0-9.-]+(:[0-9]+)?$")
CLIP_FILE = re.compile(r"^/api/admin/clips/([0-9a-f-]+)\.(mp4|jpg)$")
CLIP_ACTION = re.compile(r"^/api/admin/clips/([0-9a-f-]+)/(label|delete|keep|deny)$")
CLIP_DETECT = re.compile(r"^/api/admin/clips/([0-9a-f-]+)/detect$")
CLIP_UPLOAD = re.compile(r"^/api/clips/([0-9a-f-]+)(/thumb)?$")


def clean_report(raw: dict) -> dict:
    report = {}
    for key, kind in ALLOWED_FIELDS.items():
        value = raw.get(key)
        if isinstance(value, kind) and not (kind is not bool and isinstance(value, bool)):
            report[key] = value[:(200 if key in LONG_FIELDS else 80)] if isinstance(value, str) else value
    return report


def status_payload(public: bool = False) -> dict:
    with _lock:
        latest = _history[-1] if _history else None
        count = len(_history)
    now = time.time()
    if latest is None:
        return {"online": False, "seen_ago_s": None, "report": None,
                "server_version": SERVER_VERSION, "heartbeats": 0}
    ago = now - latest["received_at"]
    report = latest["report"]
    # Hur mycket stationens klocka skiljer sig från serverns, med nätets fördröjning (oftast under en sekund).
    clock = report.get("clock")
    clock_offset = round(clock - latest["received_at"], 2) if isinstance(clock, (int, float)) else None
    if public:
        report = {k: v for k, v in report.items() if k not in PRIVATE_FIELDS}
    return {
        "online": ago < STALE_AFTER_S,
        "seen_ago_s": round(ago),
        "report": report,
        **({} if public else {"clock_offset_s": clock_offset, "now": round(now, 3)}),
        "server_version": SERVER_VERSION,
        "heartbeats": count,
    }


def live_info() -> dict:
    """Livebildens läge och tittarsiffrorna, för startsidan. Inget om enskilda besökare."""
    info = relay.info()
    # viewers: de som ser HLS-strömmen plus reservbilden (MJPEG). online: Besökare nu, de som har startsidan
    # öppen (även under reprisen), eller tittarna om de är fler (till exempel en inbäddad ström).
    watching = info["viewers"] + hls.viewer_count()
    # Besökare nu (2026-12-02): varje sida räknas en gång, oavsett om den hörs av via startsidans anrop, via
    # videoströmmen eller båda. Förut var det det största av de två talen, så att en tittare som bara syntes i
    # det ena (till exempel TV-läget) kunde försvinna ur siffran.
    online = max(info["viewers"] + len(stats.present_ids() | hls.viewer_ids()), stats.online_now())
    stats.viewers(max(watching, online))   # Flest samtidigt: besökare på startsidan, eller tittare om fler
    return {**info, "viewers": watching, "online": max(watching, online), "hls": hls.info(), "stats": stats.snapshot(),
            # Kamera 2 visas som bild i bilden på startsidan när den sänder och admin har slagit på det.
            # Bara när kamera 2 ger bild, inte bara skickar bitar (2026-12-11). Annars syns en frusen ruta i hörnet.
            "cam2": bool(settings.values["cam2_public"] and cam2.producing()),
            "cam2_motion": bool(settings.values["cam2_public"] and cam2.producing() and cam2.motion_since is not None)}


def device_reply() -> dict:
    """Svaret till Pi:n: inställningar och kommandon, plus tittarsiffrorna så att stationen har en kopia."""
    return {**relay.device_reply(), "stats": stats.snapshot(), "needs_stats": stats.fresh}


def wifi_payload() -> dict | None:
    with _lock:
        if not _wifi:
            return None
        return {**{k: v for k, v in _wifi.items() if k != "received_at"},
                "age_s": round(time.time() - _wifi["received_at"])}


class Handler(BaseHTTPRequestHandler):
    server_version = "lennart"
    sys_version = ""

    # ---------- hjälpfunktioner ----------

    def _send(self, status: int, body: bytes, content_type: str, cache: str = "no-store", headers=()) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        for name, value in headers:
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: dict) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def _html(self, page: str, status: int = 200, **values) -> None:
        html = PAGES[page]
        for key, value in values.items():
            html = html.replace("{{" + key + "}}", value)
        self._send(status, html.encode(), "text/html; charset=utf-8", "no-cache",
                   [("X-Frame-Options", "DENY"), ("Referrer-Policy", "same-origin")])

    # ---------- den publika webbplatsen (webbplats.py) ----------

    def _host(self) -> str:
        host = self.headers.get("Host", "").lower()
        return host if HOST_OK.match(host) else "lennart.cam"

    def _page(self, page: str, lang: str, status: int = 200, cache: str = "no-cache", **kw) -> None:
        body = webbplats.render(page, lang, host=self._host(), server_version=SERVER_VERSION, **kw)
        self._send(status, body.encode(), "text/html; charset=utf-8", cache,
                   [("X-Frame-Options", "DENY"), ("Referrer-Policy", "same-origin"), ("Content-Language", lang)])

    def _site(self, page: str, lang: str) -> None:
        S = webbplats.STRINGS[lang]
        routes = {k: v[lang] for k, v in webbplats.ROUTES.items()}
        alt = webbplats.ROUTES[page][webbplats.other(lang)]
        title = {"live": S["live_title"], "log": f"{S['log_title']} · Lennart.cam",
                 "wanted": f"{S['wanted_title']} · Lennart.cam", "about": f"{S['about_title']} · Lennart.cam"}[page]
        desc = {"live": S["live_desc"], "log": S["log_desc"], "wanted": S["wanted_desc"], "about": S["about_desc"]}[page]
        values = dict(routes)
        if page == "about":
            values["hw"] = webbplats.hw_list(lang)
            values["trailer"] = webbplats.trailer_section(lang)
            # Beskriv regeln som faktiskt används: med Ekorrkoll nämns dubbelkollen (detect.judge).
            values["how3"] = S["d_how3_check"] if settings.values.get("recog_method") == "ekorrkoll" else S["d_how3"]
        self._page(page, lang, title=title, description=desc, alt_path=alt, canonical=routes[page], body_values=values)

    def _case(self, eid: str, lang: str) -> None:
        other = webbplats.other(lang)
        as_admin = self._admin_view()
        e = events.get(eid, admin=as_admin)
        # Ett dolt besök (2026-12-16) sparas aldrig i någon cache: admin och besökare får olika svar på samma adress.
        cache = "private, no-store" if events.is_hidden(eid) else "no-cache"
        if e is None:
            S = webbplats.STRINGS[lang]
            self._page("missing", lang, 404, cache=cache, title=f"{S['missing_title']} · Lennart.cam", description=S["missing_text"],
                       alt_path=webbplats.CASE_PREFIX[other] + eid, canonical=webbplats.CASE_PREFIX[lang] + eid,
                       body_values={"log": webbplats.ROUTES["log"][lang]})
            return
        older, newer = events.neighbors(eid, admin=as_admin)
        title, desc, values = webbplats.case_values(e, lang, older, newer)
        self._page("case", lang, cache=cache, title=title, description=desc, alt_path=webbplats.CASE_PREFIX[other] + eid,
                   canonical=webbplats.CASE_PREFIX[lang] + eid, body_values=values, og_image=e["card"] or e["img"] or "")

    def _redirect(self, location: str, cookie: str | None = None) -> None:
        headers = [("Location", location)]
        if cookie:
            headers.append(("Set-Cookie", cookie))
        self._send(303, b"", "text/plain; charset=utf-8", headers=headers)

    def _client_ip(self) -> str:
        # lennart.cam går via Cloudflare, som skickar besökarens adress i CF-Connecting-IP.
        # Utan den skulle alla besökare se ut att komma från Cloudflares adresser och dela
        # samma spärr efter felaktiga inloggningar.
        cloudflare = self.headers.get("CF-Connecting-IP", "").strip()
        if cloudflare:
            return cloudflare
        # Annars: bakom Coolifys proxy (Traefik) är sista adressen i X-Forwarded-For den som proxyn såg.
        forwarded = self.headers.get("X-Forwarded-For", "")
        return forwarded.split(",")[-1].strip() if forwarded else self.client_address[0]

    def _same_origin(self) -> bool:
        # Skydd mot att en annan webbplats skickar formulär hit (CSRF), utöver SameSite-kakan.
        origin = self.headers.get("Origin")
        return origin is None or urlparse(origin).netloc == self.headers.get("Host", "")

    def _admin_ok(self) -> bool:
        return admin.valid(admin.token_from_cookie(self.headers.get("Cookie")))

    def _admin_view(self) -> bool:
        """Inloggad admin som ser sidan som admin. Under ADMIN uppe till höger kan admin välja att se sidan som
        en besökare (2026-12-16). Valet sparas i kakan lss_vy, och då visas inga dolda besök. Inloggningen och
        kontrollrummet påverkas inte."""
        cookies = dict(part.strip().partition("=")[::2] for part in (self.headers.get("Cookie") or "").split(";"))
        return cookies.get(VIEW_COOKIE) != "besokare" and self._admin_ok()

    def _device_ok(self) -> bool:
        if not DEVICE_TOKEN:
            self._json(503, {"fel": "Servern saknar LENNART_DEVICE_TOKEN"})
            return False
        sent = self.headers.get("Authorization", "")
        if not hmac.compare_digest(sent.encode(), f"Bearer {DEVICE_TOKEN}".encode()):
            self._json(401, {"fel": "Fel eller saknad enhetsnyckel"})
            return False
        return True

    def _read_body(self, limit: int) -> bytes | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = -1
        if not 0 < length <= limit:
            self._json(413, {"fel": "Fel storlek på meddelandet"})
            return None
        return self.rfile.read(length)

    def _read_json(self, limit: int) -> dict | None:
        body = self._read_body(limit)
        if body is None:
            return None
        try:
            data = json.loads(body)
            if not isinstance(data, dict):
                raise ValueError
            return data
        except ValueError:
            self._json(400, {"fel": "Ogiltig JSON"})
            return None

    # ---------- GET ----------

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path in webbplats.PATHS:
            self._site(*webbplats.PATHS[path])
        elif webbplats.CASE_PATH.match(path):
            m = webbplats.CASE_PATH.match(path)
            self._case(m.group(2), m.group(1) or "sv")
        elif path in ("/status", "/dossier", "/en/dossier"):
            # Gamla adresser: statussidan och dossiern heter nu Om Lennart.
            target = {"/status": "/om-lennart#station", "/dossier": "/om-lennart", "/en/dossier": "/en/about"}[path]
            self._send(301, b"", "text/plain; charset=utf-8", "public, max-age=3600", [("Location", target)])
        elif path == "/api/events":
            query = parse_qs(urlparse(self.path).query)
            try:
                before = float(query["before"][0]) if "before" in query else None
                limit = max(1, min(100, int(query.get("limit", ["40"])[0])))
            except ValueError:
                self._json(400, {"fel": "Ogiltig fråga"})
                return
            kind = query.get("kind", [""])[0]
            # ?admin=1: med dolda besök (2026-12-16). En egen adress som aldrig sparas, så att ingen cache
            # kan ge besökare adminsvaret.
            as_admin = query.get("admin", [""])[0] == "1"
            if as_admin and not self._admin_view():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if kind == "featured":   # Highlights: handplockade av admin, alla på en gång
                found = events.featured_list(admin=as_admin)[:limit]
            else:
                found = events.page(before, limit + 1, kind if kind in ("granted", "denied") else None, admin=as_admin)
            self._send(200, json.dumps({"events": found[:limit], "more": len(found) > limit}, ensure_ascii=False).encode(),
                       "application/json; charset=utf-8", "private, no-store" if as_admin else "public, max-age=10")
        elif path == "/api/admin/kontakt":
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            self._json(200, contacts.listing())
        elif path == "/api/admin/wrong":
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            self._json(200, {"events": events.wrong_list()})
        elif path == "/api/today":
            now = time.time()
            if _today_cache["data"] is None or now - _today_cache["at"] > 2:
                data = events.today(settings.values.get("guard_max_per_day", 20))
                data["notice"] = settings.values["site_notice"].strip()
                data["notice_kind"] = settings.values["site_notice_kind"]
                data["notice_link"] = settings.values["site_notice_link"].strip() if data["notice"] else ""
                _today_cache["data"] = json.dumps(data, ensure_ascii=False).encode()
                _today_cache["at"] = now
            self._send(200, _today_cache["data"], "application/json; charset=utf-8", "public, max-age=3")
        elif path == "/api/wanted":
            self._send(200, json.dumps(events.wanted(), ensure_ascii=False).encode(),
                       "application/json; charset=utf-8", "public, max-age=30")
        elif MEDIA_VIDEO.match(path):
            m = MEDIA_VIDEO.match(path)
            file = events.video_path(m.group(1), m.group(2))
            if file is None:
                self._json(404, {"fel": "Klippet finns inte"})
            else:
                # private: Cloudflare sparar inte klippet utan skickar varje Range-fråga vidare hit, så att
                # Safari alltid får svar i delar (206). Ett nytt klipp som Cloudflare inte hade sparat än
                # fick annars hela filen (200), och då visade iPhone en överstruken play-knapp (2026-11-30).
                self._send_ranged(file, "video/mp4", "private, max-age=86400")
        elif EVENT_ONE.match(path):
            # En händelse, så att rapportsidan ser när videon är klar.
            eid = EVENT_ONE.match(path).group(1)
            e = events.get(eid, admin=self._admin_view())
            # Dolda besök: samma adress ger olika svar för admin och besökare, så svaret sparas inte.
            cache = "private, no-store" if events.is_hidden(eid) else "public, max-age=5"
            if e is None:
                self._send(404, json.dumps({"fel": "Finns inte"}).encode(), "application/json; charset=utf-8", cache)
            else:
                e.pop("report", None)
                self._send(200, json.dumps(e, ensure_ascii=False).encode(), "application/json; charset=utf-8", cache)
        elif MEDIA.match(path):
            m = MEDIA.match(path)
            data = events.image(m.group(1), m.group(2) == "-card", (m.group(2) or "")[1:] if m.group(2) in ("-cam2", "-face") else "")
            if data is None:
                self._json(404, {"fel": "Bilden finns inte"})
            else:
                # En händelses bild ändras aldrig. Tas den bort försvinner den ur loggen direkt,
                # men kan ligga kvar en stund i webbläsarnas cache.
                self._send(200, data, "image/jpeg", "public, max-age=86400")
        elif path == "/demo":
            self._html("demo")
        elif path in STATIC_FILES:
            body, content_type = STATIC_FILES[path]
            # En timme i webbläsarens cache räcker, och ändringar syns snart efter en deploy.
            # Frågas det efter en annan version (?v=) än den här servern har får svaret inte cachas.
            # Under en deploy svarar den gamla och den nya containern en kort stund samtidigt, och då
            # sparade Cloudflare 2026-11-30 gamla lss.js under den nya versionens adress i flera timmar.
            wanted = parse_qs(urlparse(self.path).query).get("v", [None])[0]
            cache = "no-store" if wanted is not None and wanted != SERVER_VERSION else "public, max-age=3600"
            self._send(200, body, content_type, cache)
        elif path in STATIC_GZ:
            body, content_type = STATIC_GZ[path]
            self._send(200, body, content_type, "public, max-age=86400",
                       [("Content-Encoding", "gzip"), ("Vary", "Accept-Encoding")])
        elif path == "/api/status":
            self._json(200, status_payload(public=True))
        elif path == "/api/live/info":
            # Startsidan skickar sitt sid-id (?s=) så länge den syns, för Besökare nu. Andra sidor skickar inget.
            query = parse_qs(urlparse(self.path).query)
            if query.get("h", ["0"])[0] != "1":
                stats.present(query.get("s", [None])[0])
            self._json(200, live_info())
        elif path in ("/api/live/sightings", "/api/admin/sightings"):
            # Vad igenkänningen ser. Startsidan får bara djur, adminvyn allt (se server/sightings.py).
            public = path == "/api/live/sightings"
            if not public and not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            try:
                since = float(parse_qs(urlparse(self.path).query).get("since", ["0"])[0])
            except ValueError:
                since = 0.0
            self._json(200, {"now": round(time.time(), 3),
                             "looks": sightings.recent(since, public, settings.values.get("motion_sensitivity", 10)),
                             "nyar_test": relay.nyar_test_info()})
        elif path == "/api/device/clip-labels":
            # Märkningarna från klipparkivet, för utvärderingen på stationen (pi/detect.py --eval).
            if self._device_ok():
                self._json(200, {"labels": {c["id"]: c["label"] for c in clips.list() if c.get("label")}})
        elif path == "/hls/live.m3u8":
            if not settings.values["live_enabled"]:
                self._json(503, {"fel": "Livebilden är avstängd"})
                return
            if not hls.available():
                self._json(404, {"fel": "Ingen videoström från stationen just nu"})
                return
            sid = parse_qs(urlparse(self.path).query).get("s", [None])[0]
            if hls.seen(sid):
                stats.session(sid)
                ua = self.headers.get("User-Agent", "")
                if not BOT_UA.search(ua):
                    stats.visitor(self._client_ip(), ua)
            stats.viewers(relay.viewers + hls.viewer_count())
            self._send(200, hls.playlist().encode(), "application/vnd.apple.mpegurl", "no-cache, no-store")
        elif path == "/hls/still.jpg":
            # Stillbild av kamera 1, för den lilla bilden på skärmar som bara spelar en video åt gången.
            latest = hls.latest() if settings.values["live_enabled"] and hls.available() else None
            jpeg = still1.get(latest[0], lambda: latest[1]) if latest else None
            if jpeg is None:
                self._json(404, {"fel": "Ingen bild från stationen just nu"})
            else:
                self._send(200, jpeg, "image/jpeg", "no-store")
        elif path.startswith("/hls/") and path.endswith(".ts"):
            data = hls.segment(path[len("/hls/"):])
            if data is None:
                self._json(404, {"fel": "Biten finns inte längre"})
            else:
                # Varje bit har ett unikt namn och ändras aldrig, så den får sparas en stund.
                self._send(200, data, "video/mp2t", "public, max-age=60")
        elif path == "/live.mjpg":
            # ?admin=1 är adminvyns kamerabild: kräver inloggning och fungerar även när livebilden är av.
            admin_view = parse_qs(urlparse(self.path).query).get("admin") == ["1"]
            if admin_view and not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            self._stream_live(admin_view)
        elif path == "/api/live/wait":
            if self._device_ok():
                query = parse_qs(urlparse(self.path).query)
                try:
                    known = int(query.get("v", ["0"])[0])
                except ValueError:
                    known = 0
                relay.wait_for_device(known, timeout=LIVE_WAIT_S)
                self._json(200, device_reply())
        elif path == "/admin":
            if not admin.enabled():
                self._html("login", 503, fel="Adminvyn är inte påslagen. Sätt ADMIN_PASSWORD i Coolify.")
            elif self._admin_ok():
                self._html("admin")
            else:
                self._redirect("/admin/login")
        elif path == "/admin/login":
            self._html("login", fel="")
        elif path == "/api/admin/session":
            self._json(200, {"admin": self._admin_ok()})
        elif path == "/tv":
            # TV-läget: båda kamerorna, rutor och dagens besök på stor skärm (öppnas i TV:n eller castas).
            self._html("tv", server_version=SERVER_VERSION)
        elif path == "/kamera2":
            # Sidan på kameradatorn. Kopplingskoden ligger i adressens #-del och skickas aldrig hit i adressen.
            self._html("kamera2", server_version=SERVER_VERSION)
        elif path == "/api/cam2/alive":
            # Vakten på datorn med kamera 2 (deploy/mac/kamera2-vakt.sh) frågar här om bitarna kommer fram, och laddar
            # om fliken i Chrome om de inte gör det (2026-12-10). Säger bara ja eller nej, och räknas inte som besökare.
            # Ja bara om bitarna också blir bild (producing), inte bara kommer fram: 2026-12-11 skickade sidan
            # tomma bitar i över en timme utan att vakten reagerade.
            self._json(200, {"connected": cam2.producing()})
        elif path == "/api/cam2/config":
            if not cam2.check(self.headers.get("Authorization", "")):
                self._json(401, {"fel": "Kameran är inte kopplad, eller kopplingen är återkallad"})
                return
            v = settings.values
            self._json(200, {"server_version": SERVER_VERSION, "motion": v["cam2_motion"],
                             "motion_sensitivity": v["cam2_motion_sensitivity"], "connected": cam2.connected()})
        elif path == "/api/admin/cam2":
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            self._json(200, cam2.info())
        elif path in ("/cam2/live.m3u8", "/cam2/still.jpg") or (path.startswith("/cam2/") and path.endswith(".ts")):
            # Kamera 2 syns i adminvyn, och på startsidan när inställningen Visa kamera 2 publikt är på.
            if not settings.values["cam2_public"] and not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if path.endswith(".jpg"):
                # Stillbild av kamera 2, för skärmar som bara spelar en video åt gången (server/stills.py).
                seg = cam2.latest_segment()
                jpeg = still2.get(seg.name, seg.read_bytes) if seg else None
                if jpeg is None:
                    self._json(404, {"fel": "Ingen bild från kamera 2 just nu"})
                else:
                    self._send(200, jpeg, "image/jpeg", "no-store")
            elif path.endswith(".m3u8"):
                playlist = cam2.live_playlist()
                if playlist is None:
                    self._json(404, {"fel": "Ingen video från kamera 2 just nu"})
                else:
                    self._send(200, playlist.encode(), "application/vnd.apple.mpegurl", "no-cache, no-store")
            else:
                seg = cam2.segment_path(path[len("/cam2/"):])
                if seg is None:
                    self._json(404, {"fel": "Biten finns inte längre"})
                else:
                    self._send(200, seg.read_bytes(), "video/mp2t",
                               "public, max-age=60" if settings.values["cam2_public"] else "private, max-age=60")
        elif path == "/api/admin/state":
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            self._json(200, {
                "settings": settings.values,
                "persisted": settings.persisted,
                "resolutions": list(RESOLUTIONS),
                "rec_resolutions": list(REC_RESOLUTIONS),
                "rotations": list(CAMERA_ROTATIONS),
                "display_modes": list(DISPLAY_MODES),
                "lcd_spi_mhz": list(LCD_SPI_MHZ),
                "limits": LIMITS,
                "live": live_info(),
                "status": status_payload(),
                "clips": clips.summary(),
                "wifi": wifi_payload(),
                "test": cam2.test_info(),
                "stats": {**stats.snapshot(), "online": stats.online_now()},
            })
        elif path == "/admin/klipp":
            if self._admin_ok():
                self._html("clips")
            else:
                self._redirect("/admin/login")
        elif path == "/api/admin/clips":
            if self._admin_ok():
                self._json(200, {"clips": clips.list(), "labels": LABELS, "bytes": clips.total_bytes(), "prune_from": round(clips.prune_start()),
                                 "max_bytes": settings.values["clips_max_gb"] * 1024 ** 3})
            else:
                self._json(401, {"fel": "Inte inloggad"})
        elif path == "/api/admin/clips.csv":
            if self._admin_ok():
                self._send(200, clips.csv(), "text/csv; charset=utf-8", "private, no-store",
                           [("Content-Disposition", 'attachment; filename="lennart-klipp.csv"')])
            else:
                self._json(401, {"fel": "Inte inloggad"})
        elif CLIP_DETECT.match(path):
            # Igenkänningen på ett klipp: hur långt den kommit och fynden hittills (server/clipdetect.py).
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            clip_id = CLIP_DETECT.match(path).group(1)
            query = parse_qs(urlparse(self.path).query)
            model = query.get("model", ["yolov8n-oiv7"])[0]
            try:
                since = max(0, int(query.get("since", ["0"])[0]))
            except ValueError:
                since = 0
            if not clips.valid_id(clip_id) or model not in CLIP_MODELS:
                self._json(400, {"fel": "Okänt klipp eller modell"})
                return
            ok, why = clipdetect.available()
            self._json(200, {**clipdetect.status(clip_id, model, since), "models": list(CLIP_MODELS),
                             "available": ok, "why": why})
        elif CLIP_FILE.match(path):
            if self._admin_ok():
                clip_id, kind = CLIP_FILE.match(path).groups()
                self._send_clip_file(clip_id, kind)
            else:
                self._json(401, {"fel": "Inte inloggad"})
        elif path == "/healthz":
            self._send(200, b"ok", "text/plain; charset=utf-8")
        else:
            self._json(404, {"fel": "Finns inte"})

    def _send_ranged(self, file, content_type: str, cache: str, noindex: bool = False) -> None:
        """Skicka en fil i delar (Range), så att webbläsaren kan spola i en video och så att
        Safari över huvud taget spelar upp den."""
        try:
            size = file.stat().st_size
        except OSError:
            self._json(404, {"fel": "Finns inte"})
            return
        start, end, status = 0, size - 1, 200
        wanted = re.match(r"^bytes=(\d*)-(\d*)$", self.headers.get("Range", "").strip())
        if wanted and size > 0 and (wanted.group(1) or wanted.group(2)):
            first, last = wanted.groups()
            if first:
                start = int(first)
                end = min(int(last), size - 1) if last else size - 1
            else:  # "bytes=-500" betyder de sista 500 byten
                start = max(size - int(last), 0)
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            status = 206
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        if noindex:
            self.send_header("X-Robots-Tag", "noindex")
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        try:
            with open(file, "rb") as f:
                f.seek(start)
                remaining = end - start + 1
                while remaining > 0:
                    chunk = f.read(min(256 * 1024, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass  # webbläsaren avbröt, till exempel när man spolar

    def _send_clip_file(self, clip_id: str, kind: str) -> None:
        """Skicka en video eller miniatyrbild. Videon skickas i delar (Range), så att
        webbläsaren kan spola och så att Safari över huvud taget spelar upp den."""
        if not clips.valid_id(clip_id):
            self._json(404, {"fel": "Finns inte"})
            return
        file = clips.path(clip_id, "." + kind)
        self._send_ranged(file, "video/mp4" if kind == "mp4" else "image/jpeg", "private, max-age=3600", noindex=True)

    def _stream_live(self, admin_view: bool = False) -> None:
        """Skicka livebilden som en ström av JPEG-bilder (multipart/x-mixed-replace).

        Webbläsaren visar strömmen i en vanlig <img>. Strömmen pågår tills besökaren
        stänger eller pausar (startsidan pausar när fliken inte syns), admin stänger av
        livebilden, eller Pi:n slutar skicka bilder. Ingen tidsgräns: när inget rör sig
        skickar stationen glesa bilder, och den skickar bara en ström hur många som än tittar.
        """
        if not settings.values["live_enabled"] and not admin_view:
            self._json(503, {"fel": "Livebilden är avstängd"})
            return
        if not relay.add_viewer(admin_view):
            self._json(503, {"fel": "Många tittar just nu. Försök igen om en stund."})
            return
        if not admin_view:
            stats.session(parse_qs(urlparse(self.path).query).get("s", [None])[0])
            stats.visitor(self._client_ip(), self.headers.get("User-Agent", ""))
            stats.viewers(relay.viewers)
        try:
            self.send_response(200)
            self.send_header("Content-Type", f"multipart/x-mixed-replace; boundary={BOUNDARY.decode()}")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Connection", "close")
            self.end_headers()
            last_id, last_frame_at = relay.frame_id, time.monotonic()  # vänta på en färsk bild
            while True:
                got = relay.wait_frame(last_id, timeout=5, admin=admin_view)
                if got is None:
                    if not settings.values["live_enabled"] and not admin_view:
                        break
                    # Utan rörelse kommer bilderna glest, så vänta längre än så innan strömmen ges upp.
                    if time.monotonic() - last_frame_at > NO_FRAME_GIVE_UP_S + 2 * settings.values["live_idle_s"]:
                        break
                    continue
                last_id, jpeg = got
                last_frame_at = time.monotonic()
                self.wfile.write(b"--" + BOUNDARY + b"\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                 + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError):
            pass  # besökaren stängde fliken
        finally:
            relay.remove_viewer(admin_view)

    # ---------- POST ----------

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/hello":
            # Varje sida på lennart.cam säger hej en gång när den öppnas (navigator.sendBeacon i lss.js), så att
            # unika besökare räknas även när livebilden inte startar (2026-12-01). Samma engångskod per dygn som
            # förut. Sökrobotar och förhandsvisningar (de flesta kör inte JavaScript) räknas inte.
            ua = self.headers.get("User-Agent", "")
            if not BOT_UA.search(ua):      # Marcus räknas också, även inloggad (2026-12-02)
                stats.visitor(self._client_ip(), ua)
            self._send(204, b"", "text/plain; charset=utf-8")
        elif path == "/api/kontakt":
            # Kontaktformuläret på Om Lennart (2026-12-31). Bara från lennart.cam, se kontakt.py för skydden.
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            data = self._read_json(16_384)
            if data is None:
                return
            code, fel = contacts.add(data, self._client_ip(), data.get("lang") if isinstance(data.get("lang"), str) else "sv")
            self._json(code, {"ok": True} if code == 200 else {"fel": fel})
        elif CONTACT_ONE.match(path):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            data = self._read_json(1024)
            if data is None:
                return
            mid = CONTACT_ONE.match(path).group(1)
            done = contacts.delete(mid) if data.get("delete") is True else contacts.set_read(mid, bool(data.get("read")))
            if not done:
                self._json(404, {"fel": "Meddelandet finns inte"})
                return
            self._json(200, {"ok": True, "unread": contacts.listing()["unread"]})
        elif path == "/api/vote-click":
            # Klick på Rösta på Lennart (navigator.sendBeacon från startsidan). Visas i adminvyn.
            stats.vote_click(self._client_ip(), self.headers.get("User-Agent", ""))
            self._send(204, b"", "text/plain; charset=utf-8")
        elif path == "/api/live/leave":
            # Startsidan stängs, laddas om eller göms (navigator.sendBeacon): räkna inte besökaren i Besökare nu längre.
            stats.leave(parse_qs(urlparse(self.path).query).get("s", [None])[0])
            self._send(204, b"", "text/plain; charset=utf-8")
        elif path == "/api/heartbeat":
            if not self._device_ok():
                return
            raw = self._read_json(MAX_BODY)
            if raw is None:
                return
            with _lock:
                _history.append({"received_at": time.time(), "report": clean_report(raw)})
            self._json(200, {"ok": True})
        elif path == "/api/device/wifi":
            if self._device_ok():
                raw = self._read_json(MAX_BODY)
                if raw is None:
                    return
                with _lock:
                    _wifi.clear()
                    _wifi.update(clean_wifi(raw), received_at=time.time())
                self._json(200, {"ok": True})
        elif path == "/api/device/event":
            if not self._device_ok():
                return
            raw = self._read_json(MAX_EVENT)
            if raw is None:
                return
            new = isinstance(raw.get("id"), str) and events.get(raw["id"], admin=True) is None
            ok, why = events.add(raw)
            if ok and new:
                event_videos.schedule(raw["id"], float(raw["t"]))
            if not ok:
                self._json(400, {"fel": why})
                return
            _today_cache["data"] = None
            self._json(200, {"ok": True})
        elif EVENT_DELETE.match(path):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            if not events.delete(EVENT_DELETE.match(path).group(1)):
                self._json(404, {"fel": "Händelsen finns inte"})
                return
            _today_cache["data"] = None
            self._json(200, {"ok": True})
        elif EVENT_TITLE.match(path):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            data = self._read_json(2048)
            if data is None:
                return
            title = data.get("title", "")
            if not isinstance(title, str):
                self._json(400, {"fel": "Namnet ska vara en text"})
                return
            if not events.set_title(EVENT_TITLE.match(path).group(1), title):
                self._json(404, {"fel": "Händelsen finns inte"})
                return
            _today_cache["data"] = None
            self._json(200, {"ok": True})
        elif EVENT_FEATURED.match(path):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            data = self._read_json(1024)
            if data is None:
                return
            if not events.set_featured(EVENT_FEATURED.match(path).group(1), bool(data.get("featured"))):
                self._json(404, {"fel": "Händelsen finns inte"})
                return
            self._json(200, {"ok": True})
        elif EVENT_HIDDEN.match(path):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            data = self._read_json(1024)
            if data is None:
                return
            if not events.set_hidden(EVENT_HIDDEN.match(path).group(1), bool(data.get("hidden"))):
                self._json(404, {"fel": "Händelsen finns inte"})
                return
            _today_cache["data"] = None
            self._json(200, {"ok": True})
        elif EVENT_WRONG.match(path):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            data = self._read_json(4096)
            if data is None:
                return
            note = data.get("note", "")
            if not events.set_wrong(EVENT_WRONG.match(path).group(1), bool(data.get("wrong")), note if isinstance(note, str) else ""):
                self._json(404, {"fel": "Händelsen finns inte"})
                return
            self._json(200, {"ok": True})
        elif path == "/api/cam2/chunk":
            if not cam2.check(self.headers.get("Authorization", "")):
                self._json(401, {"fel": "Kameran är inte kopplad, eller kopplingen är återkallad"})
                return
            query = parse_qs(urlparse(self.path).query)
            data = self._read_body(CAM2_MAX_CHUNK)
            if data is None:
                return
            try:
                cam2.chunk(query.get("session", [""])[0], int(query.get("seq", ["-1"])[0]), data,
                           self.headers.get("X-Cam-Info", ""))
            except LookupError as e:
                self._json(409, {"fel": str(e), "restart": True})
                return
            except ValueError as e:
                self._json(400, {"fel": str(e)})
                return
            self._json(200, {"ok": True})
        elif path == "/api/cam2/motion":
            if not cam2.check(self.headers.get("Authorization", "")):
                self._json(401, {"fel": "Kameran är inte kopplad, eller kopplingen är återkallad"})
                return
            raw = self._read_json(512)
            if raw is None:
                return
            if raw.get("state") not in ("start", "end", "level"):
                self._json(400, {"fel": "Okänt läge"})
                return
            level = raw.get("level") if isinstance(raw.get("level"), int) else 0
            cam2.motion(raw["state"], level, settings.values)
            # Rörelse i kamera 2 håller stationens lucka öppen (pi/guard.py, 2026-12-19). Högst varannan sekund.
            global _cam2_motion_sent
            if cam2.motion_since is not None and time.time() - _cam2_motion_sent >= 2:
                _cam2_motion_sent = time.time()
                relay.add_command({"action": "cam2_motion"})
            self._json(200, {"ok": True})
        elif path in ("/api/admin/cam2/pair", "/api/admin/cam2/revoke"):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            if path.endswith("/pair"):
                token = cam2.create_token()
                print("Admin skapade en ny kopplingslänk för kamera 2", flush=True)   # aldrig koden i loggen
                self._json(200, {"link": f"/kamera2#{token}"})
            else:
                cam2.revoke()
                print("Admin återkallade kopplingen för kamera 2", flush=True)
                self._json(200, {"ok": True})
        elif path == "/api/device/sightings":
            if not self._device_ok():
                return
            raw = self._read_json(16 * 1024)
            if raw is None:
                return
            if not sightings.add(raw):
                self._json(400, {"fel": "Ogiltig titt"})
                return
            self._json(200, {"ok": True})
        elif path == "/api/hls/segment":
            if not self._device_ok():
                return
            data = self._read_body(MAX_SEGMENT)
            if data is None:
                return
            try:
                hls.add(self.headers.get("X-Run", ""), float(self.headers.get("X-Start", "0")),
                        float(self.headers.get("X-Duration", "0")), self.headers.get("X-Level", ""), data)
            except ValueError as e:
                self._json(400, {"fel": str(e)})
                return
            self._json(200, {"ok": True})
        elif path == "/api/device/stats":
            if self._device_ok():
                raw = self._read_json(4096)
                if raw is None:
                    return
                adopted = stats.adopt(raw)
                if adopted:
                    print("Tittarsiffrorna återställdes från stationens kopia", flush=True)
                self._json(200, {"adopted": adopted})
        elif path == "/api/device/settings":
            if self._device_ok():
                raw = self._read_json(64 * 1024)
                if raw is None:
                    return
                adopted = settings.adopt(raw)
                if adopted:
                    relay.notify()
                    print("Inställningarna återställdes från stationens kopia", flush=True)
                self._json(200, {"adopted": adopted})
        elif path == "/api/live/frame":
            if not self._device_ok():
                return
            if self.headers.get("Content-Type") != "image/jpeg":
                self._json(415, {"fel": "Bara image/jpeg"})
                return
            jpeg = self._read_body(MAX_FRAME)
            if jpeg is None:
                return
            if not jpeg.startswith(b"\xff\xd8"):
                self._json(400, {"fel": "Inte en JPEG-bild"})
                return
            relay.put_frame(jpeg)
            self._json(200, {"continue": relay.wanted, **device_reply()})
        elif path == "/api/admin/clips/bulk":
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            raw = self._read_json(128 * 1024)
            if raw is None:
                return
            self._bulk_clips(raw)
        elif CLIP_UPLOAD.match(path):
            if self._device_ok():
                clip_id, thumb = CLIP_UPLOAD.match(path).groups()
                self._receive_clip(clip_id, bool(thumb))
        elif CLIP_DETECT.match(path):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            clip_id = CLIP_DETECT.match(path).group(1)
            raw = self._read_json(512)
            if raw is None:
                return
            if not clips.valid_id(clip_id) or not clips.path(clip_id, ".mp4").exists():
                self._json(404, {"fel": "Klippet finns inte"})
                return
            try:
                self._json(200, clipdetect.start(clip_id, str(raw.get("model", ""))))
            except ValueError as e:
                self._json(400, {"fel": str(e)})
        elif CLIP_ACTION.match(path):
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            clip_id, action = CLIP_ACTION.match(path).groups()
            if not clips.valid_id(clip_id) or not clips.path(clip_id, ".json").exists():
                self._json(404, {"fel": "Klippet finns inte"})
                return
            if action == "delete":
                clips.delete(clip_id)
                print(f"Admin raderade klipp {clip_id}", flush=True)
                self._json(200, {"ok": True})
                return
            raw = self._read_json(512)
            if raw is None:
                return
            if action == "keep":
                # Spara klipp: klippet (och dess andra vinkel) rensas aldrig bort (clips.prune_old).
                self._json(200, clips.set_keep(clip_id, bool(raw.get("keep"))))
                return
            if action == "deny":
                # Ett nekat besök som vakten missade, ur bilden admin pausat på (efterhand.py).
                at = raw.get("at")
                if not isinstance(at, (int, float)) or isinstance(at, bool):
                    self._json(400, {"fel": "Tiden i klippet saknas."})
                    return
                # Djuret väljer admin i en rullista (efterhand.CHOICES). Modellen letar bara upp rutan, och hittar den
                # inget läggs ärendet in ändå, utan ruta (2026-12-09).
                try:
                    e = efterhand.deny_from_clip(clip_id, float(at), clips, events, event_videos, clipdetect,
                                                 str(raw.get("species") or ""))
                except ValueError as err:
                    self._json(400, {"fel": str(err)})
                    return
                _today_cache["data"] = None
                self._json(200, {"ok": True, "id": e["id"], "no": e["no"], "class": e["class"], "score": e["score"],
                                 "boxed": e["box"][2] - e["box"][0] > 0.01, "url": f"/logg/{e['id']}"})
                return
            try:
                self._json(200, clips.set_label(clip_id, raw.get("label")))
            except ValueError as e:
                self._json(400, {"fel": str(e)})
        elif path == "/admin/login":
            self._login()
        elif path == "/admin/logout":
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            admin.end_session(admin.token_from_cookie(self.headers.get("Cookie")))
            self._redirect("/", admin.cookie_header("", max_age=0))
        elif path == "/api/admin/stats":
            # Rätta statistiken: {"peak": heltal}, {"visitors": heltal} och/eller {"reset_votes": true}
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            data = self._read_json(1024)
            if data is None:
                return
            peak = data.get("peak")
            if peak is not None and (isinstance(peak, bool) or not isinstance(peak, int) or not 0 <= peak <= 100000):
                self._json(400, {"fel": "Flest samtidigt ska vara ett heltal mellan 0 och 100 000"})
                return
            visitors = data.get("visitors")
            if visitors is not None and (isinstance(visitors, bool) or not isinstance(visitors, int) or not 0 <= visitors <= 10 ** 8):
                self._json(400, {"fel": "Unika besökare ska vara ett heltal mellan 0 och 100 000 000"})
                return
            stats.correct(peak, data.get("reset_votes") is True, visitors)
            print(f"Admin rättade statistiken: {data}", flush=True)
            self._json(200, {"stats": {**stats.snapshot(), "online": stats.online_now()}})
        elif path == "/api/admin/settings":
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            changes = self._read_json(4096)
            if changes is None:
                return
            try:
                settings.update(changes)
                cam2.configure(settings.values)
                _today_cache["data"] = None  # startsidans meddelande syns vid nästa hämtning
            except ValueError as e:
                self._json(400, {"fel": str(e)})
                return
            relay.notify()  # väck strömmar och Pi:ns väntande anrop, så att ändringen gäller direkt
            print(f"Admin ändrade inställningar: {changes}", flush=True)
            self._json(200, {"settings": settings.values, "persisted": settings.persisted})
        elif path == "/api/admin/servo":
            if not self._admin_ok():
                self._json(401, {"fel": "Inte inloggad"})
                return
            if not self._same_origin():
                self._json(403, {"fel": "Fel ursprung"})
                return
            raw = self._read_json(1024)
            if raw is None:
                return
            try:
                cmd = validate_command(raw, settings.values)
            except ValueError as e:
                self._json(400, {"fel": str(e)})
                return
            command_id = relay.add_command(cmd)
            if cmd["action"] == "record_test":
                cam2.record_test(cmd["seconds"])     # kamera 2 spelar in samma tid (eller stoppar)
            print(f"Admin skickade kommando {command_id}: {masked(cmd)}", flush=True)  # aldrig wifilösenord i loggen
            reply = {"ok": True, "id": command_id}
            if not status_payload()["online"]:
                reply["varning"] = "Stationen hörs inte av. Kommandot kastas om det inte hämtas inom 20 sekunder."
            self._json(200, reply)
        else:
            self._json(404, {"fel": "Finns inte"})

    def _bulk_clips(self, raw: dict) -> None:
        """Flera klipp på en gång från klippsidan: radera, märka, eller radera alla."""
        action = raw.get("action")
        if action == "delete_all":
            removed = clips.delete_many(clips.ids())
            reply = {"ok": True, "removed": removed}
            if raw.get("clear_station") is True:
                # Annars laddar stationen upp klippen som väntar i dess kö, och de dyker upp igen.
                reply["command_id"] = relay.add_command(validate_command({"action": "clips_clear_queue"}, settings.values))
            print(f"Admin raderade alla klipp ({removed} st){', och tömde stationens kö' if 'command_id' in reply else ''}", flush=True)
            self._json(200, reply)
            return
        ids = raw.get("ids")
        if not isinstance(ids, list) or not ids or len(ids) > 5000 or not all(isinstance(i, str) for i in ids):
            self._json(400, {"fel": "Välj minst ett klipp"})
            return
        if action == "delete":
            removed = clips.delete_many(ids)
            print(f"Admin raderade {removed} klipp", flush=True)
            self._json(200, {"ok": True, "removed": removed})
        elif action == "label":
            try:
                changed = clips.label_many(ids, raw.get("label"))
            except ValueError as e:
                self._json(400, {"fel": str(e)})
                return
            self._json(200, {"ok": True, "changed": changed})
        else:
            self._json(400, {"fel": "Okänd åtgärd"})

    def _receive_clip(self, clip_id: str, thumb: bool) -> None:
        if not clips.valid_id(clip_id):
            self._json(400, {"fel": "Ogiltigt id"})
            return
        if thumb:
            if self.headers.get("Content-Type") != "image/jpeg":
                self._json(415, {"fel": "Bara image/jpeg"})
                return
            jpeg = self._read_body(MAX_THUMB_BYTES)
            if jpeg is None:
                return
            try:
                clips.save_thumb(clip_id, jpeg)
            except KeyError:
                self._json(404, {"fel": "Klippet finns inte"})
                return
            self._json(200, {"ok": True})
            return
        if self.headers.get("Content-Type") != "video/mp4":
            self._json(415, {"fel": "Bara video/mp4"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            meta = json.loads(self.headers.get("X-Clip-Meta", "{}"))
            if not isinstance(meta, dict):
                raise ValueError
        except ValueError:
            self._json(400, {"fel": "Ogiltig Content-Length eller X-Clip-Meta"})
            return
        if not 0 < length <= MAX_CLIP_BYTES:
            self._json(413, {"fel": "Klippet är för stort"})
            return
        if clips.total_bytes() + length > settings.values["clips_max_gb"] * 1024 ** 3:
            # Pi:n behåller klippet och försöker igen senare, när admin har rensat eller höjt gränsen.
            self.close_connection = True
            self._json(507, {"fel": "Klipputrymmet på servern är fullt"})
            return
        try:
            clips.save(clip_id, meta, self.rfile, length)
        except (ValueError, OSError) as e:
            self.close_connection = True
            self._json(400, {"fel": f"Klippet kunde inte sparas: {e}"})
            return
        print(f"Tog emot klipp {clip_id} ({length // 1024} kB)", flush=True)
        # Testklipp: para ihop med kamera 2:s testklipp, som startade när admin tryckte.
        if meta.get("trigger") == "test":
            clips.set_extra(clip_id, {"trigger": "testklipp"})
            try:
                saved = clips.meta(clip_id)
                cam2.pair_test(clip_id, datetime.fromisoformat(saved["started"].replace("Z", "+00:00")).timestamp())
            except (KeyError, ValueError, OSError):
                pass
        # Kamera 2 spelar in samma tid, om den är ansluten och inställningen är på.
        elif settings.values["cam2_with_station"] and cam2.connected() and meta.get("camera") != "kamera2":
            try:
                saved = clips.meta(clip_id)
                start = datetime.fromisoformat(saved["started"].replace("Z", "+00:00")).timestamp()
                cam2.record(start, start + float(saved.get("duration_s") or 10), "stationen", pair=clip_id)
            except (KeyError, ValueError, OSError) as e:
                print(f"Kamera 2: kunde inte para ihop med {clip_id}: {e}", flush=True)
        self._json(200, {"ok": True, "id": clip_id})

    def _login(self) -> None:
        if not admin.enabled():
            self._html("login", 503, fel="Adminvyn är inte påslagen. Sätt ADMIN_PASSWORD i Coolify.")
            return
        if not self._same_origin():
            self._html("login", 403, fel="Inloggningen måste ske från lennart.cam.")
            return
        ip = self._client_ip()
        if admin.locked_out(ip):
            self._html("login", 429, fel="För många felaktiga försök. Vänta en kvart och försök igen.")
            return
        body = self._read_body(2048)
        if body is None:
            return
        password = parse_qs(body.decode("utf-8", "replace")).get("password", [""])[0]
        if admin.check_password(ip, password):
            print(f"Admin loggade in från {ip}", flush=True)
            self._redirect("/admin", admin.cookie_header(admin.new_session()))
        else:
            tried = password.strip()
            print(f"Felaktigt adminlösenord från {ip}: {len(tried)} tecken, "
                  f"fingeravtryck {admin.fingerprint(tried)}", flush=True)
            self._html("login", 401, fel="Fel lösenord.")

    def log_message(self, fmt: str, *args) -> None:
        # Logga inte det som sker hela tiden: hälsokontroller och livebilder.
        line = str(args[0]) if args else ""
        if not any(p in line for p in ("/healthz", "/api/live/frame", "/api/live/wait", "/api/clips/")):
            super().log_message(fmt, *args)


def _prune_clips() -> None:
    """Klippbiblioteket: radera klipp äldre än 48 h som inte sparats (clips.prune_old). Rör aldrig loggen."""
    while True:
        time.sleep(1800)
        try:
            gone = clips.prune_old()
        except Exception as e:
            print(f"Klippen: rensningen misslyckades: {type(e).__name__}: {e}", flush=True)
            continue
        for clip_id in gone:
            for model in CLIP_MODELS:          # igenkänningstestets resultat för klippet
                (Path(DATA_DIR) / "clipdetect" / f"{clip_id}-{model}.json").unlink(missing_ok=True)
        if gone:
            print(f"Klippen: rensade {len(gone)} klipp äldre än 48 h", flush=True)


def main() -> None:
    threading.Thread(target=_prune_clips, name="klipprensning", daemon=True).start()
    if not DEVICE_TOKEN:
        print("Varning: LENNART_DEVICE_TOKEN saknas – Pi:n kommer att nekas.", flush=True)
    if not admin.enabled():
        print("Obs: ADMIN_PASSWORD saknas – adminvyn är avstängd.", flush=True)
    else:
        # Bara längden, aldrig lösenordet, så att det går att jämföra med det man skriver in.
        print(f"Adminvyn är på. Lösenordet har {len(admin.ADMIN_PASSWORD)} tecken, "
              f"fingeravtryck {admin.fingerprint(admin.ADMIN_PASSWORD)}.", flush=True)
    if not settings.persisted:
        print(f"Obs: {DATA_DIR} är ingen volym – inställningar försvinner vid nästa deploy.", flush=True)
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    httpd.daemon_threads = True  # öppna livebilder ska inte hindra omstart
    print(f"Lennart-servern lyssnar på port {PORT} (version {SERVER_VERSION})", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
