"""Den publika webbplatsen lennart.cam på svenska och engelska.

Svenska är huvudspråket (bidraget i tävlingen är på svenska). Den engelska versionen ligger
under /en och har samma innehåll.

  Svenska          Engelska          Sida
  /                /en               Live: kameran, senaste beslutet, dagens läge
  /logg            /en/log           Loggen: alla besök, insläppta och nekade
  /logg/<id>       /en/log/<id>      Incident- eller besöksrapport för ett besök
  /efterlysta      /en/wanted        Återkommande obehöriga
  /om-lennart      /en/about         Om Lennart: huset i 3D, stationen, bygget och integriteten

Sidorna byggs av mallar i server/site/. En mall är vanlig HTML med tre sorters platshållare:

  {{t:nyckel}}   text ur STRINGS för sidans språk (HTML-säkrad)
  {{v:nyckel}}   ett värde från servern (HTML-säkrad)
  {{r:nyckel}}   färdig HTML (bara sådant som servern själv har byggt)

Texter som skripten behöver skickas med som JSON i sidan (bara nycklar som börjar med "js_").
"""

import html
import json
import re
from pathlib import Path

HERE = Path(__file__).parent / "site"
LANGS = ("sv", "en")
REPO_URL = "https://github.com/marcusandelius/lennart"
# Länken till trailern (publicerad 2026-11-30). Tom = platshållaren KOMMER SNART.
TRAILER_URL = "https://youtu.be/sU3NMdMlPzM"

ROUTES = {
    "live": {"sv": "/", "en": "/en"},
    "log": {"sv": "/logg", "en": "/en/log"},
    "wanted": {"sv": "/efterlysta", "en": "/en/wanted"},
    "about": {"sv": "/om-lennart", "en": "/en/about"},
}
CASE_PREFIX = {"sv": "/logg/", "en": "/en/log/"}
PATHS = {path: (page, lang) for page, by_lang in ROUTES.items() for lang, path in by_lang.items()}
PATHS["/en/"] = ("live", "en")
CASE_PATH = re.compile(r"^/(?:(en)/log|logg)/([0-9a-f]{8,32})$")

