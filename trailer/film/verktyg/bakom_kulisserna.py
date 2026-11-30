# Projekt Lennart - 6.4 Bakom kulisserna: Marcus egna filmer från bygget (28/11), klippta på musikens slag.
#   1. Det färdiga 3D-huset i 6.3 tonar över i det riktiga huset.
#   2. Klippen följer rösten (29/11): nätdelen pillas på plats, nötterna i förrådet, fläktkylaren på Pi:n.
#   3. Kamerafönstret: två stående klipp i vita ramar dyker upp överst (förpackningen klipps, bubblan), med textskylt.
#      Klippen spelas hela tiden medan de syns (sedan 29/11, tidigare frös de på sista rutan). Kameraringen som tredje ruta är borttagen.
#      Framför dem spelas samma sak upp i 3D (fonster_3d.py): saxen klipper ut bubblan på tre slag, batteriet trillar ur,
#      och plastbubblan flyger in i kameraringen och snäpper på plats. Sedan fönstret på det riktiga huset.
#   4. Fönstret på huset (utan skärmen), doseringstestet på hyllan, huset öppet på bänken, hyllan med nötlådorna (1000008151, "tester"). Skärmen går från VÄNTAR PÅ BESÖKARE till ACCESS GRANTED.
# Scenen är 40 slag lång (10 takter, ca 99,5 slag/min; 36 slag före 30/11), så att musiken kan förlängas med exakt lika mycket (ljudmix.mjs).
# Kör:  python3 bakom_kulisserna.py <mapp med originalklippen> <ut.mp4> [mapp med 3D-rutorna från fonster_3d.py]
#       Originalklippen (1000008141.mp4 ... PXL_20261128_212215806.TS.mp4) ligger lokalt i film/byggklipp/bakom/ och committas inte.
import os, sys, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import gradering
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.normpath(os.path.join(HERE, '..', '..'))
SRC, UT = sys.argv[1], sys.argv[2]; F3D = sys.argv[3] if len(sys.argv) > 3 else None
W, H, FPS = 1280, 720, 25
SLAG = 0.603                       # musikens slag, uppmätt 28/11 med spektralt flöde över 6.1-7.4 (99,5 slag/min)
FAS = 0.195                        # första slaget i 6.4: diskantens ansatser ligger på 0,12 s (mod 0,603) i filmens tid, 6.4 börjar 159,72 s
SLUT = 40
L = SLUT * SLAG                    # scenens längd: 40 slag
N = int(round(L * FPS))
def b(k): return FAS + k * SLAG    # tiden för slag k i scenen

