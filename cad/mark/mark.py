import json, numpy as np, trimesh
_ex = trimesh.creation.extrude_polygon
def ext(poly, h):
    gs = getattr(poly, 'geoms', [poly]); ms = [_ex(g, h) for g in gs if g.area > 0.05]
    return trimesh.util.concatenate(ms) if len(ms) > 1 else ms[0]

from shapely.geometry import Point, Polygon, box as sbox, LineString
from shapely.ops import unary_union
rng = np.random.default_rng(7)
U = lambda ms: trimesh.boolean.union(ms, engine='manifold')
D = lambda a, bs: trimesh.boolean.difference([a] + bs, engine='manifold')
I = lambda a, b: trimesh.boolean.intersection([a, b], engine='manifold')
X0, X1, Y0, Y1 = -110.0, 110.0, -170.0, -0.4
def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b
def hf_solid(f, step=1.0, z0=0.0):
    xs = np.arange(X0, X1 + 1e-6, step); ys = np.arange(Y0, Y1 + 1e-6, step); ys[-1] = Y1
    XX, YY = np.meshgrid(xs, ys); ZZ = np.maximum(f(XX, YY), 0.4)
    nx, ny = len(xs), len(ys)
    top = np.c_[XX.ravel(), YY.ravel(), ZZ.ravel()]; bot = np.c_[XX.ravel(), YY.ravel(), np.full(XX.size, z0)]
    V = np.vstack([top, bot]); N = nx * ny; idx = lambda i, j: j * nx + i
    F = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a, b, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)
            F += [[a, b, c], [a, c, d], [N + a, N + c, N + b], [N + a, N + d, N + c]]
    ring = [idx(i, 0) for i in range(nx)] + [idx(nx - 1, j) for j in range(1, ny)] + [idx(i, ny - 1) for i in range(nx - 2, -1, -1)] + [idx(0, j) for j in range(ny - 2, 0, -1)]
    for k in range(len(ring)):
        a, b = ring[k], ring[(k + 1) % len(ring)]
        F += [[a, N + a, N + b], [a, N + b, b]]
    m = trimesh.Trimesh(V, np.array(F), process=True)
    if m.volume < 0: m.invert()
    trimesh.repair.fix_normals(m); return m
def cutouts():
    c = [box(-40.4, 40.4, -46.4, 1, -1, 30),            # Lennart-lådan
         box(39.6, 74.4, -22.9, 1, -1, 50),            # brevlådan
         box(-90, 90, -4.5, 1, -1, 30) if False else box(-88.0, -84.5, -4.4, 1, -1, 30), box(84.5, 88.0, -4.4, 1, -1, 30)]   # hörnbrädorna
    return c
def noise(XX, YY, k, amp, seed):
    r = np.random.default_rng(seed); z = np.zeros_like(XX)
    for _ in range(k):
        fx, fy = r.uniform(0.02, 0.09, 2); ph = r.uniform(0, 6.3, 2)
        z += np.sin(XX * fx + ph[0]) * np.cos(YY * fy + ph[1])
    return z / k * amp
def bumps(XX, YY, pts, sigma, h):
    z = np.zeros_like(XX)
    for (x, y), s, hh in zip(pts, sigma, h): z += hh * np.exp(-((XX - x) ** 2 + (YY - y) ** 2) / (2 * s * s))
    return z
def ok_xy(x, y, m=3):
    if -40 - m < x < 40 + m and y > -46 - m: return False
    if 39.6 - m < x < 74.4 + m and y > -22.9 - m: return False
    if y > -6 - m and abs(x) > 82: return False
    return X0 + m < x < X1 - m and Y0 + m < y < Y1 - m
