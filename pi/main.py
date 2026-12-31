"""Lennarts matstation – programmet på Raspberry Pi.

Visar kamerans bild live på 2"-skärmen, rapporterar status till lennart.cam,
skickar livebild när någon tittar där, spelar in klipp när något rör sig
och tar emot inställningar och servokommandon från adminvyn. I adminvyn går
det också att välja om skärmen ska visa kamerabilden, ACCESS GRANTED,
ACCESS DENIED eller demoläget (ACCESS GRANTED eller DENIED på slump vid rörelse).
Igenkänningen läggs till senare.

Inställningar läses från miljön (~/.config/lennart/.env via systemd):
  LENNART_SERVER_URL, LENNART_DEVICE_TOKEN  – för heartbeat
  CAMERA_FLIP=1                              – vänd bilden 180° tills adminvyn säger något annat
  DISPLAY_FPS                                – bilder per sekund på skärmen (standard 10)
  LCD_*                                      – se display.py
"""

import os
import math
import signal
import sys
import textwrap
import threading
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

import glitch
import nyar
from guard import Guard
import runner
import settings_backup
import wifi
from demo import DemoMode
from display import HEIGHT, WIDTH, Display
from heartbeat import Heartbeat
from live import LiveSender
from recorder import ClipUploader, Recorder
from servo import ServoController
from sightings import Sightings
from events import EventSender
from stream import HlsStreamer

CAMERA_RETRY_S = 30
FLASH_S = 4.0  # så länge ACCESS GRANTED eller DENIED visas när den triggas från statussidan
# Kameran levererar 1280 × 720 (16:9). Livebilden skalas ner till vald upplösning,
# och skärmen får var fjärde bildpunkt (320 × 180) med svarta kanter upptill och nedtill.
CAMERA_SIZE = (1280, 720)
# Skärmen är en förhandsvisning, så 10 bilder per sekund räcker. Färre bilder ger
# mindre processorlast och värme. Kan ändras med DISPLAY_FPS i .env.
DISPLAY_FPS = float(os.environ.get("DISPLAY_FPS", "10"))

GREEN = (60, 200, 90)
RED = (230, 70, 60)
GREY = (150, 150, 150)
WHITE = (255, 255, 255)


def load_font(size: int):
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", size)
    except OSError:
        return ImageFont.load_default()


FONT_SMALL = load_font(14)
FONT_BIG = load_font(26)

# Skärmlägen som adminvyn kan välja, utöver "camera" (kamerabilden). De ser ut exakt som i
# filmtrailern: bilderna där ritades av screen() i web/lennarts-matstation-3d.html, på en yta
# på 336 × 248 med "Courier New". I Linux blir det Liberation Mono, som har samma teckenbredd.
# Här ritas samma sak skalat till skärmens 320 × 240.
# Bakgrund, textfärg, fet stil, storlek i px och två rader med sina mittpunkter i trailern.
ACCESS_SCREENS = {
    "granted": ("#0d3a1f", "#5CFF8F", True, 46, (("ACCESS", 100), ("GRANTED", 152))),
    "denied": ("#3a0d0d", "#FF6B5C", True, 46, (("ACCESS", 100), ("DENIED", 152))),
    "waiting": ("#06120b", "#5fe08f", True, 32, (("VÄNTAR PÅ", 90), ("BESÖKARE…", 131))),
}
# VÄNTAR PÅ BESÖKARE… var mörkgrön (#3f8f5f), tunn och 24 px som i trailern, men syntes knappt i videoströmmen.
# Sedan 2026-12-23 ljusare grön, fet stil och 32 px (Marcus godkände förhandsvisningen).
# Skanner-linjen under texten (Marcus valde alternativ A, 2026-12-23): en ljus markör med svans sveper fram och
# tillbaka på en mörk linje, ett varv på 2,4 s, med SKANNAR under. Svansen följer farten och stannar på strecket. Bara linjens ruta (200 × 16 bildpunkter)
# skickas till skärmen, fem gånger i sekunden, så att kameran, igenkänningen och rörelsemätningen inte märker något.
SCAN_BOX = (60, 164, 200, 16)            # x, y, bredd, höjd på skärmen
SCAN_TRACK = (70, 250)                   # linjens ändar i x
SCAN_PERIOD_S = 2.4
SCAN_STEP_S = 0.2
SCAN_DIM = (30, 80, 50)
TRAILER_H = 248                          # trailerns yta är 336 × 248
FONT_DIR = Path(__file__).parent / "fonts"


