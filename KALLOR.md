# Källor, verktyg och hjälp

Allt som bidraget bygger på och som inte är Marcus eget arbete. Lägg till en rad i samma commit som du börjar använda något nytt. Grundinnehållet kommer från [HANDOFF-filen](docs/historik/HANDOFF-lennarts-matstation-projekt.md), avsnitt 8.

## AI-modeller och tjänster

| Namn | Används till | När | Länk |
|---|---|---|---|
| Claude (Anthropic) i claude.ai | All konstruktion av 3D-modellen, kod, analys och text i chatten om matstationen. 11–15 nov var modellen Claude Opus 5.5. Modell 27 okt–11 nov [osäkert]. | 2026-10-27–11-15 | https://claude.ai |
| Funktioner i claude.ai | Artifacts (publicerade sidor), Claude Docs (projektdokumentet), webbsökning och webbhämtning, minne, kodkörning i Linux-miljö, visning av bilder | 2026-10-27–11-15 | https://claude.ai |
| Claude Code (Anthropic), molnsession | Repo-uppsättning, deploy, Pi-guide, flytt av koden från HANDOFF, beslutsunderlag | 2026-11-15– | https://claude.ai/code |
| Higgsfield, via koppling i claude.ai | 12 demobilder till besöksliggaren med bildmodellen GPT Image 2.5 (`gpt_image_2_5`) | 2026-10-27 | https://higgsfield.ai |
| Higgsfield, via koppling i Claude Code | Trailerns klipp 1.4: släppet av nöten genererat med videomodellen Seedance 2.5 (`seedance_2_5`), med en ruta ur Marcus mobilklipp som första bild. Två prov med Kling 3.0 (`kling3_0`) användes inte. Ca 50 krediter. | 2026-11-17 | https://higgsfield.ai |
| Externt bildverktyg för konceptskisserna | Marcus genererade konceptbilder av huset. Claude skrev promptarna. Verktyg [osäkert vilket]. | 2026-10-27 | [osäkert] |
| ChatGPT (OpenAI) | Marcus genererade logotypen "Lennart.cam". Vilken bildmodell [osäkert]. | 2026-11-15 [verifiera] | https://chatgpt.com |
| Kopplingar i claude.ai: Notion och Gmail | Notion: tillfällig sida för att föra över demobilderna | 2026-10-27 | – |
| Bildigenkänning | *Beslutas, se [docs/beslut/bildigenkanning.md](docs/beslut/bildigenkanning.md)* | – | – |
| Claude Code (Anthropic), lokal session i Claude-appen på Windows | Hela trailern i `trailer/`: storyboard, 3D-scener i Blender via Python-skript, bearbetning av rösten, ljudmix, ljudeffekter, klippning och övergångar. Modellerna var Claude Fable 5.2 och Claude Opus 5.5. | 2026-11-14–11-16 | https://claude.ai/code |
| Whisper medium (OpenAI), i ggml-format via ffmpegs whisper-filter, lokalt på datorn | Tidsstämplad utskrift av Marcus röstinspelning, för att lägga replikerna på rätt klipp. Rösten lämnade aldrig datorn. | 2026-11-15 [verifiera] | https://github.com/ggml-org/whisper.cpp |
| Whisper medium (OpenAI) via faster-whisper (SYSTRAN, MIT), i Claude Code-molnsessionen | Kontroll 30/11 av var varje replik ligger i röstfilen "rost del 5-7", och av den färdiga filmens röst per scen. Modellen hämtades från Hugging Face (Systran/faster-whisper-medium). | 2026-11-30 | https://github.com/SYSTRAN/faster-whisper |
| Suno | Marcus gjorde musiken "System Online" till trailern | 2026-11-15 [verifiera] | https://suno.com |
| Higgsfield, modellen Seedance 2.5 (Bytedance) | AI-genererat videoklipp till 7.1 (30/11): en skata flyger in till stationen och hackar på luckan. Startbilden är en ruta ur Marcus riktiga klipp av Lennarts besök (huset tomt), så att miljö, kamera och vinkel är desamma som i 7.2. Två varianter genererades, 70 krediter var (140 krediter). Marcus valde variant B. **Klippet är inte en riktig händelse.** Skärmens ACCESS DENIED är inlagd i efterhand med `trailer/film/verktyg/skata_skarm.py`: textens form är tagen från den riktiga skärmens ACCESS GRANTED i Marcus klipp och färgad i stationens röda färg. Rösten säger "första riktiga besökaren" över klippet [Marcus beslut]. | 2026-11-30 | https://higgsfield.ai |

