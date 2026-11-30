# Projekt Lennart - del 7 ur Marcus riktiga klipp vid huset (förberett 29/11, klippen filmas 30/11).
# Varje klipp läggs så att en nyckelhändelse hamnar där rösten väntar på den (repliker i NY_SEG i ljudmix.mjs):
#   7.1 (9,82 s): skatan (AI-genererad).   "Och så kom första riktiga besökaren. Men då, fel art." från 0,6 s, "fel" 4,5 s in -> ACCESS DENIED syns ca 4,4 s in.
#   7.2 (9,41 s): Lennart.  Hoppar in ca 1,2 s in. "Och så Lennart. En behörig besökare, som ska belönas med en hasselnöt." från 2,74 s,
#                           i ett svep: "behörig" 4,8 s in -> ACCESS GRANTED 4,6 s in. (30/11: 7.2 är besöket 09:14 från CAM 02.)
#   7.3 (11,5 s): Lennart äter, närbild med långsam inzoomning, under "Så ja, då var cirkeln sluten …".
#   (7.4, fågeln på taket, togs bort 30/11. 7.4 är nu besöken från lennart.cam, besoksvagg.py, och filmens sista scen.)
# Längderna ändras inte: musiken är förlängd så att 7.1 är 5 s + en takt (2,41 s), och filmen slutar på musiken.
# Klippen graderas som alla andra inspelade klipp (gradering.py) och läggs som storyboard/clips/7_X.mp4.
# Sedan tas klippet bort ur VANTAR i storyboarden (vattenstämpeln försvinner) och får en rad i FILM.
#
# Kör (från trailermappen), en eller flera scener åt gången:
#   python3 film/verktyg/del7.py <mapp med klippen> 7.1=fagel.mp4@12.3 7.2=lennart.mp4@40.2 7.3=nara.mp4@3
#   fil@tid: tiden (s) i klippet då nyckelhändelsen sker (för 7.1 och 7.2 när skärmen slår om, för 7.3 var klippet ska börja).
#   Valfritt efter tiden: :zoom:ax:ay, t.ex. 7.3=nara.mp4@3:1.3:0.5:0.4 (förstoring och var utsnittet ligger, 0-1).
#   tona=7.1:1.0 gör att slutet av 7.1 tonar över i 7.2 under 1,0 s (båda byggs i samma körning).
# Bygg sedan om ljudet och filmen som vanligt (ljudmix.mjs, arbetskopia.mjs --hel).
import os, sys, re, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import gradering
P = os.path.normpath(os.path.join(HERE, '..', '..')); SB = os.path.join(P, 'storyboard')
W, H, FPS = 1280, 720, 25
SCEN = {   # längd (s), var nyckelhändelsen ska ligga i klippet (s), långsam inzoomning
    '7.1': (9.824, 4.4, False),   # 5 s + två takter (sedan 30/11, förut en takt): skatan står kvar en stund efter ACCESS DENIED
    '7.2': (9.412, 4.6, False),   # 7 s + en takt (sedan 30/11): huset tomt, Lennart hoppar in ca 1,2 s in, skärmen slår om 4,6 s in
    '7.3': (11.5, 0.0, True),
}

def langd(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True, check=True).stdout)

def bygg(no, fil, handelse, zoom=1.0, ax=0.5, ay=0.5):
    L, mal, inzoom = SCEN[no]
    start = handelse - mal
    if start < 0: print('%s: händelsen ligger för tidigt i klippet, %.2f s saknas i början; klippet börjar från 0' % (no, -start)); start = 0.0
    if start + L > langd(fil): print('%s: klippet är för kort, sista rutan står kvar %.2f s' % (no, start + L - langd(fil)))
    zw, zh = 2 * round(W * zoom / 2), 2 * round(H * zoom / 2)
    utsnitt = 'scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d:(iw-%d)*%g:(ih-%d)*%g,setsar=1' % (zw, zh, W, H, W, ax, H, ay)
    g = gradering.kedja(fil, start, L, utsnitt)
    if inzoom:   # 3 % över klippets längd, som de andra mobilklippen i del 1
        rorelse = "scale=w='2*trunc(%d*(1+0.03*t/%g))':h=-2:eval=frame,crop=%d:%d" % (W // 2, L, W, H)
        vf = 'fps=%d,%s,%s,%s,tpad=stop_mode=clone:stop_duration=%g' % (FPS, utsnitt, g, rorelse, L)
    else:
        vf = 'fps=%d,%s,%s,tpad=stop_mode=clone:stop_duration=%g' % (FPS, utsnitt, g, L)
    ut = os.path.join(SB, 'clips', no.replace('.', '_') + '.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % start, '-i', fil, '-vf', vf, '-frames:v', str(round(L * FPS)), '-an',
                    '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', ut], check=True)
    print('%s klar: %s från %.2f s, %.2f s lång -> %s' % (no, os.path.basename(fil), start, L, ut))
    return os.path.basename(fil), start, utsnitt, g