STRINGS = {
    "sv": {
        "org": "LENNART SECURITY SYSTEMS",
        "skip": "Hoppa till innehållet",
        "tab_live": "Live", "tab_log": "Logg", "tab_wanted": "Efterlysta", "tab_about": "Om Lennart",
        "nav_label": "Huvudmeny",
        "lang_label": "In English", "lang_short": "EN",
        "live_badge": "LIVE",
        "footer_contest": "Bidrag till SweClockers/ASUS-tävlingen ”Gick inte. Nu går det.”",
        "footer_server": "Version på servern",
        # Live
        "live_title": "Lennart.cam – live från matstationen",
        "og_alt": "Lennart.cam: ekorren Lennart tittar in i kameran på uteplatsen med en nöt i tassarna, en grön AI-ruta runt honom och skärmen ACCESS GRANTED. Uppe till höger syns matstationen i CAM 02.",
        "live_desc": "Ekorren Lennart har en egen matstation. Kameran känner igen honom och släpper ut en hasselnöt. Fåglar, katter och andra objudna gäster nekas.",
        "cam_label": "CAM 01 · UTEPLATSEN", "cam2_label": "Kamera 2, en annan vinkel",
        "pip_hint": "Kamera 2. Klicka för att byta vinkel.", "pip_motion": "RÖRELSE", "js_auto": "AUTO", "pip_close": "Minimera kamera 2", "pip_restore": "Visa kamera 2 igen", "pip_back": "Tillbaka till kamera 1",
        "js_cam1": "CAM 01 · UTEPLATSEN", "js_cam2": "CAM 02 · ANNAN VINKEL",
        "js_play_clip": "SPELA KLIPPET", "js_clip_preparing": "Klippet förbereds …", "js_clip_failed": "Klippet gick inte att spela. Ladda om sidan och försök igen.", "js_still": "STÅR STILL",
        "monitor_label": "Livebild från kameran vid matstationen",
        "fullscreen": "Visa livebilden i helskärm",
        "angle_btn": "Ändra kameravinkel", "js_angle_btn": "Ändra kameravinkel", "js_angle_short": "Byt vinkel", "js_clip_fullscreen": "Visa klippet i helskärm", "js_clip_play": "Spela", "js_clip_pause": "Pausa", "js_clip_seek": "Tid i klippet", "js_clip_fs_exit": "Lämna helskärm", "admin_link": "Kontrollrum (för behörig personal)",
        "intro_title": "Vad är det här?",
        "intro_text": "Ekorren Lennart har en egen matstation på en uteplats. En kamera och en AI-modell känner igen honom, öppnar luckan och släpper ut en hasselnöt. Fåglar, katter och andra objudna gäster nekas. Allt du ser är på riktigt.",
        "intro_more": "Om Lennart",
        "intro_close": "Uppfattat",
        "briefing": "BRIEFING", "screen_label": "SKÄRMEN PÅ HUSET", "js_screen_label": "SKÄRMEN PÅ HUSET", "hl_btn": "▶ HIGHLIGHTS", 
        "notice_label": "MEDDELANDE", "js_nk_meddelande": "MEDDELANDE", "js_nk_incident": "INCIDENT", "js_nk_nyhet": "NYHET", "js_nk_uppdatering": "UPPDATERING", "js_nk_varning": "VARNING", "vote_kicker": "SWECLOCKERS · RÖSTNING 1–13 DEC", "vote_title": "Lennart tävlar!", "vote_text": "Det här projektet är mitt bidrag i en tävling från SweClockers / ASUS. Gillar du Lennarts matstation får du gärna lägga en röst på den.", "vote_sig": "Varma hälsningar, Marcus", "vote_btn": "Rösta på Lennart", "vote_note": "Det enda som behövs är en e-postadress.", "vote_close": "Stäng", "vote_share": "Dela", "case_vote": "Gillade du besöket? Lennarts matstation tävlar hos SweClockers.", "js_vote_days": "{n} dagar kvar att rösta.", "js_vote_last": "Sista dagen att rösta!", "js_share_title": "Lennarts matstation", "js_share_text": "Ekorren Lennart har en egen matstation med AI-kamera som bara släpper in honom. Den är med i SweClockers tävling, rösta gärna!", "js_link_copied": "Länken är kopierad", "js_hl_title": "HIGHLIGHTS", "js_hl_all": "Visa alla", "stat_nuts": "NÖTTER IDAG", "stat_denied": "NEKADE IDAG", "stat_threat": "HOTNIVÅ",
        "log_today": "INCIDENTLOGG · IDAG", "log_all": "Hela loggen",
        "viewers_title": "BESÖKARE",
        "st_now": "besökare nu", "st_total": "unika besökare", "st_peak": "flest samtidigt",
        "test_title": "Testa stationen",
        "test_note": "Syns bara för dig som är inloggad. Kommandot skickas till Pi:n och utförs inom några sekunder.",
        "test_visit": "Simulera besök av Lennart", "test_visit_d": "ACCESS GRANTED på skärmen, luckan öppnas, en nöt matas ut och luckan stängs igen, precis som när kameran känner igen honom",
        "test_dispense": "Plockskivan", "test_dispense_d": "Testar utmatningen, samma rörelse som i adminvyn",
        "test_sweep": "Lilla servot", "test_sweep_d": "MG90S sveper fram och tillbaka i 3 sekunder",
        "test_granted_d": "Visas på skärmen i 4 sekunder", "test_denied_d": "Visas på skärmen i 4 sekunder",
        # Loggen
        "log_title": "Loggen",
        "log_lead": "Varje besök vid stationen, insläppta och nekade, med bilden som beslutet togs på.",
        "log_desc": "Loggen från Lennarts matstation: varje besök, insläppt eller nekat, med bild.",
        "filter_label": "Visa",
        "filter_all": "Alla", "filter_granted": "Insläppta", "filter_denied": "Nekade",
        "log_more": "Visa äldre",
        # Rapporten
        "report_denied": "INCIDENTRAPPORT", "report_granted": "BESÖKSRAPPORT",
        "confidential": "KONFIDENTIELLT*", "confidential_note": "*Inte konfidentiellt alls. Dela gärna.",
        "f_date": "Datum", "f_time": "Tid", "f_who": "Individ", "f_action": "Åtgärd",
        "f_threat": "Hotnivå", "f_history": "Historik",
        "action_denied": "Tillträde nekat, luckan stängd",
        "action_nut": "Luckan öppnad, 1 hasselnöt utdelad",
        "action_nonut": "Insläppt, ingen nöt",
        "action_timeout": "Nötstopp: luckan öppnad, ingen nöt", "action_nuts_of": "{n}/{max} nötter i dag",
        "via_cam2": "sedd av CAM 02",
        "img_blocked": "BILDEN SPÄRRAD",
        "img_blocked_note": "En människa syntes i bilden. Sådana bilder publiceras aldrig.",
        "img_none": "INGEN BILD",
        "case_no": "Ärende nr {no}", "visit_no": "Besök nr {no}",
        "who_unknown": "{name}, oidentifierad",
        "history_denied": "{ord} försöket hittills", "history_granted": "Lennarts {ord} besök",
        "threat_none": "Ingen (behörig)",
        "photo_alt": "Bilden som beslutet togs på: {who} kl. {time}",
        "share": "Dela rapporten", "save_image": "Spara bilden", "back_log": "Till loggen",
        "admin_delete": "Ta bort händelsen",
        "admin_head": "ADMIN · SYNS BARA FÖR DIG", "admin_menu_room": "Kontrollrummet", "admin_hidden_banner": "DOLT FÖR BESÖKARE · bara du ser det här besöket", "admin_view_admin": "Visa sidan som admin", "admin_view_visitor": "Visa sidan som besökare", "js_admin_chip_visitor": "SOM BESÖKARE", "js_admin_hide": "Dölj för besökare", "js_admin_unhide": "Visa för besökare igen", "js_admin_hidden_on": "Dolt: besökare ser inte besöket, bara du.", "js_hidden_tag": "DOLT", "admin_wrong_note": "Vad blev fel? (valfritt)",
        "js_admin_wrong": "Markera som fel beslut", "admin_title_ph": "Namnge besöket, till exempel Lennart tar sats", "admin_title_save": "Spara namnet", "js_admin_title_saved": "Namnet är sparat.", "js_admin_wrong_undo": "Ta bort markeringen",
        "js_admin_wrong_marked": "Markerad som fel beslut {date}.", "js_admin_download": "Ladda ner {cam}",
        "filter_featured": "Highlights", "js_featured_empty": "Inga klipp är valda än.", "js_admin_feat": "Lägg till i Highlights", "js_admin_feat_undo": "Ta bort från Highlights", "js_admin_feat_on": "Ligger i Highlights i loggen.", "filter_wrong": "Fel beslut", "js_wrong_empty": "Inga händelser är markerade som fel beslut.", "js_wrong_badge": "FEL BESLUT",
        "missing_title": "Ärendet finns inte",
        "missing_text": "Det kan ha tagits bort, eller så är länken fel.",
        # Efterlysta
        "wanted_title": "Efterlysta",
        "wanted_lead": "Alla som har nekats vid matstationen, senaste först.",
        "wanted_desc": "Efterlysta vid Lennarts matstation: de som försökt ta sig in utan behörighet.",
        "vip_head": "BEHÖRIG", "vip_text": "Det enda namnet på gästlistan.",
        "vip_visits": "Besök", "vip_nuts": "Nötter", "vip_first": "Först registrerad",
        # Dossier
        "about_title": "Om Lennart",
        "about_desc": "Allt om ekorren Lennart och hans matstation: huset i 3D, hur igenkänningen fungerar, hur stationen byggdes med AI och hur bilder hanteras.",
        "about_lead": "Ekorren, huset och tekniken bakom Lennarts egen matstation.",
        "d_house": "Huset i 3D",
        "d_house_text": "Det faluröda huset är modellerat i kod och 3D-utskrivet i PETG. Här är version 9, med den nya luckan och sargen från december. Dra för att snurra, scrolla eller nyp för att zooma, högerklicka och dra (eller dra med två fingrar) för att flytta, och lyft av taket för att se in.",
        "d_house_load": "Visa i 3D",
        "d_house_roof": "Lyft av taket", "d_house_reset": "Återställ",
        "d_house_alt": "Lennarts matstation: ett falurött hus med vita knutar, grått tak, skorsten, blomlådor och en gräsmatta framför luckan",
        "js_house_loading": "Hämtar modellen …", "js_house_error": "3D-modellen kunde inte visas i den här webbläsaren.",
        "d_subject": "Huvudperson",
        "d_species": "Art", "d_species_v": "Ekorre (Sciurus vulgaris)",
        "d_status": "Status", "d_status_v": "Behörig",
        "d_visits": "Besök hittills", "d_nuts": "Nötter hittills", "d_since": "Först registrerad",
        "d_streak": "Dagar i rad", "d_usual": "Brukar komma", "d_hours": "BESÖK PER TIMME (SVENSK TID)",
        "js_usual": "kring kl. {h}", "js_days_one": "1 dag", "js_days": "{n} dagar",
        "js_hours_aria": "Lennarts besök per timme. Flest kring kl. {h}.", "js_hour_tip": "kl. {h}: {n} besök",
        "d_how": "Så fungerar stationen",
        "d_how1_t": "Kameran", "d_how1": "Två kameror vaktar. Kamera 1 sitter i huset och ser ut över uteplatsen, kamera 2 ser huset från sidan.",
        "d_how2_t": "Igenkänningen", "d_how2": "En AI-modell på en Raspberry Pi 5 i huset granskar bilden ungefär en gång i sekunden. Kamera 2 granskas med samma modell på webbplatsens server. Ingen AI-tjänst utifrån.",
        "d_how3_t": "Beslutet", "d_how3": "Ekorre i två av tre granskningar: ACCESS GRANTED. Fågel eller annat djur: ACCESS DENIED. Människor ignoreras och suddas ut.",
        "d_how3_check": "Ekorre i två av tre granskningar: ACCESS GRANTED. En andra AI-modell dubbelkollar bilden, så att Lennart känns igen även när den första tvekar. Fågel eller annat djur: ACCESS DENIED. Människor ignoreras och suddas ut.",
        "d_how4_t": "Leveransen", "d_how4": "Luckan går upp, plockskivan matar ut en hasselnöt och skärmen på huset visar beslutet. En spärrtid och en dagsgräns håller ransonen rimlig. Allt hamnar i loggen, med video från båda kamerorna.",
        "d_lucka": "Incident: luckan", "d_lucka_tag": "UNDER PRÖVNING", "d_lucka_more": "Läs om incidenten", "js_incident": "INCIDENT", "js_notice_more": "Se mer",
        "d_lucka_lead": "Lennart har kommit på att han inte behöver vänta på ACCESS GRANTED. Ibland bänder han upp luckan själv.",
        "d_lucka_before": "FÖRE", "d_lucka_after": "EFTER",
        "d_lucka_before_v": "Luckan version 9", "d_lucka_after_v": "Försök 3: ny låda med inbyggd sarg",
        "d_lucka_before_alt": "Den gamla luckan i 3D: svart lucka med en vit list runt framkanten som sticker ut framför den röda skålen.",
        "d_lucka_after_alt": "Den nya lådan i 3D: den svarta luckan ligger nedsänkt i den röda lådan, vars vägg går runt hela luckan och lutar utåt upptill.",
        "d_lucka_before_cut": "Snitt genom framkanten: klon hakar under listen.",
        "d_lucka_after_cut": "Snitt genom framkanten: väggen står högt över luckan, och klon tar stopp mot skålen under luckans kant.",
        "d_lucka_l_list": "LISTEN", "d_lucka_l_lid": "LUCKAN", "d_lucka_l_bowl": "SKÅLEN", "d_lucka_l_wall": "VÄGGEN",
        "d_lucka_l_stop": "STOPP", "d_lucka_l_gap": "0,4 mm",
        "d_lucka_problem": "Problemet",
        "d_lucka_problem_text": "Den gamla luckan hade en vit list runt framkanten som stack ut 1,6 mm framför skålen. Där fick Lennart in klorna eller tänderna underifrån och kunde bända upp luckan. Att låta servot hålla emot hela tiden räckte inte. Han fick upp den ändå.",
        "d_lucka_try2": "Försök 2: limmad sarg",
        "d_lucka_try2_text": "Först fick luckan en ny form utan list, och en tunn sarg limmades runt skålen, 1,5 mm högre än luckan. Det räckte inte. Lennart bet av sargens bakre ände på vänster sida och kom åt luckans kant där sargen slutade, och han fick fortfarande tag i luckan längs långsidan.",
        "d_lucka_fix": "Försök 3: ny låda",
        "d_lucka_s1_t": "Sargen är en del av lådan", "d_lucka_s1": "Väggen skrivs ut i ett stycke med skålen och går runt hela luckan, ända bak till huset och fram till brevlådan. Det finns ingen lös ände att bita i.",
        "d_lucka_s2_t": "Högre och tätare", "d_lucka_s2": "Väggen står cirka 7 mm över luckan, mot 1,5–2 mm förut, och springan mot luckan är 0,4 mm i stället för 0,7. Toppen lutar utåt, så det finns ingen kant att sätta klorna mot.",
        "d_lucka_s3_t": "Ingen list", "d_lucka_s3": "Luckan har inget att ta tag i. Framkanten är en rundad nos på 1 mm, ovansidan en mjuk kurva och kortsidorna är rundade.",
        "d_lucka_s4_t": "Regnet", "d_lucka_s4": "Små hål framför luckans kant och en ränna i botten leder ut regnvattnet, så att luckan inte fryser fast.",
        "d_lucka_s5_t": "Brevlådan", "d_lucka_s5": "Brevlådans tak lossnade lätt. Nu sitter det fast med en snäpphake, och servot har fått ett större hål.",
        "d_lucka_s6_t": "Nytt servo", "d_lucka_s6": "Luckservot slutade fungera och har bytts mot ett starkare med kugghjul i metall. Det släpps efter varje rörelse i stället för att stå och hålla emot hela tiden.",
        "d_lucka_check": "Kontrollerat i 3D-modellen: luckan går att öppna hela vägen utan att ta i väggen, och inget krockar med huset eller brevlådan.",
        "d_lucka_status": "Status", "d_lucka_status_text": "Den nya lådan och servot sitter på huset sedan 8 december. Inte provade mot Lennart än, men vi håller tummarna inför hans nästa besök.",
        "d_hw": "Hårdvara",
        "d_hw_list": "Raspberry Pi 5|Raspberry Pi Camera Module 3 Wide|Waveshare 2″ skärm (ST7789, 320 × 240)|PCA9685 servokort|MG90S-servo för luckan|360°-servo för plockskivan|3D-utskrivet falurött hus i PETG",
        "d_sw": "Programvara",
        "d_sw_text": "Python på både stationen och servern. Igenkänningen är YOLOv8n tränad på Open Images V7 (Ultralytics, AGPL-3.0), och dubbelkollen är MobileNetV2 tränad på ImageNet (ONNX Model Zoo, Apache-2.0). Båda körs med ONNX Runtime. Videon strömmas som HLS. Alla bibliotek, modeller och licenser finns förtecknade i projektet.",
        "d_ai": "Byggt med AI",
        "d_ai_text": "Allt här, från 3D-modellen och kopplingen till koden och webbplatsen, har jag byggt tillsammans med AI (Claude från Anthropic) under SweClockers/ASUS-tävlingen ”Gick inte. Nu går det.”, med start 27 oktober 2026. Varje ändring och varje beslut är sparat, och tokenförbrukningen är redovisad.",
        "d_trailer": "Trailern", "d_trailer_lead": "Hela historien om Lennart och hans matstation, på film.", "d_trailer_text": "Se filmen.", "d_trailer_link": "Se trailern",
        "d_trailer_play": "SPELA TRAILERN", "d_trailer_yt": "Spelas från YouTube.", "d_trailer_soon": "KOMMER SNART", "d_trailer_soon_text": "Den är inte riktigt klar än.",
        "d_status_h": "Teknisk status",
        "s_seen": "Senast hörd av", "s_camera": "Kamera", "s_display": "Skärm", "s_fps": "Bilder per sekund",
        "s_temp": "Temperatur", "s_net": "Uppkoppling", "s_uptime": "Igång sedan",
        "s_version": "Version på stationen", "s_message": "Meddelande",
        "d_privacy": "Integritet",
        "d_contact": "Kontakta Marcus",
        "d_contact_text": "Frågor om Lennart, matstationen eller bygget? Hittat ett fel på sidan? Skriv här, så hamnar meddelandet hos Marcus.",
        "c_name": "Namn", "c_optional": "(valfritt)", "c_reply": "Hur når jag dig?", "c_reply_ph": "E-post, om du vill ha svar",
        "c_text": "Meddelande", "c_send": "Skicka",
        "c_note": "Meddelandet sparas på servern för lennart.cam och läses bara av Marcus. Lämna en kontaktuppgift bara om du vill ha svar. IP-adressen sparas inte.",
        "js_c_sending": "Skickar…", "js_c_ok": "Tack! Meddelandet är skickat till Marcus.", "js_c_empty": "Skriv ett meddelande först.",
        "js_c_err": "Det gick inte att skicka. Försök igen om en stund.",
        "js_ny_before": "Nedräkning till {y} på skärmen i huset", "js_ny_after": "Gott nytt {y} från Lennart!",
        "d_privacy_text": "Människor suddas ut i livevideon, och en bild där en människa syns publiceras aldrig i loggen: händelsen sparas, men bilden spärras. Inga cookies och inga sparade IP-adresser. Unika besökare räknas med en engångskod som slängs varje natt, och klick på Rösta räknas utan att något om dig sparas. Trailern hämtas från YouTube först när du trycker på play. Bilder tas bort på begäran. Meddelanden från kontaktformuläret sparas tills Marcus raderar dem, och raderas på begäran.",
        # Skripten
        "js_waking": "VÄCKER KAMERAN …",
        "js_ai_none": "AI · INGET I BILD", "js_ai_one": "AI · 1 DJUR", "js_ai_many": "AI · {n} DJUR",
        "js_nosignal": "SIGNAL SAKNAS",
        "replay_label": "Repris av händelser som kamerorna fångat", "replay_badge": "REPRIS", "replay_text": "Stationen vilar. Här är några händelser som kamerorna fångat.", "js_replay_see": "Se besöket", "js_replay": "REPRIS", "js_pause_title": "PAUS I SÄNDNINGEN",
        "js_pause_text": "Kameran vilar ögonen en stund. Lennart klarar sig fint utan publik.",
        "js_pause_foot": "Bilden kommer tillbaka av sig själv.",
        "js_offline": "Stationen hörs inte av just nu. Bilden startar av sig själv när den är tillbaka.",
        "js_off": "Livebilden är avstängd just nu.",
        "js_paused": "Pausad medan fliken inte syns.",
        "js_error": "Livebilden kunde inte visas just nu. Den försöker igen strax.",
        "js_viewers_one": "1 besökare", "js_viewers": "{n} besökare",
        "js_waiting1": "VÄNTAR PÅ", "js_waiting2": "BESÖKARE…", "js_scanning": "SKANNAR", "js_off1": "STATIONEN", "js_off2": "VILAR…", "js_off_sub": "Skärmen är avstängd en stund. Tillbaka snart.",
        "js_latest": "Senast", "js_none_yet": "Inga besök registrerade än.",
        "js_sum_visit_one": "1 besök", "js_pass": "Kl. {from}–{to}", "js_pass_one": "Kl. {from}", "js_pass_more": "Visa alla {n} besök", "js_pass_less": "Visa färre", "js_sum_visits": "{n} besök", "js_sum_nut_one": "1 nöt", "js_sum_nuts": "{n} nötter", "js_sum_denied": "{n} nekade",
        "js_img_blocked": "BILDEN SPÄRRAD", "js_img_none": "INGEN BILD",
        "case_older": "Äldre", "case_newer": "Nyare", "case_nav": "Bläddra i loggen",
        "js_rel_now": "nyss", "js_rel_min": "för {n} min sedan", "js_rel_clock": "kl. {t}", "js_rel_yesterday": "igår kl. {t}", "js_rel_date": "{d} kl. {t}",
        "js_arrival": "LENNART ÄR HÄR!", "js_arrival_text": "Han blev just insläppt. Titta i livebilden.", "js_arrival_report": "Se rapporten",
        "js_arrival_title": "● Lennart är här!",
        "js_ev_nut": "Lennart identifierad. 1 hasselnöt utdelad.", "js_ev_seen": "Lennart identifierad.",
        "js_ev_nonut": "Lennart identifierad. Ingen nöt den här gången.",
        "js_ev_timeout": "Nötstopp: dagens nötter är slut. Luckan öppnades så att han ser den tomma skålen.",
        "js_to_a": "INGA FLER", "js_to_b": "NÖTTER IDAG", "js_to_nuts": "NÖTTER", "js_to_given": "utdelade idag",
        "js_to_bowl": "SKÅLEN", "js_to_empty": "ÄR TOM", "js_to_see": "Se själv!",
        "js_ev_denied": "{who} nekad. Ärende nr {no}.",
        "js_granted": "INSLÄPPT", "js_denied": "NEKAD", "js_case": "ÄRENDE", "js_visit": "BESÖK",
        "js_nut": "1 NÖT", "js_nonut": "INGEN NÖT", "js_nuts_of": "{n}/{max} NÖTTER", "js_timeout": "NÖTSTOPP",
        "js_empty_today": "Inga händelser idag än. Stationen vaktar.",
        "js_empty": "Inga händelser än. Stationen vaktar.",
        "js_loading": "Hämtar …",
        "js_today": "Idag", "js_yesterday": "Igår", "js_pd_btn": "Spela dagen", "js_pd_title": "Lennarts dag", "js_pd_of": "Besök {i} av {n}", "js_pd_prev": "Förra besöket", "js_pd_next": "Nästa besök", "js_pd_pause": "Pausa", "js_pd_play": "Spela", "js_pd_close": "Stäng", "js_pd_loading": "Hämtar dagens klipp …", "js_pd_end": "Slut för idag. Spela igen?",
        "js_st_note": "Räknat sedan {since}.",
        "js_threat_lag": "LÅG", "js_threat_mattlig": "MÅTTLIG", "js_threat_forhojd": "FÖRHÖJD", "js_threat_hog": "HÖG", "js_threat_kritisk": "KRITISK",
        "js_squirrel": "EKORRE", "js_unknown": "OKÄND", "js_person": "MÄNNISKA",
        "js_threat_word": "Hotnivå", "js_poster": "EFTERLYST", "js_attempts": "Försök", "js_last_seen": "Senast sedd", "js_first_seen": "Först sedd", "js_seen": "Sedd", "js_case_word": "Ärende",
        "js_latest_case": "Senaste ärendet",
        "js_wanted_empty": "Inga efterlysta än. Stationen har inte behövt neka någon.",
        "js_copied": "Länken är kopierad.",
        "js_confirm_delete": "Ta bort händelsen och bilden för gott?",
        "js_deleted": "Borttagen.",
        "js_works": "fungerar", "js_broken": "fel",
        "js_online": "Stationen är igång", "js_offline_state": "Stationen hörs inte av", "js_no_contact": "Ingen kontakt än",
        "js_never": "aldrig", "js_ago_s": "{n} s sedan", "js_ago_m": "{n} min sedan", "js_ago_h": "{n} h sedan",
        "js_no": "nej", "js_test_sending": "Skickar: {name} …", "js_test_sent": "Skickat: {name}.",
        "js_test_failed": "Gick inte: {why}", "js_test_warn": "Skickat, men: {why}", "js_test_noserver": "Kunde inte nå servern.",
    },
    "en": {
        "org": "LENNART SECURITY SYSTEMS",
        "skip": "Skip to content",
        "tab_live": "Live", "tab_log": "Log", "tab_wanted": "Wanted", "tab_about": "About Lennart",
        "nav_label": "Main menu",
        "lang_label": "På svenska", "lang_short": "SV",
        "live_badge": "LIVE",
        "footer_contest": "Entry in the SweClockers/ASUS contest “Gick inte. Nu går det.” (It didn't work. Now it does.)",
        "footer_server": "Server version",
        "live_title": "Lennart.cam – live from the feeding station",
        "og_alt": "Lennart.cam: Lennart the squirrel looks into the camera on the patio holding a nut, with a green AI box around him and the screen showing ACCESS GRANTED. The feeding station is seen in CAM 02 in the top right.",
        "live_desc": "Lennart the squirrel has his own feeding station. The camera recognises him and releases a hazelnut. Birds, cats and other uninvited guests are denied.",
        "cam_label": "CAM 01 · PATIO", "cam2_label": "Camera 2, another angle",
        "pip_hint": "Camera 2. Click to switch angle.", "pip_motion": "MOTION", "js_auto": "AUTO", "pip_close": "Minimise camera 2", "pip_restore": "Show camera 2 again", "pip_back": "Back to camera 1",
        "js_cam1": "CAM 01 · PATIO", "js_cam2": "CAM 02 · SECOND ANGLE",
        "js_play_clip": "PLAY THE CLIP", "js_clip_preparing": "Preparing the clip …", "js_clip_failed": "The clip could not be played. Reload the page and try again.", "js_still": "FROZEN",
        "monitor_label": "Live picture from the camera at the feeding station",
        "fullscreen": "Show the live picture full screen",
        "angle_btn": "Switch camera angle", "js_angle_btn": "Switch camera angle", "js_angle_short": "Switch", "js_clip_fullscreen": "Show the clip full screen", "js_clip_play": "Play", "js_clip_pause": "Pause", "js_clip_seek": "Time in the clip", "js_clip_fs_exit": "Exit full screen", "admin_link": "Control room (authorised personnel)",
        "intro_title": "What is this?",
        "intro_text": "Lennart the squirrel has his own feeding station on a Swedish patio. A camera and an AI model recognise him, open the hatch and release a hazelnut. Birds, cats and other uninvited guests are denied. Everything you see is real.",
        "intro_more": "About Lennart",
        "intro_close": "Got it",
        "briefing": "BRIEFING", "screen_label": "THE SCREEN ON THE HOUSE", "js_screen_label": "THE SCREEN ON THE HOUSE", "hl_btn": "▶ HIGHLIGHTS", 
        "notice_label": "NOTICE", "js_nk_meddelande": "NOTICE", "js_nk_incident": "INCIDENT", "js_nk_nyhet": "NEWS", "js_nk_uppdatering": "UPDATE", "js_nk_varning": "WARNING", "vote_kicker": "SWECLOCKERS · VOTING 1–13 DEC", "vote_title": "Lennart is competing!", "vote_text": "This project is my entry in a contest from SweClockers / ASUS. If you like Lennart's feeding station, I would be glad for your vote.", "vote_sig": "Warm regards, Marcus", "vote_btn": "Vote for Lennart", "vote_note": "All you need is an email address.", "vote_close": "Close", "vote_share": "Share", "case_vote": "Enjoyed the visit? Lennart's feeding station is competing at SweClockers.", "js_vote_days": "{n} days left to vote.", "js_vote_last": "Last day to vote!", "js_share_title": "Lennart's feeding station", "js_share_text": "Lennart the squirrel has his own feeding station with an AI camera that only lets him in. It is competing at SweClockers, please vote!", "js_link_copied": "Link copied", "js_hl_title": "HIGHLIGHTS", "js_hl_all": "Show all", "stat_nuts": "NUTS TODAY", "stat_denied": "DENIED TODAY", "stat_threat": "THREAT LEVEL",
        "log_today": "INCIDENT LOG · TODAY", "log_all": "Full log",
        "viewers_title": "VISITORS",
        "st_now": "visitors now", "st_total": "unique visitors", "st_peak": "peak at once",
        "test_title": "Test the station",
        "test_note": "Only visible to you because you are logged in. The command is sent to the Pi and runs within seconds.",
        "test_visit": "Simulate a visit from Lennart", "test_visit_d": "ACCESS GRANTED on the screen, the hatch opens, one nut is dispensed and the hatch closes again, just like when the camera recognises him",
        "test_dispense": "Pick disc", "test_dispense_d": "Tests the dispenser, same movement as in the admin view",
        "test_sweep": "Small servo", "test_sweep_d": "The MG90S sweeps back and forth for 3 seconds",
        "test_granted_d": "Shown on the screen for 4 seconds", "test_denied_d": "Shown on the screen for 4 seconds",
        "log_title": "The log",
        "log_lead": "Every visit to the station, admitted and denied, with the picture the decision was based on.",
        "log_desc": "The log from Lennart's feeding station: every visit, admitted or denied, with a photo.",
        "filter_label": "Show",
        "filter_all": "All", "filter_granted": "Admitted", "filter_denied": "Denied",
        "log_more": "Show older",
        "report_denied": "INCIDENT REPORT", "report_granted": "VISIT REPORT",
        "confidential": "CONFIDENTIAL*", "confidential_note": "*Not confidential at all. Feel free to share.",
        "f_date": "Date", "f_time": "Time", "f_who": "Individual", "f_action": "Action",
        "f_threat": "Threat level", "f_history": "History",
        "action_denied": "Access denied, hatch closed",
        "action_nut": "Hatch opened, 1 hazelnut dispensed",
        "action_nonut": "Admitted, no nut",
        "action_timeout": "Nut stop: hatch opened, no nut", "action_nuts_of": "{n}/{max} nuts today",
        "via_cam2": "seen by CAM 02",
        "img_blocked": "IMAGE WITHHELD",
        "img_blocked_note": "A person was in the picture. Such pictures are never published.",
        "img_none": "NO IMAGE",
        "case_no": "Case no. {no}", "visit_no": "Visit no. {no}",
        "who_unknown": "Unidentified {name_lower}",
        "history_denied": "{ord} attempt so far", "history_granted": "Lennart's {ord} visit",
        "threat_none": "None (authorised)",
        "photo_alt": "The picture the decision was based on: {who} at {time}",
        "share": "Share the report", "save_image": "Save the image", "back_log": "Back to the log",
        "admin_delete": "Delete this event",
        "admin_head": "ADMIN · ONLY YOU CAN SEE THIS", "admin_menu_room": "Control room", "admin_hidden_banner": "HIDDEN FROM VISITORS · only you can see this visit", "admin_view_admin": "View the page as admin", "admin_view_visitor": "View the page as a visitor", "js_admin_chip_visitor": "AS VISITOR", "js_admin_hide": "Hide from visitors", "js_admin_unhide": "Show to visitors again", "js_admin_hidden_on": "Hidden: visitors cannot see this visit, only you.", "js_hidden_tag": "HIDDEN", "admin_wrong_note": "What went wrong? (optional)",
        "js_admin_wrong": "Mark as wrong decision", "admin_title_ph": "Name the visit, for example Lennart takes a leap", "admin_title_save": "Save the name", "js_admin_title_saved": "The name is saved.", "js_admin_wrong_undo": "Remove the mark",
        "js_admin_wrong_marked": "Marked as a wrong decision {date}.", "js_admin_download": "Download {cam}",
        "filter_featured": "Highlights", "js_featured_empty": "No clips are picked yet.", "js_admin_feat": "Add to Highlights", "js_admin_feat_undo": "Remove from Highlights", "js_admin_feat_on": "Shown in Highlights in the log.", "filter_wrong": "Wrong decisions", "js_wrong_empty": "No events are marked as wrong decisions.", "js_wrong_badge": "WRONG DECISION",
        "missing_title": "Case not found",
        "missing_text": "It may have been removed, or the link is wrong.",
        "wanted_title": "Wanted",
        "wanted_lead": "Everyone denied at the feeding station, latest first.",
        "wanted_desc": "Wanted at Lennart's feeding station: everyone who tried to get in without clearance.",
        "vip_head": "AUTHORISED", "vip_text": "The only name on the guest list.",
        "vip_visits": "Visits", "vip_nuts": "Nuts", "vip_first": "First recorded",
        "about_title": "About Lennart",
        "about_desc": "All about Lennart the squirrel and his feeding station: the house in 3D, how the recognition works, how the station was built with AI and how pictures are handled.",
        "about_lead": "The squirrel, the house and the tech behind Lennart's very own feeding station.",
        "d_house": "The house in 3D",
        "d_house_text": "The Falu-red house is modelled in code and 3D printed in PETG. This is version 9, with the new hatch and surround from December. Drag to spin, scroll or pinch to zoom, right-click and drag (or drag with two fingers) to move, and lift the roof to look inside.",
        "d_house_load": "Show in 3D",
        "d_house_roof": "Lift the roof", "d_house_reset": "Reset",
        "d_house_alt": "Lennart's feeding station: a Falu-red house with white trim, grey roof, chimney, flower boxes and a lawn in front of the hatch",
        "js_house_loading": "Loading the model …", "js_house_error": "The 3D model couldn't be shown in this browser.",
        "d_subject": "Subject",
        "d_species": "Species", "d_species_v": "Red squirrel (Sciurus vulgaris)",
        "d_status": "Status", "d_status_v": "Authorised",
        "d_visits": "Visits so far", "d_nuts": "Nuts so far", "d_since": "First recorded",
        "d_streak": "Days in a row", "d_usual": "Usually comes", "d_hours": "VISITS PER HOUR (SWEDISH TIME)",
        "js_usual": "around {h}:00", "js_days_one": "1 day", "js_days": "{n} days",
        "js_hours_aria": "Lennart's visits per hour. Most around {h}:00.", "js_hour_tip": "{h}:00: {n} visits",
        "d_how": "How the station works",
        "d_how1_t": "The camera", "d_how1": "Two cameras keep watch. Camera 1 sits inside the house and looks out over the patio, camera 2 sees the house from the side.",
        "d_how2_t": "Recognition", "d_how2": "An AI model on a Raspberry Pi 5 inside the house checks the picture about once a second. Camera 2 is checked with the same model on the website's server. No outside AI service.",
        "d_how3_t": "The decision", "d_how3": "A squirrel in two out of three checks: ACCESS GRANTED. A bird or another animal: ACCESS DENIED. People are ignored and blurred.",
        "d_how3_check": "A squirrel in two out of three checks: ACCESS GRANTED. A second AI model double-checks the picture, so Lennart is recognised even when the first one hesitates. A bird or another animal: ACCESS DENIED. People are ignored and blurred.",
        "d_how4_t": "Delivery", "d_how4": "The hatch opens, the pick disc releases a hazelnut and the screen on the house shows the decision. A cooldown and a daily limit keep the rations sensible. Everything ends up in the log, with video from both cameras.",
        "d_lucka": "Incident: the hatch", "d_lucka_tag": "UNDER TEST", "d_lucka_more": "Read about the incident", "js_incident": "INCIDENT", "js_notice_more": "See more",
        "d_lucka_lead": "Lennart has worked out that he doesn't need to wait for ACCESS GRANTED. Sometimes he prises the hatch open himself.",
        "d_lucka_before": "BEFORE", "d_lucka_after": "AFTER",
        "d_lucka_before_v": "Hatch version 9", "d_lucka_after_v": "Attempt 3: new box with built-in surround",
        "d_lucka_before_alt": "The old hatch in 3D: a black hatch with a white trim round the front edge that sticks out in front of the red bowl.",
        "d_lucka_after_alt": "The new box in 3D: the black hatch sits recessed in the red box, whose wall runs all the way round the hatch and slopes outwards at the top.",
        "d_lucka_before_cut": "Section through the front edge: the claw hooks under the trim.",
        "d_lucka_after_cut": "Section through the front edge: the wall stands high above the hatch, and the claw stops at the bowl below the hatch edge.",
        "d_lucka_l_list": "TRIM", "d_lucka_l_lid": "HATCH", "d_lucka_l_bowl": "BOWL", "d_lucka_l_wall": "WALL",
        "d_lucka_l_stop": "STOP", "d_lucka_l_gap": "0.4 mm",
        "d_lucka_problem": "The problem",
        "d_lucka_problem_text": "The old hatch had a white trim round its front edge that stuck out 1.6 mm in front of the bowl. Lennart could get his claws or teeth under it and prise the hatch open. Having the servo hold it shut all the time wasn't enough. He still got it open.",
        "d_lucka_try2": "Attempt 2: a glued-on surround",
        "d_lucka_try2_text": "First the hatch got a new shape without the trim, and a thin surround was glued round the bowl, 1.5 mm higher than the hatch. It wasn't enough. Lennart bit off the back end of the surround on the left and got at the hatch edge where the surround ended, and he could still grab the hatch along the long side.",
        "d_lucka_fix": "Attempt 3: a new box",
        "d_lucka_s1_t": "The surround is part of the box", "d_lucka_s1": "The wall is printed in one piece with the bowl and runs all the way round the hatch, back to the house and forward to the mailbox. There is no loose end to bite.",
        "d_lucka_s2_t": "Higher and tighter", "d_lucka_s2": "The wall stands about 7 mm above the hatch, against 1.5–2 mm before, and the gap to the hatch is 0.4 mm instead of 0.7. The top slopes outwards, so there is no edge to set claws against.",
        "d_lucka_s3_t": "No trim", "d_lucka_s3": "The hatch has nothing to grab. The front edge is a 1 mm rounded nose, the top is a gentle curve and the short sides are rounded.",
        "d_lucka_s4_t": "The rain", "d_lucka_s4": "Small holes in front of the hatch edge and a channel in the bottom let the rainwater out, so the hatch doesn't freeze shut.",
        "d_lucka_s5_t": "The mailbox", "d_lucka_s5": "The mailbox roof came off easily. Now it is held by a snap hook, and the servo has a larger hole.",
        "d_lucka_s6_t": "New servo", "d_lucka_s6": "The hatch servo stopped working and has been replaced with a stronger one with metal gears. It is released after every move instead of holding against the hatch all the time.",
        "d_lucka_check": "Checked in the 3D model: the hatch opens all the way without touching the wall, and nothing collides with the house or the mailbox.",
        "d_lucka_status": "Status", "d_lucka_status_text": "The new box and servo have been on the house since 8 December. Not yet tested on Lennart, but fingers crossed for his next visit.",
        "d_hw": "Hardware",
        "d_hw_list": "Raspberry Pi 5|Raspberry Pi Camera Module 3 Wide|Waveshare 2″ screen (ST7789, 320 × 240)|PCA9685 servo board|MG90S servo for the hatch|360° servo for the pick disc|3D-printed house in Falu red, PETG",
        "d_sw": "Software",
        "d_sw_text": "Python on both the station and the server. Recognition is YOLOv8n trained on Open Images V7 (Ultralytics, AGPL-3.0), and the double-check is MobileNetV2 trained on ImageNet (ONNX Model Zoo, Apache-2.0). Both run with ONNX Runtime. The video is streamed as HLS. Every library, model and licence is listed in the project.",
        "d_ai": "Built with AI",
        "d_ai_text": "Everything here, from the 3D model and the wiring to the code and the website, I built together with AI (Claude by Anthropic) during the SweClockers/ASUS contest “Gick inte. Nu går det.”, starting on 27 October 2026. Every change and every decision is saved, and the token usage is accounted for.",
        "d_trailer": "The trailer", "d_trailer_lead": "The whole story of Lennart and his feeding station, on film.", "d_trailer_text": "Watch the film.", "d_trailer_link": "Watch the trailer",
        "d_trailer_play": "PLAY TRAILER", "d_trailer_yt": "Plays from YouTube.", "d_trailer_soon": "COMING SOON", "d_trailer_soon_text": "It isn't quite finished yet.",
        "d_status_h": "Technical status",
        "s_seen": "Last heard from", "s_camera": "Camera", "s_display": "Screen", "s_fps": "Frames per second",
        "s_temp": "Temperature", "s_net": "Connection", "s_uptime": "Running for",
        "s_version": "Station version", "s_message": "Message",
        "d_privacy": "Privacy",
        "d_contact": "Contact Marcus",
        "d_contact_text": "Questions about Lennart, the feeding station or the build? Found a bug on the site? Write here and the message goes to Marcus.",
        "c_name": "Name", "c_optional": "(optional)", "c_reply": "How can I reach you?", "c_reply_ph": "Email, if you'd like a reply",
        "c_text": "Message", "c_send": "Send",
        "c_note": "The message is stored on the lennart.cam server and read only by Marcus. Leave contact details only if you'd like a reply. Your IP address is not stored.",
        "js_c_sending": "Sending…", "js_c_ok": "Thanks! Your message has been sent to Marcus.", "js_c_empty": "Please write a message first.",
        "js_c_err": "The message couldn't be sent. Please try again in a moment.",
        "js_ny_before": "Countdown to {y} on the screen in the house", "js_ny_after": "Happy {y} from Lennart!",
        "d_privacy_text": "People are blurred in the live video, and a picture showing a person is never published in the log: the event is kept, but the picture is withheld. No cookies and no stored IP addresses. Unique visitors are counted with a one-time code that is discarded every night, and clicks on Vote for Lennart are counted without storing anything about you. The trailer is loaded from YouTube only when you press play. Pictures are removed on request. Messages from the contact form are kept until Marcus deletes them, and are deleted on request.",
        "js_waking": "WAKING THE CAMERA …",
        "js_ai_none": "AI · NOTHING IN VIEW", "js_ai_one": "AI · 1 ANIMAL", "js_ai_many": "AI · {n} ANIMALS",
        "js_nosignal": "NO SIGNAL",
        "replay_label": "Replay of moments the cameras caught", "replay_badge": "REPLAY", "replay_text": "The station is resting. Here are some moments the cameras caught.", "js_replay_see": "See the visit", "js_replay": "REPLAY", "js_pause_title": "A PAUSE IN TRANSMISSION",
        "js_pause_text": "The camera is resting its eyes for a while. Lennart is doing fine without an audience.",
        "js_pause_foot": "The picture will come back by itself.",
        "js_offline": "The station can't be reached right now. The picture starts by itself when it's back.",
        "js_off": "The live picture is switched off right now.",
        "js_paused": "Paused while the tab is hidden.",
        "js_error": "The live picture couldn't be shown right now. It will try again shortly.",
        "js_viewers_one": "1 visitor", "js_viewers": "{n} visitors",
        "js_waiting1": "AWAITING", "js_waiting2": "VISITORS…", "js_scanning": "SCANNING", "js_off1": "STATION", "js_off2": "RESTING…", "js_off_sub": "The screen is switched off for a while. Back soon.",
        "js_latest": "Latest", "js_none_yet": "No visits recorded yet.",
        "js_sum_visit_one": "1 visit", "js_pass": "{from}–{to}", "js_pass_one": "{from}", "js_pass_more": "Show all {n} visits", "js_pass_less": "Show fewer", "js_sum_visits": "{n} visits", "js_sum_nut_one": "1 nut", "js_sum_nuts": "{n} nuts", "js_sum_denied": "{n} denied",
        "js_img_blocked": "IMAGE WITHHELD", "js_img_none": "NO IMAGE",
        "case_older": "Older", "case_newer": "Newer", "case_nav": "Browse the log",
        "js_rel_now": "just now", "js_rel_min": "{n} min ago", "js_rel_clock": "at {t}", "js_rel_yesterday": "yesterday at {t}", "js_rel_date": "{d} at {t}",
        "js_arrival": "LENNART IS HERE!", "js_arrival_text": "He was just let in. Watch the live feed.", "js_arrival_report": "See the report",
        "js_arrival_title": "● Lennart is here!",
        "js_ev_nut": "Lennart identified. 1 hazelnut dispensed.", "js_ev_seen": "Lennart identified.",
        "js_ev_nonut": "Lennart identified. No nut this time.",
        "js_ev_timeout": "Nut stop: today's nuts are gone. The hatch opened so he can see the empty bowl.",
        "js_to_a": "NO MORE", "js_to_b": "NUTS TODAY", "js_to_nuts": "NUTS", "js_to_given": "handed out today",
        "js_to_bowl": "THE BOWL", "js_to_empty": "IS EMPTY", "js_to_see": "See for yourself!",
        "js_ev_denied": "{who} denied. Case no. {no}.",
        "js_granted": "ADMITTED", "js_denied": "DENIED", "js_case": "CASE", "js_visit": "VISIT",
        "js_nut": "1 NUT", "js_nonut": "NO NUT", "js_nuts_of": "{n}/{max} NUTS", "js_timeout": "NUT STOP",
        "js_empty_today": "No events today yet. The station is on guard.",
        "js_empty": "No events yet. The station is on guard.",
        "js_loading": "Loading …",
        "js_today": "Today", "js_yesterday": "Yesterday", "js_pd_btn": "Play the day", "js_pd_title": "Lennart's day", "js_pd_of": "Visit {i} of {n}", "js_pd_prev": "Previous visit", "js_pd_next": "Next visit", "js_pd_pause": "Pause", "js_pd_play": "Play", "js_pd_close": "Close", "js_pd_loading": "Fetching the day's clips …", "js_pd_end": "That's the day. Play again?",
        "js_st_note": "Counted since {since}.",
        "js_threat_lag": "LOW", "js_threat_mattlig": "MODERATE", "js_threat_forhojd": "ELEVATED", "js_threat_hog": "HIGH", "js_threat_kritisk": "CRITICAL",
        "js_squirrel": "SQUIRREL", "js_unknown": "UNKNOWN", "js_person": "PERSON",
        "js_threat_word": "Threat level", "js_poster": "WANTED", "js_attempts": "Attempts", "js_last_seen": "Last seen", "js_first_seen": "First seen", "js_seen": "Seen", "js_case_word": "Case",
        "js_latest_case": "Latest case",
        "js_wanted_empty": "Nobody wanted yet. The station hasn't had to deny anyone.",
        "js_copied": "Link copied.",
        "js_confirm_delete": "Delete this event and its picture for good?",
        "js_deleted": "Deleted.",
        "js_works": "working", "js_broken": "fault",
        "js_online": "The station is running", "js_offline_state": "The station can't be reached", "js_no_contact": "No contact yet",
        "js_never": "never", "js_ago_s": "{n} s ago", "js_ago_m": "{n} min ago", "js_ago_h": "{n} h ago",
        "js_no": "no", "js_test_sending": "Sending: {name} …", "js_test_sent": "Sent: {name}.",
        "js_test_failed": "Failed: {why}", "js_test_warn": "Sent, but: {why}", "js_test_noserver": "Couldn't reach the server.",
    },
}

