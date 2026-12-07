#!/usr/bin/env python3
"""Connect pads solid to their zones (no thermal spokes), e.g. after a track cut the spokes.

  tools/kicad-docker python3 tools/pad_full.py BOARD REF.PAD [REF.PAD ...]
"""
import sys

import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
for arg in sys.argv[2:]:
    ref, num = arg.split(".", 1)
    pads = [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num]
    if not pads:
        raise SystemExit(f"no pad {arg}")
    for p in pads:
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
pcbnew.SaveBoard(sys.argv[1], b)
