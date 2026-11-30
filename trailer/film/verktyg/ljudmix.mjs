// Projekt Lennart - ljudmixen: den inspelade rosten (bearbetad) laggs mot ratt klipp, musiken laggs under och dackas nar rosten talar.
// Kor:  node film/verktyg/ljudmix.mjs      (bygger forst arbetskopian, sedan film/ljud/mix.wav, och lagger mixen pa arbetskopian och pa klippen i storyboarden)
// Kallor: "full recording.m4a" och "rost tillagg 0.3.m4a" (rosten), film/ljud/rostkedja.txt (EQ, de-esser, multibandkompressor, kompressor, limiter), film/verktyg/musik.py (musiken).
import { execFileSync, spawnSync } from 'node:child_process';
import { readFileSync, writeFileSync, existsSync, mkdirSync, copyFileSync, renameSync, readdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
const HERE = dirname(fileURLToPath(import.meta.url)), P = resolve(HERE, '..', '..'), SB = join(P, 'storyboard'), LJ = join(P, 'film', 'ljud'); mkdirSync(LJ, { recursive: true });
const ff = a => execFileSync('ffmpeg', ['-hide_banner', '-loglevel', 'error', '-y', ...a], { stdio: ['ignore', 'inherit', 'inherit'] });
const dur = f => +execFileSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f]).toString().trim();

