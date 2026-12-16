#!/usr/bin/env python3
"""V3.2 step 12: the board's own name and URL on the front silkscreen.

V3.1 carries the upstream author's name for the board and URL ("SESAME DISTRO",
"www.doriantodd.com"). Apache 2.0 grants no right to those names (section 6), so a board
sold from this fork carries its own: same place, size and justification.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/rebrand.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

TEXT = {"SESAME DISTRO": "TANGLETETRA", "www.doriantodd.com": "tangle-tech.com"}


def main():
    src, out = sys.argv[1:3]
    b = pcbnew.LoadBoard(src)
    done = set()
    for d in b.GetDrawings():
        if d.GetClass() == "PCB_TEXT" and d.GetText() in TEXT:
            done.add(d.GetText())
            d.SetText(TEXT[d.GetText()])
    if done != set(TEXT):
        raise SystemExit(f"not found: {sorted(set(TEXT) - done)}")
    pcbnew.SaveBoard(out, b)


if __name__ == "__main__":
    main()
