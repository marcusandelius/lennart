# Webbplatsen lennart.cam

Byggd 2026-11-28 efter konceptförslaget **A · Kontrollrummet** (Marcus val bland tre förslag). Sajten är säkerhetscentralen från trailern: samma färger, samma typsnitt (Liberation Mono Bold) och samma ACCESS GRANTED och ACCESS DENIED som stationens skärm. Svenska är huvudspråket, och den engelska versionen ligger under `/en`.

## Sidorna

| Svenska | Engelska | Innehåll |
|---|---|---|
| `/` | `/en` | **Live.** Kameran som övervakningsmonitor med AI-rutor, klocka och REC. Bredvid visas **skärmen på huset**, en kopia av stationens skärm med dess svarta kant: VÄNTAR PÅ BESÖKARE…, ACCESS GRANTED eller ACCESS DENIED, med samma typsnitt, storlek och placering som stationen ritar (`access_screen` i `pi/main.py`). Glitchen kommer vid varje byte av läge och dessutom ibland av sig själv (var 6:e–20:e sekund) medan skärmen väntar. Där finns också briefingen, nötter i dag, nekade i dag, hotnivå, dagens incidentlogg och tittarsiffror (besökare nu, unika besökare och flest samtidigt; hur de räknas står i `server/stats.py`). Unika besökare räknas sedan 2026-12-01 när någon sida på lennart.cam öppnas (`POST /api/hello` från sidans JavaScript), inte bara när livebilden startar. Sökrobotar, förhandsvisningar och automatiska webbläsare räknas inte. Besökare nu räknar alla som har startsidan öppen, även när stationen vilar, inte bara de som ser strömmen (sedan 2026-11-30). Inloggad admin ser **Testa stationen**, med **Simulera besök av Lennart** (kommandot `simulate_visit`: ACCESS GRANTED, luckan upp, en nöt, luckan stängs efter `guard_open_s`). |
| `/logg` | `/en/log` | **Loggen.** Alla besök som kort i ett rutnät (fyra i bredd på datorn, två på mobilen): bilden med AI-rutan, stämpeln INSLÄPPT eller NEKAD, klockslag och ▶ med kamerorna när det finns klipp. Grupperade per dag med en summering (besök, nötter, nekade), och filtrerbara på insläppta och nekade (sedan 2026-11-30). |
| `/logg/<id>` | `/en/log/<id>` | **Rapporten** för ett besök, med pilarna **Äldre** och **Nyare** (och piltangenterna ← →) till närmaste händelse i loggen: bilden med rutan och stämpeln, **klippet** (se Händelsevideo), fakta, rapporttext och knappar för att dela och spara delningskortet. Inloggad admin kan ta bort händelsen. |
| `/efterlysta` | `/en/wanted` | **Efterlysta.** Lennart som behörig, antalet nekade per art ("13 Fågel · 1 Skata") och en efterlysningsaffisch **per nekat besök**, senaste först (sedan 2026-12-14, förut en affisch per art). Affischen visar art, ärendenummer, när besöket sågs och hotnivå, och leder till besökets sida. Bilden är närbilden (`<id>-face.jpg`) om den finns, annars besökets bild, inzoomad som beskrivs nedan. Sedan 2026-12-16 är närbilden för de 18 nekade besöken hittills handplockad ur klippen, från den kamera där djuret syns bäst (`server/affischer.py`): båda kamerornas klipp gicks igenom med två bilder i sekunden, modellen letade djuret, och de bästa bilderna (stort, skarpt, hela djuret) valdes för hand. Förut visade flera affischer bara uteplatsen med en liten fågel, eller en vägg. Den gamla närbilden sparas som `<id>-face-fore.jpg`, och adressen får `p=` så att ingen cache visar den gamla. Nya nekade besök får närbilden som förut. Annars gäller: besökets bild inzoomad högst 2 gånger mot rutan där djuret hittades så att hela rutan syns. Kamera 2:s nekade besök har ingen riktig ruta och visas hela. På mobilen står affischerna två i bredd. Ärenden som lagts in i efterhand (`docs/kamera2.md`) ser ut som andra nekade besök. De 13 nekade besöken fram till 2026-12-14 som modellen kallade Fågel ändrades till skata, enligt Marcus. Sedan 2026-12-17 gäller det alla fåglar: Marcus beslutade "Kör på skata för alla fåglar", eftersom fåglarna vid stationen hittills varit skator och modellen oftast bara säger Fågel. Varje fågel blir skata när den kommer in, och de från före regeln ändrades (0018 och 0019). Modellens gissning sparas i `seen_as` och regeln i `set_by` (`_magpie` i `server/events.py`). En fågel som admin själv valt i rullistan för efterhand-ärenden ändras inte. Besök 0243 natten mot 2026-12-15 var en katt som kamera 2 tog för Lennart. Det är omgjort till nekat ärende 0016 (`server/omklassa.py`): bilden är kamera 2:s bild av katten, och kamera 2:s klipp slutar efter 6,0 s, precis innan skärmen i huset blir grön. Originalfilerna sparas på servern men visas inte. Besökets bilder och klipp har adresser med `?r=1` (`events.rev`), eftersom Cloudflare och webbläsarna annars fortsatte visa de gamla filerna i timmar. Katten kom igen 2026-12-16 kl. 09.30 (besök 0269), och det besöket är på samma sätt omgjort till ärende 0020 (två andra nekade besök hann komma emellan), med kamera 2:s klipp kortat till 6,2 s, precis innan luckan börjar öppnas. Kamera 2:s lätta kopia görs då om ur det kortade klippet, eftersom den har B-bilder och inte kan kortas exakt utan omkodning. Sedan 2026-12-16 kortas också kamera 1:s klipp i båda besöken, så att det slutar i samma ögonblick som kamera 2:s (6,0 och 6,5 s i stället för 22 s). Förut stod den lilla bilden still medan den stora spelade vidare. Kamera 1 visar uteplatsen och inte luckan, och har inga B-bilder, så den kortas utan omkodning. Adresserna fick `?r=2`. |
| `/om-lennart` | `/en/about` | **Om Lennart** (hette först Dossier). Huvudpersonen, **huset i 3D**, hur stationen fungerar, hårdvara, programvara, "Byggt med AI", teknisk status (det som förut var statussidan) och integritet. |