const X03 = +(process.env.LENNART_03_EXTRA || 3.6);   // sa mycket langre 0.3 ar an forut (samma varde som i oppning.py)
// Replikerna: [klipp, sekunder in i klippet dar repliken borjar, start i inspelningen, slut i inspelningen]
// Den nya rosten for 5.1-7.3 (29/11): [klipp, sekunder in i klippet, start i filen, slut i filen]. Lagd mot bilden och, i 6.4, mot musikens slag.
const NY = join(P, 'rost del 5-7.m4a'), NY_T = 160.0;
const NY_SEG = [
  ['5.1', 0.57, 0.42, 2.80],     // Sen fick 3D-skrivaren pa kontoret ga varm. (0,85 s efter den gamla rosten, sa att bytet inte kommer tvart)
  ['5.2', 0.52, 3.58, 4.66],     // Fyrtioatta delar.
  ['5.2', 2.12, 5.13, 7.85],     // Alla blev inte ratt pa forsta forsoket.
  ['6.1', 0.52, 8.34, 12.76],    // I datorn passade dock allt perfekt. Varje del satt som ett smack.
  ['6.2', 3.82, 13.15, 19.46],   // Har ser du ocksa blomlador ... (stupror och blomlador landar ca 4,4 s in i 6.2)
  ['6.3', 1.48, 20.34, 21.92],   // Sen kom verkligheten. (slutar strax fore overtoningen till det riktiga huset)
  ['6.3', 3.58, 22.54, 23.95],   // Notterna fastnade. (under overtoningen)
  ['6.4', 1.29, 24.25, 25.97],   // Utskrivna delar passade inte.
  ['6.4', 3.31, 26.48, 28.40],   // Doseringen gjordes om fran grunden.
  ['6.4', 5.53, 28.98, 33.18],   // Raspberry Pi:n overhettades, fick kasta in en flakt istallet.
  ['6.4', 9.98, 34.55, 35.62],   // Kamerafonstret? (forsta rutan har dykt upp)
  ['6.4', 11.23, 36.04, 39.36],  // Dar fick delen av en forpackning knappcellsbatterier fungera. (slutar fore snappet, slag 24)
  // Fran "Silikon" och framat var replikerna forskjutna med en mening fram till 30/11 ("Fel a-" och "-rt" hamnade i olika bitar).
  // Ratt lagen kontrollerades 30/11 med taligenkanning (faster-whisper) pa korta bitar av filen. Varje mening laggs nu hel, utan klipp inuti.
  ['6.4', 16.20, 40.70, 42.95],  // Silikon, lim, fler tester. ("Silikon, lim" pa fonstret slag 26-29, "fler tester" pa hyllan fran slag 29)
  ['6.4', 19.24, 43.02, 44.95],  // Till slut fick jag allt att lira. (over banken; "lira" nar skarmen slar om till ACCESS GRANTED, slag 34)
  ['7.1', 0.56, 45.80, 50.85],   // Och sa kom forsta riktiga besokaren. Men da, fel art. ("fel" 4,5 s in, nar skarmen visar ACCESS DENIED ca 4,4 s in)
  // 7.2 + 7.3 ar sedan 30/11 en obruten tagning (besok 0023, 09:40): Lennart hoppar in 3,6 s in i 7.2, skarmen slar om 4,6 s in.
  ['7.2', 2.00, 52.20, 53.86],   // Och sa ... Lennart. (just innan han hoppar in; delad i pausen efter "Lennart")
  ['7.2', 3.60, 53.88, 68.45],   // En behorig besokare, som ska belonas med en hasselnot. Sa ja, da var cirkeln sluten ... Och Lennart far ata i fred. (i ett svep; skarmen slar om under "behorig besokare", han hoppar ivag mot slutet)
].map(([k, o, a, b]) => [k, o, NY_T + a, NY_T + b, -1.2]);   // -1,2 dB efter kedjan: samma niva (LUFS) som de gamla replikerna i rostkanalen
const SEG = [
  ['0.1', 0.40, 0.40, 9.15],      // Okej, sa det har ar ett helt vanligt ... motoriserad precisionsdosering, (lopande over 0.1-0.3, som den ar inspelad)
  ['0.1', 9.15 + X03, 9.15, 12.36], // och fyrtioatta ... komponenter. 0.3 ar X03 s langre sedan 27/11 (plockskivan), sa repliken delas i pausen 8,91-9,41 och resten kommer X03 s senare, mot 0.4 som forut
  ...(existsSync(join(P, 'rost tillagg 0.3.m4a')) ? [['0.1', 9.16, 150.33, 153.60]] : []),   // tillagget i luckan: talet (150,38-153,39) borjar 0,30 s efter "precisionsdosering," (0,54 s var for langt, 28/11) och slutar 0,79 s fore "och fyrtioatta"
  ['0.5', 0.45, 12.97, 13.93],    // Inget konstigt.
  ['0.6', 0.12, 15.12, 16.50],    // Det vaktar notter.
  ['1.1', 0.50, 19.75, 23.63], ['1.2', 0.25, 24.00, 27.56], ['1.3', 0.60, 28.24, 29.65], ['1.4', 0.50, 30.29, 37.30],
  ['2.1', 0.60, 39.38, 43.17], ['2.2', 0.50, 43.97, 47.07], ['2.3', 0.80, 47.60, 56.00],
  ['2.4', 1.60, 56.93, 65.83],    // Sjalva tanken ar enkel ... ar det har en ekorre?
  ['2.5', 0.30, 66.73, 68.84],    // Ar svaret nej? Ja da hander ingenting.
  ['2.6', 2.90, 70.67, 71.47],    // Ar svaret ja?
  ['2.6', 4.20, 71.88, 73.36],    // Da finns det plotsligt mat.
  ['3.1', 0.60, 74.95, 78.70], ['3.2', 0.30, 79.50, 89.66],
  ['4.1', 0.35, 92.05, 110.02],   // inkopen: scenen ar renderad efter den har tagningen (scenens tid = inspelningens tid - 91,7)
  // 5.1-7.3 ar sedan 29/11 den nya inspelningen "rost del 5-7.m4a" (Recording 24), lagd efter inspelningen fran NY_T s (tiderna nedan ar NY_T + tid i filen).
  // Den ersatter de gamla replikerna i 5.1, 5.3, 6.1, 6.3 och 7.3. Utan filen anvands de gamla.
  ...(existsSync(NY) ? NY_SEG : [['5.1', 0.40, 113.15, 115.76], ['5.3', 0.40, 117.09, 122.47]]),
  ...(existsSync(NY) ? [] : [['6.1', 0.60, 126.15, 128.52]]),  // (gammal) Sa har ser det ut. Jag namnde att det var manga delar.
  ...(existsSync(NY) ? [] : [['6.3', -1.50, 128.86, 133.25]]), // (gammal) Men det var viktigt for Lennart ...
  ...(existsSync(NY) ? [] : [['7.3', 0.50, 136.25, 146.83]]),
];

execFileSync('node', [join(HERE, 'arbetskopia.mjs')], { stdio: 'inherit' });
const cuts = JSON.parse(readFileSync(join(SB, 'arbetskopia.json'), 'utf8')), AK = join(SB, 'arbetskopia.mp4'), TOT = dur(AK), at = no => cuts.find(c => c[0] === no)[1];

