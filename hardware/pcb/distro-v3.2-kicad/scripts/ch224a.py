#!/usr/bin/env python3
"""V3.2 step 14: U8 from CH224K to CH224A (JLCPCB had no CH224K stock).

WCH's CH224 datasheet (V2.1, section 7.2.1) replaces a CH224K in single-resistor mode on
the same PCB with three changes:
- R1 (here R4, VBUS to pin 1) 1 k -> 0 ohm: CH224A's pin 1 is VHV, fed from VBUS directly.
- R2 (here R8, VBUS to pin 8) 10 k -> 0 ohm: CH224A's pin 8 is VBUS sense, shorted to VHV.
- Rset (here R11 on CFG1): CH224A's table gives 24 k = 12 V, as CH224K's: kept.
C10 (1 uF on pin 1) is 25 V since step 13, so VBUS directly on it is fine. Pins 2 to 5
and 10 stay open (CFG2/CFG3 may float in single-resistor mode).
BOM: U8 CH224A (LCSC C42459160); R4, R8 0 ohm 0402WGF0000TCE (C17168, basic).

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/ch224a.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

VALUES = {"U8": "CH224A", "R4": "0Ω", "R8": "0Ω"}


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)
    for ref, new in VALUES.items():
        f = b.FindFootprintByReference(ref)
        print(f"{ref:3} {f.GetValue()} -> {new}")
        f.SetValue(new)
    pcbnew.SaveBoard(dst, b)


if __name__ == "__main__":
    main()
