#!/usr/bin/env python3
"""V3.2 step 4: part values on the board to match BOM_Sesame-Distro-Board-V3.2.csv.

- C12, C13 (VSYS to GND, up to 12 V): were 10 uF 6.3 V (CL05A106MQ5NUNC), now
  2.2 uF 25 V X5R 0402 (CL05A225KA5NUNC, LCSC C307418). C20 next to U2 is the buck's
  input cap since step 1, so the bulk these two lose is not needed there.
- C11, C_MUX1-3: the V3.1 part C3152552 has no price; now 100 nF 50 V X7R 0402
  (Walsin 0402B104K500CT, LCSC C152814; C307331 since step 13).
- C20 already reads "10uF 25V".

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/set_values.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

VALUES = {
    "C12": "2.2uF 25V", "C13": "2.2uF 25V",
    "C11": "100nF 50V", "C_MUX1": "100nF 50V", "C_MUX2": "100nF 50V", "C_MUX3": "100nF 50V",
}


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)
    for f in b.GetFootprints():
        new = VALUES.get(f.GetReference())
        if new:
            print(f"{f.GetReference():7} {f.GetValue()} -> {new}")
            f.SetValue(new)
    pcbnew.SaveBoard(dst, b)


if __name__ == "__main__":
    main()
