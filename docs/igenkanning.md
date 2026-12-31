# Bildigenkänning på Pi:n

**Status 2026-11-20:** test. Modellen är vald för ett första försök men är inte inbyggd i stationen än. Demoläget lottar fortfarande ACCESS GRANTED eller DENIED.

Beslut och underlag: [beslut/bildigenkanning.md](beslut/bildigenkanning.md) och [beslut/bildigenkanning-modeller.md](beslut/bildigenkanning-modeller.md).

## Modellen

**YOLOv8n tränad på Open Images V7** (`yolov8n-oiv7`) från Ultralytics. Den hittar 601 sorters objekt och ritar en ruta runt varje, bland annat **Squirrel**, Bird, Magpie, Person, Cat och Hedgehog. Licens: AGPL-3.0.

Stationen bryr sig bara om fyra grupper. Grupperingen finns i `GROUPS` i [`pi/detect.py`](../pi/detect.py):

| Grupp | Open Images-klasser (urval) |
|---|---|
| ekorre | Squirrel |
| fågel | Bird, Magpie, Sparrow, Raven, Woodpecker … |
| människa | Person, Man, Woman, Boy, Girl, Human face … |
| annat djur | Cat, Dog, Hedgehog, Mouse, Fox, Rabbit … |

## Varför ONNX

Modellen är tränad i PyTorch. PyTorch är stort och långsamt att installera på Pi:n och behövs inte för att *köra* modellen. Därför exporterades den till formatet ONNX, och på Pi:n körs den med **ONNX Runtime** (MIT-licens), som bara behöver numpy.

Exporten gjordes i Claude Code-sessionen 2026-11-20, i en Linux-container i molnet:

```bash
pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision
```

```bash
pip install ultralytics onnx onnxslim onnxruntime
```

```bash
yolo export model=yolov8n-oiv7.pt format=onnx imgsz=640 opset=17 simplify=True
```

Versioner: Python 3.13, torch 2.15.0+cpu, ultralytics 8.4.216, onnx 1.23.2, onnxslim 0.1.99, onnxruntime 1.32.0. Vikterna (`yolov8n-oiv7.pt`) hämtade Ultralytics automatiskt vid exporten.

| Fil | SHA-256 |
|---|---|
| `yolov8n-oiv7.pt` (hämtad, inte i repot) | `3851dfbf39ed2a076b1f39215cc22dba64eb5646f282bf964703785b0bed6a41` |
| `pi/models/yolov8n-oiv7.onnx` (13,6 MB) | `33b2922ca0018e3051208e59d1eb9592aaf133d033f7b380bc2572b3ac62d785` |
| `yolov8s-oiv7.pt` (hämtad 2026-11-28, inte i repot) | `4663086e1b8edbc4202a9ec589b03195ed149ef8aa8beeb4b503e0e35ff1731a` |
| `pi/models/yolov8s-oiv7.onnx` (45,7 MB) | `2ae14f0423eecbef25a7d3814f5922a18812319610aec34432cb52ea20bd6f5a` |

`yolov8s-oiv7` exporterades 2026-11-28 på samma sätt, i Claude Code-sessionen, med torch 2.15.0+cpu, ultralytics 8.4.220, onnx 1.23.2 och onnxruntime 1.32.0 (`yolo export model=yolov8s-oiv7.pt format=onnx imgsz=640 opset=17 simplify=True`). Modellen väljs i adminvyn (Skärmen → Igenkänning → Modell). Här i molnet tog den ungefär dubbelt så lång tid per bild som n-modellen (cirka 135 mot 71 ms med två trådar). På Pi:n är den inte mätt.

**Kontroll:** `pi/detect.py` kördes på Ultralytics två exempelbilder och gav samma klasser, nästan samma sannolikheter och rutor som Ultralytics egen `predict`. De små skillnaderna beror på att Ultralytics fyller ut bilden lite annorlunda. Tid per bild i molncontainern: cirka 80–150 ms. Pi 5 är inte mätt än.

## Testa på klippen på Pi:n

