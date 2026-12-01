"""Luckan utan grepp (version 10 av luckan, 2026-12-01).

Lennart bände upp luckan genom att haka klorna under den vita listen, som sticker ut 1,6 mm framför
skålen längs framkanten och sidorna. Skriptet gör en ny lucka ur version 9:s STL-filer:

- gångjärnet, tapphålet och servokopplingen behålls exakt som de är;
- den vita listen fram och på sidorna tas bort;
- plattan ersätts med en slät platta som slutar 0,3 mm innanför skålens kant, med 45° avfasning
  framtill och på vänster sida och rundade främre hörn, så att klorna glider av.

Den nya luckan är kontrollerad mot husets övriga delar när den öppnas (0–100°): den krockar inte med
något som originalet inte också nuddade. Se docs/beslut/beslutslogg.md, 2026-12-01.

Användning (STL-filerna tas fram med tools/extract_from_html.py ur förhandsgranskningen, version 9):
  python3 tools/lucka_utan_grepp.py stl/ ut/
Skriver ut/08_lucka_svart_v10.stl och ut/08_lucka_vit_v10.stl. Kräver trimesh och manifold3d.
"""
import sys, math, numpy as np, trimesh
from manifold3d import Manifold, Mesh
SRC, OUT = sys.argv[1], sys.argv[2]
def man(t): return Manifold(Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
def tri(m):
    me = m.to_mesh(); return trimesh.Trimesh(np.array(me.vert_properties)[:, :3], np.array(me.tri_verts), process=True)
def box(x0, x1, y0, y1, z0, z1): return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
B = man(trimesh.load(f"{SRC}/08_lucka_svart.stl")); W = man(trimesh.load(f"{SRC}/08_lucka_vit.stl"))

# Var servokopplingen börjar (vita delen till höger, ovanför plattan)
cw = tri(W ^ box(31.0, 40, -20.0, 30, 5.4, 20)); Y_COUPLING = float(cw.bounds[0][1])   # ovanför listen (5,2 mm hög) och bakom framkanten

# ---- mått ----
Y_FRONT = -19.9      # nederkant fram: 0,3 mm innanför skålens framsida (originalet: -20.2, listen -21.8)
X_LEFT = -41.8       # nederkant vänster: 0,3 mm innanför (originalet: -42.1, listen -43.6)
X_RIGHT = 36.1       # höger kant som originalet (skålen går till 38)
Y_BACK = 13.0        # plattan möter gångjärnsdelen här, där originalet är plant 3,0 mm
H_FRONT, H_BACK, LAND = 4.2, 3.0, 1.0   # tjocklek fram och bak, rak kant innan avfasningen
R = 3.0              # rundade främre hörn (sett ovanifrån)
def h(y): return H_FRONT + (H_BACK - H_FRONT) * (y - Y_FRONT) / (Y_BACK - Y_FRONT)

def corner_pts(cx, cy, r, a0, a1, z, n=10):
    return [(cx + r * math.cos(a), cy + r * math.sin(a), z) for a in np.linspace(a0, a1, n)]
pts = []
for z in (0.0, LAND):           # nedre delen: hela fotavtrycket, rak kant upp till LAND
    pts += corner_pts(X_LEFT + R, Y_FRONT + R, R, math.pi, 1.5 * math.pi, z)
    pts += corner_pts(X_RIGHT - R, Y_FRONT + R, R, 1.5 * math.pi, 2 * math.pi, z)
    pts += [(X_LEFT, Y_BACK, z), (X_RIGHT, Y_BACK, z)]
# ovansidan: framkant och vänsterkant avfasade 45° (indrag = höjd − LAND), högerkant rak
inset_f = H_FRONT - LAND
yt = Y_FRONT + inset_f
pts += corner_pts(X_LEFT + inset_f + R, yt + R, R, math.pi, 1.5 * math.pi, h(yt))
pts += corner_pts(X_RIGHT - R, yt + R, R, 1.5 * math.pi, 2 * math.pi, h(yt))
pts += [(X_LEFT + (H_BACK - LAND), Y_BACK, H_BACK), (X_RIGHT, Y_BACK, H_BACK)]
plate = Manifold.hull_points(np.array(pts, np.float32))
plate = plate - box(-60, -35.6, 9.45, 40, -1, 20)          # urtaget till vänster baktill, som originalet
plate = plate - box(31.9, 60, Y_COUPLING - 0.25, 40, -1, 20) # under servokopplingen: originalet får stå

keep = B ^ (box(-60, 60, Y_BACK - 0.5, 60, -1, 30) + box(31.9, 60, Y_COUPLING - 0.25, 60, -1, 30))
newB = keep + plate
newW = W - box(-60, 60, -60, -20.15, -1, 30) - box(-60, -42.05, -60, 60, -1, 30) - box(36.05, 60, -60, Y_COUPLING - 0.05, -1, 30)

tb, tw = tri(newB), tri(newW)
tb.export(f"{OUT}/08_lucka_svart_v10.stl"); tw.export(f"{OUT}/08_lucka_vit_v10.stl")
ob, ow = trimesh.load(f"{SRC}/08_lucka_svart.stl"), trimesh.load(f"{SRC}/08_lucka_vit.stl")
print(f"servokopplingen börjar vid y = {Y_COUPLING:.2f}")
for n, t, o in (("svart", tb, ob), ("vit", tw, ow)):
    print(f"{n:6} slutna {t.is_watertight} | volym {t.volume:7.1f} (förut {o.volume:7.1f}) | min {np.round(t.bounds[0], 2)} max {np.round(t.bounds[1], 2)}")
print("överlapp svart/vit:", round((newB ^ newW).volume(), 2), "mm³ (förut", round((B ^ W).volume(), 2), ")")
extra = tri((newB + newW) - (B + W))
print("delar som sticker utanför originalet:", round(extra.volume, 2), "mm³, inom", np.round(extra.bounds, 2).tolist() if extra.volume > 0 else "-")