`/status` leder till `/om-lennart#station`, och `/dossier` och `/en/dossier` leder till Om Lennart. `/demo` finns kvar men länkas inte längre från sajten.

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
- Startsidan visar alla djur som modellen är minst 25 % säker på (Marcus 2026-11-29), aldrig människor. Kontrollrummet visar allt.

## Loggen

**Namn på besök** (sedan 2026-12-01): i adminrutan på ett besöks sida kan Marcus ge besöket ett namn, högst 80 tecken, till exempel "Lennart tar sats". Namnet visas under rubriken på rapporten, överst på kortet i loggen och i Highlights, i reprisen på startsidan och först i sidans titel och delningsrubrik. Tomt fält tar bort namnet. Sparas som `title` i händelsen (`server/events.py`, `POST /api/admin/events/<id>/title`).

Under Alla visas de fyra första Highlights som en egen rad överst i loggen, med länken Visa alla till fliken (sedan 2026-12-01).

**Highlights** (sedan 2026-11-30): en flik i loggen med klipp som Marcus väljer själv. På en händelses sida finns knappen *Lägg till i Highlights* i adminrutan (syns bara för inloggad admin). Fliken visas när minst ett klipp är valt, och klippen ligger med senaste besöket först (sedan 2026-12-10, förut i den ordning de valdes). Samma ordning gäller raden med fyra Highlights överst under Alla och reprisen på startsidan, som börjar med de utvalda klippen. Urvalet sparas som `featured` i händelsen (`server/events.py`) och hämtas med `/api/events?kind=featured`. Fliken räknar inte visningar.

1. Vakten på stationen bestämmer sig (se [igenkanning.md](igenkanning.md)).
2. `pi/events.py` skickar händelsen till `POST /api/device/event` med enhetsnyckeln. Med i anropet finns djur, säkerhet, ruta, nöt eller skäl till ingen nöt, bilden (960 punkter bred) och ett delningskort (1200 × 630) med rutan och stämpeln inritade.
3. Servern sparar allt i `DATA_DIR/events` (`/data/events` i Coolify, på samma volym som inställningarna). Nekade besök får ett ärendenummer och insläppta ett besöksnummer. De 5 000 senaste händelserna sparas, och äldre tas bort med sina bilder.

Samma djur som nekas om och om igen blir en händelse högst varannan minut. Varje utmatad nöt blir alltid en egen händelse.

**Människor:** syns en människa i bilden sparas händelsen utan bild, och rapporten visar BILDEN SPÄRRAD. Bilden suddas dessutom alltid där en människa nyss har synts, även om inställningen Sudda människor är av. Modellen kan missa en människa, så admin kan ta bort en händelse och dess bilder från rapportsidan. Bilder som redan har hämtats kan ligga kvar en stund i besökarnas cache. **[Juridik/GDPR: behöver granskas av Marcus]**

**Förhandsvisning vid hovring** (sedan 2026-12-16): på en dator med mus spelas klippet direkt i bilden när muspekaren vilar på ett kort, en bild i dagens remsa eller en rad i loggen, som på YouTube. Klippet hämtas först när musen stannat i 0,3 sekunder, spelas utan ljud från två sekunder före beslutet (korta klipp från början) och börjar om tills musen flyttas. Kamera 2 används när den avgjorde besöket, med den lätta kopian, annars kamera 1. Rutan och den lilla bilden från kamera 2 göms medan klippet spelar, och en grön linje längst ner visar var i klippet det är. Inte på mobilen, inte med Minska rörelse och inte med Spara data (`hoverPreview` i `server/static/lss.js`).

**Dölja ett besök** (sedan 2026-12-16): i adminrutan på ett besöks sida finns knappen *Dölj för besökare*. Ett dolt besök finns kvar med nummer, bilder och klipp, men syns inte för besökare: inte i loggen, Highlights, Efterlysta, reprisen eller som senaste besöket, och dess sida ger 404. Pilarna Äldre och Nyare hoppar över det. Admin ser det nedtonat med märket DOLT och en rad överst på sidan. Räknarna (nötter, nekade i dag och totalt) räknar det fortfarande, eftersom det hände. Bilderna och klippen går att nå för den som redan har adressen. Sparas som `hidden` i händelsen (`POST /api/admin/events/<id>/hidden`). Svar som skiljer sig mellan admin och besökare sparas aldrig i någon cache: loggen för admin hämtas från en egen adress (`/api/events?admin=1`, `private, no-store`), och ett dolt besöks sida och `/api/event/<id>` skickas med `private, no-store`.

**Visa sidan som besökare** (sedan 2026-12-16): ADMIN-knappen uppe till höger öppnar en meny med Kontrollrummet, *Visa sidan som admin* och *Visa sidan som besökare*. Som besökare göms allt som bara admin ser på de publika sidorna (dolda besök, adminrutan, Fel beslut, nedladdning av klipp, versionen i sidfoten), och knappen heter SOM BESÖKARE. Valet sparas i kakan `lss_vy` i 30 dagar, och servern läser den också (`_admin_view` i `server/app.py`). Inloggningen och kontrollrummet påverkas inte.

## API

| Adress | Svar | Cache |
|---|---|---|
| `GET /api/today` | Dagens läge: senaste händelsen, de fem senaste i dag, nötter, nekade, hotnivå, briefing (sv och en), totalsiffror | 3 s |
| `GET /api/events?kind=&before=&limit=` | Loggen, nyast först, och om det finns fler | 10 s |
| `GET /api/events?admin=1&…` | Samma, med dolda besök. Bara admin som ser sidan som admin | sparas inte |
| `GET /api/wanted` | Nekade arter med antal försök och senaste bild | 30 s |
| `GET /media/e/<id>.jpg` och `<id>-card.jpg` | Bilden och delningskortet | 1 dygn |
| `GET /media/e/<id>-cam1`, `<id>-cam2` och `<id>-cam2s` | Händelsens klipp (MP4), med stöd för Range. Adresserna saknar `.mp4` sedan 2026-12-16, så att Cloudflare skickar frågan rakt vidare med Range. Med `.mp4` behandlade Cloudflare klippet som en fil att spara, och de första frågorna från varje nod fick hela filen (200) som inte gick att spola i. Gamla adresser med `.mp4` fungerar fortfarande | 1 dygn |
| `GET /api/event/<id>` | En händelse, med `videos` när klippen är klara | 5 s |

