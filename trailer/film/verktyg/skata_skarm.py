# Projekt Lennart - 7.1: skärmen i det AI-genererade skatklippet slår om till ACCESS DENIED (30/11).
# Skatklippet är gjort med Higgsfield (Seedance 2.5) från en startbild ur Marcus riktiga klipp av Lennarts besök
# (byggklipp/del7/lennart_20261130.mp4, 5,0 s in, huset tomt). AI-modellen kan inte rita skärmens text, så skärmen läggs in här:
#   - Formen på den lysande texten tas från den riktiga skärmen när den visar ACCESS GRANTED i Marcus klipp (37,3 s in):
#     det gröna överskottet (G minus det största av R och B) i skärmrutan. Kameran återger texten som två suddiga, lysande rader,
#     så formen blir densamma som när stationens kamera filmar skärmen. Andra raden kortas från GRANTED (7 tecken) till DENIED (6).
#   - Färgen blir stationens röda (#FF6B5C, ACCESS_SCREENS["denied"] i pi/main.py på main) med samma ljusstyrka som den gröna.
#   - Skärmens bakgrund är AI-klippets egen skärmruta, kraftigt suddad så att den svaga väntetexten försvinner.
#   - Bytet sker med tre rutor glitch, som på stationen (pi/glitch.py).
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

def textform():
    g = ruta(REAL, 37.3)[SY0:SY1, SX0:SX1]
    m = np.clip(g[..., 1] - np.maximum(g[..., 0], g[..., 2]) - 12, 0, None); m /= m.max()
    # andra raden (nedre halvan av texten) kortas från 7 till 6 tecken, mot radens mitt
    rader = np.where(m.max(1) > 0.25)[0]; mitt = (rader.min() + rader.max()) // 2
    ned = m[mitt:].copy(); kol = np.where(ned.max(0) > 0.25)[0]; c = (kol.min() + kol.max()) / 2
    x = np.arange(m.shape[1]); src = c + (x - c) * 7 / 6   # krymp kring mitten
    m[mitt:] = np.stack([np.interp(src, x, r, left=0, right=0) for r in ned])
    return m

if __name__ == '__main__':
    fil, te, ut = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    start = ruta(REAL, 5.0); k = alla(fil)
    dx, dy = forskjutning(start, k[0].astype(np.float32))
    x0, y0, x1, y1 = SX0 + dx, SY0 + dy, SX1 + dx, SY1 + dy
    form = textform()[..., None]
    ljus = np.clip(form * 0.95, 0, 1)
    glod = 70 * np.asarray(Image.fromarray((form[..., 0] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2.5)), np.float32)[..., None] / 255 * np.array([1.0, 0.35, 0.3])
    # själva skärmytan i Marcus klipp (lite innanför ramen), som polygon i skärmrutans koordinater
    from PIL import ImageDraw
    ym = Image.new('L', (SX1 - SX0, SY1 - SY0), 0)
    ImageDraw.Draw(ym).polygon([(568 - SX0, 299 - SY0), (610 - SX0, 298 - SY0), (609 - SX0, 351 - SY0), (569 - SX0, 355 - SY0)], fill=255)
    yta = np.asarray(ym, np.float32)[..., None] / 255
    mjuk = np.asarray(ym.filter(ImageFilter.GaussianBlur(0.8)), np.float32)[..., None] / 255
    i0 = int(round(te * FPS))
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', ut], stdin=subprocess.PIPE)
    for i, fr in enumerate(k):
        fr = fr.astype(np.float32).copy()
        if i >= i0:
            reg = fr[y0:y1, x0:x1]
            # skärmens bakgrund: AI-klippets skärmyta suddad inom själva skärmen (normaliserad faltning, så att den vita ramen inte smetar in)
            bl = lambda a: np.asarray(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(5)), np.float32)
            num = np.stack([bl(reg[..., c] * yta[..., 0]) for c in range(3)], -1); den = bl(yta[..., 0] * 255)[..., None] / 255
            bg = num / np.maximum(den, 1e-3)
            text = bg * (1 - ljus) + RED * ljus + glod
            ny = reg * (1 - mjuk) + np.clip(text, 0, 255) * mjuk
            fr[y0:y1, x0:x1] = ny
        enc.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
    enc.stdin.close(); enc.wait()
    print('skärmen slår om %.2f s in (ruta %d), klippet flyttat (%+d, %+d) px mot startbilden -> %s' % (te, i0, dx, dy, ut))
