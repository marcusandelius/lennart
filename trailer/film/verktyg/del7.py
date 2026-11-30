# Projekt Lennart - del 7 ur Marcus riktiga klipp vid huset (förberett 29/11, klippen filmas 30/11).
# Varje klipp läggs så att en nyckelhändelse hamnar där rösten väntar på den (repliker i NY_SEG i ljudmix.mjs):
#   7.1 (7,41 s): fågeln.   "Och så kom första riktiga besökaren. Men då, fel art." från 0,6 s, "fel" 4,5 s in -> ACCESS DENIED syns ca 4,4 s in.
#   7.2 (7,0 s):  Lennart.  "Och så Lennart. En behörig besökare, som ska belönas med en hasselnöt." från 0,5 s, i ett svep:
#                           "behörig" 2,56 s in -> ACCESS GRANTED ca 2,4 s in (sedan 30/11, förut 3,4 s). "hasselnöt" ca 5,9 s in.
#   7.3 (11,5 s): Lennart äter, närbild med långsam inzoomning, under "Så ja, då var cirkeln sluten …".
#   7.5 (2,0 s):  fågeln på taket, skärmen visar VERIFIERAR …, klipp till svart. (Hette 7.4 före 30/11; 7.4 är nu besöken från lennart.cam, besoksvagg.py.)
# Längderna ändras inte: musiken är förlängd så att 7.1 är 5 s + en takt (2,41 s), och filmen slutar på musiken.
# Klippen graderas som alla andra inspelade klipp (gradering.py) och läggs som storyboard/clips/7_X.mp4.
# Sedan tas klippet bort ur VANTAR i storyboarden (vattenstämpeln försvinner) och får en rad i FILM.
#
# Kör (från trailermappen), en eller flera scener åt gången:
#   python3 film/verktyg/del7.py <mapp med klippen> 7.1=fagel.mp4@12.3 7.2=lennart.mp4@40.2 7.3=nara.mp4@3 7.5=tak.mp4@1
#   fil@tid: tiden (s) i klippet då nyckelhändelsen sker (för 7.1 och 7.2 när skärmen slår om, för 7.3 och 7.5 var klippet ska börja).
#   Valfritt efter tiden: :zoom:ax:ay, t.ex. 7.3=nara.mp4@3:1.3:0.5:0.4 (förstoring och var utsnittet ligger, 0-1).
# Bygg sedan om ljudet och filmen som vanligt (ljudmix.mjs, arbetskopia.mjs --hel).
import os, sys, re, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import gradering
P = os.path.normpath(os.path.join(HERE, '..', '..')); SB = os.path.join(P, 'storyboard')
W, H, FPS = 1280, 720, 25
SCEN = {   # längd (s), var nyckelhändelsen ska ligga i klippet (s), långsam inzoomning
    '7.1': (7.41, 4.4, False),
    '7.2': (7.0, 2.4, False),
    '7.3': (11.5, 0.0, True),
    '7.5': (2.0, 0.0, False),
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
    if no == '7.5': vf += ',fade=t=out:st=%g:d=0.04' % (L - 0.04)   # klipp till svart på sista rutan
    ut = os.path.join(SB, 'clips', no.replace('.', '_') + '.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % start, '-i', fil, '-vf', vf, '-frames:v', str(round(L * FPS)), '-an',
                    '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', ut], check=True)
    print('%s klar: %s från %.2f s, %.2f s lång -> %s' % (no, os.path.basename(fil), start, L, ut))
    return os.path.basename(fil), start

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
    mapp, klara = sys.argv[1], {}
    for a in sys.argv[2:]:
        no, rest = a.split('=', 1); fil, rest = rest.split('@', 1); delar = rest.split(':')
        tal = [float(x) for x in delar]
        klara[no] = bygg(no, os.path.join(mapp, fil), tal[0], *tal[1:])
    if klara: storyboard(klara)
