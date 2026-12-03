"""Ny skål med inbyggd sarg runt hela luckan (2026-12-03).

Lennart får fortfarande tag i luckan längs långsidan och längs skålens sida. Den limmade sargen
(tools/lucka_och_sarg.py) står bara 1,5–2,1 mm över luckans kant, med rund topp, och har
dräneringsslitsar precis i höjd med luckans nos. Den här skålen skrivs ut med en hög vägg som en del av
skålen, så att luckan ligger nedsänkt:

- Väggen går fram och på båda sidorna. Vänster sida går ända bak till husets framsida och höger sida
  ända fram till brevlådan, så det finns ingen fri ände att bita i. Ytterkanterna är rundade.
- Toppen står Z_TOP över marken, cirka 7 mm över luckans kant (i dag 1,5–2,1 mm).
- Fram följer väggens insida luckans bana när den öppnas, med SPEL mm spel. Springan blir smalare än i
  dag, men ingenting hänger in över luckan: luckans framkant rör sig nästan rakt upp, så en läpp över
  kanten skulle luckan slå i.
- På vänster sida flyttas insidan in, så att springan blir lika smal där. Höger sida har redan 0,4 mm.
- Inga slitsar. Regnvatten rinner ut genom lodräta hål från springans botten rakt ner genom väggen, och
  vidare i en ränna i undersidan ut till väggens utsida. Hålen ligger framför luckans kant, så en klo i
  hålet når aldrig under luckan.
- Väggarna går rakt ner till marken, så att sargen är en del av lådan och inte buktar ut (Marcus). Sidorna
  är 3 mm och framsidan 5 mm tjockare än i dag, så lådan går 5 mm längre ut från huset utan att luckan
  ändras. Bokstävernas fickor flyttas ut till den nya framsidan, och texten görs 15 % större och flyttas upp 3 mm (Marcus):
  07c_lennart_bokstaver_stora.stl.
- Hålet vid gångjärnet, där luckans urtag för distansringen gick rakt ner till botten, täcks med ett lock
  upptill med sned undersida (Marcus).

Luckan (version 12), brevlådan (vit) och låset (svart) är oförändrade. Brevlådan skrivs ut tillsammans
med skålen som förut. Den limmade sargen och sidoskyddet behövs inte med den här skålen.

Kontroller: skålen krockar inte med husets delar, inte med brevlådan och inte med luckan när den öppnas
0–100°. Skriptet skriver ut hur högt väggen står över luckan och hur breda springorna är.

Användning:
  python3 tools/skal_med_sarg.py <mapp med stl/ och parts_from_html.json> <mapp med version 12-filerna> <utmapp>
Kräver trimesh och manifold3d.
"""
import base64, json, math, shutil, sys
import numpy as np, trimesh
from manifold3d import Manifold, Mesh, OpType

SRC, V12, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
def man(t): return Manifold(Mesh(vert_properties=np.asarray(t.vertices, np.float32), tri_verts=np.asarray(t.faces, np.uint32)))
def tri(m):
    me = m.to_mesh(); return trimesh.Trimesh(np.array(me.vert_properties)[:, :3], np.array(me.tri_verts), process=False)
def box(x0, x1, y0, y1, z0, z1): return Manifold.cube([x1 - x0, y1 - y0, z1 - z0]).translate([x0, y0, z0])
def rbox(x0, x1, y0, y1, z0, z1, r):
    """Låda med rundade kanter (höljet kring åtta klot)."""
    s = Manifold.sphere(r, 24)
    return Manifold.batch_hull([s.translate([x, y, z]) for x in (x0 + r, x1 - r) for y in (y0 + r, y1 - r) for z in (z0 + r, z1 - r)])
parts = {p["name"]: p for p in json.load(open(f"{SRC}/parts_from_html.json"))}
def ptri(n):
    p = parts[n]
    return trimesh.Trimesh(np.frombuffer(base64.b64decode(p["pos"]), np.float32).reshape(-1, 3),
                           np.frombuffer(base64.b64decode(p["idx"]), np.uint32).reshape(-1, 3), process=True)

