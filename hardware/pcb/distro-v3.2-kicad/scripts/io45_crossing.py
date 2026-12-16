#!/usr/bin/env python3
"""V3.2: carry IO45 across the new battery path by hand (runs after route_buck's routes).

IO45 used to cross from U1 to U6 on the bottom layer between (156.7, 93.87) and
(160.51, 95.39). The direct VBAT_RAW route from H3 to Q_BAT now runs there, and the
only gap left is the 0.3 mm slot between its via and IO9. This makes room in that
slot and draws IO45 through it:

- VBAT_RAW via at Q_BAT's source: 0.9/0.5 -> 0.8/0.4 mm
- IO9 under it: y 98.00 -> 98.05, 0.20 -> 0.13 mm
- removes the bottom GND stub at x = 159.37 (that copper is GND pour on both sides)
- IO45: via at the end of its west half, down between 3V3 and the battery track,
  under the VBAT via, then north-east to its east half's via at (160.51, 95.39)

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/io45_crossing.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

mm, MM = pcbnew.FromMM, pcbnew.ToMM


def P(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def near(v, x, y, tol=0.03):
    return abs(MM(v.x) - x) < tol and abs(MM(v.y) - y) < tol


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)
    net = b.FindNet

    done = set()
    for t in list(b.GetTracks()):
        n = t.GetNetname()
        if t.GetClass() == "PCB_VIA":
            if n == "VBAT_RAW" and near(t.GetPosition(), 156.96, 97.18, 0.06):
                t.SetWidth(mm(0.8))
                t.SetDrill(mm(0.4))
                done.add("via")
            continue
        s, e = t.GetStart(), t.GetEnd()
        if n == "GND" and t.GetLayer() == pcbnew.B_Cu and (
                (near(s, 159.37, 97.70) and near(e, 159.37, 92.52)) or
                (near(s, 161.11, 99.43) and near(e, 159.37, 97.70))):
            b.Delete(t)
            done.add("gnd" + str(len(done)))
        elif n == "IO9" and t.GetLayer() == pcbnew.B_Cu:
            if near(s, 155.32, 100.56) and near(e, 155.32, 98.26):
                t.SetEnd(P(155.32, 98.35))
            elif near(s, 155.32, 98.26) and near(e, 155.58, 98.00):
                t.SetStart(P(155.32, 98.35))
                t.SetEnd(P(155.58, 98.05))
            elif near(s, 155.58, 98.00) and near(e, 158.09, 98.00):
                t.SetStart(P(155.58, 98.05))
                t.SetEnd(P(158.09, 98.05))
            elif near(s, 158.09, 98.00) and near(e, 159.81, 99.73):
                t.SetStart(P(158.09, 98.05))
            else:
                continue
            t.SetWidth(mm(0.13))
            done.add("io9" + str(len(done)))
    if len(done) != 1 + 2 + 4:
        sys.exit(f"expected copper not found, matched {sorted(done)}")

    v = pcbnew.PCB_VIA(b)
    v.SetPosition(P(156.7, 93.87))
    v.SetWidth(mm(0.5))
    v.SetDrill(mm(0.3))
    v.SetNet(net("IO45"))
    b.Add(v)
    pts = [(156.7, 93.87), (156.2, 94.37), (156.2, 97.36), (156.62, 97.78), (158.15, 97.78), (160.51, 95.42),
           (160.51, 95.39)]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(x0, y0))
        t.SetEnd(P(x1, y1))
        t.SetWidth(mm(0.13))
        t.SetLayer(pcbnew.B_Cu)
        t.SetNet(net("IO45"))
        b.Add(t)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(dst, b)
    print(f"IO45 crossing drawn, saved {dst}")


if __name__ == "__main__":
    main()