def trailer_font(size: int, bold: bool):
    name = "LiberationMono-Bold.ttf" if bold else "LiberationMono-Regular.ttf"
    fallback = "DejaVuSansMono-Bold.ttf" if bold else "DejaVuSansMono.ttf"
    for path in (FONT_DIR / name, Path("/usr/share/fonts/truetype/dejavu") / fallback):
        try:
            return ImageFont.truetype(str(path), size)
        except OSError:
            continue
    return ImageFont.load_default()


def start_camera():
    """Startar Camera Module 3 med en bildström i 1280 × 720. Rotationen görs i mjukvaran."""
    from libcamera import controls
    from picamera2 import Picamera2

    cam = Picamera2()
    config = cam.create_video_configuration(
        main={"size": CAMERA_SIZE, "format": "RGB888"},
        buffer_count=4,
    )
    cam.configure(config)
    cam.start()
    try:
        cam.set_controls({"AfMode": controls.AfModeEnum.Continuous})  # autofokus hela tiden
    except Exception:
        pass  # kameror utan autofokus klarar sig utan
    return cam


def message_screen(title: str, detail: str = "") -> np.ndarray:
    img = Image.new("RGB", (WIDTH, HEIGHT), (40, 20, 18))
    draw = ImageDraw.Draw(img)
    draw.text((16, 80), title, font=FONT_BIG, fill=WHITE)
    for i, line in enumerate(textwrap.wrap(detail, 34)[:5]):
        draw.text((16, 124 + i * 18), line, font=FONT_SMALL, fill=GREY)
    return np.asarray(img)


def access_screen(mode: str) -> np.ndarray:
    """Helskärm med ACCESS GRANTED, ACCESS DENIED eller VÄNTAR PÅ BESÖKARE…, som i filmtrailern.

    Hela skärmen fylls med en färg, så den fungerar också som test av skärmen
    och kopplingen: syns färgen fungerar både strömmen och datakablarna.
    """
    background, color, bold, size, lines = ACCESS_SCREENS[mode]
    img = Image.new("RGB", (WIDTH, HEIGHT), background)
    draw = ImageDraw.Draw(img)
    # Samma skala på bredd och höjd (248 → 240), så att texten får trailerns proportioner.
    scale = HEIGHT / TRAILER_H
    font = trailer_font(round(size * scale), bold)
    for text, y in lines:
        # anchor "mm" i Pillow ligger 1 px lägre än webbläsarens textBaseline "middle", därav -1.
        draw.text((WIDTH / 2, (y - 1) * scale), text, font=font, fill=color, anchor="mm")
    if mode == "waiting":
        x, y, w, h = SCAN_BOX
        img.paste(Image.fromarray(scanner_strip(None)), (x, y))
        draw.text((WIDTH / 2, 196), "SKANNAR", font=trailer_font(13, False), fill=SCAN_DIM, anchor="mm")
    return np.asarray(img)


def scanner_strip(t: float | None) -> np.ndarray:
    """Skanner-linjens ruta vid tiden t (sekunder). None: bara den mörka linjen, utan markör."""
    x0, y0, w, h = SCAN_BOX
    background, color = ACCESS_SCREENS["waiting"][:2]
    bg, fg = ImageColor.getrgb(background), ImageColor.getrgb(color)
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)
    mid = h // 2
    left, right = SCAN_TRACK[0] - x0, SCAN_TRACK[1] - x0
    draw.line((left, mid, right, mid), fill=SCAN_DIM, width=2)
    if t is not None:
        phase = t * 2 * math.pi / SCAN_PERIOD_S
        x = left + (math.sin(phase) + 1) / 2 * (right - left)
        speed = math.cos(phase)                       # markörens fart, -1 till 1
        back = -1 if speed > 0 else 1                 # svansen ligger bakom markören
        # Svansen följer farten (Marcus 2026-12-23): den krymper till ingenting där markören vänder och växer
        # ut på andra sidan, i stället för att hoppa över. Den ritas bara på strecket, aldrig utanför.
        length = 54 * abs(speed)
        for k in range(18, 0, -1):
            tx = x + back * k / 18 * length
            if not left <= tx <= right:
                continue
            share = (1 - k / 18) * 0.6
            c = tuple(round(bg[i] + (fg[i] - bg[i]) * share) for i in range(3))
            draw.line((tx, mid - 4, tx, mid + 4), fill=c, width=3)
        draw.rectangle((x - 2, mid - 6, x + 2, mid + 6), fill=fg)
    return np.asarray(img)


