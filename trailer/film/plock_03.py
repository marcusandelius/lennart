# Projekt Lennart - 0.3 med plockskivan, forslagen fran 27/11. Lases in av oppning.py (exec) och delar dess namnrymd.
#   LENNART_03=MONT  montering: doseringens delar i sprangskiss langs skivans axel, de glider ihop, och ett svepande plan gor skalen till rokglas
#   LENNART_03=SIM   ritning till verklighet: tva pass (LENNART_PASS=linje / foto) som verktyg/sim_kompositer.py satter ihop
# Rontgen i stallet for snitt (Marcus 27/11: i halvsnittet saknades delar och noten svavade): stativet, forradet, kapan, skalen och luckan ar rokglas,
# stativets uppatvanda ytor (plattan och rannans golv) ar solid svart plast, sa att noten alltid ligger pa nagot. Skivan och servot ar solida.
# Omroraren ar borttagen (Marcus anvander den inte), och noterna ar en simulering utan omrorare (plockskiva/sim_film.json, fro 4).
# Hela doseringen ar utskriven i svart filament: svart PLA med lagerlinjer och kantljus. Tiderna nedan ar sekunder in i 0.3 (u); 0.3 ar 2,36 + X03 s.
# Fran u = DYK foljer kameran den gamla tagningen ner mot golvet: osynligt klipp till 0.4.
NYA = ('MONT', 'SIM'); PASS = os.environ.get('LENNART_PASS', 'foto')
U0 = 6.92; DYK = 8.8 + X03 - U0; LANGD = 2.36 + X03
def U(t): return t - U0
SKAL = ('doserstativ', 'notforrad', 'skivkapa')   # skalen som blir rokglas
SOLIDA = ('plockskiva', 'servo_mg996r')

# --- material ---
def _svart_pla():
    m = mat('svart_pla', (0.014, 0.014, 0.016), 0.36); nt = m.node_tree; p = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); wv = nt.nodes.new('ShaderNodeTexWave'); bp = nt.nodes.new('ShaderNodeBump')
    wv.wave_type = 'BANDS'; wv.bands_direction = 'Z'; wv.inputs['Scale'].default_value = 2 * math.pi / (20 * 0.2)   # delarnas koordinater ar mm, lager 0,2 mm
    bp.inputs['Distance'].default_value = 0.00008; bp.inputs['Strength'].default_value = 0.6
    nt.links.new(tc.outputs['Object'], wv.inputs['Vector']); nt.links.new(wv.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], p.inputs['Normal'])
    return m
