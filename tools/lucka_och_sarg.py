"""Luckan med rundad framkant och sargen runt skålen (2026-12-01, version 12).

Lennart bände upp luckan genom att haka klorna under en list längst fram. Det här gör två delar ur
version 9:s STL-filer (tas fram med tools/extract_from_html.py ur förhandsgranskningen):

- 08_lucka_svart_v12.stl, 08_lucka_vit_v12.stl: luckan. Gångjärn, tapphål och servokoppling exakt som
  förut. Plattan har Marcus rundade profil: en rundad nos på 1 mm längst fram, en mjuk kurva upp till
  3,9 mm ungefär 10 mm bakåt, och sedan rakt ner mot gångjärnet. Ingen list, inga trappsteg. Kortsidorna
  är rundade uppåt (R 2 mm), och urtaget vid gångjärnsfästet har rundat hörn och rundad överkant.
- 08d_sarg.stl: ett U-format band som limmas på skålens utsida, fram och på sidorna, ovanför bokstäverna.
  Det går 1,5 mm högre än luckans högsta punkt, med rundad topp, så att luckan ligger nedsänkt bakom en
  vägg. En klo som går ner i springan (0,7 mm) tar stopp mot skålens kant och kommer aldrig under
  luckan. Små slitsar i höjd med skålens kant släpper ut regnvatten.

Delarna kontrolleras mot husets övriga delar (parts_from_html.json): sargen får inte krocka med något,
och luckan vrids 0–100° utan att krocka med sargen eller med något som originalet inte också nuddade.

Användning:
  python3 tools/lucka_och_sarg.py <mapp med stl/ och parts_from_html.json> <utmapp>
Kräver trimesh och manifold3d.
"""
import base64, json, math, sys
import numpy as np, trimesh
from manifold3d import CrossSection, Manifold, Mesh

