#!/usr/bin/env python3
"""V3.2 step 10: findings of kicad-happy's analyze_pcb.py: C2 out from under U2, and the
VIN zone onto Q_USB's drain pad.

The buck re-layout (step 1) put C2 at (151.63, 99.08), between U2's pins 1 and 8: that is
under U2's SOIC body (x 147.27 to 152.17), so the two parts cannot both be placed.
KiCad DRC showed it only as a courtyard overlap; kicad-happy's PM-001 found it.

C2 goes to the right of U2's body, upright at (152.65, 99.10) (body 0.13 mm from U2's),
BOOT pad on top; 0.3 mm tracks to pin 1 (U2_1) and pin 8 (PH). The hot-loop GND zone
refills around it. Its two stitching vias under the new spot move to (153.40, 98.25)
and (153.30, 100.25).

The VIN zone (VSYS, top, around U2 pin 2 and C20) reached Q_USB's drain pad (pin 9, the
VSYS feed from USB and, through the pour, from the battery FET) by 0.15 mm only: its
right edge moves from x 153.75 to 154.6, well into the pad.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/c2_move.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew


def main():
    src, out = sys.argv[1:3]
    mm, MM = pcbnew.FromMM, pcbnew.ToMM
    b = pcbnew.LoadBoard(src)

    def P(x, y):
        return pcbnew.VECTOR2I(mm(x), mm(y))

    for t in list(b.GetTracks()):  # the old stubs straight down x = 151.63
        if t.GetClass() == "PCB_TRACK" and t.GetNetname() in ("U2_1", "PH") \
                and all(abs(MM(p.x) - 151.63) < 0.05 for p in (t.GetStart(), t.GetEnd())):
            b.Delete(t)
    for t in list(b.GetTracks()):  # two hot-loop GND stitching vias where C2 now sits
        if t.GetClass() == "PCB_VIA" and (round(MM(t.GetPosition().x), 2), round(MM(t.GetPosition().y), 2)) \
                in ((152.8, 98.05), (152.6, 100.05)):
            b.Delete(t)
    c2 = b.FindFootprintByReference("C2")
    c2.SetOrientationDegrees(270)
    c2.SetPosition(P(152.65, 99.10))
    for p in c2.Pads():
        print(f"C2.{p.GetNumber()} {p.GetNetname()} ({MM(p.GetPosition().x):.2f}, {MM(p.GetPosition().y):.2f})")
    top = min(c2.Pads(), key=lambda p: p.GetPosition().y)
    if top.GetNetname() != "U2_1":
        raise SystemExit("C2's BOOT pad is not on top: check the rotation")

    def track(net, pts, w=0.3):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(P(x0, y0))
            t.SetEnd(P(x1, y1))
            t.SetWidth(mm(w))
            t.SetLayer(pcbnew.F_Cu)
            t.SetNet(b.FindNet(net))
            b.Add(t)

    ty, by = (MM(p.GetPosition().y) for p in sorted(c2.Pads(), key=lambda p: p.GetPosition().y))
    track("U2_1", [(151.62, 97.2), (151.62, 98.1), (152.65, ty)])
    track("PH", [(152.65, by), (152.65, 100.2), (151.62, 100.95)])
    for z in b.Zones():
        if z.GetNetname() == "VSYS" and z.GetAssignedPriority() >= 100:
            o = z.Outline()
            for i in range(o.TotalVertices()):
                v = o.CVertex(i)
                if abs(MM(v.x) - 153.75) < 0.01:
                    o.SetVertex(i, pcbnew.VECTOR2I(mm(154.6), v.y))
    for x, y in ((153.40, 98.25), (153.30, 100.25)):  # the two vias again, from find_via_sites.py
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(P(x, y))
        v.SetWidth(mm(0.6))
        v.SetDrill(mm(0.3))
        v.SetNet(b.FindNet("GND"))
        b.Add(v)
    pcbnew.SaveBoard(out, b)


if __name__ == "__main__":
    main()