def _rokglas():   # morkt tonat glas: genomskinligt rakt framifran, blanka kanter och reflexer, svagt gront sken i kanterna som husets glas
    m = bpy.data.materials.new('rokglas'); m.use_nodes = True; nt = m.node_tree; out = [x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL'][0]; p = nt.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (0.01, 0.012, 0.012, 1); p.inputs['Roughness'].default_value = 0.12
    tr = nt.nodes.new('ShaderNodeBsdfTransparent'); tr.inputs['Color'].default_value = (0.62, 0.68, 0.66, 1)
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.3; pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.0
    ma = nt.nodes.new('ShaderNodeMath'); ma.operation = 'MULTIPLY_ADD'; ma.inputs[1].default_value = 0.5; ma.inputs[2].default_value = 0.04
    mx = nt.nodes.new('ShaderNodeMixShader'); em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Color'].default_value = (0.25, 0.75, 0.5, 1)
    ms = nt.nodes.new('ShaderNodeMath'); ms.operation = 'MULTIPLY'; ms.inputs[1].default_value = 0.18; ad = nt.nodes.new('ShaderNodeAddShader')
    for a_, b_ in ((lw.outputs['Facing'], pw.inputs[0]), (pw.outputs[0], ma.inputs[0]), (ma.outputs[0], mx.inputs[0]), (tr.outputs[0], mx.inputs[1]), (p.outputs[0], mx.inputs[2]),
                   (pw.outputs[0], ms.inputs[0]), (ms.outputs[0], em.inputs['Strength']), (mx.outputs[0], ad.inputs[0]), (em.outputs[0], ad.inputs[1]), (ad.outputs[0], out.inputs['Surface'])): nt.links.new(a_, b_)
    return m
SVART = _svart_pla(); ROKGLAS = _rokglas()
SNITTYTA = mat('snittyta', (0.045, 0.047, 0.05), 0.8); _sp = SNITTYTA.node_tree.nodes['Principled BSDF']
_sp.inputs['Emission Color'].default_value = (0.38, 0.84, 0.59, 1); _sp.inputs['Emission Strength'].default_value = 0.0   # svepets kant lyser gront
# meshar: SOLID = allt svart (snittytan nar svepet passerar), GLAS = rokglas utom stativets uppatvanda ytor (plattan, rannans golv)
SRC_SOLID, SRC_GLAS = {}, {}
for n in PL:
    d = PL_ORIG[n].copy(); d.materials.clear(); d.materials.append(SVART); d.materials.append(SNITTYTA)
    for f in d.polygons: f.material_index = 0
    SRC_SOLID[n] = d
    if n in SKAL:
        g = PL_ORIG[n].copy(); g.materials.clear(); g.materials.append(SVART); g.materials.append(ROKGLAS)
        for f in g.polygons: f.material_index = 0 if (n == 'doserstativ' and f.normal.z > 0.35) else 1
        SRC_GLAS[n] = g
DYN3 = {n: bpy.data.meshes.new(n + '_d3') for n in PL}; GLAS3 = {}
for n, d in DYN3.items(): d.materials.append(SVART); d.materials.append(SNITTYTA)
for n in SKAL:
    GLAS3[n] = link(bpy.data.objects.new(n + '_glas', bpy.data.meshes.new(n + '_glas'))); GLAS3[n].data.materials.append(SVART); GLAS3[n].data.materials.append(ROKGLAS); GLAS3[n].hide_render = True
SKAL3 = {}
for n in ('skal', 'skal_vit', 'lucka', 'lucka_vit'):
    SKAL3[n] = ORIG_DATA[n].copy()
    for i in range(len(SKAL3[n].materials)): SKAL3[n].materials[i] = ROKGLAS
HUS = ('kropp', 'kropp_vit', 'kropp_sockel', 'kropp_packning', 'skarmklamma', 'skarmram', 'kamerafaste', 'solskydd', 'solskydd_vit', 'bas', 'framgard', 'grasmatta',
       'framgard_gras', 'bottenplatta', 'framgard_platta', 'elektroniklada', 'monteringsplatta', 'ellock', 'elpackning', 'genomforingar')

def _klipp(target, src, M, y, behall_bak=True, fyll=True):   # src i lage M, snittad vid y (husets ram). behall_bak: behall y > Y, annars y < Y. y None: hel
    bm = bmesh.new(); bm.from_mesh(src)
    if y is not None:
        inv = M.inverted(); no = Vector((0, -1, 0)) if behall_bak else Vector((0, 1, 0))
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=inv @ Vector((0, y, 0)), plane_no=(inv.to_3x3() @ no).normalized(), clear_outer=True)
        if fyll:
            try:
                f = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=[e for e in r['geom_cut'] if isinstance(e, bmesh.types.BMEdge)])
                for g in f['geom']:
                    if isinstance(g, bmesh.types.BMFace): g.material_index = 1; g.smooth = False
            except Exception: pass
    bm.to_mesh(target); bm.free(); return target

# --- ljus: svart plast syns genom sina hogdagrar och kanter ---
def _ljus(name, loc, target, power, size, col):
    o = light(name, loc, target, power, size, col); L['snitt'].append(o); return o
NY_LJUS = [_ljus('n_nyckel', (0.30, -0.55, 0.42), (0.0, 0.06, 0.07), float(os.environ.get('LENNART_NYCKEL', '4')), 0.25, (1.0, 0.86, 0.72)),
           _ljus('n_kant', (-0.35, 0.50, 0.30), (0.0, 0.06, 0.08), float(os.environ.get('LENNART_KANT', '22')), 0.25, (0.45, 0.95, 0.70)),
           _ljus('n_topp', (0.05, 0.10, 0.55), (0.0, 0.06, 0.06), 3, 0.3, (0.9, 0.95, 1.0)),
           ]
