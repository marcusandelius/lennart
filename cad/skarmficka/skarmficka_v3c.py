# Skärmficka för Waveshare Pico-LCD-2: ersätter skärmklämman (19_skarmklamma.stl).
# Ritad i Claude Code 2026-11-25 efter Marcus foton av kortet. Måtten på kortet är
# avlästa ur foton med tumstock och är osäkra (se docs/hardvara.md, avsnitt 3.6).
#
# Kortet skjuts ner ovanifrån mellan två sidoskenor och vilar på en hylla nedtill.
# En läpp nedtill och en regel upptill trycker kortet mot skärmramen. Regeln läggs
# i två spår i skenorna när kortet sitter på plats. Fickan skruvas fast i klackarna
# med samma två M3 som den gamla klämman.
#
# Utskrift: fickan stående som i huset (hyllan och skenornas underkant mot plattan).
# Då behöver bara de två flikarna stöd underifrån. Regeln skrivs ut som den ligger
# i huset, utan stöd.
#
# 9.23: justerbar (brickor 19c under flikarna, avlånga hål, regel +0/+1/+2).
# Användning (läser modellen ur förhandsgranskningen, se tools/extract_from_html.py):
#   python3 skarmficka.py parts_from_html.json [utmapp]
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from lib import *

src = sys.argv[1] if len(sys.argv) > 1 else 'parts_from_html.json'
out = sys.argv[2] if len(sys.argv) > 2 else '.'
os.makedirs(out, exist_ok=True)
parts, P = load(src)

# ---------- husets mått (uppmätta i modellen, version 9) ----------
Y_RAM = 3.2           # skärmramens baksida = kortets framsida
ZC = 103.0            # 9.22: kortets mitt 5 mm lägre än fönstrets mitt (108), efter provmontering
DX = 3.0              # 9.22: kortet 3 mm åt höger sett utifrån (+x), efter provmontering
REGEL_IN = 2.5        # 9.22: regelns tryckyta 2,5 mm närmare skärmen
# 9.23c: skrivs ut liggande på baksidan (flikarna ut till baksidan). 9.23b: förstärkt höger skena och plats för skruvskallarna. 9.23: justerbart. Höjd: distansbrickor (19c) under flikarna, 2 mm som utgångsläge (ZC 103), 0-4 mm ger ZC 101-105.
# Sidled: avlånga hål i flikarna, +-SLIDE. Regeln i tre varianter (+0, +1, +2 mm).
SHIM = 2.0            # brickor under flikarna i utgångsläget
SLIDE = 2.0           # hur långt fickan kan skjutas åt vardera hållet
PIL_X = 30.0          # klackarnas insida (klackarna går x ±30–38, y 3,3–18)
PIL_TOP = 112.0       # klackarnas ovansida
HOLE = (34.0, 10.6)   # hål för M3-insats i klackarna (Ø4)

# ---------- kortets mått, ur foton 2026-11-25 [verifiera] ----------
KW, KH = 48.0, 32.0   # kortets bredd och höjd (46–50 × 31–33)
T_LCD, T_PCB = 3.6, 2.9   # displayen, kortet med glipa
Y_BACK = Y_RAM + T_LCD + T_PCB          # kortets baksida, ca 9,7
H_HDR = 12.0                            # hylsornas höjd över kortet
HDR_L, HDR_W = 50.8, 2.54               # 20 hål à 2,54 mm
HDR_Z = 17.78 / 2                       # Pico-raderna sitter 17,78 mm isär
BTN_X0, BTN_X1 = 15.0, 21.5             # knapparna i hörnen
BTN_IN, BTN_OUT, BTN_H = 2.7, 1.3, 3.5  # hur långt de når in över kortet, ut över kanten, och höjd

