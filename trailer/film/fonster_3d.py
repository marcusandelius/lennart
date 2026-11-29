# Projekt Lennart - 6.4: kamerafönstret i 3D. Läggs framför de tre byggklippen i bakom_kulisserna.py.
# En karta knappcellsbatterier (SR44) glider in, en sax klipper ut en bubbla på tre slag, batteriet trillar ur,
# och plastbubblan flyger upp och snäpper på plats som fönster i kameraringen på husets gavel.
# Genomskinlig bakgrund (PNG med alfa) och en skuggfångare, så att animationen kan läggas över scenen.
# Kör:  blender -b --factory-startup -P fonster_3d.py -- <ut-mapp> <bredd> <samples> [tider i sekunder ...]
#       Tiden räknas från slag 14 i 6.4 (u = 0). Utan tider renderas hela förloppet, 0-7,24 s.
import bpy, bmesh, sys, os, math
from mathutils import Vector, Euler

a = sys.argv[sys.argv.index('--') + 1:]
OUT, WIDTH, SAMPLES = os.path.abspath(a[0]), int(a[1]), int(a[2]); os.makedirs(OUT, exist_ok=True)
FPS, SLAG = 25, 0.603
LANGD = 12 * SLAG                                   # slag 14-26 i 6.4
TIMES = [float(x) for x in a[3:]] or [i / FPS for i in range(int(round(LANGD * FPS)))]
def s(k): return k * SLAG                           # slag k räknat från slag 14 (s(3) = slag 17)

bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES; sc.cycles.use_denoising = True
sc.cycles.max_bounces = 8; sc.cycles.transmission_bounces = 8; sc.render.film_transparent = True
sc.render.resolution_x, sc.render.resolution_y = WIDTH, WIDTH * 9 // 16; sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'; sc.view_settings.view_transform = 'AgX'; sc.render.use_persistent_data = True

def mat(namn, farg, met=0.0, rough=0.4, trans=0.0, ior=1.45, emit=None):
    m = bpy.data.materials.new(namn); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*farg, 1); b.inputs['Metallic'].default_value = met; b.inputs['Roughness'].default_value = rough
    b.inputs['Transmission Weight'].default_value = trans; b.inputs['IOR'].default_value = ior
    if emit: b.inputs['Emission Color'].default_value = (*emit, 1); b.inputs['Emission Strength'].default_value = 1.0
    return m
KARTA = mat('karta', (0.36, 0.70, 0.60), rough=0.55); TRYCK = mat('tryck', (0.03, 0.18, 0.16), rough=0.6)
PLAST = mat('plast', (0.95, 0.98, 0.97), rough=0.04, trans=1.0, ior=1.42)
SILVER = mat('silver', (0.80, 0.80, 0.78), met=1.0, rough=0.22); STAL = mat('stal', (0.72, 0.73, 0.75), met=1.0, rough=0.15)
SVART = mat('svart', (0.02, 0.02, 0.02), rough=0.45); ROD = mat('rod', (0.75, 0.06, 0.04), rough=0.4)
KLAR = mat('klar', (1.0, 1.0, 1.0), rough=0.0, trans=1.0, ior=1.2)             # kupan på plats: syns som plast men bryter mindre, så att kameran syns under
KLAR.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value = 0.9
KLAR.node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value = 0.6   # blank ytbeläggning: ljuskant och reflex på kupan
PCB = mat('pcb', (0.03, 0.28, 0.10), rough=0.35); HALLARE = mat('hallare', (0.035, 0.035, 0.04), rough=0.5)
GLAS = mat('glas', (0.10, 0.16, 0.45), met=0.3, rough=0.05); MORK = mat('mork', (0.05, 0.05, 0.055), rough=0.6)
FALU = mat('falu', (0.50, 0.04, 0.03), rough=0.55); VIT = mat('vit', (0.80, 0.81, 0.80), rough=0.5); LINS = mat('lins', (0.0, 0.0, 0.0), rough=0.08)

def lagg(ob, m, parent=None):
    ob.data.materials.append(m)
    if parent: ob.parent = parent
    for p in ob.data.polygons: p.use_smooth = True
    return ob
def box(namn, sx, sy, sz, loc=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.name = namn; o.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True); return o
def tom(namn, loc=(0, 0, 0)):
    o = bpy.data.objects.new(namn, None); sc.collection.objects.link(o); o.location = loc; return o
