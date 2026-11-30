# Projekt Lennart - 7.1: skärmen i det AI-genererade skatklippet slår om till ACCESS DENIED (30/11).
# Skatklippet är gjort med Higgsfield (Seedance 2.5) från en startbild ur Marcus riktiga klipp av Lennarts besök
# (byggklipp/del7/lennart_20261130.mp4, 5,0 s in, huset tomt). AI-modellen kan inte rita skärmens text, så skärmen läggs in här:
#   - Skärmen ska se ut som den riktiga skärmen när den visar ACCESS DENIED, filmad av samma kamera (Marcus bild 30/11):
#     hela skärmen blir gråröd och texten är dämpad röd. Texten ACCESS / DENIED ritas i stationens typsnitt (Liberation Mono Bold)
#     och röda färg (#FF6B5C, ACCESS_SCREENS["denied"] i pi/main.py på main), något tydligare än i verkligheten så att den kan läsas.
#   - Placeringen: där den riktiga skärmens ACCESS GRANTED syns i Marcus klipp (GRANTED), räknat i skärmens egna koordinater,
#     plus FLYTT (Marcus 30/11: några pixlar till höger och nedåt). Båda raderna står på samma mittlinje.
#   - Perspektivet: skärmens fyra hörn mot den vita ramen är uppmätta i båda klippen (HORN_RIKTIG, HORN_AI). Texten ritas på en
#     platt skärm och avbildas med en homografi på skärmytan, så att raderna lutar som ramen och står parallellt med dess sidor.
#     Ritas i 8 gånger högre upplösning och skalas ner. Glasets reflexer och klippets brus ligger kvar ovanpå.
#   - Bytet sker med stationens glitch (pi/glitch.py): band som förskjuts, röd och blå kanal som glider isär, brusrader.
#   - Från strax före bytet gör bilden en mjuk inzoomning mot skärmen och skatan (ZOOM), så att ACCESS DENIED syns.
# Klippets läge mot startbilden mäts (fönstret runt skärmen letas upp med korrelation), så att skärmrutan hamnar rätt även om bilden flyttat sig.
# Kör: python3 film/verktyg/skata_skarm.py <AI-klipp.mp4> <tid då skärmen slår om, s> <ut.mp4>
import subprocess, sys, os
import numpy as np
from PIL import Image, ImageFilter

W, H, FPS = 1280, 720, 25
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.normpath(os.path.join(HERE, '..', '..'))
REAL = os.path.join(P, 'film', 'byggklipp', 'del7', 'lennart_20261130.mp4')
SX0, SY0, SX1, SY1 = 562, 293, 616, 361          # skärmrutan (med lite marginal) i Marcus klipp
RED = np.array([255, 107, 92], np.float32)        # #FF6B5C

def ruta(f, t):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', str(t), '-i', f, '-frames:v', '1', '-vf', 'scale=%d:%d' % (W, H),
                          '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3).astype(np.float32)

def alla(f):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', 'fps=%d,scale=%d:%d' % (FPS, W, H), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)

def forskjutning(a, b):
    """Hur mycket fönstret med skärmen har flyttat sig i b mot a (dx, dy): fönstret i startbilden letas upp i b
    med normaliserad korrelation, ±40 px åt varje håll. Mäts lokalt, eftersom AI-klippets bild kan vara lite skalad."""
    X0, Y0, X1, Y1 = 530, 245, 650, 380
    t = a[Y0:Y1, X0:X1].mean(2); t = (t - t.mean()) / t.std()
    gb = b.mean(2); best = (-9, 0, 0)
    for dy in range(-40, 41):
        for dx in range(-40, 41):
            w = gb[Y0 + dy:Y1 + dy, X0 + dx:X1 + dx]
            c = ((w - w.mean()) / (w.std() + 1e-6) * t).mean()
            if c > best[0]: best = (c, dx, dy)
    return best[1], best[2]

FONT = os.path.join(P, 'film', 'fria-typsnitt', 'liberation-mono-bold-latin.woff2')
ZOOM, ZCX, ZCY = 1.6, 640, 380      # inzoomning: faktor och mittpunkt (i startbildens koordinater)

# Skärmytans hörn i Marcus klipp (vänster upp, höger upp, höger ner, vänster ner). Skärmen sitter lite snett i bilden,
# så texten läggs i samma perspektiv (homografi), inte rakt.
HORN = [(568, 299), (610, 298), (609, 351), (569, 355)]

def homografi(fran, till):
    """3x3-matris som avbildar fyra punkter fran -> till."""
    A = []
    for (x, y), (u, v) in zip(fran, till):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    return np.linalg.svd(np.array(A, float))[2][-1].reshape(3, 3)