# ---------- fickans mått ----------
# Allt som sänks ner ovanifrån måste gå fritt förbi kamerafästets klackar ovanför skärmen
# (x ±18–26 med y ≤ 17,6, och kamerakragen x ±16 med y ≤ 5,4, z ca 151–183).
Y_FREE = 17.9         # bakom klackarna är det fritt över hela bredden
Y_COLLAR = 5.7        # bakom kamerakragen är det fritt för |x| < 16
GX0 = 26.3            # skenornas insida: förbi klackarna (x 26) och hylsorna (x 25,4)
GX1 = PIL_X - 0.3     # skenornas utsida, intill klackarna för skruvarna
Z_SHELF = ZC - KH / 2 # hyllans ovansida = kortets underkant
Z_BOT = Z_SHELF - 3.0
Z_TOP = 126.0
Y_LIP = Y_BACK + 0.5  # läppens och regelns tryckyta (skumtejp om kortet glappar)
LIP_X = 12.0          # läpp och regel trycker bara mitt på, mellan knapparna
SHELF_X = 14.4        # hyllan mitt under kortet, innanför knapparna
Z_HDR_LO = ZC - HDR_Z - HDR_W / 2       # nedre hylsradens underkant
Z_HDR_HI = ZC + HDR_Z + HDR_W / 2       # övre hylsradens överkant
GROOVE_Y = (Y_FREE + 0.2, Y_FREE + 2.8) # regelns spår i skenorna
Y_GUIDE = 23.5

def fickan():
    """9.23: justerbar. Kortets styrning sitter DX åt höger och fickan står på SHIM mm brickor på klackarna.
    Båda skenorna går bara bakom (y > 18,2) och ovanför klackarna (x +-30-38, y 3,3-18, z 90,5-112), så fickan
    kan flyttas +-SLIDE i sidled och SHIM nedåt utan att ta i dem. Kortet styrs i sidled av hylsorna mot
    skenorna bakom klackarna (0,9 mm spel). Flikarna har avlånga hål."""
    f = Manifold()
    gi_r, gi_l = DX + GX0, DX - GX0            # styrytor för hylsorna: 29,3 och -23,3
    zf = PIL_TOP + SHIM                        # flikarnas undersida i utgångsläget
    klack = lambda sgn: box(-60 if sgn < 0 else 26.0, -26.0 if sgn < 0 else 60, Y_RAM, 18.2, 0, zf)
    # höger skena
    f += box(gi_r, gi_r + 3.4, Y_RAM + 0.1, Y_GUIDE, Z_BOT, Z_TOP) - klack(1)
    # vänster skena (bakom kamerafästet hela vägen in till hylsorna) och list
    f += box(-GX1 - 0.1, gi_l, 18.2, Y_GUIDE, Z_BOT, Z_TOP)
    f += box(-GX1 - 0.1, -GX0, Y_RAM + 0.1, Y_GUIDE, zf, Z_TOP)
    # flikarna, med avlånga hål
    for sgn, xa, xb in ((1, gi_r, 38.0 + SLIDE), (-1, -38.0 - SLIDE, -GX0)):
        f += box(xa, xb, 3.6, Y_GUIDE, zf, zf + 3.0)          # 9.23c: ut till baksidan, så att fickan kan skrivas ut liggande utan stöd
        hx = sgn * HOLE[0]
        f -= cylz(hx - SLIDE, HOLE[1], zf - 1, zf + 4, 1.7) + cylz(hx + SLIDE, HOLE[1], zf - 1, zf + 4, 1.7) + box(hx - SLIDE, hx + SLIDE, HOLE[1] - 1.7, HOLE[1] + 1.7, zf - 1, zf + 4)
    # 9.23b: höger skena hängde bara ihop med 1,2 mm (regelns spår åt upp skenan där fram- och bakdel möts);
    # förstärkning utanför spåret, ner till bottnen bakom klacken
    f += box(gi_r + 2.2, 36.2, 14.5, Y_GUIDE, zf, Z_TOP)
    f += box(gi_r + 3.4, 36.2, 18.2, Y_GUIDE, Z_BOT, zf)
    # 9.23b: plats för M3-skallen (Ø5,5) ovanpå flikarna i alla sidlägen
    for sgn in (1, -1):
        hx = sgn * HOLE[0]
        f -= cylz(hx - SLIDE, HOLE[1], zf + 3.0, Z_TOP + 1, 3.4) + cylz(hx + SLIDE, HOLE[1], zf + 3.0, Z_TOP + 1, 3.4) + box(hx - SLIDE, hx + SLIDE, HOLE[1] - 3.4, HOLE[1] + 3.4, zf + 3.0, Z_TOP + 1)
    # spår för regeln
    f -= box(gi_r - 0.1, gi_r + 2.2, GROOVE_Y[0] - 0.2, GROOVE_Y[1] + 0.2, Z_HDR_HI + 0.4, Z_TOP + 1)
    f -= box(gi_l - 2.2, gi_l + 0.1, GROOVE_Y[0] - 0.2, GROOVE_Y[1] + 0.2, Z_HDR_HI + 0.4, Z_TOP + 1)
    # tvärslåar bak och hylla
    f += box(DX + SHELF_X - 0.1, gi_r + 0.1, 18.2, Y_GUIDE, Z_BOT, Z_SHELF)
    f += box(-GX1 - 0.1, DX - SHELF_X + 0.1, 18.2, Y_GUIDE, Z_BOT, Z_SHELF)
    f += box(DX - SHELF_X, DX + SHELF_X, Y_COLLAR, Y_GUIDE, Z_BOT, Z_SHELF)
    lip = box(DX - LIP_X, DX + LIP_X, Y_LIP, Y_LIP + 4.0, Z_SHELF - 0.1, Z_HDR_LO - 0.6)
    zt = Z_HDR_LO - 0.6
    lip -= yz_prism([(Y_LIP - 0.1, zt - 1.5), (Y_LIP + 1.5, zt + 0.1), (Y_LIP - 0.1, zt + 0.1)], DX - LIP_X - 1, DX + LIP_X + 1)
    f = f + lip
    # bakre underkanten avfasad 45 grader: fri från skivkåpan (z = y + 61,8) även i lägsta läget (SHIM mm lägre)
    f -= yz_prism([(13.6, 78.0), (Y_GUIDE + 1, 78.0), (Y_GUIDE + 1, Y_GUIDE + 1 + 62.4 + SHIM)], -45, 45)   # linjen z = y + 64,4
    return f


