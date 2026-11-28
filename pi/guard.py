"""Vakten: igenkänningen som bestämmer vem som släpps in.

Gäller när skärmläget är "Igenkänning" (display_mode "auto") i adminvyn. Skärmen visar då
VÄNTAR PÅ BESÖKARE…, och modellen i detect.py tittar på kamerabilden ungefär en gång i sekunden.

- **Ekorre**, två gånger i rad: ACCESS GRANTED, luckan öppnas, en nöt matas ut, och luckan
  stängs efter en stund (guard_open_s, 15 s som standard). Sedan VÄNTAR PÅ BESÖKARE… igen.
- **Fågel eller annat djur**, två gånger i rad: ACCESS DENIED en stund (guard_denied_s, 15 s),
  sedan VÄNTAR PÅ BESÖKARE… igen.
- **Människa:** ingenting händer. Syns en ekorre samtidigt räknas det ändå som en ekorre
  (Marcus beslut 2026-11-28). En människa ger aldrig ACCESS DENIED.

Två gånger i rad gör att en enstaka felbedömning inte räcker. Spärrtiden och dygnets
maxantal skyddar mot för många nötter. Kommandona för luckan och utmatningen byggs av
servern (guard_commands i server/live.py), så de följer inställningarna i adminvyn.
"""

import threading
import time

INTERVAL_S = 1.0    # så ofta modellen tittar
CONFIRM = 2         # så många gånger i rad som krävs
PERSON_THRESHOLD = 0.45  # syns en människa så här säkert blir det ingen ACCESS DENIED
CLOSE_MARGIN_S = 4  # luckan stängs långsamt; så länge till visas ACCESS GRANTED efter att den börjat stängas


