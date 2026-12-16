#!/usr/bin/env python3
"""V3.2 step 3: the V3.1 clearance and hole-clearance items left after the via resize.

- GATE_USB run under Q_BAT (y 96.455) was 0.1254 mm from Q_BAT pads 1-4: up 0.01 mm
  (Q_BAT.9 above stays 0.23 mm away).
- GND stub ending next to BOOT.1 was 0.1263 mm from it: 0.02 mm shorter.
- VBUS from USBC1.B4A9 to its via ran 0.13 mm (top) and 0.16 mm (bottom) from the
  USBC1 locating hole (NPTH, 178.10, 102.02), against 0.254 mm. The top stub
  (0.9 mm) goes 0.3 mm wide and bends round the hole; the bottom diagonal from the via at
  (175.74, 100.78) ends further from the hole and joins the via with a short link.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/clear_fix.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

mm, MM = pcbnew.FromMM, pcbnew.ToMM


def P(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def at(p, x, y, tol=0.02):
    return abs(MM(p.x) - x) < tol and abs(MM(p.y) - y) < tol


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)

    def seg(net, p0, p1, layer):
        for t in b.GetTracks():
            if t.GetClass() == "PCB_TRACK" and t.GetNetname() == net and t.GetLayer() == layer:
                s, e = t.GetStart(), t.GetEnd()
                if (at(s, *p0) and at(e, *p1)) or (at(s, *p1) and at(e, *p0)):
                    return t
        raise SystemExit(f"no {net} track {p0}-{p1}")

    def move_end(t, old, new):
        if at(t.GetStart(), *old):
            t.SetStart(P(*new))
        else:
            t.SetEnd(P(*new))

    def add(net, p0, p1, w, layer):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(*p0))
        t.SetEnd(P(*p1))
        t.SetWidth(mm(w))
        t.SetLayer(layer)
        t.SetNet(b.FindNet(net))
        b.Add(t)

    F, B = pcbnew.F_Cu, pcbnew.B_Cu

    # GATE_USB under Q_BAT
    a, c = (155.8874, 96.4552), (160.2149, 96.4552)
    a2, c2 = (155.8874, 96.4452), (160.2149, 96.4452)
    run = seg("GATE_USB", a, c, F)
    move_end(seg("GATE_USB", (155.8874, 97.0206), a, F), a, a2)
    move_end(seg("GATE_USB", c, (160.8941, 95.776), F), c, c2)
    run.SetStart(P(*a2))
    run.SetEnd(P(*c2))

    # GND stub by BOOT.1
    move_end(seg("GND", (146.8097, 93.4748), (146.4033, 93.0658), F), (146.8097, 93.4748), (146.7956, 93.4606))

    # VBUS round the USBC1 hole
    for p0, p1 in [((177.54, 102.52), (176.84, 102.52)), ((177.92, 102.90), (177.54, 102.52)),
                   ((177.92, 102.90), (177.92, 103.08))]:
        b.Delete(seg("VBUS", p0, p1, F))
    for p0, p1 in [((176.84, 102.52), (177.45, 102.52)), ((177.45, 102.52), (177.76, 102.83)),
                   ((177.76, 102.83), (177.92, 103.08))]:
        add("VBUS", p0, p1, 0.3, F)
    move_end(seg("VBUS", (175.74, 100.78), (177.87, 102.90), B), (177.87, 102.90), (177.80, 103.00))
    b.Delete(seg("VBUS", (177.87, 102.90), (177.92, 102.90), B))
    b.Delete(seg("VBUS", (177.92, 102.90), (177.92, 103.08), B))
    add("VBUS", (177.80, 103.00), (177.92, 103.08), 0.5, B)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(dst, b)
    print(f"saved {dst}")


if __name__ == "__main__":
    main()
