# Projekt Lennart - bildrutorna till utskriftsväggen (akt_utskrift.py), färggraderade med gradering.py (29/11).
#   film/timelapse/rutor/<k>/%04d.jpg för timelapse-klippen k (alla rutor fram till KLAR, i klippets egen takt, 1280 px).
#   film/timelapse/rutor/9/%04d.jpg: Marcus film vid skrivaren (1000008083), 25 rutor/s från 3,0 s, alltså där 5.1 slutar.
#   Den rutan spelar i normal fart, så att filmen rullar vidare från 5.1 när kameran backar ut till väggen.
# Kör (från trailermappen):  python3 film/verktyg/timelapse_rutor.py
import os, sys, glob, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import gradering
P = os.path.normpath(os.path.join(HERE, '..', '..')); TL = os.path.join(P, 'film', 'timelapse'); RUT = os.path.join(TL, 'rutor')
KLIPP = [2, 3, 4, 5, 6, 7, 8]                       # klipp 1 (elektroniklådan) är inte med sedan 29/11
KLAR = {2: 58, 3: 1202, 4: 67, 5: 51, 6: 51, 7: 242, 8: 343}   # samma som i akt_utskrift.py
SKRIVAREN = os.path.join(P, 'film', 'byggklipp', 'bakom', '1000008083.mp4'); S0, SL = 3.0, 10.4

def g_skrivaren():
    # samma gradering som 5.1 (skrivaren_51.py), mätt på hela delen som spelas i 5.1 och väggen: 0-13 s
    return gradering.kedja(SKRIVAREN, 0.0, 13.0, 'scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,setsar=1')

def ut(k):
    d = os.path.join(RUT, str(k)); os.makedirs(d, exist_ok=True)
    for f in glob.glob(os.path.join(d, '*.jpg')): os.remove(f)
    return d

if __name__ == '__main__':
    for k in KLIPP:
        f = glob.glob(os.path.join(TL, '%d - *.mp4' % k))[0]
        g = gradering.kedja(f, vf_fore='scale=1280:-2', vinjett=False)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f, '-vf', 'scale=1280:-2,' + g, '-frames:v', str(KLAR[k] + 1),
                        '-fps_mode', 'passthrough', '-q:v', '2', '-start_number', '0', os.path.join(ut(k), '%04d.jpg')], check=True)
        print(k, len(os.listdir(os.path.join(RUT, str(k)))), 'rutor')
    U = 'scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,setsar=1'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % S0, '-t', '%.3f' % SL, '-i', SKRIVAREN, '-vf', 'fps=25,%s,%s' % (U, g_skrivaren()),
                    '-q:v', '2', '-start_number', '0', os.path.join(ut(9), '%04d.jpg')], check=True)
    print(9, len(os.listdir(os.path.join(RUT, '9'))), 'rutor')