def tuft(x, y, h, r, n=7, seed=0):
    rr = np.random.default_rng(seed); out = []
    for _ in range(n):
        a = rr.uniform(0, 6.28); d = rr.uniform(0, r)
        c = trimesh.creation.cone(radius=rr.uniform(0.9, 1.4), height=h * rr.uniform(0.6, 1.0), sections=6)
        tilt = trimesh.transformations.rotation_matrix(rr.uniform(-0.35, 0.35), [np.cos(a + 1.57), np.sin(a + 1.57), 0])
        c.apply_transform(tilt); c.apply_translation([x + d * np.cos(a), y + d * np.sin(a), 0.5]); out.append(c)
    return trimesh.util.concatenate(out)
def stone(poly, z0, h, seed):
    """flat rundad sten: extruderad polygon med avfasad topp"""
    m = ext(poly.buffer(-0.6), h - 0.6); m.apply_translation([0, 0, z0])
    t = ext(poly.buffer(-1.2), 0.6); t.apply_translation([0, 0, z0 + h - 0.6])
    b = ext(poly, h - 0.9); b.apply_translation([0, 0, z0])
    return U([b, m, t])
def blob(cx, cy, r, seed, n=9, irr=0.25):
    rr = np.random.default_rng(seed); a = np.sort(rr.uniform(0, 6.28, n)); rad = r * (1 + rr.uniform(-irr, irr, n))
    return Polygon(np.c_[cx + rad * np.cos(a), cy + rad * np.sin(a)]).buffer(r * 0.25).buffer(-r * 0.2)
CUT = cutouts()
OUT = {}
# ================= A: sommaräng =================
def A():
    f = lambda XX, YY: 1.8 + noise(XX, YY, 6, 1.6, 1) + 0.5 * np.sin(XX * 0.6) * np.sin(YY * 0.55)
    g = D(hf_solid(f), CUT)
    tf, fl_w, fl_y = [], [], []
    pts = []
    while len(pts) < 55:
        x, y = rng.uniform(X0, X1), rng.uniform(Y0, Y1)
        if ok_xy(x, y, 5) and not (-18 < x < 18 and y < -46): pts.append((x, y))
    for k, (x, y) in enumerate(pts):
        t = tuft(x, y, rng.uniform(4, 8), rng.uniform(1.5, 3.5), int(rng.integers(6, 11)), k); t.apply_translation([0, 0, f(np.array(x), np.array(y)) - 0.8]); tf.append(t)
    for k in range(70):
        x, y = rng.uniform(X0, X1), rng.uniform(Y0, Y1)
        if not ok_xy(x, y, 4) or (-18 < x < 18 and y < -46): continue
        z = f(np.array(x), np.array(y))
        s = trimesh.creation.icosphere(1, radius=rng.uniform(1.0, 1.6)); s.apply_scale([1, 1, 0.6]); s.apply_translation([x, y, z + 0.6])
        (fl_w if k % 3 else fl_y).append(s)
    return dict(m_gron=g, m_tuvor=trimesh.util.concatenate(tf), m_vit=trimesh.util.concatenate(fl_w), m_gul=trimesh.util.concatenate(fl_y))
# ================= B: grusgång och stenplattor =================
def B():
    lawn = D(box(X0, X1, Y0, Y1, 0, 2.0), CUT)
    path = sbox(-16, Y0, 16, -46).union(Point(0, -46).buffer(0.01))
    yard = sbox(-60, -66, 90, -0.4).difference(sbox(-40.4, -46.4, 40.4, 1)).difference(sbox(39.6, -22.9, 74.4, 1))   # grusplan framför lådorna
    yard = yard.intersection(sbox(-58, -66, 88, -6))
    grus2d = unary_union([path, yard]).buffer(2, join_style=2).buffer(-2, join_style=2)
    lawn = D(lawn, [ext(grus2d, 5).apply_translation([0, 0, -1])])
    # grus: tunt lager 1,2 mm med små kulor
    grus = ext(grus2d, 1.2)
    kul = []
    for k in range(1600):
        x, y = rng.uniform(-60, 90), rng.uniform(Y0, -1)
        if grus2d.contains(Point(x, y)):
            s = trimesh.creation.icosphere(0, radius=rng.uniform(0.6, 1.0)); s.apply_translation([x, y, 1.2]); kul.append(s)
    grus = trimesh.util.concatenate([grus] + kul)
    # stenplattor i gången
    plat = []
    for k, y in enumerate(np.arange(-160, -52, 13.5)):
        plat.append(stone(sbox(-11, y, 11, y + 10.5).buffer(0.8, join_style=1), 0, 2.6, k))
    # kantsten längs gången och grusplanen
    edge = grus2d.buffer(1.4, join_style=2).difference(grus2d).difference(sbox(X0 - 1, Y0 - 1, X1 + 1, Y0 + 0.01))
    edge = edge.difference(sbox(-40.4, -46.4, 40.4, 1)).difference(sbox(39.6, -22.9, 74.4, 1)).intersection(sbox(X0, Y0, X1, -0.4))
    kant = ext(edge, 3.0)
    return dict(m_gron=lawn, m_gra=U([trimesh.util.concatenate(plat), kant]), m_grus=grus)