## Bibliotek och program

| Namn | Licens | Används till | Länk |
|---|---|---|---|
| manifold3d | Apache-2.0 [verifiera] | Solidgeometri för 3D-modellen | https://github.com/elalish/manifold |
| trimesh | MIT [verifiera] | Nät, STL och GLB | https://github.com/mikedh/trimesh |
| numpy | BSD-3-Clause [verifiera] | Beräkningar | https://numpy.org |
| shapely | BSD-3-Clause [verifiera] | Analys av lager och överhäng | https://github.com/shapely/shapely |
| rectpack | Apache-2.0 [verifiera] | Packa delar på byggplattor | https://github.com/secnot/rectpack |
| matplotlib | Matplotlib-licens (PSF-baserad) [verifiera] | TextPath för text i 3D, t.ex. "LENNART" och toleranstestets etiketter | https://matplotlib.org |
| Pillow | MIT-CMU (HPND) [verifiera] | Bilder. I trailerns 0.3 även ritningsbladet: måttlinjer, delnamn, DETALJ A och svepet (`trailer/film/verktyg/sim_kompositer.py`) | https://python-pillow.org |
| playwright med Chromium och SwiftShader | Apache-2.0 [verifiera] | Skärmdumpar och test av sidorna | https://playwright.dev |
| markdown (Python) | BSD-3-Clause [verifiera] | Projektdokumentet i förhandsgranskningen | https://github.com/Python-Markdown/markdown |
| pymeshfix | MIT [verifiera] | Provades 2026-11-13, förstörde geometrin och **användes inte** | https://github.com/pyvista/pymeshfix |
| three.js r128 | MIT | 3D i förhandsgranskningen och minihusen, från cdnjs.cloudflare.com | https://threejs.org |
| Bambu Studio | AGPL-3.0 [verifiera] | Skivning, gjord av Marcus | https://bambulab.com/en/download/studio |
| Blender | GPL | Planerat för trailern | https://www.blender.org |
| Python 3, standardbiblioteket | PSF-licens | Webbdelen (`server/app.py`) och heartbeat på Pi:n | https://www.python.org |
| Docker-avbildningen `python:3.12-slim` | PSF-licens och Debians licenser [verifiera] | Grund för webbdelens container i Coolify | https://hub.docker.com/_/python |
| picamera2 | BSD-2-Clause [verifiera] | Kameran på Pi:n | https://github.com/raspberrypi/picamera2 |
| libcamera | LGPL-2.1 [verifiera] | Kamerastacken under picamera2 | https://libcamera.org |
| spidev (py-spidev) | MIT [verifiera] | SPI till skärmen | https://github.com/doceme/py-spidev |
| gpiozero | BSD-3-Clause [verifiera] | Installerad. Provades för skärmens styrpinnar men valde fel GPIO-krets på Pi 5, så den används inte för skärmen. | https://gpiozero.readthedocs.io |
| lgpio | Unlicense [verifiera] | Styrpinnarna till skärmen (DC, RST, BL) på Pi 5 | https://abyz.me.uk/lg/py_lgpio.html |
| smbus (python3-smbus, från i2c-tools) eller smbus2 | GPL-2.0 resp. MIT [verifiera] | I2C till servokortet PCA9685 | https://i2c.wiki.kernel.org/index.php/I2C_Tools |
| Blender 5.2 | GPL-2.0-or-later [verifiera] | Alla 3D-scener i trailern, renderade med Cycles och EEVEE via Python-skript | https://www.blender.org |
| FFmpeg 9.0 (gyan.dev, full build) | GPL [verifiera] | Klippning, röstkedjan, ljudmix och Whisper-utskriften i trailern | https://ffmpeg.org |
| Liberation Mono Bold (Liberation Fonts 2.1.5, Red Hat/Google), samma fil som sajten använder (`server/static/fonts/`) | SIL Open Font License 1.1 (`trailer/film/fria-typsnitt/LICENSE-liberation.txt`) | Texterna i övervakningsvyn (CAM 01, CAM 02, klockslaget, REC) i `trailer/film/verktyg/overvakningsvy.py` | https://github.com/liberationfonts |
| Node.js | MIT [verifiera] | Byggskripten för ljudmix och arbetskopia i trailern | https://nodejs.org |
| MuJoCo 4.0.1 | Apache-2.0 [verifiera] | Nötterna i trailerns 0.3: doseringens egen simulering (`cad/plockskiva/sim` på grenen `claude/eloquent-bohr-2hy6eb`) körd över ett servoslag, utan omrörare, med `trailer/film/verktyg/plock_sim.py`. Simuleringen skrevs troligen mot en äldre version [verifiera]. | https://mujoco.org |
| scipy och networkx | BSD-3-Clause [verifiera] | Krävs av trimesh när simuleringen bygger doseringens geometri (0.3) | https://scipy.org, https://networkx.org |
| Blender 5.2.5 LTS för Linux | GPL-2.0-or-later [verifiera] | Trailerns 0.3 med plockskivan, renderad i en Claude Code-molnsession 2026-11-27 (Cycles på CPU) | https://www.blender.org |