assert set(STRINGS["sv"]) == set(STRINGS["en"]), set(STRINGS["sv"]) ^ set(STRINGS["en"])

TEMPLATES = {p.stem: p.read_text(encoding="utf-8") for p in HERE.glob("*.html")}
TOKEN = re.compile(r"\{\{([tvr]):([a-z0-9_]+)\}\}")


def fill(template: str, lang: str, values: dict) -> str:
    strings = STRINGS[lang]

    def sub(m: re.Match) -> str:
        kind, key = m.group(1), m.group(2)
        if kind == "t":
            return html.escape(strings[key])
        value = values[key]
        return str(value) if kind == "r" else html.escape(str(value))
    return TOKEN.sub(sub, template)


def other(lang: str) -> str:
    return "en" if lang == "sv" else "sv"


def render(page: str, lang: str, *, title: str, description: str, alt_path: str, body_values: dict | None = None,
           og_image: str = "", canonical: str = "", host: str = "lennart.cam", server_version: str = "") -> str:
    values = dict(body_values or {})
    values.update({"lang": lang, "repo": REPO_URL, "server_version": server_version})
    content = fill(TEMPLATES[page], lang, values)
    base = f"https://{host}"
    path_sv = alt_path if lang == "en" else canonical
    path_en = canonical if lang == "en" else alt_path
    head = [f'<link rel="canonical" href="{html.escape(base + canonical)}">',
            f'<link rel="alternate" hreflang="sv" href="{html.escape(base + path_sv)}">',
            f'<link rel="alternate" hreflang="en" href="{html.escape(base + path_en)}">',
            f'<meta property="og:title" content="{html.escape(title)}">',
            f'<meta property="og:description" content="{html.escape(description)}">',
            f'<meta property="og:url" content="{html.escape(base + canonical)}">',
            '<meta property="og:type" content="website">',
            f'<meta property="og:locale" content="{"sv_SE" if lang == "sv" else "en_GB"}">',
            # Delningsbilden: rapportens eget kort, annars sajtens bild på rätt språk (tools/og/).
            f'<meta property="og:image" content="{html.escape(base + (og_image or f"/static/og/lennart-{lang}.jpg?v=20261130"))}">',
            '<meta property="og:image:width" content="1200">', '<meta property="og:image:height" content="630">',
            f'<meta property="og:image:alt" content="{html.escape(STRINGS[lang]["og_alt"])}">',
            '<meta name="twitter:card" content="summary_large_image">']
    js = {k[3:]: v for k, v in STRINGS[lang].items() if k.startswith("js_")}
    js.update({"lang": lang, "routes": {p: r[lang] for p, r in ROUTES.items()}, "caseurl": CASE_PREFIX[lang]})
    current = "log" if page == "case" else page
    tabs = "".join(
        f'<a href="{ROUTES[p][lang]}"{CURRENT if p == current else ""}>'
        f'{ICONS[p]}<span>{html.escape(STRINGS[lang]["tab_" + p])}</span></a>'
        for p in ("live", "log", "wanted", "about"))
    layout = {"lang": lang, "title": title, "description": description, "head": "\n".join(head),
              "content": content, "tabs": tabs, "alt_path": alt_path,
              "i18n": json.dumps(js, ensure_ascii=False).replace("</", "<\\/"),
              "page": page, "repo": REPO_URL, "server_version": server_version,
              "home": ROUTES["live"][lang], "other": other(lang)}
    return fill(TEMPLATES["layout"], lang, layout)


