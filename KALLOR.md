# Källor, verktyg och hjälp

Allt som bidraget bygger på och som inte är Marcus eget arbete. Lägg till en rad i samma commit som du börjar använda något nytt. Grundinnehållet kommer från [HANDOFF-filen](docs/historik/HANDOFF-lennarts-matstation-projekt.md), avsnitt 8.

## AI-modeller och tjänster

| Namn | Används till | När | Länk |
|---|---|---|---|
| Claude (Anthropic) i claude.ai | All konstruktion av 3D-modellen, kod, analys och text i chatten om matstationen. 11–15 nov var modellen Claude Opus 5.5. Modell 27 okt–11 nov [osäkert]. | 2026-10-27–11-15 | https://claude.ai |
| Funktioner i claude.ai | Artifacts (publicerade sidor), Claude Docs (projektdokumentet), webbsökning och webbhämtning, minne, kodkörning i Linux-miljö, visning av bilder | 2026-10-27–11-15 | https://claude.ai |
| Claude Code (Anthropic), molnsession | Repo-uppsättning, deploy, Pi-guide, flytt av koden från HANDOFF, beslutsunderlag | 2026-11-15– | https://claude.ai/code |
| Higgsfield, via koppling i claude.ai | 12 demobilder till besöksliggaren med bildmodellen GPT Image 2.5 (`gpt_image_2_5`) | 2026-10-27 | https://higgsfield.ai |
| Higgsfield, via koppling i Claude Code | Kamerabilderna i delningsbilden och tävlingsbilden (`tools/og/cam1.jpg` och `cam2.jpg`) med bildmodellen GPT Image 2.6 (`gpt_image_2_6`). Referenser: friläggningar av Marcus två foton av Lennart (bara ekorren), Marcus foto av tv-vyn från uteplatsen och en rendering av 3D-modellen. CAM 02 gjordes om med ett montage där huset kommer direkt ur 3D-modellen som grund, så att proportionerna stämmer med det riktiga huset. Därefter byttes hyllan under huset mot den rektangulära betongpelare som huset står på, med gräsplattan hängande utanför. Åtta bilder genererades och två användes. Bilderna är alltså AI-genererade, inte riktiga bilder från stationen. | 2026-11-29 | https://higgsfield.ai |
| Externt bildverktyg för konceptskisserna | Marcus genererade konceptbilder av huset. Claude skrev promptarna. Verktyg [osäkert vilket]. | 2026-10-27 | [osäkert] |
| ChatGPT (OpenAI) | Marcus genererade logotypen "Lennart.cam". Vilken bildmodell [osäkert]. | 2026-11-15 [verifiera] | https://chatgpt.com |
| Kopplingar i claude.ai: Notion och Gmail | Notion: tillfällig sida för att föra över demobilderna | 2026-10-27 | – |
| Bildigenkänning | *Beslutas, se [docs/beslut/bildigenkanning.md](docs/beslut/bildigenkanning.md)* | – | – |

## Bibliotek och program

