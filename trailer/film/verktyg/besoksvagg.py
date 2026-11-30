# Projekt Lennart - 7.4 Förmiddagens besök (30/11): tre riktiga besök från lennart.cam i slutet av filmen.
#   1. Besöket kl. 09:35 i helbild, i samma vy som livesidan (overvakningsvy.py): Lennart på räcket, hoppet mot kameran,
#      in i luckan. CAM 01 och CAM 02 i takt.
#   2. På slag 9 krymper bilden in i en vägg med fyra rutor. Besöken 09:44 och 09:14 tänds ett slag efter varandra (klick),
#      och i fjärde rutan skrivs förmiddagens besökslogg fram ur händelseloggen (events.json från /api/events).
# Scenen är 20 slag (5 takter à 0,603 s) och filmens sista (sedan 30/11, då fågeln på taket togs bort). Den sista sekunden tonar till svart.
# Musiken förlängs med en takt mer än scenen (ljudmix.mjs), så att låtens egen uttoning sammanfaller med filmens slut.
# Kör (från trailermappen):
#   python3 film/verktyg/besoksvagg.py <mapp med events.json och vy/> storyboard/clips/7_4.mp4
import json, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 25
SLAG = 0.603
FAS = 0.194        # första slaget i scenen: 7.4 börjar 83 slag efter 6.4 (filmens slag ligger på 159,915 + 0,603 k s)
L = 20 * SLAG
N = int(round(L * FPS))
def b(k): return FAS + k * SLAG
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.normpath(os.path.join(HERE, '..', '..'))
FONT = os.path.join(P, 'film', 'fria-typsnitt', 'liberation-mono-bold-latin.woff2')
BG, TEXT, BRIGHT, GREEN, LINE, DIM = (2, 6, 4), (207, 233, 215), (233, 247, 238), (92, 255, 143), (31, 107, 61), (140, 203, 163)
TZ = 3600

# [händelse, sekund i klippet där scenen tar det, ruta]. Rutorna: 0 uppe till vänster, 1 uppe till höger, 2 nere till vänster.
KLIPP = [('bd32c6aa89888e00', 0.0, 0),   # 09:35 Lennart på räcket, hoppar mot kameran, in i luckan (helbild först)
         ('128eedcdf875919f', 2.0, 1),   # 09:44 vid luckan (förut besöket 09:40, som sedan 30/11 är 7.2-7.3 i helbild)
         ('4a891ef09e9f9f45', 1.9, 2)]   # 09:14 kommer över räcket, rakt fram mot kameran
TAND = {0: 0.0, 1: b(10), 2: b(11), 3: b(12)}   # när varje ruta tänds (ruta 0 är redan där)
KRYMP0, KRYMP1 = b(9), b(10)                    # helbilden krymper in i rutan uppe till vänster
SVART = 1.0                                      # sista sekunden tonar till svart

M, G = 22, 12                                    # marginal och mellanrum
TW = (W - 2 * M - G) // 2; TH = round(TW * 9 / 16); MY = (H - 2 * TH - G) // 2
RUTA = [(M, MY), (M + TW + G, MY), (M, MY + TH + G), (M + TW + G, MY + TH + G)]

def rutor(f, s, n):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.3f' % s, '-i', f, '-vf', 'fps=%d,format=rgb24,tpad=stop_mode=clone:stop_duration=%g' % (FPS, L),
                          '-frames:v', str(n), '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)

def ease(u): u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)

def logg(mapp):
    ev = [e for e in json.load(open(os.path.join(mapp, 'events.json')))['events'] if e['kind'] == 'granted']
    dag = time.strftime('%Y-%m-%d', time.gmtime(ev[0]['t'] + TZ))
    ev = sorted([e for e in ev if time.strftime('%Y-%m-%d', time.gmtime(e['t'] + TZ)) == dag], key=lambda e: e['t'])
    return ev