# Skärmytans fyra hörn (vänster upp, höger upp, höger ner, vänster ner), uppmätta 30/11 på kanterna mot den vita ramen.
# Huset står snett mot kameran, så ramen syns i perspektiv: överkanten stiger ca 2 px och nederkanten ca 5 px åt höger.
HORN_RIKTIG = [(564.5, 298.3), (610.2, 296.0), (607.9, 351.6), (564.5, 356.9)]   # Marcus klipp lennart_20261130.mp4
HORN_AI = [(554.6, 288.4), (598.5, 286.5), (598.5, 340.4), (554.3, 345.2)]       # skatklippet skata_b.mp4 (Higgsfield)
# Var den riktiga skärmens ACCESS GRANTED syns i Marcus klipp (37,3-40 s in): rad 1 x 570-591, y 316-325; rad 2 x 568-595, y 328-337.
GRANTED = [(570, 591, 320.5), (568, 595, 332.5)]
CW, CH = 460, 580                                           # platt skärm i ungefär skärmytans proportioner

def homografi(fran, till):
    A = []
    for (x, y), (u, v) in zip(fran, till):
        A += [[x, y, 1, 0, 0, 0, -u * x, -u * y, -u], [0, 0, 0, x, y, 1, -v * x, -v * y, -v]]
    h = np.linalg.svd(np.array(A, float))[2][-1].reshape(3, 3); return h / h[2, 2]

def avbilda(h, x, y):
    p = h @ [x, y, 1]; return p[0] / p[2], p[1] / p[2]

def textlager(ox, oy, w, h):
    """Texten i skärmens perspektiv, i en ruta med övre vänstra hörnet (ox, oy) och storleken w x h: (alfa, glöd).
    Raderna ligger där den riktiga GRANTED ligger, räknat i skärmens egna koordinater, och följer ramens lutning."""
    from PIL import ImageDraw, ImageFont
    platt = [(0, 0), (CW, 0), (CW, CH), (0, CH)]
    r2p = homografi(HORN_RIKTIG, platt)
    rader = []
    for (xa, xb, y), txt in zip(GRANTED, ('ACCESS', 'DENIED')):
        (ua, va), (ub, vb) = avbilda(r2p, xa, y), avbilda(r2p, xb, y)
        rader.append((txt, (ua + ub) / 2, (va + vb) / 2, ub - ua))
    bredd = rader[0][3] * 1.05                              # samma bredd som den riktiga raden ACCESS
    # båda raderna på samma mittlinje i skärmens egna koordinater: ACCESS och DENIED har lika många tecken (fast teckenbredd),
    # så de börjar och slutar exakt under varandra, parallellt med ramens sidor
    u = sum(r[1] for r in rader) / len(rader); rader = [(t, u, v, b) for t, _, v, b in rader]
    # Marcus 30/11: några pixlar till höger och nedåt (FLYTT i pixlar på skärmen i Marcus klipp)
    FLYTT = (3.0, 2.5)
    rader = [(t, u + FLYTT[0] * CW / 45.7, v + FLYTT[1] * CH / 58.0, b) for t, u, v, b in rader]
    duk = Image.new('L', (CW, CH), 0); d = ImageDraw.Draw(duk)
    f = ImageFont.truetype(FONT, 40); f = ImageFont.truetype(FONT, round(40 * bredd / d.textlength('ACCESS', font=f)))
    for txt, u, v, _ in rader:
        d.text((u, v), txt, font=f, fill=255, anchor='mm', stroke_width=3, stroke_fill=255)
    K = 8
    pa = homografi([((x - ox) * K, (y - oy) * K) for x, y in HORN_AI], platt)   # ut-pixel -> platt skärm
    a = duk.transform((w * K, h * K), Image.PERSPECTIVE, tuple(pa.flatten()[:8]), Image.BICUBIC)
    a = np.asarray(a.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.45)), np.float32) / 255
    glod = np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.8)), np.float32) / 255
    return a[..., None], glod[..., None]

def glitch(gammal, ny, k, n, rng):
    """En ruta av stationens glitch (pi/glitch.py), skalad till skärmrutans storlek."""
    t = k / (n + 1); st = float(np.sin(np.pi * t))
    flimmer = 0.25 < t < 0.75 and rng.random() < 0.35
    img = (gammal if (t < 0.5) != flimmer else ny).copy(); h, w = img.shape[:2]
    for _ in range(int(2 + 4 * st)):
        y = int(rng.integers(0, h)); b = img[y:y + int(rng.integers(2, 7))]; b[:] = np.roll(b, int(rng.integers(-8, 9) * st), axis=1)
    sh = int(1 + 2 * st); img[..., 0] = np.roll(img[..., 0], sh, axis=1); img[..., 2] = np.roll(img[..., 2], -sh, axis=1)
    for _ in range(int(1 + 2 * st)):
        y = int(rng.integers(0, h)); img[y:y + 1] = rng.integers(0, 256, size=img[y:y + 1].shape)
    return img

