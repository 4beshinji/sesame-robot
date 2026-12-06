#!/usr/bin/env python3
"""Find spots where a stitching via of NET can be placed between two copper fills.

Searches inside the filled area of NET on the top layer that contains the given pad
(e.g. D1.2) for points where a via also lands fully inside NET's bottom-layer fill
and keeps the board clearance from every other-net item. Prints candidates in mm,
best (farthest from other copper) first.

  tools/kicad-docker python3 tools/find_via_sites.py board.kicad_pcb D1.2 [NET=GND] [dia=0.6] [drill=0.3]
"""
import sys

import pcbnew


def main():
    path, padref = sys.argv[1], sys.argv[2]
    net = sys.argv[3] if len(sys.argv) > 3 else "GND"
    dia = pcbnew.FromMM(float(sys.argv[4]) if len(sys.argv) > 4 else 0.6)
    board = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    clearance = board.GetDesignSettings().m_MinClearance + pcbnew.FromMM(0.05)
    hole_clr = board.GetDesignSettings().m_HoleToHoleMin

    ref, num = padref.split(".")
    pad = next(p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num)

    def fills(layer):
        out = pcbnew.SHAPE_POLY_SET()
        for z in board.Zones():
            if z.GetNetname() == net and z.IsOnLayer(layer):
                out.Append(z.GetFilledPolysList(layer))
        return out

    top, bot = fills(pcbnew.F_Cu), fills(pcbnew.B_Cu)
    island = None
    for i in range(top.OutlineCount()):
        one = pcbnew.SHAPE_POLY_SET()
        one.AddOutline(top.Outline(i))
        if one.Collide(pad.GetEffectiveShape(pcbnew.F_Cu), 0):
            island = one
            break
    if island is None:
        sys.exit(f"{padref} touches no {net} fill on the top layer")

    others = []
    drills = []
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            drills.append(t.GetPosition())
        if t.GetNetname() != net:
            others.append(t)
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.HasHole():
                drills.append(p.GetPosition())
            if p.GetNetname() != net:
                others.append(p)

    bbox = island.BBox()
    step = pcbnew.FromMM(0.1)
    r = dia // 2
    found = []
    for x in range(bbox.GetX(), bbox.GetRight(), step):
        for y in range(bbox.GetY(), bbox.GetBottom(), step):
            c = pcbnew.VECTOR2I(x, y)
            circle = pcbnew.SHAPE_CIRCLE(c, r)
            if not island.Contains(c) or not bot.Contains(c):
                continue
            # whole via pad must sit inside both fills
            ring = [pcbnew.VECTOR2I(x + dx, y + dy) for dx, dy in
                    ((r, 0), (-r, 0), (0, r), (0, -r), (r * 7 // 10, r * 7 // 10),
                     (-r * 7 // 10, r * 7 // 10), (r * 7 // 10, -r * 7 // 10), (-r * 7 // 10, -r * 7 // 10))]
            if not all(island.Contains(q) and bot.Contains(q) for q in ring):
                continue
            ok, nearest = True, 10**12
            for o in others:
                for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
                    if not o.IsOnLayer(layer):
                        continue
                    if o.GetEffectiveShape(layer).Collide(circle, clearance):
                        ok = False
                        break
                if not ok:
                    break
            if not ok:
                continue
            if any((d - c).EuclideanNorm() < hole_clr + dia for d in drills):
                continue
            found.append(c)
    print(f"{len(found)} candidate sites for a {pcbnew.ToMM(dia)} mm via on {net} near {padref}")
    # spread out: greedy pick sites at least 1 mm apart, closest to the pad first
    pp = pad.GetPosition()
    found.sort(key=lambda c: (c - pp).EuclideanNorm())
    picked = []
    for c in found:
        if all((c - p).EuclideanNorm() > pcbnew.FromMM(1.0) for p in picked):
            picked.append(c)
    for c in picked[:10]:
        print(f"  x={pcbnew.ToMM(c.x):.2f} y={pcbnew.ToMM(c.y):.2f}  dist_to_pad={pcbnew.ToMM((c - pp).EuclideanNorm()):.2f} mm")


if __name__ == "__main__":
    main()
