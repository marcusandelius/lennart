import pickle
exec(open('mark3.py').read().split('out = {}')[0])
exec(open('bush.py').read())
cfg = dict(name='Buskar', base=1.3, wave=0.7, imperf=35, hills=[(-80, -25, 22, 16, 3.0), (85, -40, 18, 16, 2.5), (-75, -150, 22, 18, 2.5)],
           stones=[cluster(8, 1.2, 3.5, -55, -70, 12), cluster(8, 1.2, 3.5, 70, -75, 12), scatter(10, 1.2, 3.0)], tufts=25, tuft_xy=anywhere)
g, s, ns, nt = make(cfg, 106)
rng = np.random.default_rng(6)
spots = [(-90, -18, 13, 16), (-66, -20, 9, 11), (-88, -42, 9, 10), (93, -32, 11, 14), (80, -16, 7, 9), (-82, -148, 12, 13), (90, -150, 10, 11), (60, -158, 6, 7)]
# höjden under buskarna: läs ur markens yta med strålar
bs = []
for k, (x, y, r, h) in enumerate(spots):
    hit = g.ray.intersects_location([[x, y, 60]], [[0, 0, -1]])[0]
    z = hit[:, 2].max() if len(hit) else 0.4
    bs.append(bush(x, y, z - 0.6, r, h, 50 + k))
buskar = trimesh.util.concatenate(bs)
out = {'6': dict(name=cfg['name'], gron=(g.vertices, g.faces), sten=(s.vertices, s.faces), busk=(buskar.vertices, buskar.faces))}
print('6 buskar', len(bs), 'stenar', ns, 'tuvor', nt, 'max', round(max(g.bounds[1][2], buskar.bounds[1][2]), 1))
pickle.dump(out, open('mark6.pkl', 'wb'))