## Typsnitt

| Namn | Licens | Används till | Länk |
|---|---|---|---|
| Bricolage Grotesque | SIL OFL 1.1 (licenstexten ligger i `server/static/fonts/`) | Webbsidorna. På lennart.cam ligger typsnittsfilen (latin) på servern, hämtad från Google Fonts 2026-11-15. | https://github.com/ateliertriay/bricolage |
| Special Elite (Astigmatic) | Apache-2.0 (licenstexten ligger i `server/static/fonts/`) | Stämplarna på webbsidorna. På lennart.cam ligger typsnittsfilen (latin) på servern, hämtad från Google Fonts 2026-11-15. | https://fonts.google.com/specimen/Special+Elite |
| DejaVu Sans | Bitstream Vera-licens / fri [verifiera] | Text i 3D-modellen och på skärmen i huset | https://dejavu-fonts.github.io |
| DejaVu Sans Mono Bold | Bitstream Vera-licens / fri [verifiera] | Måttangivelser, delnamn och ritningshuvudet i trailerns 0.3 (förslag SIM). Läses från systemets typsnitt, ligger inte i repot. | https://dejavu-fonts.github.io |
| Consolas, Segoe UI och Georgia (Microsoft) | Följer med Windows, får inte spridas [verifiera]. Ligger därför **inte** i repot, utan läses från datorns typsnittsmapp. | Texter i trailerns 3D-scener: etiketter, Claude-fönstret, skyltar | https://learn.microsoft.com/typography/fonts/windows_11_font_list |

## Verktyg och tjänster för drift

| Namn | Används till | Länk |
|---|---|---|
| GitHub och GitHub Actions | Kod, versionshistorik, automatisk deploy | https://github.com |
| GitHub Actions: `actions/checkout` | Hämtar koden i deploy-jobbet på Pi:n | https://github.com/actions/checkout |
| Coolify | Hosting av webbdelen | https://coolify.io |
| Cloudflare | DNS för lennart.cam | https://www.cloudflare.com |
| Raspberry Pi OS (Bookworm) | Operativsystem på Pi:n | https://www.raspberrypi.com/software/ |

## Hårdvara

| Namn | Används till |
|---|---|
| Bambu Lab X2D Combo med AMS 2 Pro | 3D-utskrift av huset |
| Raspberry Pi 5, Camera Module 3 Wide, Waveshare 2" skärm m.m. | Se [docs/hardvara.md](docs/hardvara.md) |

## Mått och webbkällor

- **PCA9685-register** i `pi/servo.py` (MODE1, PRESCALE, LED0_ON_L, frekvens 50 Hz): från NXP:s datablad för PCA9685 [verifiera länk].
- **ST7789-kommandon** i `pi/display.py`: från Sitronix datablad för ST7789 och Waveshares beskrivning av Pico-LCD-2 [verifiera länk].

- **Mått från standarder och datablad:** Raspberry Pi 5 och Camera Module 3 (hålmönster 21 × 12,5 mm), Waveshare 2" skärm för Pico (varianten med knappar) samt servomått för MG996R och MG90S. Alla ska kontrolleras mot de riktiga delarna.
- **Bambu Lab wiki:** filamentgrupper för munstyckena ("H2D filament config limit") och munstyckenas räckvidd.
- **Recensioner och specifikationer:** X2D:s byggvolym, 256 × 256 mm, och 235,5 mm med båda munstyckena.
- **Electrokits produktsidor.**
- **SweClockers tävlingsvillkor:** https://projekt.sweclockers.com/asus/villkor

