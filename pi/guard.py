"""Vakten: igenkänningen som bestämmer vem som släpps in.

Gäller när skärmläget är "Igenkänning" (display_mode "auto") i adminvyn. Skärmen visar då
VÄNTAR PÅ BESÖKARE…, och modellen i detect.py tittar på kamerabilden ungefär en gång i sekunden.

- **Ekorre** i två av de tre senaste tittarna: ACCESS GRANTED, luckan öppnas och en nöt matas ut. Luckan
  står öppen så länge Lennart syns i någon av kamerorna, och stängs när han inte synts på guard_gone_s sekunder
  (5 s). Den står öppen minst guard_open_s (Luckan öppen minst, 30 s) och högst guard_max_open_s (3 minuter).
  Stannar han får han en ny nöt efter spärrtiden, utan att luckan stängs emellan. Medan luckan är öppen nekas
  inga djur: en fågel stänger inte luckan (Marcus 2026-12-19, så att luckan inte stängs på någon).
  (Marcus beslut 2026-12-19. Förut stängdes luckan alltid efter guard_open_s, oavsett om Lennart var kvar.)
  Rörelse håller också luckan öppen (2026-12-19): den stängs bara när varken Lennart eller någon rörelse har
  synts i kamera 1 eller kamera 2 på guard_gone_s sekunder. En ekorre som modellen tappar rör sig nästan
  alltid. Vid den längsta tiden stängs luckan även om modellen tror att Lennart är kvar, men bara när det har
  varit stilla i guard_gone_s sekunder. Det är bara en givare i öppningen som helt kan hindra att luckan
  stängs på hans tassar.
  Sedan VÄNTAR PÅ BESÖKARE… igen.
- **Timeout** (2026-12-23, Marcus): när dagens nötter är utdelade (guard_max_per_day, "Nötter per dag innan
  timeout") öppnas luckan ändå när Lennart känns igen, med samma regler för när den stängs, så att han ser att
  skålen är tom. Ingen nöt matas ut, och skärmen visar timeoutsidorna (timeout_screen i main.py) i stället för
  ACCESS GRANTED. Räkningen sparas på stationen (nuts_today.json) och börjar om vid midnatt, inte vid omstart.
- **Fågel eller annat djur** i två av de tre senaste tittarna: ACCESS DENIED en stund (guard_denied_s, 15 s),
  sedan VÄNTAR PÅ BESÖKARE… igen.
- **Människa:** ingenting händer. Syns en ekorre samtidigt räknas det ändå som en ekorre
  (Marcus beslut 2026-11-28). En människa ger aldrig ACCESS DENIED.

**Kamera 2** (sedan 2026-11-29): servern bedömer kamera 2:s bild med samma metod (server/cam2.py) och
skickar varje titt där Lennart syns hit (cam2_look). En sådan titt räknas som en ekorretitt, men bara en
gång och bara några sekunder. Sedan 2026-12-09 kan kamera 2 också neka (Marcus beslut): ser servern en
fågel eller ett annat djur där (cam2_other) räknas det som en nekad titt på samma sätt, men bara när kamera 1
inte själv ser en ekorre eller ett annat djur. Skator som bara syntes från kamera 2 släpptes förut förbi.

Två av tre gör att en enstaka felbedömning inte räcker, men en enstaka missad titt mitt i ett
besök stoppar inte heller beslutet (sedan 2026-11-29, förut två gånger i rad). Spärrtiden och dygnets
maxantal skyddar mot för många nötter. Kommandona för luckan och utmatningen byggs av
servern (guard_commands i server/live.py), så de följer inställningarna i adminvyn.
"""

import json
import os
import threading
import time
from collections import deque

from settings_backup import STATE_DIR

