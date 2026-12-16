#!/usr/bin/env python3
"""V3.2 step 6: mounting holes sized for the frame's M2 self-tapping screws.

The two NPTH at the USB end (182.835, 93.489 / 97.807) sit on the Internal-Frame's
1.75 mm pilot holes (frame x 62.36, z -9.64 / -5.33 in hardware/cad/Sesame-ESP32-v122.step,
4.31 mm apart against the board's 4.318; see hardware/cad/tools/pcb_frame_fit.py). Their
position is kept. The frame's other pilot holes under the board fall on the S0 header,
Q_USB, the U6 header and the ESP32 antenna keep-out, so no hole is added.

- Both holes 2.032 -> 2.1 mm: an M2 screw clears it even at JLCPCB's -0.08 mm drill
  tolerance (2.02 mm), and 0.50 mm of board is left to the edge (2.2 mm would leave 0.45,
  about 0.11 mm at worst-case outline, drill and position tolerance). The cover wall is
  0.4-0.5 mm past the board edge there, so the outline cannot grow to make up for it.
- A front-copper keep-out (tracks and vias) of radius 2.2 mm round each hole, the
  screw head (pan head, 4.0 mm) plus margin. Pads and the GND pour stay allowed:
  LED1.1 (GND) is 2.19 mm away and the screw floats in plastic.
- IO45 ran on the front 1.33 mm from the lower hole: its two front tracks from the via at
  (176.388, 96.03) to the edge run at (183.754, 100.729), and that via, are removed here;
  tools/bridge_net.py routes it back on the back (see mount_step.sh).

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/mount_holes.py IN.kicad_pcb OUT.kicad_pcb
"""
import math
import sys

import pcbnew

mm, MM = pcbnew.FromMM, pcbnew.ToMM
HOLES = [(182.835, 93.489), (182.835, 97.807)]
DRILL = 2.1
KEEPOUT_R = 2.2


def at(p, x, y, tol=0.02):
    return abs(MM(p.x) - x) < tol and abs(MM(p.y) - y) < tol


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)

    done = 0
    for fp in b.GetFootprints():
        for p in fp.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH and any(at(p.GetPosition(), *h) for h in HOLES):
                p.SetDrillSize(pcbnew.VECTOR2I(mm(DRILL), mm(DRILL)))
                p.SetSize(pcbnew.F_Cu, pcbnew.VECTOR2I(mm(DRILL), mm(DRILL)))
                done += 1
    if done != 2:
        raise SystemExit(f"found {done} mounting holes, expected 2")

    cut = [((176.388, 96.03), (179.055, 96.03)), ((179.055, 96.03), (183.754, 100.729))]
    for p0, p1 in cut:
        t = next((t for t in b.GetTracks()
                  if t.GetClass() == "PCB_TRACK" and t.GetNetname() == "IO45" and t.GetLayer() == pcbnew.F_Cu
                  and ((at(t.GetStart(), *p0) and at(t.GetEnd(), *p1)) or (at(t.GetStart(), *p1) and at(t.GetEnd(), *p0)))),
                 None)
        if t is None:
            raise SystemExit(f"no IO45 front track {p0}-{p1}")
        b.Delete(t)
    # The via at (176.388, 96.03) only fed those front tracks: drop it and end the back
    # track from (171.1, 96.2) there instead, so the back route joins it without a via.
    via = next((t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == "IO45"
                and at(t.GetPosition(), 176.388, 96.03)), None)
    if via is None:
        raise SystemExit("no IO45 via at (176.388, 96.03)")
    b.Delete(via)

    for x, y in HOLES:
        z = pcbnew.ZONE(b)
        z.SetIsRuleArea(True)
        z.SetLayer(pcbnew.F_Cu)
        z.SetDoNotAllowTracks(True)
        z.SetDoNotAllowVias(True)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        z.SetDoNotAllowZoneFills(False)
        z.SetZoneName("mount-screw-head")
        o = z.Outline()
        o.NewOutline()
        n = 48
        for i in range(n):
            a = 2 * math.pi * i / n
            o.Append(mm(x + KEEPOUT_R * math.cos(a)), mm(y + KEEPOUT_R * math.sin(a)))
        b.Add(z)

    pcbnew.SaveBoard(dst, b)


if __name__ == "__main__":
    main()