CURRENT = ' aria-current="page"'
_svg = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{}</svg>'
ICONS = {
    "live": _svg.format('<rect x="2" y="6" width="14" height="12" rx="2"/><path d="m16 10 6-3v10l-6-3"/>'),
    "log": _svg.format('<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>'),
    "wanted": _svg.format('<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3"/>'),
    "about": _svg.format('<path d="M4 4h12l4 4v12H4z"/><path d="M8 12h8M8 16h5"/>'),
}


def hw_list(lang: str) -> str:
    return "".join(f"<li>{html.escape(item)}</li>" for item in STRINGS[lang]["d_hw_list"].split("|"))


PLAY_ICON = ('<svg width="56" height="56" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" '
             'stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10.5"/><path d="M10 8.2v7.6l6-3.8z"/></svg>')


VIDEO_FILE = re.compile(r"\.(mp4|webm|m4v|mov)(\?.*)?$", re.I)
YOUTUBE = re.compile(r"^https://(?:www\.)?(?:youtu\.be/|youtube\.com/watch\?v=)([A-Za-z0-9_-]{11})")


def trailer_section(lang: str) -> str:
    """Trailern på Om Lennart, bredvid huset i 3D.

    Utan länk (TRAILER_URL) visas en platshållare: KOMMER SNART. Är länken en videofil (.mp4, .webm)
    visas den i en videospelare med fullskärmsknapp. Annars blir rutan en länk till filmen.
    """
    s = STRINGS[lang]
    head = (f'<section class="panel duo" id="trailer" aria-labelledby="dTrailer"><h2 id="dTrailer">{html.escape(s["d_trailer"])}</h2>'
            f'<p>{html.escape(s["d_trailer_lead"])}</p>')
    if not TRAILER_URL:
        return (head + f'<div class="trailer soon"><div class="scan" aria-hidden="true"></div>{PLAY_ICON}'
                f'<b>TRAILER</b><span class="soon-tag">{html.escape(s["d_trailer_soon"])}</span>'
                f'<p>{html.escape(s["d_trailer_soon_text"])}</p></div></section>')
    yt = YOUTUBE.match(TRAILER_URL)
    if yt:
        # YouTube laddas först när besökaren trycker på play (lss.js), så att inget hämtas från Google innan dess.
        # Stillbilden ligger hos oss: server/static/trailer-poster.jpg.
        return (head + f'<div class="trailer yt" data-yt="{yt.group(1)}" data-title="{html.escape(s["d_trailer"])}">'
                f'<img src="/static/trailer-poster.jpg" alt="" width="1280" height="720" loading="lazy">'
                f'<button type="button" class="ytplay">{PLAY_ICON}<span>{html.escape(s["d_trailer_play"])}</span></button>'
                f'<span class="ytnote">{html.escape(s["d_trailer_yt"])}</span></div></section>')
    if VIDEO_FILE.search(TRAILER_URL):
        return (head + f'<video class="trailer-video" src="{html.escape(TRAILER_URL)}" controls playsinline preload="metadata" '
                f'aria-label="{html.escape(s["d_trailer"])}"></video></section>')
    return (head + f'<a class="trailer" href="{html.escape(TRAILER_URL)}"><div class="scan" aria-hidden="true"></div>{PLAY_ICON}'
            f'<b>TRAILER</b><span class="soon-tag">{html.escape(s["d_trailer_link"])}</span>'
            f'<p>{html.escape(s["d_trailer_text"])}</p></a></section>')