_il = bpy.data.lights.new('n_inne', 'POINT'); _il.energy = float(os.environ.get('LENNART_INNE', '0.5')); _il.shadow_soft_size = 0.02; _il.color = (1.0, 0.85, 0.7)
_io = link(bpy.data.objects.new('n_inne', _il)); _io.location = PL_C + PL_W * 0.07; L['snitt'].append(_io); NY_LJUS.append(_io)   # varmt ljus inne i forradet (syns inte sjalvt), sa att hogen lyser genom glaset
NY_E = [o.data.energy for o in NY_LJUS]
_hl = bpy.data.lights.new('hjalteljus', 'POINT'); _hl.energy = 0.35; _hl.shadow_soft_size = 0.006; _hl.color = (1.0, 0.62, 0.32); HJALTELJUS = link(bpy.data.objects.new('hjalteljus', _hl)); L['snitt'].append(HJALTELJUS)

# --- tidslinjer (u = sekunder in i 0.3). Simuleringen: vickning 0,5-1,2 (noten trillar ner i fickan vid 0,77), slaget 1,5-2,4, i skalen vid 2,59 ---
def _tau(knutar): return _pchip([(U0 + a, b) for a, b in knutar])
if V03 == 'MONT':   # simuleringen star still medan delarna monteras och svepet gor skalen till glas, sedan vickning, plockning, slaget och fallet
    TAU = _tau([(0, 0.30), (2.6, 0.45), (2.8, 0.50), (3.5, 1.20), (3.65, 1.45), (4.6, 2.40), (5.2, 2.70), (DYK, 2.95), (DYK + 1, 3.95)])
else:               # ritningen: vickning och plockning, slaget, svepet, sedan fallet i slowmotion
    TAU = _tau([(0, 0.30), (0.9, 0.50), (1.8, 1.20), (2.0, 1.45), (3.3, 2.40), (4.4, 2.70), (DYK, 3.20), (DYK + 1, 4.20)])

# --- MONT: sprangskissen och svepet ---
EXPL = {'servo_mg996r': -0.08, 'doserstativ': 0.0, 'plockskiva': 0.06, 'skivkapa': 0.11, 'notforrad': 0.19}   # langs skivans axel (m)
IHOP = {'servo_mg996r': (1.00, 1.35), 'plockskiva': (1.25, 1.60), 'skivkapa': (1.50, 1.85), 'notforrad': (1.75, 2.20)}   # klicken i ljudmix.mjs ligger pa sluttiderna
def _ihop(n, u):
    if V03 != 'MONT' or n not in IHOP: return 0.0
    a, b = IHOP[n]; x = min(1, max(0, (u - a) / (b - a))); return EXPL[n] * (1 + 0.08 * sm(u, 0, 1.0)) * (1 - x) ** 3
SVEP = (2.3, 3.0); Y0, Y1 = -0.03, 0.125
def _svep(u):   # svepplanets lage (y): framfor planet ar skalen rokglas, bakom solida. None = helt solida, 1 = helt glas
    if V03 != 'MONT': return 1
    x = sm(u, *SVEP); return None if x <= 0 else (1 if x >= 1 else Y0 + (Y1 - Y0) * x)

