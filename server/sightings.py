"""Vad igenkänningen ser: rutorna från stationen, för startsidan och adminvyn.

Stationen skickar en titt ungefär en gång i sekunden (pi/sightings.py): tiden när bilden
togs, bildens storlek och modellens fynd med rutor. Servern sparar den senaste halvminuten.

- Startsidan får bara djur, över en viss säkerhet, med svenska namn. Människor visas aldrig
  som rutor där (de suddas i bilden om inställningen är på).
- Adminvyn får allt modellen hittar, även människor och osäkra fynd.

Rutorna anges som andelar av bilden (0–1), så att sidan kan rita dem i vilken storlek som helst.
"""

import threading
import time
from collections import deque

import species

KEEP_S = 30
PUBLIC_MIN = 0.25         # alla djur som modellen hittar (Marcus 2026-11-29). Under 50 % ritas rutan streckad.
PUBLIC_GROUPS = ("ekorre", "fågel", "annat djur")

# Svenska namn för klasser som är troliga vid matstationen. Andra får gruppens namn.
SWEDISH = {
    "Squirrel": "Ekorre", "Magpie": "Skata", "Bird": "Fågel", "Sparrow": "Sparv", "Raven": "Korp",
    "Woodpecker": "Hackspett", "Owl": "Uggla", "Blue jay": "Blåskrika", "Duck": "And", "Goose": "Gås",
    "Eagle": "Örn", "Falcon": "Falk", "Swan": "Svan", "Chicken": "Höna", "Turkey": "Kalkon",
    "Cat": "Katt", "Dog": "Hund", "Hedgehog": "Igelkott", "Mouse": "Mus", "Hamster": "Hamster",
    "Raccoon": "Tvättbjörn", "Fox": "Räv", "Rabbit": "Kanin", "Deer": "Rådjur", "Horse": "Häst",
    "Bat (Animal)": "Fladdermus", "Frog": "Groda", "Lizard": "Ödla", "Snake": "Orm",
    "Insect": "Insekt", "Butterfly": "Fjäril", "Moths and butterflies": "Fjäril", "Bee": "Bi",
    "Spider": "Spindel", "Animal": "Djur", "Mammal": "Däggdjur",
}
GROUP_NAMES = {"ekorre": "Ekorre", "fågel": "Fågel", "annat djur": "Djur", "människa": "Människa"}


def swedish(name: str, group: str | None) -> str:
    if name in SWEDISH:
        return SWEDISH[name]
    return GROUP_NAMES.get(group or "", name)


def _clean(raw: dict) -> dict | None:
    """En titt från stationen, bara kända fält och rimliga värden."""
    t, w, h, items = raw.get("t"), raw.get("w"), raw.get("h"), raw.get("items")
    if not isinstance(t, (int, float)) or isinstance(t, bool) or abs(t - time.time()) > 3600:
        return None
    if not (isinstance(w, int) and isinstance(h, int) and 0 < w <= 4000 and 0 < h <= 4000):
        return None
    if not isinstance(items, list):
        return None
    out = []
    for d in items[:20]:
        if not isinstance(d, dict):
            continue
        name, group, score, box = d.get("class"), d.get("group"), d.get("score"), d.get("box")
        if not isinstance(name, str) or len(name) > 60 or not isinstance(score, (int, float)) or not 0 <= score <= 1:
            continue
        if group is not None and group not in GROUP_NAMES:
            group = None
        if not (isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box)):
            continue
        x1, y1, x2, y2 = (min(1.0, max(0.0, v)) for v in (box[0] / w, box[1] / h, box[2] / w, box[3] / h))
        if x2 <= x1 or y2 <= y1:
            continue
        item = {"class": name, "label": swedish(name, group), "group": group, "score": round(float(score), 3),
                "box": [round(x1, 4), round(y1, 4), round(x2, 4), round(y2, 4)]}
        sq = d.get("squirrel")
        if isinstance(sq, (int, float)) and not isinstance(sq, bool) and 0 <= sq <= 1:
            item["squirrel"] = round(float(sq), 3)   # ekorrens poäng i rutan, även när en annan klass vann
        out.append(item)
    look = {"t": round(float(t), 3), "items": out}
    motion = raw.get("motion")
    if isinstance(motion, int) and not isinstance(motion, bool) and 0 <= motion <= 1000:
        look["motion"] = motion          # stationens rörelse i promille, bara för adminvyn
    return look


class SightingStore:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.looks: deque = deque()

    def add(self, raw: dict) -> bool:
        look = _clean(raw) if isinstance(raw, dict) else None
        if look is None:
            return False
        with self.lock:
            self.looks.append(look)
            cutoff = time.time() - KEEP_S
            while self.looks and self.looks[0]["t"] < cutoff:
                self.looks.popleft()
        return True

    def recent(self, since: float, public: bool, moving_min: int = 10) -> list[dict]:
        with self.lock:
            looks = [lk for lk in self.looks if lk["t"] > since]
        if not public:
            return looks
        # m: bara om något rör sig i bilden (stationens rörelse över gränsen moving_min promille), inte hur mycket.
        # Startsidan rullar highlights på skärmen på huset när det är stilla (2026-12-01).
        return [{"t": lk["t"], "m": int(lk.get("motion", 0) >= moving_min),
                 "items": [{"label": d["label"], "en": species.names(d["class"], d["group"])["en"],
                            "group": d["group"], "score": d["score"], "box": d["box"]}
                           for d in lk["items"]
                           if d["group"] in PUBLIC_GROUPS and d["score"] >= PUBLIC_MIN]}
                for lk in looks]