def brickor():
    """19c: distansbrickor under flikarna, på klacken (7,6 x 14,4, hål Ø3,4). 4 st 1 mm och 2 st 2 mm."""
    out = []
    for k, t in enumerate((1, 1, 2, 1, 1, 2)):
        b = box(0, 7.6, 0, 14.4, 0, t) - cylz(3.8, 7.3, -1, t + 1, 1.7)
        out.append(b.translate([k * 10.0, 0, 0]))
    m = Manifold()
    for b in out: m += b
    return m


def regeln(extra=0.0):
    zb = Z_HDR_HI + 0.6
    r = box(DX - (GX0 + 2.0), DX + GX0 + 2.0, GROOVE_Y[0], GROOVE_Y[1], zb, zb + 3.5)   # bom i spåren
    r += box(DX - LIP_X, DX + LIP_X, Y_LIP - REGEL_IN - extra, GROOVE_Y[1], zb, zb + 3.5)      # tryckyta mitt på (9.22: 2,5 mm djupare)
    r += box(DX - 4, DX + 4, GROOVE_Y[0], GROOVE_Y[1], zb + 3.4, Z_TOP + 4)            # grepp
    return r

def kortet():
    k = box(-KW / 2, KW / 2, Y_RAM, Y_BACK, ZC - KH / 2, ZC + KH / 2)
    for s in (1, -1):
        k += box(-HDR_L / 2, HDR_L / 2, Y_BACK, Y_BACK + H_HDR, ZC + s * HDR_Z - HDR_W / 2, ZC + s * HDR_Z + HDR_W / 2)
        for sx in (1, -1):
            a, b = sorted((sx * BTN_X0, sx * BTN_X1))
            e = ZC + s * KH / 2
            z0, z1 = sorted((e - s * BTN_IN, e + s * BTN_OUT))
            k += box(a, b, Y_BACK, Y_BACK + BTN_H, z0, z1)
    return k

