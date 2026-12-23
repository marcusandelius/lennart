# Kamera 2: en webbkamera från en annan vinkel

Byggd 2026-11-29. En dator med webbkamera (en laptop eller mini-dator med USB-kamera) filmar matstationen från en annan vinkel. Den behöver ingen app, bara en aktuell webbläsare (Chrome, Edge eller Firefox).

## Koppla datorn

1. Adminvyn → **Video** → **Kamera 2** → **Koppla en dator** → **Skapa kopplingslänk**. Länken visas bara en gång.
2. Öppna länken på kameradatorn och tillåt kameran. Välj kamera i listan och tryck **Starta**.
3. Låt fönstret vara öppet. Stäng av viloläget i datorns energiinställningar, så att den inte somnar. Sidan ber webbläsaren hålla skärmen tänd, men det beror på datorn.

**Om fliken dör (2026-12-09).** Fliken på Marcus MacBook blev grå efter några timmar. Troligen fastnade en uppladdning, och videobitarna samlades i minnet tills Chrome stängde fliken [osäkert]. Sidan har nu tre skydd:
- varje uppladdning har en tidsgräns på 15 s;
- kön får vara högst 15 bitar (30 s). Blir den längre börjar strömmen om, och de gamla bitarna kastas;
- en vakthund startar om strömmen om inget gått iväg på en minut, och laddar om hela sidan efter tre minuter, men bara när servern svarar.

På en Mac hjälper det också att ha laddaren i och locket öppet. Slå också på "Förhindra automatisk vila på nätadapter när skärmen är av" under Batteri. I Chrome, under Prestanda, lägger du till lennart.cam i "Låt alltid dessa webbplatser vara aktiva". Ge fliken ett eget fönster som syns.

**Fliken kraschar ändå (2026-12-10).** Fliken blev grå igen 2026-12-10 trots skydden ovan. En grå flik har kraschat, och då körs ingen kod i den, så sidans vakthund kan inte ladda om den. Därför finns en vakt utanför webbläsaren: `deploy/mac/kamera2-vakt.sh`, som macOS kör varje minut med launchd (`deploy/mac/se.lennart.kamera2-vakt.plist`).

- Vakten frågar `https://lennart.cam/api/cam2/alive` om kamera 2 ger bild. Svaret är bara `{"connected": true}` eller `false`, och frågan räknas inte som besökare.
- Sedan 2026-12-11 svarar servern `true` bara om bitarna också blir bild: servern ska ha gjort en färdig bit med bild den senaste minuten (`Cam2.producing`, `PRODUCING_S`). Förut räckte det att bitar kom fram. 2026-12-11 kl. 14.56 började sidan om strömmen men skickade sedan bitar utan bild i över en timme. Livebilden stod still, och vakten reagerade inte. Samma kontroll avgör nu om kamera 2 visas i hörnet på startsidan, så att besökarna inte ser en frusen ruta.
- Har kamera 2 inte gett bild på 4 minuter laddar den om fliken med lennart.cam/kamera2 i Chrome, med AppleScript (`osascript`). Fliken startar sändningen själv, eftersom den kommer ihåg att den sände.
- Den gör ingenting om nätet är borta, om Chrome inte är igång eller om ingen sådan flik finns. Efter en omladdning väntar den minst 10 minuter. Den har inga lösenord och skickar inget till servern.
- Den skriver vad den gjort i `~/Library/Logs/lennart-kamera2-vakt.log`.

Läggs in på MacBooken (Marcus gör det, ett steg i taget):
1. Kopiera skriptet till `~/.lennart/kamera2-vakt.sh` och gör det körbart (`chmod +x`).
2. Kopiera plist-filen till `~/Library/LaunchAgents/` och starta den med `launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/se.lennart.kamera2-vakt.plist`.
3. Provkör en omladdning: `touch ~/.lennart/testa`. Inom en minut laddas fliken om, och macOS frågar om lov att styra Google Chrome. Svara Tillåt. Utan det lovet kan vakten inte ladda om fliken.
4. Kontrollera loggen: `cat ~/Library/Logs/lennart-kamera2-vakt.log`.

