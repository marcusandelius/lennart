# Projekt Lennart - 5.1 "Sen fick 3D-skrivaren på kontoret gå varm": Marcus film vid skrivaren (1000008083), 3,0 s som förut.
#   Sedan 29/11 bara det klippet, från början och i normal fart: kameran åker fram mot skrivaren och in mot glaset.
#   Tonar upp ur svart, eftersom 4.2 slutar i filamentrullens nav. Klippet rullar sedan vidare i den stora rutan
#   uppe till vänster i utskriftsväggen (5.2-5.3, rutor/9 i timelapse_rutor.py), med samma gradering.
#   Tidigare (28/11) började 5.1 med slicern (1000008063) och visade skrivhuvudet i dubbel fart.
# Kör:  python3 skrivaren_51.py <mapp med originalklippen> <ut.mp4>
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import timelapse_rutor
SRC, UT = sys.argv[1], sys.argv[2]
U = 'scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720,setsar=1'
G = timelapse_rutor.g_skrivaren()                       # färgerna (gradering.py), samma som rutan i väggen
# crop 1262 x 710: samma utsnitt som syns av huvudrutan i väggens första bildruta (D0 i akt_utskrift.py), så att bytet inte syns
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-t', '%.3f' % timelapse_rutor.S0, '-i', os.path.join(SRC, '1000008083.mp4'),
                '-vf', f'fps=25,{U},{G},crop=1262:710:9:0,scale=1280:720,fade=t=in:st=0:d=0.25', '-frames:v', '75', '-an',
                '-c:v', 'libx264', '-crf', '16', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', UT], check=True)
print('5.1 klar', UT)
