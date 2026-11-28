"""Markyta (D): kullig gräsmatta i samma gröna som gräset, slumpade grå stenar, kanterna som tunnas ut mot mattan."""
import sys, numpy as np, trimesh, shapely
from shapely.geometry import Point, Polygon, box as sbox
from shapely.ops import unary_union
exec(open('mark.py').read().split('CUT = cutouts()')[0])
SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 11
rng = np.random.default_rng(SEED)
FEATHER = 14.0          # kanten tunnas ut över så här många mm
EDGE_T = 0.4            # tjocklek ytterst (två lager)
# ytterform: organisk, slutar 4-14 mm innanför plattans kanter; mot huset går den förbi (ingen uttunning där)
ang = np.linspace(0, 2 * np.pi, 90, endpoint=False)
cx, cy, rx, ry = 0.0, -80.0, 104.0, 104.0
rad = 1 + 0.05 * np.sin(3 * ang + 1.0) + 0.04 * np.sin(5 * ang + 2.0) + 0.03 * np.sin(8 * ang + 0.5)
blobp = Polygon(np.c_[cx + rx * rad * np.cos(ang), cy + ry * rad * np.sin(ang)])
shape = blobp.intersection(sbox(-106, -166, 106, 60)).union(sbox(-100, -40, 100, 60).intersection(blobp.buffer(30)))
shape = shape.intersection(sbox(-106, -166, 106, 60)).buffer(6).buffer(-6)
shape_c = shape.intersection(sbox(X0, Y0, X1, Y1))
def wfeather(XX, YY):
    d = shapely.distance(shapely.points(XX.ravel(), YY.ravel()), shape.exterior).reshape(XX.shape)
    inside = shapely.contains_xy(shape, XX.ravel(), YY.ravel()).reshape(XX.shape)
    t = np.clip(d / FEATHER, 0, 1) * inside
    return t * t * (3 - 2 * t)
# kullar
hills = []
while len(hills) < 16:
    x, y = rng.uniform(-100, 100), rng.uniform(-160, -10)
    if -45 < x < 45 and y > -60: continue
    hills.append((x, y, rng.uniform(12, 26), rng.uniform(3.0, 7.5)))
def terrain(XX, YY):
    h = 1.6 + noise(XX, YY, 8, 1.4, SEED) + 0.35 * np.sin(XX * 0.9 + 1) * np.sin(YY * 0.8)
    for x, y, s, hh in hills: h = h + hh * np.exp(-((XX - x) ** 2 + (YY - y) ** 2) / (2 * s * s))
    # lugnare framför luckan och närmast lådorna (ekorren ska komma fram)
    calm = np.exp(-(((XX - 0) / 30) ** 2 + ((YY + 56) / 16) ** 2))
    h = h * (1 - 0.6 * calm)
    return EDGE_T + (h - EDGE_T).clip(0) * wfeather(XX, YY)
cache = {}
def f(XX, YY):
    return terrain(XX, YY)
mark = hf_solid(f, 1.0)
mark = I(mark, ext(shape_c, 40).apply_translation([0, 0, -5]))
mark = D(mark, cutouts())
# stenar: slumpade konvexa block, tillplattade och vridna, delvis nedsänkta
stones = []
tries = 0
placed = []
while len(stones) < 85 and tries < 4000:
    tries += 1
    x, y = rng.uniform(X0, X1), rng.uniform(Y0, Y1)
    r = float(rng.choice([rng.uniform(1.2, 2.5), rng.uniform(2.5, 4.5), rng.uniform(4.5, 8.5)], p=None))
    if not ok_xy(x, y, r + 1.5): continue
    if not shape_c.buffer(-(r + 6)).contains(Point(x, y)): continue
    if any((x - a) ** 2 + (y - b) ** 2 < (r + c + 0.8) ** 2 for a, b, c in placed): continue
    pts = rng.normal(size=(18, 3)); pts /= np.linalg.norm(pts, axis=1)[:, None]
    pts *= rng.uniform(0.75, 1.0, (18, 1)); pts *= [r, r * rng.uniform(0.6, 1.0), r * rng.uniform(0.35, 0.6)]
    s = trimesh.convex.convex_hull(pts)
    s.apply_transform(trimesh.transformations.rotation_matrix(rng.uniform(0, 6.28), [0, 0, 1]))
    z = float(terrain(np.array([[x]]), np.array([[y]]))[0, 0])
    s.apply_translation([x, y, z - s.bounds[1][2] * 0.35])
    s = D(s, [box(-200, 200, -300, 100, -10, 0.0)])          # inget under mattans yta
    if s.is_empty or s.volume < 1: continue
    stones.append(s); placed.append((x, y, r))
sten = U(stones)
gron = D(mark, [sten])
print('stenar', len(stones), 'grön', round(gron.volume), gron.is_watertight, 'grå', round(sten.volume), sten.is_watertight, 'höjd', round(mark.bounds[1][2], 1))
gron.export('mark_D_gron.stl'); sten.export('mark_D_gra.stl')