TO_PRINT = [-12.4, 23.6, 0.0]      # husets koordinater -> utskriftsläge för 07_farstukvist_* (kontrolleras nedan)
TO_HOUSE_LID = [2.0, -25.8, 28.2]  # luckans utskriftsläge -> husets koordinater
H = (-8.0, 32.2)                   # gångjärnets axel (y, z), längs x
# Husets koordinater (mm): skålen x -40..40, y -46..0, z 0..28. Luckan v12: x -39,3..39,6, framkant y -45,3.
# Vänster gångjärnsfäste (vitt): x -40..-37, y -14..-2,6, z 28..37. Huset börjar vid y -10,5. Brevlådan (vit) börjar vid y -24,2.
Z_TOP = 39.0          # väggens topp (luckans kant är 31,5 fram och högst 32,1 vid sidorna)
T = 3.0               # sidoväggarnas tjocklek utanför skålen
T_FRONT = 5.0         # framväggens tjocklek: lådan går 5 mm längre ut från huset, med samma lucka (Marcus 2026-12-03)
R = 1.4               # rundning av ytterkanterna
TOPP_LUTNING = 18.0   # grader: väggens topp lutar nedåt utåt från springan, så att en tass glider bort från luckan (Marcus)
SPEL = 0.4            # spel mot luckans bana fram och mot luckans vänstra kant
Z_RIM = 28.0          # skålens kant, springans botten
X_L, X_R, Y_F = -40.0, 40.0, -46.0      # skålens utsidor
X_LID_L = -39.3                          # luckans vänstra kant
Y_LEFT_END = -11.0    # vänster vägg slutar 0,5 mm framför huset
Y_HINGE = -14.5       # bakom hit står gångjärnsfästet, där går insidan inte in
Y_RIGHT_END = -24.2   # höger vägg möter brevlådan
BOKSTAV_SKALA = 1.15  # LENNART-texten 15 % större än i dag (Marcus): 67,2 × 9,7 mm i stället för 58,4 × 8,4
BOKSTAV_MITT_Z = 15.0 # textens mitt i höjdled, 3 mm högre än i dag (Marcus)
BOKSTAV_SPEL = 0.2    # spel runt bokstävernas tappar i hålen
BOKSTAV_DJUP = 1.5    # hålens djup. Tapparna är 1,2 mm, bokstäverna sticker ut 0,8 mm, som i dag.

# ---------------- väggen ----------------
# Väggarna går rakt ner till marken, så att sargen blir en del av lådan och inte en kant som buktar ut.
# Bottenkanterna är skarpa (lådan står på gräset), de lodräta hörnen och toppen är rundade.
def wall_box(x0, x1, y0, y1):
    return rbox(x0, x1, y0, y1, -2 * R, Z_TOP, R) ^ box(-200, 200, -200, 200, 0, 200)
front = wall_box(X_L - T, X_R + T, Y_F - T_FRONT, Y_F + 1.0)
left = wall_box(X_L - T, X_L + 1.0, Y_F - T_FRONT, Y_LEFT_END)
right = wall_box(X_R - 1.0, X_R + T, Y_F - T_FRONT, Y_RIGHT_END + 2.0)
wall = front + left + right
# insidan: fram följer den luckans bana (cylinder runt gångjärnet), till vänster står den SPEL från luckans kant
lid_parts = []
for n in ("08_lucka_svart_v12", "08_lucka_vit_v12"):
    t = trimesh.load(f"{V12}/{n}.stl"); t.apply_translation(TO_HOUSE_LID); lid_parts.append(t)
v = np.vstack([t.vertices for t in lid_parts])
r_lid = float(np.hypot(v[:, 1] - H[0], v[:, 2] - H[1]).max())        # luckans yttersta punkt från axeln
x_in_l = X_LID_L - SPEL
sweep = Manifold.cylinder(X_R - x_in_l, r_lid + SPEL, r_lid + SPEL, 256).rotate([0, 90, 0]).translate([x_in_l, H[0], H[1]])
wall = wall - (sweep ^ box(-100, 100, -100, 100, Z_RIM, 100))
wall = wall - box(x_in_l, X_R, Y_F + 0.5, 10, Z_RIM, 100)             # allt innanför springan
wall = wall - box(x_in_l, X_R, Y_F, 10, -10, Z_RIM)                    # under kanten: skålen själv
wall = wall - box(X_L, X_R, Y_HINGE, 10, -10, 100)                     # bakom fästet: insidan vid skålens sida
wall = wall - box(X_R, X_R + 10, Y_RIGHT_END, 10, -10, 100)            # brevlådan