const MU = join(LJ, 'musik.wav');
// Blenders Python har numpy. Satt BLENDER_PYTHON om den inte hittas automatiskt.
function blenderPython() {
  if (process.env.BLENDER_PYTHON) return process.env.BLENDER_PYTHON;
  const rotter = ['W:/Blender', 'C:/Program Files/Blender Foundation', '/Applications/Blender.app/Contents/Resources', '/usr/share/blender'];
  for (const r of rotter) {
    if (!existsSync(r)) continue;
    const stack = [[r, 0]];
    while (stack.length) {
      const [d, n] = stack.pop(); let items = []; try { items = readdirSync(d); } catch { continue; }
      for (const x of items) {   // python i en bin-mapp under Blenders versionsmapp, t.ex. 5.2/python/bin/python.exe
        const p = join(d, x); if (/^python(3(\.\d+)?)?(\.exe)?$/.test(x) && /[\\/]bin$/.test(d)) return p;
        if (n < 4 && !/\.(exe|dll|txt|py|json|md|zip|blend)$/i.test(x) && !['scripts', 'datafiles', 'lib', 'site-packages', 'include'].includes(x)) stack.push([p, n + 1]);
      }
    }
  }
  return 'python3';
}
const PYX = blenderPython();
// 1. rosten: forst rost.py (niva fras for fras, andetag sanks), sedan kedjan i rostkedja.txt (klickborttagning, EQ, de-esser, multiband, kompressor, mattnad, limiter)
const ROST = join(LJ, 'rost_bearbetad.wav'), KEDJA = readFileSync(join(LJ, 'rostkedja.txt'), 'utf8').trim();
const RA = join(LJ, 'rost_ra.wav'), FRAS = join(LJ, 'rost_fraser.wav');
// Tillagget i 0.3 ("rost tillagg 0.3.m4a", inspelat 27/11) laggs efter inspelningen, fran TILL_T s, sa att det gar genom samma rost.py och kedja.
// Det ar ca 7 dB starkare och ljusare an originalet. TILL_EQ ar uppmatt mot originalets medelspektrum (oktavband, tal 0,4-37 s) och volymen i slutet mot fraserna fore och efter i inspelningen.
const TILL = join(P, 'rost tillagg 0.3.m4a'), TILL_T = 150.0;
const TILL_EQ = "firequalizer=gain_entry='entry(63,0);entry(100,-3.5);entry(160,-0.5);entry(250,3.5);entry(400,3);entry(630,1);entry(1000,0);entry(1600,-2.5);entry(2500,-2);entry(4000,-3.5);entry(6300,-8);entry(10000,-4.5);entry(16000,-6)',volume=-3.8dB";
// Den nya rosten for 5.1-7.3 ("rost del 5-7.m4a", Recording 24, 29/11): samma mikrofon, men talet ar ca 14 dB svagare och bruset lika starkt (langre fran mikrofonen).
// Darfor: hojning 14 dB, brusreducering (anlmdn) sa att bruset hamnar lika langt under talet som i originalet (ca 48 mot 46 dB efter kedjan),
// och en EQ som kompenserar halva skillnaden i klang mot originalet (mer bas och lagmellanregister, mindre diskant). Variant E, vald av Marcus 29/11 (hel kompensation lat burkigt).
// Forsta repliken (0-3,2 s i filen) ar inspelad innan inspelningsprogrammets brusreducering stallt in sig: mer brus (29 mot 45 dB under talet), 3 dB svagare och 2-3 dB ljusare.
// Den far darfor starkare brusreducering och en extra EQ mot resten av inspelningen. Gransen 3,2 s ligger i tystnaden fore "Fyrtioatta delar".
const NY_RAD1_SLUT = 3.2;
const NY_EQ = "volume=14dB,anlmdn=s=0.002,highpass=f=80,firequalizer=gain_entry='entry(100,1.5);entry(160,2.5);entry(250,2);entry(400,1.5);entry(630,1);entry(1000,0);entry(1600,-1.5);entry(2500,-2.5);entry(4000,-3.5);entry(6300,-5);entry(10000,-5);entry(16000,-6)',volume=5dB";
const NY_RAD1 = NY_EQ.replace('anlmdn=s=0.002', 'anlmdn=s=0.005') + ",firequalizer=gain_entry='entry(100,3);entry(160,1.5);entry(250,0);entry(400,0);entry(630,1);entry(1000,0);entry(1600,-3.5);entry(2500,-2.5);entry(4000,-1.5);entry(6300,-2);entry(10000,-2);entry(16000,-2)'";
{
  const in_ = ['-i', join(P, 'full recording.m4a')], fc = [`[0:a]aformat=sample_rates=48000:channel_layouts=mono,apad=whole_dur=${TILL_T}[a0]`]; let n = 1, kedja = '[a0]';
  if (existsSync(TILL)) { in_.push('-i', TILL); fc.push(`[${n}:a]aformat=sample_rates=48000:channel_layouts=mono,${TILL_EQ}${existsSync(NY) ? `,apad=whole_dur=${NY_T - TILL_T}` : ''}[a${n}]`); kedja += `[a${n}]`; n++; }
  else if (existsSync(NY)) fc[0] = `[0:a]aformat=sample_rates=48000:channel_layouts=mono,apad=whole_dur=${NY_T}[a0]`;
  if (existsSync(NY)) { in_.push('-i', NY); fc.push(`[${n}:a]aformat=sample_rates=48000:channel_layouts=mono,asplit[n1][n2];[n1]atrim=0:${NY_RAD1_SLUT},${NY_RAD1}[n1b];[n2]atrim=${NY_RAD1_SLUT},asetpts=PTS-STARTPTS,${NY_EQ}[n2b];[n1b][n2b]concat=n=2:v=0:a=1[a${n}]`); kedja += `[a${n}]`; n++; }
  if (n > 1) ff([...in_, '-filter_complex', fc.join(';') + `;${kedja}concat=n=${n}:v=0:a=1[o]`, '-map', '[o]', '-c:a', 'pcm_s32le', RA]);
  else ff([...in_, '-ac', '1', '-ar', '48000', '-c:a', 'pcm_s32le', RA]);
}
execFileSync(PYX, [join(HERE, 'rost.py'), RA, FRAS], { stdio: 'inherit' });
ff(['-i', FRAS, '-af', KEDJA, '-ar', '48000', '-c:a', 'pcm_s24le', ROST]);