# Timeoutsidorna (2026-12-23, Marcus): när dagens nötter är slut. Bärnstensgult, så att de skiljer sig från
# ACCESS GRANTED (grönt) och ACCESS DENIED (rött). Tre sidor som byts var fjärde sekund. Rubrikens rader är
# lika breda på varje sida, korta ord gör raderna smalare i stället för större, och texten står mitt på skärmen.
# Prickarna längst ner visar vilken sida som syns. Förhandsvisningarna godkändes av Marcus i chatten.
MOTION_STALE_S = 3     # sekunder utan ny bild från kamera 1 innan rörelsevärdet räknas som gammalt
TIMEOUT_PAGE_S = 4
TIMEOUT_COLORS = ("#3a2a0d", "#FFC35C", "#c99a48", "#6b5020")   # bakgrund, rubrik, undertext, släckt prick
TIMEOUT_WIDTH = 236          # rubrikradernas bredd i px (bläcket)
TIMEOUT_MAX_SIZE = 46        # ingen rubrikrad större än så


def timeout_pages(fed: int, limit: int) -> list[tuple[tuple[str, ...], tuple[str, ...]]]:
    """(rubrikens rader, undertextens rader) för de tre sidorna."""
    return [(("INGA FLER", "NÖTTER IDAG"), ()),
            ((f"{fed}/{max(fed, limit)}", "NÖTTER"), ("utdelade idag",)),
            (("SKÅLEN", "ÄR TOM"), ("Se själv!",))]


def timeout_screen(page: int, fed: int, limit: int) -> np.ndarray:
    background, color, dim, off = TIMEOUT_COLORS
    big, sub = timeout_pages(fed, limit)[page % 3]
    img = Image.new("RGB", (WIDTH, HEIGHT), background)
    draw = ImageDraw.Draw(img)

    def ink_width(text: str, font) -> float:
        left, _, right, _ = draw.textbbox((0, 0), text, font=font, anchor="ls")
        return right - left or 1

    ref = trailer_font(100, True)
    width = min(TIMEOUT_WIDTH, min(ink_width(t, ref) for t in big) * TIMEOUT_MAX_SIZE / 100)
    # Hela pixlar: Pillow på Pi:n (9.4) tar bara heltal som teckenstorlek. Decimaler kraschade programmet
    # vid första timeouten 2026-12-24, eftersom datorn där förhandsvisningarna gjordes har en nyare Pillow.
    rows = [(t, trailer_font(max(8, round(100 * width / ink_width(t, ref))), True), color) for t in big]
    rows += [(t, trailer_font(22, False), dim) for t in sub]
    gaps = [12] * (len(big) - 1) + ([18] if sub else []) + [10] * max(0, len(sub) - 1)
    # Höjden räknas på radernas eget bläck, så att prickarna på Ö och Ä och ringen på Å inte krockar.
    inks = [draw.textbbox((0, 0), t, font=f, anchor="ls") for t, f, _ in rows]
    total = sum(b[3] - b[1] for b in inks) + sum(gaps)
    y = (HEIGHT - total) / 2
    for k, ((text, font, fill), box) in enumerate(zip(rows, inks)):
        y -= box[1]
        draw.text((WIDTH / 2, y), text, font=font, fill=fill, anchor="ms")
        y += box[3] + (gaps[k] if k < len(gaps) else 0)
    for k in range(3):
        x = WIDTH / 2 + (k - 1) * 14
        draw.ellipse((x - 3, 217, x + 3, 223), fill=color if k == page % 3 else off)
    return np.asarray(img)