F, R, K = fickan(), regeln(), kortet().translate([DX, 0, 0])

# ---------- kontroller ----------
print('fickan', bb(F).tolist(), 'volym', round(F.volume()), 'mm3')
print('regeln', bb(R).tolist(), 'volym', round(R.volume()), 'mm3')
print('kortet + hylsor', bb(K).tolist())
print('krock fickan/kortet:', round((F ^ K).volume(), 2), ' regeln/kortet:', round((R ^ K).volume(), 2), ' fickan/regeln:', round((F ^ R).volume(), 2))
# kortet skjuts ner ovanifrån: svep det uppåt och se att inget tar emot
sweep = Manifold.batch_hull([K, K.translate([0, 0, 40])])
hdrs = Manifold()
for s in (1, -1):
    hdrs += box(DX - HDR_L / 2, DX + HDR_L / 2, Y_BACK, Y_BACK + H_HDR, ZC + s * HDR_Z - HDR_W / 2, ZC + s * HDR_Z + HDR_W / 2 + 40)
print('krock när kortet skjuts ner (kanter):', round((F ^ (box(DX - KW/2, DX + KW/2, Y_RAM, Y_BACK, ZC - KH/2, ZC + KH/2 + 40))).volume(), 2),
      ' (hylsor):', round((F ^ hdrs).volume(), 2))
skip = {'skarmklamma', 'skarmram'}
for p in parts:
    if p['name'] in skip: continue
    m = M(P, p['name'])
    for n, part in (('fickan', F), ('regeln', R), ('kortet', K)):
        v = (m ^ part).volume()
        if v > 0.01: print(f'krock {n}/{p["name"]}: {v:.2f} mm3')
mag = M(P, 'notmagasin') ^ box(-30, 30, 0, 60, Z_BOT, Z_TOP)
print('fritt djup bakom hylsorna till magasinet:', round(bb(mag)[0][1] - (Y_BACK + H_HDR), 1), 'mm')

toT(F).export(os.path.join(out, '19_skarmficka.stl'))
toT(R).export(os.path.join(out, '19b_skarmficka_regel.stl'))
toT(regeln(1.0)).export(os.path.join(out, '19b_skarmficka_regel_plus1.stl'))
toT(regeln(2.0)).export(os.path.join(out, '19b_skarmficka_regel_plus2.stl'))
toT(brickor()).export(os.path.join(out, '19c_skarmficka_brickor.stl'))
# justeringsområdet: fickan i ytterlägena (sidled +-SLIDE, höjd -SHIM..+SHIM) mot huset och doseringen
for ddx in (-SLIDE, 0, SLIDE):
    for ddz in (-SHIM, 0, SHIM):
        Fm = F.translate([ddx, 0, ddz]); Rm = R.translate([ddx, 0, ddz])
        for p in parts:
            if p['name'] in skip: continue
            for n, part in (('fickan', Fm), ('regeln', Rm)):
                v = (M(P, p['name']) ^ part).volume()
                if v > 0.01: print(f'läge dx {ddx:+} dz {ddz:+}: krock {n}/{p["name"]}: {v:.2f} mm3')
print('ytterlägen kontrollerade')
toT(K).export(os.path.join(out, 'skarmkort_ungefar.stl'))
json.dump(dict(KW=KW, KH=KH, Y_BACK=Y_BACK, GX0=GX0, Z_SHELF=Z_SHELF, Y_LIP=Y_LIP), open(os.path.join(out, 'skarmficka.json'), 'w'))
# fickan sänks ner ovanifrån när taket är av: inget får ta emot på vägen
for n, part in (('fickan', F), ('regeln', R)):
    path = Manifold()
    for dz in range(1, 101, 1): path += part.translate([0, 0, dz])
    for p in parts:
        if p['name'] in skip | {'tak_v', 'tak_h', 'takpackning', 'kamerafaste', 'notmagasin'}: continue   # sänks ner i mittläget
        v = (M(P, p['name']) ^ path).volume()
        if v > 0.01: print(f'i vägen när {n} sänks ner: {p["name"]} {v:.2f} mm3')
print('klart')
