"""Nockbjälke: förstärkning under takets nock, mellan de två takhalvorna.

Taket består av två halvor som bara hålls ihop av två små fjärilsformade
nockkilar (model/patch5.py). Bjälken limmas på takets undersida över nocken:
en bred vinkel med mittrygg som binder ihop halvorna längs nästan hela taket.
Tre tvärbjälkar (hanbjälkar) i benens nederkant gör vinkeln till trianglar,
som i en takstol, så att halvorna inte kan glida isär eller vika sig.
De gamla kilarna sitter kvar. Bjälken har grunda urtag över dem, så att den
ligger plant även om kilarna sticker ut lite.

Måtten kommer från takets geometri i model/patch5.py (HANDOFF):
  takets undersida z = 240 − |x| · 80/85 (taklutning ca 43°), takskivan 6 mm,
  kilspår vid y = 40 och 110 mm, 26 × 13 mm, 3 mm djupa.

Användning:  python3 tools/nockbjalke.py nockbjalke.stl          (hel mittrygg)
             python3 tools/nockbjalke.py nockbjalke-latt.stl --latt  (mittstolpar vid tvärbjälkarna)
Kräver:      pip install manifold3d trimesh numpy matplotlib (matplotlib för texten)
Utskrift:    som den kommer ut, med nocken uppåt och mittryggen och benen mot bädden.
             Inget stödmaterial behövs: benens undersida lutar ca 43°.
Limning:     långsam tvåkomponents epoxi (30 min eller mer) på båda ytorna, slipade med
             korn 80–120 och avfettade. Fasen i nocken blir en limficka.
Råd från Fable (2026-11-28): skriv ut med nocken uppåt, 0,2 mm lager, 4 väggar,
5 topp- och bottenlager, 40 % gyroid, brätte 5 mm, sömmen mot en gavelände.
"""

import math
import sys

import numpy as np
import trimesh
from manifold3d import CrossSection, FillRule, Manifold

HW, PEAK = 85.0, 240.0
K = 80 / 85                                   # takets lutning
COS = HW / math.hypot(HW, 80)
zu = lambda x: PEAK - abs(x) * K              # takets undersida

LEG_X = 40.0          # benens utbredning åt var sida om nocken (mm, vågrätt), ger ca 55 mm limyta per sida
LEG_T = 3.0 / COS     # benens tjocklek, 3 mm vinkelrätt mot taket
RIB = 1.6             # halva mittryggens tjocklek
Y0, Y1 = 28.0, 140.0  # bjälkens längd längs nocken, mellan kamerafästet och bakre gaveln [verifiera]
KEYS_Y = (40.0, 110.0)
POCKET_DEPTH = 1.0    # urtag över de gamla kilarna
POCKET_MARGIN = 1.0   # urtaget är så här mycket större än kilen runt om
TIE_W, TIE_T = 8.0, 3.0   # tvärbjälkarnas bredd längs nocken och tjocklek
FOOT = 3.0            # plan fot längs benens nederkant, så att de inte börjar som en knivsegg mot bädden
APEX_CUT = 2.0
LABEL_H, LABEL_DEPTH = 5.0, 0.6   # graverad text FRAM/BAK: höjd och djup
RIB_POSTS = "--latt" in sys.argv   # lätt variant: mittryggen bara som stolpar vid tvärbjälkarna        # nocken fasas av så mycket (mm, lodrätt), så att bjälken inte rider på takets innernock


def ccw(pts):
    a = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))
    return pts if a > 0 else pts[::-1]


def xz_prism(pts, y0, y1):
    return CrossSection([ccw(pts)]).extrude(y1 - y0).rotate([90, 0, 0]).translate([0, y1, 0])


def bowtie(shrink=0.0):
    w0, w1, L = 3.0 - shrink, 6.5 - shrink, 13.0 - shrink
    return [(-L, -w1), (0, -w0), (L, -w1), (L, w1), (0, w0), (-L, w1)]


