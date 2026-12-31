"""Livebilden på lennart.cam: inställningar, kommandon och vidarebefordran av bilder.

Pi:n kan inte ta emot anrop (den sitter bakom 4G-operatörens NAT), så flödet är:

  1. Pi:n håller ett anrop öppet mot /api/live/wait och väntar.
  2. När en besökare öppnar livebilden svarar servern direkt: "skicka bilder".
  3. Pi:n skickar JPEG-bilder till /api/live/frame så länge någon tittar.
  4. Servern skickar varje ny bild vidare till alla som tittar (/live.mjpg).

Ingen tittar = inga bilder skickas = ingen mobildata går åt.

Samma väntande anrop används för att skicka inställningar (t.ex. kamerans
rotation) och kommandon (t.ex. "flytta servot") till Pi:n direkt, utan att
Pi:n behöver öppna några portar.
"""

import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path

# Upplösningar som admin kan välja. Kameran levererar 1280 × 720, så större går inte.
RESOLUTIONS = {
    "426x240": (426, 240),
    "640x360": (640, 360),
    "960x540": (960, 540),
    "1280x720": (1280, 720),
}

CAMERA_ROTATIONS = (0, 90, 180, 270)  # grader medsols

# Vad 2"-skärmen på stationen visar. Igenkänningen ska sköta det själv senare,
# men tills dess kan admin växla för hand, t.ex. för att testa skärmen. "demo" lottar
# fram ACCESS GRANTED eller ACCESS DENIED när något rör sig framför kameran.
DISPLAY_MODES = ("camera", "waiting", "granted", "denied", "demo", "auto")
# SPI-hastigheter för skärmen i MHz. Långa eller lösa kopplingskablar kan kräva en lägre.
LCD_SPI_MHZ = (1, 4, 8, 16, 24, 32)

# Upplösningar för inspelade klipp. Kameran levererar 1280 × 720.
REC_RESOLUTIONS = ("640x360", "1280x720")