| Namn | Licens | Används till | Länk |
|---|---|---|---|
| manifold3d | Apache-2.0 [verifiera] | Solidgeometri för 3D-modellen | https://github.com/elalish/manifold |
| hls.js 1.7.4 (`hls.light.min.js`) | Apache-2.0 (licensfilen ligger bredvid: `server/static/hls.js-LICENSE.txt`) | Spelar livevideon (HLS) på startsidan i webbläsare som inte spelar HLS själva. Ligger på vår egen server, så besökarnas webbläsare kontaktar ingen tredje part. SHA-256 `482cccb3a224554f64d8c2cf0d335dba4a3819bdb726afbfddfe15de4c277d82`. | https://github.com/video-dev/hls.js |
| trimesh | MIT [verifiera] | Nät, STL och GLB | https://github.com/mikedh/trimesh |
| numpy | BSD-3-Clause [verifiera] | Beräkningar | https://numpy.org |
| shapely | BSD-3-Clause [verifiera] | Analys av lager och överhäng | https://github.com/shapely/shapely |
| rectpack | Apache-2.0 [verifiera] | Packa delar på byggplattor | https://github.com/secnot/rectpack |
| matplotlib | Matplotlib-licens (PSF-baserad) [verifiera] | TextPath för text i 3D, t.ex. "LENNART" och toleranstestets etiketter | https://matplotlib.org |
| Pillow | MIT-CMU (HPND) [verifiera] | Bilder. I Lennartfilmen skalas varje ruta med Pillow. | https://python-pillow.org |
| playwright med Chromium och SwiftShader | Apache-2.0 [verifiera] | Skärmdumpar och test av sidorna | https://playwright.dev |
| rembg med modellen isnet-general-use | rembg: MIT [verifiera]. Modellen (DIS/IS-Net): Apache-2.0 [verifiera] | Friläggning av Lennart och 3D-huset inför bildgenereringen. Kördes bara i Claude Codes arbetsmiljö, ligger inte i repot. | https://github.com/danielgatis/rembg |
| OpenCV (`opencv-python-headless`) | Apache-2.0 [verifiera] | Kantrensning av friläggningarna och retusch av tv-bilden inför bildgenereringen. Kördes bara i Claude Codes arbetsmiljö. | https://opencv.org |
| markdown (Python) | BSD-3-Clause [verifiera] | Projektdokumentet i förhandsgranskningen | https://github.com/Python-Markdown/markdown |
| pyflakes | MIT [verifiera] | Kontroll av Python-koden före commit, bland annat odefinierade namn. Används i Claude Code-sessionen, inte på Pi:n. Infört 2026-11-28 efter att Pi-programmet kraschat av en borttagen funktion. | https://github.com/PyCQA/pyflakes |
| pymeshfix | MIT [verifiera] | Provades 2026-11-13, förstörde geometrin och **användes inte** | https://github.com/pyvista/pymeshfix |
| three.js r128 | MIT | 3D i förhandsgranskningen och minihusen, från cdnjs.cloudflare.com | https://threejs.org |
| Bambu Studio | AGPL-3.0 [verifiera] | Skivning, gjord av Marcus | https://bambulab.com/en/download/studio |
| Blender | GPL | Planerat för trailern | https://www.blender.org |
| YouTube | Tjänst, YouTubes villkor | Trailern ligger på YouTube (publicerad av Marcus, länkad 2026-11-30) och visas på Om Lennart via youtube-nocookie.com först när besökaren trycker på play. Stillbilden `server/static/trailer-poster.jpg` är YouTubes förhandsbild av Marcus egen film. | https://youtu.be/sU3NMdMlPzM |
| Python 3, standardbiblioteket | PSF-licens | Webbdelen (`server/app.py`) och heartbeat på Pi:n | https://www.python.org |
| Docker-avbildningen `python:3.12-slim` | PSF-licens och Debians licenser [verifiera] | Grund för webbdelens container i Coolify | https://hub.docker.com/_/python |
| picamera2 | BSD-2-Clause [verifiera] | Kameran på Pi:n | https://github.com/raspberrypi/picamera2 |
| libcamera | LGPL-2.1 [verifiera] | Kamerastacken under picamera2 | https://libcamera.org |
| spidev (py-spidev) | MIT [verifiera] | SPI till skärmen | https://github.com/doceme/py-spidev |
| gpiozero | BSD-3-Clause [verifiera] | Installerad. Provades för skärmens styrpinnar men valde fel GPIO-krets på Pi 5, så den används inte för skärmen. | https://gpiozero.readthedocs.io |
| lgpio | Unlicense [verifiera] | Styrpinnarna till skärmen (DC, RST, BL) på Pi 5 | https://abyz.me.uk/lg/py_lgpio.html |
| ffmpeg | LGPL-2.1 eller senare, GPL-2.0 eller senare när det byggts med GPL-delar som libx264 (Debians paket gör det) [verifiera] | Gör MP4-filer av kamerabilderna vid inspelning på Pi:n. Används även för att skapa testklipp under utvecklingen, och för att avkoda klippen och koda Lennartfilmen (`tools/lennartfilm.py`). | https://ffmpeg.org |
| x264 (libx264) | GPL-2.0 eller senare [verifiera] | H.264-kodningen i ffmpeg | https://www.videolan.org/developers/x264.html |
| smbus (python3-smbus, från i2c-tools) eller smbus2 | GPL-2.0 resp. MIT [verifiera] | I2C till servokortet PCA9685 | https://i2c.wiki.kernel.org/index.php/I2C_Tools |