INTERVAL_S = 1.0    # så ofta modellen tittar
CONFIRM = 2         # så många av de senaste WINDOW tittarna som måste se samma sak
WINDOW = 3          # två av tre (Marcus 2026-11-29). Förut två i rad.
CAM2_HOLD_S = 6.0   # så länge en titt från kamera 2 räknas (bilden därifrån kommer fram några sekunder sent)
SQ_LOOK_HOLD_S = 4.0  # en ekorre i kamera 1 så här nyss: den bilden används i loggen även om kamera 2 avgjorde
PERSON_THRESHOLD = 0.45  # syns en människa så här säkert blir det ingen ACCESS DENIED
TIMEOUT_SHOW_S = 12  # timeoutsidorna utan lucka: alla tre sidorna en gång (4 s var)
CLOSE_MARGIN_S = 4  # luckan stängs långsamt; så länge till visas ACCESS GRANTED efter att den börjat stängas
# Luckan efter en nöt (2026-12-19), standardvärden om servern inte skickat inställningarna:
OPEN_MIN_S = 30     # guard_open_s: minst så länge, så att luckan inte stängs på hans tassar om kameran tappar honom
GONE_S = 5          # guard_gone_s: stängs när Lennart inte synts i någon kamera så här länge
OPEN_MAX_S = 180    # guard_max_open_s: efter så här länge räcker det att det är stilla, om modellen tar något annat för Lennart
# Händelser till loggen på lennart.cam (events.py): samma djur som nekas om och om igen, eller en
# ekorre som känns igen igen utan ny nöt, blir en händelse i stället för en var tjugonde sekund.
# Varje nöt som matas ut blir alltid en egen händelse.
EVENT_GAP_S = 120
# Dagens nötter, så att timeouten håller även när stationen startar om (varje deploy startar om den).
COUNT_PATH = STATE_DIR / "nuts_today.json"
# Luckan öppen: finns filen när programmet startar stod luckan öppen när det slutade (krasch eller deploy).
# Då stängs den med de vanliga reglerna i stället för att bli stående öppen (2026-12-24).
DOOR_PATH = STATE_DIR / "door_open.json"


def _share_box(raw) -> list[float] | None:
    """Rutan från kamera 2 som andelar 0–1 av kamera 2:s bild (server/cam2.py), eller None om den saknas eller är fel."""
    try:
        box = [float(v) for v in raw]
    except (TypeError, ValueError):
        return None
    if len(box) != 4 or not all(0 <= v <= 1 for v in box) or box[2] <= box[0] or box[3] <= box[1]:
        return None
    return box


