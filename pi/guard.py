"""Vakten: igenkänningen som bestämmer vem som släpps in.

Gäller när skärmläget är "Igenkänning" (display_mode "auto") i adminvyn. Skärmen visar då
VÄNTAR PÅ BESÖKARE…, och modellen i detect.py tittar på kamerabilden ungefär en gång i sekunden.

- **Ekorre** i två av de tre senaste tittarna: ACCESS GRANTED, luckan öppnas, en nöt matas ut, och luckan
  stängs efter en stund (guard_open_s, 20 s som standard). Sedan VÄNTAR PÅ BESÖKARE… igen.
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

import threading
import time
from collections import deque

INTERVAL_S = 1.0    # så ofta modellen tittar
CONFIRM = 2         # så många av de senaste WINDOW tittarna som måste se samma sak
WINDOW = 3          # två av tre (Marcus 2026-11-29). Förut två i rad.
CAM2_HOLD_S = 6.0   # så länge en titt från kamera 2 räknas (bilden därifrån kommer fram några sekunder sent)
SQ_LOOK_HOLD_S = 4.0  # en ekorre i kamera 1 så här nyss: den bilden används i loggen även om kamera 2 avgjorde
PERSON_THRESHOLD = 0.45  # syns en människa så här säkert blir det ingen ACCESS DENIED
CLOSE_MARGIN_S = 4  # luckan stängs långsamt; så länge till visas ACCESS GRANTED efter att den börjat stängas
# Händelser till loggen på lennart.cam (events.py): samma djur som nekas om och om igen, eller en
# ekorre som känns igen igen utan ny nöt, blir en händelse i stället för en var tjugonde sekund.
# Varje nöt som matas ut blir alltid en egen händelse.
EVENT_GAP_S = 120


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
    def __init__(self, servo, device: dict, flash, on_look=None, look_always=lambda: False, on_event=None) -> None:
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
        self.last_feed = -1e9
        self.fed_today = 0
        self.today = time.strftime("%Y-%m-%d")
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
        except (TypeError, ValueError):
            pass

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
        parts.append(f"nötter i dag {self.fed_today} av {self.device.get('guard_max_per_day', 20)}")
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
        try:
            self.on_event(kind, item, found, frame, frame_t, nut, reason)
        except Exception as e:
            print(f"Vakten: händelsen kunde inte skickas vidare: {type(e).__name__}: {e}", flush=True)

    def _granted(self, score: float, item: dict | None = None, look: tuple | None = None) -> None:
        now = time.monotonic()
        today = time.strftime("%Y-%m-%d")
        if today != self.today:
            self.today, self.fed_today = today, 0
        cmds = self.device.get("guard_cmds") or {}
        open_s = self.device.get("guard_open_s", 20)
        clock = time.strftime("%H.%M")
        if now - self.last_feed < self.device.get("guard_cooldown_s", 60):
            # Lennart igen inom spärrtiden: han känns igen, men får ingen ny nöt.
            self.flash("granted", 5)
            self.busy_until = now + 5
            self.last_event = f"ekorre {score:.2f} kl. {clock}, ingen nöt (spärrtid)"
            self._event("granted", item, look, False, "cooldown")
            return
        if self.fed_today >= self.device.get("guard_max_per_day", 20):
            self.flash("granted", 5)
            self.busy_until = now + 5
            self.last_event = f"ekorre {score:.2f} kl. {clock}, ingen nöt (dygnets nötter är slut)"
            self._event("granted", item, look, False, "daylimit")
            return
        self.flash("granted", open_s + CLOSE_MARGIN_S)
        if cmds.get("open"):
            self.servo.submit(cmds["open"])
        if cmds.get("dispense"):
            self.servo.submit(cmds["dispense"])
            self.fed_today += 1
            self.last_feed = now
        if cmds.get("close"):
            timer = threading.Timer(open_s, self.servo.submit, args=(cmds["close"],))
            timer.daemon = True
            timer.start()
        self.busy_until = now + open_s + CLOSE_MARGIN_S
        what = "en nöt" if cmds.get("dispense") else "ingen nöt (utmatningen är inte inställd)"
        if not cmds.get("open"):
            what += ", luckan rördes inte (dess lägen är inte sparade)"
        self.last_event = f"ekorre {score:.2f} kl. {clock}, {what}"
        self._event("granted", item, look, bool(cmds.get("dispense")), "" if cmds.get("dispense") else "no_dispense")
        print(f"Vakten: ekorre ({score:.2f}), ACCESS GRANTED, {what}", flush=True)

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
            started = time.monotonic()
            frame, frame_t = self.frame, self.frame_t
            deciding = self.active and started >= self.busy_until
            if frame is None or not (deciding or self.look_always()):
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
            elif self.recent.count("nekad") >= CONFIRM:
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