def case_nav(lang: str, older: str | None, newer: str | None) -> str:
    """Pilarna på rapportsidan: till händelsen före och efter i loggen."""
    s = STRINGS[lang]
    left = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="m15 18-6-6 6-6"/></svg>'
    right = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>'
    def link(eid, rel, inner):
        if not eid:
            return f'<span aria-disabled="true">{inner}</span>'
        return f'<a href="{html.escape(CASE_PREFIX[lang] + eid)}" rel="{rel}" data-nav="{rel}">{inner}</a>'
    return (f'<nav class="casenav" aria-label="{html.escape(s["case_nav"])}">'
            + link(older, "prev", f'{left}{html.escape(s["case_older"])}')
            + link(newer, "next", f'{html.escape(s["case_newer"])}{right}') + '</nav>')


def case_values(e: dict, lang: str, older: str | None = None, newer: str | None = None) -> tuple[str, str, dict]:
    """Titel, beskrivning och värden till rapportsidan för en händelse (events.EventStore.get)."""
    import events                                  # här, så att webbplats.py går att läsa in ensam
    s = STRINGS[lang]
    denied = e["kind"] == "denied"
    no = f"{e['no']:04d}"
    name = e["species"][lang]
    heading = (s["case_no"] if denied else s["visit_no"]).format(no=no)
    who = s["who_unknown"].format(name=name, name_lower=name.lower()) if denied else "Lennart"
    timeout = not denied and e.get("reason") == "daylimit"
    stamp = "ACCESS DENIED" if denied else s["js_timeout"] if timeout else "ACCESS GRANTED"   # NÖTSTOPP (2026-12-24)
    ordinal = events.ordinal(e["attempt"], lang)
    history = (s["history_denied"] if denied else s["history_granted"]).format(ord=ordinal)
    history = history[:1].upper() + history[1:]
    action = s["action_denied"] if denied else s["action_timeout"] if timeout else s["action_nut"] if e["nut"] else s["action_nonut"]
    if not denied and e.get("nuts"):
        action = f'{action} ({s["action_nuts_of"].format(n=e["nuts"][0], max=e["nuts"][1])})'   # 2026-12-24
    threat = events.THREAT[lang][e["threat"]] if denied else s["threat_none"]
    if e.get("via") == "cam2":
        action = f"{action} ({s['via_cam2']})"
    if e["img"]:
        x1, y1, x2, y2 = (v * 100 for v in e["box"])
        # Utan procent: modellens säkerhet är sällan hög och säger besökarna lite (Marcus 2026-11-29).
        label = f"LENNART · {s['js_squirrel']}" if not denied else f"{s['js_unknown']} · {name.upper()}"
        alt = s["photo_alt"].format(who=who, time=events.clock(e["t"], lang))
        photo = (f'<img src="{html.escape(e["img"])}" alt="{html.escape(alt)}" width="960" height="540">'
                 f'<div class="detbox{" denied" if denied else ""}{" low" if y1 < 9 else ""}" '
                 f'style="left:{x1:.2f}%;top:{y1:.2f}%;width:{x2 - x1:.2f}%;height:{y2 - y1:.2f}%" aria-hidden="true">'
                 f'<span>{html.escape(label)}</span></div>'
                 f'<span class="stampmark {"timeout" if timeout else e["kind"]}" aria-hidden="true">{stamp}</span>')
        if (x2 - x1) < 1 and (y2 - y1) < 1:      # bara kamera 2 såg honom: ingen ruta på kamera 1:s bild
            photo = photo.split('<div class="detbox')[0] + photo[photo.index('<span class="stampmark'):]
    elif e["blocked"]:
        photo = (f'<div class="blocked"><b>{html.escape(s["img_blocked"])}</b>'
                 f'<span>{html.escape(s["img_blocked_note"])}</span></div>')
    else:
        photo = f'<div class="blocked"><b>{html.escape(s["img_none"])}</b></div>'
    save = (f'<a class="btn" href="{html.escape(e["card"])}" download="lennart-{e["kind"]}-{no}.jpg">'
            f'{html.escape(s["save_image"])}</a>') if e["card"] else ""
    report = e["report"][lang]
    named = e.get("title") or ""          # namnet Marcus gett besöket (2026-12-01)
    title = f"{named + ' · ' if named else ''}{stamp} · {heading} · {who} · Lennart.cam"
    casetitle = f'<p class="casetitle">”{html.escape(named)}”</p>' if named else ""
    values = {"id": e["id"], "log": ROUTES["log"][lang], "casenav": case_nav(lang, older, newer), "report_kind": s["report_denied" if denied else "report_granted"],
              "heading": heading, "photo": photo, "date": events.date_text(e["t"], lang),
              "time": events.clock(e["t"], lang), "who": who,
              "action": action,
              "threat": threat, "threat_class": "hot" if denied and e["threat"] in ("forhojd", "hog") else "",
              "history": history, "report": report, "save": save,
              "share_title": f"{named} · {stamp}" if named else f"{stamp} · {who}", "share_text": report, "casetitle": casetitle}
    incident = e["id"] == events.INCIDENT_EVENT
    values["incident"] = lucka_section(lang) if incident else ""
    values["firstcam"] = "cam2" if incident else ""     # spelaren börjar med kamera 2, som ser luckan
    values["caseclass"] = " incident" if incident else ""   # utan faktarutan, och Dela längst ner (lss.css)
    return title, report, values