bowl_old = man(ptri("skal"))
white = man(ptri("skal_vit")); black = man(ptri("brevlada_las"))
# Bokstäverna förstoras i bredd och höjd (inte i tjocklek) och limmas i fickor på den nya framsidan.
def stora_bokstaver(t):
    t = t.copy(); v = t.vertices.copy()
    v[:, 0] *= BOKSTAV_SKALA; v[:, 2] = BOKSTAV_MITT_Z + (v[:, 2] - 12.0) * BOKSTAV_SKALA   # i dag är mitten z 12,0
    v[:, 1] -= T_FRONT; t.vertices = v; return t
letters = man(stora_bokstaver(ptri("bokstaver")))
y_face = Y_F - T_FRONT
lb = letters.bounding_box()
# Bokstäverna är 0,8 mm tjocka framför framsidan och har tappar baktill som går 1,2 mm in i hål (som i dag).
# Hålen = tapparna, förskjutna BOKSTAV_SPEL åt alla håll i framsidans plan, BOKSTAV_DJUP djupa.
tappar = letters ^ box(-100, 100, y_face - 0.01, y_face + 10, -10, 60)
tappar = tappar + tappar.translate([0, (y_face + BOKSTAV_DJUP) - lb[4], 0])
pockets = Manifold.batch_boolean([tappar.translate([dx, 0, dz]) for dx, dz in [(0, 0)] +
                                  [(BOKSTAV_SPEL * np.cos(a), BOKSTAV_SPEL * np.sin(a)) for a in np.arange(8) * np.pi / 4]], OpType.Add)
# Den gamla skålens utsida har panelspår och bokstavsfickor. Under den nya väggen skulle de bli slutna hålrum,
# så de fylls igen, och spåren görs i stället på lådans nya utsida (samma mått: 0,9 mm breda, 0,6 mm djupa,
# var 10:e mm, med en slät list nertill och upptill).
fill = box(-39.9, 39.9, Y_F, Y_F + 1.7, 0.5, Z_RIM - 0.5) + box(X_L, X_L + 0.8, Y_F, Y_LEFT_END, 0.5, Z_RIM - 0.5) \
     + box(X_R - 0.8, X_R, Y_F, Y_RIGHT_END, 0.5, Z_RIM - 0.5)
G_W, G_D, G_Z0, G_TOPBAND = 0.9, 0.6, 3.25, 5.25          # spårens bredd, djup, början och listen upptill (som i dag)
g_z1 = Z_TOP - G_TOPBAND
grooves = [box(x - G_W / 2, x + G_W / 2, Y_F - T_FRONT - 1, Y_F - T_FRONT + G_D, G_Z0, g_z1) for x in (-35, -25, -15, -5, 5, 15, 25, 35)] \
        + [box(X_L - T - 1, X_L - T + G_D, y - G_W / 2, y + G_W / 2, G_Z0, g_z1) for y in (-41, -31, -21)] \
        + [box(X_R + T - G_D, X_R + T + 1, y - G_W / 2, y + G_W / 2, G_Z0, g_z1) for y in (-41, -31)]
red = (bowl_old + wall + fill) - white - black - pockets
for g in grooves: red = red - g
# Hörnet vid gångjärnet: luckan har ett urtag för distansringen (x -37..-33,6), och framför och bakom ringen
# gick det ett hål rakt ner till skålens botten (Marcus). Det täcks från skålen upp till luckans ovansida,
# med SPEL mot luckan i alla lägen 0–100°, mot ringen och mot det vita fästet.
Z_HORN = 31.3
lid_m = man(lid_parts[0]) + man(lid_parts[1])
sweep_lid = Manifold.batch_boolean([lid_m.translate([0, -H[0], -H[1]]).rotate([-a, 0, 0]).translate([0, H[0], H[1]])
                                    for a in range(0, 101, 1)], OpType.Add)