def avfasa(o, w=0.02, seg=2):
    m = o.modifiers.new('fas', 'BEVEL'); m.width = w; m.segments = seg; m.limit_method = 'ANGLE'

# --- kartan med två batterier, enheter i cm ---
KARTA_O = tom('kartan')
kort = box('kort', 4.6, 2.2, 0.035); avfasa(kort, 0.01, 1)
hal = box('hal', 1.62, 1.62, 0.2, (1.1, 0, 0))                     # hålet där biten klipps ut
bm = kort.modifiers.new('hal', 'BOOLEAN'); bm.object = hal; bm.operation = 'DIFFERENCE'; hal.hide_render = True; hal.parent = KARTA_O
lagg(kort, KARTA, KARTA_O)
def bubbla(namn, x, parent):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.68, location=(x, 0, 0.018), segments=48, ring_count=24); d = bpy.context.object
    d.name = namn; d.scale = (1, 1, 0.62)
    bpy.ops.object.mode_set(mode='EDIT'); b = bmesh.from_edit_mesh(d.data)
    bmesh.ops.delete(b, geom=[v for v in b.verts if v.co.z < -0.001], context='VERTS'); bmesh.update_edit_mesh(d.data); bpy.ops.object.mode_set(mode='OBJECT')
    so = d.modifiers.new('tjocklek', 'SOLIDIFY'); so.thickness = 0.012
    return lagg(d, PLAST, parent)
def cell(namn, x, parent):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.58, depth=0.36, location=(x, 0, 0.2), vertices=64); c = bpy.context.object; c.name = namn
    avfasa(c, 0.04, 3); return lagg(c, SILVER, parent)
bubbla('bubbla_v', -1.1, KARTA_O); cell('cell_v', -1.1, KARTA_O)
# texten på kartan
def text(s_, loc, size, rot=0.0, parent=None, namn=None):
    bpy.ops.object.text_add(location=loc); t = bpy.context.object; t.name = namn or t.name; t.data.body = s_; t.data.size = size; t.data.align_x = 'CENTER'
    t.data.extrude = 0.002; t.rotation_euler = (0, 0, rot); return lagg_txt(t, parent)
def lagg_txt(t, parent):
    t.data.materials.append(TRYCK)
    if parent: t.parent = parent
    return t
text('SR44', (-1.1, -0.98, 0.019), 0.22, 0, KARTA_O); text('1.55 V Silver Oxide', (-1.1, 0.80, 0.019), 0.11, 0, KARTA_O)

# biten som klipps ut: kartbit + bubbla + batteri
BIT = tom('biten', (1.1, 0, 0)); BIT.parent = KARTA_O
kb = box('kartbit', 1.6, 1.6, 0.035); avfasa(kb, 0.01, 1); lagg(kb, KARTA, BIT)
BUBBLA = bubbla('bubbla', 0.0, BIT); text('SR44', (0, -0.62, 0.019), 0.16, 0, BIT, 'bit_text')
bpy.ops.mesh.primitive_cylinder_add(radius=0.82, depth=0.012, location=(0, 0, 0.012), vertices=64); FLANS = lagg(bpy.context.object, PLAST, BIT); FLANS.name = 'flans'   # plasten putsad runt bubblan
CELL = cell('cell', 0.0, BIT)

# skärlinjerna: tunna mörka streck som syns efter varje klipp (tre sidor, den fjärde är kartans kant)
SKAR = []
for i, (cx, cy, sx, sy) in enumerate([(1.1, -0.81, 1.62, 0.02), (0.29, 0, 0.02, 1.62), (1.1, 0.81, 1.62, 0.02)]):
    o = box('skar%d' % i, sx, sy, 0.04, (cx, cy, 0.0)); lagg(o, SVART, KARTA_O); SKAR.append(o)

