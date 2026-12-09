"""Snitt genom luckans framkant, före och efter, till avsnittet om luckan på sidan Om Lennart (2026-12-01).

Skär skålen, den gamla luckan (version 9), den nya luckan (version 12) och sargen vid x = -12 mm, ett plan rakt
genom framkanten mellan dräneringshålen, och skriver ut konturerna som SVG-banor i server/lucka_snitt.py.
Sedan 2026-12-09 även nya skålen med inbyggd sarg (SKAL3, LUCKA3), i ett utsnitt som börjar 4 mm högre,
eftersom väggen står högre.

Användning:
  python3 tools/lucka_snitt.py <mapp med stl/ och parts_from_html.json> <mapp med version 12-filerna> \
      <mapp med 07_skal_med_sarg_hus.stl från tools/skal_med_sarg.py>
Kräver trimesh.
"""
import base64, json, sys
from pathlib import Path
import numpy as np, trimesh

SRC, V12, NY = sys.argv[1], sys.argv[2], sys.argv[3]
TO_HOUSE = [2.0, -25.8, 28.2]
Y0, Z1, K = -53.0, 37.0, 10          # utsnittet: y från -53 mm, z ner från 37 mm, 10 enheter per mm

def part(name):
    p = next(x for x in json.load(open(f"{SRC}/parts_from_html.json")) if x["name"] == name)
    return trimesh.Trimesh(np.frombuffer(base64.b64decode(p["pos"]), np.float32).reshape(-1, 3),
                           np.frombuffer(base64.b64decode(p["idx"]), np.uint32).reshape(-1, 3))
def stl(f, t):
    m = trimesh.load(f); m.apply_translation(t); return m
def path(m, z1=Z1):
    s = m.section(plane_origin=[-12, 0, 0], plane_normal=[1, 0, 0])
    d = ""
    for e in s.discrete:
        if e[:, 1].min() > -27:      # bara det som syns i utsnittet
            continue
        d += "M" + " ".join(f"{(y - Y0) * K:.1f},{(z1 - z) * K:.1f}" for y, z in e[:, 1:3]) + "Z"
    return d
Z3 = 41.0                            # nya skålen: utsnittet börjar vid z 41 mm, väggens topp är 38,9 mm

P = {"skal": path(part("skal")),
     "gammal": path(stl(f"{SRC}/stl/08_lucka_svart.stl", TO_HOUSE)),
     "gammal_list": path(stl(f"{SRC}/stl/08_lucka_vit.stl", TO_HOUSE)),
     "ny": path(stl(f"{V12}/08_lucka_svart_v12.stl", TO_HOUSE)),
     "sarg": path(stl(f"{V12}/08d_sarg.stl", [0, 0, 19.0])),
     "skal3": path(trimesh.load(f"{NY}/07_skal_med_sarg_hus.stl"), Z3),
     "lucka3": path(stl(f"{V12}/08_lucka_svart_v12.stl", TO_HOUSE), Z3)}
out = Path(__file__).resolve().parent.parent / "server" / "lucka_snitt.py"
out.write_text('"""SVG-banor för snitten genom luckans framkant. Skapad av tools/lucka_snitt.py, ändra inte för hand."""\n'
               + "".join(f"{k.upper()} = {v!r}\n" for k, v in P.items()))
print(out, {k: len(v) for k, v in P.items()})
