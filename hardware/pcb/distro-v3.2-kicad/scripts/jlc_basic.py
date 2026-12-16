#!/usr/bin/env python3
"""V3.2 step 13: board values for the parts moved to JLCPCB basic and preferred parts.

The BOM change (BOM_Sesame-Distro-Board-V3.2.csv) takes four extended parts out of the
JLCPCB order, each a $3 loading fee in Economic PCBA:
- C2, C7, C18: 100 nF 16 V Vishay (C3891429) -> 100 nF 50 V X7R Samsung CL05B104KB54PNC
  (C307331, basic); C11, C_MUX1-3 and C21 (Walsin C152814, extended) use it too.
- C10: 1 uF Y5V Yageo (C527031) -> 1 uF 25 V X5R Samsung CL05A105KA5NQNC (C52923,
  basic, as C5).
- R2: 62 k 0.1 % Yageo (C136961) -> 62 k 1 % Uniroyal 0603WAF6202T5E (C23221,
  preferred: no fee). VOUT 5.76 V within about 1.5 %.
Only C2, C7 and C18 change value on the board.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/jlc_basic.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

VALUES = {"C2": "100nF 50V", "C7": "100nF 50V", "C18": "100nF 50V"}


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)
    for ref, new in VALUES.items():
        f = b.FindFootprintByReference(ref)
        print(f"{ref:4} {f.GetValue()} -> {new}")
        f.SetValue(new)
    pcbnew.SaveBoard(dst, b)


if __name__ == "__main__":
    main()