def ease(u): u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)

if __name__ == '__main__':
    fil, te, ut = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    start = ruta(REAL, 5.0); k = alla(fil)
    dx, dy = forskjutning(start, k[0].astype(np.float32))
    x0, y0, x1, y1 = SX0 + dx, SY0 + dy, SX1 + dx, SY1 + dy
    alfa, glod = textlager(x0, y0, x1 - x0, y1 - y0)
    from PIL import ImageDraw
    ym = Image.new('L', (SX1 - SX0, SY1 - SY0), 0)
    ImageDraw.Draw(ym).polygon([(x - x0, y - y0) for x, y in HORN_AI], fill=255)
    yta = np.asarray(ym, np.float32)[..., None] / 255
    mjuk = np.asarray(ym.filter(ImageFilter.GaussianBlur(0.8)), np.float32)[..., None] / 255
    # skärmens sken på karmen: skärmytan suddad brett, utanför själva skärmen
    PAD = 14
    stor = Image.new('L', (SX1 - SX0 + 2 * PAD, SY1 - SY0 + 2 * PAD), 0); stor.paste(ym, (PAD, PAD))
    sken = np.asarray(stor.filter(ImageFilter.GaussianBlur(5)), np.float32)[..., None] / 255
    sken = sken * (1 - np.pad(mjuk, ((PAD, PAD), (PAD, PAD), (0, 0))))
    MORK = np.array([58, 13, 13], np.float32)
    i0 = int(round(te * FPS)); NG = 8; rng = np.random.default_rng(23); rng2 = np.random.default_rng(5)
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', ut], stdin=subprocess.PIPE)
    bl = lambda a, r=5: np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32)
    for i, fr in enumerate(k):
        fr = fr.astype(np.float32).copy()
        j = i - (i0 - NG // 2)   # glitchen ligger kring bytet, med ACCESS DENIED fullt från ruta i0 + NG/2
        if j >= 0:
            reg = fr[y0:y1, x0:x1]
            num = np.stack([bl(reg[..., c] * yta[..., 0]) for c in range(3)], -1); den = bl(yta[..., 0] * 255)[..., None] / 255
            mjukt = num / np.maximum(den, 1e-3)
            # version C: som den riktiga skärmen när den visar ACCESS DENIED (Marcus bild 30/11): hela skärmen gråröd, texten dämpad
            bg = mjukt * 0.35 + np.array([100, 84, 92], np.float32) * 0.65
            text = bg + alfa * (np.array([215, 95, 92], np.float32) - bg) * 0.9 + glod * np.array([55, 10, 10], np.float32)
            text += (reg - mjukt) * 0.6                     # glasets reflexer och klippets eget brus ligger kvar ovanpå
            text += rng2.normal(0, 2.2, text.shape)         # lite brus, som i resten av AI-klippet
            ny = np.clip(text, 0, 255)
            if j < NG: ny = glitch(reg, ny, j + 1, NG, rng)
            fr[y0:y1, x0:x1] = reg * (1 - mjuk) + ny * mjuk
            if j >= NG // 2:
                fr[y0 - PAD:y1 + PAD, x0 - PAD:x1 + PAD] += sken * np.array([25, 6, 5], np.float32)
        # mjuk inzoomning från 0,3 s före bytet, under 1,4 s
        z = 1 + (ZOOM - 1) * ease((i / FPS - (te - 0.3)) / 1.4)
        if z > 1.001:
            cx, cy = ZCX + dx, ZCY + dy; w, h = W / z, H / z
            l = min(max(cx - w / 2, 0), W - w); t_ = min(max(cy - h / 2, 0), H - h)
            fr = np.asarray(Image.fromarray(np.clip(fr, 0, 255).astype(np.uint8)).resize((W, H), Image.LANCZOS, box=(l, t_, l + w, t_ + h)), np.float32)
        enc.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
    enc.stdin.close(); enc.wait()
    print('skärmen slår om %.2f s in (ruta %d), klippet flyttat (%+d, %+d) px, inzoomning till %.1f -> %s' % (te, i0, dx, dy, ZOOM, ut))