## Typsnitt

| Namn | Licens | Används till | Länk |
|---|---|---|---|
| Bricolage Grotesque | SIL OFL 1.1 (licenstexten ligger i `server/static/fonts/`) | Webbsidorna. På lennart.cam ligger typsnittsfilen (latin) på servern, hämtad från Google Fonts 2026-11-15. | https://github.com/ateliertriay/bricolage |
| Special Elite (Astigmatic) | Apache-2.0 (licenstexten ligger i `server/static/fonts/`) | Stämplarna på webbsidorna. På lennart.cam ligger typsnittsfilen (latin) på servern, hämtad från Google Fonts 2026-11-15. | https://fonts.google.com/specimen/Special+Elite |
| DejaVu Sans | Bitstream Vera-licens / fri [verifiera] | Text i 3D-modellen och på skärmen i huset | https://dejavu-fonts.github.io |
| Liberation Mono Bold och Regular (Liberation Fonts 2.1.5) | SIL OFL 1.1 (licenstexten ligger i `pi/fonts/` och `server/static/fonts/`) | ACCESS GRANTED, ACCESS DENIED (Bold) och VÄNTAR PÅ BESÖKARE… (Regular) på skärmen i huset, som i filmtrailern. Regular lades till 2026-11-28. Filen kopierades 2026-11-27 ur Debianpaketet `fonts-liberation` och ligger i `pi/fonts/`, så att inget behöver installeras på Pi:n. Sedan 2026-11-28 även på webbplatsen och i delningskorten: nedbantad till latinska tecken som woff2 (`server/static/fonts/liberation-mono-*-latin.woff2`). | https://github.com/liberationfonts |
| three.js r128 (`server/static/vendor/three.r128.min.js.gz`) | MIT (licensfilen ligger bredvid: `three-LICENSE.txt`) | Visar huset i 3D på sidan Om Lennart. Hämtad från cdnjs 2026-11-29, samma version som förhandsgranskningen. Ligger på vår egen server, gzip-komprimerad. SHA-256 för den okomprimerade filen `9274bbcec8d96168626c732b5d31c775aa8cfb7eaa0599bec0c175908a2c1ce2`. | https://github.com/mrdoob/three.js |
| 3D-modellen version 9 (`server/static/model/`) | Eget arbete (byggd med Claude i claude.ai) | Huset i 3D på Om Lennart. Gjord med `tools/house_model.py` ur förhandsgranskningen https://claude.ai/artifact/9LQD4NfnbhvxCEfwnb7qiV, läst 2026-11-29. | – |
| Solekvationen (förenklad, som NOAA:s) | Allmän kunskap | Soluppgång och solnedgång i briefingen (`sun_times` i `server/events.py`). | https://en.wikipedia.org/wiki/Sunrise_equation |
| fontTools 4.69.1 (med brotli) | MIT [verifiera] | `pyftsubset` banade ned Liberation Mono till woff2 för webbplatsen, 2026-11-28. Kördes i molnsessionen, finns inte i repot. | https://github.com/fonttools/fonttools |
| Courier Prime | SIL OFL 1.1 [verifiera] | Bara i de tre konceptskisserna för startsidan (designduk i claude.ai, 2026-11-28), hämtad från Google Fonts. Används inte på sajten. | https://fonts.google.com/specimen/Courier+Prime |

## Verktyg och tjänster för drift

