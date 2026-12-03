"""Brevlådan: större servohål och en hake som håller taket (2026-12-03).

Två saker Marcus märkte när han satte ihop brevlådan:

1. Servot gick inte att trycka på plats förrän han hade klippt bort vitt material vid hålet i brevlådans
   vänstra vägg (den som vetter mot luckan). Hålet är i dag Ø 9 mm runt axeln, med en U-formad slits
   upp till toppen som taket fyller med en tunga. MG90S har ett kugghjulstorn runt axeln som är ungefär
   lika brett som servot, cirka 12 mm [osäkert], och tornet sticker in i väggen. Hålet görs Ø 13 mm
   (HAL_R) och slitsen lika bred. Slitsen går då ut genom brevlådans baksida, där Marcus klippte.
   Takets tunga breddas så att den fyller den nya slitsen och sluter sig runt tornet.

2. Taket lossnade lätt. Det hålls i dag bara av tungan i slitsen och av en 4 mm kant innanför den högra
   väggen, inget hakar fast. Brevlådans baksida står 2 mm från husets vägg, så det går inte att nå in
   bakifrån. Därför får taket en snäpphake på insidan av den högra väggen (utsidan, längst bort från
   luckan): en fjädrande arm med en hulling som klickar in i ett fönster i väggen. Hullingens ovansida
   är rak, så taket går inte att dra av. För att ta av taket trycker man in hullingen genom fönstret med
   en penna eller en liten skruvmejsel och lyfter.
   Armen är 1,2 mm tjock och cirka 11 mm lång och fjädrar 1 mm när taket trycks ner. Framkanten är
   sned (45°), så att armen skrivs ut utan stöd (taket skrivs ut stående på framsidan).

Kontroller: inga krockar mellan taket, brevlådan, skålen (ny och gammal), luckan 0–100° och ett
ungefärligt servo med Ø 12,2 mm torn [osäkert]. Taket ska inte gå att lyfta eller vicka loss när haken
sitter i: skriptet lyfter taket och vrider det kring brevlådans fyra överkanter och skriver ut hur långt
det kommer.

Användning:
  python3 tools/brevlada_tak.py <mapp med stl/ och parts_from_html.json> <mapp med version 12-filerna> <ny skål (07_skal_med_sarg_hus.stl)> <utmapp>
Kräver trimesh och manifold3d.
"""
import base64, json, sys
import numpy as np, trimesh
from manifold3d import Manifold, Mesh

