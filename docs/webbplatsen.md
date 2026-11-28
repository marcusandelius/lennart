# Webbplatsen lennart.cam

Byggd 2026-11-28 efter konceptförslaget **A · Kontrollrummet** (Marcus val bland tre förslag). Sajten är säkerhetscentralen från trailern: samma färger, samma typsnitt (Liberation Mono Bold) och samma ACCESS GRANTED och ACCESS DENIED som stationens skärm. Svenska är huvudspråket, och den engelska versionen ligger under `/en`.

## Sidorna

| Svenska | Engelska | Innehåll |
|---|---|---|
| `/` | `/en` | **Live.** Kameran som övervakningsmonitor med AI-rutor, klocka och REC. Bredvid visas stämpeln, som ser ut som stationens skärm: VÄNTAR PÅ BESÖKARE… eller ACCESS GRANTED/DENIED med glitch. Där finns också morgonens briefing, nötter i dag, nekade i dag, hotnivå, dagens incidentlogg och tittarsiffror. Inloggad admin ser dessutom **Testa stationen**. |
| `/logg` | `/en/log` | **Loggen.** Alla besök, filtrerbara på insläppta och nekade, grupperade per dag. |
| `/logg/<id>` | `/en/log/<id>` | **Rapporten** för ett besök: bilden med rutan och stämpeln, fakta, rapporttext och knappar för att dela och spara delningskortet. Inloggad admin kan ta bort händelsen. |
| `/efterlysta` | `/en/wanted` | **Efterlysta.** Lennart som behörig, och en efterlysningsaffisch per art som nekats. |
| `/dossier` | `/en/dossier` | **Dossiern.** Huvudpersonen, hur stationen fungerar, hårdvara, programvara, "Byggt med AI", teknisk status (det som förut var statussidan), integritet och länk till demon. |

`/status` leder till `/dossier#station`. `/demo`, `/admin` och `/admin/klipp` är oförändrade utom länken till startsidan.

Navigering: en flikrad längst ner på mobilen (vid tummen) och samma flikar överst på datorn. Språkknappen (EN/SV) uppe till höger leder till samma sida på det andra språket.

## Var koden finns

| Fil | Vad |
|---|---|
| `server/webbplats.py` | Adresserna, **alla texter på svenska och engelska** (`STRINGS`) och mallmotorn. Ändra en text här. |
| `server/site/*.html` | Mallarna: `layout.html` (ramen) och en fil per sida. |
| `server/static/lss.css` | Utseendet. |
| `server/static/lss.js` | Skripten för alla sidor (livebilden, stämpeln, loggen, delning med mera). |
| `server/static/detbox.js` | Rutorna runt det igenkänningen ser. Används även av adminvyn. |
| `server/events.py` | Loggen: lagring, numrering, rapporttexter, briefing och hotnivå. |
| `server/species.py` | Djurens namn på svenska och engelska och deras (skämtsamma) hotnivå. |
| `pi/events.py` | Stationen skickar varje beslut med bild och delningskort. |

## Rutorna

Rutorna har samma stil överallt: en tunn ram och en ifylld etikett i Liberation Mono Bold.

- Ekorre: grön, `LENNART · EKORRE 98 %`. Ekorren heter alltid Lennart.
- Andra djur: röd, `OKÄND · SKATA 91 %`.
- Människa: blå, `MÄNNISKA 88 %`. Syns bara i adminvyn, aldrig publikt.
- Under 50 % är modellen osäker, och då är ramen streckad.

## Loggen

1. Vakten på stationen bestämmer sig (se [igenkanning.md](igenkanning.md)).
2. `pi/events.py` skickar händelsen till `POST /api/device/event` med enhetsnyckeln. Med i anropet finns djur, säkerhet, ruta, nöt eller skäl till ingen nöt, bilden (960 punkter bred) och ett delningskort (1200 × 630) med rutan och stämpeln inritade.
3. Servern sparar allt i `DATA_DIR/events` (`/data/events` i Coolify, på samma volym som inställningarna). Nekade besök får ett ärendenummer och insläppta ett besöksnummer. De 5 000 senaste händelserna sparas, och äldre tas bort med sina bilder.

Samma djur som nekas om och om igen blir en händelse högst varannan minut. Varje utmatad nöt blir alltid en egen händelse.

**Människor:** syns en människa i bilden sparas händelsen utan bild, och rapporten visar BILDEN SPÄRRAD. Bilden suddas dessutom alltid där en människa nyss har synts, även om inställningen Sudda människor är av. Modellen kan missa en människa, så admin kan ta bort en händelse och dess bilder från rapportsidan. Bilder som redan har hämtats kan ligga kvar en stund i besökarnas cache. **[Juridik/GDPR: behöver granskas av Marcus]**

## API

| Adress | Svar | Cache |
|---|---|---|
| `GET /api/today` | Dagens läge: senaste händelsen, de fem senaste i dag, nötter, nekade, hotnivå, briefing (sv och en), totalsiffror | 3 s |
| `GET /api/events?kind=&before=&limit=` | Loggen, nyast först, och om det finns fler | 10 s |
| `GET /api/wanted` | Nekade arter med antal försök och senaste bild | 30 s |
| `GET /media/e/<id>.jpg` och `<id>-card.jpg` | Bilden och delningskortet | 1 dygn |

Sidorna är statiska mallar med korta JSON-svar, så att en rusning av besökare mest träffar cachen. `/api/today` räknas om högst en gång varannan sekund oavsett antal besökare. Livevideon är samma HLS-ström som förut.

## Trailern

Dossiern har ett avsnitt för trailern som visas när länken finns. Lägg in den i `TRAILER_URL` i `server/webbplats.py` [länken saknas än].

## Adminvyn (kontrollrummet)

Omgjord 2026-11-28 i samma stil som webbplatsen (`server/static/admin.css`). Flikarna är sorterade efter vad man gör, inte efter stationens delar. På mobilen ligger de längst ner, på datorn under sidhuvudet.

| Flik | Innehåll |
|---|---|
| **Kontrollrum** | Problemrad som bara syns när något behöver göras (ström, värme, kamera, video, runner, wifi, luckan, servern). Kameran med AI-rutor och vad igenkänningen ser. Ge nöt, Stäng luckan, ACCESS GRANTED och ACCESS DENIED. Läget (Igenkänning, demo, fast bild). Dagens siffror och senaste besöken från loggen. |
| **Igenkänning** | Vaktens status och regler, modell och metod, lucka och spärrar, sudda människor, och länk till klipptestet. |
| **Klipp** | Klippbiblioteket (`/admin/klipp`) med testet av igenkänning. |
| **Video** | Videoström och kvalitet, livebild för besökarna (de enskilda bilderna hopfällda), kamerans rotation, inspelning vid rörelse. |
| **Mekanik** | Nötdosering, luckan och servokortet med guider och testbänk. |
| **System** | Stationens fakta och delar, wifi, skärmens kontrast, glitch och felsökning. |

Gamla adresser som `/admin#luckan` och `/admin#wifi` leder till rätt flik. Panelerna heter `p-<flik>`, så att `#flik` i adressen inte får sidan att hoppa.

**Vägen dit från webbplatsen:** ett nedtonat lås i sidfoten leder till `/admin`. Den som är inloggad ser dessutom en ADMIN-knapp i sidhuvudet.