Sidorna är statiska mallar med korta JSON-svar, så att en rusning av besökare mest träffar cachen. `/api/today` räknas om högst en gång varannan sekund oavsett antal besökare. Livevideon är samma HLS-ström som förut.

## Trailern

Om Lennart börjar med **trailern och huset i 3D bredvid varandra** (under varandra på mobilen). Utan länk visas trailern som en platshållare i monitorstil: TRAILER · KOMMER SNART. När filmen är klar läggs länken in i `TRAILER_URL` i `server/webbplats.py`. Är det en videofil (.mp4, .webm) visas den i en videospelare med fullskärmsknapp, annars blir rutan en länk. **Trailern är publicerad på YouTube** (2026-11-30, https://youtu.be/sU3NMdMlPzM). En YouTube-länk visas som filmens stillbild (`server/static/trailer-poster.jpg`) med en play-knapp, och spelaren från youtube-nocookie.com laddas först vid klick, så att inget hämtas från Google innan besökaren vill se filmen.

**Inga länkar till GitHub** på sajten sedan 2026-11-29 (sidfoten, Byggt med AI och Integritet). Repot, tokenloggen och källorna skickas till juryn på begäran.

**Delningsbilden** (1200 × 630) för alla sidor utom rapporterna, och tävlingsbilden, ligger i `server/static/og/lennart-sv.jpg` och `lennart-en.jpg`. Rubriken är "Bara Lennart släpps in." (engelska "Only Lennart is allowed."). Bakom texten syns CAM 01 med Lennart som tittar upp i kameran med en nöt, AI-rutan LENNART · EKORRE och skärmen ACCESS GRANTED. Uppe till höger syns matstationen i CAM 02, och nederkanten förklarar vem som släpps in och vem som nekas. Bilden görs med `node tools/og/make.js` ur `tools/og/og.html`, som ritar text, rutor och skärm ovanpå kamerabilderna `tools/og/cam1.jpg` och `cam2.jpg`. **CAM 01-bilden är AI-genererad** med Higgsfield (GPT Image 2.6) utifrån Marcus foton av Lennart och tv-vyn från uteplatsen (Marcus val 2026-11-29). **CAM 02-bilden är riktig**, från kamera 2 (sedan 2026-11-30). Se KALLOR.md. Rapporterna använder händelsens eget delningskort.

**Testhändelserna** från 2026-11-28 (två ekorrbilder i mobilen som modellen trodde var katter) tas bort av servern när den startar (`REMOVED` i `server/events.py`), och räknarna börjar om, så att första riktiga ärendet blir nr 0001.

## Adminvyn (kontrollrummet)

Omgjord 2026-11-28 i samma stil som webbplatsen (`server/static/admin.css`). Flikarna är sorterade efter vad man gör, inte efter stationens delar. På mobilen ligger de längst ner, på datorn under sidhuvudet.

| Flik | Innehåll |
|---|---|
| **Kontrollrum** | Problemrad som bara syns när något behöver göras (ström, värme, kamera, video, runner, wifi, luckan, servern). Kameran med AI-rutor och vad igenkänningen ser. Ge nöt, Stäng luckan, ACCESS GRANTED och ACCESS DENIED. Läget (Igenkänning, demo, fast bild). Dagens siffror och senaste besöken från loggen. |
| **Igenkänning** | Vaktens status och regler, modell och metod, lucka och spärrar, sudda människor, och länk till klipptestet. |
| **Klipp** | Klippbiblioteket (`/admin/klipp`) med testet av igenkänning. Hopparade klipp (testklipp spelas in med båda kamerorna) spelas tillsammans: den andra kameran syns i hörnet, i takt efter klockslag, och ett klick byter plats på samma ställe i tiden (sedan 2026-11-30). Märkning och igenkänningstest gäller klippet som är stort. |
| **Video** | Videoström och kvalitet, livebild för besökarna (de enskilda bilderna hopfällda), kamerans rotation, inspelning vid rörelse. |
| **Mekanik** | Nötdosering, luckan och servokortet med guider och testbänk. |
| **System** | Stationens fakta och delar, wifi, skärmens kontrast, glitch och felsökning. |

**Meddelande på startsidan** (sedan 2026-11-30): i Kontrollrum skrivs en rad på högst 160 tecken, till exempel "Nötterna är slut, åker och köper fler." Den sparas som inställningen `site_notice`, följer med `/api/today` och visas i en gul ruta överst på startsidan, på svenska och engelska sidan, tills den tas bort. Texten visas som den skrivits, utan översättning.

Gamla adresser som `/admin#luckan` och `/admin#wifi` leder till rätt flik. Panelerna heter `p-<flik>`, så att `#flik` i adressen inte får sidan att hoppa.

**Vägen dit från webbplatsen:** ett nedtonat lås i sidfoten leder till `/admin`. Den som är inloggad ser dessutom en ADMIN-knapp i sidhuvudet.

## Huset i 3D

Om Lennart visar 3D-modellen av huset, version 9 (med plockskivan), från förhandsgranskningen i claude.ai. Sedan 2026-12-02 har modellen den nya luckan (version 12) och sargen runt skålen: `tools/house_model_lucka.py` byter de delarna i `house.json` och `house.bin.gz` och lämnar resten orört, och `house-poster.jpg` är tagen om från samma vinkel. `tools/house_model.py` gör om delarna till `server/static/model/house.json` och `house.bin.gz` (16-bitars hörn och index, ca 1,3 MB komprimerat). Visaren är `server/static/house3d.js` med three.js r128 (`server/static/vendor/`, MIT). Allt ligger på vår egen server och skickas gzip-komprimerat. Sidan visar först en bild av huset (`house-poster.jpg`). Modellen hämtas när besökaren trycker **Visa i 3D**. Den snurrar sakta tills man rör den. Det går att dra, zooma och lyfta av taket.

Utöver modellen ritar visaren (inte i 3D-filerna): **skärmen** bakom glaset, som växlar mellan VÄNTAR PÅ BESÖKARE…, ACCESS GRANTED och ACCESS DENIED i stationens stil, **kameran** (kretskort, linsfattning och glas) bakom gavelfönstret, och en **kabel** som kommer ut ur ett hål på baksidan, ringlar över gräset och försvinner ner i mörkret utanför golvskivan. Baksidan visar med flit bara ett hål: de andra (Ø16, ventilationen, öppningen och skruvhålen) täcks av proppar i väggens färg. Den riktiga stationen har fler hål.

## Briefingen och solen

Briefingen på startsidan tar hänsyn till solen. Ekorrar är dagdjur och ser dåligt i mörker, så före soluppgången står det att Lennart sover, och efter solnedgången att han har gått och lagt sig och när solen går upp igen. Tiderna räknas ut på servern med solekvationen (`sun_times` i `server/events.py`, noggrann på ett par minuter) för en ungefärlig ort, **Linköping** (Marcus, 2026-11-29). Stationens exakta position används aldrig. `/api/today` har också fältet `sun`.

## Rösta på Lennart (röstningen 1–13 december 2026)

Överst i sidokolumnen på startsidan (direkt under livebilden på mobilen) finns rutan **Lennart tävlar!** med Marcus text och knappen **Rösta på Lennart**, som öppnar bidraget hos SweClockers i en ny flik. Rutan försvinner av sig själv när röstningen stänger, 14 december kl. 00.00 svensk tid (`data-end` i `server/site/live.html`; sluttiden enligt villkoren, exakt klockslag [verifiera]). Krysset stänger rutan, och det kommer bara den fliken ihåg (sessionStorage). Formuleringen är "en tävling från SweClockers / ASUS": villkoren säger att tävlingen arrangeras av SweClockers i samarbete med ASUS, och ProArt P16 är priset.

Rutan har också knappen **Dela**, som öppnar telefonens delningsmeny med en kort text och länken till lennart.cam (på datorn kopieras länken), och en nedräkning de sista fem dagarna: "5 dagar kvar att rösta." och sista dagen "Sista dagen att rösta!". På varje händelsesida finns raden "Gillade du besöket? Lennarts matstation tävlar hos SweClockers. Rösta på Lennart →" under knapparna, med samma sluttid (2026-12-01).

Klick på knappen räknas på servern (`POST /api/vote-click`, `stats.vote_click`): totalt, per dygn och unikt per dygn med samma engångskod som unika besökare. Siffrorna visas i kontrollrummet under **Statistik**. Ett klick betyder inte att rösten faktiskt lagts hos SweClockers.

## Skärmen på huset och knappen HIGHLIGHTS

Skärmen på huset visar alltid kopian av stationens skärm. Uppe till höger ovanför den finns den gula knappen **▶ HIGHLIGHTS**, som leder till loggen med fliken Highlights vald (`/logg#highlights`). Finns i både dator- och mobilvyn (2026-12-01).

Samma dag provades först highlights som spelades inne i skärmen (först med jämna mellanrum, sedan så länge bilden var stilla, sedan med flikarna SKÄRMEN och HIGHLIGHTS och automatisk växling). Det togs bort, eftersom det hände för mycket på startsidan. Flaggan `m` (rörelse) i `/api/live/sightings` finns kvar på servern men används inte av startsidan.

## Paus i sändningen

Skärmen på huset visar **STATIONEN VILAR…** i dovt grått, med "Skärmen är avstängd en stund. Tillbaka snart.", när stationen inte hörs av, i stället för VÄNTAR PÅ BESÖKARE… (sedan 2026-11-30).

Räknas stationen som online men ingen bild kommer inom ungefär 20 sekunder (till exempel de två minuterna efter att strömmen dragits ur) går sidan över till pausen och reprisen, och försöker igen när det finns tecken på bild eller efter 5 minuter.

**Repris** (sedan 2026-11-30): när stationen inte hörs av, eller livebilden är avstängd, spelar livebilden tidigare besök i en slinga i stället för pausrutan. Först klippen i loggens Highlights, sedan de senaste insläppta besöken med klipp (högst 12). Varje klipp visas i 14 sekunder från 4 sekunder före beslutet, med kamera 2 i hörnet på skärmar bredare än 600 px. En gul skylt säger REPRIS, och en länk leder till besöket. Pausrutan visas som förut om det inte finns några klipp, om besökaren valt reducerad rörelse eller sparat data. Kommer stationen tillbaka slutar reprisen av sig själv.

**Ändra kameravinkel i reprisen** (sedan 2026-12-01): har klippet båda kamerorna visas knappen Ändra kameravinkel (Byt vinkel på mobilen) nere till höger i reprisen. Ett klick gör kamera 2 stor i full kvalitet, på samma ögonblick och med samma tid kvar av klippet, och kamera 1 hamnar i hörnet, i takt med samma synk som annars. Valet gäller för resten av klippen tills sidan laddas om. Kamera 1 har ingen lätt kopia, så på skärmar smalare än 600 px visas bara den valda vinkeln, utan hörnbild. Livebildens knapp är en annan (`#anglebtn`); den syns bara när kamera 2 sänder live.

I reprisen startar den stora bilden direkt (Safari på iPhone laddar inte en video som inte ombetts spela), och kamera 2 visas först när den spelar och rättas löpande om den glider mer än 0,4 sekunder, så att klippen går i takt även vid första besöket. Rutan och texterna byts först när ett klipp faktiskt spelar. Går ett klipp inte att spela provas det en gång till förbi webbläsarens cache, och sedan nästa klipp efter en kort paus. Går tre i rad inte att spela, eller nekar webbläsaren att spela video av sig själv (till exempel energisparläge på iPhone), visas pausrutan i stället (rättat 2026-11-30, efter svart bild och en klocka som bytte hela tiden på en iPhone).

När kamerorna inte går att visa (stationen hörs inte av, livebilden är avstängd eller bilden kan inte visas) visar monitorn ett lugnt läge i stället för ett felmeddelande: **PAUS I SÄNDNINGEN**, "Kameran vilar ögonen en stund. Lennart klarar sig fint utan publik." och längst ner "Bilden kommer tillbaka av sig själv.". Bakom texten syns den senaste bilden från loggen svagt, eller huset i 3D om loggen är tom, och en grön prick andas långsamt. Knapparna för AI-rutor och helskärm döljs så länge. Formuleringen valdes av Marcus 2026-11-29: ingen ska tro att något är fel.

**Ingen procent i loggen** (sedan 2026-11-29). Rapporterna, etiketten i rapportens bild och delningskorten visar inte hur säker modellen var, eftersom siffran sällan är hög och säger besökarna lite. Säkerheten sparas fortfarande i loggen och syns i adminvyn. Rutorna på livebilden visar procent som förut.

## Händelsevideo

**Lätt kopia av kamera 2** (2026-12-01): servern gör en kopia i 360p av kamera 2:s klipp (`<id>-cam2s.mp4`, ungefär en fjärdedel av storleken) som används i den lilla bilden, i loggens spelare och i reprisen. Originalet i 720p används när kamera 2 är den stora bilden (Ändra kameravinkel). Tack vare kopian visas kamera 2 i hörnet av reprisen även på mobilen (förut bara på datorn, för att spara data). Kopian görs ur samma fil med samma bilder och tider (kontrollerat bild för bild), så synken påverkas inte. Bilderna väntar på varandra: buffrar den stora pausas den lilla direkt, och buffrar den lilla väntar den stora i högst 3 sekunder (2026-12-01, efter att ett besök var osynkat vid första besöket när kamera 1 laddades segt). Den lilla bilden syns först när den spelar i takt med den stora och rättas om de glider isär mer än 0,15 sekunder (`SYNC_TOL`, förut 0,4–0,5). Uppmätt med strypt nät och tom cache: högst 0,01 sekunder isär när båda syns. Äldre händelser fick kopian när servern startade.

Finns klipp från båda kamerorna har spelaren knappen **Ändra kameravinkel** uppe till höger ("Byt vinkel" på mobilen), som byter stor och liten bild på samma ställe i tiden, precis som ett klick på den lilla bilden (2026-11-30).

**Helskärm** (sedan 2026-12-10): knappen med fyra hörn visar hela spelaren i helskärm, så att den andra kameravinkeln finns kvar i hörnet och går att byta till. Dubbelklick på videon gör samma sak. iPhone kan inte visa något annat än en ensam video i helskärm, så där fyller spelaren i stället hela fönstret (vrid telefonen för liggande bild), och samma knapp eller Esc går tillbaka. På mobilen står det bara CAM 01 uppe till vänster, så att texten inte krockar med den lilla bilden.

**Egen kontrollrad** (sedan 2026-12-16): spelaren har en egen rad längst ner med spela/pausa, tid, tidslinje och helskärm, i stället för webbläsarens knappar. Webbläsarens rad visade ljud och helskärm utgråade (klippen har inget ljud, och helskärmen ska gälla hela spelaren), och helskärmsknappen låg dessutom för sig själv uppe till vänster om den lilla bilden. Raden styr den stora videon, och den lilla följer med som förut. Spolar man pausas den lilla bilden medan man drar och flyttas till samma ögonblick när man släpper, direkt i stället för efter väntetiden mellan flyttarna. Ett klick på videon spelar eller pausar. När klippet spelar göms raden efter 2,5 sekunder utan musrörelse, och på mobilen visar första trycket raden igen. Uppmätt lokalt på besök 0269: kamera 2 låg hela tiden 0,26–0,28 s efter kamera 1, vilket är skillnaden i klippens starttider, också efter spolning och paus (`startPlayer` i `server/static/lss.js`).

**Klippen och Cloudflare** (2026-11-30): händelseklippen skickas med `Cache-Control: private`, så att Cloudflare inte sparar dem utan skickar varje Range-fråga vidare till servern. Ett nytt klipp som Cloudflare inte hade sparat gav annars hela filen (200) i stället för en del (206), och då visade Safari på iPhone en överstruken play-knapp. Spelaren försöker dessutom igen två gånger om ett klipp inte laddar, och visar annars en förklaring.

Sedan 2026-11-29 (Marcus önskemål) har varje händelse i loggen ett **klipp** från 5 sekunder före till 15 sekunder efter beslutet. Om båda kamerorna var igång finns ett klipp per kamera. På rapportsidan trycker man **SPELA KLIPPET**. Då spelas kamera 1 stort och kamera 2 i den lilla rutan, precis som i livevyn, och ett tryck på den lilla rutan byter plats. De två klippen hålls i takt efter klockslag. I loggen har rader med klipp en liten play-ikon på bilden.

- Klippen görs **på servern** (`server/eventvideo.py`), så stationen behöver inte ändras. När en händelse kommer in väntar servern cirka 25 sekunder tills videon efter händelsen har kommit fram. Sedan sätts HLS-bitarna ihop med ffmpeg, utan omkodning, till `DATA_DIR/events/<id>-cam1.mp4` och `-cam2.mp4`.
- Kamera 1 tas ur bitarna som servern har i minnet. Därför håller den nu de senaste 24 bitarna (cirka 48 s) i stället för 12. Kamera 2 tas ur de tio minuter som sparas på disk.
- Kamera 2:s tider är serverns klocka när biten blev klar, inte när bilden togs. Därför stämmer takten mellan kamerorna bara ungefär, inom ett par sekunder.
- Medan klippet görs står det **Klippet förbereds …** på rapportsidan, och sidan frågar igen var 5:e sekund.
- **Sena bitar från kamera 1** (2026-11-30): laddar stationen upp långsammare än realtid kan kamera 1:s bitar komma upp till 20 sekunder sent. Då väntar klippet in dem, högst 40 sekunder efter händelsens slut, och servern sparar cirka 90 sekunder av kamera 1 i stället för 48. Utan det fick en händelse 2026-11-30 bara klipp från kamera 2. Saknas kamera 1 ändå skriver servern i loggen vilken tid som saknades och vad bufferten hade.
- Klippen sparas **för alltid**: inga klipp tas bort från loggen (sedan 2026-12-11). Ett besök tar ungefär 4–5 MB med båda kamerorna och den lätta kopian (uppmätt på fyra besök 2026-12-11). Klippen försvinner bara om admin tar bort själva händelsen.
- Fram till 2026-12-11 sparades bara klippen för de 150 senaste händelserna, och äldre raderades från disken. Därför saknade besöken 29–30 november och 1 december före kl. 09.26 klipp. Sju av dem (0016, 0017, 0018, 0023, 0032, 0033 och 0035) fanns kvar med båda kamerorna och starttiderna i nedladdningar som gjordes när synken felsöktes. De ligger i `server/aterstall/` och läggs tillbaka av servern vid start, bara för besök som helt saknar klipp (`EventVideos._restore`, 2026-12-11). För de andra finns bara kamera 2 eller inget alls, och de har kvar bilden.
- Människor är suddade i klippen på samma sätt som i livebilden. Om igenkänningen missar en människa kan admin ta bort händelsen och dess klipp. **[Juridik/GDPR: behöver granskas av Marcus]**
- Bara händelser som kommer in efter driftsättningen får klipp.

## Förbättringar 2026-11-29

Marcus valde förslag 1–4 och 6–10 (inte 5, att visa Lennarts senaste klipp vid paus).

- **Beslutet på Om Lennart** beskriver regeln som stationen faktiskt kör. Står igenkänningen på Ekorrkoll i adminvyn nämns dubbelkollen med MobileNetV2 och att katter och hundar räknas som Lennart. Programvaran nämner båda modellerna.
- **Serverversionen** i sidfoten visas bara för inloggad admin.
- **Tittarrutan** döljs tills någon har startat livebilden (alla siffror noll ser tomt ut).
- **"Senast för 12 min sedan"** under skärmen den första timmen efter ett besök, sedan klockslaget.
- **Klippet startar direkt** på rapportsidan, utan ljud. Har besökaren valt minskad rörelse eller datasparläge visas knappen SPELA KLIPPET i stället.
- **"Lennart är här!"** När Lennart blir insläppt medan startsidan är öppen visas en rad överst med länk till rapporten, och fliken får titeln "● Lennart är här!". Raden försvinner efter 30 sekunder eller med ×. När fliken är dold frågar sidan efter nya besök var 30:e sekund i stället för var 5:e, så att titeln hinner säga till.
- **Fel beslut** (admin). På rapportsidan kan admin markera en händelse som fel beslut, med en kort notering. Markeringen syns bara för admin. Loggen får då filtret **Fel beslut**, så att bilderna och klippen går att samla som testmaterial för igenkänningen (`POST /api/admin/events/<id>/wrong`, `GET /api/admin/wrong`).
- **Ladda ner klippet** (admin). Rapportsidan har en nedladdningsknapp per kamera.
- **Lennarts vanor** på Om Lennart: dagar i rad med minst ett besök, timmen han oftast kommer och ett stapeldiagram över besök per timme i svensk tid. Allt räknas ur loggen (`habits` i `/api/today`).

## Kamerorna i takt i livevyn (2026-11-30)

**Minimera kamera 2** (sedan 2026-12-16): knappen uppe till höger i den lilla bilden minimerar den till en liten knapp *CAM 02* på samma ställe. Ett klick på knappen tar tillbaka kamera 2. Förut fanns ett kryss som tog bort kamera 2 tills sidan laddades om. Medan kamera 2 är minimerad hämtas inte dess video. Valet sparas i webbläsaren (`lss_pipmin`), så att sidan minns det nästa gång.

**Reprisens text** (ändrad 2026-12-16): "Stationen vilar. Här är några händelser som kamerorna fångat." Förut "… några av Lennarts besök", men bland Highlights finns också fåglar och katten.

Knappen **Ändra kameravinkel** nere till höger i livebilden byter mellan kamera 1 och 2. Den syns bara när båda kamerorna spelar och ersätter knappen AI-rutor PÅ/AV (2026-11-30). AI-rutorna visas nu alltid.

Kamera 1 och 2 spelas som två separata HLS-strömmar, och varje ström ligger olika mycket efter verkligheten. Livevyn håller dem i takt med strömmarnas klockslag (PROGRAM-DATE-TIME): kamera 1 har stationens klocka när bilden togs, kamera 2 serverns klocka när biten blev klar, ungefär 2 sekunder efter bilden (`CAM2_LAG_S` i `lss.js`, samma antagande som klippen). En gång i sekunden jämförs vilket ögonblick de två visar. Skiljer det mer än 1,5 sekunder hoppar den som ligger före tillbaka, annars saktas den ner till 90 % tills skillnaden är under 0,25 sekunder. Testat med två låtsaskameror: 3,4 sekunders skillnad blev 0 efter ett hopp, och sedan låg de inom 0,1 sekund.

**AI-raden i livebilden** visar bara något när AI:n ser djur ("AI · 1 DJUR"). "INGET I BILD" är borttaget (Marcus 2026-11-30).

**Cache efter deploy:** frågas det efter en annan version av en statisk fil (`?v=`) än servern har, får svaret inte cachas. Under en deploy svarar den gamla och den nya containern en kort stund samtidigt, och 2026-11-30 sparade Cloudflare då gamla `lss.js` under den nya adressen.

**Luckan i kontrollrummet:** knapparna **Öppna luckan** och **Stäng luckan** flyttar bara luckan, långsamt till de sparade lägena. Ingen nöt och ingen bild på skärmen.

**Kamera 1 i kontrollrummet startas om av sig själv** (2026-11-30) om strömmen bryts, bilden blir svart eller står still i över 12 sekunder fast stationen skickar bilder. Utan rörelse skickar stationen bara en bild var 3:e sekund, så då ser bilden fryst ut med flit.

**Båda klippen i takt även på långsamt nät** (2026-11-30): den lilla videon i händelsespelaren och i klipparkivet flyttas bara när den är redo och inte redan flyttar sig, högst varannan sekund. Tidigare avbröt varje ny flytt den förra innan den laddat klart, och den lilla videon stod still på lennart.cam. Testat lokalt med 0,7 sekunders fördröjning per begäran: båda spelar samtidigt och följs åt exakt.

**Kamera 2:s fördröjning uppmätt** (2026-11-30): rörelsen i båda kamerornas klipp jämfördes för besök 0016–0018. Kamera 2 visade samma rörelse 2,6–3,0 sekunder senare än kamera 1, så kamera 2:s klockslag ligger ca 4,8 sekunder efter bilden, inte 2 som först antogs. `CAM2_LAG_S = 4.8` i `server/cam2.py` används nu för händelseklippen, klipparkivet och livevyn (samma värde i `static/lss.js`). Gamla händelser och klipp rättas en gång när servern startar (märks `lag` respektive `lag_s`). Efter rättelsen låg de tre besöken i takt inom ±0,2 sekunder. Klipparkivet använder dessutom exakta starttider (`started_ts`) i stället för hela sekunder.

## Incidenten med luckan (besöket i loggen)

Besöket där Lennart bänder upp luckan, `/logg/63bbc6295d8ce50f`, är märkt som incident (`INCIDENT_EVENT` i `server/events.py`, sedan 2026-12-01). Det låg först på Om Lennart, men flyttades samma dag till besöket (Marcus).

- **Rapporten:** under rapporten finns avsnittet "Incident: luckan": problemet med listen, försök 2 med den limmade sargen, före och efter i 3D (`server/static/lucka/fore.jpg` och `ny.jpg`, nya lådan sedan 2026-12-09), ett snitt genom framkanten före och efter, och de sex delarna i försök 3 (`webbplats.lucka_section`). `efter.jpg` (version 12 med limmad sarg) används inte längre. Snitten är riktiga snitt ur 3D-filerna och skapas med `tools/lucka_snitt.py` till `server/lucka_snitt.py`.
- **Rapporten är kortad:** faktarutan, rapporttexten och raden om konfidentiellt döljs, så att avsnittet om luckan kommer direkt efter klippet. Dela och de andra knapparna ligger längst ner (`caseclass` i `webbplats.case_values`, `.case.incident` i `lss.css`).
- **Spelaren** på rapporten börjar med kamera 2, som ser luckan från sidan, och kamera 1 i hörnet. Ändra kameravinkel byter som vanligt (`data-firstcam` på `.case`).
- **Loggen:** kortet har en gul ram och märket INCIDENT, och raden i listorna en gul kant och märket INCIDENT (`incident` i `/api/events`).
- **Läs om incidenten:** en gul knapp svävar längst ner (ovanför menyraden på mobilen) så länge avsnittet inte nått upp i den översta tredjedelen av skärmen. Klick rullar mjukt ner till avsnittet (`#luckamore`, sedan 2026-12-02).
- **Status:** texten `d_lucka_status_text` (och `d_lucka_tag`) ändras när luckan har provats mot Lennart.

**Länk i meddelandet på startsidan** (sedan 2026-12-01): bredvid meddelandet i kontrollrummet finns ett fält för en valfri länk. Med en länk visas "Se mer →" efter texten. Länken ska gå till en sida på lennart.cam, `/…` eller `https://lennart.cam/…`, och loggens adresser byts till engelska på den engelska sidan (`site_notice_link`).

**Rubrik på meddelandet** (sedan 2026-12-01): i kontrollrummet väljs rubriken före meddelandet: Meddelande, Incident, Nyhet, Uppdatering eller Varning (på engelska Notice, Incident, News, Update, Warning). Incident och Varning visas i rött, de andra i gult (`site_notice_kind`).

**Loggen i dagskort** (sedan 2026-12-09, ersätter passen från 2026-12-02): varje dag är ett kort med dagens namn, klockslag från första till sista besöket och summan (besök, nötter, nekade i rött). Under rubriken ligger en remsa med upp till åtta bilder, där nekade besök, incidenter, namngivna och utvalda besök kommer först, och resten visas som *+N*. Alla dagar är stängda från början, även Idag (sedan 2026-12-16, förut var senaste dagen öppen). Ett klick på rubriken öppnar dagen med en rad per besök (tid, bild, vad som hände, ärende eller nöt, CAM 02 när kamera 2 avgjorde). Idag och Igår skrivs ihop (Marcus 2026-12-16). Under Nekade och Fel beslut är alla dagar öppna. Äldre dagar hämtas när man scrollar ner (IntersectionObserver), så knapparna Visa alla N besök och Visa äldre finns inte längre. Knappen Visa äldre finns kvar bara för webbläsare utan IntersectionObserver. Spela dagen ligger i dagens rubrik (`logPage` i `server/static/lss.js`). Marcus valde variant A av tre skisser (dagskort, tidslinje, kalender) 2026-12-09.

**Startsidan på datorn:** Briefing, Nötter i dag och Incidentloggen ligger i högerspalten under skärmen på huset. De flyttades till vänster under livebilden 2026-12-02 men tillbaka samma dag, eftersom Marcus tyckte bättre om dem till höger.

**Strypningen** (för låg spänning hos Pi:n) visas bara i kontrollrummet sedan 2026-12-02, inte på Om Lennart och inte i `/api/status`.

**Flest samtidigt** nollställdes en gång 2026-12-02 (`peak_rev` i `server/stats.py`): rekordet 33 kom från tiden då omladdningar räknades som nya besökare. Det mäts om från början.

**Huset i 3D, styrningen** (sedan 2026-12-02): taket lyfts 260 mm (förut 130), och vyn följer med uppåt och lite bakåt så att både taket och huset syns. Högerklick och dra, Shift och dra, eller två fingrar flyttar huset i bilden. Återställ tar tillbaka startvyn (`server/static/house3d.js`).

**Unika besökare, räkningen** (ändrad 2026-12-02):
- Slumpvärdet för dygnets koder tas fram ur serverns hemliga nyckel (`LENNART_DEVICE_TOKEN`) och datumet, och dygnets koder sparas i `DATA_DIR/stats_today.json`. En omstart av servern (deploy) räknar därför inte samma besökare igen samma dygn. Före 2026-12-02 gjorde den det, så siffran är något för hög för dagar med många deployer, särskilt 1 december. Hur mycket går inte att räkna ut i efterhand.
- Högst 5 besökare per IP-adress och dygn, så att ingen kan blåsa upp siffran genom att byta webbläsarnamn.
- Marcus räknas som alla andra, även när han är inloggad (beslut 2026-12-02, samma dag som det en kort stund var tvärtom).
- Filen innehåller inga IP-adresser, bara koder som inte går att räkna tillbaka utan nyckeln, och den ersätts vid midnatt.

**Highlights i loggen** (sedan 2026-12-02): Highlights överst i loggen ligger i en egen gul ram med rubriken ★ HIGHLIGHTS. Korten där, och under fliken Highlights, har en gul ★ i stället för stämpeln, gul kant och större namn. På mobilen är Highlights en rad att svepa i sidled (`cardHtml(e, true)` i `server/static/lss.js`, `.hlstrip` och `.hlcards` i `lss.css`).

**Reprisen väntar** (sedan 2026-12-02): när livebilden nyss försvann, till exempel när stationen startar om efter en deploy, visas pausen (PAUS I SÄNDNINGEN) i 90 sekunder innan reprisen börjar. Annars kunde besökarna tro att klippen i reprisen var Lennart live. Reprisen börjar direkt om livebilden är avstängd i kontrollrummet, eller om stationen varit borta mer än fem minuter när sidan öppnas (`REPLAY_WAIT_MS` i `server/static/lss.js`). I praktiken tar det ungefär två minuter från att bilden försvinner, eftersom sidan först väntar 20 sekunder på bild.

**Rätta unika besökare** (sedan 2026-12-02): under **Rätta siffrorna** i kontrollrummet går det att skriva in ett nytt värde för Unika besökare, till exempel efter att omstarter räknat samma besökare flera gånger före 2 december. Räkningen fortsätter från det värdet (`POST /api/admin/stats` med `visitors`). Besökare nu räknas om hela tiden och går inte att ändra.

**Besökare nu döljs vid låga tal** (sedan 2026-12-02): under 5 besökare syns rutan Besökare nu inte för besökarna, och Unika besökare och Flest samtidigt delar raden. Inloggad admin ser den alltid (`NOW_MIN` i `server/static/lss.js`).

**Gräns för tittare** (2026-12-17): bara reservläget med JPEG-bilder (`/live.mjpg`, för webbläsare som inte kan spela HLS eller när HLS saknas) har en gräns, höjd från 25 till 100 inför SweClockers nyhet (`MAX_VIEWERS` i `server/live.py`). HLS har ingen gräns. Varje tittare hämtar kamera 1:s bitar (cirka 165 kbit/s) och, när kamera 2 visas, kamera 2:s (cirka 790 kbit/s) från servern, eftersom Cloudflare inte sparar `.ts`-filer utan en egen regel (mätt 2026-12-17).

**Besökare nu räknar varje sida en gång** (sedan 2026-12-02): en sida räknas om den hört av sig de senaste 25 sekunderna (startsidan och TV-läget, `/api/live/info?s=`) eller hämtat videoströmmen de senaste 15 sekunderna (`/hls/live.m3u8?s=`), och samma id räknas bara en gång. Förut tog servern det största av de två talen, så en tittare som bara syntes i det ena kunde falla bort. TV-läget (`/tv`) hörde förut bara av sig via videon och räknades inte alls när stationen vilade.

**Ändra kameravinkel på rapporterna** (sedan 2026-12-02): knappen ligger nere till höger inne i den lilla bilden, och den lilla bilden ligger högst upp i hörnet. Förut låg knappen ovanför och sköt ner den lilla bilden. Ett klick på knappen eller den lilla bilden byter vinkel (`startPlayer` i `server/static/lss.js`).

**Spela dagen** (sedan 2026-12-02): varje dag i loggen har knappen **▶ Spela dagen** när dagen har klipp. Den öppnar en ruta som spelar dagens besök efter varandra, äldst först. Varje klipp visas 14 sekunder från 4 sekunder före beslutet, som reprisen på startsidan, med kamera 2 i hörnet i takt. Knappar för förra och nästa besök och paus, Ändra kameravinkel i den lilla bilden (gäller resten av dagen), länk till besöket, och Esc, piltangenterna och mellanslag på datorn. På mobilen visas bara den valda vinkeln när kamera 2 är stor, eftersom kamera 1 saknar lätt kopia. Hela dagen hämtas med `/api/events?before=` i omgångar om 100 (`playDay` i `server/static/lss.js`). Sedan 2026-12-16 siktar den lilla bilden lika långt framåt som förra flytten tog, och den göms när den andra kameran inte filmade just då (till exempel besök 0265, där kamera 1:s klipp börjar 15,7 s efter kamera 2:s). Kamera 2 i hörnet hoppade förut tillbaka till början om och om igen i vissa klipp, eftersom Cloudflare ibland skickade hela filen utan stöd för spolning (se `/media/e/` ovan).

**Envideoläget** (ändrat 2026-12-03): sidan gick förut över till envideoläget, med stillbild av den andra kameran i hörnet, när huvudbilden frös medan kamera 2 rullade, och sparade det för gott i webbläsaren. Det hände även när stationens uppladdning bara låg efter. Då visades en gammal stillbild från kamera 2 med etiketten CAM 01. Nu: (1) läget slås bara på av sig självt om stationen samtidigt skickar färsk video (högst 6 s gammal), och bara för den sidvisningen; (2) bara ett eget val med `?envideo=1`/`?envideo=0` sparas (`lennart-envideo2`), och det gamla sparade värdet tas bort; (3) byts vinkeln göms den lilla bilden tills rätt kameras stillbild finns, och den göms om den kameran inte har någon bild. Gäller startsidan och TV-läget.