grow = Manifold.batch_boolean([sweep_lid.translate(d) for d in
                               ([SPEL, 0, 0], [-SPEL, 0, 0], [0, SPEL, 0], [0, -SPEL, 0], [0, 0, SPEL], [0, 0, -SPEL])] + [sweep_lid], OpType.Add)
horn = box(X_L, -30.5, -19.0, -2.5, 3.0, Z_HORN) - grow - white \
     - Manifold.cylinder(6.0, 3.4 + SPEL, 3.4 + SPEL, 64).rotate([0, 90, 0]).translate([-39.5, H[0], H[1]]) \
     - man(ptri("distansring")) - man(ptri("kropp")) - man(ptri("kropp_vit"))
# bara ett lock upptill, inte en pelare ner till botten (Marcus): undersidan lutar 45° från skålens vägg
# (x -37, z 25) upp till (x -33, z 29), så att den skrivs ut utan stöd och skålen inte blir mindre
horn = horn.trim_by_plane([-1 / 2 ** 0.5, 0, 1 / 2 ** 0.5], 62.0 / 2 ** 0.5)
red = red + horn
red = max(red.decompose(), key=lambda m: m.volume())   # små lösa bitar mellan luckans banor tas bort
# gräsmattans strån under de nya väggarna (som mest 0,7 mm) får små urtag i undersidan, så att lådan står plant
red = red - man(ptri("grasmatta"))
# Toppen lutar utåt: innerkanten mot springan står kvar på Z_TOP, ytterkanten blir lägre. Tre plan (fram,
# vänster, höger) som möts som ett valmat tak i hörnen. Inget i skålen är högre än Z_TOP, så planen tar bara väggen.
k = math.tan(math.radians(TOPP_LUTNING))
# plan: z + k * (avstånd utåt från innerkanten) <= Z_TOP, skrivet som n · p >= d (det trim_by_plane behåller)
for n_, d in (((0, k, -1), k * -45.5 - Z_TOP),      # framsidan, innerkant y -45,5
              ((k, 0, -1), k * -39.7 - Z_TOP),      # vänster, innerkant x -39,7
              ((-k, 0, -1), -k * 40.0 - Z_TOP)):    # höger, innerkant x 40,0
    ln = float(np.linalg.norm(n_)); red = red.trim_by_plane([c / ln for c in n_], d / ln)
# dränering: lodräta hål, Ø 1,6, från springans botten rakt ner genom väggen till undersidan, och en ränna
# i undersidan ut till väggens utsida. Hålen ligger framför luckans kant, så en klo i hålet når aldrig under luckan.
DRAIN_R = 0.8
drains = [(x, Y_F - 0.15, "fram") for x in (-30.0, -10.0, 10.0, 30.0)] + [(X_L - 0.2, y, "vänster") for y in (-40.0, -28.0)] \
       + [(X_R + 0.45, y, "höger") for y in (-40.0, -30.0)]
for x, y, side in drains:
    red = red - Manifold.cylinder(Z_RIM + 1 + 1, DRAIN_R, DRAIN_R, 24).translate([x, y, -1])
    if side == "fram": red = red - box(x - 0.8, x + 0.8, Y_F - T_FRONT - 1, y, -1, 1.0)
    elif side == "vänster": red = red - box(X_L - T - 1, x, y - 0.8, y + 0.8, -1, 1.0)
    else: red = red - box(x, X_R + T + 1, y - 0.8, y + 0.8, -1, 1.0)

# ---------------- utskriftsfiler ----------------
red_t = tri(red)
red_t.export(f"{OUT}/07_skal_med_sarg_hus.stl")
p = red_t.copy(); p.apply_translation(TO_PRINT); p.export(f"{OUT}/07_farstukvist_rod_sarg.stl")
for n in ("07_farstukvist_vit", "07_farstukvist_svart"):
    shutil.copy(f"{SRC}/stl/{n}.stl", f"{OUT}/{n}.stl")