Stängs vakten av: `launchctl bootout gui/$(id -u)/se.lennart.kamera2-vakt`.

**Orsaken till kraschen (mätt 2026-12-10).** Sidan skickar rörelsenivån till servern en gång i sekunden och bitarna varannan sekund, men läste aldrig svaren. Då höll Chrome kvar varje anrop, och fliken växte i minnet. Mätt i headless Chromium på Linux med en låtsaskamera i 720p: den gamla sidan växte från 968 till 1 011 MB på 28 minuter (ungefär 90 MB i timmen), och sidan som läser svaren låg kvar på 966–972 MB. Med rörelsekollen avstängd växte minnet inte heller. Nu läses varje svar till slut. Om Chrome på Marcus Mac beter sig likadant är inte mätt [osäkert], så vakten på MacBooken finns kvar som skydd.

**Kamera 2 borta i några minuter efter en omstart av strömmen (rättat 2026-12-17).** När strömmen började om (efter en deploy, när servern bad om det, eller när kön blev för lång) stoppade sidan den gamla inspelaren och startade en ny. Den gamla lämnar sin sista bit först efteråt, och den biten fick nummer 0 i den nya strömmen. Den saknar filens början, så ffmpeg kunde inte läsa strömmen (`EBML header parsing failed`). Servern bad om en ny omstart, och samma sak hände igen. Sidan visade SÄNDER och förhandsbilden hela tiden, men servern fick ingen bild förrän vakten på Macen laddade om fliken efter 4–6 minuter. Så var det 2026-12-17 kl. 00.47–00.51 och kl. 00.55–01.01, efter deployen. Nu har varje inspelare sin egen ström och sina egna nummer, och bitar från en stoppad inspelare kastas (`startRecorder` i `server/kamera2.html`). Provat i headless Chromium med en låtsaskamera mot en lokal server: med den gamla sidan fastnade strömmen redan efter andra omstarten, med den nya kom bilden tillbaka inom 12 s efter var och en av tre omstarter.

Länken ger bara rätt att skicka bild och rörelse, inte att styra stationen eller ändra inställningar. Servern sparar bara kodens kontrollsumma (SHA-256). **Återkalla** stänger av kamera 2 direkt, och en ny länk ersätter den gamla.

Sidan kommer ihåg kopplingen och kameran. Den startar själv igen när den laddas om, och **laddar om sig själv när lennart.cam får en ny version**, så att datorn aldrig behöver röras efter en uppdatering. Ändrade inställningar (rörelsegränsen) hämtas var 30:e sekund.

## Hur det fungerar

- Webbläsaren filmar med `MediaRecorder` (WebM, helst VP8) och skickar en bit varannan sekund till `/api/cam2/chunk`. Bitarna hör ihop till en obruten ström.
- Servern skickar dem i ordning till ffmpeg, som vrider bilden (inställningen **Vridning**), kodar om till H.264 med 10 bilder per sekund och skriver HLS-bitar på 2 s, samma sorts video som huvudkameran (`server/cam2.py`). De senaste tio minuterna sparas i `/data/cam2/hls`.
- Byts vridningen ber servern sidan börja om strömmen, eftersom ffmpeg behöver strömmens början.
- **Bild i bilden (PiP):** i Kontrollrum och, när inställningen **Visa kamera 2 publikt** är på, på startsidan. Kamera 2 syns som en liten bild uppe till höger när den sänder. Ett klick byter vinkel: kamera 2 blir stor och kamera 1 visas som en liten bild som ritas av från huvudbilden. AI-rutorna gäller bara kamera 1 och döljs när kamera 2 är stor. Besökare kan dölja den lilla bilden.

## Klipp

- **Med stationen** (inställning, på): när stationen laddar upp ett klipp klipper servern ut samma tid ur kamera 2:s buffert, med 4 s före och 3 s efter, och parar ihop klippen. I klippbiblioteket finns då knappen **Visa kamera 2** och tillbaka **Visa stationens vinkel**. Laddar stationen upp klippet mer än tio minuter efter inspelningen (till exempel efter ett nätavbrott) finns tiden inte kvar i bufferten, och då blir det inget klipp från kamera 2.
- **Vid egen rörelse** (inställning, på): sidan jämför små bilder (64 × 36 punkter) fyra gånger i sekunden. När andelen ändrade punkter går över **Rörelsegränsen** två gånger i rad börjar ett klipp, och det slutar efter 5 s utan rörelse (högst 120 s).
- Tiderna i bufferten är serverns klocka när en bit blev klar, alltså lite efter att bilden togs. Därför marginalerna.

