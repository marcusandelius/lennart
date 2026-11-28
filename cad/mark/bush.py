import numpy as np, trimesh
def bush(x, y, z, r, h, seed):
    """Buske: klunga av tillplattade klot, 'lövverk' med små bulor. Samma gröna."""
    rr = np.random.default_rng(seed); parts = []
    n = int(rr.integers(7, 12))
    for k in range(n):
        a = rr.uniform(0, 6.28); d = rr.uniform(0, r * 0.55)
        rad = r * rr.uniform(0.45, 0.7)
        zc = z + rad * 0.55 + rr.uniform(0, h - rad * 1.1)
        s = trimesh.creation.icosphere(2, radius=rad)
        v = s.vertices; n_ = v / np.linalg.norm(v, axis=1)[:, None]
        s.vertices = v + n_ * rr.uniform(-0.25, 0.35, (len(v), 1)) * rad * 0.18     # ojämn yta
        s.apply_translation([x + d * np.cos(a), y + d * np.sin(a), zc]); parts.append(s)
    m = trimesh.boolean.union(parts, engine='manifold')
    m = trimesh.boolean.difference([m, trimesh.creation.box(extents=[400, 400, 20]).apply_translation([0, 0, z - 10 + 0.3])], engine='manifold')
    return m
