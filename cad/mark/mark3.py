"""Markyta, fem varianter: mjuka former, grästuvor, imperfektioner, grå stenar. Samma gröna som gräset + grått."""
import sys, pickle, numpy as np, trimesh, shapely
from shapely.geometry import Point, Polygon, LineString, box as sbox
exec(open('mark.py').read().split('CUT = cutouts()')[0])
FEATHER, EDGE_T = 14.0, 0.4
ang = np.linspace(0, 2 * np.pi, 90, endpoint=False)
rad = 1 + 0.05 * np.sin(3 * ang + 1.0) + 0.04 * np.sin(5 * ang + 2.0) + 0.03 * np.sin(8 * ang + 0.5)
blobp = Polygon(np.c_[104 * rad * np.cos(ang), -80 + 104 * rad * np.sin(ang)])
shape = blobp.intersection(sbox(-106, -166, 106, 60)).union(sbox(-100, -40, 100, 60).intersection(blobp.buffer(30)))
shape = shape.intersection(sbox(-106, -166, 106, 60)).buffer(6).buffer(-6)
shape_c = shape.intersection(sbox(X0, Y0, X1, Y1))
def wfeather(XX, YY):
    d = shapely.distance(shapely.points(XX.ravel(), YY.ravel()), shape.exterior).reshape(XX.shape)
    inside = shapely.contains_xy(shape, XX.ravel(), YY.ravel()).reshape(XX.shape)
    t = np.clip(d / FEATHER, 0, 1) * inside; return t * t * (3 - 2 * t)
def gauss(XX, YY, x, y, sx, sy, h): return h * np.exp(-((XX - x) ** 2 / (2 * sx * sx) + (YY - y) ** 2 / (2 * sy * sy)))
def make(cfg, seed):
    rng = np.random.default_rng(seed)
    dents = [(rng.uniform(-100, 100), rng.uniform(-160, -10), rng.uniform(2, 5), rng.uniform(-0.8, 0.8)) for _ in range(cfg['imperf'])]
    def terrain(XX, YY):
        h = cfg['base'] + noise(XX, YY, 8, cfg['wave'], seed)
        h = h + 0.25 * np.sin(XX * 1.7 + 0.3) * np.sin(YY * 1.5 + 1.1)            # finstruktur
        for x, y, s, a in dents: h = h + gauss(XX, YY, x, y, s, s, a)           # små gropar och bulor
        for x, y, sx, sy, hh in cfg['hills']: h = h + gauss(XX, YY, x, y, sx, sy, hh)
        calm = np.exp(-((XX / 30) ** 2 + ((YY + 56) / 16) ** 2)); h = h * (1 - 0.5 * calm)
        return EDGE_T + (h - EDGE_T).clip(0) * wfeather(XX, YY)
    z_at = lambda x, y: float(terrain(np.array([[float(x)]]), np.array([[float(y)]]))[0, 0])
    mark = I(hf_solid(terrain, 1.0), ext(shape_c, 40).apply_translation([0, 0, -5]))
    mark = D(mark, cutouts())
    placed, stones = [], []
    def add_stone(x, y, r, embed=0.35):
        if not ok_xy(x, y, r + 1.5) or not shape_c.buffer(-(r + 5)).contains(Point(x, y)): return False
        if any((x - a) ** 2 + (y - b) ** 2 < (r + c + 0.6) ** 2 for a, b, c in placed): return False
        pts = rng.normal(size=(18, 3)); pts /= np.linalg.norm(pts, axis=1)[:, None]
        pts *= rng.uniform(0.75, 1.0, (18, 1)); pts *= [r, r * rng.uniform(0.6, 1.0), r * rng.uniform(0.35, 0.65)]
        s = trimesh.convex.convex_hull(pts); s.apply_transform(trimesh.transformations.rotation_matrix(rng.uniform(0, 6.28), [0, 0, 1]))
        s.apply_translation([x, y, z_at(x, y) - s.bounds[1][2] * embed]); s = D(s, [box(-300, 300, -300, 300, -10, 0.0)])
        if s.is_empty or s.volume < 0.5: return False
        stones.append(s); placed.append((x, y, r)); return True
    for spec in cfg['stones']: spec(add_stone, rng)
    tufts = []
    for k in range(cfg['tufts'] * 6):
        if len(tufts) >= cfg['tufts']: break
        x, y = cfg['tuft_xy'](rng)
        if not ok_xy(x, y, 4) or not shape_c.buffer(-8).contains(Point(x, y)): continue
        if any((x - a) ** 2 + (y - b) ** 2 < (c + 2) ** 2 for a, b, c in placed): continue
        if abs(x) < 22 and -75 < y < -46: continue
        t = tuft(x, y, rng.uniform(2.5, 5.0), rng.uniform(1.0, 2.6), int(rng.integers(5, 10)), int(rng.integers(1e6))); t.apply_translation([0, 0, z_at(x, y) - 0.9]); tufts.append(t)
    sten = U(stones) if stones else None
    gron = trimesh.util.concatenate([mark] + tufts)
    return gron, sten, len(stones), len(tufts)
