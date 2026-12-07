#!/usr/bin/env python3
"""Parts of a board as JSON, for tools/easyeda_sch.py: reference, value, footprint, the
net of each pad, and whether it is excluded from the BOM.

  tools/kicad-docker python3 tools/board_parts.py BOARD.kicad_pcb OUT.json
"""
import json
import sys

import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
parts = {}
for f in b.GetFootprints():
    ref = f.GetReference()
    if ref.startswith("Hole_"):
        continue
    parts[ref] = {
        "value": f.GetValue(),
        "footprint": f.GetFPID().GetUniStringLibId(),
        "no_bom": bool(f.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_BOM),
        "pads": {p.GetNumber(): p.GetNetname() for p in f.Pads() if p.GetNumber()},
    }
json.dump(parts, open(sys.argv[2], "w"), indent=1, sort_keys=True, ensure_ascii=False)
print(f"{len(parts)} parts")
