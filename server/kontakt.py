"""Kontaktformuläret längst ner på Om Lennart (2026-12-31, Marcus beslut).

Meddelandena sparas i DATA_DIR/kontakt.json och visas bara i adminvyn (Kontrollrum → Meddelanden). Inget mejl
skickas, så ingen e-postnyckel och ingen e-postadress behövs i koden eller i Coolify.

Det som sparas är bara det besökaren själv skriver: namn (valfritt), hur Marcus kan svara (valfritt), meddelandet,
språket och klockslaget. IP-adressen sparas inte. Den används bara i minnet för att begränsa hur många
meddelanden samma adress kan skicka, och glöms när servern startar om.

Skydd mot skräp:
- ett osynligt fält (webbplats) som människor inte fyller i men många robotar gör;
- formuläret måste ha varit öppet i minst några sekunder;
- högst PER_IP meddelanden per adress och PER_IP_S sekunder, och högst PER_DAY meddelanden per dygn totalt;
- högst MAX_KEPT meddelanden sparas. Därefter tas inte fler emot förrän admin raderat några.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
import time
from pathlib import Path

MAX_NAME, MAX_REPLY, MAX_TEXT = 80, 160, 3000
MIN_TEXT = 3
MIN_OPEN_MS = 3000          # snabbare än så fyller ingen människa i formuläret
PER_IP, PER_IP_S = 3, 600   # tre meddelanden per tio minuter från samma adress
PER_DAY = 100               # skyddar disken om någon försöker fylla den
MAX_KEPT = 1000

TEXTS = {
    "sv": {"empty": "Skriv ett meddelande först.", "long": "Meddelandet är för långt.",
           "slow": "Vänta en stund och försök igen.", "full": "Det går inte att skicka meddelanden just nu. Försök igen senare."},
    "en": {"empty": "Please write a message first.", "long": "The message is too long.",
           "slow": "Please wait a moment and try again.", "full": "Messages can't be sent right now. Please try again later."},
}


def _clean(value, limit: int) -> str:
    """Text från formuläret: bara strängar, utan styrtecken (radbrytningar och tabbar får vara kvar), avkortad."""
    if not isinstance(value, str):
        return ""
    value = "".join(c for c in value if c in "\n\t" or (ord(c) >= 32 and ord(c) != 127))
    return value.strip()[:limit]


class ContactStore:
    def __init__(self, data_dir: str) -> None:
        self.path = Path(data_dir) / "kontakt.json"
        self.lock = threading.Lock()
        self.recent: dict[str, list[float]] = {}   # IP → klockslag för senaste meddelandena, bara i minnet
        self.messages: list[dict] = []
        try:
            data = json.loads(self.path.read_text())
            if isinstance(data, list):
                self.messages = [m for m in data if isinstance(m, dict) and "id" in m]
        except (OSError, ValueError):
            pass

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.messages, ensure_ascii=False))
        os.replace(tmp, self.path)

    def add(self, raw: dict, ip: str, lang: str) -> tuple[int, str]:
        """Ett meddelande från formuläret. Svarar (HTTP-kod, felmeddelande). Robotar får 200 utan att något sparas,
        så att de inte lär sig vad som stoppade dem."""
        lang = lang if lang in TEXTS else "sv"
        t = TEXTS[lang]
        if _clean(raw.get("webbplats"), 200):
            return 200, ""                               # det osynliga fältet var ifyllt: en robot
        opened = raw.get("ms")
        if not isinstance(opened, (int, float)) or isinstance(opened, bool) or opened < MIN_OPEN_MS:
            return 200, ""                               # för snabbt för en människa
        text = raw.get("text") if isinstance(raw.get("text"), str) else ""
        if len(text) > MAX_TEXT:
            return 400, t["long"]
        text = _clean(text, MAX_TEXT)
        if len(text) < MIN_TEXT:
            return 400, t["empty"]
        now = time.time()
        with self.lock:
            hits = [s for s in self.recent.get(ip, []) if now - s < PER_IP_S]
            if len(hits) >= PER_IP:
                self.recent[ip] = hits
                return 429, t["slow"]
            today = sum(1 for m in self.messages if now - m["t"] < 86400)
            if today >= PER_DAY or len(self.messages) >= MAX_KEPT:
                return 503, t["full"]
            self.recent = {k: v for k, v in self.recent.items() if v and now - v[-1] < PER_IP_S}
            self.recent[ip] = hits + [now]
            self.messages.append({"id": secrets.token_hex(8), "t": round(now, 1), "lang": lang,
                                  "name": _clean(raw.get("name"), MAX_NAME),
                                  "reply": _clean(raw.get("reply"), MAX_REPLY), "text": text, "read": False})
            self._save()
        print(f"Kontakt: nytt meddelande ({len(text)} tecken)", flush=True)
        return 200, ""

    def listing(self) -> dict:
        with self.lock:
            items = sorted(self.messages, key=lambda m: m["t"], reverse=True)
            return {"messages": [dict(m) for m in items], "unread": sum(1 for m in items if not m.get("read"))}

    def set_read(self, mid: str, read: bool) -> bool:
        with self.lock:
            for m in self.messages:
                if m["id"] == mid:
                    m["read"] = bool(read)
                    self._save()
                    return True
        return False

    def delete(self, mid: str) -> bool:
        """Radera ett meddelande för gott (till exempel när det är besvarat, eller om avsändaren ber om det)."""
        with self.lock:
            kept = [m for m in self.messages if m["id"] != mid]
            if len(kept) == len(self.messages):
                return False
            self.messages = kept
            self._save()
        return True
