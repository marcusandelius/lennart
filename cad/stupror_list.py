"""
Stuprörslist 23b (9.8): en vit list bakom varje rör som limmas längs hörnbrädan, med två ringar som röret
knäpps in i. Användarens skiss 2026-11-30. Ersätter 9.7 (tre separata fästen).
  * Listen: 11 mm bred, 1,65 mm tjock, z 14-88 (hela rörets raka del), ca 800 mm² limyta per rör.
  * Ringarna sitter där de gamla klamrarna satt (z 30 och 74), 6 mm höga. Röret knäpps in från utsidan.
  * Röret skrivs ut utan de gamla klamrarna: bara 23_stupror_liggande_svart.stl (eller nyp av klamrarna
    på de rör som redan är utskrivna).
Tidigare (9.7):

9.6 hölls bara av två Ø2,4-pinnar i klamrarnas ringar, som gick 1,7 mm genom luft in i hörnbrädan, och
Lennart har dragit ner rören två gånger. Nu tre extra vita fästen per rör, mellan de befintliga klamrarna:
  * En platta 11 x 12 mm som limmas på hörnbrädans sida (x 86,65), alltså cirka 130 mm² limyta per fäste.
  * En vagga som röret (Ø8,4) knäpps in i från utsidan (öppning 7,2 mm) och limmas i.
  * Höjder z 19, 52 och 83 (de gamla klamrarna sitter vid z 28-32 och 72-76).
  * Mitt i plattan ett Ø2,8-hål: en bit 1,75 mm-filament kan användas som tapp om man borrar i hörnbrädan.
  * Skrivs ut med plattan mot byggplattan, vaggan uppåt, utan stöd. Alla sex är likadana (vänster och höger
    rör har samma form speglat, och fästet är symmetriskt).
Husets koordinater: höger rör har axeln x 92,5, y 7,0, rakt mellan z 12 och 88.
Kör:  python3 stupror_list.py <utkatalog>
"""
import sys, os
import numpy as np
import trimesh
OUT = sys.argv[1]
U = lambda ms: trimesh.boolean.union(ms, engine="manifold")
D = lambda a, bs: trimesh.boolean.difference([a] + bs, engine="manifold")
AXX, AXY, R_PIPE = 92.5, 7.0, 4.2
PL_X0 = 86.65                                  # hörnbrädans sida
ZS = (30.0, 74.0)
H_PL, H_RING = 12.0, 6.0
Z_L0, Z_L1 = 14.0, 88.0


def box(x0, x1, y0, y1, z0, z1):
    b = trimesh.creation.box(extents=[x1 - x0, y1 - y0, z1 - z0]); b.apply_translation([(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]); return b


def fasten(zc, sx=1):
    plate = box(PL_X0, AXX - R_PIPE, 0.5, 11.5, zc - H_PL / 2, zc + H_PL / 2)
    sad = box(AXX - R_PIPE - 0.01, AXX + 0.5, AXY - R_PIPE - 1.8, AXY + R_PIPE + 1.8, zc - H_RING / 2, zc + H_RING / 2)
    ring = trimesh.creation.cylinder(radius=R_PIPE + 1.8, height=H_RING, sections=64); ring.apply_translation([AXX, AXY, zc])
    m = U([plate, sad, ring])
    hole = trimesh.creation.cylinder(radius=R_PIPE + 0.15, height=H_RING + 2, sections=64); hole.apply_translation([AXX, AXY, zc])
    mouth = box(AXX + R_PIPE - 1.0, AXX + 10, AXY - 3.6, AXY + 3.6, zc - 10, zc + 10)        # öppning utåt 7,2 mm
    pin = trimesh.creation.cylinder(radius=1.4, height=6.0, sections=24)
    pin.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])); pin.apply_translation([PL_X0 + 1, 6.0, zc])
    m = D(m, [hole, mouth, pin, box(PL_X0 - 20, PL_X0, -20, 30, zc - 20, zc + 20)])     # inget innanför hörnbrädans yta
    if sx < 0:
        m.apply_transform(np.diag([-1.0, 1, 1, 1])); m.invert()
    assert m.is_watertight
    return m


def lista(sx=1):
    m = U([box(PL_X0, AXX - R_PIPE, 0.5, 11.5, Z_L0, Z_L1)] + [fasten(z, 1) for z in ZS])
    for z in (Z_L0 + 12, (Z_L0 + Z_L1) / 2, Z_L1 - 12):                          # hål för filamenttappar
        pin = trimesh.creation.cylinder(radius=1.4, height=6.0, sections=24)
        pin.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, [0, 1, 0])); pin.apply_translation([PL_X0 + 1, 6.0, z]); m = D(m, [pin])
    if sx < 0:
        m.apply_transform(np.diag([-1.0, 1, 1, 1])); m.invert()
    assert m.is_watertight
    return m


os.makedirs(OUT, exist_ok=True)
trimesh.util.concatenate([lista(s) for s in (1, -1)]).export(os.path.join(OUT, "asm_stupror_list.stl"))
out = []
for k in range(2):
    m = lista(1)
    m.apply_transform(trimesh.transformations.rotation_matrix(-np.pi / 2, [0, 1, 0]))   # husets x uppåt: listen nederst
    m.apply_translation(-m.bounds[0]); m.apply_translation([0, k * 18.0, 0]); out.append(m)
Fp = trimesh.util.concatenate(out)
Fp.apply_translation([-(Fp.bounds[0][0] + Fp.bounds[1][0]) / 2, -(Fp.bounds[0][1] + Fp.bounds[1][1]) / 2, 0])
Fp.export(os.path.join(OUT, "23b_stupror_list_vit.stl"))
print("listerna", np.round(Fp.extents, 1).tolist(), "per st", np.round(out[0].extents, 1).tolist(), "volym per st", round(out[0].volume))