def rotate(rgb: np.ndarray, degrees: int) -> np.ndarray:
    """Vrid bilden medsols i steg om 90°. np.rot90 vrider motsols, därav minustecknet."""
    turns = (degrees // 90) % 4
    return np.ascontiguousarray(np.rot90(rgb, -turns)) if turns else rgb


def for_display(rgb: np.ndarray) -> np.ndarray:
    """Skala ner kamerabilden så att den ryms på skärmen, centrerad med svarta kanter."""
    h, w = rgb.shape[:2]
    step = max(math.ceil(h / HEIGHT), math.ceil(w / WIDTH))  # 4 för liggande bild, 6 för stående
    small = rgb[::step, ::step][:HEIGHT, :WIDTH]
    canvas = np.zeros((HEIGHT, WIDTH, 3), np.uint8)
    top, left = (HEIGHT - small.shape[0]) // 2, (WIDTH - small.shape[1]) // 2
    canvas[top:top + small.shape[0], left:left + small.shape[1]] = small
    return canvas


def add_status_bar(rgb: np.ndarray, server_ok: bool | None, fps: float) -> np.ndarray:
    img = Image.fromarray(rgb)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, WIDTH, 20), fill=(0, 0, 0))
    color = GREY if server_ok is None else GREEN if server_ok else RED
    draw.ellipse((6, 5, 16, 15), fill=color)
    draw.text((22, 2), "lennart.cam", font=FONT_SMALL, fill=WHITE)
    draw.text((WIDTH - 70, 2), f"{fps:4.1f} fps", font=FONT_SMALL, fill=WHITE)
    return np.asarray(img)