class Guard:
    def __init__(self, servo, device: dict, flash, on_look=None, look_always=lambda: False, on_event=None,
                 is_moving=lambda: False) -> None:
        self.servo = servo
        self.device = device          # inställningarna från adminvyn
        self.flash = flash            # flash(skärmbild, sekunder): visa en ACCESS-bild en stund
        self.frame = None
        self.frame_t = 0.0            # när bilden togs (klocktid), så att rutorna kan visas i takt med videon
        # on_look(fynd, tid, bredd, höjd) anropas efter varje titt, för rutorna på lennart.cam och suddningen.
        # look_always() säger om modellen ska titta även när skärmläget inte är Igenkänning.
        self.on_look = on_look
        self.look_always = look_always
        # on_event(typ, fyndet, alla fynd, bilden, tid, nöt, skäl): till loggen på lennart.cam (events.py).
        self.on_event = on_event
        self._logged: dict[tuple, float] = {}   # (typ, klass) -> när den senast loggades
        self.detector = None
        self.error = ""
        self.recent: deque = deque(maxlen=WINDOW)   # de senaste tittarna: "ekorre", "nekad" eller None
        self.cam2_votes: deque = deque(maxlen=10)   # (monotonic, poäng, ruta) för tittar från kamera 2 som inte räknats än
        self.cam2_used = 0                          # tittar från kamera 2 som räknats, för adminvyn
        self.cam2_box: list[float] | None = None    # senaste rutan från kamera 2 som räknats, till besökets box2
        self.cam2_others: deque = deque(maxlen=10)  # (monotonic, {"group", "class", "other", "box2"}) annat djur i kamera 2
        self.cam2_other_used = 0                    # nekade tittar från kamera 2 som räknats, för adminvyn
        self.last_sq: tuple | None = None           # (monotonic, fyndet, (fynd, bild, tid)) senaste ekorren i kamera 1
        self.busy_until = 0.0         # under en pågående visning tittar vakten inte
        # Luckan öppen efter en nöt: {"opened": monotonic, "close": kommandot som stänger den}, annars None.
        self.door: dict | None = None
        self.seen_at = -1e9           # när kamera 1 senast såg Lennart (monotonic)
        self.cam2_seen_at = -1e9      # när servern senast sa att kamera 2 ser honom (bilden kommer några sekunder sent)
        self.is_moving = is_moving    # is_moving(): rör sig något i kamera 1 just nu (inspelningens rörelsemätning)
        self.moved_at = -1e9          # när något senast rörde sig i kamera 1
        self.cam2_moved_at = -1e9     # när servern senast sa att något rör sig i kamera 2
        self.last_feed = -1e9
        self.fed_today = 0
        self.today = time.strftime("%Y-%m-%d")
        self._load_count()
        if DOOR_PATH.exists():
            # Stängningskommandot hämtas ur inställningarna när luckan ska stängas (_close).
            self.door = {"opened": time.monotonic(), "close": None, "restored": True}
            self.seen_at = time.monotonic()
            print("Vakten: luckan stod öppen när programmet startade, den stängs med de vanliga reglerna", flush=True)
        self.last_event = ""
        self.seconds_per_look = None
        self.model_name = None
        self.checker = None           # Ekorrkoll (detect.SquirrelCheck), laddas när metoden väljs
        self.checker_error = ""
        threading.Thread(target=self._run, name="vakt", daemon=True).start()

    @property
    def active(self) -> bool:
        return self.device.get("display_mode") == "auto"

    def feed(self, rgb) -> None:
        """Senaste kamerabilden. Vakten tar den när den hinner."""
        self.frame, self.frame_t = rgb, time.time()

    def cam2_look(self, score, box=None) -> None:
        """Servern såg Lennart i kamera 2 (kommandot cam2_look). box: rutan i kamera 2:s bild, om modellen ritade en."""
        try:
            self.cam2_votes.append((time.monotonic(), float(score), _share_box(box)))
            self.cam2_seen_at = time.monotonic()
        except (TypeError, ValueError):
            pass

    def cam2_motion(self) -> None:
        """Något rör sig i kamera 2 (kommandot cam2_motion). Håller luckan öppen."""
        self.cam2_moved_at = time.monotonic()

    def cam2_other(self, cmd: dict) -> None:
        """Servern såg en fågel eller ett annat djur i kamera 2 (kommandot cam2_other)."""
        try:
            group = cmd.get("group") if cmd.get("group") in ("fågel", "annat djur") else "annat djur"
            name = str(cmd.get("class") or "Animal")[:60]
            self.cam2_others.append((time.monotonic(), {"group": group, "class": name, "other": float(cmd.get("other", 0)),
                                                        "box2": _share_box(cmd.get("box"))}))
        except (TypeError, ValueError):
            pass

    def _cam2_other_vote(self) -> dict | None:
        """Ta en nekad titt från kamera 2 som inte räknats än och är färsk nog, eller None."""
        now = time.monotonic()
        while self.cam2_others and now - self.cam2_others[0][0] > CAM2_HOLD_S:
            self.cam2_others.popleft()
        return self.cam2_others.popleft()[1] if self.cam2_others else None

    def _cam2_vote(self) -> tuple[float, list[float] | None] | None:
        """Ta en titt från kamera 2 som inte räknats än och är färsk nog: (poäng, ruta eller None), eller None."""
        now = time.monotonic()
        while self.cam2_votes and now - self.cam2_votes[0][0] > CAM2_HOLD_S:
            self.cam2_votes.popleft()
        return self.cam2_votes.popleft()[1:] if self.cam2_votes else None

    def info(self) -> str:
        if not self.active:
            if self.look_always() and self.seconds_per_look:
                return f"Bara rutor på lennart.cam (skärmläget är inte Igenkänning) · {self.seconds_per_look:.1f} s per bild"
            return "Igenkänningen är av"
        if self.error:
            return f"Igenkänningen fungerar inte: {self.error}"
        if self.detector is None:
            return "Igenkänningen startar"
        parts = [f"Igenkänningen är på ({self.model_name}"
                 + (" + ekorrkoll" if self.device.get("recog_method", "ekorrkoll") == "ekorrkoll" and self.checker else "") + ")"]
        if self.device.get("recog_method", "ekorrkoll") == "ekorrkoll" and self.checker_error:
            parts.append(f"ekorrkollen saknas: {self.checker_error}")
        if self.seconds_per_look:
            parts.append(f"{self.seconds_per_look:.1f} s per bild")
        if self.cam2_used:
            parts.append(f"tittar från kamera 2: {self.cam2_used}")
        if self.cam2_other_used:
            parts.append(f"nekade tittar från kamera 2: {self.cam2_other_used}")
        if self.door:
            parts.append(f"luckan öppen sedan {time.monotonic() - self.door['opened']:.0f} s")
        parts.append(f"nötter i dag {self.nuts_today} av {self.limit}" + (" (nötstopp)" if self.fed_today >= self.limit else ""))
        if self.last_event:
            parts.append(f"senast: {self.last_event}")
        return " · ".join(parts)

    # ---------- beslut ----------

    def _event(self, kind: str, item: dict | None, look: tuple | None, nut: bool, reason: str = "") -> None:
        if not self.on_event or item is None or look is None:
            return
        key = (kind, item["class"])
        now = time.monotonic()
        if not nut and now - self._logged.get(key, -1e9) < EVENT_GAP_S:
            return
        self._logged[key] = now
        found, frame, frame_t = look
        if kind == "granted":
            # Dagens nötter efter besöket och gränsen, så att loggen kan visa till exempel 5/18 (2026-12-24).
            item = dict(item, nuts=[self.fed_today, self.limit])
        try:
            self.on_event(kind, item, found, frame, frame_t, nut, reason)
        except Exception as e:
            print(f"Vakten: händelsen kunde inte skickas vidare: {type(e).__name__}: {e}", flush=True)

    def _load_count(self) -> None:
        try:
            saved = json.loads(COUNT_PATH.read_text())
            if saved.get("day") == self.today:
                self.fed_today = max(0, int(saved.get("fed", 0)))
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    def _count_nut(self) -> None:
        self.fed_today += 1
        try:
            COUNT_PATH.parent.mkdir(parents=True, exist_ok=True)
            tmp = COUNT_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps({"day": self.today, "fed": self.fed_today}))
            os.replace(tmp, COUNT_PATH)
        except OSError as e:
            print(f"Vakten: dagens nötter kunde inte sparas: {type(e).__name__}: {e}", flush=True)

    def _roll_day(self) -> None:
        today = time.strftime("%Y-%m-%d")
        if today != self.today:
            self.today, self.fed_today = today, 0

    @property
    def nuts_today(self) -> int:
        """Dagens nötter från vakten, till kontrollrummet (rapporten nuts_today)."""
        self._roll_day()
        return self.fed_today

    @property
    def limit(self) -> int:
        return self.device.get("guard_max_per_day", 18)

    def _set_door(self, door: dict | None) -> None:
        self.door = door
        try:
            if door is None:
                DOOR_PATH.unlink(missing_ok=True)
            else:
                DOOR_PATH.parent.mkdir(parents=True, exist_ok=True)
                DOOR_PATH.write_text(json.dumps({"timeout": bool(door.get("timeout"))}))
        except OSError as e:
            print(f"Vakten: luckans läge kunde inte sparas: {type(e).__name__}: {e}", flush=True)

    def _granted(self, score: float, item: dict | None = None, look: tuple | None = None) -> None:
        now = time.monotonic()
        self._roll_day()
        cmds = self.device.get("guard_cmds") or {}
        open_s = self.device.get("guard_open_s", 20)
        clock = time.strftime("%H.%M")
        if self.door is not None:
            self._granted_while_open(score, item, look, cmds, now, clock)
            return
        if self.fed_today >= self.limit:
            self._timeout(score, item, look, cmds, now, clock)
            return
        if now - self.last_feed < self.device.get("guard_cooldown_s", 60):
            # Lennart igen inom spärrtiden: han känns igen, men får ingen ny nöt.
            self.flash("granted", 5)
            self.busy_until = now + 5
            self.last_event = f"ekorre {score:.2f} kl. {clock}, ingen nöt (spärrtid)"
            self._event("granted", item, look, False, "cooldown")
            return
        if cmds.get("open"):
            self.servo.submit(cmds["open"])
        if cmds.get("dispense"):
            self.servo.submit(cmds["dispense"])
            self._count_nut()
            self.last_feed = now
        if cmds.get("open") and cmds.get("close"):
            # Luckan står öppen så länge Lennart syns (_door_tick). Vakten fortsätter titta under tiden.
            self._set_door({"opened": now, "close": cmds["close"]})
            self.seen_at = now
            self.flash("granted", self._door_limits()[2] + CLOSE_MARGIN_S)   # kortas när luckan stängs
            self.busy_until = now
        else:
            self.flash("granted", open_s + CLOSE_MARGIN_S)
            self.busy_until = now + open_s + CLOSE_MARGIN_S
        what = "en nöt" if cmds.get("dispense") else "ingen nöt (utmatningen är inte inställd)"
        if not cmds.get("open"):
            what += ", luckan rördes inte (dess lägen är inte sparade)"
        self.last_event = f"ekorre {score:.2f} kl. {clock}, {what}"
        self._event("granted", item, look, bool(cmds.get("dispense")), "" if cmds.get("dispense") else "no_dispense")
        print(f"Vakten: ekorre ({score:.2f}), ACCESS GRANTED, {what}", flush=True)

    def _granted_while_open(self, score: float, item, look, cmds: dict, now: float, clock: str) -> None:
        """Lennart känns igen igen medan luckan står öppen: en ny nöt efter spärrtiden, luckan står kvar.
        Inom spärrtiden händer ingenting, och skärmen visar redan ACCESS GRANTED."""
        if now - self.last_feed < self.device.get("guard_cooldown_s", 60) or not cmds.get("dispense"):
            return
        if self.door.get("timeout") or self.fed_today >= self.limit:
            return
        self.servo.submit(cmds["dispense"])
        self._count_nut()
        self.last_feed = now
        self.last_event = f"ekorre {score:.2f} kl. {clock}, en nöt till (luckan står öppen)"
        self._event("granted", item, look, True)
        print(f"Vakten: ekorre ({score:.2f}), luckan står öppen, en nöt till", flush=True)

    def _timeout(self, score: float, item, look, cmds: dict, now: float, clock: str) -> None:
        """Dagens nötter är utdelade: luckan öppnas ändå, så att Lennart ser att skålen är tom, men ingen nöt
        matas ut. Skärmen visar timeoutsidorna. Luckan stängs med samma regler som annars (_door_tick)."""
        if cmds.get("open") and cmds.get("close"):
            self.servo.submit(cmds["open"])
            self._set_door({"opened": now, "close": cmds["close"], "timeout": True})
            self.seen_at = now
            self.flash("timeout", self._door_limits()[2] + CLOSE_MARGIN_S)   # kortas när luckan stängs
            self.busy_until = now
            what = "luckan öppen så att han ser den tomma skålen"
        else:
            self.flash("timeout", TIMEOUT_SHOW_S)
            self.busy_until = now + TIMEOUT_SHOW_S
            what = "luckan rördes inte (dess lägen är inte sparade)"
        self.last_event = f"ekorre {score:.2f} kl. {clock}, nötstopp ({self.fed_today}/{self.limit} nötter), {what}"
        self._event("granted", item, look, False, "daylimit")
        print(f"Vakten: ekorre ({score:.2f}), nötstopp, {self.fed_today}/{self.limit} nötter, {what}", flush=True)

    def _door_limits(self) -> tuple[float, float, float]:
        """(minst öppen, stängs när Lennart varit borta så här länge, högst öppen) i sekunder."""
        d = self.device
        return (d.get("guard_open_s", OPEN_MIN_S), d.get("guard_gone_s", GONE_S), d.get("guard_max_open_s", OPEN_MAX_S))

    def _door_tick(self) -> None:
        """Stäng luckan när varken Lennart eller någon rörelse har synts på en stund i någon av kamerorna.
        Efter den längsta tiden räcker det att det har varit stilla."""
        if self.door is None:
            return
        try:
            if self.is_moving():
                self.moved_at = time.monotonic()
        except Exception:
            self.moved_at = time.monotonic()    # osäkert om något rör sig: låt luckan stå
        if not self.active:
            self._close("skärmläget är inte längre Igenkänning")
            return
        now = time.monotonic()
        least, gone_s, most = self._door_limits()
        opened_for = now - self.door["opened"]
        gone_for = now - max(self.seen_at, self.cam2_seen_at)
        still_for = now - max(self.moved_at, self.cam2_moved_at)
        if opened_for >= least and gone_for >= gone_s and still_for >= gone_s:
            self._close(f"varken Lennart eller rörelse på {gone_s:g} s")
        elif opened_for >= most and still_for >= gone_s:
            self._close(f"öppen i {most:g} s, längsta tiden, och stilla i {gone_s:g} s")

    def _close(self, why: str) -> None:
        door = self.door
        if door is None:
            return
        close = door.get("close") or (self.device.get("guard_cmds") or {}).get("close")
        if not close:
            # Inställningarna har inte kommit än (strax efter start): luckan står kvar tills de finns.
            return
        self._set_door(None)
        self.servo.submit(close)
        # ACCESS GRANTED (eller timeoutsidorna) medan luckan stängs, sedan VÄNTAR PÅ BESÖKARE…
        self.flash("timeout" if door.get("timeout") else "granted", CLOSE_MARGIN_S)
        self.busy_until = time.monotonic() + CLOSE_MARGIN_S
        self.recent.clear()
        self.last_event += f", luckan stängd efter {time.monotonic() - door['opened']:.0f} s"
        print(f"Vakten: luckan stängs ({why})", flush=True)

    def _denied(self, group: str, score: float, item: dict | None = None, look: tuple | None = None) -> None:
        seconds = self.device.get("guard_denied_s", 15)
        self.flash("denied", seconds)
        self.busy_until = time.monotonic() + seconds
        self.last_event = f"{group} {score:.2f} kl. {time.strftime('%H.%M')}, nekad"
        print(f"Vakten: {group} ({score:.2f}), ACCESS DENIED", flush=True)
        self._event("denied", item, look, False)

    # ---------- tråden ----------

    def _load(self) -> bool:
        wanted = self.device.get("recog_model", "yolov8n-oiv7")
        if self.detector is not None and self.model_name == wanted:
            return True
        try:
            from detect import Detector, model_path
            # Två trådar: modellen får två av Pi:ns fyra kärnor, så att videokodningen (stream.py) hinner med.
            path = model_path(wanted)
            self.detector = Detector(path, threads=2)
            self.model_name = wanted
            self.error = ""
            print(f"Vakten: modellen {path.name} är laddad", flush=True)
            return True
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"[:150]
            print(f"Vakten: modellen kunde inte laddas: {self.error}", flush=True)
            return False

    def _checker(self):
        """Klassificeraren för metoden ekorrkoll. Saknas den gäller resten av metoden ändå."""
        if self.checker is None and not self.checker_error:
            try:
                from detect import SquirrelCheck
                self.checker = SquirrelCheck(threads=2)
                print("Vakten: ekorrkollen är laddad", flush=True)
            except Exception as e:
                self.checker_error = f"{type(e).__name__}: {e}"[:150]
                print(f"Vakten: ekorrkollen kunde inte laddas: {self.checker_error}", flush=True)
        return self.checker

    def _run(self) -> None:
        while True:
            self._door_tick()
            started = time.monotonic()
            frame, frame_t = self.frame, self.frame_t
            deciding = self.active and started >= self.busy_until
            if frame is None or not (deciding or self.look_always() or self.door):
                self.recent.clear()
                time.sleep(0.3)
                continue
            if not self._load():
                time.sleep(30)    # försök igen om en stund
                continue
            try:
                found = self.detector.detect(frame)
            except Exception as e:
                self.error = f"{type(e).__name__}: {e}"[:150]
                time.sleep(5)
                continue
            # Ekorrkoll: en andra bedömning av djurrutorna, hela bilden och mitten (detect.py).
            frame_check = 0.0
            if self.device.get("recog_method", "ekorrkoll") == "ekorrkoll":
                from detect import as_squirrels
                checker = self._checker()
                if checker is not None:
                    try:
                        frame_check = checker.check(frame, found)
                    except Exception as e:
                        print(f"Vakten: ekorrkollen misslyckades: {type(e).__name__}: {e}", flush=True)
                as_squirrels(found, self.device)
            self.error = ""
            self.seconds_per_look = time.monotonic() - started
            if self.on_look:
                try:
                    self.on_look(found, frame_t, frame.shape[1], frame.shape[0])
                except Exception as e:
                    print(f"Vakten: rutorna kunde inte skickas vidare: {type(e).__name__}: {e}", flush=True)
            if not deciding:
                # Bara rutor: under en pågående visning, eller när skärmläget inte är Igenkänning.
                self.recent.clear()
                self.cam2_votes.clear()
                self.cam2_others.clear()
                self.cam2_box = None
                time.sleep(max(0.0, INTERVAL_S - (time.monotonic() - started)))
                continue
            from detect import judge
            j = judge(found, self.device, frame_check)       # metoden väljs i adminvyn (recog_method)
            squirrel, squirrel_ok = j["squirrel"], j["squirrel_ok"]
            other_group, other, other_ok = j["other_group"], j["other"], j["other_ok"]
            # Rutorna till loggen på lennart.cam: den troligaste ekorren och det säkraste andra djuret.
            best_item: dict[str, dict] = {}
            sq = [d for d in found if d.get("squirrel", d["score"] if d["group"] == "ekorre" else 0.0) > 0]
            if sq:
                top = max(sq, key=lambda d: d.get("squirrel", d["score"]))
                best_item["ekorre"] = {**top, "class": "Squirrel", "group": "ekorre", "score": squirrel}
            if "ekorre" not in best_item and squirrel_ok:
                # Ekorrkollen såg en ekorre i bildens mitt utan att YOLO ritade någon ruta: mitten blir rutan.
                h, w = frame.shape[:2]
                side = min(w, h) * 0.75
                best_item["ekorre"] = {"class": "Squirrel", "group": "ekorre", "score": squirrel,
                                       "box": [(w - side) / 2, (h - side) / 2, (w + side) / 2, (h + side) / 2]}
            others = [d for d in found if d["group"] == other_group]
            if others:
                best_item[other_group] = max(others, key=lambda d: d["score"])
            look = (found, frame, frame_t)
            if "ekorre" in best_item and squirrel_ok:
                self.last_sq = (time.monotonic(), best_item["ekorre"], look)
            if squirrel_ok:
                self.seen_at = time.monotonic()    # Lennart syns i kamera 1: luckan får stå kvar
            # Kamera 2: såg servern Lennart där räknas det som en ekorretitt, om kamera 1 inte redan såg honom.
            via_cam2 = False
            if not squirrel_ok:
                cam2_vote = self._cam2_vote()
                if cam2_vote is not None:
                    squirrel_ok, via_cam2 = True, True
                    squirrel = max(squirrel, cam2_vote[0])
                    if cam2_vote[1]:
                        self.cam2_box = cam2_vote[1]
                    self.cam2_used += 1
            # Kamera 2: såg servern en fågel eller ett annat djur räknas det som en nekad titt, men bara när kamera 1
            # varken ser en ekorre eller ett annat djur själv (2026-12-09).
            cam2_other = None
            if not squirrel_ok and not other_ok:
                cam2_other = self._cam2_other_vote()
                if cam2_other is not None:
                    other_ok, other_group, other = True, cam2_other["group"], cam2_other["other"]
                    self.cam2_other_used += 1
            elif squirrel_ok:
                self.cam2_others.clear()      # Lennart är här: gamla nekade tittar från kamera 2 ska inte räknas
            self.recent.append("ekorre" if squirrel_ok else "nekad" if other_ok else None)
            if self.recent.count("ekorre") >= CONFIRM:
                self.recent.clear()
                self.cam2_votes.clear()
                cam2_box, self.cam2_box = self.cam2_box, None
                item, used = best_item.get("ekorre") if not via_cam2 else None, look
                if item is None and self.last_sq and time.monotonic() - self.last_sq[0] < SQ_LOOK_HOLD_S:
                    _, item, used = self.last_sq          # kamera 1 såg honom nyss: använd den bilden
                if item is None:
                    # Bara kamera 2 såg honom. Kamera 1:s bild används i loggen, utan ruta, märkt "CAM 02".
                    # Rutan i kamera 2:s bild följer med som box2 (2026-12-14), så att den inte ritas på kamera 1:s bild.
                    item = {"class": "Squirrel", "group": "ekorre", "score": squirrel, "box": [0, 0, 1, 1], "via": "cam2",
                            "box2": cam2_box}
                elif via_cam2:
                    item = {**item, "via": "cam2"}
                self._granted(squirrel, item, used)
            elif self.recent.count("nekad") >= CONFIRM and not self.door:
                # Medan luckan står öppen nekas inga djur, och luckan stängs inte för dem (2026-12-19).
                self.recent.clear()
                self.cam2_others.clear()
                item = best_item.get(other_group)
                if item is None and cam2_other is not None:
                    # Bara kamera 2 såg djuret. Kamera 1:s bild används i loggen, utan ruta, märkt "CAM 02".
                    # Rutan i kamera 2:s bild följer med som box2 (2026-12-14).
                    item = {"class": cam2_other["class"], "group": other_group, "score": other, "box": [0, 0, 1, 1], "via": "cam2",
                            "box2": cam2_other.get("box2")}
                self._denied(other_group, other, item, (found, frame, frame_t))
            spare = INTERVAL_S - (time.monotonic() - started)
            if spare > 0:
                time.sleep(spare)