`pi/detect.py` kan köras från kommandoraden på inspelade klipp. Den plockar ut två bilder per sekund ur varje klipp och skriver ut den högsta sannolikheten per grupp och de troligaste klasserna, plus tid per bild. Resultatet sparas också som CSV i `~/lennart-data/detektering-test.csv`. Klippens namn är samma som i klipparkivet på lennart.cam, så resultatet kan jämföras med märkningen där.

ONNX Runtime installeras automatiskt vid deploy, i den virtuella miljön `~/lennart-app/.venv` (från `pi/requirements.txt`). Sedan 2026-11-28 körs stationens program med den miljön (`pi/start.sh`), så att vakten kommer åt ONNX Runtime. Miljön ser även paketen från apt. Saknas den, eller fungerar den inte, används systemets Python som förut.

```bash
~/lennart-app/.venv/bin/python ~/lennart-app/detect.py --limit 20
```

## Vakten: igenkänningen i stationen (sedan 2026-11-28)

Byggt i `pi/guard.py`. Slås på genom att välja skärmläget **Igenkänning** i adminvyn (fliken Skärmen). Skärmen visar då VÄNTAR PÅ BESÖKARE…, och modellen tittar på kamerabilden ungefär en gång i sekunden.

| Kameran ser | I två av de tre senaste tittarna, över tröskeln | Vad händer |
|---|---|---|
| Ekorre | 50 % som standard | ACCESS GRANTED, luckan öppnas och en nöt matas ut. Luckan står öppen så länge Lennart eller någon rörelse syns i någon av kamerorna och stängs när ingetdera synts på 5 s, men står öppen minst 30 s. Efter 3 minuter räcker det att det varit stilla i 5 s, även om modellen tror att Lennart är kvar; så länge något rör sig står den öppen (allt inställbart, sedan 2026-12-19; förut en fast tid, 20 s). Det är bara en givare i öppningen som helt kan hindra att luckan stängs på hans tassar. Stannar han får han en ny nöt efter spärrtiden. Medan luckan är öppen nekas inga djur, och en fågel stänger den inte. Sedan VÄNTAR PÅ BESÖKARE… |
| Fågel eller annat djur | 45 % som standard | ACCESS DENIED i 15 s (inställbart), sedan VÄNTAR PÅ BESÖKARE… |
| Människa | 45 % | Ingenting, och aldrig ACCESS DENIED. Syns en ekorre samtidigt räknas det som en ekorre (Marcus beslut 2026-11-28). |

- **Två av tre** (sedan 2026-11-29, förut två gånger i rad) gör att en enstaka felbedömning inte räcker. Samtidigt stoppar en enstaka missad titt mitt i ett besök inte längre beslutet. Marcus testade med ett ekorrklipp på mobilen framför kameran: två gröna tittar inom tio sekunder gav ingenting, eftersom de inte kom i rad.
- **Spärrtid** (60 s som standard) skyddar mot för mycket mat. Kommer Lennart tillbaka inom spärrtiden visas ACCESS GRANTED en kort stund, men ingen ny nöt matas ut. Standardvärdet är en gissning [provas fram].
- **Nötstopp** (sedan 2026-12-23, Marcus beslut; hette timeout till 2026-12-24): när dagens nötter är utdelade (**Nötter per dag innan nötstopp**, 18 till att börja med) öppnas luckan ändå när Lennart känns igen, med samma regler för när den stängs, så att han ser att skålen är tom. Ingen nöt matas ut. Skärmen visar tre bärnstensgula sidor, fyra sekunder var: INGA FLER NÖTTER IDAG, 18/18 NÖTTER utdelade idag och SKÅLEN ÄR TOM Se själv! (`timeout_screen` i `pi/main.py`). Skärmen på lennart.cam visar samma sidor, och besöket står i loggen som NÖTSTOPP, gult och med dagens nötter (till exempel 18/18 NÖTTER). Sedan 2026-12-24 visar alla insläppta besök dagens nötter på samma sätt. Räkningen sparas på stationen (`nuts_today.json` bredvid stationens kopia av inställningarna) och börjar om vid midnatt, inte när stationen startar om. Förut nollställdes den vid varje omstart, alltså vid varje deploy. **Ge nöt** i kontrollrummet räknas inte och fungerar även under nötstoppet. Knappen **NÖTSTOPP** i kontrollrummet visar sidorna på stationens skärm i 12 s, utan att något servo rör sig. Gränsen ställs i kortet **I dag** överst i Kontrollrum (eller under Igenkänning), där dagens nötter från stationen också syns, till exempel 12 / 18.
- **VÄNTAR PÅ BESÖKARE…** har en skanner-linje under texten sedan 2026-12-23. Bara linjens ruta, 200 × 16 bildpunkter, skickas till skärmen fem gånger i sekunden (`show_region` i `pi/display.py`). Det tar under ett par millisekunder, mot ca 40 ms för en hel skärmbild, så kameran, igenkänningen och rörelsemätningen får lika många bilder som förut [verifiera: jämför bilder per sekund i kontrollrummet före och efter].
- **Kommandona** för luckan och utmatningen byggs av servern (`guard_commands` i `server/live.py`) med samma kod som knapparna i adminvyn, och skickas till stationen tillsammans med inställningarna. Luckan rörs bara om dess lägen är sparade i fliken Luckan.
- **Status** syns i adminvyn under Igenkänning: hur lång tid modellen tar per bild, nötter i dag och det senaste beslutet.
- Trösklarna är inte provade på riktiga besök än [verifiera på plats].