DEFAULTS = {
    "live_enabled": True,   # av-knappen i adminvyn
    "resolution": "640x360",
    "fps": 2,               # bilder per sekund
    "quality": 70,          # JPEG-kvalitet, 30–90
    # När inget rör sig framför kameran skickas glesare bilder i lägre kvalitet, och full takt
    # så fort något rör sig. Stationen skickar bara när någon tittar, oavsett hur många.
    "live_idle_s": 3,       # sekunder mellan bilderna när inget rör sig
    "live_idle_quality": 45,  # JPEG-kvalitet när inget rör sig
    # Videoströmmen (H.264 i HLS) som stationen skickar hela tiden, se pi/stream.py.
    "stream_enabled": True,
    "stream_quality": "auto",  # auto eller en fast nivå
    # Kamera 2: en webbkamera i en webbläsare på en annan dator (server/cam2.py).
    "cam2_with_station": True,     # spela in när stationen spelar in, och para ihop klippen
    "cam2_motion": True,           # spela in när kamera 2 själv ser rörelse
    "cam2_motion_sensitivity": 15, # promille av bilden som måste ändras (lägre = känsligare)
    "cam2_rotation": 0,            # vrid bilden medsols
    "cam2_blur": True,             # sudda människor i kamera 2 (modellen körs på servern, server/cam2.py)
    "cam2_recog": True,            # leta efter Lennart även i kamera 2 och låt det räknas som en titt (2026-11-29)
    "cam2_public": False,          # visa kamera 2 som bild i bilden på startsidan (av tills admin slår på det)
    "blur_people": True,       # sudda människor i videoströmmen och de enskilda bilderna (pi/sightings.py)
    "camera_rotation": 0,   # vrid kamerabilden, t.ex. om kameran sitter på sidan
    "display_mode": "camera",  # kamerabilden, VÄNTAR PÅ BESÖKARE…, ACCESS GRANTED, ACCESS DENIED eller demoläget
    "lcd_spi_mhz": 32,         # skärmens SPI-hastighet
    "lcd_gamma": "normal",     # skärmens kontrastkurva: mjuk, normal eller stark
    "lcd_glitch": True,        # kort glitch-effekt när skärmen byter läge
    # Servona sitter på PCA9685-kortet. Pulsbredden styr vinkeln: min_us = 0°, max_us = 180°.
    "servo_doser_channel": 0,
    "servo_lucka_channel": 1,
    "servo_min_us": 500,
    "servo_max_us": 2500,
    "dispense_angle": 119,  # så långt plockskivan vrids för att släppa en nöt (hål Ø 28, se docs/beslut/beslutslogg.md)
    # Luckans lägen sparas i adminvyn. Lika värden betyder "inte sparade än", och då rör
    # Öppna och Stäng inte luckan.
    "lucka_closed_angle": 0,
    "lucka_open_angle": 0,
    "lucka_hold": False,       # håll luckan stängd: servot behåller signalen i stängt läge (2026-12-01, av sedan 2026-12-08)
    "lucka_speed": 100,        # luckans fart vid Öppna och Stäng, grader per sekund (65 före 2026-12-01)
    "pick_angle": 0,        # plockläget: hålet längst ner i nöthögen
    "dispense_move_ms": 1500,  # så lång tid vridet tar, från plockläget till utfallet och lika lång tid tillbaka
    # Plockskivan kan drivas av ett 360°-servo. Det har ingen vinkel: pulsen styr fart och riktning,
    # så rörelsen styrs med tid. En utmatning är ett helt varv framåt: till utfallet, ett kort stopp,
    # och resten av varvet tillbaka till plockläget. Tiderna provas fram på plats, se docs/koppling-servon.md.
    "doser_servo": "360",      # alltid 360°-servo sedan 2026-12-01 (valet togs bort, se DOSER_SERVOS)
    "doser_neutral_us": 1500,  # pulsen där 360°-servot står still
    "doser_speed_us": 120,     # så mycket pulsen skiljer sig från stilla-läget: större = fortare
    "doser_up_ms": 1000,       # snurrtid från plockläget fram till utfallet [provas fram]
    "doser_rev_ms": 4000,      # snurrtid för ett helt varv, från plockläget runt till plockläget [provas fram]
    # Samma två tider motsols. Servot går sällan lika fort åt båda hållen, så de provas fram för sig.
    # Motsols når hålet utfallet efter den långa vägen runt, och plockläget efter den korta.
    "doser_up_back_ms": 3000,  # motsols från plockläget till utfallet [provas fram]
    "doser_rev_back_ms": 4000, # ett helt varv motsols [provas fram]
    "doser_alternate": True,   # varannan utmatning medsols och varannan motsols
    "doser_pause_ms": 0,       # stopp vid utfallet. 0 = ett jämnt varv utan stopp
    # Igenkänningen (skärmläget "auto"): ekorre ger ACCESS GRANTED, luckan och en nöt.
    # Fågel och andra djur ger ACCESS DENIED. Människor ignoreras. Se pi/guard.py.
    "guard_squirrel_pct": 50,  # så säker modellen måste vara på ekorre, i två av tre tittar
    "guard_other_pct": 45,     # så säker den måste vara på fågel eller annat djur, i två av tre tittar
    # Luckan efter en nöt (2026-12-19, Marcus): står öppen så länge Lennart syns i någon kamera, se pi/guard.py.
    "guard_open_s": 30,        # minst så länge (30 s sedan 2026-12-19; förut en fast tid, 20 s)
    "guard_gone_s": 5,         # stängs när Lennart inte synts så här länge
    "guard_max_open_s": 180,   # stängs ändå efter så här länge
    "settings_rev": 5,         # vilka engångsändringar av sparade inställningar som är gjorda, se tolerant()
    "guard_denied_s": 15,      # så länge ACCESS DENIED visas
    "guard_cooldown_s": 60,    # spärrtid mellan två nötter [provas fram]
    "guard_max_per_day": 18,   # nötter per dag innan timeouten (Marcus 2026-12-23: 18 till att börja med)
    # Hur ekorren känns igen (pi/guard.py, pi/detect.py). "topp": bara modellens högsta klass i varje ruta
    # räknas, som från början. "ekorrpoang": ekorrens egen poäng räknas även när en annan klass (ofta katt) vinner.
    # "ekorrkoll": som ekorrpoäng, plus en andra bedömning med MobileNetV2. Standard sedan 2026-11-29 (Marcus).
    "recog_method": "ekorrkoll",
    "recog_model": "yolov8n-oiv7",  # liten och snabb, eller yolov8s-oiv7: större, bättre och ungefär dubbelt så långsam
    "recog_squirrel_min_pct": 25,   # ekorrpoäng som krävs med metoden ekorrpoang [provas fram med detect.py --eval]
    "doser_reverse": False,    # vänd riktningen om skivan snurrar åt fel håll
    # Inspelning av klipp vid rörelse, för att samla material till igenkänningen.
    "recording_enabled": False,  # av tills admin slår på det
    "rec_resolution": "1280x720",
    "rec_fps": 15,
    "motion_sensitivity": 10,    # promille av bilden som måste ändras för att spela in (lägre = känsligare)
    "pre_roll_s": 2,             # sekunder före rörelsen som kommer med i klippet
    "post_roll_s": 5,            # sekunder utan rörelse innan klippet avslutas
    "max_clip_s": 60,            # längsta klipp
    "min_brightness": 15,        # spela inte in när bilden är mörkare än så här (procent)
    "clips_max_gb": 20,          # så mycket klipp får ta plats på servern
    # Ett meddelande överst på startsidan, till exempel "Nötterna är slut". Tom text = inget meddelande.
    "site_notice": "",
    "site_notice_kind": "meddelande",  # rubriken före meddelandet, se NOTICE_KINDS
    "site_notice_link": "",      # valfri länk efter meddelandet: en sida på lennart.cam, t.ex. /logg/<id>
}