## Lånade resurser (bilder, ljud, typsnitt, 3D-modeller, kodsnuttar)

**I 3D-modellen: inga.** Ekorr- och skatdekalerna, handen, huset och allt annat i 3D är ritat i kod av Claude. Inga bilder eller modeller från andra har använts i dem (HANDOFF, avsnitt 8).

**På webbsidan lennart.cam:**

| Resurs | Var | Ursprung |
|---|---|---|
| Logotypen "Lennart.cam" (pixelhus med ekorre och ACCESS GRANTED) | `server/static/logo.webp` | Genererad av Marcus med ChatGPT (OpenAI), 2026-11-15 [verifiera datum]. Bakgrunden gjordes genomskinlig och bilden beskars med `tools/logo_transparent.py`. |
| 12 demobilder till besöksliggaren | `server/static/demo/` | AI-genererade med Higgsfield (se ovan), tagna ur artefakten https://claude.ai/artifact/3Pf1zaveQGaKdFKwVuLrTc. Inga personer syns. |

**I trailern (`trailer/`):**

| Resurs | Var | Ursprung |
|---|---|---|
| Ljudeffekter: Kenney Interface Sounds och Impact Sounds | `trailer/film/ljud/kenney/` | Kenney, CC0 1.0 (licenstexten ligger i mapparna). Hämtade 2026-11-15. https://kenney.nl |
| Musiken "System Online" | `trailer/System Online.mp3` | Gjord av Marcus i Suno. Licens för spridning beror på abonnemanget [verifiera]. |
| Claude-logotypen i trailerns del 3 | Ritad i `trailer/film/akt_design.py` | Egen tolkning av Anthropics logotyp, ritad i kod. Om logotypen får användas så [verifiera]. |
| Videoklipp på Lennart | `trailer/PXL_*.mp4`, `trailer/1000007512.mp4`, `trailer/VID-20261114-WA0000~3.mp4` | Marcus mobilklipp. VID-klippet kom via WhatsApp, vem som filmade det [verifiera]. Marcus är den enda personen i bild. |
| Timelapse-klippen i utskriftsväggen (5.2–5.3) | `trailer/film/timelapse/*.mp4`, inbyggda med `trailer/film/akt_utskrift.py` | Åtta timelapse-klipp från 3D-skrivaren, 15–18/11, från Marcus. Troligen skrivarens inbyggda kamera [verifiera]. Inga personer i bild. |
| Klipp från bygget och skrivaren | `trailer/film/byggklipp/original/` (sju klipp, filmade 2026-11-22), inbyggda med `trailer/film/verktyg/byggklipp_6.py` (6.1–6.2) och som klipp 5.1 | Marcus klipp. Händer och armar syns. Vems händer, och om någon mer är med i bild, [verifiera]. |
| Klipp från bygget 28–29/11 | `trailer/film/byggklipp/bakom/` (lokalt, committas inte), inbyggda med `trailer/film/verktyg/bakom_kulisserna.py` (6.4), `skrivaren_51.py` (5.1), `akt_utskrift.py` (stora rutan i 5.2–5.3) och `byggklipp_6.py` (6.1–6.2) | Marcus klipp. Händer och armar syns. I `1000008151` (doseringstestet på hyllan, 6.4) står en person till höger; utsnittet är inzoomat så att personen inte syns i filmen. `1_all_24585` (kopplingar på kretskort, kortet uppe till vänster i 6.1) kom 29/11. Vem som filmade och vems händer [verifiera]. |
| Lennarts besök vid huset, 30/11 | `trailer/film/byggklipp/del7/lennart_20261130.mp4` (lokalt, committas inte; 100 s, 1280×720, 10 bilder/s, utan ljud), inbyggt med `trailer/film/verktyg/del7.py` i 7.2 (från 32,5 s) och 7.3 (från 12,5 s) | Marcus klipp av ett riktigt besök: Lennart vid huset, skärmen slår om till ACCESS GRANTED vid 35,9 s och luckan öppnas. Inga personer i bild. Vilken kamera som filmade [verifiera]. |
| Besöken på lennart.cam, 30/11 förmiddag | Händelseklippen från stationens två kameror, hämtade från den publika loggen (`https://lennart.cam/api/events` och `/media/e/<id>-cam1.mp4`, `-cam2.mp4`). Lagras lokalt i `trailer/film/byggklipp/lennartcam/` (committas inte). Satta i sajtens vy med `trailer/film/verktyg/overvakningsvy.py` | Marcus egna kameror: CAM 01 är stationens kamera i huset, CAM 02 kameran som filmar huset. Tre händelser där en person syns (cd30d6, e0a94a, e5447b) används inte. Besök 0023 kl. 09:40 (3d6125, CAM 02) är 7.2–7.3 i helbild, med exponeringen utjämnad (`trailer/film/verktyg/las_exponering.py`). |
| Släppet i slutet av klipp 1.4 | `trailer/film/higgsfield_14/`, inbyggt med `trailer/film/verktyg/fall_14.py` | AI-genererat med Higgsfield (Seedance 2.5), inte filmat. Från ruta 177 (ca 1 s före klippet till 2.1) är det inte mobilklippet utan en genererad fortsättning där Lennart öppnar tassarna och tappar nöten. I tilten tar en renderad nöt över. Bör märkas som rekonstruktion om tävlingen kräver det [verifiera]. |