# bokstäverna i utskriftsläge: utskriftens x och y är husets x och z, med textens mitt i origo
bp = trimesh.load(f"{SRC}/stl/07c_lennart_bokstaver.stl"); bp.vertices[:, :2] *= BOKSTAV_SKALA
bp.export(f"{OUT}/07c_lennart_bokstaver_stora.stl")
print(f"bokstäverna: {np.round(bp.extents, 1).tolist()} mm (i dag {np.round(trimesh.load(f'{SRC}/stl/07c_lennart_bokstaver.stl').extents, 1).tolist()})")
# utskriftsläget ska stämma med originalets: röd originalskål flyttad ska ligga på 07_farstukvist_rod.stl
orig = trimesh.load(f"{SRC}/stl/07_farstukvist_rod.stl")
moved = ptri("skal"); moved.apply_translation(TO_PRINT)
assert np.allclose(orig.bounds, moved.bounds, atol=0.05), "utskriftsläget stämmer inte"

# ---------------- kontroller ----------------
print(f"röd skål: {len(red_t.split(only_watertight=False))} sammanhängande kropp(ar), inga hålrum om 1"); fel = 0 if len(red_t.split(only_watertight=False)) == 1 else 1
print(f"röd skål: tät {red_t.is_watertight}, volym {red.volume() / 1000:.1f} cm³ (förut {bowl_old.volume() / 1000:.1f}), "
      f"mått {np.round(red_t.bounds, 1).tolist()}")
for n in parts:
    if n.startswith("lucka") or n in ("skal",): continue
    t = ptri(n)
    if n == "bokstaver": t = stora_bokstaver(t)                           # de större bokstäverna i de nya fickorna
    lo, hi = t.bounds
    if hi[0] < -60 or lo[0] > 80 or hi[1] < -60 or lo[1] > 5 or hi[2] < -1 or lo[2] > 50: continue
    vol = (red ^ man(t)).volume()
    if vol > 0.01: print(f"  KROCK med {n}: {vol:.2f} mm³"); fel += 1
lid = man(lid_parts[0]) + man(lid_parts[1])
worst = (0, 0.0)
for a in range(0, 101, 2):
    r = lid.translate([0, -H[0], -H[1]]).rotate([-a, 0, 0]).translate([0, H[0], H[1]])
    vol = (r ^ red).volume() - (r ^ bowl_old).volume()          # bara det som är nytt jämfört med dagens skål
    if vol > worst[1]: worst = (a, vol)
print(f"luckan 0–100°: största nya krock {worst[1]:.3f} mm³ (vid {worst[0]}°)")
if worst[1] > 0.01: fel += 1
lt = trimesh.util.concatenate(lid_parts)
def topz(m, xs, ys):
    o = np.array([[x, y, 100.0] for x in xs for y in ys]); d = np.tile([0, 0, -1.0], (len(o), 1))
    loc, _, _ = m.ray.intersects_location(o, d, multiple_hits=False); return loc[:, 2].max()
lf = topz(lt, np.arange(-36, 37, 2), np.arange(-45.3, -41, 0.3))
ll = topz(lt, np.arange(-39.3, -36, 0.3), np.arange(-44, -15, 1))
lr = topz(lt, np.arange(36, 39.6, 0.3), np.arange(-44, -29, 1))
# väggens höjd vid innerkanten (toppen lutar utåt därifrån)
tf = topz(red_t, np.arange(-30, 31, 5), [-45.85]); tl = topz(red_t, [-40.05], np.arange(-44, -16, 4)); tr = topz(red_t, [40.35], np.arange(-44, -26, 4))
print(f"väggen står över luckans kant: fram {tf - lf:.1f} mm, vänster {tl - ll:.1f} mm, höger {tr - lr:.1f} mm (innerkanten)")
# springan fram: avståndet från luckans framkant till väggens insida, på några höjder
sec = red_t.section(plane_origin=[0, 0, 0], plane_normal=[1, 0, 0]).vertices
for z in (28.5, 30.0, 32.0, 35.0, 38.0):
    ys = sec[(np.abs(sec[:, 2] - z) < 0.15) & (sec[:, 1] < -45.0) & (sec[:, 1] > -47)][:, 1]
    if len(ys): print(f"  springan fram vid höjd {z}: väggens insida y {ys.max():.2f} (luckans nos y -45,3)")
print(f"springan vänster: {X_LID_L - x_in_l:.2f} mm, höger: {X_R - 39.6:.2f} mm")
print("inga fel" if fel == 0 else f"{fel} fel")