LIMITS = {
    "fps": (1, 10), "quality": (30, 90), "live_idle_s": (1, 30), "live_idle_quality": (20, 90),
    "servo_doser_channel": (0, 15), "servo_lucka_channel": (0, 15),
    "servo_min_us": (400, 1500), "servo_max_us": (1500, 2600),
    "dispense_angle": (30, 180), "pick_angle": (0, 90), "dispense_move_ms": (300, 5000),
    "lucka_closed_angle": (0, 180), "lucka_open_angle": (0, 180), "lucka_speed": (30, 300),
    "doser_neutral_us": (1000, 2000), "doser_speed_us": (30, 500),
    "doser_up_ms": (50, 20000), "doser_rev_ms": (300, 20000),
    "doser_up_back_ms": (50, 20000), "doser_rev_back_ms": (300, 20000), "doser_pause_ms": (0, 2000),
    "guard_squirrel_pct": (30, 95), "guard_other_pct": (30, 95), "guard_open_s": (5, 120), "settings_rev": (0, 1000),
    "guard_gone_s": (2, 60), "guard_max_open_s": (30, 1800),
    "guard_denied_s": (5, 120), "guard_cooldown_s": (0, 3600), "guard_max_per_day": (0, 500),
    "recog_squirrel_min_pct": (5, 95), "cam2_motion_sensitivity": (2, 200),
    "rec_fps": (5, 15), "motion_sensitivity": (2, 200), "pre_roll_s": (0, 5),
    "post_roll_s": (2, 30), "max_clip_s": (10, 90), "min_brightness": (0, 100),
    "clips_max_gb": (1, 500),
}

RECOG_MODELS = ("yolov8n-oiv7", "yolov8s-oiv7")   # ONNX-filer i pi/models, se docs/igenkanning.md
STREAM_QUALITIES = ("auto", "720p", "540p", "360p", "360p-5")
BOOL_KEYS = ("lucka_hold", "cam2_blur", "cam2_recog", "cam2_with_station", "cam2_motion", "cam2_public", "blur_people", "stream_enabled", "live_enabled", "recording_enabled", "doser_reverse", "lcd_glitch", "doser_alternate")
# Plockskivan drivs av ett 360°-servo (Marcus, 2026-11-27). Valet Vinkelservo togs bort 2026-12-01: valt av misstag
# fick det 360°-servot att snurra i full fart. En sparad "vinkel" blir 360 när servern startar (tolerant()).
DOSER_SERVOS = ("360",)
# Rubriken före meddelandet på startsidan (2026-12-01). Incident och Varning visas i rött.
NOTICE_KINDS = ("meddelande", "incident", "nyhet", "uppdatering", "varning")
TEXT_KEYS = {"site_notice": 160, "site_notice_link": 200}  # fritext och hur många tecken den får vara
CHOICES = {"resolution": tuple(RESOLUTIONS), "camera_rotation": CAMERA_ROTATIONS, "rec_resolution": REC_RESOLUTIONS,
           "display_mode": DISPLAY_MODES, "lcd_spi_mhz": LCD_SPI_MHZ, "doser_servo": DOSER_SERVOS,
           "lcd_gamma": ("mjuk", "normal", "stark"), "stream_quality": STREAM_QUALITIES,
           "recog_method": ("topp", "ekorrpoang", "ekorrkoll"), "recog_model": RECOG_MODELS, "cam2_rotation": CAMERA_ROTATIONS, "site_notice_kind": NOTICE_KINDS}

# Vad Pi:n behöver veta om inställningarna (allt utom livebildens egna).
DEVICE_KEYS = ("recog_method", "recog_model", "recog_squirrel_min_pct", "blur_people", "stream_enabled", "stream_quality", "guard_squirrel_pct", "guard_other_pct", "guard_open_s", "guard_gone_s", "guard_max_open_s", "guard_denied_s",
               "guard_cooldown_s", "guard_max_per_day", "camera_rotation", "display_mode", "lcd_spi_mhz", "lcd_gamma", "lcd_glitch", "servo_doser_channel", "servo_lucka_channel",
               "servo_min_us", "servo_max_us", "dispense_angle", "pick_angle", "dispense_move_ms",
               "doser_servo", "doser_neutral_us", "doser_speed_us", "doser_up_ms", "doser_rev_ms", "doser_up_back_ms", "doser_rev_back_ms", "doser_alternate", "doser_pause_ms", "doser_reverse", "lucka_closed_angle", "lucka_open_angle", "lucka_hold", "lucka_speed",
               "recording_enabled", "rec_resolution", "rec_fps", "motion_sensitivity",
               "pre_roll_s", "post_roll_s", "max_clip_s", "min_brightness")

SERVOS = ("doser", "lucka")
TEST_S = 3                      # så länge servona rör sig vid ett test från statussidan
FLASH_SCREENS = ("granted", "denied", "timeout", "nyar")   # timeout: nötstoppets sidor (2026-12-23), nyar: provet av nyårsskärmen (2026-12-31)
FLASH_S = (2, 30)               # så länge ACCESS-bilden får visas, i sekunder
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
MAX_ADMIN_VIEWERS = 3       # adminvyns kamerabild räknas för sig och fungerar även när livebilden är av
COMMAND_MAX_AGE_S = 20      # äldre kommandon kastas, så att inget servo rör sig långt senare

