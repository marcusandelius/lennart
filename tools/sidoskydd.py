"""Sidoskydd för skålens vänstersida (2026-12-03).

Lennart bet av sargens bakre ände på vänster sida och kom åt luckans kant där sargen slutar. Det här
skyddet skruvas utanpå skålens vänstervägg med tre M3-skruvar och muttrar på insidan. Det går
från sargens framkant bak till strax före gångjärnsfästet, och lika högt som sargen:

- Där sargen sitter har skyddet ett urtag på insidan, så att det går utanpå sargen.
- Bakom sargen går skyddet ända in till skålen och fortsätter som vägg bredvid luckans kant,
  med samma springa som sargen (0,7 mm). Luckan rörs aldrig.
- Försänkta hål för M3, så att inget skruvhuvud sticker ut. Skyddet används som borrmall för hålen i skålen.
- Slits för regnvattnet mitt för sargens slits på vänster sida.
- Rundade kanter överallt.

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
X_OUT, X_BOWL, X_SARG = -45.0, -40.0, -42.0
Y_FRONT, Y_BACK = -48.5, -15.0     # framför sargens framsida, och 1 mm före gångjärnsfästet (y -14)
Z_BOT, Z_TOP = 4.0, 33.6           # en bit ovanför gräset, och lika högt som sargen
CLR = 0.25                         # spel mot sargen
HOLES = [(-37.0, 13.0), (-28.0, 13.0), (-19.5, 13.0)]   # (y, z) för skruvarna. Främre hörnet är tjockare på insidan: inte framför y -38
HOLE_D, HEAD_D = 3.4, 6.4          # M3 genom, och försänkningen för ett försänkt huvud (DIN 7991, 90°)

cover = rbox(X_OUT, X_BOWL, Y_FRONT, Y_BACK, Z_BOT, Z_TOP, 1.5)
# den inre kanten mot skålen ska vara skarp (den ligger an), så de inre rundningarna fylls ut
cover = cover + box(X_BOWL - 1.5, X_BOWL, Y_FRONT + 1.5, Y_BACK - 1.5, Z_BOT + 1.5, Z_TOP - 1.5)
# urtag för sargen (öppet uppåt och framåt)
cover = cover - box(X_SARG - CLR, X_BOWL + 0.5, Y_FRONT - 1, -24.7 + CLR, 19.0 - CLR, Z_TOP + 1)
# slits för regnvattnet mitt för sargens slits (x -41, y -42.8..-41.2, z 27.9..29.6)
cover = cover - box(X_OUT - 1, X_SARG, -42.8, -41.2, 27.9, 29.6)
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