| Namn | Används till | Länk |
|---|---|---|
| GitHub och GitHub Actions | Kod, versionshistorik, automatisk deploy | https://github.com |
| GitHub Actions: `actions/checkout` | Hämtar koden i deploy-jobbet på Pi:n | https://github.com/actions/checkout |
| Coolify | Hosting av webbdelen | https://coolify.io |
| Cloudflare | DNS för lennart.cam | https://www.cloudflare.com |
| Raspberry Pi OS (Bookworm) | Operativsystem på Pi:n | https://www.raspberrypi.com/software/ |
| NetworkManager och `nmcli` (GPL-2.0-or-later) | Wifi i adminvyn: visa nätet, sparade nät och nät i närheten, lägga till och ta bort nät (`pi/wifi.py`). Ingår i Raspberry Pi OS. | https://networkmanager.dev |
| polkit (LGPL-2.0-or-later) | Regel som låter stationens konto ändra wifi utan `sudo` (docs/SETUP-PI.md, steg 7b). Ingår i Raspberry Pi OS. | https://github.com/polkit-org/polkit |
| systemd (LGPL-2.1-or-later) | Tjänsterna på Pi:n, omstart av GitHub-runnern, och `systemctl show` för runnerns status (`pi/runner.py`). Ingår i Raspberry Pi OS. | https://systemd.io |

## Hårdvara

| Namn | Används till |
|---|---|
| Bambu Lab X2D Combo med AMS 2 Pro | 3D-utskrift av huset |
| Raspberry Pi 5, Camera Module 3 Wide, Waveshare 2" skärm m.m. | Se [docs/hardvara.md](docs/hardvara.md) |

## Mått och webbkällor