def state03(t, q_, ms_, Md):
    u = U(t); s = s03(t); kl = sm(s, 8.7, 9.15)
    for o, e0 in zip(NY_LJUS, NY_E): o.data.energy = e0 * (1 - kl)
    y = _svep(u)
    for n, o in PL.items():
        if n == 'omrorare': o.hide_render = True; continue   # borttagen 27/11
        M = Matrix.Translation(_ihop(n, u) * PL_W) @ ((Md @ PL_M0[n]) if n == 'plockskiva' else PL_M0[n]); o.matrix_world = M
        if n in SKAL:
            g = GLAS3[n]; g.matrix_world = M
            if y is None: o.data = _klipp(DYN3[n], SRC_SOLID[n], M, None); g.hide_render = True
            elif y == 1: o.hide_render = True; g.hide_render = False; _klipp(g.data, SRC_GLAS[n], M, None)
            else: o.data = _klipp(DYN3[n], SRC_SOLID[n], M, y); g.hide_render = False; _klipp(g.data, SRC_GLAS[n], M, y, behall_bak=False, fyll=False)
        else: o.data = _klipp(DYN3[n], SRC_SOLID[n], M, None)
    _sp.inputs['Emission Strength'].default_value = 2.2 if (y is not None and y != 1) else 0.0
    for l_, e_ in zip(L['snitt'][:2], SNITT_E): l_.data.energy = e_ * 0.35 * (1 - kl)   # de gamla snittljusen svagare: annars blir den svarta plasten gra och noterna bleka
    for n in SKAL3: PARTS[n].data = SKAL3[n]
    for n in ('lucka', 'lucka_vit'): PARTS[n].hide_render = True   # luckan hor till huset och star annars framfor rannan
    for n in HUS:
        if n in PARTS: PARTS[n].hide_render = True   # bara doseringen och skalen pa mork botten
    for i, (o, m_) in enumerate(zip(SIM_NUTS, ms_)):
        o.matrix_world = m_; o.hide_render = False; o['alfa'] = 1.0; o['dampa'] = 0.3 if i != HERO else 0.0
        if V03 == 'MONT' and u < IHOP['notforrad'][1]: o.hide_render = True   # noterna finns i forradet och syns forst nar det ar pa plats
        o.visible_shadow = o.visible_diffuse = o.visible_glossy = o.visible_transmission = True
    h = SIM_NUTS[HERO].matrix_world.translation
    HJALTELJUS.location = h + (CAM.location - h).normalized() * 0.03 + Vector((0, 0, 0.02)); HJALTELJUS.data.energy = 0.35 * (1 - kl)
    sc.view_settings.exposure = float(os.environ.get('LENNART_EXPONERING', '-0.6')) * (1 - kl)   # morkare i 0.3, tillbaka till 0 fore det osynliga klippet
    return h

# --- SIM: linjepasset (ritningen). Synliga konturer heldragna, dolda konturer streckade (sa visar en ritning insidan utan att skara) ---
if V03 == 'SIM' and PASS == 'linje':
    def _emission(m, col, styrka=1.0):
        nt = m.node_tree; out = [x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL'][0]; e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Color'].default_value = (*col, 1)
        e.inputs['Strength'].default_value = styrka; nt.links.new(e.outputs[0], out.inputs['Surface']); return e
    BAK = (0.004, 0.011, 0.009)
    for m in (SVART, ROKGLAS, SNITTYTA, nm, nmg): _emission(m, BAK)
    HJC = bpy.data.collections.new('hjaltenot'); sc.collection.children.link(HJC); HJC.objects.link(SIM_NUTS[HERO])
    NOTC = bpy.data.collections.new('noter'); sc.collection.children.link(NOTC)
    for i, o in enumerate(SIM_NUTS):
        if i != HERO: NOTC.objects.link(o)
    sc.render.use_freestyle = True; sc.render.line_thickness_mode = 'ABSOLUTE'; sc.render.line_thickness = 1.0
    fs_ = bpy.context.view_layer.freestyle_settings; fs_.crease_angle = math.radians(135)
    while len(fs_.linesets): fs_.linesets.remove(fs_.linesets[0])
    def _ls(namn, kanter, col, tj, alfa, samling=None, neg=False, dold=False, streck=None):
        l_ = fs_.linesets.new(namn); l_.linestyle = bpy.data.linestyles.new(namn)
        for k in ('silhouette', 'border', 'crease', 'contour', 'external_contour'): setattr(l_, 'select_' + k, k in kanter)
        l_.visibility = 'HIDDEN' if dold else 'VISIBLE'
        if samling: l_.select_by_collection = True; l_.collection = samling; l_.collection_negation = 'EXCLUSIVE' if neg else 'INCLUSIVE'
        ls = l_.linestyle; ls.color = col; ls.thickness = tj * WIDTH / 1280; ls.alpha = alfa
        if streck: ls.use_dashed_line = True; ls.dash1, ls.gap1 = [round(v * WIDTH / 1280) for v in streck]
        ls.geometry_modifiers.new('jamna', 'SAMPLING').sampling = 2.0; ls.geometry_modifiers.new('kurva', 'BEZIER_CURVE').error = 1.5 * WIDTH / 1280   # mjuka linjer i stallet for STL-filernas sma kanter
        return l_
    # delarna (allt utom noterna): synliga konturer, detaljer och dolda konturer
    DELC = bpy.data.collections.new('delar'); sc.collection.children.link(DELC)
    for n in PL:
        if n != 'omrorare': DELC.objects.link(PL[n])
    for o in GLAS3.values(): DELC.objects.link(o)   # skalen (rokglaset) ritas ocksa
    _ls('konturer', ('silhouette', 'border', 'contour', 'external_contour'), (0.45, 0.93, 0.66), 2.2, 1.0, DELC)
    _ls('detaljer', ('crease',), (0.32, 0.70, 0.50), 1.0, 0.8, DELC)
    _ls('dolda', ('silhouette', 'external_contour'), (0.30, 0.66, 0.48), 1.0, 0.7, DELC, dold=True, streck=(7, 5))
    _ls('noter', ('silhouette', 'contour', 'external_contour'), (0.55, 0.80, 0.62), 1.3, 0.9, NOTC)
    _ls('noter_dolda', ('silhouette', 'contour'), (0.40, 0.62, 0.50), 0.9, 0.7, NOTC, dold=True, streck=(4, 4))
    _ls('hjalte', ('silhouette', 'contour', 'external_contour'), (1.0, 0.59, 0.24), 2.6, 1.0, HJC)
    _ls('hjalte_dold', ('silhouette', 'contour'), (1.0, 0.59, 0.24), 2.0, 0.9, HJC, dold=True, streck=(5, 3))
    WRAMP = [n for n in sc.world.node_tree.nodes if n.type == 'VALTORGB'][0].color_ramp   # helt svart bakgrund i linjepasset

