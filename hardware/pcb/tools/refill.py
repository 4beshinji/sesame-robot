#!/usr/bin/env python3
"""Refill every zone and save, so the fills stored in the file match the copper.

DRC and the Gerber export refill on their own (--refill-zones, --check-zones), but tools
that only read the file (kicad-happy's analyze_pcb.py) see the stored fills.

  tools/kicad-docker python3 tools/refill.py IN.kicad_pcb [OUT.kicad_pcb]
"""
import sys

import pcbnew

b = pcbnew.LoadBoard(sys.argv[1])
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[2] if len(sys.argv) > 2 else sys.argv[1], b)