# Bara reservläget med JPEG-bilder (/live.mjpg) har en gräns. HLS, som nästan alla tittare får, har ingen.
# Höjd från 25 till 100 inför SweClockers nyhet 2026-12-17 (Marcus: "25 är för lite").
MAX_VIEWERS = 100           # skyddar servern: varje tittare i reservläget får en egen ström av JPEG-bilder
NO_FRAME_GIVE_UP_S = 20     # ingen bild från Pi:n på så här länge = avsluta strömmen


def check_value(key: str, value) -> None:
    """Kontrollera ett enskilt värde. Fel ger ValueError."""
    if key in TEXT_KEYS:
        if not isinstance(value, str):
            raise ValueError(f"{key} ska vara en text")
        if len(value) > TEXT_KEYS[key]:
            raise ValueError(f"{key} får vara högst {TEXT_KEYS[key]} tecken")
        if any(ord(c) < 32 or 0x7F <= ord(c) < 0xA0 for c in value):
            raise ValueError(f"{key} får inte innehålla radbrytningar eller styrtecken")
        if key == "site_notice_link" and value.strip() and not re.match(r"^(https://lennart\.cam)?/(?!/)[A-Za-z0-9/._#?=&-]*$", value.strip()):
            raise ValueError("Länken ska gå till en sida på lennart.cam, till exempel /logg/63bbc6295d8ce50f")
    elif key in BOOL_KEYS:
        if not isinstance(value, bool):
            raise ValueError(f"{key} ska vara sant eller falskt")
    elif key in CHOICES:
        if isinstance(value, bool) or value not in CHOICES[key]:
            raise ValueError(f"{key} ska vara en av {', '.join(map(str, CHOICES[key]))}")
    elif key in LIMITS:
        low, high = LIMITS[key]
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ValueError(f"{key} ska vara ett heltal mellan {low} och {high}")
    else:
        raise ValueError(f"Okänd inställning: {key}")


# Regler som gäller flera värden tillsammans: (värdena, godkänt?, felmeddelande)
COMBINATIONS = (
    (("servo_doser_channel", "servo_lucka_channel"), lambda r: r["servo_doser_channel"] != r["servo_lucka_channel"],
     "Doseraren och luckan kan inte sitta på samma kanal"),
    (("servo_min_us", "servo_max_us"), lambda r: r["servo_min_us"] < r["servo_max_us"],
     "servo_min_us måste vara mindre än servo_max_us"),
    (("doser_up_ms", "doser_rev_ms"), lambda r: r["doser_up_ms"] < r["doser_rev_ms"],
     "Tiden till utfallet måste vara kortare än tiden för ett helt varv"),
    (("doser_up_back_ms", "doser_rev_back_ms"), lambda r: r["doser_up_back_ms"] < r["doser_rev_back_ms"],
     "Tiden till utfallet bakåt måste vara kortare än tiden för ett helt varv bakåt"),
    (("pick_angle", "dispense_angle"), lambda r: r["dispense_angle"] - r["pick_angle"] >= 20,
     "Utmatningsvinkeln måste vara minst 20° större än plocklägets vinkel"),
)


def validate(changes: dict, current: dict) -> dict:
    """Kontrollera ändringar från adminvyn. Okända fält och fel värden ger ValueError."""
    result = dict(current)
    for key, value in changes.items():
        check_value(key, value)
        result[key] = value
    for _keys, ok, message in COMBINATIONS:
        if not ok(result):
            raise ValueError(message)
    return result


def tolerant(saved: dict) -> tuple[dict, list[str]]:
    """Läs in sparade inställningar värde för värde. Ett värde som inte godkänns (till exempel
    efter att en regel har ändrats) ersätts med standardvärdet, men resten behålls.
    Returnerar inställningarna och namnen på det som fick standardvärden."""
    result, reset = dict(DEFAULTS), []
    for key, value in saved.items():
        if key not in DEFAULTS:
            continue
        try:
            check_value(key, value)
            result[key] = value
        except ValueError:
            reset.append(key)
    for keys, ok, _message in COMBINATIONS:
        if not ok(result):
            for key in keys:
                result[key] = DEFAULTS[key]
            reset.extend(keys)
    # Engångsändringar av sparade inställningar, en gång per installation. settings_rev saknas i äldre filer.
    rev = saved.get("settings_rev", 0) if isinstance(saved.get("settings_rev", 0), int) else 0
    if rev < 2 and result["guard_open_s"] in (15, 30):
        # 2026-11-29: luckan öppen 20 s efter en nöt (Marcus). Bara om ett tidigare standardvärde gällde
        # (15 s, eller 30 s som gällde en kort stund samma dag), så att en egen inställning aldrig skrivs över.
        result["guard_open_s"] = 20
    if rev < 3 and result["recog_method"] == "topp":
        # 2026-11-29: Ekorrkoll är standard (Marcus). Toppklass var standardvärdet förut, så den byts en gång.
        # Väljs Toppklass igen i adminvyn efter det står den kvar.
        result["recog_method"] = "ekorrkoll"
    if rev < 4 and result["guard_open_s"] == 20:
        # 2026-12-19: luckan stängs när Lennart inte synts på 5 s (Marcus). Luckan öppen blir minsta tiden, 30 s,
        # så att den inte stängs på hans tassar om kameran tappar honom. Bara om det tidigare standardvärdet 20 s
        # gällde, så att en egen inställning aldrig skrivs över.
        result["guard_open_s"] = 30
    if rev < 5:
        # 2026-12-23: timeouten efter dagens nötter (Marcus: "börja med en limit på 18 nötter"). Marcus bad
        # uttryckligen om 18, så den sparade gränsen (50) byts en gång. Ändras den i adminvyn efter det står den kvar.
        result["guard_max_per_day"] = 18
    result["settings_rev"] = DEFAULTS["settings_rev"]
    return result, reset