- **PCA9685-register** i `pi/servo.py` (MODE1, PRESCALE, LED0_ON_L, frekvens 50 Hz): från NXP:s datablad för PCA9685 [verifiera länk].
- **ST7789-kommandon** i `pi/display.py`: från Sitronix datablad för ST7789 och Waveshares beskrivning av Pico-LCD-2 [verifiera länk].
- **YOLOv8n tränad på Open Images V7** (`yolov8n-oiv7`), Ultralytics, [docs](https://docs.ultralytics.com/datasets/detect/open-images-v7/). Licens: AGPL-3.0. Exporterad till ONNX och inlagd som `pi/models/yolov8n-oiv7.onnx` 2026-11-20, se [docs/igenkanning.md](docs/igenkanning.md).
- **YOLOv8s tränad på Open Images V7** (`yolov8s-oiv7`), Ultralytics, samma källa och licens (AGPL-3.0). Större än n-modellen. Exporterad till ONNX och inlagd som `pi/models/yolov8s-oiv7.onnx` 2026-11-28, så att den kan väljas i adminvyn och jämföras med `detect.py --eval`.
- **Open Images V7** (Google), som modellen är tränad på, [webbplats](https://storage.googleapis.com/openimages/web/factsfigures_v7.html). Licens: annoteringarna CC BY 4.0, bilderna listade som CC BY 2.0.
- **MobileNetV2 1.0 (fp32), ONNX Model Zoo** (`mobilenetv2-12.onnx`, tränad på ImageNet, ursprungligen MXNet/GluonCV), [ONNX Model Zoo](https://github.com/onnx/models/tree/main/validated/vision/classification/mobilenet). Licens: Apache-2.0 (enligt modellsidan och repots LICENSE, läst 2026-11-29). Hämtad 2026-11-29 och inlagd som `pi/models/mobilenetv2-12.onnx` (14,0 MB), SHA-256 `c0c3f76d93fa3fd6580652a45618618a220fced18babf65774ed169de0432ad5`. Används som Ekorrkoll, en andra bedömning av ekorrar, se [docs/igenkanning.md](docs/igenkanning.md).
- **ONNX Runtime** (Microsoft), kör modellen på Pi:n och, sedan 2026-11-28, på servern när igenkänningen testas på klipp (onnxruntime 1.32.0, numpy 2.5.5 och Pillow 13.0.0 i serverns container, ffmpeg från Debian), [GitHub](https://github.com/microsoft/onnxruntime). Licens: MIT.
- **Ultralytics** 8.4.216 (AGPL-3.0), **PyTorch** 2.15.0 (BSD-3-Clause), **onnx** 1.23.2 (Apache-2.0) och **onnxslim** 0.1.99 (MIT): användes bara för att exportera modellen till ONNX, i molnet. Finns inte på Pi:n.
- **AI-hjälp 2026-11-28:** en rådgivare med modellen Claude Fable granskade nockbjälkens utskriftsriktning och utformning (`tools/nockbjalke.py`). Råden om utskrift, lim och avfasad nock följdes.
- **AI-hjälp 2026-11-20:** en hjälpagent i Claude Code-sessionen sökte fram underlag om modeller för lokal igenkänning ([docs/beslut/bildigenkanning-modeller.md](docs/beslut/bildigenkanning-modeller.md)). Inga modeller eller data har lagts in än. De förs in här med licens när de väljs.
- **Pico-LCD-2, ström och SPI-stift:** [Waveshares wiki](https://www.waveshare.com/wiki/Pico-LCD-2), via sökresultat 2026-11-20 (sidan stänger ute automatiska anrop). Uppgifter: styrkrets ST7789VW, VCC till VSYS, 2,6–5,5 V, DIN = GP11, CLK = GP10, CS = GP9.

- **Mått från standarder och datablad:** Raspberry Pi 5 och Camera Module 3 (hålmönster 21 × 12,5 mm), Waveshare 2" skärm för Pico (varianten med knappar) samt servomått för MG996R och MG90S. Alla ska kontrolleras mot de riktiga delarna.
- **Bambu Lab wiki:** filamentgrupper för munstyckena ("H2D filament config limit") och munstyckenas räckvidd.
- **Recensioner och specifikationer:** X2D:s byggvolym, 256 × 256 mm, och 235,5 mm med båda munstyckena.
- **Electrokits produktsidor.**
- **Luckservot Waveshare WP90** (digitalt mikroservo, kugghjul i metall/kopparlegering, 2,3 kg·cm vid 6 V, 23,3 × 12,1 × 25,5 mm enligt säljaren, ingen IP-klass angiven): köpt av Marcus hos [Electrokit](https://www.electrokit.com/digitalt-mikro-servo-2.3kg-0.1s-metall) och monterat 2026-12-08 i stället för MG90S, som slutade fungera 2026-12-03. Hållarmått och axelhöjd mot MG90S är inte kontrollerade [verifiera].
- **SweClockers tävlingsvillkor:** https://projekt.sweclockers.com/asus/villkor

## Lånade resurser (bilder, ljud, typsnitt, 3D-modeller, kodsnuttar)

**I 3D-modellen: inga.** Ekorr- och skatdekalerna, handen, huset och allt annat i 3D är ritat i kod av Claude. Inga bilder eller modeller från andra har använts i dem (HANDOFF, avsnitt 8).

**På webbsidan lennart.cam:**

| Resurs | Var | Ursprung |
|---|---|---|
| Logotypen "Lennart.cam" (pixelhus med ekorre och ACCESS GRANTED) | `server/static/logo.webp` | Genererad av Marcus med ChatGPT (OpenAI), 2026-11-15 [verifiera datum]. Bakgrunden gjordes genomskinlig och bilden beskars med `tools/logo_transparent.py`. |
| 12 demobilder till besöksliggaren | `server/static/demo/` | AI-genererade med Higgsfield (se ovan), tagna ur artefakten https://claude.ai/artifact/3Pf1zaveQGaKdFKwVuLrTc. Inga personer syns. |
| Delningsbilden och tävlingsbilden | `server/static/og/lennart-sv.jpg` och `lennart-en.jpg`, underlag i `tools/og/` | Text, rutor och skärm ritas av `tools/og/og.html`. CAM 01-bilden (`cam1.jpg`) är AI-genererad med Higgsfield (se ovan) utifrån Marcus egna foton. CAM 02-bilden (`cam2.jpg`) är sedan 2026-11-30 en riktig bild från kamera 2, med Lennart på huset. Inga personer syns. |
| Två foton av Lennart (inomhus, framifrån och i profil) | Används bara som referens, finns inte i repot | Tagna av Marcus. Datum [verifiera]. Om de togs före 16 okt 2026 ska de även stå i FORE-TAVLINGEN.md. I originalen syns Marcus ben, men bara ekorren frilades och användes. |
| Foto av tv-vyn med livebilden från uteplatsen | Används bara som referens, finns inte i repot | Taget av Marcus när stationen var live, november 2026 [verifiera datum]. Inga personer syns. |

**I Lennartfilmen (`tools/lennartfilm.py`, 2026-12-09):**

| Resurs | Var | Ursprung |
|---|---|---|
| Besöksklippen från kamera 1 och 2 | Hämtas från lennart.cam av skriptet, finns inte i repot | Stationens egna klipp. Besöken b0b67570685348fd, 3d61256d36036fc4 "Lennart (2 nötter)" och 5b07fc064de8fb4d (taket) valdes av Marcus, övriga automatiskt (se skriptet). I tävlingsversionen börjar filmen med b0b67570 och slutar med "Lennart (2 nötter)"; i Reddit-versionen börjar och slutar den med "Lennart (2 nötter)", så att filmen loopar. Alla klipp färgbehandlas i skriptet: vitbalans efter väggen bakom huset, S-kurva, mättnad och vinjett i helskärm. Alla klipp gicks igenom bild för bild (varannan sekund) och klipp där en människa syns någon gång används inte. |
| Fågelsång: "Birdsong mild sunny day" av stephan (2007-04-17) | Hämtas av skriptet, finns inte i repot | Public domain, från pdsounds.org via Wikimedia Commons: https://commons.wikimedia.org/wiki/File:Birdsong_mild_sunny_day.ogg (läst 2026-12-09). Filmen använder ljudets början (lika lång som filmen; i Reddit-versionen blandas även de följande 1,5 sekunderna in i början, så att ljudet loopar utan skarv), med mullret under 150 Hz bortfiltrerat, diskanten sänkt 6 dB från 3,5 kHz, allt över 9 kHz bortfiltrerat och ljudnivån normaliserad till −24 LUFS. |

## Hjälp från personer och AI-sessioner

| Vem/vad | Vilken hjälp | Datum |
|---|---|---|
| Claude, chatten om Lennarts matstation i claude.ai | Konstruktion, 3D-modell, förhandsgranskning, inköpslista, utskriftsråd. Se [HANDOFF](docs/historik/HANDOFF-lennarts-matstation-projekt.md). | 2026-10-27–11-15 |
| Claude Code, molnsession | Repo-struktur, deploy-uppsättning, Pi-guide, flytt av kod och dokument, beslutsunderlag för bildigenkänning | 2026-11-15 |
| Claude Code, molnsession | Valruta, demosida och grönt tema på lennart.cam, ny text på demosidan | 2026-11-15 |
| Claude Code, molnsession | Livebild, adminvy, rotation, servostyrning | 2026-11-15 |
| Claude Code, molnsession | Inspelning vid rörelse på Pi:n, klipparkiv med märkning i adminvyn | 2026-11-18 |
| Claude Code, molnsession | Felsökning av plockskivan: utfallet och vinkeln analyserade i modellen, plockskiva med hål Ø 28 mm (`tools/plockskiva_hal28.py`), ny standardvinkel | 2026-11-27 |
| Claude Code, molnsession | Klipp till varje händelse, förbättringar av sajten, vakten två av tre, Ekorrkoll som standard, ny delningsbild och tävlingsbild | 2026-11-29 |
| Claude Code, molnsession | Lennartfilmen: 30 s video av besöksklippen med båda kamerorna, rutnät med 64 besök och fågelsång (`tools/lennartfilm.py`), samt en loopande version för Reddit (30 s) | 2026-12-09 |
| Behörig elektriker | *Planerat: elsäkerheten för utomhusström ska kontrolleras av en behörig person* | [osäkert] |

## Samtycke för bilder med personer

| Bild/fil | Person (förnamn eller beskrivning) | Samtycke givet (datum, hur) |
|---|---|---|
| Livevideon och kamerabilderna från stationen (människor suddas automatiskt; bilder i loggen där en människa syns publiceras inte) | Marcus | Marcus själv, 2026-11-29 i chatten med Claude |
| Samma som ovan | Marcus flickvän | Enligt Marcus i chatten 2026-11-29: hon är införstådd och okej med det. Samtycket är förmedlat av Marcus, inte givet direkt [verifiera vid behov] |

Kontaktuppgifter till personerna skrivs **inte** här, eftersom repot är publikt.
