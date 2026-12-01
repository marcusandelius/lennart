"""Byter luckan i 3D-modellen på Om Lennart mot version 12 och lägger till sargen (2026-12-02).

Läser server/static/model/house.json och house.bin.gz (skrivna av tools/house_model.py), byter delarna
"lucka" och "lucka_vit" mot STL-filerna från tools/lucka_och_sarg.py och lägger till "sarg". Allt annat är
orört. Hörnen packas med samma yttermått som förut, så att de andra delarna inte flyttas en tiondels millimeter.

Användning:
  python3 tools/house_model_lucka.py <mapp med 08_lucka_svart_v12.stl, 08_lucka_vit_v12.stl, 08d_sarg.stl>
Kräver numpy och trimesh.
"""
import gzip
import json
import sys
from pathlib import Path

import numpy as np
import trimesh

SRC = Path(sys.argv[1])
MODEL = Path(__file__).resolve().parent.parent / "server" / "static" / "model"
TO_HOUSE = np.array([2.0, -25.8, 28.2])        # luckans utskriftsläge -> husets koordinater
SARG_Z0 = 19.0                                  # sargen skrivs ut stående, med underkanten på z 0

man = json.loads((MODEL / "house.json").read_text(encoding="utf-8"))
blob = gzip.decompress((MODEL / "house.bin.gz").read_bytes())
lo, span = np.array(man["min"]), np.array(man["span"])

def read(p):
    q = np.frombuffer(blob, "<i2", p["vertices"] * 3, p["offset"]).reshape(-1, 3).astype(np.float64)
    return (q + 32768) / 65535 * span + lo, np.frombuffer(blob, "<u2", p["indices"], p["indexOffset"]).astype(np.uint32)

def stl(name, shift):
    m = trimesh.load(SRC / name, process=False)
    return np.asarray(m.vertices) + shift, np.asarray(m.faces, np.uint32).ravel()

new = {"lucka": stl("08_lucka_svart_v12.stl", TO_HOUSE), "lucka_vit": stl("08_lucka_vit_v12.stl", TO_HOUSE)}
parts = []
for p in man["parts"]:
    pos, idx = new.get(p["name"]) or read(p)
    parts.append(({k: p[k] for k in ("name", "group", "color")}, pos, idx))
    if p["name"] == "lucka_vit":       # sargen hör till skålen, samma röda färg
        parts.append(({"name": "sarg", "group": p["group"], "color": "#A23A2C"}, *stl("08d_sarg.stl", np.array([0, 0, SARG_Z0]))))

out, manifest = bytearray(), {**{k: v for k, v in man.items() if k != "parts"}, "parts": []}
for p, pos, idx in parts:
    if len(pos) >= 65536:
        raise SystemExit(f"{p['name']} har för många hörn för 16-bitars index")
    if (pos < lo - 1e-6).any() or (pos > lo + span + 1e-6).any():
        raise SystemExit(f"{p['name']} ligger utanför modellens yttermått")
    q = np.round((pos - lo) / span * 65535 - 32768).astype("<i2")
    entry = {**p, "offset": len(out), "vertices": len(pos)}
    out += q.tobytes()
    entry["indexOffset"], entry["indices"] = len(out), len(idx)
    out += idx.astype("<u2").tobytes()
    manifest["parts"].append(entry)

(MODEL / "house.json").write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
(MODEL / "house.bin.gz").write_bytes(gzip.compress(bytes(out), compresslevel=9, mtime=0))
print(f"{len(parts)} delar, {len(out)} byte okomprimerat, {(MODEL / 'house.bin.gz').stat().st_size} byte komprimerat")