## Nyårsskärmen (2026-12-31)

På nyårsnatten visar skärmen i huset något annat än VÄNTAR PÅ BESÖKARE… i skärmläget Igenkänning (`pi/nyar.py`, Marcus beslut och förhandsvisningar 2026-12-31):

- **23.00–23.59 (sedan 2026-12-31 kl. 23.15, förut från 23.50):** nedräkning mot en natthimmel: NEDRÄKNING TILL 2027, minuter och sekunder (till exempel 07:17) med tio streck, ett per sex minuter. Bilden byts en gång i sekunden.
- **Sista minuten** (sedan 2026-12-31, förut bara de sista tio sekunderna): sekunderna mitt i en ring som töms under 60 sekunder, några bilder i sekunden. De sista tio sekunderna blir siffran större och ljusare.
- **00.00–03.00:** fyrverkerier och GOTT NYTT ÅR!.
- ACCESS GRANTED, ACCESS DENIED och nötstoppet går före som vanligt, och därefter fortsätter nyårsskärmen.
- Tiden räknas i svensk tid (Europe/Stockholm) från Pi:ns klocka, som ställs över nätet. Allt upprepas varje nyårsnatt med rätt år.
- Bilderna ritas i en egen tråd, så att kameraslingan bara skickar färdiga bilder. Under fyrverkerierna skickas cirka åtta hela bilder i sekunden (cirka 40 ms var vid 32 MHz), så kamerans bildtakt sjunker en del mitt i natten [verifiera]. Ekorrar är inte ute då.
- Knappen **NYÅR (PROV, 30 S)** i kontrollrummet visar de sista 20 sekunderna av nedräkningen och 10 sekunder fyrverkerier, i alla skärmlägen. Inget servo rör sig.
- Skärmen på startsidan på lennart.cam visar samma nyårsskärm, ritad på en canvas (`NewYear` i `server/static/lss.js`), på svenska eller engelska efter sidans språk. Den följer den riktiga klockan (serverns tid), inte videon, så den slår om vid tolvslaget och skärmen i videon några sekunder senare. Startsidan med `?nyar=prov` visar de sista 20 sekunderna och fyrverkerierna. Trycker någon på NYÅR (PROV) i adminvyn visar skärmen på startsidan samma prov som huset, för alla besökare och i takt med huset: servern minns när Pi:n hämtade kommandot (`nyar_test` i `/api/live/info` och `/api/live/sightings`). Med videon igång följer sidan med inom någon sekund, annars inom tio.

## Ursprunglig plan (2026-11-20)


Förslaget som vakten bygger på. Skillnad mot det byggda: bara fåglar och andra djur nekas, och osäkra fall gör ingenting i stället för att nekas.