# ================= C: berghäll i skogsglänta =================
def C():
    rocks = [(-70, -120, 34, 9, 3), (55, -95, 26, 7, 4), (-85, -35, 18, 6, 5), (95, -150, 16, 5, 6), (5, -150, 12, 4, 8)]
    f_moss = lambda XX, YY: 2.2 + noise(XX, YY, 7, 2.2, 3) + 0.6 * np.sin(XX * 1.3) * np.sin(YY * 1.1)
    moss = D(hf_solid(f_moss), CUT)
    rk = []
    for cx, cy, r, h, sd in rocks:
        poly = blob(cx, cy, r, sd, 11, 0.3)
        def fr(XX, YY, cx=cx, cy=cy, r=r, h=h):
            d = np.sqrt(((XX - cx) / (r * 1.05)) ** 2 + ((YY - cy) / (r * 1.05)) ** 2)
            return np.where(d < 1, h * np.sqrt(np.clip(1 - d ** 2, 0, 1)) + 1.5 + 0.5 * np.sin(XX * 0.4) * np.cos(YY * 0.35), 0.4)
        hs = hf_solid(fr, 0.8)
        rk.append(I(hs, ext(poly, 30).apply_translation([0, 0, -1])))
    # smågrus och stenar
    peb = []
    for k in range(40):
        x, y = rng.uniform(X0, X1), rng.uniform(Y0, Y1)
        if not ok_xy(x, y, 4): continue
        s = trimesh.creation.icosphere(1, radius=rng.uniform(1.5, 3.5)); s.apply_scale([1, rng.uniform(0.6, 1), 0.5]); s.apply_translation([x, y, f_moss(np.array(x), np.array(y)) - 0.3]); peb.append(s)
    # ormbunkar/tuvor i kanterna och en stubbe
    tf = []
    for k in range(18):
        x = rng.choice([rng.uniform(X0 + 5, X0 + 25), rng.uniform(X1 - 25, X1 - 5)]); y = rng.uniform(Y0 + 5, -10)
        if not ok_xy(x, y, 5): continue
        t = tuft(x, y, rng.uniform(6, 10), 3.5, 12, 100 + k); t.apply_translation([0, 0, 1.5]); tf.append(t)
    stub = U([trimesh.creation.cylinder(radius=6, height=9, sections=24).apply_translation([88, -100, 4.5]),
              trimesh.creation.cylinder(radius=7.2, height=2.5, sections=24).apply_translation([88, -100, 1.25])])
    return dict(m_gron=moss, m_gra=U(rk + [trimesh.util.concatenate(peb)]) if False else trimesh.util.concatenate(rk + peb), m_tuvor=trimesh.util.concatenate(tf), m_brun=stub)
for name, fn in (('A', A), ('B', B), ('C', C)):
    OUT[name] = fn(); print(name, {k: (round(v.volume), v.is_watertight) for k, v in OUT[name].items()})
import pickle; pickle.dump({n: {k: (v.vertices, v.faces) for k, v in d.items()} for n, d in OUT.items()}, open('mark.pkl', 'wb'))