// 2. rostsparet: varje replik klipps ut med korta toningar och laggs pa sin plats
const parts = SEG.map(([no, off, a, b, g], i) => `[0:a]atrim=${a}:${b},asetpts=PTS-STARTPTS,${g ? `volume=${g}dB,` : ''}afade=t=in:d=0.02,afade=t=out:st=${(b - a - 0.04).toFixed(3)}:d=0.04,adelay=${Math.round((at(no) + off) * 1000)}:all=1[s${i}]`);
const VO = join(LJ, 'rostspar.wav');
ff(['-i', ROST, '-filter_complex', parts.join(';') + ';' + SEG.map((_, i) => `[s${i}]`).join('') + `amix=inputs=${SEG.length}:normalize=0,apad=whole_dur=${TOT.toFixed(3)}[o]`, '-map', '[o]', '-ac', '1', '-c:a', 'pcm_s24le', VO]);

// 3. musiken: genereras i ratt langd. Oppningen ar gles, huvuddelen borjar nar akt 1 borjar.
// Finns en egen lat i projektmappen anvands den (System Online.mp3, gjord i Suno, -15 LUFS -> sanks 5 dB till samma referens som den genererade musiken).
const LAT = join(P, 'System Online.mp3'), egen = existsSync(LAT);
const MUSIK_IN = 1.0 + X03;   // titeln (0.6) forlangdes 1 s den 17/11 och 0.3 X03 s den 27/11. Musiken borjar lika mycket senare, sa att den ligger kvar mot allt efter titeln (byggklippen i 6.1 ar lagda pa dess slag)
// 6.4 (Bakom kulisserna, 28/11) ar 40 slag lang (28 fran borjan, 36 fran 29/11, 40 fran 30/11). Musiken forlangs med lika mycket: de sju takterna fore scenen spelas en gang till,
// med 30 ms overtoning i skarvarna (samma lage i takten pa bada sidor). Da ligger resten av latten kvar mot del 7 som forut.
const C64 = cuts.find(c => c[0] === '6.4'), BAK = C64 ? +(at('7.1') - at('6.4')).toFixed(3) : 0, A64 = C64 ? at('6.4') - MUSIK_IN : 0, XF = 0.03;
// 7.1 (faglen) forlangdes 29/11 fran 5 s med hela takter (4 slag a 0,603 s = 2,412 s), eftersom de riktiga klippen blir ca 7 s. Takterna fore 7.1 spelas en gang till
// pa samma satt, sa att resten av latten (och slutet) ligger kvar mot 7.2-7.4. Klipp darfor 7.1 till 5 s + hela takter (7,41 s for en takt).
const TAKT = 4 * 0.603, EX71 = Math.max(0, Math.round((at('7.2') - at('7.1') - 5.0) / TAKT)) * TAKT, A71 = at('7.1') - MUSIK_IN - BAK;   // A71: 7.1 i latens egen tid
// 7.4 (Formiddagens besok fran lennart.cam, 30/11) ar 20 slag efter 7.3. Latens slut lag forut i slutet av 7.3, sa fem takter i 7.3
// spelas en gang till (fran taktstrecket narmast 7.3:s borjan). Da kommer latens avslutning under besoken i 7.4 i stallet.
// 7.4 ar sista scenen sedan 30/11 (fageln pa taket, 7.5, togs bort). Slutet pa 7.4 = filmens slut.
const C74 = cuts.find(c => c[0] === '7.4');
const P74 = C64 ? at('6.4') + 0.195 + Math.round((at('7.3') - at('6.4') - 0.195) / TAKT) * TAKT : 0, A74 = P74 - MUSIK_IN - BAK - EX71;   // taktstreck i filmen -> latens tid
// Sa manga hela takter att latens slut (och dess egen uttoning) hamnar vid filmens slut eller strax efter: da tonar den ut med bilden.
const EX74 = C74 && egen ? Math.max(0, Math.ceil((TOT - (P74 + dur(LAT) - A74)) / TAKT)) * TAKT : 0;
const INS = [[A64, BAK], [A71, EX71], [A74, EX74]].filter(([, l]) => l > 0);   // [lage i latens tid, langd som spelas en gang till]
const BITAR = []; let fran = 0;
for (const [p, l] of INS) { if (p - fran > 0.1) BITAR.push([fran, p + XF]); BITAR.push([p - l, p + XF]); fran = p; }   // 7.1 ligger dar 6.4 slutar i latens tid: da foljer takten direkt pa upprepningen
BITAR.push([fran]);
// Varje bit lases som en egen ingang ur latfilen (-ss/-t). Med asplit + atrim tappade ffmpeg de upprepade bitarna utan felmeddelande (28-29/11), sa latten tog slut vid 3:01.
const LATIN = BITAR.flatMap(([a, b]) => ['-ss', a.toFixed(3), ...(b === undefined ? [] : ['-t', (b - a).toFixed(3)]), '-i', LAT]);
const LATF = BITAR.length > 1 ? BITAR.slice(1).map((_, i) => `${i ? `[x${i - 1}]` : '[0:a]'}[${i + 1}:a]acrossfade=d=${XF}:c1=tri:c2=tri${i < BITAR.length - 2 ? `[x${i}];` : ','}`).join('') : '[0:a]';
if (egen) ff([...LATIN, '-filter_complex', `${LATF}volume=-5dB,adelay=${MUSIK_IN * 1000}:all=1,apad=whole_dur=${TOT.toFixed(3)},afade=t=out:st=${(TOT - 3).toFixed(3)}:d=3[o]`, '-map', '[o]', '-t', TOT.toFixed(3), '-ar', '48000', '-ac', '2', '-c:a', 'pcm_s16le', MU]);
else execFileSync(PYX, [join(HERE, 'musik.py'), MU, TOT.toFixed(2), at('1.1').toFixed(2)], { stdio: 'inherit' });