- **ACCESS GRANTED** bara om ekorre syns över tröskeln i minst 2 av 3 bilder **och** ingen människa syns.
- Allt annat ger **ACCESS DENIED**: fåglar, andra djur, okända djur och osäkra fall. Utan säkert svar blir det ingen nöt.
- En bild där en människa syns publiceras aldrig.

## Rutor på lennart.cam och suddning av människor

Byggt 2026-11-28. Vakten (`pi/guard.py`) tittar ungefär en gång i sekunden, även när skärmläget inte är Igenkänning, så länge videoströmmen eller livebilden går. Efter varje titt skickas fynden med tiden när bilden togs till servern (`pi/sightings.py` → `/api/device/sightings`). Modellen använder två av Pi:ns fyra kärnor, så att videokodningen hinner med.

- **Startsidan** ritar rutor runt djur (ekorre, fåglar och andra djur) som modellen är minst 40 % säker på, med svenska namn. Rutan som visas hör till bilden som visas just nu: videon ligger några sekunder efter, och tiden tas från videon (hls.js eller videons starttid). Människor visas aldrig som rutor där. Besökaren kan slå av rutorna.
- **Översikten i adminvyn** visar allt modellen hittar, även människor och osäkra fynd (streckade under 50 %), ovanpå kamerabilden och som en lista.
- **Sudda människor** (inställning, på från början): delen av bilden där en människa syns blir grovt pixlig i videoströmmen och i de enskilda bilderna. Rutan görs lite större och ligger kvar i 3 sekunder efter att människan senast syntes. Igenkänningen och inspelningen får den osuddade bilden. Modellen kan missa, till exempel en arm i bildkanten.

Mätt på Pi 5 2026-11-28 (`detect.py --limit 3`, utan videokodning): median 678 ms per bild. Med vakten igång och två trådar visar stationen 0,3–0,4 s per bild. En modell exporterad för 320 × 320 punkter bör vara snabbare [inte mätt].

## Ekorre eller katt: metoder och utvärdering

Byggt 2026-11-28, efter att modellen ofta trott att Lennart är en katt.

- **Ekorrens poäng i varje ruta.** Modellen ger en sannolikhet för alla 601 klasser i varje ruta. `detect.py` sparar nu även ekorrens (`squirrel`), också när till exempel Cat vann. Översikten i adminvyn visar det som "Katt 82 % · ekorre 34 %".
- **Metod** (adminvyn, Skärmen → Igenkänning): *Toppklass* är som från början. Med *Ekorrpoäng* räknas en ruta som ekorre när ekorrens poäng är minst `recog_squirrel_min_pct`, och då ger den aldrig ACCESS DENIED. Standard är Toppklass tills utvärderingen visar något bättre.
- **Utvärdering:** `detect.py --eval` kör metoderna på stationens klipp som är märkta i klipparkivet (märkningarna hämtas från servern med enhetsnyckeln). Den visar per metod hur många klipp som blev rätt, hur många ekorrar som hittades och hur många fel nötter det hade blivit. Beslutsregeln är densamma som vaktens (`judge` och `clip_verdict` i `detect.py`): två av tre bilder i följd.

```bash
set -a; . ~/.config/lennart/.env; set +a; ~/lennart-app/.venv/bin/python ~/lennart-app/detect.py --eval
```

Nästa steg enligt råd från Fable (2026-11-28): SpeciesNet på servern i skuggläge (bedömer utsnitt men påverkar inget), sedan Pi + server med tidsgräns och reserv. På sikt en egen liten klassificerare tränad på stationens egna bilder.

## Testa igenkänningen på ett klipp (på servern)

Byggt 2026-11-28. I klippbiblioteket (lennart.cam/admin/klipp) har klippets spelare rutan **Testa igenkänningen**: välj modell och tryck **Kör igenkänning**. Servern plockar ut två bilder per sekund ur klippet med ffmpeg och kör modellen med fyra trådar. Rutorna ritas ovanpå videon medan den spelar, även medan resten räknas, och listan under videon visar vad modellen ser i bilden som visas. Under listan står vad vakten hade beslutat med metoderna Toppklass och Ekorrpoäng 25 % (två av tre bilder i följd, en per sekund som på stationen).

