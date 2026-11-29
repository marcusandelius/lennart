# Projekt Lennart - färggradering av Marcus mobilklipp (29/11).
# Ett gemensamt utseende för alla inspelade klipp, så att de ser ut att höra till samma film som 3D-scenerna:
#   1. lätt brusreducering (mobilkamerornas brus i inomhusljus),
#   2. vitbalans per klipp: grå-världen-metoden, till 60 %, så att lysrörsgult och kallt dagsljus möts på mitten
#      utan att ljuset tappar sin karaktär,
#   3. exponering per klipp: mellantonerna flyttas en bit mot samma nivå, så att klippen inte hoppar i ljusstyrka,
#   4. kontrastkurva (S-kurva) med svartpunkten kvar, så att mörka 3D-bakgrunder inte lyfts,
#   5. delad ton: skuggorna dras svagt mot filmens petroleumblå och högdagrarna mot varmt,
#   6. vibrans (mättar de omättade färgerna mest, så att hud och röd träpanel inte blir för starka),
#   7. skärpning (contrast adaptive sharpening) och en svag vinjett.
# Används av skrivaren_51.py, bakom_kulisserna.py, tre_rutor.py och efterbehandla_klipp.py.
import subprocess, numpy as np

KURVA = "curves=master='0/0 0.06/0.045 0.25/0.215 0.5/0.5 0.75/0.785 0.93/0.95 1/1'"
TON = 'colorbalance=rs=-0.025:bs=0.03:rm=0.01:bm=-0.005:rh=0.025:gh=0.008:bh=-0.02'
VIBRANS = 'vibrance=intensity=0.14'
VINJETT = 'vignette=angle=0.42'


def matt(fil, start=0.0, langd=None, vf_fore='', n=8):
    # medelfärg och medianluma i klippets mellantoner, ur n rutor jämnt fördelade över [start, start+langd]
    if langd is None:
        langd = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', fil],
                                     capture_output=True, text=True, check=True).stdout) - start
    px = []
    for i in range(n):
        t = start + langd * (i + 0.5) / n
        vf = (vf_fore + ',' if vf_fore else '') + 'scale=160:-2'
        r = subprocess.run(['ffmpeg', '-v', 'error', '-ss', '%.3f' % t, '-i', fil, '-frames:v', '1', '-vf', vf,
                            '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout
        if r: px.append(np.frombuffer(r, np.uint8).reshape(-1, 3).astype(np.float32) / 255)
    p = np.concatenate(px)
    y = p @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    mx, mn = p.max(1), p.min(1); sat = (mx - mn) / np.maximum(mx, 1e-3)
    m = (y > 0.12) & (y < 0.9) & (sat < 0.45)            # mellantoner, inte de starkaste färgerna (röd panel, gröna kort)
    if m.sum() < 200: m = (y > 0.05) & (y < 0.95)
    return p[m].mean(0), float(np.median(y))


def kedja(fil, start=0.0, langd=None, vf_fore='', ra=True, vinjett=True, styrka=1.0):
    # ffmpeg-filter för klippet. vf_fore: det som görs före graderingen (beskärning, skalning), samma som vid mätningen.
    # ra=True: originalklipp (brusreducering och skärpning). ra=False: redan bearbetade klipp (de gamla klippen i del 1).
    medel, med = matt(fil, start, langd, vf_fore)
    gra = medel.mean()
    g = 1 + 0.6 * styrka * (gra / medel - 1)              # vitbalans till 60 %
    g = np.clip(g, 0.85, 1.18); g = g / (g @ np.array([0.2126, 0.7152, 0.0722]))   # behåll ljusstyrkan
    e = np.clip(1 + 0.5 * styrka * (0.42 / max(med, 0.05) - 1), 0.85, 1.25)   # exponering, halvvägs mot 0,42
    k = []
    if ra: k.append('hqdn3d=1.5:1.2:3:3')
    k.append('colorchannelmixer=rr=%.4f:gg=%.4f:bb=%.4f' % tuple(g * e))
    k += [KURVA, TON, VIBRANS]
    if ra: k.append('cas=strength=0.35')
    if vinjett: k.append(VINJETT)
    return ','.join(k)


if __name__ == '__main__':
    import sys
    print(kedja(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 0.0))