## Hjälp från personer och AI-sessioner

| Vem/vad | Vilken hjälp | Datum |
|---|---|---|
| Claude, chatten om Lennarts matstation i claude.ai | Konstruktion, 3D-modell, förhandsgranskning, inköpslista, utskriftsråd. Se [HANDOFF](docs/historik/HANDOFF-lennarts-matstation-projekt.md). | 2026-10-27–11-15 |
| Claude Code, molnsession | Repo-struktur, deploy-uppsättning, Pi-guide, flytt av kod och dokument, beslutsunderlag för bildigenkänning | 2026-11-15 |
| Claude Code, molnsession | Valruta, demosida och grönt tema på lennart.cam, ny text på demosidan | 2026-11-15 |
| Behörig elektriker | *Planerat: elsäkerheten för utomhusström ska kontrolleras av en behörig person* | [osäkert] |
| Claude Code, lokal session i Claude-appen | Trailern: storyboard, 3D-scener, rösten, ljudmix, effekter, övergångar, flytt av filmprojektet till repot | 2026-11-14–11-16 |
| Claude Code, molnsession | Trailerns 0.3 med den nya doseringen (plockskivan): delarna ur `cad/plockskiva/asm`, nötsimuleringen, förslag på scenen (bland annat montering med röntgen och ritningsblad), 0.3 förlängd 3,6 s med delad röstreplik och flyttad musik | 2026-11-25–11-27 |
| Claude Code, molnsession | Tilläggsrepliken i 0.3 kalibrerad mot originalinspelningen (EQ och nivå). Ny scen 6.4 Bakom kulisserna av Marcus filmer från bygget, klippt på musikens slag, med kamerafönstret i 3D (`fonster_3d.py`: kartan med knappcellsbatterier, saxen och bubblan modellerade i Blender), med granskning av en underagent [verifiera modellnamn]. Nya byggklipp i sprängskissen (6.1–6.2, omrenderad), slicern och skrivaren i 5.1, tv-spelsklippet i 1.2. Ny röst för 5.1–7.3 inlagd och bearbetad, husmodellen v9 i sprängskissen med brevlådan och kuvertet, färggradering av alla inspelade klipp (`gradering.py`), utskriftsväggen omgjord med skrivarfilmen i stora rutan | 2026-11-28–11-29 |

## Samtycke för bilder med personer

| Bild/fil | Person (förnamn eller beskrivning) | Samtycke givet (datum, hur) |
|---|---|---|
| Trailerns del 1 (klipp 1.1, 1.2 och 1.4) och videorna `trailer/PXL_*.mp4`, `trailer/1000007512.mp4`, `trailer/VID-20261114-WA0000~3.mp4` | Marcus själv, den enda personen i bild | Ja, 2026-11-16, skriftligt i chatten med Claude Code |

Kontaktuppgifter till personerna skrivs **inte** här, eftersom repot är publikt.