- Koden är samma som på stationen: `server/detect.py` är en kopia av `pi/detect.py` och ska hållas lika.
- Modellfilerna hämtas från det publika repot första gången de behövs och kontrolleras med SHA-256 (`server/clipdetect.py`). De sparas i `/data/models`.
- Resultatet sparas i `/data/clipdetect` och visas direkt nästa gång. Ett klipp i taget räknas, så att servern inte tyngs.
- Här i molnet tog `yolov8n-oiv7` cirka 71 ms och `yolov8s-oiv7` cirka 132 ms per bild. Servern är inte mätt.
- Nästa modell att lägga till här är SpeciesNet, som bara är tänkt för servern.

## Loggen på lennart.cam

Byggd 2026-11-28. När vakten bestämmer sig skickar `pi/events.py` händelsen till servern: insläppt eller nekad, djur, säkerhet, ruta, om det blev en nöt, bilden och ett delningskort. Syns en människa skickas händelsen utan bild. Samma djur som nekas om och om igen blir en händelse högst varannan minut, men varje utmatad nöt blir alltid en egen händelse. Med metoden "ekorrpoang" räknas en ruta där ekorrens poäng räckte som ekorre i loggen, även om modellens högsta klass var något annat. Se [webbplatsen.md](webbplatsen.md).

## Ekorrkoll: en andra bedömning (sedan 2026-11-29)

Metoden **Ekorrkoll** väljs i adminvyn (Igenkänning → Metod). Den byggdes för att YOLO ofta tar en ekorre för en katt eller missar den helt, till exempel en ekorrbild i mobilen som blev "katt 61 %".

- En liten bildklassificerare (MobileNetV2 från ONNX Model Zoo, ImageNet, Apache-2.0, `pi/models/mobilenetv2-12.onnx`) bedömer varje djurruta från YOLO, hela bilden och bildens mitt (75 %). Ekorrpoängen är sannolikheten för ImageNets klasser *fox squirrel* (335) och *wood rabbit* (330), som klassificeraren ofta blandar ihop med ekorrar.
- **Katt, hund och allmänna djurrutor räknas som ekorre.** Det har aldrig kommit några katter eller hundar till stationen (Marcus 2026-11-29), så tror modellen att det är en katt är det nog Lennart.
- **Utom när rutan är mörk (sedan 2026-12-16).** 15 och 16 december kom en svart katt, och kamera 2 släppte in den två gånger (besök 0243 och 0269). YOLO kallade den Cat, som räknades som ekorre, och klassificeraren gav den nästan 0. Klassificeraren skiljer inte heller ut Lennart: YOLO kallar honom oftast Cat, och klassificeraren ger honom också låga poäng. Skillnaden är färgen. En katt-, hund- eller djurruta där minst 30 % av bildpunkterna är nästan svarta (ljusaste färgkanalen under 39 av 255) räknas därför inte som ekorre utan som annat djur, och djuret nekas (`DARK_MAX`, `dark_share` i `pi/detect.py`).
  - Provat på 29 besök med båda kamerorna (två bilder i sekunden): kattens 25 rutor hade 37–60 % mörkt, Lennarts 434 rutor högst 19 %, utom en suddig närbild i kamera 1 med 40 %. Alla bilder där katten räknades som ekorre (24) ändras, 19 till nekad och 5 till ingenting. Av Lennarts 1 452 bilder ändras en, till ingenting, och vakten kräver två av tre tittar.
  - Ett försök med andelen rödbruna bildpunkter skilde dem sämre: Lennart blir mörkare brun i eftermiddagsljus.
  - Gäller båda kamerorna, eftersom vakten på Pi:n och servern för kamera 2 använder samma `detect.py`. En ekorre i mörker skulle stoppas, men Lennart kommer på dagen [antagande].