## Klippbiblioteket rensas efter 48 timmar (2026-12-09)

Klipp i klippbiblioteket raderas 48 timmar efter inspelningen (`clips.prune_old`, körs var 30:e minut). Undantaget är klipp som sparats med **Spara klipp** i klippets spelare. Ett sparat klipp sparar också sin andra vinkel. Filtret **Sparade** visar dem. Märkta klipp raderas också om de inte sparats, så spara de klipp som ska användas för att testa igenkänningen.

Första gången rensningen finns på servern börjar den först efter 24 timmar, så att det finns tid att spara (`.rensning-fran` i klippmappen, visas överst på sidan).

Loggen på lennart.cam rörs inte. Dess klipp och bilder är egna kopior i `/data/events`.

## Stationens uppladdning av klipp (rättad 2026-12-17)

Stationen sparar varje klipp på Pi:n och laddar sedan upp dem ett i taget till klippbiblioteket (`ClipUploader` i `pi/recorder.py`). 2026-12-17 låg 251 klipp i kön, och bara 46 av 297 klipp sedan start hade laddats upp. Uppladdningstråden hade dött utan att säga något: städningen räknade ihop filernas storlek, och om inspelningen samtidigt bytte namn på en fil (`.mp4.part` till `.mp4`, `.json.tmp` till `.json`) gav det `FileNotFoundError`, som ingen fångade. Därefter laddades inget upp förrän stationen startade om. Nu:

- tål städningen att en fil försvinner;
- kan tråden inte dö: ett oväntat fel visas i kontrollrummet (*Uppladdningen stannade: …*) och tråden försöker igen efter en minut;
- laddas klipp som är äldre än 48 timmar inte upp, eftersom servern raderar dem ändå (`KEEP_HOURS`). De märks som klara och städas bort först när utrymmet behövs.

Provat med en låtsad uppladdning i en tillfällig klippmapp. Samma dag gick stationens uppkoppling ner flera gånger (namnuppslagningen av lennart.cam misslyckades, livebilden stannade i upp till fem minuter). Efter att Marcus flyttat routern tog uppladdningen av livebilden 11–12 % av realtid i stället för 50–134 %, och inga bitar kastades.

## Kamera 2 i takt med kamera 1 (rättat 2026-12-23)

Besöken 23 december visade kamera 2 cirka 11 s efter kamera 1 (till exempel besök 0358). Rörelsen i båda klippen jämfördes bild för bild, och förskjutningen var 11,0 s i varje besök den förmiddagen. Den 19 och 21 december var den under 1 s.

Orsaken var klockslagen i kamera 2:s HLS-lista. ffmpeg räknar fram dem från när strömmen började plus bitarnas längd, i stället för att läsa klockan när biten är klar. Efter åtta timmar i samma ström låg klockslagen cirka 11 s före verkligheten: en ny bit dök upp i listan 11 s innan dess klockslag. Klippen klipps ut efter klockslagen, så de fick bilder från 11 s senare än kamera 1.

Nu används när biten skrevs klart (filens ändringstid), om den är tidigare än ffmpegs klockslag (`segments()` i `server/cam2.py`). Livevyn får samma klockslag (`live_playlist()`). `CAM2_LAG_S` (4,8 s) gäller som förut: med en ny bit klar vid tid T togs bilden i bitens början ungefär vid T − 4,8 s. Det stämmer med mätningen 23 december (4,5 s). Besöken och klippen från strömmen med det glidna klockslaget (23 december ca kl. 05.10 till deployen strax efter kl. 13) rättades i efterhand: kamera 2:s starttid flyttades 11 s bakåt en gång (`CAM2_DRIFT_FIX` i `server/events.py`, märkt `drift` i besöken och `drift_s` i klippen). Kamera 2:s bild i kortets hörn gjordes om ur klippet. Inga klipp togs bort.