SRC, OUT = sys.argv[1], sys.argv[2]
def man(t): return Manifold(Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
def tri(m):
    # Utan process: manifold3d ger redan ett slutet nät, och trimesh sammanslagning av närliggande hörn kan förstöra det.
    me = m.to_mesh(); return trimesh.Trimesh(np.array(me.vert_properties)[:, :3], np.array(me.tri_verts), process=False)
def box(x0, x1, y0, y1, z0, z1): return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
TO_HOUSE = [2.0, -25.8, 28.2]          # luckans utskriftsläge -> husets koordinater

# ================= luckan (i luckans utskriftsläge, mm) =================
B = man(trimesh.load(f"{SRC}/stl/08_lucka_svart.stl")); W = man(trimesh.load(f"{SRC}/stl/08_lucka_vit.stl"))
Y_COUPLING = float(tri(W ^ box(31.0, 40, -20.0, 30, 5.4, 20)).bounds[0][1])   # där servokopplingen börjar

GAP = 0.7                      # springan mellan luckan och sargen
Y_FRONT = -20.2 + GAP          # skålens framsida är -20,2 i luckans utskriftsläge
X_LEFT = -42.0 + GAP           # skålens vänstra sida
X_RIGHT = 38.0 - GAP           # skålens högra sida
Y_BACK, H_BACK = 13.0, 3.0     # här möter plattan gångjärnsdelen, där originalet är plant 3,0 mm
NOSE_R, Y_PEAK, H_PEAK = 0.5, -9.0, 3.9

def profile():
    """Luckans profil sedd från sidan (y framåt negativt, z uppåt): rundad nos, kurva upp, rakt bak."""
    cy = Y_FRONT + NOSE_R
    pts = [(Y_BACK, 0.0), (Y_BACK, H_BACK), (Y_PEAK, H_PEAK)]
    a, b = Y_PEAK - cy, H_PEAK - 2 * NOSE_R
    for t in np.linspace(0, math.pi / 2, 24)[1:]:           # kvartsellips från toppen ner till nosen
        pts.append((Y_PEAK - a * math.sin(t), 2 * NOSE_R + b * math.cos(t)))
    for t in np.linspace(math.pi / 2, 3 * math.pi / 2, 16)[1:]:   # nosen: halvcirkel framåt
        pts.append((cy + NOSE_R * math.cos(t), NOSE_R + NOSE_R * math.sin(t)))
    return pts

# Kortsidorna rundas uppåt med radien END_R: plattan byggs som höljet kring profilskivor, där skivorna närmast
# ändarna är lägre, så att ovansidan böjer ner mot kanten som en kvartscirkel (vid toppen exakt, mot nosen mjukare).
END_R = 2.0
prof_pts = np.array(profile())
def slice_at(x, drop):
    z = prof_pts[:, 1] * (1 - drop / H_PEAK)
    return np.column_stack([np.full(len(prof_pts), x), prof_pts[:, 0], z])
slices = []
for th in np.linspace(0, math.pi / 2, 10):
    d, drop = END_R * (1 - math.cos(th)), END_R * (1 - math.sin(th))
    slices += [slice_at(X_LEFT + d, drop), slice_at(X_RIGHT - d, drop)]
plate = Manifold.hull_points(np.vstack(slices).astype(np.float32))
R = 3.0                        # rundade hörn sett ovanifrån
Y_NOTCH, X_NOTCH = 9.45, -35.6 # urtaget till vänster baktill, som originalet (plats för gångjärnsfästet)
foot2d = (CrossSection.square([X_RIGHT - X_LEFT, Y_BACK + 5 - Y_FRONT - R]).translate([X_LEFT, Y_FRONT + R])
          + CrossSection.square([X_RIGHT - X_LEFT - 2 * R, R + 1]).translate([X_LEFT + R, Y_FRONT])
          + CrossSection.circle(R, 48).translate([X_LEFT + R, Y_FRONT + R])
          + CrossSection.circle(R, 48).translate([X_RIGHT - R, Y_FRONT + R]))
foot2d = foot2d - CrossSection.square([X_NOTCH + 30, 40]).translate([-30, Y_NOTCH])
# även urtagets yttre hörn rundas, R mm sett ovanifrån
foot2d = (foot2d - CrossSection.square([R + 1, R]).translate([X_LEFT - 1, Y_NOTCH - R])
          + CrossSection.circle(R, 48).translate([X_LEFT + R, Y_NOTCH - R]))
plate = plate ^ foot2d.extrude(20).translate([0, 0, -5])
# Urtagets framsida (mot gångjärnsfästet) får också en rundad överkant, radien NOTCH_R.
NOTCH_R = 1.5
h_notch = H_BACK + (H_PEAK - H_BACK) * (Y_BACK - Y_NOTCH) / (Y_BACK - Y_PEAK)   # plattans höjd vid urtaget
yz = (CrossSection.square([Y_NOTCH - NOTCH_R + 40, 30]).translate([-40, -5])
      + CrossSection.square([NOTCH_R + 0.01, h_notch - NOTCH_R + 5]).translate([Y_NOTCH - NOTCH_R, -5])
      + CrossSection.circle(NOTCH_R, 32).translate([Y_NOTCH - NOTCH_R, h_notch - NOTCH_R]))
round_notch = yz.extrude(X_NOTCH - (X_LEFT - 1)).transform([[0, 0, 1, X_LEFT - 1], [1, 0, 0, 0], [0, 1, 0, 0]])
plate = (plate ^ (round_notch + box(X_NOTCH, 60, -60, 60, -10, 30)))
plate = plate - box(31.9, 60, Y_COUPLING - 0.25, 40, -1, 20)      # under servokopplingen står originalet kvar
keep = B ^ (box(-60, 60, Y_BACK - 0.5, 60, -1, 30) + box(31.9, 60, Y_COUPLING - 0.25, 60, -1, 30))
lidB = keep + plate
lidW = W - box(-60, 60, -60, -20.15, -1, 30) - box(-60, -42.05, -60, 60, -1, 30) - box(36.05, 60, -60, Y_COUPLING - 0.05, -1, 30)

# ================= sargen (i husets koordinater) =================
T = 2.0                        # väggtjocklek
Z0 = 19.0                      # nederkant: ovanför bokstäverna (16,2), limyta 9 mm mot skålen
LID_BOTTOM = 28.2
ZTOP = LID_BOTTOM + H_PEAK + 1.5
Y_END = -24.7                  # sidorna slutar före skålens vita delar baktill (-24,2)
# Profilen: en vägg T mm tjock med halvrund topp, i (u, z) där u är avståndet ut från skålens yta. Den dras ut
# rakt längs framsidan och sidorna och vrids runt de två främre hörnen, så att alla bitar möts med samma yta.
zc = ZTOP - T / 2
prof2d = CrossSection.square([T, zc - Z0]).translate([0, Z0]) + CrossSection.circle(T / 2, 48).translate([T / 2, zc])
def straight(length):              # profilen utdragen längs +x: (u, z, x) -> lägg u längs -y
    return prof2d.extrude(length)  # X=u, Y=z, Z=längd
front = prof2d.extrude(80).transform([[0, 0, 1, -40], [-1, 0, 0, -46], [0, 1, 0, 0]])          # u -> -y, längd -> +x
left = prof2d.extrude(Y_END + 46).transform([[-1, 0, 0, -40], [0, 0, 1, -46], [0, 1, 0, 0]])   # u -> -x, längd -> +y
right = prof2d.extrude(Y_END + 46).transform([[1, 0, 0, 40], [0, 0, 1, -46], [0, 1, 0, 0]])    # u -> +x, längd -> +y
corner = prof2d.revolve(64, 90)                                                                  # 0..90° från +x mot +y
sarg = (front + left + right + corner.rotate([0, 0, 180]).translate([-40, -46, 0])
        + corner.rotate([0, 0, 270]).translate([40, -46, 0]))
# dräneringsslitsar i höjd med skålens kant (28,0)
for x in (-30.0, 0.0, 30.0):
    sarg -= box(x - 0.8, x + 0.8, -46 - T - 1, -45.9, 27.9, 29.6)
for x in (-41.0, 41.0):
    sarg -= box(x - 1.5, x + 1.5, -42.8, -41.2, 27.9, 29.6)

# ================= kontroller =================
parts = json.load(open(f"{SRC}/parts_from_html.json"))
def ptri(p): return trimesh.Trimesh(np.frombuffer(base64.b64decode(p["pos"]), np.float32).reshape(-1, 3),
                                    np.frombuffer(base64.b64decode(p["idx"]), np.uint32).reshape(-1, 3), process=True)
others = {}
for p in parts:
    if p["name"].startswith(("lucka", "v1_", "v2_", "v3_")): continue
    t = ptri(p); lo, hi = t.bounds
    if hi[0] < -70 or lo[0] > 100 or hi[1] < -80 or lo[1] > 30 or hi[2] < 10 or lo[2] > 110: continue
    m = man(t)
    if m.status().name == "NoError" and not m.is_empty(): others[p["name"]] = m
hits = {n: round((sarg ^ m).volume(), 3) for n, m in others.items() if (sarg ^ m).volume() > 0.01}
print("sargen krockar med:", hits or "inget")
old = man(trimesh.load(f"{SRC}/stl/08_lucka_svart.stl")).translate(TO_HOUSE) + W.translate(TO_HOUSE)
new = lidB.translate(TO_HOUSE) + lidW.translate(TO_HOUSE)
def rot(m, th):
    c, s = math.cos(th), math.sin(th)
    return m.translate([0, 8, -32.2]).transform([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0]]).translate([0, -8, 32.2])
