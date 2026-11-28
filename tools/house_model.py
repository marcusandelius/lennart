"""Gör 3D-modellen av huset till sidan Om Lennart på lennart.cam.

Läser delarna ur den publicerade förhandsgranskningen (lennarts-matstation-3d.html, version 9,
https://claude.ai/artifact/9LQD4NfnbhvxCEfwnb7qiV) och skriver två filer:

  server/static/model/house.json     delarnas namn, grupp, färg och var de ligger i binärfilen
  server/static/model/house.bin.gz   alla hörn som 16-bitars heltal och alla trianglar som 16-bitars index,
                                     gzip-komprimerat (servern skickar den med Content-Encoding: gzip)

Hörnen packas inom husets yttermått, så att 16 bitar räcker: noggrannheten blir cirka 0,005 mm.

Användning:
  python3 tools/house_model.py lennarts-matstation-3d.html
"""

import base64
import gzip
import json
import sys
from pathlib import Path

import numpy as np

src = Path(sys.argv[1] if len(sys.argv) > 1 else "lennarts-matstation-3d.html")
out = Path(__file__).resolve().parent.parent / "server" / "static" / "model"
text = src.read_text(encoding="utf-8")
i = text.index("const PARTS = ") + len("const PARTS = ")
parts = json.loads(text[i:text.index(";\n", i)])

decoded = []
for p in parts:
    pos = np.frombuffer(base64.b64decode(p["pos"]), dtype=np.float32).reshape(-1, 3)
    idx = np.frombuffer(base64.b64decode(p["idx"]), dtype=np.uint32)
    if len(pos) >= 65536:
        raise SystemExit(f"{p['name']} har för många hörn för 16-bitars index")
    decoded.append((p, pos, idx))

lo = np.min([pos.min(0) for _, pos, _ in decoded], axis=0)
hi = np.max([pos.max(0) for _, pos, _ in decoded], axis=0)
span = hi - lo

blob = bytearray()
manifest = {"version": 9, "units": "mm", "up": "z", "front": "-y",
            "min": [round(float(v), 4) for v in lo], "span": [round(float(v), 4) for v in span], "parts": []}
for p, pos, idx in decoded:
    q = np.round((pos - lo) / span * 65535 - 32768).astype("<i2")
    entry = {"name": p["name"], "group": p["group"], "color": p["color"], "offset": len(blob), "vertices": len(pos)}
    blob += q.tobytes()
    entry["indexOffset"] = len(blob)
    entry["indices"] = len(idx)
    blob += idx.astype("<u2").tobytes()
    manifest["parts"].append(entry)

out.mkdir(parents=True, exist_ok=True)
(out / "house.json").write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
(out / "house.bin.gz").write_bytes(gzip.compress(bytes(blob), compresslevel=9, mtime=0))
print(f"{len(parts)} delar, {sum(len(x[1]) for x in decoded)} hörn, {sum(len(x[2]) for x in decoded) // 3} trianglar, "
      f"{len(blob)} byte okomprimerat, {(out / 'house.bin.gz').stat().st_size} byte komprimerat")
