# Projekt Lennart - nötterna i 0.3 (plockskivan): kör doseringens egen simulering (cad/plockskiva/sim, MuJoCo) över ett servoslag och sparar alla nötters lägen.
# Kör:  python3 film/verktyg/plock_sim.py <sim-mappen (cad/plockskiva/sim på grenen claude/eloquent-bohr-2hy6eb)> <ut.json> [frö] [antal nötter]
# Samma inställningar som körningarna med den nya rännan (resultat_ny_ranna.jsonl): friktion 0,5, omröraren, nötter 16-20 mm långa (14-17,5 mm breda).
# Tillägg för filmen: skålens botten (z = 3,0 mm, ur husmodellen) och väggar, så att nöten landar i skålen. Servot: vila, vickning 40 grader i botten, slaget 180 -> 66 grader på 0,9 s, vila.
import sys, os, json, numpy as np
SIM = os.path.abspath(sys.argv[1]); sys.path.insert(0, SIM); os.chdir(SIM)
import mujoco, plocksim, plock as K
OUT = os.path.abspath(sys.argv[2]); SEED = int(sys.argv[3]) if len(sys.argv) > 3 else 1; N = int(sys.argv[4]) if len(sys.argv) > 4 else 60
_sp = K.static_pieces
def static_med_skal(chute=True):   # skålen som fem lådor (mm): botten och fyra väggar
    def box(x0, x1, y0, y1, z0, z1): return np.array([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    return _sp(chute) + [box(-38, 38, -44, -1, -2, 3.0), box(-40, -38, -46, 0, 0, 28), box(38, 40, -46, 0, 0, 28), box(-40, 40, -46, -44, 0, 28)]
plocksim.K.static_pieces = static_med_skal
KW = dict(mu=0.5, agit=[-15, 15, 46, 92, 4, 90, 15.0], sizes=[14.0, 17.5, 16.0, 20.0])
if os.environ.get('LENNART_OMRORARE', '0') != '1': KW.pop('agit')   # 27/11: Marcus anvander inte omroraren (det blev battre utan i hans prov)
m, nl, st, dc = plocksim.build(N, SEED, **KW); d = mujoco.MjData(m); dt = m.opt.timestep
bid = [m.body("n%d" % i).id for i in range(N)]; jq = m.joint("dj").qposadr[0]; PICK, EXIT = np.pi, float(K.QX)
d.qpos[jq] = PICK; FR = []; REC = 10    # 100 bilder per sekund
def sim(T, a, b=None, rec=True):
    n_ = int(round(T / dt))
    for k in range(n_):
        x = (k + 1) / n_; x = 3 * x * x - 2 * x ** 3; d.ctrl[0] = a if b is None else a + (b - a) * x; mujoco.mj_step(m, d)
        if rec and (len(FR) == 0 or (k + 1) % REC == 0):
            FR.append([round(float(d.qpos[jq]), 5)] + [round(float(v), 3) for b_ in bid for v in d.xpos[b_] * 1000] + [round(float(v), 5) for b_ in bid for v in d.xquat[b_]])
sim(4.0, PICK, rec=False)                                  # nötterna faller ner i förrådet och lägger sig
PLAN = [('vila', 0.5, PICK, None), ('vicka', 0.35, PICK, PICK - np.radians(40)), ('vicka', 0.35, PICK - np.radians(40), PICK), ('vila', 0.3, PICK, None),
        ('slag', 0.9, PICK, EXIT), ('slapp', 1.6, EXIT, None)]
T0 = []; t = 0.0
for namn, T, a, b in PLAN: T0.append((namn, round(t, 3))); sim(T, a, b); t += T
P = np.array([f[1:1 + 3 * N] for f in FR]).reshape(len(FR), N, 3)
ute = [i for i in range(N) if P[-1, i, 1] < 0 and P[-1, i, 2] < 30]   # i skålen
print(json.dumps(dict(seed=SEED, n=N, bilder=len(FR), i_skalen=ute, faser=T0)))
json.dump(dict(fps=100, n=N, seed=SEED, kw=KW, faser=T0, storlek=[[round(float(v), 3) for v in s] for s in nl], i_skalen=ute, bilder=FR), open(OUT, 'w'))