worst, sarg_hit = 0.0, 0.0
for deg in range(0, -101, -2):
    th = math.radians(deg); ro, rn = rot(old, th), rot(new, th)
    sarg_hit = max(sarg_hit, (rn ^ sarg).volume())
    for n, m in others.items():
        worst = max(worst, (rn ^ m).volume() - (ro ^ m).volume())
print(f"luckan 0–100°: krock med sargen {sarg_hit:.3f} mm³, mer krock än originalet {worst:.3f} mm³")
# springan i stängt läge och höjd över nöten
lid_house = tri(new); sh = tri(sarg)
print(f"springa fram: {lid_house.bounds[0][1] - (-46):.2f} mm, vänster: {lid_house.bounds[0][0] - (-40):.2f} mm, "
      f"sargen över luckans högsta punkt: {ZTOP - (LID_BOTTOM + H_PEAK):.2f} mm")

# ================= spara =================
tb, tw = tri(lidB), tri(lidW)
# Förenkla bort hörn som ligger nästan på samma ställe (från stavarna i toppen), annars slår skivningsprogrammet
# ihop dem och nätet går sönder. Sargen skrivs ut stående, som den sitter.
ts = tri(sarg.simplify(0.01).translate([0, 0, -Z0]))
tb.export(f"{OUT}/08_lucka_svart_v12.stl"); tw.export(f"{OUT}/08_lucka_vit_v12.stl"); ts.export(f"{OUT}/08d_sarg.stl")
for n, f in (("lucka svart", "08_lucka_svart_v12"), ("lucka vit", "08_lucka_vit_v12"), ("sarg", "08d_sarg")):
    t = trimesh.load(f"{OUT}/{f}.stl")        # läs in igen som ett skivningsprogram gör (hörn slås ihop)
    print(f"{n:12} sluten efter omläsning {t.is_watertight} | bitar {len(t.split(only_watertight=False))} | "
          f"volym {t.volume:7.1f} mm³ | mått {np.round(t.extents, 1)}")