def validate_command(cmd: dict, values: dict) -> dict:
    """Kontrollera ett kommando från adminvyn eller statussidan: servona eller skärmen."""
    action = cmd.get("action")
    spin = {"neutral_us": values["doser_neutral_us"], "speed_us": values["doser_speed_us"],
            "reverse": values["doser_reverse"]}
    if action == "move":
        if cmd.get("servo") not in SERVOS:
            raise ValueError("Okänt servo")
        if cmd["servo"] == "doser" and values["doser_servo"] == "360":
            raise ValueError("Plockskivans servo är ett 360°-servo och har ingen vinkel. Använd knapparna för att snurra.")
        angle = cmd.get("angle")
        if isinstance(angle, bool) or not isinstance(angle, int) or not 0 <= angle <= 180:
            raise ValueError("Vinkeln ska vara ett heltal mellan 0 och 180")
        slow = cmd.get("slow", False)
        if not isinstance(slow, bool):
            raise ValueError("slow ska vara sant eller falskt")
        return {"action": "move", "servo": cmd["servo"], "angle": angle, "slow": slow}
    if action == "release":
        if cmd.get("servo") not in SERVOS + ("alla",):
            raise ValueError("Okänt servo")
        return {"action": "release", "servo": cmd["servo"]}
    if action == "test_dispense":
        if values["doser_servo"] == "360":
            # direction: "up" = medsols, "down" = motsols. Utan riktning väljer Pi:n själv,
            # och växlar varannan gång om doser_alternate är på.
            direction = cmd.get("direction")
            if direction not in (None, "up", "down"):
                raise ValueError("Riktningen ska vara up eller down")
            return {"action": "test_dispense", "kind": "varv", "up_ms": values["doser_up_ms"],
                    "rev_ms": values["doser_rev_ms"], "up_back_ms": values["doser_up_back_ms"],
                    "rev_back_ms": values["doser_rev_back_ms"], "alternate": values["doser_alternate"],
                    "pause_ms": values["doser_pause_ms"],
                    "direction": direction, **spin}
        return {"action": "test_dispense", "angle": values["dispense_angle"],
                "pick": values["pick_angle"], "move_ms": values["dispense_move_ms"]}
    if action == "raw_pulse":
        # Testbänken i adminvyn: en valfri signal till en valfri kanal en kort stund, sedan släpps den.
        channel, us, ms = cmd.get("channel"), cmd.get("us"), cmd.get("ms")
        for value, low, high, text in ((channel, 0, 15, "Kanalen ska vara ett heltal mellan 0 och 15"),
                                       (us, 500, 2500, "Signalen ska vara ett heltal mellan 500 och 2500"),
                                       (ms, 200, 3000, "Tiden ska vara ett heltal mellan 200 och 3000 ms")):
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValueError(text)
        return {"action": "raw_pulse", "channel": channel, "us": us, "ms": ms}
    if action == "pulse":
        # En exakt puls till 360°-servot en kort stund. Används av guiden som hittar servots stilla-punkt:
        # admin ser åt vilket håll skivan snurrar vid olika pulser och svarar.
        if values["doser_servo"] != "360":
            raise ValueError("Plockskivans servo är inställt som vinkelservo.")
        us, ms = cmd.get("us"), cmd.get("ms")
        if isinstance(us, bool) or not isinstance(us, int) or not 900 <= us <= 2100:
            raise ValueError("Pulsen ska vara ett heltal mellan 900 och 2100 µs")
        if isinstance(ms, bool) or not isinstance(ms, int) or not 200 <= ms <= 3000:
            raise ValueError("Tiden ska vara ett heltal mellan 200 och 3000 ms")
        return {"action": "pulse", "servo": "doser", "us": us, "ms": ms}
    if action == "spin":
        # Knuffa eller snurra plockskivans 360°-servo en viss tid, för att ställa skivan och prova fram tiderna.
        if values["doser_servo"] != "360":
            raise ValueError("Plockskivans servo är inställt som vinkelservo. Använd Flytta.")
        direction, ms = cmd.get("direction"), cmd.get("ms")
        if direction not in ("up", "down"):
            raise ValueError("Riktningen ska vara up eller down")
        if isinstance(ms, bool) or not isinstance(ms, int) or not 20 <= ms <= 20000:
            raise ValueError("Tiden ska vara ett heltal mellan 20 och 20000 ms")
        return {"action": "spin", "servo": "doser", "direction": direction, "ms": ms, **spin}
    if action == "display_restart":
        return {"action": "display_restart"}
    if action == "sweep":
        # Ett vinkelservo sveper fram och tillbaka i TEST_S sekunder (luckans test på statussidan).
        if cmd.get("servo") != "lucka":
            raise ValueError("Bara luckan kan svepas. Plockskivan testas med Testa utmatning.")
        return {"action": action, "servo": cmd["servo"], "seconds": TEST_S}
    if action == "display_flash":
        # Visa ACCESS GRANTED, ACCESS DENIED eller timeoutsidorna en kort stund, sedan tillbaka till det vanliga läget.
        if cmd.get("screen") not in FLASH_SCREENS:
            raise ValueError("Okänd skärmbild")
        out = {"action": "display_flash", "screen": cmd["screen"]}
        if "seconds" in cmd:
            seconds = cmd["seconds"]
            if isinstance(seconds, bool) or not isinstance(seconds, int) or not FLASH_S[0] <= seconds <= FLASH_S[1]:
                raise ValueError(f"Tiden ska vara ett heltal mellan {FLASH_S[0]} och {FLASH_S[1]} sekunder")
            out["seconds"] = seconds
        return out
    if action in ("simulate_visit", "give_nut"):
        # "Simulera besök av Lennart" (testpanelen på startsidan) och "Ge nöt" (adminvyns Kontrollrum):
        # som när vakten släpper in en ekorre.
        # ACCESS GRANTED, luckan öppnas, en nöt matas ut och luckan stängs efter guard_open_s sekunder.
        if values["lucka_open_angle"] == values["lucka_closed_angle"]:
            raise ValueError("Spara luckans stängda och öppna läge först (fliken Luckan).")
        cmds = guard_commands(values)
        open_s = values["guard_open_s"]
        # Skickas som simulate_visit även för Ge nöt, så att luckan alltid stängs efteråt.
        return {"action": "simulate_visit", "seconds": open_s + 4, "open": cmds["open"], "dispense": cmds["dispense"],
                "close": cmds["close"], "close_after_s": open_s}
    if action == "record_test":
        # Testklipp från adminvyn: stationen och kamera 2 spelar in en bestämd tid, oavsett rörelse.
        seconds = cmd.get("seconds")
        if isinstance(seconds, bool) or not isinstance(seconds, int) or not (seconds == 0 or 10 <= seconds <= 3600):
            raise ValueError("Testinspelningen ska vara 10 sekunder till 60 minuter (0 stoppar)")
        return {"action": "record_test", "seconds": seconds}
    if action == "clips_clear_queue":
        # Radera alla klipp: stationen raderar även klipp som väntar på att laddas upp.
        return {"action": "clips_clear_queue"}
    if action == "wifi_refresh":
        return {"action": "wifi_refresh"}
    if action == "wifi_add":
        ssid, password, hidden = cmd.get("ssid"), cmd.get("password", ""), cmd.get("hidden", False)
        if not isinstance(ssid, str) or not 1 <= len(ssid.encode()) <= 32 or any(ord(c) < 32 for c in ssid):
            raise ValueError("Nätets namn ska vara 1–32 tecken.")
        if not isinstance(password, str) or not valid_wifi_password(password):
            raise ValueError("Lösenordet ska vara 8–63 tecken, eller tomt för ett öppet nät.")
        if not isinstance(hidden, bool):
            raise ValueError("hidden ska vara sant eller falskt")
        return {"action": "wifi_add", "ssid": ssid, "password": password, "hidden": hidden}
    if action == "wifi_delete":
        if not isinstance(cmd.get("uuid"), str) or not UUID_RE.match(cmd["uuid"]):
            raise ValueError("Ogiltigt nät")
        return {"action": "wifi_delete", "uuid": cmd["uuid"]}
    raise ValueError("Okänt kommando")


