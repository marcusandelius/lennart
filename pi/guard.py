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
    def __init__(self, servo, device: dict, flash) -> None:
        self.servo = servo
        self.device = device          # inställningarna från adminvyn
        self.flash = flash            # flash(skärmbild, sekunder): visa en ACCESS-bild en stund
        self.frame = None
        self.detector = None
        self.error = ""
        self.streak = {"ekorre": 0, "nekad": 0}
        self.busy_until = 0.0         # under en pågående visning tittar vakten inte
        self.last_feed = -1e9
        self.fed_today = 0
        self.today = time.strftime("%Y-%m-%d")
        self.last_event = ""
        self.seconds_per_look = None
        threading.Thread(target=self._run, name="vakt", daemon=True).start()

    @property
    def active(self) -> bool:
        return self.device.get("display_mode") == "auto"

    def feed(self, rgb) -> None:
        """Senaste kamerabilden. Vakten tar den när den hinner."""
        self.frame = rgb

    def info(self) -> str:
        if not self.active:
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
            if not self.active or started < self.busy_until or self.frame is None:
                self.streak = {"ekorre": 0, "nekad": 0}
                time.sleep(0.3)
                continue
            if not self._load():
                time.sleep(30)    # försök igen om en stund
                continue
            try:
                found = self.detector.detect(self.frame)
            except Exception as e:
                self.error = f"{type(e).__name__}: {e}"[:150]
                time.sleep(5)
                continue
            self.error = ""
            self.seconds_per_look = time.monotonic() - started
            best: dict[str, float] = {}
            for d in found:
                if d["group"]:
                    best[d["group"]] = max(best.get(d["group"], 0.0), d["score"])
            squirrel = best.get("ekorre", 0.0)
            other_group = max(("fågel", "annat djur"), key=lambda g: best.get(g, 0.0))
            other = best.get(other_group, 0.0)
            person = best.get("människa", 0.0) >= PERSON_THRESHOLD
            squirrel_ok = squirrel >= self.device.get("guard_squirrel_pct", 50) / 100   # även med en människa i bild
            other_ok = not person and other >= self.device.get("guard_other_pct", 45) / 100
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