SRC, V12, NY, OUT = sys.argv[1:5]
def man(t): return Manifold(Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
def tri(m):
    me = m.to_mesh(); return trimesh.Trimesh(np.array(me.vert_properties)[:, :3], np.array(me.tri_verts), process=False)
def box(x0, x1, y0, y1, z0, z1): return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def cyl_x(x0, x1, y, z, r, n=96): return Manifold.cylinder(x1 - x0, r, r, n).rotate([0, 90, 0]).translate([x0, y, z])
parts = {p["name"]: p for p in json.load(open(f"{SRC}/parts_from_html.json"))}
def ptri(n):
    p = parts[n]
    return trimesh.Trimesh(np.frombuffer(base64.b64decode(p["pos"]), np.float32).reshape(-1, 3),
                           np.frombuffer(base64.b64decode(p["idx"]), np.uint32).reshape(-1, 3), process=True)

# Husets koordinater (mm). Brevlådan (vit): x 40..74, y -22,5..-2, väggarnas topp z 46.
# Vänster vägg x 40,05..41,95 med slits y -12,55..-3,45. Takets tunga x 40,1..43,2, y -12,3..-3,7.
# Höger vägg x 72,05..73,95. Takets kant innanför den: x 70,5..71,85, z 42,05..46.
TO_PRINT_VIT = [-12.4, 23.6, 0.0]   # som 07_farstukvist_* (tools/skal_med_sarg.py)
H = (-8.0, 32.2)                    # servoaxeln = luckans gångjärn (y, z), längs x
HAL_R = 6.5                         # nytt hål runt kugghjulstornet (i dag 4,5)
Y_SLITS_FRAM = -14.5                # slitsens framkant (i dag -12,55). Bakåt går slitsen ut genom baksidan.
SPEL = 0.25                         # spel mellan tungan och slitsen, som i dag
# haken
ARM_X = (70.65, 71.85)              # armens tjocklek 1,2 mm, utsidan i linje med takets kant
ARM_TOPP = 42.1                     # armen sitter under takets kant (z 42,05) och är ett stycke med den
Z_HULL = 30.2                       # hullingens underkant = armens nedre ände
HULL_UT = 72.85                     # hullingen går 0,8 mm in i väggen (väggens insida 72,05)
HULL_H = 1.8                        # hullingens höjd, de nedre 1,0 mm är en 45° fas
Y_ARM_BAK = -8.0                    # armens bakkant
Y_ARM_FRAM = -13.5                  # armens framkant nertill. Uppåt går framkanten i 45° framåt.
FONSTER_SPEL = 0.3

W0, K0 = man(ptri("skal_vit")), man(ptri("servokapa"))

# 1. större hål och bredare slits i vänster vägg
W = W0 - cyl_x(39.9, 44.5, H[0], H[1], HAL_R) - box(39.9, 44.5, Y_SLITS_FRAM, -1.9, H[1], 47.0)
K = K0 + (box(40.1, 43.2, Y_SLITS_FRAM + SPEL, -2.0, H[1], 46.05) - cyl_x(39.5, 44.5, H[0], H[1], HAL_R))
K = K - cyl_x(39.5, 44.5, H[0], H[1], HAL_R)

# 2. snäpphaken
z_hull_topp = Z_HULL + HULL_H
# armen blir något tjockare uppåt och går över i takets kant (x 70,5) utan något steg, där böjningen är störst
arm = Manifold.batch_hull([box(ARM_X[0], ARM_X[1], -20.35, Y_ARM_BAK, Z_HULL, Z_HULL + 0.1),
                           box(70.5, ARM_X[1], -20.35, Y_ARM_BAK, ARM_TOPP - 0.15, ARM_TOPP)])
hulling = Manifold.batch_hull([box(ARM_X[1] - 0.05, ARM_X[1], -20.35, Y_ARM_BAK, Z_HULL, z_hull_topp),
                               box(HULL_UT - 0.01, HULL_UT, -20.35, Y_ARM_BAK, Z_HULL + 1.0, z_hull_topp)])
r2 = 2 ** 0.5
hake = (arm + hulling).trim_by_plane([0, 1 / r2, 1 / r2], (Y_ARM_FRAM + Z_HULL) / r2)   # behåll y + z >= Y_ARM_FRAM + Z_HULL
K = K + hake
y_f0 = Y_ARM_FRAM - HULL_H
fonster = box(71.9, 74.2, y_f0 - FONSTER_SPEL, Y_ARM_BAK + FONSTER_SPEL, Z_HULL - 0.05, z_hull_topp + 0.25)
W = W - fonster

# ---- kontroller ----
fel = []
# brevlådans fil har två kroppar redan i dag: lådan och vänster gångjärnsfäste vid x -40
for namn, m, m0 in (("brevlådan", W, W0), ("taket", K, K0)):
    n, n0 = len(tri(m).split(only_watertight=False)), len(tri(m0).split(only_watertight=False))
    print(f"{namn}: {n} kropp(ar) (i dag {n0}), volym {m.volume():.0f} mm3 (i dag {m0.volume():.0f})")
    if n != n0: fel.append(f"{namn} har fått lösa delar")
v = (W ^ K).volume(); print(f"taket mot brevlådan: {v:.3f} mm3")
if v > 0.01: fel.append("taket krockar med brevlådan")
# ungefärligt MG90S-torn [osäkert]: Ø 12,2, från väggens utsida och in till servots kropp
torn = cyl_x(40.5, 44.6, H[0], H[1], 6.1)
print(f"tornet Ø 12,2 mot brevlåda+tak: i dag {(torn ^ (W0 + K0)).volume():.1f} mm3, nu {(torn ^ (W + K)).volume():.3f} mm3")
if (torn ^ (W + K)).volume() > 0.01: fel.append("tornet krockar")
others = {"skal_ny": man(trimesh.load(f"{NY}/07_skal_med_sarg_hus.stl")), "skal": man(ptri("skal"))}
for n in ("kuvert", "servobricka", "brevlada_las", "kropp", "kropp_vit", "stupror", "stupror_vit", "stupror_list"):
    others[n] = man(ptri(n))
for n, m in others.items():
    # bara det som är nytt jämfört med i dag räknas (brevlådan har bara fått mindre material)
    ny = ((K - K0) ^ m).volume()
    if ny > 0.01: print(f"KROCK taket mot {n}: {ny:.2f} mm3"); fel.append(f"taket mot {n}")
L = [man(trimesh.load(f"{V12}/{n}.stl")).translate([2.0, -25.8, 28.2]) for n in ("08_lucka_svart_v12", "08_lucka_vit_v12")]
lid = L[0] + L[1]; worst = 0.0
for a in range(0, 101, 4):
    r = lid.translate([0, -H[0], -H[1]]).rotate([-a, 0, 0]).translate([0, H[0], H[1]])
    worst = max(worst, ((r ^ K) - K0).volume(), ((r ^ W) - W0).volume())
print(f"luckan 0–100° mot nya tak och brevlåda: största nya krock {worst:.3f} mm3")
if worst > 0.01: fel.append("luckan krockar")
# armen fjädrar inåt när taket trycks ner: hur långt in kommer den?
print(f"armen fjädrar in till x {ARM_X[0] - (HULL_UT - 72.05) - 0.2:.2f} (servots kropp slutar vid x ~67,2 [osäkert])")

# låser haken? lyft taket och vrid det kring brevlådans överkanter
def fri(f, steg):
    for s in steg:
        if (f(s) ^ W).volume() > 0.02: return s
    return None
lyft = fri(lambda d: K.translate([0, 0, d]), np.arange(0.05, 3.0, 0.05))
print(f"rakt upp: stopp efter {lyft:.2f} mm")
kanter = {"vänster sida upp (vrider kring höger överkant)": ([73.95, 0, 46.0], [0, 1, 0], 1),
          "höger sida upp (kring vänster överkant)": ([40.05, 0, 46.0], [0, 1, 0], -1),
          "baksidan upp (kring framkanten)": ([0, -22.45, 46.0], [1, 0, 0], -1),
          "framsidan upp (kring bakkanten)": ([0, -2.0, 46.0], [1, 0, 0], 1)}
for namn, (p, ax, sg) in kanter.items():
    def vrid(a, p=p, ax=ax, sg=sg):
        rot = [0, sg * a, 0] if ax[1] else [sg * a, 0, 0]
        return K.translate([-p[0], -p[1], -p[2]]).rotate(rot).translate(p)
    a = fri(vrid, np.arange(0.25, 15.0, 0.25))
    print(f"{namn}: stopp efter {a}°" if a else f"{namn}: INGET STOPP inom 15°")
    if a is None or a > 4: fel.append(f"taket kan vickas: {namn}")
# utan hake (bara större slits) som jämförelse
K_utan = K - hake
a = fri(lambda d: K_utan.translate([0, 0, d]), np.arange(0.5, 20, 0.5))
print(f"utan haken går taket rakt upp utan stopp: {a is None}")

# ---- export ----
w = tri(W); w.apply_translation(TO_PRINT_VIT); w.export(f"{OUT}/07_farstukvist_vit_servohal.stl")
k = tri(K); k.vertices = np.c_[k.vertices[:, 0] - 57.0, -k.vertices[:, 2] + 47.6, k.vertices[:, 1] + 22.5]
k.export(f"{OUT}/09_brevlada_tak_hake.stl")
tri(W).export(f"{OUT}/brevlada_hus.stl"); tri(K).export(f"{OUT}/tak_hus.stl")
# utskriftslägena ska stämma med originalen
for n, m0, f in (("07_farstukvist_vit", W0, lambda v: v + TO_PRINT_VIT),
                 ("09_brevlada_tak", K0, lambda v: np.c_[v[:, 0] - 57.0, -v[:, 2] + 47.6, v[:, 1] + 22.5])):
    o = trimesh.load(f"{SRC}/stl/{n}.stl"); t = tri(m0); d = np.abs(np.sort(f(t.vertices), 0)[[0, -1]] - o.bounds).max()
    print(f"utskriftsläge {n}: avvikelse {d:.3f} mm")
    if d > 0.05: fel.append(f"utskriftsläget för {n}")
print("k bounds (utskrift)", k.bounds.round(2).tolist(), "vit", w.bounds.round(2).tolist())
print("FEL: " + "; ".join(fel) if fel else "inga fel")
