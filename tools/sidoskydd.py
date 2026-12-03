"""Sidoskydd för skålens vänstersida (2026-12-03).

Lennart bet av sargens bakre ände på vänster sida och kom åt luckans kant där sargen slutar. Det här
skyddet skruvas utanpå skålens vänstervägg med två M3-skruvar och muttrar på insidan. Det är L-format
och fyller resten av vänstersidan runt den limmade sargen, utan att gå över den:

- Nedre delen under sargen, från skålens framkant till strax före gångjärnsfästet.
- Övre delen i full höjd bakom sargens ände, 24 mm bred, som en fortsättning av sargen bredvid
  luckans kant, med samma springa (0,7 mm). Den täcker även den bit av sargen som Lennart bitit bort.
  Sargens limmade modell kortas därför i kontrollerna till det som finns kvar. Luckan rörs aldrig. Den är 1,5 mm tjockare än sargen, så sargens
  bitna ände ligger skyddad bakom kanten.
- Försänkta hål för M3, så att inget skruvhuvud sticker ut. Skyddet används som borrmall för hålen i skålen.
- Rundade kanter.

Kontroller: skyddet krockar inte med husets delar, sargen eller luckan när den öppnas 0–100°,
och skruvarna med muttrar har fri plats på skålens insida.

Användning:
  python3 tools/sidoskydd.py <mapp med stl/ och parts_from_html.json> <mapp med version 12-filerna> <utmapp>
Kräver trimesh och manifold3d.
"""
import base64, json, math, sys
import numpy as np, trimesh
from manifold3d import Manifold, Mesh

SRC, V12, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
def man(t): return Manifold(Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
def tri(m):
    me = m.to_mesh(); return trimesh.Trimesh(np.array(me.vert_properties)[:, :3], np.array(me.tri_verts), process=False)
def box(x0, x1, y0, y1, z0, z1): return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def rbox(x0, x1, y0, y1, z0, z1, r):
    """Låda med rundade kanter (höljet kring åtta klot)."""
    pts = []
    s = Manifold.sphere(r, 24)
    for x in (x0 + r, x1 - r):
        for y in (y0 + r, y1 - r):
            for z in (z0 + r, z1 - r):
                pts.append(s.translate([x, y, z]))
    return Manifold.batch_hull(pts)

TO_HOUSE = [2.0, -25.8, 28.2]       # luckans utskriftsläge -> husets koordinater
# Husets koordinater (mm): skålen x -40..40, y -46..0, z 0..28. Sargen x -42..-40 (vänster sida), y -48..-24.7, z 19..33.6.
# Skyddet går inte över sargen (Marcus, 2026-12-03): det är L-format och fyller resten av vänstersidan,
#  - nedre delen under sargen, från skålens framkant till strax före gångjärnsfästet,
#  - bakre delen i full höjd bakom sargens ände, som en fortsättning av sargen bredvid luckans kant.
X_BOWL, THICK = -40.0, 3.5         # skyddet ligger an mot skålen och är 3,5 mm (1,5 mm tjockare än sargen)
X_OUT = X_BOWL - THICK
Y_FRONT, Y_BACK = -46.0, -15.0     # skålens framkant, och 1 mm före gångjärnsfästet (y -14)
SARG_BOT = 19.0                    # sargens underkant
UPPER_W = 24.0                     # övre delens bredd. Lennart har bitit bort sargens bakre ände, så den kan vara 24 mm (Marcus 2026-12-03)
UPPER_FRONT = Y_BACK - UPPER_W     # y -39: övre delens framkant. Sargen ska sluta minst 0,3 mm framför (oritad modell: y -24,7)
Z_BOT, Z_TOP = 4.0, 33.6           # en bit ovanför gräset, och lika högt som sargen
CLR = 0.3                          # spel mot sargen
R = 1.2                            # rundning
HOLES = [(-37.0, 12.0), (-19.5, 20.0)]   # (y, z). Två räcker (Marcus 2026-12-03): en fram och en högre upp i den höga bakre delen, där han biter. Främre hörnet är tjockare på insidan: inte framför y -38
HOLE_D, HEAD_D = 3.4, 6.4          # M3 genom, och försänkningen för ett försänkt huvud (DIN 7991, 90°)

lower = rbox(X_OUT, X_BOWL, Y_FRONT, Y_BACK, Z_BOT, SARG_BOT - CLR, R)
back = rbox(X_OUT, X_BOWL, UPPER_FRONT, Y_BACK, Z_BOT, Z_TOP, R)
cover = lower + back
# den inre sidan mot skålen ska ligga plant an, så rundningarna där fylls ut
cover = cover + box(X_BOWL - R, X_BOWL, Y_FRONT + R, Y_BACK - R, Z_BOT + R, SARG_BOT - CLR - R) \
              + box(X_BOWL - R, X_BOWL, UPPER_FRONT + R, Y_BACK - R, Z_BOT + R, Z_TOP - R)
# hål med försänkning från utsidan
for y, z in HOLES:
    hole = Manifold.cylinder(20, HOLE_D / 2, HOLE_D / 2, 48).rotate([0, 90, 0]).translate([X_OUT - 5, y, z])
    sink_h = (HEAD_D - HOLE_D) / 2                       # 90° försänkning: höjd = radieskillnad
    sink = Manifold.cylinder(sink_h, HEAD_D / 2, HOLE_D / 2, 48).rotate([0, 90, 0]).translate([X_OUT, y, z])
    cover = cover - hole - sink - Manifold.cylinder(1, HEAD_D / 2, HEAD_D / 2, 48).rotate([0, 90, 0]).translate([X_OUT - 1, y, z])

# ---------------- kontroller ----------------
parts = json.load(open(f"{SRC}/parts_from_html.json"))
def ptri(p): return trimesh.Trimesh(np.frombuffer(base64.b64decode(p["pos"]), np.float32).reshape(-1, 3),
                                    np.frombuffer(base64.b64decode(p["idx"]), np.uint32).reshape(-1, 3), process=True)
others = {}
for p in parts:
    if p["name"].startswith(("lucka", "v1_", "v2_", "v3_")): continue
    t = ptri(p); lo, hi = t.bounds
    if hi[0] < -70 or lo[0] > 0 or hi[1] < -80 or lo[1] > 20 or hi[2] < -5 or lo[2] > 60: continue
    m = man(t)
    if m.status().name == "NoError" and not m.is_empty(): others[p["name"]] = m
sarg = man(trimesh.load(f"{V12}/08d_sarg.stl")).translate([0, 0, 19.0])     # hörnen slås ihop, som i ett skivningsprogram
assert not sarg.is_empty(), "sargen gick inte att läsa in"
sarg = sarg ^ box(-100, 100, -100, UPPER_FRONT - CLR, -100, 100)            # det som finns kvar efter Lennarts bett
lid = (man(trimesh.load(f"{V12}/08_lucka_svart_v12.stl")) + man(trimesh.load(f"{V12}/08_lucka_vit_v12.stl"))).translate(TO_HOUSE)
assert not sarg.is_empty() and not lid.is_empty(), "sargen eller luckan gick inte att läsa in"
print(f"inläst: sarg {sarg.volume():.0f} mm³, lucka {lid.volume():.0f} mm³")
hits = {n: round((cover ^ m).volume(), 3) for n, m in {**others, "sarg": sarg}.items() if (cover ^ m).volume() > 0.01}
print("skyddet krockar med:", hits or "inget")
def rot(m, th):
    c, s = math.cos(th), math.sin(th)
    return m.translate([0, 8, -32.2]).transform([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0]]).translate([0, -8, 32.2])