def guard_commands(values: dict) -> dict:
    """Färdiga kommandon för igenkänningen på stationen: öppna och stäng luckan och mata ut en nöt.
    Byggs med samma kod som knapparna i adminvyn, så att de alltid följer inställningarna.
    Luckan saknas (None) tills dess lägen har sparats."""
    cmds = {"open": None, "close": None, "dispense": None}
    if values["lucka_open_angle"] != values["lucka_closed_angle"]:
        cmds["open"] = validate_command({"action": "move", "servo": "lucka", "angle": values["lucka_open_angle"], "slow": True}, values)
        cmds["close"] = validate_command({"action": "move", "servo": "lucka", "angle": values["lucka_closed_angle"], "slow": True}, values)
    try:
        cmds["dispense"] = validate_command({"action": "test_dispense"}, values)
    except ValueError:
        pass
    return cmds


def valid_wifi_password(password: str) -> bool:
    """WPA2: 8–63 vanliga tecken, eller 64 hexadecimala. Tomt = öppet nät."""
    if password == "":
        return True
    if len(password) == 64:
        return all(c in "0123456789abcdefABCDEF" for c in password)
    return 8 <= len(password) <= 63 and all(32 <= ord(c) < 127 for c in password)


def masked(cmd: dict) -> dict:
    """Kommandot utan wifilösenord, för loggar."""
    return {k: ("•••" if k == "password" and v else v) for k, v in cmd.items()}


