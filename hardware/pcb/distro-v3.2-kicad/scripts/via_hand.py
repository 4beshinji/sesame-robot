#!/usr/bin/env python3
"""V3.2 step 2, hand fixes where tools/shove_via.py finds no room for a 0.5/0.3 via.

- U8_1 via (R4.2 to CH224K) sits between R4.2 and C_MUX1.2 with 0.1 mm to spare at
  the new size. C_MUX1 moves 0.15 mm down; its VBAT_RAW feed is re-laid at the pad's
  new centre (y 99.99), and the via moves to (157.41, 99.25).
- U3_3 around R7: R7.2 reached the U3_3 track at y 103.66 through two vias and a
  bottom loop round R7.1, because a top GND link (C18.1 to R7.1) crossed under R7.
  Both pads have ground without it (C18.1 westward, R7.1 to USBC1's GND), so the link
  goes; U3_3 drops straight down from R7.2 on top, and one via at (173.55, 103.39)
  feeds the bottom branch to R6.2. That frees room for the CC2 via, which moves
  0.13 mm down, clear of R7.1.
- IO45, IO8/IO9: see the comments at each fix below.
- GND via at (143.40, 113.20), between EN and IO1, is removed with its tracks; C5.2,
  which it fed, gets a new route (tools/bridge_net.py, in via_step.sh).

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/via_hand.py IN.kicad_pcb OUT.kicad_pcb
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

    def tracks(net):
        return [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == net]

    def seg(net, p0, p1):
        for t in tracks(net):
            s, e = t.GetStart(), t.GetEnd()
            if (at(s, *p0) and at(e, *p1)) or (at(s, *p1) and at(e, *p0)):
                return t
        raise SystemExit(f"no {net} track {p0}-{p1}")

    def add(net, p0, p1, w, layer):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(P(*p0))
        t.SetEnd(P(*p1))
        t.SetWidth(mm(w))
        t.SetLayer(layer)
        t.SetNet(b.FindNet(net))
        b.Add(t)

    # ---- U8_1 / C_MUX1 ----
    cm = next(f for f in b.GetFootprints() if f.GetReference() == "C_MUX1")
    cm.SetPosition(cm.GetPosition() + P(0, 0.15))
    for p0, p1 in [((158.40, 99.57), (158.13, 99.84)), ((157.50, 99.84), (158.13, 99.84)),
                   ((158.13, 99.84), (158.47, 99.84))]:
        b.Delete(seg("VBAT_RAW", p0, p1))
    seg("VBAT_RAW", (158.40, 97.74), (158.40, 99.57)).SetEnd(P(158.40, 99.99))
    add("VBAT_RAW", (157.50, 99.99), (158.47, 99.99), 0.5, pcbnew.F_Cu)
    via = next(t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "U8_1"
               and at(t.GetPosition(), 157.41, 99.22))
    via.SetPosition(P(157.41, 99.25))
    seg("U8_1", (157.41, 99.22), (157.52, 99.11)).SetStart(P(157.41, 99.25))
    seg("U8_1", (157.41, 101.27), (157.41, 99.22)).SetEnd(P(157.41, 99.25))

    def via_at(net, x, y):
        return next(t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net
                    and at(t.GetPosition(), x, y))

    def new_via(net, x, y):
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(P(x, y))
        v.SetWidth(mm(0.5))
        v.SetDrill(mm(0.3))
        v.SetNet(b.FindNet(net))
        b.Add(v)

    def move_via(net, ox, oy, nx, ny):
        via_at(net, ox, oy).SetPosition(P(nx, ny))
        for t in tracks(net):
            if at(t.GetStart(), ox, oy):
                t.SetStart(P(nx, ny))
            if at(t.GetEnd(), ox, oy):
                t.SetEnd(P(nx, ny))

    # ---- U3_3 / GND / CC2 at R7 ----
    for net, p0, p1 in [
            ("GND", (172.95, 103.27), (173.71, 103.27)), ("GND", (173.71, 103.27), (173.99, 102.98)),
            ("GND", (172.83, 103.15), (172.95, 103.27)), ("GND", (173.99, 102.98), (173.99, 102.69)),
            ("GND", (174.48, 102.69), (173.99, 102.69)),
            ("U3_3", (173.55, 102.89), (173.55, 103.39)), ("U3_3", (173.55, 102.89), (174.80, 102.89)),
            ("U3_3", (174.80, 102.89), (174.98, 103.07)), ("U3_3", (174.98, 103.07), (174.98, 103.66)),
            ("U3_3", (173.55, 102.89), (173.55, 102.26))]:
        b.Delete(seg(net, p0, p1))
    b.Delete(via_at("U3_3", 173.55, 102.89))
    b.Delete(via_at("U3_3", 174.98, 103.66))
    seg("U3_3", (170.99, 103.66), (174.98, 103.66)).SetEnd(P(173.55, 103.66))
    add("U3_3", (173.55, 102.26), (173.55, 103.66), 0.2, pcbnew.F_Cu)
    new_via("U3_3", 173.55, 103.39)
    cc = via_at("CC2", 174.60, 103.27)
    cc.SetPosition(P(174.60, 103.40))
    seg("CC2", (175.85, 103.27), (174.60, 103.27)).SetEnd(P(174.60, 103.40))
    seg("CC2", (174.42, 103.46), (174.60, 103.27)).SetEnd(P(174.60, 103.40))

    # ---- GND via between EN and IO1 ----
    b.Delete(seg("GND", (143.40, 113.20), (144.00, 112.60)))
    b.Delete(seg("GND", (143.40, 114.42), (143.40, 113.20)))
    b.Delete(via_at("GND", 143.40, 113.20))

    # ---- IO45 hop over CN1_2, squeezed by GATE_BAT and VSYS ----
    # A 0.5/0.3 via needs 0.40 mm from its centre to other copper (hole clearance). The
    # west IO45 via sits between CN1_2 (bottom) and the VSYS diagonal (top), the east one
    # between CN1_2 and the GATE_BAT diagonal (top). CN1_2 shifts 0.08 mm NW and GATE_BAT's
    # diagonal to U7.10 moves 0.34 mm east (it now drops into the pad from above).
    c = seg("CN1_2", (166.70, 92.73), (180.45, 106.48))
    c.SetStart(P(166.81, 92.73))
    c.SetEnd(P(180.45, 106.37))
    seg("CN1_2", (165.47, 92.73), (166.70, 92.73)).SetEnd(P(166.81, 92.73))
    seg("CN1_2", (180.45, 106.48), (180.45, 113.83)).SetStart(P(180.45, 106.37))
    seg("GATE_BAT", (164.42, 95.65), (170.86, 95.65)).SetEnd(P(171.35, 95.65))
    d = seg("GATE_BAT", (170.86, 95.65), (173.55, 98.33))
    d.SetStart(P(171.35, 95.65))
    d.SetEnd(P(173.55, 97.85))
    add("GATE_BAT", (173.55, 97.85), (173.55, 98.33), 0.2, pcbnew.F_Cu)
    for (ox, oy), (nx, ny) in [((170.67, 96.03), (171.10, 96.20)), ((169.40, 96.03), (169.55, 96.20))]:
        move_via("IO45", ox, oy, nx, ny)

    # ---- IO9 via clear of the IO47 diagonal; IO8 hop ripped for a new route ----
    move_via("IO9", 155.42, 113.23, 155.40, 113.38)
    for p0, p1 in [((155.81, 113.81), (157.08, 112.54)), ((156.58, 114.57), (155.81, 113.81)),
                   ((156.58, 114.83), (156.58, 114.57)), ((151.88, 114.83), (156.58, 114.83))]:
        b.Delete(seg("IO8", p0, p1))
    b.Delete(via_at("IO8", 155.81, 113.81))
    b.Delete(via_at("IO8", 156.58, 114.83))
    # IO8 now runs on top all the way; the 3V3 top run it crossed (x 150.23-161.53,
    # y 114.04) goes, and via_step.sh routes 3V3 again from C11.2.
    add("IO8", (157.08, 112.54), (154.79, 114.83), 0.2, pcbnew.F_Cu)
    add("IO8", (154.79, 114.83), (151.88, 114.83), 0.2, pcbnew.F_Cu)
    for t in tracks("3V3"):
        ends = [(MM(p.x), MM(p.y)) for p in (t.GetStart(), t.GetEnd())]
        if t.GetLayer() == pcbnew.F_Cu and all(150.2 <= x <= 161.6 and 114.0 <= y <= 114.45 for x, y in ends):
            b.Delete(t)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(dst, b)
    print(f"saved {dst}")


if __name__ == "__main__":
    main()
