#!/usr/bin/env python3
"""V3.2 buck stage re-layout (TPS54531 U2), step 1 of 2: rip up, move, add, pour.

Input is the board after the step-1 GND patch; output is a board whose buck power
paths are copper zones and whose small-signal nets are left unrouted for
route_buck.sh. Board mm coordinates.

What it does:
- Rips up the 0.2 mm power traces of the buck (PH, VSYS feed to U2), the small
  nets around U2 (BOOT U2_1, SS U2_4, COMP U2_6, VSENSE, U7_2), the step-1 GND
  bridge, the VBAT_RAW detour (keeps the Q_BAT source bus and the thin U7.9 sense
  line) and the 5V_SERVO trunk that ran under U2 to R2.
- Rotates U2 180 degrees so VIN and PH face the free side, moves L1 1.5 mm right,
  D1 next to it, C2 between BOOT and PH, R2/R12/C19 to the column left of L1, R9
  near U7, IO47's via out of that column.
- Adds C20 (10 uF 25 V 0805) as U2's input capacitor right at VIN and VSYS.
- Adds solid top-layer zones: VIN (VSYS), hot-loop GND (C20 to D1 anode), PH
  (U2 pin 8 to L1 and D1), plus thermal vias in U2's pad and GND stitching vias.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/buck_relayout.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

mm = pcbnew.FromMM
MM = pcbnew.ToMM


def P(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))


def near(v, x, y, tol=0.03):
    return abs(MM(v.x) - x) < tol and abs(MM(v.y) - y) < tol


def in_box(v, x0, y0, x1, y1):
    return x0 <= MM(v.x) <= x1 and y0 <= MM(v.y) <= y1


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)
    net = b.FindNet

    # ---------- rip-up ----------
    whole_nets = {"PH", "U2_1", "U2_4", "U2_6", "C6_2", "VSENSE", "U7_2"}
    keep_5v_bottom = [((142.35, 114.32), (139.56, 114.32)), ((151.33, 109.3), (151.24, 109.4)),
                      ((151.24, 109.4), (151.24, 111.28)), ((151.24, 111.28), (155.84, 115.89))]
    rip_5v_top = [((147.96, 106.44), (149.51, 106.44)), ((151.64, 108.57), (149.51, 106.44)),
                  ((158.44, 108.57), (151.64, 108.57)), ((151.64, 109.0), (151.64, 108.57)),
                  ((151.33, 109.3), (151.64, 109.0)), ((159.1, 107.91), (158.44, 108.57)),
                  ((159.1, 107.56), (159.1, 107.91)), ((161.76, 104.89), (159.1, 107.56)),
                  ((161.94, 104.89), (161.76, 104.89)),
                  ((153.53, 100.47), (152.72, 100.47)), ((152.72, 100.47), (152.72, 99.54)),
                  ((152.72, 99.54), (152.13, 98.95))]

    def seg_match(t, pairs):
        for (ax, ay), (bx, by) in pairs:
            s, e = t.GetStart(), t.GetEnd()
            if (near(s, ax, ay) and near(e, bx, by)) or (near(s, bx, by) and near(e, ax, ay)):
                return True
        return False

    removed = 0
    for t in list(b.GetTracks()):
        n = t.GetNetname()
        is_via = t.GetClass() == "PCB_VIA"
        s = t.GetPosition() if is_via else t.GetStart()
        e = s if is_via else t.GetEnd()
        kill = False
        if not is_via and n == "3V3" and (e - s).EuclideanNorm() < mm(0.05):
            kill = True  # 0.03 mm sliver left at a 3V3 corner
        elif n in whole_nets:
            kill = True
        elif n == "GND" and not is_via and in_box(s, 147.3, 95.2, 152.2, 102.9) and in_box(e, 147.3, 95.2, 152.2, 102.9):
            kill = True  # old pin-7 GND stubs: after the 180 degree turn that spot is EN (pin 3)
        elif n == "GND" and not is_via and in_box(s, 146.7, 93.4, 150.1, 96.5) and in_box(e, 146.7, 93.4, 150.1, 96.5):
            kill = True  # the rest of that feed, up to BOOT: it would short EN
        elif n == "GND":
            # step-1 bridge and the little GND stubs of the old island
            if is_via and (near(s, 156.52, 100.97) or near(s, 162.32, 106.97)):
                kill = True
            elif not is_via and abs(MM(t.GetWidth()) - 0.4) < 0.01:
                kill = True
            elif not is_via and in_box(s, 152.5, 98.9, 158.5, 102.5) and in_box(e, 152.5, 98.9, 158.5, 102.5):
                kill = True
        elif n == "VSYS":
            if in_box(s, 148.9, 94.9, 152.7, 102.0) or in_box(e, 148.9, 94.9, 152.7, 102.0):
                kill = True
        elif n == "VBAT_RAW":
            if is_via:
                kill = True
            elif MM(t.GetWidth()) > 0.3:
                bus = (157.4, 96.9, 158.6, 99.9)
                kill = not (in_box(s, *bus) and in_box(e, *bus))
                # Q_BAT pin 3 stub and its link reach x = 159.05
                if seg_match(t, [((159.05, 97.02), (159.05, 97.74)), ((159.05, 97.74), (158.4, 97.74)),
                                 ((158.47, 99.84), (158.13, 99.84))]):
                    kill = False
        elif n == "5V_SERVO":
            if is_via and near(s, 152.13, 98.95):
                kill = True
            elif not is_via and t.GetLayer() == pcbnew.B_Cu:
                kill = not seg_match(t, keep_5v_bottom)
            elif not is_via and seg_match(t, rip_5v_top):
                kill = True
        elif n == "IO9" and not is_via and t.GetLayer() == pcbnew.F_Cu and MM(s.x) < 150.2 and MM(e.x) < 150.2 \
                and 104.9 < MM(s.y) < 108.8 and 104.9 < MM(e.y) < 108.8:
            kill = True  # ran down the column where R2/R12/C19 now sit
        elif n == "GND" and not is_via and t.GetLayer() == pcbnew.B_Cu and \
                seg_match(t, [((159.37, 97.7), (159.37, 92.52)), ((161.11, 99.43), (159.37, 97.7))]):
            kill = True  # bottom stub between H3 and Q_BAT
        elif n == "3V3" and seg_match(t, [((160.91, 94.55), (160.09, 94.55)), ((160.09, 94.55), (160.0, 94.63)),
                                          ((160.0, 94.63), (160.0, 97.68)), ((160.0, 97.68), (159.37, 98.32)),
                                          ((159.37, 98.32), (159.24, 98.32)), ((159.24, 98.32), (159.24, 98.65))]):
            kill = True  # R13's 3V3 branch, rerouted later
        elif n == "3V3" and seg_match(t, [((158.8, 92.02), (157.47, 93.35)), ((159.55, 92.02), (158.8, 92.02)),
                                          ((159.94, 92.41), (159.55, 92.02)), ((159.94, 93.58), (159.94, 92.41)),
                                          ((160.91, 94.55), (159.94, 93.58)), ((160.95, 94.51), (160.91, 94.55)),
                                          ((167.24, 94.51), (160.95, 94.51)), ((157.47, 93.35), (154.93, 93.35))]):
            kill = True  # 3V3 rail hugging H3's underside: blocks the battery path, rerouted later
        elif n == "3V3" and is_via and near(s, 160.0, 97.68):
            kill = True
        elif n == "IO45" and (seg_match(t, [((156.7, 96.41), (156.7, 93.87)), ((157.47, 96.41), (156.7, 96.41)),
                                            ((159.88, 98.82), (157.47, 96.41)), ((159.88, 98.33), (159.88, 98.82)),
                                            ((160.64, 97.55), (159.88, 98.33)), ((160.51, 97.43), (160.64, 97.55)),
                                            ((160.51, 95.39), (160.51, 97.43))]) or (is_via and near(s, 160.64, 97.55))):
            kill = True  # IO45 detour under Q_BAT, rerouted later
        elif n == "IO45" and is_via and (near(s, 159.88, 98.82) or near(s, 156.7, 93.87)):
            kill = True
        elif n == "IO9" and ((is_via and near(s, 150.15, 108.69)) or
                             (not is_via and t.GetLayer() == pcbnew.B_Cu and near(s, 150.15, 108.69))):
            kill = True  # via that L1's pad covers once L1 moves down; route_buck.sh rejoins IO9
        elif n == "IO47" and is_via and (near(s, 146.6, 104.15) or near(s, 146.6, 101.61)):
            kill = True
        elif n == "IO47" and not is_via and (near(s, 146.6, 104.15) or near(e, 146.6, 104.15)):
            kill = True
        elif n == "IO47" and not is_via and (near(e, 146.6, 101.61) or near(s, 146.6, 101.61)):
            kill = True  # stub to the removed via; route_buck.sh starts IO47 again from U1.24
        elif n == "3V3" and not is_via and (near(s, 154.93, 93.35) or near(e, 154.93, 93.35)):
            kill = True  # left over from the 3V3 rail under H3
        elif n == "IO47" and not is_via and near(s, 146.89, 104.15):
            # the bus diagonal under L1: drop its first 3.7 mm, which crosses R2/R12 and the
            # spot of R12's GND via; route_buck.sh joins U1.24 back to what is left
            t.SetStart(P(149.5, 106.76))
        if kill:
            b.Delete(t)
            removed += 1
    print(f"removed {removed} tracks/vias", flush=True)

    # ---------- placement ----------
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    fp = fps.__getitem__
    u2 = fp("U2")
    u2.SetOrientationDegrees(180)  # rotates about its centre (the exposed pad)
    fp("L1").SetPosition(P(152.361, 107.744))  # 1.3 mm down: room for the compensation parts above it
    fp("D1").SetPosition(P(158.15, 104.158))
    c2 = fp("C2")
    c2.SetOrientationDegrees(270)
    c2.SetPosition(P(151.63, 99.08))
    # feedback and compensation right under U2's pins 5-7, above L1 (they were 12 mm away):
    # R12 under pin 5 (VSENSE top, GND bottom), R2 left of it (VSENSE top, 5V_SERVO bottom),
    # C6 under pin 6 (COMP top, C6_2 bottom), C19 beside it (COMP left, GND right, under pin 7),
    # R14 under C6 (C6_2 left, GND right). U1's pads end at x = 146.28.
    for ref, rot, x, y in (("R12", 90, 147.81, 103.67), ("R2", 90, 146.9, 104.25), ("C6", 270, 149.08, 104.0),
                           ("C19", 0, 150.33, 103.3), ("R14", 0, 149.51, 105.45)):
        f = fp(ref)
        f.SetOrientationDegrees(rot)
        f.SetPosition(P(x, y))
    r9 = fp("R9")
    r9.SetOrientationDegrees(0)  # U7_2 left, VBAT_RAW right
    r9.SetPosition(P(168.1, 97.1))  # from tools/find_space.py

    lib = "/usr/share/kicad/footprints/Capacitor_SMD.pretty"
    cin = pcbnew.FootprintLoad(lib, "C_0805_2012Metric")
    cin.SetReference("C20")
    cin.SetValue("10uF 25V")
    b.Add(cin)
    cin.SetOrientationDegrees(270)
    cin.SetPosition(P(152.805, 96.1))  # 0.15 mm from U2 pin 1 and from the Q_USB VBUS stub
    for pad in cin.Pads():
        # pad 1 on top (VIN side), pad 2 below (GND side)
        pad.SetNet(net("VSYS") if MM(pad.GetPosition().y) < 96.1 else net("GND"))
    for f in (u2, c2, cin, fp("R12"), fp("C19"), fp("R2"), fp("C6"), fp("R14"), r9):
        for pad in f.Pads():
            print(f"  {f.GetReference()}.{pad.GetNumber()} {pad.GetNetname():8} "
                  f"({MM(pad.GetPosition().x):.2f}, {MM(pad.GetPosition().y):.2f})")

    # ---------- short fixed traces ----------
    def track(netname, pts, w, layer=pcbnew.F_Cu):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(P(x0, y0))
            t.SetEnd(P(x1, y1))
            t.SetWidth(mm(w))
            t.SetLayer(layer)
            t.SetNet(net(netname))
            b.Add(t)

    def via(netname, x, y, d=0.6, drill=0.3):
        v = pcbnew.PCB_VIA(b)
        v.SetPosition(P(x, y))
        v.SetWidth(mm(d))
        v.SetDrill(mm(drill))
        v.SetNet(net(netname))
        b.Add(v)

    track("U2_1", [(151.63, 97.2), (151.63, 98.5)], 0.3)   # BOOT pin 1 -> C2.1
    track("PH", [(151.63, 99.65), (151.63, 100.95)], 0.3)  # C2.2 -> PH pin 8
    # VSENSE: pin 5 straight down into R12, R12 <-> R2
    track("VSENSE", [(147.81, 102.7), (147.81, 103.1)], 0.25)
    track("VSENSE", [(147.81, 103.25), (146.9, 103.497)], 0.25)
    # COMP: pin 6 -> C6.1 -> C19.1, C6.2 -> R14.1
    track("U2_6", [(149.08, 102.7), (149.08, 103.2)], 0.25)
    track("U2_6", [(149.08, 103.3), (149.91, 103.3)], 0.25)
    track("C6_2", [(149.08, 104.8), (149.08, 105.45)], 0.25)
    # GND of C19 and R14 straight from pin 7 (the quiet GND, TI's layout)
    track("GND", [(150.35, 102.7), (150.75, 103.1), (150.75, 105.45), (149.94, 105.45)], 0.25)
    # R12.1 GND: across under C6's body (0.6 mm between its pads) to the C19/R14 GND line, so the
    # divider and the compensation share pin 7's quiet GND without a via
    track("GND", [(147.81, 104.0), (150.75, 104.0)], 0.15)
    # the old 0.5 mm bottom trunk to the servo headers still ends in a via at (151.33, 109.30),
    # now just right of L1.2: a short wide link makes it a second feed from L1
    track("5V_SERVO", [(150.4, 109.3), (151.33, 109.3)], 0.6)
    # R2.1 (5V_SERVO) -> L1.2: local output sense instead of the old trunk to the servo header
    track("5V_SERVO", [(146.9, 105.0), (146.9, 105.3), (148.0, 106.4), (148.6, 106.4)], 0.25)
    # ---------- zones ----------
    def zone(netname, pts, prio=100):
        z = pcbnew.ZONE(b)
        z.SetLayer(pcbnew.F_Cu)
        z.SetNet(net(netname))
        o = z.Outline()
        o.NewOutline()
        for x, y in pts:
            o.Append(mm(x), mm(y))
        z.SetAssignedPriority(prio)
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        z.SetLocalClearance(mm(0.15))
        z.SetMinThickness(mm(0.2))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        b.Add(z)
        return z

    zone("VSYS", [(150.0, 94.62), (153.75, 94.62), (153.75, 95.75), (150.0, 95.75)])
    zone("GND", [(152.0, 96.45), (153.65, 96.45), (153.65, 98.2), (157.2, 98.2), (157.2, 100.35),
                 (159.15, 100.35), (159.15, 102.75), (152.0, 102.75)])
    zone("PH", [(151.2, 100.7), (151.98, 100.7), (151.98, 102.95), (156.5, 102.95), (156.5, 105.5),
                (159.05, 105.5), (159.05, 107.85), (156.5, 107.85), (156.5, 109.55), (154.0, 109.55),
                (154.0, 104.6), (151.2, 104.6)])

    track("GND", [(150.35, 100.95), (150.35, 99.9)], 0.4)  # pin 7 GND -> exposed pad
    # stitching vias from the hot-loop GND zone to the bottom GND pour (sites from find_via_sites.py)
    for x, y in ((152.8, 98.05), (152.6, 100.05), (154.1, 99.45), (154.3, 101.25), (153.3, 101.75)):
        via("GND", x, y)

    # thermal vias in U2's exposed pad (GND), 3 x 2
    for x in (148.9, 149.72, 150.54):
        for y in (98.62, 99.54):
            via("GND", x, y, 0.5, 0.3)

    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(dst, b)
    print(f"saved {dst}")


if __name__ == "__main__":
    main()