def _text(value, limit: int) -> str:
    return value[:limit] if isinstance(value, str) else ""


def clean_wifi(raw: dict) -> dict:
    """Stationens wifirapport, bara kända fält och rimliga längder. Innehåller aldrig lösenord."""
    def num(v):
        return v if isinstance(v, int) and not isinstance(v, bool) and -1000 <= v <= 1000 else None
    cur = raw.get("current") if isinstance(raw.get("current"), dict) else None
    saved = [n for n in raw.get("saved", []) if isinstance(n, dict)][:30] if isinstance(raw.get("saved"), list) else []
    nearby = [n for n in raw.get("nearby", []) if isinstance(n, dict)][:30] if isinstance(raw.get("nearby"), list) else []
    result = raw.get("result") if isinstance(raw.get("result"), dict) else None
    return {
        "current": {"ssid": _text(cur.get("ssid"), 64), "signal": num(cur.get("signal"))} if cur else None,
        "saved": [{"uuid": n["uuid"] if UUID_RE.match(_text(n.get("uuid"), 36)) else "",
                   "name": _text(n.get("name"), 64), "ssid": _text(n.get("ssid"), 64),
                   "autoconnect": n.get("autoconnect") is True, "priority": num(n.get("priority")),
                   "active": n.get("active") is True} for n in saved],
        "nearby": [{"ssid": _text(n.get("ssid"), 64), "signal": num(n.get("signal")),
                    "security": _text(n.get("security"), 40), "in_use": n.get("in_use") is True} for n in nearby],
        "result": {"id": num(result.get("id")) if isinstance(result.get("id"), int) else None,
                   "ok": result.get("ok") is True, "text": _text(result.get("text"), 300)} if result else None,
    }


class Settings:
    """Inställningarna sparas i DATA_DIR/settings.json, så att de överlever en deploy.

    Är DATA_DIR ingen monterad volym försvinner filen vid nästa deploy, och
    adminvyn varnar för det.
    """

    def __init__(self, data_dir: str) -> None:
        self.path = Path(data_dir) / "settings.json"
        self.values = dict(DEFAULTS)
        self.persisted = False
        # Räknas upp vid varje ändring, så att Pi:n ser när något ändrats. Startar på
        # klockslaget, så att en omstart av servern också räknas som en ändring.
        self.version = int(time.time())
        # fresh = servern har inga sparade inställningar. Då tar den gärna över stationens kopia,
        # se adopt() och pi/settings_backup.py.
        self.fresh = True
        try:
            saved = json.loads(self.path.read_text())
            if isinstance(saved, dict):
                self.values, reset = tolerant(saved)
                self.fresh = False
                if reset:
                    print(f"Inställningar som fick standardvärden vid start: {', '.join(reset)}", flush=True)
        except (OSError, ValueError):
            pass
        self.persisted = self._durable()

    def _durable(self) -> bool:
        """Sparas inställningarna mellan deployer? Kräver en monterad volym, inte bara en mapp."""
        return self._writable() and os.path.ismount(self.path.parent)

    def _writable(self) -> bool:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            probe = self.path.parent / ".skrivtest"
            probe.write_text("ok")
            probe.unlink()
            return True
        except OSError:
            return False

    def adopt(self, saved: dict) -> bool:
        """Ta över stationens kopia av inställningarna, men bara om servern själv saknar sparade
        inställningar (till exempel efter en deploy utan volym). Annars gäller serverns."""
        if not self.fresh or not isinstance(saved, dict):
            return False
        self.values, reset = tolerant(saved)
        self.fresh = False
        self.version += 1
        self._write()
        if reset:
            print(f"Stationens kopia: fick standardvärden för {', '.join(reset)}", flush=True)
        return True

    def update(self, changes: dict) -> dict:
        self.values = validate(changes, self.values)
        self.fresh = False
        self.version += 1
        self._write()
        return self.values

    def _write(self) -> None:
        if self._writable():
            # Skriv till en tillfällig fil och byt namn, så att filen aldrig blir halvskriven.
            fd, tmp = tempfile.mkstemp(dir=self.path.parent)
            with os.fdopen(fd, "w") as f:
                json.dump(self.values, f)
            os.replace(tmp, self.path)
        self.persisted = self._durable()

    def for_device(self) -> dict:
        config = {key: self.values[key] for key in DEVICE_KEYS}
        config["guard_cmds"] = guard_commands(self.values)
        return config

    def for_pi(self) -> dict:
        width, height = RESOLUTIONS[self.values["resolution"]]
        return {"width": width, "height": height, "fps": self.values["fps"], "quality": self.values["quality"],
                "idle_s": self.values["live_idle_s"], "idle_quality": self.values["live_idle_quality"]}


