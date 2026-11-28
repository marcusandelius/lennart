# Skärmfickan (ersätter 19_skarmklamma.stl)

Ritad i en annan dialog 2026-11-25, skriptet ligger på grenen `claude/serene-ride-2s73q0` som `model/skarmficka.py`
(måtten på kortet och motiveringen i `docs/hardvara.md` avsnitt 3.6 och `docs/beslut/beslutslogg.md` på samma gren).
Filerna här är skapade med det skriptet mot husmodellen i förhandsgranskningen.

## Version 9.24 (2026-11-28), kraftigare
Första utskriften av 9.23 gick sönder: flikarna satt bara på smala skenor (3,4 × 5,3 mm) bakom klackarna.
Nu sitter varje flik i ett stort block bakom klacken (y 18,4–28,6, ut till x ±40, hela höjden) som också styr
hylsorna och bär regelns spår, och en tvärbalk (cirka 9 × 7 mm) under nedre hylsraden binder ihop sidorna.
Blocken går fria från klackarna, kamerafästets klackar och magasinet. Justeringen nedan gäller oförändrat.

## Version 9.23 (2026-11-28), justerbar
`skarmficka_v4.py` (kör: `python3 skarmficka_v4.py <parts_from_html.json> <utmapp>`, `lib.py` bredvid).
Efter provmontering satt skärmen inte centrerad. Utgångsläget är kortet **3 mm åt höger** (sett utifrån) och
**5 mm lägre** än från början, och det går att justera:
* **Sidled ±2 mm:** flikarnas hål är avlånga. Lossa M3-skruvarna, skjut fickan, dra åt.
* **Höjd 3–7 mm under det ursprungliga:** brickorna `19c_skarmficka_brickor.stl` (4 × 1 mm, 2 × 2 mm) läggs på
  klackarna under flikarna. Utgångsläge 2 mm per sida; 0 mm sänker skärmen 2 mm till, 4 mm höjer den 2 mm.
  Lika tjockt på båda sidor. Skruv M3 × 12 (räcker för 4 mm brickor).
* **Inpressning:** `19b_skarmficka_regel.stl` trycker 2,5 mm mer än första versionen; `_plus1` och `_plus2`
  trycker 1 respektive 2 mm till. Skumtejp på tryckytan går också.
* Båda skenorna går bakom och ovanför klackarna, så fickan tar inte i dem i något läge. Kortet styrs i sidled av
  hylsorna mot skenorna bakom klackarna (0,9 mm spel).
* **Montering:** sänk ner fickan i mitt- eller vänsterläget (i högerläget tar vänster skena i kamerafästets
  klackar på vägen ner), lägg brickorna under flikarna och skjut sedan fickan på plats.
* Kontroller: inga krockar med huset eller doseringen i någon kombination av ytterlägena (±2 mm, 0–4 mm brickor).
  Kortmodellen är ungefärlig (tjockleken osäker), därför överlappar regeln den i modellen.
* Utskrift: fickan stående med stöd under flikarna, regeln som den ligger, brickorna platt, utan stöd.

## Kontroll mot doseringen (`../plockskiva/sim/fickchk.py`)
* Inget överlapp mellan fickan, regeln eller kortet och doseringsdelarna. Minsta avstånd: skivkåpan 2,7 mm, stativet
  4,0 mm, förrådet 6,0 mm (fickan) och 7,8 mm (kortets hylsor).
* Fickan, regeln och kortet går fritt ned förbi doseringen. Kamerasläden måste sättas efter fickan.
* Förrådet går fritt upp och ned med fickan, regeln och kortet på plats.
* Raka Dupont-kontakter i hylsorna (ungefär 14 mm) krockar med förrådets framvägg (överlapp 728 mm3).
  Hylsornas topp ligger vid y 21,7 och förrådets framvägg vid y 29,5.