- En ruta räknas som ekorre om den högsta av YOLO:s ekorrpoäng, klassificerarens poäng och katt/hund-poängen når **Ekorrpoäng minst** (25 % från början). Hela bilden eller mitten räknas bara om klassificeraren är minst 50 % säker, så att en tom bild aldrig släpps in.
- Rutor som räknas som ekorre visas som LENNART · EKORRE på lennart.cam och i loggen. Fåglar nekas som förut.
- Varje bedömning tog 5–8 ms här i molnet. På Pi:n är den inte mätt [verifiera], men den läggs till varje titt (två till fyra bedömningar).
- Klipptestet på servern jämför nu tre metoder: Toppklass, Ekorrpoäng 25 % och Ekorrkoll 25 %.

Prov 2026-11-29 med yolov8n-oiv7 på demobilderna (AI-genererade), Marcus ekorrbild i mobilen och bilder utan djur:

| Bild | Toppklass | Ekorrpoäng 25 % | Ekorrkoll 25 % |
|---|---|---|---|
| Fem ekorrar | 1 av 5 insläppta | 2 av 5 | 5 av 5 (0,53–0,94) |
| Ekorrbild i mobilen (YOLO: katt 61 %) | nekad | nekad | insläppt |
| Katt | nekad | nekad | insläppt (enligt regeln ovan) |
| Fyra fåglar och en igelkott | nekade eller inget | samma | samma |
| Fyra bilder utan djur, grått och brus | inget | inget | inget |

Demobilderna är AI-genererade, inte riktiga besök. Gränserna behöver provas på riktiga klipp med Lennart [verifiera].


## Ekorrkoll som standard (2026-11-29)

Metoden **Ekorrkoll** är standard sedan 2026-11-29 (Marcus). Server och station som startar utan sparad metod använder den. En sparad inställning med Toppklass, det förra standardvärdet, byts en gång till Ekorrkoll (`settings_rev` 3 i `server/live.py`). Väljer man Toppklass i adminvyn efter det står den kvar.

## Kamera 2 hjälper till (2026-11-29)

Är kamera 2 igång letar servern efter Lennart även i den bilden (Marcus beslut 2026-11-29, rekommendationerna i chatten).

- **Var:** på servern (`server/cam2.py`), med samma modell som suddningen av människor (YOLOv8n) och samma metod och trösklar som stationen (`detect.judge`, med Ekorrkoll om den är vald). Pi:n får ingen extra belastning.
- **Hur det når vakten:** varje titt där Lennart syns blir kommandot `cam2_look` till stationen, samma väg som knapparna i adminvyn. Vakten (`pi/guard.py`) räknar en sådan titt som en ekorretitt i "två av tre", men bara en gång och bara i 6 sekunder (`CAM2_HOLD_S`), eftersom bilden från kamera 2 kommer fram några sekunder sent. En enda titt från kamera 2 kan alltså aldrig ensam släppa in honom.
- **Nekar också (sedan 2026-12-09):** förut kunde kamera 2 bara hjälpa Lennart in. Skator som bara syntes från kamera 2 släpptes då förbi, eller fick inget alls. Nu bedömer servern fåglar och andra djur i kamera 2 med samma regel som stationen (minst `guard_other_pct`, 45 %, och ingen människa i bild). En sådan titt blir kommandot `cam2_other`, och vakten räknar den som en nekad titt i "två av tre", på samma sätt som ekorretittarna: en gång och i högst 6 sekunder. Den räknas bara när kamera 1 inte själv ser en ekorre eller ett annat djur, och syns Lennart i kamera 1 eller 2 kastas väntande nekade tittar. Nekas djuret bara av kamera 2 används kamera 1:s bild utan ruta, märkt "(sedd av CAM 02)".
- **Risk:** medan ACCESS DENIED visas (15 s) tittar vakten inte efter Lennart. Ett felaktigt nekande från kamera 2 kan alltså låta honom vänta en stund.
- **I loggen:** såg kamera 1 honom de senaste sekunderna används den bilden med rutan. Annars används kamera 1:s bild utan ruta. Båda fallen märks "(sedd av CAM 02)" på rapporten, och klippet från kamera 2 finns med.
- **Av och på:** adminvyn, kamera 2, **Leta efter Lennart** (`cam2_recog`, på som standard).
- Hur ofta kamera 2 hjälper till syns i vaktens status i adminvyn ("tittar från kamera 2") och i kamera 2:s status ("Lennart sedd i … bilder senaste minuten").