worst = max((rot(lid, math.radians(d)) ^ cover).volume() for d in range(0, -101, -2))
print(f"luckan 0–100°: krock med skyddet {worst:.3f} mm³")
lidv = tri(lid).vertices
print(f"springa mellan luckan och skyddet: {lidv[:, 0].min() - X_BOWL:.2f} mm")
# skruv + mutter + bricka på insidan: cylinder x -37..-31, Ø 7 (bricka 7 mm, mutter 5,5 mm över hörn 6,4)
for y, z in HOLES:
    inside = Manifold.cylinder(6, 3.5, 3.5, 32).rotate([0, 90, 0]).translate([-37.0, y, z])
    free = {n: round((inside ^ m).volume(), 2) for n, m in others.items() if (inside ^ m).volume() > 0.01}
    print(f"skruv y {y}, z {z}: på insidan krockar med {free or 'inget'}")

# ---------------- spara: utskriftsläge med utsidan nedåt ----------------
out = tri(cover.translate([-X_OUT, 0, 0]).rotate([0, -90, 0]))   # x (ut från skålen) -> z, utsidan på z 0
lo = out.bounds[0]; out.apply_translation([-lo[0], -lo[1], -lo[2]])
out.export(f"{OUT}/08e_sidoskydd.stl")
t = trimesh.load(f"{OUT}/08e_sidoskydd.stl")
print(f"sidoskydd: sluten {t.is_watertight} | bitar {len(t.split(only_watertight=False))} | volym {t.volume:.1f} mm³ | mått {np.round(t.extents, 1)}")
tri(cover).export(f"{OUT}/08e_sidoskydd_hus.stl")   # i husets koordinater, för förhandsgranskningen