// 3b. ljudeffekterna: [klipp, sekunder in i klippet, ljud, niva i dB, {dur, pitch, pan}]. Tiderna foljer scenernas egna tidtabeller. Ljud med korta namn (pip, pop, klang ...) syntetiseras i effekter.py. Ovriga namn ar filer ur Kenneys ljudpaket (CC0, kenney.nl) i film/ljud/kenney.
const FX = [
  ['0.3', 3.20, 'knack', -20],                                                                                                    // noten landar i skalen (inget servoljud)
  ['1.2', 0.04, 'klick', -29], ['1.2', 1.56, 'klick', -29, { pan: -0.35 }], ['1.2', 2.60, 'klick', -29, { pan: 0.35 }],   // korten i 1.2 kommer fram, ett mjukt klick per kort
  ['0.5', 0.22, 'glitch_002', -29], ['0.5', 0.36, 'glitch_001', -33],   // LED-skarmen glitchar over till VERIFIERAR (rutorna 321-327)
  ['0.5', 1.70, 'pip', -24], ['0.5', 1.95, 'pip', -24], ['0.5', 2.20, 'pip', -24], ['0.6', 0.0, 'duns', -14],
  ['2.1', 0.6, 'impactWood_light_003', -21], ['2.1', 0.8, 'impactWood_light_004', -31],   // noten fran 1.4 landar bland de andra pa fatet och studsar
  ['2.1', 2.5, 'impactWood_light_000', -22], ['2.1', 3.3, 'impactWood_light_002', -22], ['2.1', 4.1, 'impactWood_light_001', -22],          // skatan pickar
  ['2.3', 3.2, 'klang', -27, { pitch: 0.75 }], ['2.3', 7.7, 'klick', -22],                // molnet, kameran sanks ner
  ['2.4', 5.3, 'slutare', -18], ['2.4', 8.9, 'pip', -25], ['2.4', 9.1, 'pip', -25], ['2.4', 9.3, 'pip', -25],
  ['2.5', 0.2, 'error_004', -21],
  ['2.5', 1.6, 'tallrik', -25, { dur: 1.4, pan: -0.15 }],                                                                            // nej-signalen slar ner i fatet, som snurrar ut (32,7 s i planen = 1,6 s in i 2.5)
  ['2.6', 1.95, 'slutare', -18], ['2.6', 3.7, 'confirmation_001', -20],
  ...Array.from({ length: 9 }, (_, i) => ['2.6', 4.65 + i * 0.075, 'pop', -19, { pitch: 1 + i * 0.09, pan: (i % 3 - 1) * 0.4 }]),                // notterna poppar upp
  ['3.1', 4.1, 'click_002', -25],   // fragan skickas
  ...Array.from({ length: 36 }, (_, i) => ['3.1', 0.9 + i / 12, ['tick_001', 'tick_002', 'tick_004'][i * 5 % 3], -27 + (i * 7 % 5) * 0.8, { pitch: 0.8 + (i * 13 % 7) * 0.06 }]),          // fragan skrivs
  ...Array.from({ length: 11 }, (_, i) => ['3.1', 4.8 + i / 10, 'tick_002', -31]),                                                   // svaret skrivs
  ['3.1', 6.0, 'klang', -27],                                                               // ritningen projiceras
  ['3.2', 8.6, 'klang', -24],                                                               // huset reser sig, skarmen tands
  ['4.1', 3.75, 'impactGeneric_light_000', -19], ['4.1', 5.1, 'impactGeneric_light_001', -20], ['4.1', 6.3, 'impactGeneric_light_002', -19], ['4.1', 7.25, 'impactGeneric_light_003', -21], ['4.1', 7.45, 'impactGeneric_light_004', -21],   // Pi, kamera, skarm, servon
  ...Array.from({ length: 11 }, (_, i) => ['4.1', 0.6 + 0.2 * i + 0.4, 'tick', -32 + (i % 3) * 0.7, { pitch: 0.85 + (i * 7 % 5) * 0.06, pan: [3, 4, 5, 9].includes(i) || i === 7 || i === 8 ? 0.45 : -0.45 }]),   // "en hel del grejer": ett svagt tick per sak i kanterna (akt_inkop.py, GREJER)
  ['4.1', 9.2, 'klang', -28],                                                                          // kablarna, skarmen tands
  ...Array.from({ length: 10 }, (_, i) => ['4.1', 9.35 + i * 0.04, 'impactMetal_light_00' + (i % 5), -28, { pan: (i - 4.5) / 6 }]),                             // skruvarna
  ...Array.from({ length: 7 }, (_, i) => ['4.1', 9.8 + i * 0.06, 'knack', -24, { pitch: 1.1 + i * 0.05 }]),                                       // notterna
  ['4.2', 0.63, 'duns', -22], ['4.2', 0.93, 'duns', -22], ['4.2', 1.23, 'duns', -22],        // filamentrullarna, rullen snurrar
  // titelns pixlar tands med sma klick (overgangarna har inga egna sus, Marcus ville inte ha dem)
  ...Array.from({ length: 18 }, (_, i) => ['0.6', 0.22 + ((i * 7) % 18) / 18 * 0.5, 'tick', -33 + (i % 3), { pitch: 0.8 + (i * 5 % 7) * 0.08, pan: ((i * 3) % 7 - 3) * 0.12 }]),
  // overgangen till 1.1 (vandbrickorna, titel_overgangar.py variant 1, vald 18/11): ett tick per vag av brickor som vands, fran ekollonet (vanster) och utat at hoger
  ...[1.97, 2.05, 2.12, 2.19, 2.25, 2.31, 2.37, 2.43, 2.49, 2.55, 2.61, 2.67].map((t, i) => ['0.6', t, 'tick', -31 - (i % 3), { pitch: 0.9 + (i * 5 % 7) * 0.05, pan: -0.45 + i / 11 * 0.9 }]),
  // utskriftsvaggen (akt_utskrift.py, atta riktiga timelapse-klipp sedan 19/11): ett latt klick per ruta som dyker fram (1.9 + 0.11 n s in i 5.2), en klang nar alla blir klara (9.1 s = 5.1 s in i 5.3)
  ...Array.from({ length: 7 }, (_, n) => { const t = 1.9 + 0.11 * (n + 1) + 0.25; return t < 4 ? ['5.2', t, 'klick', -27, { pitch: 0.8 + (n * 5 % 7) * 0.07, pan: ((n * 3) % 5 - 2) * 0.2 }] : ['5.3', t - 4, 'klick', -27, { pitch: 0.8 + (n * 5 % 7) * 0.07, pan: ((n * 3) % 5 - 2) * 0.2 }]; }),
  ['5.3', 5.1, 'klang', -23],
  // monteringen: varje del klickar pa plats 0,75 s efter att den borjat aka hem (tider ur STEPS i akt_montering.py, raknat fran 6.1)
  ...[4.0, 4.35, 4.7, 5.1, 5.45, 6.0, 6.3, 6.6, 7.3, 7.55, 7.8, 8.5, 9.1, 9.4, 9.7, 10.3, 10.6, 10.9, 11.15, 11.6, 12.0, 12.5, 13.1, 13.3, 13.5, 13.85, 14.1, 14.9, 15.3, 15.55, 16.1, 16.5, 17.1]
    .flatMap((t, i) => [6.6, 15.3, 15.55].includes(t) ? [['6.1', t + 0.75, 'duns', -19], ['6.1', t + 0.75, 'impactPlate_medium_00' + (i % 5), -20]] : [['6.1', t + 0.75, 'impactPlate_light_00' + (i * 3 % 5), -22, { pan: (i % 3 - 1) * 0.3 }]]),
  ['6.1', 16.02, 'klick', -27, { pitch: 0.75 }], ['6.1', 16.08, 'tick', -30, { pitch: 0.6 }],   // kuvertet glider ner i brevinkastet (KUV_T1 i akt_montering.py, 29/11)
  ['6.3', 0.3, 'klang', -26, { pitch: 0.75 }],
  // 6.4 (bakom_kulisserna.py, slag k ligger 0,195 + 0,603 k s in i scenen): ett klick per ruta (slag 14-15), saxen klipper (slag 17-19),
  // batteriet trillar ur och landar, bubblan snäpper på plats i kameraringen (slag 24, fonster_3d.py)
  ...[8.64, 9.24].map((t, i) => ['6.4', t, 'klick', -27, { pitch: 0.85 + i * 0.07, pan: (i - 0.5) * 0.35 }]),   // två rutor sedan 29/11
  ...[10.45, 11.05, 11.65].map((t, i) => ['6.4', t, 'tick', -24, { pitch: 1.5 + i * 0.05, pan: -0.3 }]),
  ...[6.22, 6.83, 7.43].map((t, i) => ['7.4', t, 'klick', -27, { pitch: 0.85 + i * 0.07, pan: [0.35, -0.35, 0.35][i] }]),   // rutorna tands i besoksvaggen (besoksvagg.py)
  ['6.4', 12.85, 'knack', -28, { pitch: 1.4, pan: -0.35 }],
  ['6.4', 14.67, 'klick', -22, { pitch: 1.1, pan: 0.35 }], ['6.4', 14.69, 'klang', -30, { pitch: 1.9, pan: 0.35 }],
];
// 0.3 med plockskivan: forslagen fran 27/11 (LENNART_03 som i oppning.py). Knacket nar noten landar i skalen ligger i FX ovan (A, B, RESA, SIM: 3,20 s in i 0.3).
// MONT: noten landar 3,33 s in, och ett klick per del nar sprangskissen glider ihop (servot, skivan, kapan, forradet).
{ const k = FX.findIndex(f => f[0] === '0.3' && f[2] === 'knack');
  const v = process.env.LENNART_03 || '', LAND = { MONT: 4.99, SIM: 4.00 };   // sekunder in i 0.3 dar noten slar i skalen (se plock_03.py)
  if (LAND[v]) FX[k] = ['0.3', LAND[v], 'knack', -20];
  if (v === 'MONT') FX.push(...[1.35, 1.60, 1.85, 2.20].map((t, i) => ['0.3', t, 'klick', -24 - i, { pitch: 0.8 + i * 0.07 }])); }