def key_solid(yc, shrink=0.06, depth=3.0, below=0.0):
    """Samma kil som i model/patch5.py: 0,06 mm mindre än spåret, för presspassning."""
    pl = CrossSection([ccw([(x, y + yc) for x, y in bowtie(shrink)])]).extrude(400).translate([0, 0, -100])
    band = xz_prism([(-20, zu(20) - below), (0, zu(0) - below), (20, zu(20) - below),
                     (20, zu(20) + depth - shrink), (0, zu(0) + depth - shrink), (-20, zu(20) + depth - shrink)], -50, 250)
    return pl ^ band


def text_solid(text: str, height: float, depth: float) -> Manifold:
    """Text som solid, centrerad kring origo, spegelvänd så att den läses rätt underifrån."""
    from matplotlib.font_manager import FontProperties
    from matplotlib.textpath import TextPath

    path = TextPath((0, 0), text, size=height, prop=FontProperties(family="DejaVu Sans", weight="bold"))
    polys = [np.array(p) for p in path.to_polygons() if len(p) >= 3]
    xs = np.concatenate([p[:, 0] for p in polys]); ys = np.concatenate([p[:, 1] for p in polys])
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    polys = [np.c_[-(p[:, 0] - cx), p[:, 1] - cy] for p in polys]   # spegla i x
    return CrossSection(polys, FillRule.EvenOdd).extrude(depth)


def beam() -> Manifold:
    z_bed = zu(LEG_X) - LEG_T                 # benens nedre kant blir bädden
    xc = APEX_CUT / K                         # där fasen möter takets undersida
    xf = LEG_X - FOOT
    legs = [(-LEG_X, zu(LEG_X)), (-xc, PEAK - APEX_CUT), (xc, PEAK - APEX_CUT), (LEG_X, zu(LEG_X)),
            (LEG_X, z_bed), (xf, z_bed), (xf, zu(xf) - LEG_T), (0, PEAK - LEG_T),
            (-xf, zu(xf) - LEG_T), (-xf, z_bed), (-LEG_X, z_bed)]
    rib = [(-RIB, z_bed), (RIB, z_bed), (RIB, zu(RIB) - LEG_T + 0.5), (-RIB, zu(RIB) - LEG_T + 0.5)]
    b = xz_prism(legs, Y0, Y1)
    # tvärbjälkar i benens nederkant: i båda ändar och i mitten
    tie = [(-LEG_X, z_bed), (LEG_X, z_bed), (LEG_X, z_bed + TIE_T), (-LEG_X, z_bed + TIE_T)]
    mid = (Y0 + Y1) / 2
    ties = (Y0, mid - TIE_W / 2, Y1 - TIE_W)
    for y0 in ties:
        b += xz_prism(tie, y0, y0 + TIE_W)
    if RIB_POSTS:
        for y0 in ties:                       # mittstolpar, en vid varje tvärbjälke
            b += xz_prism(rib, y0, y0 + TIE_W)
    else:
        b += xz_prism(rib, Y0, Y1)            # hel mittrygg
    for yc in KEYS_Y:
        # urtag i bjälkens ovansida, där de gamla kilarna sitter
        b -= key_solid(yc, shrink=-POCKET_MARGIN, depth=0.5, below=POCKET_DEPTH)
    # FRAM på främre tvärbjälken och BAK på bakre, graverat i undersidan
    for word, y0 in (("FRAM", ties[0]), ("BAK", ties[-1])):
        b -= text_solid(word, LABEL_H, LABEL_DEPTH + 0.01).translate([0, y0 + TIE_W / 2, z_bed - 0.01])
    return b.translate([0, 0, -z_bed])         # bädden vid z = 0


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out = args[0] if args else "nockbjalke.stl"
    m = beam().to_mesh()
    mesh = trimesh.Trimesh(np.array(m.vert_properties)[:, :3], np.array(m.tri_verts), process=True)
    mesh.export(out)
    ext = mesh.bounds[1] - mesh.bounds[0]
    print(f"{out}: {ext[0]:.1f} × {ext[1]:.1f} × {ext[2]:.1f} mm, {mesh.volume / 1000:.1f} cm³, vattentät: {mesh.is_watertight}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
