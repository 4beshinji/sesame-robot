#!/usr/bin/env python3
"""V3.2 step 15: three star-struck faces in place of the V3.1 face art on the front silk.

The face art is seven silk polygons between "TANGLETETRA" and the URL (x 167.9 to
175.9, y 93.1 to 95.1). Each new face is drawn in silk: a 2.0 mm circle (0.15 mm line,
JLCPCB's minimum), two filled five-point stars for eyes and a filled open grin.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/emoji.py IN.kicad_pcb OUT.kicad_pcb
"""
import math
import sys

import pcbnew

ART = (167.8, 93.0, 176.0, 95.2)  # box holding the old art
CENTRES = [(169.3, 94.47), (171.9, 94.47), (174.5, 94.47)]
R = 1.0  # face radius
LINE = 0.15


def main():
    src, out = sys.argv[1:3]
    mm, MM = pcbnew.FromMM, pcbnew.ToMM
    b = pcbnew.LoadBoard(src)

    old = []
    for d in b.GetDrawings():
        if d.GetClass() == "PCB_SHAPE" and d.GetLayer() == pcbnew.F_SilkS \
                and d.GetShape() == pcbnew.SHAPE_T_POLY:
            bb = d.GetBoundingBox()
            if ART[0] <= MM(bb.GetLeft()) and MM(bb.GetRight()) <= ART[2] \
                    and ART[1] <= MM(bb.GetTop()) and MM(bb.GetBottom()) <= ART[3]:
                old.append(d)
    if len(old) != 7:
        raise SystemExit(f"expected the 7 polygons of the old face art, found {len(old)}")
    for d in old:
        b.Remove(d)

    def P(x, y):
        return pcbnew.VECTOR2I(mm(x), mm(y))

    def poly(pts):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_POLY)
        s.SetLayer(pcbnew.F_SilkS)
        s.SetPolyPoints([P(x, y) for x, y in pts])
        s.SetFilled(True)
        s.SetWidth(0)
        b.Add(s)

    def star(cx, cy, ro, ri):
        pts = []
        for k in range(10):
            r = ro if k % 2 == 0 else ri
            a = -math.pi / 2 + k * math.pi / 5
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        poly(pts)

    for cx, cy in CENTRES:
        c = pcbnew.PCB_SHAPE(b)
        c.SetShape(pcbnew.SHAPE_T_CIRCLE)
        c.SetLayer(pcbnew.F_SilkS)
        c.SetCenter(P(cx, cy))
        c.SetEnd(P(cx + R, cy))
        c.SetWidth(mm(LINE))
        c.SetFilled(False)
        b.Add(c)
        for dx in (-0.38, 0.38):
            star(cx + dx, cy - 0.22, 0.33, 0.14)
        # open grin: flat top, half-ellipse below
        rx, ry, top = 0.55, 0.42, cy + 0.15
        grin = [(cx + rx * math.cos(t), top + ry * math.sin(t))
                for t in (math.pi * i / 16 for i in range(17))]
        poly(grin)
    pcbnew.SaveBoard(out, b)


if __name__ == "__main__":
    main()
