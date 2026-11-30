# Projekt Lennart - besöken från lennart.cam i samma vy som livesidan (30/11).
# CAM 01 (stationens kamera i huset, ut mot uteplatsen) i helbild och CAM 02 (kameran som filmar huset) som bild i bilden
# uppe till höger, med klockslag, REC och sajtens ränder. Utseendet följer server/static/lss.css på main
# (.osd, .pip, .scan): mörkgrön ruta bakom texten, ränder 1 px av 3 med 16 % svart, kamera 2 32 % bred med grön kant.
#
# Kamerorna spelas i takt: varje ruta i filmen motsvarar ett klockslag, och båda kamerorna visar bilden från just det
# klockslaget. Starttiderna kommer från händelseloggen (/api/events, "videos" -> "start"). Kamera 2:s tid finjusteras med
# den förskjutning som mäts här: rörelsen i de två kamerorna jämförs (korrelation över tid, steg om 0,05 s). Är matchningen
# svag (under 0,6) används loggens tid som den är.
#
# Kör (från trailermappen):
#   python3 film/verktyg/overvakningsvy.py <mapp med klippen och events.json> <ut-mapp> <händelse-id> [...]
# Klippen hämtas från https://lennart.cam/media/e/<id>-cam1.mp4 och -cam2.mp4 och ligger lokalt (committas inte).
import json, os, subprocess, sys, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1280, 720, 25
HERE = os.path.dirname(os.path.abspath(__file__)); P = os.path.normpath(os.path.join(HERE, '..', '..'))
FONT = next(f for f in [os.path.join(P, 'film', 'fria-typsnitt', 'liberation-mono-bold-latin.woff2'),
                        '/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf'] if os.path.exists(f))
BG, BRIGHT, RED, LINE = (6, 18, 11), (233, 247, 238), (255, 107, 92), (31, 107, 61)
PW = round(W * 0.32); PH = round(PW * 9 / 16); PX, PY = W - 8 - PW, 32   # kamera 2: .pip { top:34px; right:8px; width:32% }
TZ = 3600   # svensk vintertid, UTC+1