def lucka_section(lang: str) -> str:
    """Incidenten med luckan, under rapporten för besöket där Lennart bänder upp den (events.INCIDENT_EVENT):
    problemet, före och efter i 3D, snitten och lösningen. Klippet visas redan överst på rapporten."""
    from lucka_snitt import SKAL, GAMMAL, GAMMAL_LIST, SKAL3, LUCKA3
    s = STRINGS[lang]; e = lambda k: html.escape(s[k])

    def lbl(x, y, text, x2=None, y2=None, cls=""):
        line = f'<path class="ls-lead" d="M{x2},{y2} L{x},{y}"/>' if x2 is not None else ""
        return f'{line}<text x="{x}" y="{y}" class="ls-t {cls}">{html.escape(text)}</text>'

    def svg(after: bool) -> str:
        # Utsnittet: y från -53 mm (vänster, framför huset), 10 enheter per mm. Före: z ner från 37 mm, skålens
        # framsida x 70 och kant y 90. Efter (nya lådan, 2026-12-09): z ner från 41 mm, eftersom väggen står högre.
        # Framsidan är x 20, väggens topp y 21, luckans nos x 77 och skålens kant under nosen y 130.
        if after:
            g = [f'<path class="ls-skal" d="{SKAL3}"/>', f'<path class="ls-lucka" d="{LUCKA3}"/>',
                 '<path class="ls-claw" d="M75.5,4 L75.5,112" marker-end="url(#lsarrow)"/>',
                 '<path class="ls-stop" d="M68,130 L86,130"/>',
                 lbl(96, 14, s["d_lucka_l_wall"], 72, 28),
                 lbl(118, 64, s["d_lucka_l_gap"], 77, 74),
                 lbl(140, 116, s["d_lucka_l_lid"], cls="ls-on"),
                 lbl(108, 150, s["d_lucka_l_stop"], 84, 134, "ls-bad"),
                 lbl(108, 178, s["d_lucka_l_bowl"], 98, 172)]
        else:
            g = [f'<path class="ls-skal" d="{SKAL}"/>', f'<path class="ls-lucka" d="{GAMMAL}"/>',
                 f'<path class="ls-list" d="{GAMMAL_LIST}"/>',
                 '<path class="ls-claw" d="M34,205 C40,150 48,110 58,96 C61,92 63,92 64,96" marker-end="url(#lsarrow)"/>',
                 lbl(4, 16, s["d_lucka_l_list"], 58, 40),
                 lbl(150, 76, s["d_lucka_l_lid"], cls="ls-on"), lbl(108, 160, s["d_lucka_l_bowl"], 99, 150)]
        return ('<svg class="lucka-cut" viewBox="0 0 230 220" aria-hidden="true"><defs><marker id="lsarrow" viewBox="0 0 10 10" '
                'refX="6" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10z" '
                'class="ls-head"/></marker></defs>' + "".join(g) + "</svg>")

    def fig(after: bool) -> str:
        k = "after" if after else "before"
        img = "ny" if after else "fore"   # efter.jpg (version 12 med limmad sarg) visas inte sedan 2026-12-09
        return (f'<figure class="lucka-fig {k}"><figcaption><b>{e("d_lucka_" + k)}</b> {e("d_lucka_" + k + "_v")}</figcaption>'
                f'<img src="/static/lucka/{img}.jpg" width="1050" height="675" alt="{e("d_lucka_" + k + "_alt")}" loading="lazy">'
                f'<div class="lucka-cutbox">{svg(after)}<p>{e("d_lucka_" + k + "_cut")}</p></div></figure>')

    steps = "".join(f'<li><b>{e(f"d_lucka_s{i}_t")}</b>{e(f"d_lucka_s{i}")}</li>' for i in range(1, 7))
    return (f'<section class="panel wide lucka" id="luckan" aria-labelledby="dLucka">'
            f'<h2 id="dLucka">{e("d_lucka")} <span class="lucka-tag">{e("d_lucka_tag")}</span></h2>'
            f'<p class="lucka-lead">{e("d_lucka_lead")}</p>'
            f'<div class="lucka-problem"><h3 class="label">{e("d_lucka_problem")}</h3><p>{e("d_lucka_problem_text")}</p>'
            f'<h3 class="label">{e("d_lucka_try2")}</h3><p>{e("d_lucka_try2_text")}</p></div>'
            f'<div class="lucka-duo">{fig(False)}{fig(True)}</div>'
            f'<h3 class="label lucka-fixh">{e("d_lucka_fix")}</h3><ol class="steps">{steps}</ol>'
            f'<p class="lucka-check">{e("d_lucka_check")}</p>'
            f'<p class="lucka-status"><span class="label">{e("d_lucka_status")}</span> {e("d_lucka_status_text")}</p></section>'
            # Svävande knapp ner till avsnittet, så att ingen missar det under klippet (2026-12-02, lss.js).
            f'<a class="luckamore" id="luckamore" href="#luckan" hidden><span aria-hidden="true">▼</span> {e("d_lucka_more")}</a>')
