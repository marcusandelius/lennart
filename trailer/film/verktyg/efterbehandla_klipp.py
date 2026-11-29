# Projekt Lennart - färggraderingen (gradering.py) på färdiga klipp i del 1 (29/11).
# 1.1, 1.3 och 1.4 är redan klippta ur mobilklippen, med titelövergången, namnskylten och nötens fall inbakade.
# Därför graderas de färdiga klippen. Originalet sparas första gången som film/klipp_<nr>_fore_gradering.mp4,
# och en ny körning utgår alltid från det, så graderingen läggs aldrig på två gånger.
#   0.6: bara slutet, där vändbrickorna visar balkongen. Graderingen tonar in 1,6–2,8 s, med samma värden som 1.1.
#   1.1, 1.3: hela klippet.
#   1.4: hela klippet, men den tonar ut de sista 0,5 s, när nöten faller ut i samma mörker som 2.1 börjar i.
# Kör (från trailermappen):  python3 film/verktyg/efterbehandla_klipp.py
import os, sys, shutil, subprocess
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); import gradering
P = os.path.normpath(os.path.join(HERE, '..', '..')); SB = os.path.join(P, 'storyboard', 'clips'); F = os.path.join(P, 'film')

def original(c):
    bak = os.path.join(F, 'klipp_%s_fore_gradering.mp4' % c)
    if not os.path.exists(bak): shutil.copy2(os.path.join(SB, c + '.mp4'), bak)
    return bak

def langd(f):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f], capture_output=True, text=True, check=True).stdout)

def gradera(c, kedja, k_uttryck=None):
    # k_uttryck: hur mycket av graderingen som syns, som funktion av T (sekunder). None = hela klippet.
    src = original(c); ut = os.path.join(SB, c + '.mp4')
    if k_uttryck is None:
        fc = '[0:v]%s,format=yuv420p[o]' % kedja
    else:
        fc = ("[0:v]format=yuv444p,split[a][b];[b]%s,format=yuv444p[g];"
              "[a][g]blend=all_expr='A*(1-(%s))+B*(%s)',format=yuv420p[o]") % (kedja, k_uttryck, k_uttryck)
    ljud = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a', '-show_entries', 'stream=index', '-of', 'csv=p=0', src],
                          capture_output=True, text=True).stdout.strip()
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-filter_complex', fc, '-map', '[o]', *(['-map', '0:a', '-c:a', 'copy'] if ljud else []),
                    '-c:v', 'libx264', '-crf', '16', '-preset', 'medium', '-movflags', '+faststart', ut], check=True)
    print(c, 'graderad')

k11 = gradering.kedja(original('1_1'), ra=False)
gradera('0_6', k11, 'clip((T-1.6)/1.2,0,1)')
gradera('1_1', k11)
gradera('1_3', gradering.kedja(original('1_3'), ra=False))
l14 = langd(original('1_4'))
gradera('1_4', gradering.kedja(original('1_4'), 0, l14 - 0.4, ra=False), 'clip((%.3f-T)/0.5,0,1)' % l14)