## Lägg in ett nekat besök i efterhand (2026-12-09)

Har vakten missat ett djur går det att lägga in besöket i loggen i efterhand. Pausa klippet där djuret syns tydligt, välj djuret i rullistan och tryck **Lägg in som ACCESS DENIED** (`server/efterhand.py`). Rullistan har Skata, Kråka, Korp, Nötskrika, Duva, Sparv, Annan fågel, Katt och Annat djur. Den börjar på klippets märkning (Skata, Annan fågel eller Annat djur), annars Skata. Servern gör då följande:

- tar ut bilden och kör samma modell som stationen med låg gräns (5 %) för att hitta en ruta runt djuret. Hittas inget provas samma ögonblick i den andra vinkeln;
- lägger in ärendet även om modellen inte hittar djuret (sedan 2026-12-09, Marcus: "den borde läggas in ändå, så får jag väl välja vad som syns i bild"). Då får ärendet ingen ruta och ingen poäng (`score` är `null`), och affischen under Efterlysta använder hela bilden i stället för en närbild. I adminvyn står "valt av admin" i stället för en procentsiffra;
- sätter arten till den admin valt. Vad modellen såg sparas i `late.seen_as`;
- lägger in ärendet i tidsordning (ärendenumren för nekade räknas om). Publikt ser det ut som andra nekade besök, med samma rapporttexter (Marcus 2026-12-09). Att det lades in i efterhand sparas bara i datan (`late`);
- kopierar klippen från båda vinklarna till loggen;
- gör en närbild till affischen under Efterlysta.

Samma klipp kan bara läggas in en gång. Ärendet tas bort som andra händelser i adminvyn.

## Begränsningar

- En kamera 2 i taget.
- Mobiler fungerar sämre: de stänger av kameran när skärmen släcks eller fliken hamnar i bakgrunden.
- Kamera 2 har inga AI-rutor i bilden. Servern bedömer ändå bilden: Lennart (släpps in) och sedan 2026-12-09 även fåglar och andra djur (nekas), se `docs/igenkanning.md`. **[Juridik/GDPR: kamera 2 publikt behöver granskas av Marcus]**
- Sedan 2026-12-14 skickar servern med **rutan** där modellen såg djuret i kamera 2:s bild, som andelar 0–1 (`box` i kommandona `cam2_look` och `cam2_other`, `cam2._share`). Avgör kamera 2 ensam sparar Pi:n rutan som `box2` på besöket. Förut fyllde Pi:n i platshållaren `[0, 0, 1, 1]`, som blev en prick på en bildpunkt i hörnet. Rutan ritas inte på kamera 1:s bild, som fortfarande är besökets huvudbild. I stället görs närbilden till Efterlysta ur kamera 2:s bild när klippet är klart (`events.set_cam2_image`). Modellen tittar på kamera 2:s bild utfylld till 16:9, så rutan räknas om till bildens egna mått först. Äldre besök har ingen ruta och visar hela bilden.

## Rörelse och automatiskt byte

- Sidan på kamera 2 rapporterar alltid när den ser rörelse. Servern spelar bara in när **Spela in vid egen rörelse** är på.
- Den lilla bilden får grön kant och **RÖRELSE** när kamera 2 ser rörelse, på startsidan och i Kontrollrum.
- **Automatiskt byte** (startsidan): ser kamera 2 rörelse medan kamera 1 inte har sett något djur de senaste 8 sekunderna, blir kamera 2 stor (etiketten säger AUTO). Den byter tillbaka efter cirka 9 s utan rörelse, eller när kamera 1 ser ett djur. Klickar besökaren själv byts vinkeln inte automatiskt längre för den besökaren.

## Suddning av människor