FONT = next(f for f in [os.path.join(P, 'film', 'typsnitt', 'consolab.ttf'), 'C:/Windows/Fonts/consolab.ttf',
                        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'] if os.path.exists(f))
# färgerna: gradering.py (vitbalans och exponering mäts per klipp på just den del som spelas, sedan samma kurva och ton för alla)

def las(fil, start, fart, n, w, h, ay=0.5, ax=0.5, langd=None, vinjett=True, zoom=1.0):
    # n rutor ur klippet från start (s), i fart gånger normal hastighet, beskuret till w x h. Telefonens rotation följs automatiskt.
    # ay, ax: var beskärningen ligger (0 = över- eller vänsterkanten, 1 = under- eller högerkanten).
    # langd: sekunder av klippet som spelas (i klippets egen tid). Sedan står sista rutan kvar.
    # zoom: förstoring före beskärningen, för att visa bara en del av bilden (ax, ay väljer vilken).
    utsnitt = 'scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d:(iw-%d)*%g:(ih-%d)*%g,setsar=1' % (2 * round(w * zoom / 2), 2 * round(h * zoom / 2), w, h, w, ax, h, ay)
    spelas = (n / FPS * fart) if langd is None else min(langd, n / FPS * fart)
    vf = 'setpts=PTS/%g,fps=%d,%s,%s' % (fart, FPS, utsnitt, gradering.kedja(os.path.join(SRC, fil), start, spelas, utsnitt, vinjett=vinjett))
    r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.3f' % start, '-i', os.path.join(SRC, fil), '-an', '-vf', vf,
                        '-frames:v', str(n if langd is None else min(n, max(1, int(langd / fart * FPS)))), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    a = np.frombuffer(r, np.uint8).reshape(-1, h, w, 3)
    if len(a) < n: a = np.concatenate([a, np.repeat(a[-1:], n - len(a), 0)])   # håll sista rutan om klippet tar slut
    return a

# Helbildsklippen: [från slag, till slag, fil, start i klippet, fart, (ay, ax, zoom)]
HEL = [   # sedan 29/11 i samma ordning som rösten (repliken inom parentes)
    (0, 2, 'PXL_20261128_212215806.TS.mp4', 12.75, 1.0),   # det riktiga huset, kameran backar, 3D-huset tonar över i det ("Nötterna fastnade.")
    (2, 4, '1000008147.mp4', 31.6, 2.0),                   # nätdelen pillas på plats i huset ("Utskrivna delar passade inte.")
    (4, 8, 'PXL_20261128_212215806.TS.mp4', 6.3, 1.0),     # taket lyfts, nötterna i förrådet ("Doseringen gjordes om från grunden.")
    (8, 11, '1000008146.mp4', 5.5, 2.0),                   # fläktkylaren läggs på Pi:n ("Raspberry Pi:n överhettades,
    (11, 14, '1000008146.mp4', 13.0, 2.0),                 # och trycks fast, fläktsladden   fick kasta in en fläkt istället.")
    # Sedan 30/11 en takt längre (36 -> 40 slag), så att klippen under "Silikon, lim, fler tester." hinner synas (förut 0,6-1,2 s per klipp).
    # Repliken är en mening i inspelningen (rättat 30/11, kontrollerat med taligenkänning): "Silikon, lim" på fönstret, "fler tester" på hyllan,
    # sedan "Till slut fick jag allt att lira." över bänken, med "lira" när skärmen slår om till ACCESS GRANTED (slag 34).
    (26, 29, 'PXL_20261128_212215806.TS.mp4', 4.8, 0.5),   # kamerafönstret på det färdiga huset, halv fart ("Silikon, lim,"). Börjar 4,8 s in,
                                                          # efter att skärmen med ACCESS GRANTED glidit ur bild, så att avslöjandet sparas till slutet
    (29, 31, '1000008151.mp4', 1.9, 1.0, 0.45, 0.0, 1.42), # doseringstest: stationen på hyllan släpper nötter ner i lådan ("fler tester."). Inzoomad mot vänster:
                                                          # personen som står till höger i klippet syns inte
    (31, 33, 'PXL_20261128_210912541.TS.mp4', 5.45, 1.0),  # huset öppet på bänken ("Till slut fick jag allt att ..."), från där handen släppt huset
    (33, 40, '1000008145.mp4', 1.025, 1.0),                # VÄNTAR PÅ BESÖKARE ... ACCESS GRANTED på slag 34 ("... lira.")
]
# Kamerafönstret, slag 14-26: två klipp i stående rutor [dyker upp på slag, fil, start, fart, ay, ax, sekunder som spelas (None = hela tiden)]
# Rutorna dyker upp ett slag efter varandra och står sedan tillsammans, ovanför 3D-animationen. ay/ax: beskärningen, mot motivet.
# Klippen räcker till hela tiden de syns: 1000008142 har 18 s från 0,2 s, 1000008141 har 7,1 s från 31,6 s (behövs 6,6 s).
TRE = [(14, '1000008142.mp4', 0.2, 1.0, 0.1, 0.5, None),     # saxen klipper i förpackningen
       (15, '1000008141.mp4', 31.6, 1.0, 0.75, 0.5, None)]   # den utklippta bubblan vänds och läggs ensam på bordet
T0, T1 = 14, 26

def rutnr(t): return int(round(t * FPS))
DX3D = 60
bild = np.zeros((N, H, W, 3), np.uint8)   # hela scenen i minnet, ca 1,2 GB
for k0, k1, fil, s, fart, *ut in HEL:
    a = rutnr(0 if k0 == 0 else b(k0)); e = N if k1 == SLUT else rutnr(b(k1))
    ay, ax, z = ut or (0.5, 0.5, 1.0)
    bild[a:e] = las(fil, s, fart, e - a, W, H, ay, ax, zoom=z)

# övertoningen från 3D-huset: sista rutan i 6.3 tonar bort under 0,6 s
c63 = os.path.join(P, 'storyboard', 'clips', '6_3.mp4')
if os.path.exists(c63):
    r = subprocess.run(['ffmpeg', '-v', 'error', '-sseof', '-0.08', '-i', c63, '-frames:v', '1', '-vf', 'scale=%d:%d' % (W, H),
                        '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    sist = np.frombuffer(r, np.uint8).reshape(H, W, 3).astype(np.float32)
    for i in range(rutnr(0.6)):
        u = i / rutnr(0.6); u = u * u * (3 - 2 * u); bild[i] = (sist * (1 - u) + bild[i] * u).clip(0, 255).astype(np.uint8)

# kamerafönstret: mörk petroleumblå bakgrund som i 6.1, tre ramar, textskylt
y, x = np.mgrid[0:H, 0:W]; rr = np.sqrt(((x - W / 2) / W) ** 2 + ((y - H * 0.42) / H) ** 2)
bg = (np.array([5, 28, 34], np.float32) * np.clip(1 - rr * 1.25, 0, 1)[..., None] + np.array([0, 2, 5], np.float32))
CW, CH, KANT, R = 256, 224, 5, 12        # rutorna i vänstra överkanten (bredare sedan 29/11, när de blev två), 3D-scenen tar högra halvan och nederkanten
def rundad(w, h, r):
    yy, xx = np.mgrid[0:h, 0:w] + 0.5
    dx = np.maximum(np.maximum(r - xx, xx - (w - r)), 0); dy = np.maximum(np.maximum(r - yy, yy - (h - r)), 0)
    return np.clip(r - np.sqrt(dx ** 2 + dy ** 2) + 0.5, 0, 1).astype(np.float32)
OW, OH = CW + 2 * KANT, CH + 2 * KANT; YTTRE = rundad(OW, OH, R); INRE = rundad(CW, CH, R - KANT)
VIT = np.array([226, 228, 227], np.float32)
GAP = 18; X0 = 36; Y0 = 24
def back_out(u, c=1.7):
    if u <= 0: return 0.0
    if u >= 1: return 1.0
    v = u - 1; return 1 + (c + 1) * v ** 3 + c * v ** 2
a0, a1 = rutnr(b(T0)), rutnr(b(T1)); n3 = a1 - a0
klipp = [las(fil, s, fart, a1 - rutnr(b(k)), CW, CH, ay, ax, lg, vinjett=False) for k, fil, s, fart, ay, ax, lg in TRE]
# textskylten
txt = Image.new('L', (W, 90), 0); d = ImageDraw.Draw(txt)
f1, f2 = ImageFont.truetype(FONT, 34), ImageFont.truetype(FONT, 21)
for s, f, yy in (('KAMERAFÖNSTRET', f1, 4), ('plasten från en förpackning knappcellsbatterier', f2, 48)):
    d.text((X0, yy), s, font=f, fill=255)
txt = np.asarray(txt, np.float32) / 255
for i in range(n3):
    t = (a0 + i) / FPS; ram = bg.copy()
    dimma = 1 - 0.3 * min(1.0, max(0.0, (t - b(17)) / 0.4))   # rutorna mörknar lite när 3D-saxen tar över
    for j, (k, *_ ) in enumerate(TRE):
        u = (t - b(k)) / 0.22
        if u <= 0: continue
        sk = 0.82 + 0.18 * back_out(u); ow, oh = max(2, int(OW * sk)), max(2, int(OH * sk))
        cx, cy = X0 + j * (OW + GAP) + OW / 2, Y0 + OH / 2
        f = klipp[j][a0 + i - rutnr(b(k))] * dimma
        kort = np.zeros((OH, OW, 3), np.float32); kort[:] = VIT
        kort[KANT:KANT + CH, KANT:KANT + CW] = f.astype(np.float32) * INRE[..., None] + VIT * (1 - INRE[..., None])
        im = Image.fromarray(kort.clip(0, 255).astype(np.uint8)).resize((ow, oh), Image.BILINEAR)
        al = Image.fromarray((YTTRE * 255).astype(np.uint8)).resize((ow, oh), Image.BILINEAR)
        px, py = int(cx - ow / 2), int(cy - oh / 2)
        aa = np.asarray(al, np.float32)[..., None] / 255 * min(1.0, u * 2)
        ram[py:py + oh, px:px + ow] = np.asarray(im, np.float32) * aa + ram[py:py + oh, px:px + ow] * (1 - aa)
    ut = min(1.0, max(0.0, (t - b(T0) - 0.3) / 0.35))     # skylten tonar in strax efter första ramen
    ty = Y0 + OH + 14; ram[ty:ty + 90] += (np.array([236, 238, 236], np.float32) - ram[ty:ty + 90]) * (txt * ut)[..., None]
    # 3D-animationen framför (PNG med alfa, ruta 0 = slag 14)
    if F3D:
        pf = os.path.join(F3D, '%04d.png' % i)
        if os.path.exists(pf):
            im = np.asarray(Image.open(pf).convert('RGBA').resize((W, H), Image.BILINEAR), np.float32)
            im = np.concatenate([np.zeros((H, DX3D, 4), np.float32), im[:, :W - DX3D]], 1); al = im[..., 3:] / 255   # lite åt höger, så att kartan får plats
            ram = im[..., :3] * al + ram * (1 - al)
    bild[a0 + i] = ram.clip(0, 255).astype(np.uint8)

enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                        '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', UT], stdin=subprocess.PIPE)
for f in bild: enc.stdin.write(f.tobytes())
enc.stdin.close(); enc.wait()
print('6.4 klar: %d rutor, %.2f s, klick på %s s' % (N, N / FPS, ', '.join('%.2f' % b(k) for k, *_ in TRE)))