def rutor(f, start, n):
    """n rutor i 25 bilder/s från klippets början, i full storlek, där ruta k visar klippets bild vid k/25 s."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', 'fps=%d,scale=%d:%d:flags=lanczos,format=rgb24' % (FPS, W, H),
                          '-frames:v', str(n), '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)

def rorelse(f):
    w, h = 64, 36
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', 'scale=%d:%d,format=gray' % (w, h), '-f', 'rawvideo', '-'], capture_output=True).stdout
    x = np.frombuffer(raw, np.uint8).reshape(-1, h, w).astype(float)
    ts = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v', '-show_entries', 'frame=pts_time', '-of', 'csv=p=0', f],
                        capture_output=True, text=True).stdout.split()
    t = np.array([float(v) for v in ts if v][:len(x)])
    return t[1:], np.abs(np.diff(x, axis=0)).mean(axis=(1, 2))

def forskjutning(f1, s1, f2, s2):
    t1, m1 = rorelse(f1); t2, m2 = rorelse(f2)
    a1, a2 = s1 + t1, s2 + t2
    g = np.arange(max(a1[0], a2[0]) - 8, min(a1[-1], a2[-1]) + 8, 0.05)
    b1 = np.interp(g, a1, m1, left=0, right=0)
    best = (-1, 0.0)
    for off in np.arange(-6, 6.01, 0.05):
        b2 = np.interp(g, a2 + off, m2, left=np.nan, right=np.nan); ok = ~np.isnan(b2)
        if ok.sum() >= 100: best = max(best, (np.corrcoef(b1[ok], b2[ok])[0, 1], round(off, 2)))
    return best

def osd(d, x, y, text, size, color=BRIGHT, right=False, bg=True):
    f = ImageFont.truetype(FONT, size); l, t, r, b = d.textbbox((0, 0), text, font=f)
    w, h = r - l + 12, size + 8
    if right: x -= w
    if bg: d.rectangle([x, y, x + w, y + h], fill=BG + (184,))
    d.text((x + 6 - l, y + 4 + (size - (b - t)) // 2 - t + 1), text, font=f, fill=color)
    return x, w

def lager():
    """Det som inte ändras: etiketter, ränder, ramen runt kamera 2. Klockan och REC ritas per ruta."""
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    osd(d, 8, 8, 'CAM 01 · UTEPLATSEN', 15)
    d.rounded_rectangle([PX - 1, PY - 1, PX + PW, PY + PH], radius=6, outline=LINE, width=1)
    osd(d, PX + 4, PY + 4, 'CAM 02', 12)
    mask = Image.new('L', (PW, PH), 0); ImageDraw.Draw(mask).rounded_rectangle([0, 0, PW - 1, PH - 1], radius=6, fill=255)
    return ov, np.asarray(mask, np.float32)[..., None] / 255

def bygg(mapp, ut, eid, ev):
    v = ev['videos']; f1, f2 = ['%s/%s-%s.mp4' % (mapp, eid, c) for c in ('cam1', 'cam2')]
    s1, s2 = v['cam1']['start'], v['cam2']['start']
    c, off = forskjutning(f1, s1, f2, s2)
    if c < 0.6: off = 0.0
    s2 += off
    d1 = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f1], capture_output=True, text=True).stdout)
    d2 = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f2], capture_output=True, text=True).stdout)
    a0, a1 = max(s1, s2), min(s1 + d1, s2 + d2)
    n = int((a1 - a0) * FPS)
    k1, k2 = rutor(f1, s1, int(d1 * FPS) + 2), rutor(f2, s2, int(d2 * FPS) + 2)
    ov, mask = lager(); ovn = np.asarray(ov, np.float32); oa = ovn[..., 3:] / 255
    scan = np.ones((H, 1, 1), np.float32); scan[0::3] = 0.84          # .scan: 1 px av 3, 16 % svart
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H), '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', ut], stdin=subprocess.PIPE)
    for i in range(n):
        a = a0 + i / FPS
        b1 = k1[min(len(k1) - 1, int(round((a - s1) * FPS)))].astype(np.float32)
        b2 = k2[min(len(k2) - 1, int(round((a - s2) * FPS)))]
        pip = np.asarray(Image.fromarray(b2).resize((PW, PH), Image.LANCZOS), np.float32)
        b1[PY:PY + PH, PX:PX + PW] = pip * mask + b1[PY:PY + PH, PX:PX + PW] * (1 - mask)
        b1 = b1 * (1 - oa) + ovn[..., :3] * oa
        fr = Image.fromarray((b1 * scan).clip(0, 255).astype(np.uint8)); d = ImageDraw.Draw(fr, 'RGBA')
        osd(d, W - 8, 8, time.strftime('%H:%M:%S', time.gmtime(a + TZ)), 15, right=True)
        if (a % 1.0) < 0.5:   # pricken blinkar en gång i sekunden
            d.ellipse([12, H - 22, 20, H - 14], fill=RED); d.ellipse([PX + PW - 14, PY + PH - 14, PX + PW - 6, PY + PH - 6], fill=RED)
        osd(d, 22, H - 30, 'REC', 13, color=RED, bg=False)
        enc.stdin.write(fr.tobytes())
    enc.stdin.close(); enc.wait()
    print('%s: %.1f s (%s–%s), kamera 2 flyttad %+.2f s (korrelation %.2f%s) -> %s' % (
        eid, n / FPS, time.strftime('%H:%M:%S', time.gmtime(a0 + TZ)), time.strftime('%H:%M:%S', time.gmtime(a1 + TZ)),
        off, c, ', för svag, loggens tid används' if c < 0.6 else '', ut))

if __name__ == '__main__':
    mapp, utmapp = sys.argv[1], sys.argv[2]; os.makedirs(utmapp, exist_ok=True)
    ev = {e['id']: e for e in json.load(open(os.path.join(mapp, 'events.json')))['events']}
    for eid in sys.argv[3:]:
        bygg(mapp, os.path.join(utmapp, eid + '.mp4'), eid, ev[eid])