# --- saxen ---
SAX = tom('saxen')
def halva(namn, tecken):
    h = tom(namn); h.parent = SAX
    bl = box(namn + '_blad', 3.2, 0.42, 0.04, (1.6, 0.08 * tecken, 0.025 * tecken)); avfasa(bl, 0.012, 1)
    bpy.ops.object.mode_set(mode='EDIT'); b = bmesh.from_edit_mesh(bl.data)
    for v in b.verts:                                        # spetsen smalnar av
        if v.co.x > 0.5: v.co.y *= max(0.15, 1 - (v.co.x - 0.5) / 3.0)
    bmesh.update_edit_mesh(bl.data); bpy.ops.object.mode_set(mode='OBJECT'); lagg(bl, STAL, h)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.40, minor_radius=0.11, location=(-0.95, 0.42 * tecken, 0.02 * tecken)); g = bpy.context.object
    g.scale = (1.35, 1, 1); lagg(g, SVART, h)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.40, minor_radius=0.05, location=(-0.95, 0.42 * tecken, 0.09 * tecken + 0.02)); r_ = bpy.context.object
    r_.scale = (1.25, 0.9, 0.6); lagg(r_, ROD, h)
    sk = box(namn + '_skaft', 0.7, 0.2, 0.08, (-0.3, 0.2 * tecken, 0.02 * tecken)); lagg(sk, SVART, h)
    return h
H1, H2 = halva('ovre', 1), halva('nedre', -1)
bpy.ops.mesh.primitive_cylinder_add(radius=0.11, depth=0.14, location=(0, 0, 0)); lagg(bpy.context.object, STAL, SAX)

# --- gaveln med kameraringen ---
GAVEL = tom('gaveln')
vagg = box('vagg', 3.4, 4.0, 0.16, (0, 0.05, 0)); vagg.data.materials.append(FALU)
SPONT = []
for i in range(-3, 4):                                     # pärlspont
    o = box('spont%d' % i, 0.05, 4.0, 0.03, (i * 0.45, 0.05, 0.09)); o.data.materials.append(FALU); SPONT.append(o)
bpy.ops.mesh.primitive_cylinder_add(radius=0.95, depth=0.30, location=(0, -0.2, 0.17), vertices=64); ring = bpy.context.object
bpy.ops.mesh.primitive_cylinder_add(radius=0.70, depth=0.8, location=(0, -0.2, 0.17), vertices=64); ut = bpy.context.object
for o in (vagg, ring, *SPONT):
    m = o.modifiers.new('hal', 'BOOLEAN'); m.object = ut; m.operation = 'DIFFERENCE'
ut.hide_render = True; ut.parent = GAVEL; vagg.parent = GAVEL
for o in SPONT: o.parent = GAVEL
avfasa(ring, 0.03, 2); lagg(ring, VIT, GAVEL)
# kameramodulen inuti ringen, som Pi-kameran: grönt kretskort, svart linshållare, objektiv med silverring och blåaktig lins
o = box('kretskort', 0.92, 0.92, 0.04, (0, -0.2, -0.31)); avfasa(o, 0.01, 1); lagg(o, PCB, GAVEL)
o = box('linshallare', 0.5, 0.5, 0.16, (0, -0.2, -0.21)); avfasa(o, 0.015, 2); lagg(o, HALLARE, GAVEL)
bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=0.14, location=(0, -0.2, -0.07), vertices=48); lagg(bpy.context.object, HALLARE, GAVEL)
bpy.ops.mesh.primitive_cylinder_add(radius=0.205, depth=0.02, location=(0, -0.2, 0.005), vertices=48); lagg(bpy.context.object, SILVER, GAVEL)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.15, location=(0, -0.2, -0.04), segments=32, ring_count=16); o = bpy.context.object; o.scale = (1, 1, 0.45); lagg(o, GLAS, GAVEL)
bpy.ops.mesh.primitive_cylinder_add(radius=0.75, depth=0.06, location=(0, -0.2, -0.36), vertices=48); lagg(bpy.context.object, MORK, GAVEL)
bpy.ops.mesh.primitive_cylinder_add(radius=0.69, depth=0.42, location=(0, -0.2, -0.15), vertices=64, end_fill_type='NOTHING'); lagg(bpy.context.object, MORK, GAVEL)   # mörk hylsa i hålet, annars syns den röda snittytan i väggen genom ringen
# det lilla taket över ringen, som på huset: två vita brädor som möts i en nock ovanför ringen och sticker ut från väggen.
# Nocken ligger 1,72 över ringens mitt, takfallen lutar 38 grader och når ner till ringens överkant på sidorna.
NOCK, VINKEL, BL = Vector((0, -0.2 + 1.72, 0)), math.radians(38), 1.5
for t_ in (1, -1):
    rikt = Vector((t_ * math.cos(VINKEL), -math.sin(VINKEL), 0)); mitt = NOCK + rikt * (BL / 2 - 0.12)
    o = box('tak%d' % t_, BL, 0.2, 0.7); o.location = (mitt.x, mitt.y, 0.08 + 0.35); o.rotation_euler = (0, 0, -t_ * VINKEL); avfasa(o, 0.025, 2); lagg(o, VIT, GAVEL)   # skapas i origo så att den roteras kring sin egen mitt