def loggruta(ev, t):
    """Fjärde rutan: besöksloggen skrivs fram, en rad var 0,09 s från att rutan tänds."""
    im = Image.new('RGB', (TW, TH), BG); d = ImageDraw.Draw(im)
    f, fs = ImageFont.truetype(FONT, 15), ImageFont.truetype(FONT, 12)
    d.text((14, 10), 'BESÖKSLOGG · %s' % time.strftime('%d NOV', time.gmtime(ev[0]['t'] + TZ)).lstrip('0'), font=f, fill=BRIGHT)
    d.line([14, 32, TW - 14, 32], fill=LINE)
    rad, y0, n = 17, 40, int(max(0.0, t) / 0.09)
    synliga = ev[:n]; plats = (TH - 40 - 34) // rad
    for i, e in enumerate(synliga[-plats:]):
        y = y0 + i * rad
        d.text((14, y), time.strftime('%H:%M:%S', time.gmtime(e['t'] + TZ)), font=fs, fill=DIM)
        d.text((100, y), 'EKORRE · LENNART', font=fs, fill=TEXT)
        d.text((TW - 14 - d.textlength('ACCESS GRANTED', font=fs), y), 'ACCESS GRANTED', font=fs, fill=GREEN)
    if n >= len(ev):
        d.line([14, TH - 30, TW - 14, TH - 30], fill=LINE)
        sum_ = '%s–%s · %d BESÖK' % (time.strftime('%H:%M', time.gmtime(ev[0]['t'] + TZ)), time.strftime('%H:%M', time.gmtime(ev[-1]['t'] + TZ)), len(ev))
        d.text((14, TH - 24), sum_, font=f, fill=GREEN)
    return np.asarray(im)

def ram(img, x, y, w, h):
    d = ImageDraw.Draw(img); d.rounded_rectangle([x - 1, y - 1, x + w, y + h], radius=6, outline=LINE, width=1)

if __name__ == '__main__':
    mapp, ut = sys.argv[1], sys.argv[2]
    ev = logg(mapp)
    k = {r: rutor(os.path.join(mapp, 'vy', e + '.mp4'), s, N) for e, s, r in KLIPP}
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', ut], stdin=subprocess.PIPE)
    for i in range(N):
        t = i / FPS
        u = ease((t - KRYMP0) / (KRYMP1 - KRYMP0)); mork = ease((L - t - 1 / FPS) / SVART)   # 1 -> 0 den sista sekunden
        if u <= 0:
            enc.stdin.write(k[0][i].tobytes()); continue
        fr = Image.new('RGB', (W, H), BG)
        # ruta 0: från helbild till rutan uppe till vänster
        x0, y0 = RUTA[0]; x, y = round(x0 * u), round(y0 * u); w, h = round(W + (TW - W) * u), round(H + (TH - H) * u)
        fr.paste(Image.fromarray(k[0][i]).resize((w, h), Image.LANCZOS), (x, y))
        if u >= 1: ram(fr, x, y, w, h)
        for r in (1, 2, 3):
            if t < TAND[r]: continue
            v = ease((t - TAND[r]) / 0.16)   # tänds på 4 rutor: från mörkt till full bild
            xr, yr = RUTA[r]
            src = loggruta(ev, t - TAND[r]) if r == 3 else np.asarray(Image.fromarray(k[r][i - int(TAND[r] * FPS)]).resize((TW, TH), Image.LANCZOS))
            fr.paste(Image.fromarray((src.astype(np.float32) * v + np.array(BG, np.float32) * (1 - v)).astype(np.uint8)), (xr, yr))
            ram(fr, xr, yr, TW, TH)
        if mork < 1: fr = Image.fromarray((np.asarray(fr, np.float32) * mork).astype(np.uint8))
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait()
    print('7.4 klar: %d rutor, %.2f s, rutorna tänds på %s s, %d besök i loggen (%s–%s)' % (
        N, N / FPS, ', '.join('%.2f' % TAND[r] for r in (1, 2, 3)), len(ev),
        time.strftime('%H:%M', time.gmtime(ev[0]['t'] + TZ)), time.strftime('%H:%M', time.gmtime(ev[-1]['t'] + TZ))))