const KEN = join(LJ, 'kenney'), FXD = join(LJ, 'fx'); mkdirSync(FXD, { recursive: true });
for (const namn of new Set(FX.map(f => f[2]))) {      // Kenney-ljuden gors om till wav som effekter.py kan lasa
  const src = ['interface-sounds', 'impact-sounds'].map(p => join(KEN, p, 'Audio', namn + '.ogg')).find(existsSync);
  if (src && !existsSync(join(FXD, namn + '.wav'))) ff(['-i', src, '-ac', '1', '-ar', '48000', '-c:a', 'pcm_s16le', join(FXD, namn + '.wav')]);
}
const HAND = join(LJ, 'handelser.json'), EFX = join(LJ, 'effekter.wav');
writeFileSync(HAND, JSON.stringify(FX.map(([no, off, namn, db, o]) => [namn, +(at(no) + off).toFixed(3), db, o || {}])));
execFileSync(PYX, [join(HERE, 'effekter.py'), HAND, EFX, TOT.toFixed(2), FXD], { stdio: 'inherit' });

// 3c. rumston: ett svagt, jamnt brus under hela filmen sa att pauserna mellan replikerna inte blir digitalt tysta (-58 dB, drygt 38 dB under rosten)
const rumRa = join(LJ, 'rumston_ra.wav');
ff(['-f', 'lavfi', '-i', `anoisesrc=color=brown:amplitude=0.05:sample_rate=48000:seed=7:duration=${TOT.toFixed(3)}`, '-af', 'highpass=f=110,lowpass=f=2600', '-c:a', 'pcm_s24le', rumRa]);
const RUMNIVA = +spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-i', rumRa, '-af', 'astats', '-f', 'null', '-'], { encoding: 'utf8' }).stderr.match(/RMS level dB: (-?[0-9.]+)/)[1];
// 4. mixen: musiken ligger lagt och dackas ytterligare nar rosten talar, effekterna laggs ovanpa. Slutniva cirka -14 LUFS (uppmatt -13,8 i filmen 29/11).
//    Limitern tar -2 dB med fyrfaldig oversampling (192 kHz), sa att topparna ligger under -1 dB aven efter AAC-kodningen i filmen (forut -1,2 dB, som blev -0,5 dB efter kodningen).
const MIX = join(LJ, 'mix.wav');
ff(['-i', VO, '-i', MU, '-i', EFX, '-i', rumRa, '-filter_complex',
  // Rosten far en mycket svag, kort rumsklang (samma tre reflexer som effekterna, 23/41/67 ms). Musiken delas i tre band: mellanregistret (700-4500 Hz, dar rosten ligger) viker tydligt nar rosten talar, bas och diskant bara lite.
  `[0:a]aecho=1:1:23|41|67:0.06|0.045|0.03,asplit=4[v][s1][s2][s3];[1:a]volume=-7dB,acrossover=split=700 4500:order=4th[ml][mm][mh];[mm][s1]sidechaincompress=threshold=0.012:ratio=5:attack=25:release=600:knee=4[mmd];[ml][s2]sidechaincompress=threshold=0.015:ratio=1.6:attack=40:release=800:knee=4[mld];[mh][s3]sidechaincompress=threshold=0.015:ratio=1.6:attack=40:release=800:knee=4[mhd];[mld][mmd][mhd]amix=inputs=3:normalize=0[md];[3:a]volume=${(-58 - RUMNIVA).toFixed(2)}dB,afade=t=in:d=1,afade=t=out:st=${(TOT - 2).toFixed(3)}:d=2,pan=stereo|c0=c0|c1=c0[rt];[v]pan=stereo|c0=c0|c1=c0[vs];[vs][md][2:a][rt]amix=inputs=4:normalize=0,volume=1.9dB,aresample=192000,alimiter=limit=-2dB:attack=3:release=80:level=disabled,aresample=48000[o]`,
  '-map', '[o]', '-t', TOT.toFixed(3), '-c:a', 'pcm_s16le', MIX]);

// 5. mixen laggs pa arbetskopian och pa varje klipp i storyboarden
const tmp = join(LJ, 'ak_tmp.mp4');
ff(['-i', AK, '-i', MIX, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', tmp]); renameSync(tmp, AK); copyFileSync(AK, join(P, 'film', 'Lennart - arbetskopia.mp4'));
cuts.forEach(([no, t0, , , film], i) => {
  if (!film) return; const clip = join(SB, 'clips', no.replace('.', '_') + '.mp4'), d = (i + 1 < cuts.length ? cuts[i + 1][1] : TOT) - t0, t = join(LJ, 'k_tmp.mp4');
  ff(['-i', clip, '-ss', t0.toFixed(3), '-t', d.toFixed(3), '-i', MIX, '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart', t]); renameSync(t, clip);
});
console.log('mix klar', TOT.toFixed(1) + ' s');