def scatter(n, rmin, rmax, area=lambda r: (r.uniform(X0, X1), r.uniform(Y0, Y1))):
    def f(add, r):
        c = 0
        for _ in range(n * 30):
            if c >= n: break
            x, y = area(r); c += add(x, y, r.uniform(rmin, rmax))
    return f
def band(n, rmin, rmax, p0, p1, width):
    def f(add, r):
        c = 0
        for _ in range(n * 40):
            if c >= n: break
            t = r.uniform(0, 1); x = p0[0] + t * (p1[0] - p0[0]); y = p0[1] + t * (p1[1] - p0[1])
            x += r.normal(0, width); y += r.normal(0, width * 0.6); c += add(x, y, r.uniform(rmin, rmax))
    return f
def cluster(n, rmin, rmax, cx, cy, spread):
    return scatter(n, rmin, rmax, area=lambda r: (r.normal(cx, spread), r.normal(cy, spread)))
def big(x, y, r):
    return lambda add, rng: add(x, y, r, 0.25)
anywhere = lambda r: (r.uniform(X0, X1), r.uniform(Y0, Y1))
edges = lambda r: (r.choice([r.uniform(X0 + 10, X0 + 40), r.uniform(X1 - 40, X1 - 10), r.uniform(X0, X1)]), r.choice([r.uniform(-30, -8), r.uniform(Y0 + 10, Y0 + 40), r.uniform(Y0, Y1)]))
V = {
 '1': dict(name='Låg och jämn', base=1.3, wave=0.7, imperf=40, hills=[(-80, -140, 22, 18, 3.5)],
           stones=[scatter(22, 1.2, 4.0)], tufts=25, tuft_xy=anywhere),
 '2': dict(name='Två mjuka kullar', base=1.2, wave=0.6, imperf=30, hills=[(-78, -30, 20, 16, 6.0), (70, -130, 26, 20, 5.0)],
           stones=[cluster(10, 1.2, 3.5, -60, -50, 10), cluster(12, 1.2, 4.0, 50, -112, 12), scatter(8, 1.2, 3.0)], tufts=30,
           tuft_xy=lambda r: r.choice([(r.normal(-78, 14), r.normal(-30, 10)), (r.normal(70, 18), r.normal(-130, 14)), anywhere(r)])),
 '3': dict(name='Stenstråk', base=1.3, wave=0.7, imperf=30, hills=[],
           stones=[band(45, 1.2, 4.5, (-100, -40), (100, -160), 5)], tufts=30,
           tuft_xy=lambda r: (lambda t: (-100 + 200 * t + r.normal(0, 9), -40 - 120 * t + r.normal(0, 7)))(r.uniform(0, 1))),
 '4': dict(name='Tuvig äng', base=1.4, wave=0.9, imperf=90, hills=[(30, -120, 30, 24, 2.0)],
           stones=[scatter(10, 1.0, 2.5)], tufts=75, tuft_xy=anywhere),
 '5': dict(name='Stor sten', base=1.3, wave=0.7, imperf=35, hills=[(65, -110, 24, 22, 3.0)],
           stones=[big(65, -108, 15), cluster(14, 1.2, 3.5, 65, -108, 20), scatter(6, 1.2, 2.5)], tufts=30,
           tuft_xy=lambda r: r.choice([(r.normal(65, 22), r.normal(-108, 20)), edges(r)])),
}
out = {}
for k, cfg in V.items():
    g, s, ns, nt = make(cfg, 100 + int(k))
    out[k] = dict(name=cfg['name'], gron=(g.vertices, g.faces), sten=(s.vertices, s.faces) if s is not None else None)
    print(k, cfg['name'], 'stenar', ns, 'tuvor', nt, 'max höjd', round(g.bounds[1][2], 1))
pickle.dump(out, open('mark5.pkl', 'wb'))