class LiveRelay:
    """Håller reda på tittare och senaste bilden från Pi:n."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.cond = threading.Condition()
        self.viewers = 0
        self.admin_viewers = 0             # adminvyns kamerabild, räknas inte som besökare
        self.frame: bytes | None = None
        self.frame_id = 0
        self.frame_time = 0.0
        self.commands: list[dict] = []   # väntar på att Pi:n ska hämta dem
        self.next_command_id = 1
        # Provet av nyårsskärmen (2026-12-31): när Pi:n hämtade kommandot och hur länge det visas, så att skärmen på
        # startsidan kan visa samma sak som huset samtidigt.
        self.nyar_test: tuple[float, int] | None = None

    @property
    def wanted(self) -> bool:
        return (self.settings.values["live_enabled"] and self.viewers > 0) or self.admin_viewers > 0

    def notify(self) -> None:
        with self.cond:
            self.cond.notify_all()

    def add_viewer(self, admin: bool = False) -> bool:
        with self.cond:
            if admin:
                if self.admin_viewers >= MAX_ADMIN_VIEWERS:
                    return False
                self.admin_viewers += 1
            else:
                if self.viewers >= MAX_VIEWERS:
                    return False
                self.viewers += 1
            self.cond.notify_all()  # väck Pi:ns väntande anrop
            return True

    def remove_viewer(self, admin: bool = False) -> None:
        with self.cond:
            if admin:
                self.admin_viewers = max(0, self.admin_viewers - 1)
            else:
                self.viewers = max(0, self.viewers - 1)
            self.cond.notify_all()

    def add_command(self, cmd: dict) -> int:
        with self.cond:
            cmd = {**cmd, "id": self.next_command_id, "created": time.time()}
            self.next_command_id += 1
            self.commands.append(cmd)
            self.cond.notify_all()  # väck Pi:ns väntande anrop
            return cmd["id"]

    def take_commands(self) -> list[dict]:
        """Lämna ut väntande kommandon till Pi:n. Gamla kommandon kastas."""
        with self.cond:
            now = time.time()
            fresh = [c for c in self.commands if now - c["created"] <= COMMAND_MAX_AGE_S]
            self.commands = []
            for c in fresh:
                if c.get("action") == "display_flash" and c.get("screen") == "nyar":
                    self.nyar_test = (now, c.get("seconds", 4))
            return [{k: v for k, v in c.items() if k != "created"} for c in fresh]

    def wait_for_device(self, known_version: int, timeout: float) -> None:
        """Pi:ns väntande anrop: återvänd när någon tittar, ett kommando väntar
        eller inställningarna ändrats sedan Pi:n senast hämtade dem."""
        with self.cond:
            self.cond.wait_for(
                lambda: self.wanted or self.commands or self.settings.version != known_version,
                timeout=timeout,
            )

    def device_reply(self) -> dict:
        """Det som skickas till Pi:n i svaret på både väntande anrop och bilder."""
        return {
            "live": self.wanted,
            **(self.settings.for_pi() if self.wanted else {}),
            "config": self.settings.for_device(),
            "config_version": self.settings.version,
            # Stationen sparar en kopia av alla inställningar. Saknar servern sparade inställningar
            # ber den om kopian (needs_backup), se pi/settings_backup.py.
            "backup": self.settings.values,
            "needs_backup": self.settings.fresh,
            "commands": self.take_commands(),
        }

    def put_frame(self, jpeg: bytes) -> None:
        with self.cond:
            self.frame = jpeg
            self.frame_id += 1
            self.frame_time = time.time()
            self.cond.notify_all()

    def wait_frame(self, last_id: int, timeout: float, admin: bool = False) -> tuple[int, bytes] | None:
        """Vänta på en bild som är nyare än last_id. None om ingen kommer eller livebilden stängs av.
        Adminvyns kamerabild fortsätter även när livebilden är avstängd för besökarna."""
        def allowed():
            return admin or self.settings.values["live_enabled"]
        with self.cond:
            ok = self.cond.wait_for(lambda: self.frame_id != last_id or not allowed(), timeout=timeout)
            if not ok or not allowed() or self.frame is None:
                return None
            return self.frame_id, self.frame

    def info(self) -> dict:
        age = time.time() - self.frame_time if self.frame_time else None
        width, height = RESOLUTIONS[self.settings.values["resolution"]]
        return {
            "enabled": self.settings.values["live_enabled"],
            "viewers": self.viewers,
            "max_viewers": MAX_VIEWERS,
            "resolution": f"{width} × {height}",
            "fps": self.settings.values["fps"],
            "idle_s": self.settings.values["live_idle_s"],
            "last_frame_age_s": round(age) if age is not None else None,
            "nyar_test": self.nyar_test_info(),
        }

    def nyar_test_info(self) -> dict | None:
        """Pågående prov av nyårsskärmen: at är när Pi:n fick kommandot, ago sekunder sedan dess."""
        if not self.nyar_test:
            return None
        at, seconds = self.nyar_test
        ago = time.time() - at
        return {"at": round(at, 3), "ago": round(ago, 3), "seconds": seconds} if ago < seconds else None