Inställningen **Sudda människor** (på från början). Servern packar upp kamera 2:s video till enskilda bilder (1280 × 720, vridna), kör samma modell som stationen (`yolov8n-oiv7`, hämtas som i klipptestet) på senaste bilden ungefär en gång i sekunden, och pixlar bort människor innan videon kodas. Rutan görs 15 % större och ligger kvar 3 s efter att människan senast syntes, som på stationen. Det gäller både livebilden och klippen, eftersom klippen klipps ur samma video. Modellen kan missa, till exempel en människa som bara syns delvis. Med suddningen av går videon direkt till kodningen som förut. Byte startar om strömmen.

## Testklipp från båda kamerorna

Kontrollrum → **Testklipp**: välj 1, 5, 15, 30 eller 60 minuter och tryck **Spela in**. 1 minut ger ett klipp per kamera (inte ett nytt klipp varje minut). Stationen spelar in den tiden oavsett rörelse och om inspelningen är på (`record_test` i `pi/recorder.py`, högst 60 min), och kamera 2 spelar in samma tid. **Stoppa** avslutar i förtid.

- **Delar om 5 minuter.** Långa testinspelningar delas upp i klipp på högst 5 minuter, på båda kamerorna. Går något fel förloras högst en del, och klippen blir lagom stora att ladda upp och spela.
- **Klarar uppdateringar.** Sluttiden sparas i en fil (`testinspelning.json`) både på stationen och på servern. Startar programmet om, till exempel vid en deploy, fortsätter inspelningen med en ny del direkt.
- **Avbrutna delar går att spela.** Stationen spelar in fragmenterad MP4. Stoppas ffmpeg mitt i en del sparas det som hann spelas in.
- Delarna paras ihop med kamera 2:s del som startade inom en minut, och märks testklipp i klippbiblioteket.
- **Servern håller sluttiden.** Adminvyn räknar ner från serverns tid och visar vad varje kamera gör (stationen ur sin rapport). **Stoppa** avslutar den pågående delen direkt på båda kamerorna, och en ny start mitt i en inspelning avslutar delen och börjar en ny.

## Rörelsemätare i Kontrollrum

Kortet **Rörelse** visar hur stor del av bilden som ändras just nu, i promille, för båda kamerorna. Det gula strecket är gränsen för inspelning, och rutan bredvid ändrar gränsen direkt (lägre = känsligare). Skalan går till 100 ‰. Stationen skickar sin rörelse med varje titt från modellen (ungefär en gång i sekunden) och kamera 2 varje sekund. Mätaren för kamera 1 visar rörelsen även när inspelning vid rörelse är av.

## Livetecknet

Pricken vid **REC** (startsidan och /tv), **LIVE** (Kontrollrum) och den lilla pricken nere till höger i bilden i bilden blinkar i takt med videons egen tid, varje halv sekund. Den bygger på hur många bilder webbläsaren faktiskt har avkodat, inte på en klocka i sidan. Kommer inga nya bilder på 3 sekunder slutar pricken blinka och texten blir gul **STÅR STILL**. För MJPEG-bilden (Kontrollrum, och reserv när videon inte går) avgör serverns senaste bild från stationen. Se `server/static/livetecken.js`.

## TV:n

- **lennart.cam/tv** är en helskärmssida för TV:n: huvudbilden med AI-rutor, kamera 2 som liten bild med automatiskt byte, en rad med dagens nötter, nekade, hotnivå och senaste besök, och ACCESS-stämpeln i 10 s vid ett nytt besök. Klick ger helskärm, och muspekaren göms. Sidan laddar om sig själv när servern får en ny version (kollar var 60:e sekund).
- **Casta** från Chrome på datorn: meny → Casta → Casta flik. Då är det datorns Chrome som spelar videon.
- **Envideoläget.** Många TV-apparaters inbyggda webbläsare kan bara avkoda en video åt gången. Där visar startsidan och /tv bara den valda kameran som video, och den lilla bilden är en stillbild av den andra kameran som byts varannan sekund (`/hls/still.jpg` och `/cam2/still.jpg`, tas ur senaste videobiten med ffmpeg och sparas tills nästa bit kommer, se `server/stills.py`). Klick på den lilla bilden byter vinkel. Läget slås på av sig självt för kända TV-webbläsare och när huvudbilden fryser så fort kamera 2 startar. `?envideo=1` slår på och `?envideo=0` slår av, och valet sparas i webbläsaren.