def overtona(no, nasta, fil2, start2, utsnitt2, g2, D):
    """Slutet av klipp no tonar över i början av klipp nasta under D s. Båda rör sig hela tiden: under övertoningen visas
    nasta-klippets källa från D s före dess början, med samma utsnitt och gradering som nasta (samma kamera, så det ser ut
    som att tiden går)."""
    p1 = os.path.join(SB, 'clips', no.replace('.', '_') + '.mp4'); n = round(D * FPS)
    las = lambda args: np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error'] + args + ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                                                    capture_output=True, check=True).stdout, np.uint8).reshape(-1, H, W, 3)
    a = las(["-i", p1]).copy()
    b = las(['-ss', '%.3f' % (start2 - D), '-i', fil2, '-vf', 'fps=%d,%s,%s' % (FPS, utsnitt2, g2), '-frames:v', str(n)])
    for i in range(n):
        u = (i + 1) / (n + 1); u = u * u * (3 - 2 * u)
        a[len(a) - n + i] = (a[len(a) - n + i] * (1 - u) + b[i] * u).astype(np.uint8)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', p1], stdin=subprocess.PIPE)
    enc.stdin.write(a.tobytes()); enc.stdin.close(); enc.wait()
    print('%s tonar över i %s under de sista %.2f s' % (no, nasta, D))

def storyboard(klara):
    p = os.path.join(SB, 'storyboard.html'); s = open(p, encoding='utf-8').read()
    m = re.search(r"const VANTAR = \[(.*?)\];", s)
    kvar = [x.strip().strip("'") for x in m.group(1).split(',') if x.strip() and x.strip().strip("'") not in klara]
    s = s[:m.start()] + 'const VANTAR = [' + ', '.join("'%s'" % x for x in kvar) + '];' + s[m.end():]
    for no, (fil, start) in klara.items():
        rad = '"%s": "Riktig film (%s från %.1f s), graderad, byggd med film/verktyg/del7.py.", ' % (no, fil, start)
        s = re.sub(r'"%s": "[^"]*", ' % re.escape(no), '', s)
        s = s.replace('const FILM = {\n', 'const FILM = {\n ' + rad + '\n', 1)
    open(p, 'w', encoding='utf-8').write(s)

if __name__ == '__main__':
    mapp, klara, tona = sys.argv[1], {}, []
    for a in sys.argv[2:]:
        no, rest = a.split('=', 1)
        if no == 'tona':   # tona=7.1:1.0 -> slutet av 7.1 tonar över i 7.2 under 1,0 s (7.2 måste byggas i samma körning)
            t, d = rest.split(':'); tona.append((t, float(d))); continue
        fil, rest = rest.split('@', 1); delar = rest.split(':')
        tal = [float(x) for x in delar]
        klara[no] = (os.path.join(mapp, fil),) + bygg(no, os.path.join(mapp, fil), tal[0], *tal[1:])
    for t, d in tona:
        nasta = '%s.%d' % (t.split('.')[0], int(t.split('.')[1]) + 1)
        f2, _, s2, u2, g2 = klara[nasta]
        overtona(t, nasta, f2, s2, u2, g2, d)
    if klara: storyboard({k: (os.path.basename(v[0]), v[2]) for k, v in klara.items()})
