# Skärmfickan (ersätter 19_skarmklamma.stl)

Ritad i en annan dialog 2026-11-25, skriptet ligger på grenen `claude/serene-ride-2s73q0` som `model/skarmficka.py`
(måtten på kortet och motiveringen i `docs/hardvara.md` avsnitt 3.6 och `docs/beslut/beslutslogg.md` på samma gren).
Filerna här är skapade med det skriptet mot husmodellen i förhandsgranskningen.

## Version 9.23c (2026-11-28), skrivs ut liggande
Flikarna går ut till baksidan (y 23,5), så att fickan kan skrivas ut liggande på baksidan utan stöd
(20 mm hög i stället för 42). `19_skarmficka.stl` ligger redan så. Allt annat som 9.23b.

## Version 9.23b (2026-11-28), höger flik förstärkt
Den första utskriften av 9.23 gick sönder: höger flik och skenans övre del hängde ihop med resten bara genom en
1,2 mm tunn vägg (14 mm²), eftersom regelns spår åt upp höger skena där fram- och bakdelen möts (granskat med
Fable, uppmätt i STL:en). Ändring, inget annat: en förstärkning utanför spåret (x 31,5–36,2, y 14,5–23,5 ovanför
fliken och y 18,2–23,5 ner till botten bakom klacken), halsen blir 56 mm². Dessutom plats för M3-skallen (Ø5,5)
ovanpå båda flikarna i alla sidlägen (skenorna tog i skallen). Allt annat som 9.23.

## Version 9.23 (2026-11-28), justerbar
`skarmficka_v3c.py` (kör: `python3 skarmficka_v3c.py <parts_from_html.json> <utmapp>`, `lib.py` bredvid).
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
* Utskrift (9.23c): fickan liggande på baksidan utan stöd, regeln som den ligger, brickorna platt.

## Kontroll mot doseringen (`../plockskiva/sim/fickchk.py`)
* Inget överlapp mellan fickan, regeln eller kortet och doseringsdelarna. Minsta avstånd: skivkåpan 2,7 mm, stativet
  4,0 mm, förrådet 6,0 mm (fickan) och 7,8 mm (kortets hylsor).
* Fickan, regeln och kortet går fritt ned förbi doseringen. Kamerasläden måste sättas efter fickan.
* Förrådet går fritt upp och ned med fickan, regeln och kortet på plats.
* Raka Dupont-kontakter i hylsorna (ungefär 14 mm) krockar med förrådets framvägg (överlapp 728 mm3).
  Hylsornas topp ligger vid y 21,7 och förrådets framvägg vid y 29,5.