nock = box('nock', 0.24, 0.24, 0.72); nock.location = (0, NOCK.y + 0.05, 0.08 + 0.36); nock.rotation_euler = (0, 0, math.pi / 4); avfasa(nock, 0.025, 2); lagg(nock, VIT, GAVEL)   # täcker skarven i nocken
FASTE = tom('faste', (0, -0.2, 0.2)); FASTE.parent = GAVEL   # där bubblan hamnar

# --- kamera, ljus, skuggfångare ---
bpy.ops.object.camera_add(location=(0.4, -10.5, 9.4)); cam = bpy.context.object; sc.camera = cam
cam.data.lens = 47; cam.data.dof.use_dof = False   # lite vidare, så att hela kartan ryms till vänster
mal = tom('mal', (0.4, 2.2, 0.0)); tc = cam.constraints.new('TRACK_TO'); tc.target = mal
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -0.02)); golv = bpy.context.object; golv.is_shadow_catcher = True
def ljus(namn, typ, loc, energi, farg, storlek=3.0):
    d = bpy.data.lights.new(namn, typ); d.energy = energi; d.color = farg
    if typ == 'AREA': d.size = storlek
    o = bpy.data.objects.new(namn, d); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector((0.6, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); return o
ljus('nyckel', 'AREA', (-6, -7, 9), 900, (1.0, 0.95, 0.9), 5)
ljus('kant', 'AREA', (7, 6, 5), 700, (0.6, 0.85, 1.0), 3)
ljus('fyll', 'AREA', (6, -8, 3), 150, (0.7, 0.9, 1.0), 6)
GLINT = ljus('glint', 'POINT', (0, 0, 0), 0, (1, 1, 1))
w = bpy.data.worlds.new('v'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.02, 0.07, 0.08, 1); w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.1
ljus('topp', 'AREA', (0, 1, 12), 500, (1.0, 1.0, 1.0), 8)

# --- rörelsen ---
def dolj(o, v):   # hide_render på en tom förälder döljer inte barnen
    o.hide_render = v
    for c in o.children_recursive:
        if c.name not in ('hal',) and not c.name.startswith('ut') and c.name not in ('flans', 'kartbit', 'bit_text', 'cell') and not c.name.startswith('skar'): c.hide_render = v
def sm(t, a_, b_): x = min(1.0, max(0.0, (t - a_) / (b_ - a_))); return x * x * (3 - 2 * x)
def ease_out(t, a_, b_): x = min(1.0, max(0.0, (t - a_) / (b_ - a_))); return 1 - (1 - x) ** 3
KART_POS, GAVEL_POS = Vector((-2.2, -0.4, 0.0)), Vector((2.8, -0.2, 0.8))
FASTE_V = None
SNIPP = [(s(3), Vector((1.1, -0.81, 0)), 0.0), (s(4), Vector((0.29, 0, 0)), math.pi / 2), (s(5), Vector((1.1, 0.81, 0)), math.pi)]

def posera(t):
    # kartan glider in från vänster, gaveln från höger
    KARTA_O.location = KART_POS + Vector((-9 * (1 - ease_out(t, 0.25, 1.0)), 0, 0)); KARTA_O.rotation_euler = (0, 0, 0.12)
    GAVEL.location = GAVEL_POS + Vector((9 * (1 - ease_out(t, 0.55, 1.35)), 0, 0)); GAVEL.rotation_euler = (math.radians(72), 0, math.radians(-12))   # lutad bakåt, så att taket och ringens djup syns snett ovanifrån
    bpy.context.view_layer.update()
    # saxen: åker mellan de tre klippen, öppnas och klipper på slagen 17, 18, 19
    fore = [k for k in SNIPP if k[0] <= t + 0.3]
    if t < s(2.2) or t > s(6.4):
        dolj(SAX, True)
    else:
        dolj(SAX, False)
        i = min(len(SNIPP) - 1, max(0, len(fore) - 1)); ts, p, vr = SNIPP[i]
        if i + 1 < len(SNIPP) and t > ts + 0.12:                                    # på väg till nästa klipp
            n = SNIPP[i + 1]; u = sm(t, ts + 0.12, n[0] - 0.18); p = p.lerp(n[1], u); vr = vr + (n[2] - vr) * u
        varld = KARTA_O.matrix_world @ p
        rikt = Euler((0, 0, vr + 0.12)).to_matrix()
        SAX.location = varld + rikt @ Vector((-2.1, 0, 0.06)) + Vector((0, 0, 0.05))
        in_ = 1 - sm(t, s(2.2), s(2.8)); ut_ = sm(t, s(5.6), s(6.4))
        SAX.location += Vector((-6 * in_, -3 * in_, 0.5 * in_)) + Vector((-7 * ut_, -4 * ut_, 0.3 * ut_))   # in och ut nedtill till vänster, aldrig över texten
        SAX.rotation_euler = (0, 0, vr + 0.12)
        oppen = 0.0                                                                   # vinkeln mellan bladen
        for ts_, _, _ in SNIPP:
            if ts_ - 0.45 < t < ts_ + 0.12: oppen = max(oppen, 0.32 * (1 - sm(t, ts_ - 0.16, ts_)) * sm(t, ts_ - 0.45, ts_ - 0.25))
        H1.rotation_euler = (0, 0, oppen); H2.rotation_euler = (0, 0, -oppen)
    for (ts_, _, _), o in zip(SNIPP, SKAR): o.hide_render = t < ts_
    # slag 20: biten lossnar, batteriet trillar ur, bubblan vänds och flyger till ringen, snäpper på plats på slag 24
    t_loss, t_fly, t_snap = s(6), s(6.5), s(10)
    BIT.parent = KARTA_O
    if t < t_loss:
        BUBBLA.data.materials[0] = FLANS.data.materials[0] = PLAST
        BIT.location = (1.1, 0, 0); BIT.rotation_euler = (0, 0, 0); BIT.scale = (1, 1, 1); CELL.location = (0, 0, 0.2); CELL.hide_render = False
    else:
        start = KARTA_O.matrix_world @ Vector((1.1, 0, 0.0)); bpy.context.view_layer.update()
        mal_m = FASTE.matrix_world; malp = mal_m.translation
        lyft = sm(t, t_loss, t_fly)
        u = sm(t, t_fly, t_snap - 0.08)
        ux = 1 - (1 - u) ** 2.2                                                    # åt höger först, så att bågen inte går över texten
        p = start.lerp(malp, ux) + Vector((0, 0, 0.5 * lyft * (1 - u) + 1.1 * math.sin(math.pi * u ** 1.5)))   # toppen sent i bågen
        BIT.parent = None; BIT.location = p
        # vänd: kupan pekar uppåt på kartan och utåt från gaveln (gavelns lokala +z)
        e0 = KARTA_O.rotation_euler.to_quaternion(); e1 = mal_m.to_quaternion()
        BIT.rotation_euler = e0.slerp(e1, u).to_euler(); BIT.rotation_euler.rotate_axis('Z', 2 * math.pi * u)
        # kartbiten runt bubblan klipps bort i luften (den sista putsningen), batteriet faller ner
        CELL.location = (0, 0, 0.2 - 9.0 * max(0.0, t - t_loss) ** 2 * 1.8)
        CELL.hide_render = t > t_loss + 0.7
        BUBBLA.data.materials[0] = FLANS.data.materials[0] = KLAR if t > t_snap - 0.04 else PLAST          # skiftet döljs av glinten
        if t > t_snap: BIT.location = malp - (mal_m.to_3x3() @ Vector((0, 0, 0.02)))
    putsad = t > t_fly + 0.35                                                       # kartbiten putsas bort i luften, bara plasten blir kvar
    bpy.data.objects['kartbit'].hide_render = putsad; bpy.data.objects['bit_text'].hide_render = putsad; FLANS.hide_render = not putsad
    # glint när fönstret snäpper på plats
    GLINT.location = FASTE.matrix_world.translation + Vector((0.4, -0.8, 0.9)); GLINT.data.energy = 120 * math.exp(-((t - t_snap - 0.05) / 0.09) ** 2)

for t in TIMES:
    f = int(round(t * FPS)); path = os.path.join(OUT, '%04d.png' % f)
    if os.path.exists(path): continue
    posera(t); bpy.context.view_layer.update(); sc.render.filepath = path; bpy.ops.render.render(write_still=True)
print('fonster_3d klar', len(TIMES))