def _linje():   # kors efter overgangskoden, som annars tander golvet igen
    sc.render.use_freestyle = True
    for o in NY_LJUS + [HJALTELJUS]: o.hide_render = True
    for o in list(PARTS.values()) + [FLOOR]: o.hide_render = True
    for el_ in WRAMP.elements: el_.color = (0, 0, 0, 1)
    sc.view_settings.exposure = 0.0; sc.render.use_motion_blur = False
    # underlag till sim_kompositer.py, projicerat pa bilden (0-1)
    from bpy_extras.object_utils import world_to_camera_view as _w2c
    bpy.context.view_layer.update(); tau = TAU(FILM_T); pr = lambda p_: [round(v_, 5) for v_ in list(_w2c(sc, CAM, Vector(p_)))[:2]]
    hist = [sim_at(max(0.3, tau - 0.05 * k))[1] for k in range(14)]; q_, ms_ = sim_at(tau)
    mm = lambda x, y, z: Vector((x, y, z)) * 0.001; h = ms_[HERO].translation; hl = PLL(h)
    spar = dict(t=FILM_T, u=U(FILM_T), tau=tau, q=q_, hjalte_lokal=[round(v, 2) for v in hl],
                hjalte=[pr(sim_at(tt)[1][HERO].translation) for tt in [0.3 + 0.02 * k for k in range(int((tau - 0.3) / 0.02) + 1)] + [tau]],
                noter=[[pr(hist[k][i].translation) for k in range(14)] for i in range(SN) if i != HERO],
                skiva=dict(c=pr(PLW(0, 0, 8.3)), v=pr(PLW(0, 52, 8.3)), h=pr(PLW(0, 0, 8.3) + Vector((-0.052, 0, 0))), axel=pr(PLW(0, 0, 105)), axel0=pr(PLW(0, 0, -45)),
                           kant_a=pr(PLW(0, 42.6, 16.6)), kant_b=pr(PLW(0, -42.6, 16.6)), uppat=pr(PLW(0, 0, 40))),
                ranna=dict(a=pr(mm(-27.0, 39.9, 33.0)), b=pr(mm(0, 19.0, 6.2)), c=pr(mm(0, 6.5, 3.5))),
                delar=dict(forrad=pr(mm(55, 70, 125)), skiva=pr(PLW(0, 40, 16.6)), servo=pr(mm(-40, 65, 48)), utfall=pr(mm(-27, 40, 59)), ranna=pr(mm(-12, 30, 22)), skal=pr(mm(-30, -30, 18))),
                bild=dict(skivmitt=pr(PL_C)))
    json.dump(spar, open(os.path.join(OUT, '%04d.json' % round(FILM_T * FPS)), 'w'))