def main() -> int:
    running = True

    def stop(*_):
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)  # systemd stoppar tjänsten med SIGTERM
    signal.signal(signal.SIGINT, stop)

    display, display_error = None, ""
    try:
        display = Display()
        print("Skärmen är igång", flush=True)
    except Exception as e:
        display_error = f"{type(e).__name__}: {e}"
        print(f"Skärmen gick inte att starta: {display_error}", flush=True)

    # Starta kameran innan första rapporten, så att den inte felaktigt säger "fel".
    camera, camera_error, camera_tried = None, "", time.monotonic()
    try:
        camera = start_camera()
        print("Kameran är igång", flush=True)
    except Exception as e:
        camera_error = f"{type(e).__name__}: {e}"
        print(f"Kameran gick inte att starta: {camera_error}", flush=True)
    fps = 0.0

    # Inställningar från adminvyn. CAMERA_FLIP gäller bara tills servern har svarat.
    device = {"camera_rotation": 180 if os.environ.get("CAMERA_FLIP", "0") == "1" else 0,
              "display_mode": "camera"}
    # Skärmkommandon från adminvyn utförs i huvudslingan, som är den enda tråden som pratar
    # med skärmen. Annars kunde en omstart krocka med en bild som håller på att skickas.
    # "flash" är en ACCESS-bild som visas en kort stund (från statussidan), och "flash_until" när den slutar.
    display_requests = {"restart": False, "flash": None, "flash_until": 0.0, "flash_from": 0.0}
    demo = DemoMode()

    # Efter varje servokommando skickas en rapport direkt, så att adminvyn ser resultatet.
    servo = ServoController(on_change=lambda: threading.Thread(target=heartbeat.send_once, daemon=True).start())
    recorder = Recorder()
    # Videoströmmen till lennart.cam går hela tiden (H.264 i HLS), se stream.py.
    # Den får kamerans senaste bild, samma som skärmen och livebilden.
    streamer = HlsStreamer(lambda: latest["rgb"])
    uploader = ClipUploader()

    def flash(screen: str, seconds: float) -> None:
        """Visa en ACCESS-bild en stund. Används av adminvyn, statussidan och vakten."""
        if screen in ACCESS_SCREENS or screen in ("timeout", "nyar"):
            # Sluttiden sätts först, så att huvudslingan aldrig ser bilden med en gammal sluttid.
            if display_requests["flash"] != screen:
                display_requests["flash_from"] = time.monotonic()   # timeoutsidorna börjar på första sidan
            display_requests["flash_until"] = time.monotonic() + seconds
            display_requests["flash"] = screen

    # Vakten: igenkänningen i skärmläget "Igenkänning" (auto). Se guard.py.
    # Rutorna på lennart.cam och suddningen av människor bygger på vaktens tittar (sightings.py).
    # Modellen tittar även utan skärmläget Igenkänning, så länge videoströmmen eller livebilden går.
    sightings = Sightings(get_motion=lambda: recorder.motion)
    # Varje ACCESS GRANTED och ACCESS DENIED går till loggen på lennart.cam, med bild (events.py).
    events = EventSender(extra_blur=lambda rgb: sightings.blur(rgb, force=True))
    # När kamera 1 senast gav en bild. Står slingan still är rörelsevärdet gammalt och räknas inte (2026-12-24):
    # annars kan ett fruset värde hålla luckan öppen hur länge som helst.
    frame_at = {"t": 0.0}
    guard = Guard(servo, device, flash, on_look=sightings.on_look,
                  look_always=lambda: streamer.wants_frames or live.active,
                  on_event=lambda kind, item, found, frame, t, nut, reason:
                  events.report(kind, item, found, frame, t, nut, reason),
                  # Rörelse håller luckan öppen (2026-12-19). Halva gränsen, som när ett klipp fortsätter: hellre öppen.
                  is_moving=lambda: time.monotonic() - frame_at["t"] < MOTION_STALE_S
                  and recorder.motion >= device.get("motion_sensitivity", 10) / 2)

    def status() -> dict:
        # Felmeddelandet skickas med, så att fel kan felsökas från lennart.cam utan att logga in på Pi:n.
        problems = []
        if camera is None and camera_error:
            problems.append(f"Kamera: {camera_error}")
        if display is None and display_error:
            problems.append(f"Skärm: {display_error}")
        report = {"camera_ok": camera is not None, "display_ok": display is not None, "fps": round(fps, 1),
                  "camera_rotation": device["camera_rotation"], "display_mode": device["display_mode"],
                  "display_info": (display.info() if display is not None else display_error)[:200],
                  "demo_info": demo.info(time.monotonic(), device.get("motion_sensitivity", 10),
                                         device.get("min_brightness", 15))[:200]
                  if device["display_mode"] == "demo" else None,
                  "servo_ok": servo.ok, "servo_info": servo.info()[:200],
                  "nuts_today": guard.nuts_today,   # kontrollrummet visar den bredvid gränsen för timeouten
                  "guard_info": (guard.info() + (f" · {events.info()}" if events.enabled else ""))[:200]}
        rec_info = recorder.info(len(uploader.waiting()))
        if uploader.last_error:
            rec_info += f" · {uploader.last_error}"
        report.update({"recording_ok": recorder.ok, "recording_info": rec_info[:200],
                       "stream_ok": streamer.ok, "stream_info": streamer.info()[:200]})
        # Wifi och GitHub-runnern visas bara i adminvyn, aldrig på den publika statussidan.
        runner_state, runner_info = runner.status()
        report.update({"wifi": wifi_manager.summary(), "runner": runner_state, "runner_info": runner_info})
        if problems:
            report["message"] = " · ".join(problems)[:200]
        return report

    heartbeat = Heartbeat(status)
    wifi_manager = wifi.WifiManager(heartbeat.post)
    heartbeat.start()
    if heartbeat.enabled:
        # Sparade nät och nät i närheten till adminvyn, en gång vid start och sedan när admin ber om det.
        threading.Timer(10, wifi_manager.report).start()

    # Senaste kamerabilden delas med livebilden, som skickar den när någon tittar.
    latest = {"rgb": None}

    def on_config(config: dict) -> None:
        device.update(config)
        streamer.configure(config)
        sightings.configure(config)
        servo.config.update({k: v for k, v in config.items() if k in servo.config})
        recorder.configure(config)
        print(f"Nya inställningar från lennart.cam: {config}", flush=True)

    def on_commands(commands: list) -> None:
        for cmd in commands:
            action = cmd.get("action", "")
            if action == "cam2_look":
                # Servern såg Lennart i kamera 2 (server/cam2.py). Kommer ungefär en gång i sekunden, så det loggas inte.
                guard.cam2_look(cmd.get("squirrel", 0), cmd.get("box"))
                continue
            if action == "cam2_other":
                # Servern såg en fågel eller ett annat djur i kamera 2 (sedan 2026-12-09). Loggas inte heller.
                guard.cam2_other(cmd)
                continue
            if action == "cam2_motion":
                # Något rör sig i kamera 2 (sedan 2026-12-19). Håller luckan öppen. Loggas inte.
                guard.cam2_motion()
                continue
            print(f"Kommando från lennart.cam: {wifi.masked(cmd)}", flush=True)  # aldrig wifilösenord i loggen
            if action == "display_restart":
                display_requests["restart"] = True
            elif action == "display_flash":
                flash(cmd.get("screen"), cmd.get("seconds", FLASH_S))
            elif action == "give_nut":
                # Översikten i adminvyn: ACCESS GRANTED, luckan upp och en nöt. Servona tar ett steg i taget.
                # Äldre form av kommandot. Servern skickar numera simulate_visit, som också stänger luckan.
                flash("granted", cmd.get("seconds", FLASH_S))
                servo.submit(cmd["lucka"])
                servo.submit(cmd["dispense"])
            elif action == "simulate_visit":
                # Testpanelen på lennart.cam: ett besök av Lennart som vakten gör det (guard.py), men utan
                # kameran. ACCESS GRANTED, luckan upp, en nöt, och luckan stängs efter en stund.
                flash("granted", cmd.get("seconds", FLASH_S))
                for key in ("open", "dispense"):
                    if cmd.get(key):
                        servo.submit(cmd[key])
                if cmd.get("close"):
                    timer = threading.Timer(cmd.get("close_after_s", 15), servo.submit, args=(cmd["close"],))
                    timer.daemon = True
                    timer.start()
            elif action.startswith("wifi_"):
                wifi_manager.handle(cmd)
            elif action == "record_test":
                recorder.record_test(cmd.get("seconds", 60))   # testklipp från adminvyn, båda kamerorna
            elif action == "clips_clear_queue":
                uploader.request_clear()
            else:
                servo.submit(cmd)

    # Stationens egen kopia av inställningarna gäller tills servern har svarat, så att
    # skärm, kontrast och servotider är rätt direkt efter en omstart.
    saved = settings_backup.load()
    if saved:
        on_config(saved)

    # Livebilden går i full takt när något rör sig. Rörelsen mäts av inspelningen (även när den är av).
    live = LiveSender(lambda: latest["rgb"], on_config, on_commands,
                      is_moving=lambda: recorder.motion >= device.get("motion_sensitivity", 10))
    live.start()
    uploader.start()
    streamer.start()

    frames, fps_since = 0, time.monotonic()
    shown = None  # vad skärmen senast fick, så att ACCESS-bilderna bara skickas när läget ändras
    scan_next, scan_failed = 0.0, False   # skanner-linjen under VÄNTAR PÅ BESÖKARE…
    newyear = nyar.NewYearScreen()        # nedräkningen och fyrverkerierna på nyårsnatten (nyar.py)
    newyear_check = 0.0                   # när det senast kollades om det är nyårsnatt (en gång i sekunden räcker)
    newyear_on = False
    last_image = {"img": None}  # senast visade bilden, som glitch-övergången börjar från

    def show(img: np.ndarray, transition: bool) -> None:
        """Visa en bild. Vid byte av läge spelas en kort glitch-övergång först, om den är påslagen."""
        if transition and device.get("lcd_glitch", True) and last_image["img"] is not None:
            for frame in glitch.frames(last_image["img"], img):
                display.show(frame)
        display.show(img)
        last_image["img"] = img
    while running:
        now = time.monotonic()
        # Läs läget en gång per varv: det kan ändras från adminvyn mitt i varvet.
        mode = device.get("display_mode", "camera")
        demo_on = display is not None and mode == "demo"
        if demo_on:
            mode = demo.screen(now)  # kamerabilden, eller ACCESS-bilden som lottades fram
        elif demo.background is not None:
            demo.reset()             # lär in bakgrunden på nytt nästa gång demoläget slås på
        guard_on = mode == "auto"
        if guard_on:
            mode = "waiting"         # igenkänningen visar VÄNTAR PÅ BESÖKARE… tills vakten visar något annat
            if now >= newyear_check:
                newyear_check, newyear_on = now + 1, nyar.active()
            if newyear_on:
                mode = "nyar"        # nyårsnatten 23.50–03.00: nedräkning och fyrverkerier i stället (nyar.py)
        if display_requests["flash"] and now < display_requests["flash_until"]:
            mode = display_requests["flash"]  # en ACCESS-bild från statussidan går före allt annat en stund
        else:
            display_requests["flash"] = None
        show_camera = display is not None and mode not in ACCESS_SCREENS and mode not in ("timeout", "nyar")
        # Timeoutsidorna byts var fjärde sekund: varje sida är en egen skärmbild, med glitch emellan.
        page = int((now - display_requests["flash_from"]) // TIMEOUT_PAGE_S) % 3
        screen_key = f"timeout:{page}" if mode == "timeout" else mode
        newyear_frame = None
        if display is not None and mode == "nyar":
            # Provet från adminvyn (display_flash "nyar") börjar 20 s före ett låtsat tolvslag. Bilderna ritas i
            # nyårstrådens takt, och varje ny bild får en egen nyckel så att den skickas till skärmen en gång.
            newyear.want(display_requests["flash_from"] if display_requests["flash"] == "nyar" else None)
            frame_id, newyear_frame = newyear.latest()
            screen_key = f"nyar:{frame_id}" if newyear_frame is not None else shown
        if display is not None:
            # SPI-hastigheten väljs i adminvyn (i MHz). LCD_SPI_HZ i .env gäller tills servern svarat.
            wanted_hz = int(device.get("lcd_spi_mhz", display.speed_hz / 1e6) * 1_000_000)
            restart = display_requests["restart"]
            display_requests["restart"] = False
            changed = wanted_hz != display.speed_hz
            wanted_gamma = device.get("lcd_gamma", "normal")  # kontrasten väljs i adminvyn
            gamma_changed = wanted_gamma != display.gamma
            try:
                if changed:
                    display.set_speed(wanted_hz)
                    print(f"Skärmen: SPI-hastighet {wanted_hz / 1e6:g} MHz", flush=True)
                if gamma_changed:
                    display.set_gamma(wanted_gamma)
                    print(f"Skärmen: kontrast {wanted_gamma}", flush=True)
                if restart:
                    display.restart()
                    print("Skärmen startades om från adminvyn", flush=True)
            except Exception as e:
                print(f"Skärmen: {type(e).__name__}: {e}", flush=True)
            if gamma_changed and not (changed or restart):
                threading.Thread(target=heartbeat.send_once, daemon=True).start()  # adminvyn ser ändringen direkt
            if changed or restart:
                shown = None  # skicka ACCESS-bilden igen, i den nya hastigheten eller efter omstarten
                threading.Thread(target=heartbeat.send_once, daemon=True).start()  # adminvyn ser ändringen direkt
        if display is not None and not show_camera and shown != screen_key:
            try:
                if mode == "nyar":
                    img = newyear_frame
                else:
                    img = timeout_screen(page, guard.fed_today, guard.limit) if mode == "timeout" else access_screen(mode)
            except Exception as e:
                # En skärmbild som inte går att rita får aldrig stoppa slingan: kameran, videoströmmen och
                # luckans rörelsemätning går i samma slinga (2026-12-24). ACCESS GRANTED visas i stället.
                print(f"Skärmen: {screen_key} gick inte att rita: {type(e).__name__}: {e}", flush=True)
                img = access_screen("granted")
            # Ingen glitch mellan två bilder i nyårsanimationen, bara när skärmen byter till eller från den.
            show(img, transition=shown is not None and not (mode == "nyar" and str(shown).startswith("nyar:")))
            shown = screen_key
        if display is not None and shown == "waiting" and now >= scan_next:
            # Skanner-linjen: bara linjens ruta, några kB, så att kameran i samma slinga inte väntar.
            scan_next = now + SCAN_STEP_S
            try:
                display.show_region(SCAN_BOX[0], SCAN_BOX[1], scanner_strip(now))
            except Exception as e:
                if not scan_failed:
                    print(f"Skärmen: skanner-linjen: {type(e).__name__}: {e}", flush=True)
                scan_failed = True
        if camera is None and now - camera_tried > CAMERA_RETRY_S:
            camera_tried = now
            try:
                camera = start_camera()
                print("Kameran är igång", flush=True)
            except Exception as e:
                camera_error = f"{type(e).__name__}: {e}"
                print(f"Kameran gick inte att starta: {camera_error}", flush=True)

        # Kameran behövs bara när skärmen ska visa kamerabilden, demoläget letar rörelse,
        # någon tittar på livebilden, inspelningen vid rörelse är påslagen eller videoströmmen går.
        if camera is None or not (show_camera or demo_on or guard_on or live.active or recorder.enabled
                                  or streamer.wants_frames):
            latest["rgb"] = None
            if show_camera and camera is None:
                show(add_status_bar(message_screen("Ingen kamera", camera_error), heartbeat.last_ok, fps),
                     transition=shown not in (None, "no-camera"))
                shown = "no-camera"
            time.sleep(0.2 if display is not None else 0.5)  # kort väntan, så att ett nytt skärmläge syns direkt
            continue

        try:
            frame = camera.capture_array("main")
        except Exception as e:
            camera_error = f"{type(e).__name__}: {e}"
            print(f"Kameran slutade fungera: {camera_error}", flush=True)
            camera = None
            continue
        frame_at["t"] = time.monotonic()
        rgb = np.ascontiguousarray(frame[..., ::-1])  # picamera2 levererar "RGB888" i ordningen blå, grön, röd
        rgb = rotate(rgb, device["camera_rotation"])
        # Videoströmmen och de enskilda bilderna får bilden med människor suddade (om det är påslaget).
        # Igenkänningen och inspelningen får den osuddade.
        latest["rgb"] = sightings.blur(rgb)
        recorder.feed(rgb)
        guard.feed(rgb)
        if demo_on:
            demo.feed(rgb, now, device.get("motion_sensitivity", 10), device.get("min_brightness", 15))

        if show_camera:
            show(add_status_bar(for_display(rgb), heartbeat.last_ok, fps), transition=shown not in (None, "camera"))
            shown = "camera"

        # Vänta in nästa bild, i den snabbaste takt som någon av skärmen, livebilden
        # och inspelningen behöver.
        wanted = [DISPLAY_FPS if show_camera or demo_on else 0, live.fps if live.active else 0,
                  recorder.fps if recorder.enabled else 0]
        target_fps = max(max(wanted), 1)
        spare = 1 / target_fps - (time.monotonic() - now)
        if spare > 0:
            time.sleep(spare)

        frames += 1
        if now - fps_since >= 5:
            fps = frames / (now - fps_since)
            frames, fps_since = 0, now

    print("Stänger av", flush=True)
    recorder.stop()
    heartbeat.stop()
    live.stop()
    uploader.stop()
    if camera is not None:
        camera.stop()
    if display is not None:
        display.close()
    return 0


def report_crash(error: str) -> None:
    """Visa felet på lennart.cam och på skärmen i stället för att bara dö.

    Programmet skickar en rapport med felet var 30:e sekund i fem minuter och avslutas
    sedan, så att systemd startar om det. Är felet tillfälligt fungerar nästa start, och
    är det ett fel i koden syns det i adminvyn utan att någon behöver logga in på Pi:n.
    """
    # Avsluta direkt om systemd stoppar tjänsten, t.ex. vid en ny deploy.
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    message = f"Programmet kraschade: {error}"[:200]
    try:
        Display().show(message_screen("Programfel", error))
    except Exception:
        pass  # skärmen kan vara orsaken, eller redan upptagen
    heartbeat = Heartbeat(lambda: {"message": message, "camera_ok": False, "display_ok": False})
    if not heartbeat.enabled:
        return
    end = time.monotonic() + 300
    while time.monotonic() < end:
        heartbeat.send_once()
        time.sleep(30)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        import traceback

        traceback.print_exc()
        last = traceback.extract_tb(e.__traceback__)[-1]
        report_crash(f"{type(e).__name__}: {e} ({Path(last.filename).name} rad {last.lineno})")
        sys.exit(1)
