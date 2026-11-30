# Del 7: filmlista

Fyra klipp vid huset ersätter platshållarna i slutet av filmen (3:04–3:44). Rösten och musiken ligger redan på plats, så klippen anpassas efter dem, inte tvärtom. Filma gärna mycket längre än vad som syns. Jag väljer ut biten där det händer.

## Klippen

| Klipp | Syns i filmen | Vad som ska hända | Filma minst | Rösten säger |
|---|---|---|---|---|
| 7.1 Fågeln | 7,4 s | En fågel kommer fram till huset. Skärmen slår om till ACCESS DENIED. Luckan förblir stängd. | 5 s före och 5 s efter att skärmen slår om | "Och så kom första riktiga besökaren. Men då, fel art." ("fel art" när ACCESS DENIED syns) |
| 7.2 Lennart | 7,0 s | Lennart kommer fram. Skärmen slår om till ACCESS GRANTED. Nöten kommer ut, han tar den. | 3 s före och 5 s efter att skärmen slår om | "Och så Lennart. En behörig besökare, som ska belönas med en hasselnöt." ("behörig" när ACCESS GRANTED syns, ca 2,4 s in) |
| 7.3 Lennart äter | 11,5 s | Närbild när han äter. Gärna en fågel som landar på taket mot slutet. | 15 s | "Så ja, då var cirkeln sluten …" |
| 7.5 Nästa besökare | 2,0 s | En fågel på taket, skärmen visar VERIFIERAR… | 4 s | Ingen röst. Filmen klipps till svart. |

Varje replik ligger hel, som den lästes in (rättat 30/11). 7.2 är sedan 30/11 Lennarts riktiga besök, så nu fattas bara 7.1 och 7.5. 7.4 är sedan 30/11 tre besök från lennart.cam (besoksvagg.py), och den nuvarande 7.5 hette tidigare 7.4.

## Så blir det bäst

- **Liggande format (16:9).** Allt i filmen är liggande. Stående klipp kan bara användas beskurna.
- **Stativ eller något stadigt** för 7.1, 7.2 och 7.5, gärna med samma bildutsnitt i alla tre. Huset i mitten, skärmen läsbar.
- **1080p eller 4K, 25 eller 30 bilder/s.** Med 60 bilder/s kan nötens fall visas i slowmotion.
- **Lås skärpa och exponering** på huset (håll fingret på skärmen i kameraappen). Annars pumpar ljuset när fågeln eller Lennart kommer in i bild.
- **Lågt, varmt dagsljus** om det går. Undvik motljus rakt mot skärmen, då syns inte texten.
- **Inga personer i bild.** Annars behövs deras samtycke och en rad i KALLOR.md.
- **Ljudet på platsen** (servot, knaprandet) kan vara med. Säg till om du vill ha det i mixen, annars hörs bara musik och röst som nu.

## Skicka

Skicka klippen och skriv för varje klipp när skärmen slår om (t.ex. "fågeln: 0:12"). Då går det snabbt:

```
python3 film/verktyg/del7.py <mapp> 7.1=fagel.mp4@12.3 7.2=lennart.mp4@40.2 7.3=nara.mp4@3 7.5=tak.mp4@1
```

Sedan byggs ljudet och filmen om med `ljudmix.mjs` och `arbetskopia.mjs --hel` som vanligt.