def cam03_ny(t):
    u = U(t); s = t - X03; SIDA = Vector((1, 0, 0)); MAL = Vector((0, -0.012, 0.028)); FRAM = Vector((0, -1, 0))
    def _sl(a_, b_, k_): return a_ if k_ <= 0 else (b_ if k_ >= 1 else a_.slerp(b_, k_))
    def _rikt(az, el): a_, e_ = math.radians(az), math.radians(el); return Vector((math.sin(a_) * math.cos(e_), -math.cos(a_) * math.cos(e_), math.sin(e_)))
    tb = Vector((0.010, SNITT_Y, 0.080)); lens = 85.0
    if V03 == 'MONT':
        h = sum((sim_at(TAU(t + d_))[1][HERO].translation for d_ in (-0.1, 0.0, 0.1)), Vector()) / 3
        k0 = sm(u, 0.0, 2.3); kd = sm(u, 1.6, 2.6)                               # sprangskissen snett framifran med en langsam akning, sedan nara medan svepet gar
        az = -38 + 20 * k0; el = 20 - 10 * k0; back = _rikt(az, el)
        D = 1.65 - 0.85 * kd; tgt = (PL_C + PL_W * 0.07 + Vector((0, 0, 0.05))).lerp(PL_C + Vector((0.005, 0, 0.02)), kd)
        kin = sm(u, 3.0, 3.7) * (1 - sm(u, 4.5, 5.0))                            # in mot fickan medan noten plockas och lyfts, ut igen infor fallet
        tgt = tgt.lerp(tgt.lerp(h, 0.55), kin); D = D * (1 - kin) + 0.52 * kin
        sv = sm(u, 4.6, DYK - 0.02); back = _sl(back, SIDA, sv); D = D * (1 - sv) + 0.64 * sv; tgt = tgt.lerp(MAL, sv)
        fs0 = (11.0 - 3.0 * kin) * (1 - sv) + 4.0 * sv
    else:                 # SIM: stilla rakt framifran (ritningen) med en langsam inakning, sedan ner mot skalen
        sv = sm(u, 4.0, DYK - 0.02); back = _sl(FRAM, SIDA, sv); D = (0.80 - 0.07 * sm(u, 0, 3.9)) * (1 - sv) + 0.64 * sv
        tgt = Vector((0.012, SNITT_Y, 0.076)).lerp(MAL, sv); fs0 = 11.0 - 7.0 * sv
    b = sm(s, 8.8, 9.1); w = sm(s, 8.82, 9.08)
    eye = (tgt + back * D).lerp(P3 + Vector((0, 0, HUP(s))), b)
    fs = -back; f_ = _sl(fs, Vector((0, 0, -1)), w)
    us = (Vector((0, 0, 1)) - fs * fs.z).normalized(); y_ = YAW(s); uh = us.lerp(Vector((-math.sin(y_), math.cos(y_), 0)), w).normalized(); rt_ = f_.cross(uh).normalized(); up_ = rt_.cross(f_)
    CAM.location = eye; CAM.rotation_euler = Matrix((rt_, up_, -f_)).transposed().to_euler()
    golv = min(2.0, (eye.z - P3.z) / max(-f_.z, 1e-3)); cam_d.lens = lens if s < 8.86 else LENS_G(s); cam_d.dof.aperture_fstop = fs0 + 1.6 * b
    cam_d.dof.focus_distance = max(0.02, (tgt - eye).length * (1 - w) + golv * w)
    if V03 == 'SIM' and PASS == 'linje': _linje()
print('PLOCK_03', V03, PASS, 'X03', X03, flush=True)