class Guard:
    def __init__(self, servo, device: dict, flash, on_look=None, look_always=lambda: False) -> None:
        self.servo = servo
        self.device = device          # inställningarna från adminvyn
        self.flash = flash            # flash(skärmbild, sekunder): visa en ACCESS-bild en stund
        self.frame = None
        self.frame_t = 0.0            # när bilden togs (klocktid), så att rutorna kan visas i takt med videon
        # on_look(fynd, tid, bredd, höjd) anropas efter varje titt, för rutorna på lennart.cam och suddningen.
        # look_always() säger om modellen ska titta även när skärmläget inte är Igenkänning.
        self.on_look = on_look
        self.look_always = look_always
        self.detector = None
        self.error = ""
        self.streak = {"ekorre": 0, "nekad": 0}
        self.busy_until = 0.0         # under en pågående visning tittar vakten inte
        self.last_feed = -1e9
        self.fed_today = 0
        self.today = time.strftime("%Y-%m-%d")
        self.last_event = ""
        self.seconds_per_look = None
        self.looks = 0
        threading.Thread(target=self._run, name="vakt", daemon=True).start()

    @property
    def active(self) -> bool:
        return self.device.get("display_mode") == "auto"

    def feed(self, rgb) -> None:
        """Senaste kamerabilden. Vakten tar den när den hinner."""
        self.frame, self.frame_t = rgb, time.time()

    def info(self) -> str:
        if not self.active:
            if self.look_always() and self.seconds_per_look:
                return f"Bara rutor på lennart.cam (skärmläget är inte Igenkänning) · {self.seconds_per_look:.1f} s per bild"
            return "Igenkänningen är av"
        if self.error:
            return f"Igenkänningen fungerar inte: {self.error}"
        if self.detector is None:
            return "Igenkänningen startar"
        parts = ["Igenkänningen är på"]
        if self.seconds_per_look:
            parts.append(f"{self.seconds_per_look:.1f} s per bild")
        parts.append(f"nötter i dag {self.fed_today} av {self.device.get('guard_max_per_day', 20)}")
        if self.last_event:
            parts.append(f"senast: {self.last_event}")
        return " · ".join(parts)

    # ---------- beslut ----------

    def _granted(self, score: float) -> None:
        now = time.monotonic()
        today = time.strftime("%Y-%m-%d")
        if today != self.today:
            self.today, self.fed_today = today, 0
        cmds = self.device.get("guard_cmds") or {}
        open_s = self.device.get("guard_open_s", 15)
        clock = time.strftime("%H.%M")
        if now - self.last_feed < self.device.get("guard_cooldown_s", 60):
            # Lennart igen inom spärrtiden: han känns igen, men får ingen ny nöt.
            self.flash("granted", 5)
            self.busy_until = now + 5
            self.last_event = f"ekorre {score:.2f} kl. {clock}, ingen nöt (spärrtid)"
            return
        if self.fed_today >= self.device.get("guard_max_per_day", 20):
            self.flash("granted", 5)
            self.busy_until = now + 5
            self.last_event = f"ekorre {score:.2f} kl. {clock}, ingen nöt (dygnets nötter är slut)"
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
        print(f"Vakten: ekorre ({score:.2f}), ACCESS GRANTED, {what}", flush=True)

    def _denied(self, group: str, score: float) -> None:
        seconds = self.device.get("guard_denied_s", 15)
        self.flash("denied", seconds)
        self.busy_until = time.monotonic() + seconds
        self.last_event = f"{group} {score:.2f} kl. {time.strftime('%H.%M')}, nekad"
        print(f"Vakten: {group} ({score:.2f}), ACCESS DENIED", flush=True)

    # ---------- tråden ----------

    def _load(self) -> bool:
        if self.detector is not None:
            return True
        try:
            from detect import Detector
            # Två trådar: modellen får två av Pi:ns fyra kärnor, så att videokodningen (stream.py) hinner med.
            self.detector = Detector(threads=2)
            self.error = ""
            print("Vakten: modellen är laddad", flush=True)
            return True
        except Exception as e:
            self.error = f"{type(e).__name__}: {e}"[:150]
            print(f"Vakten: modellen kunde inte laddas: {self.error}", flush=True)
            return False

    def _run(self) -> None:
        while True:
            started = time.monotonic()
            frame, frame_t = self.frame, self.frame_t
            deciding = self.active and started >= self.busy_until
            if frame is None or not (deciding or self.look_always()):
                self.streak = {"ekorre": 0, "nekad": 0}
                time.sleep(0.3)
                continue
            if not self._load():
                time.sleep(30)    # försök igen om en stund
                continue
            # Med ett område runt skålen tittar modellen där i högre upplösning, men var tredje titt
            # gäller hela bilden, så att människor hittas överallt (suddningen) och översikten ser allt.
            from detect import roi_of
            roi = roi_of(self.device)
            self.looks += 1
            use_roi = roi if roi is not None and self.looks % 3 else None
            try:
                found = self.detector.detect(frame, roi=use_roi)
            except Exception as e:
                self.error = f"{type(e).__name__}: {e}"[:150]
                time.sleep(5)
                continue
            self.error = ""
            self.seconds_per_look = time.monotonic() - started
            if self.on_look:
                try:
                    self.on_look(found, frame_t, frame.shape[1], frame.shape[0], use_roi)
                except Exception as e:
                    print(f"Vakten: rutorna kunde inte skickas vidare: {type(e).__name__}: {e}", flush=True)
            if not deciding:
                # Bara rutor: under en pågående visning, eller när skärmläget inte är Igenkänning.
                self.streak = {"ekorre": 0, "nekad": 0}
                time.sleep(max(0.0, INTERVAL_S - (time.monotonic() - started)))
                continue
            from detect import judge
            j = judge(found, self.device)       # metoden väljs i adminvyn (recog_method)
            squirrel, squirrel_ok = j["squirrel"], j["squirrel_ok"]
            other_group, other, other_ok = j["other_group"], j["other"], j["other_ok"]
            self.streak["ekorre"] = self.streak["ekorre"] + 1 if squirrel_ok else 0
            self.streak["nekad"] = self.streak["nekad"] + 1 if other_ok and not squirrel_ok else 0
            if self.streak["ekorre"] >= CONFIRM:
                self.streak = {"ekorre": 0, "nekad": 0}
                self._granted(squirrel)
            elif self.streak["nekad"] >= CONFIRM:
                self.streak = {"ekorre": 0, "nekad": 0}
                self._denied(other_group, other)
            spare = INTERVAL_S - (time.monotonic() - started)
            if spare > 0:
                time.sleep(spare)
