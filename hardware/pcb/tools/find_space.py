#!/usr/bin/env python3
"""Find places where a footprint fits: no copper of other nets within clearance of
its pads, no overlap of its courtyard with other footprints' courtyards, and the courtyard
inside the board outline with the pads at least the copper-to-edge clearance from it.

Tries a grid of positions in a window and the four right-angle rotations; prints
the fits closest to --near (a REF.PAD), with the pad nets' positions so you can
see which side faces where. Low-priority pours are ignored (they refill).

  tools/kicad-docker python3 tools/find_space.py board.kicad_pcb R9 X0 Y0 X1 Y1 [--near U7.2] [--step 0.05]
"""
import argparse
import math

import pcbnew


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("ref")
    ap.add_argument("box", type=float, nargs=4)
    ap.add_argument("--near")
    ap.add_argument("--step", type=float, default=0.05)
    ap.add_argument("--solid-priority", type=int, default=100)
    ap.add_argument("--top", type=int, default=8)
    a = ap.parse_args()
    mm, MM = pcbnew.FromMM, pcbnew.ToMM
    b = pcbnew.LoadBoard(a.board)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    clr = b.GetDesignSettings().m_MinClearance + mm(0.02)
    fp = next(f for f in b.GetFootprints() if f.GetReference() == a.ref)
    layer = pcbnew.B_Cu if fp.IsFlipped() else pcbnew.F_Cu
    cy_layer = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd

    obstacles = []  # (net, shape)
    for t in b.GetTracks():
        if t.IsOnLayer(layer):
            obstacles.append((t.GetNetname(), t.GetEffectiveShape(layer)))
    courtyards = []
    for f in b.GetFootprints():
        if f.GetReference() == a.ref:
            continue
        for p in f.Pads():
            if p.IsOnLayer(layer):
                obstacles.append((p.GetNetname(), p.GetEffectiveShape(layer)))
        cy = f.GetCourtyard(cy_layer)
        if cy.OutlineCount():
            courtyards.append(cy)
    for z in b.Zones():
        if z.IsOnLayer(layer) and not z.GetIsRuleArea() and z.GetAssignedPriority() >= a.solid_priority:
            obstacles.append((z.GetNetname(), z.GetFilledPolysList(layer)))

    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline, True)
    edge_clr = b.GetDesignSettings().m_CopperEdgeClearance
    edge = []
    for oi in range(outline.OutlineCount()):
        ch = outline.Outline(oi)
        n = ch.PointCount()
        edge += [pcbnew.SHAPE_SEGMENT(ch.CPoint(k), ch.CPoint((k + 1) % n), 0) for k in range(n)]

    def on_board(f):
        for p in f.Pads():
            shp = p.GetEffectiveShape(layer)
            if not outline.Contains(p.GetPosition()) or any(e.Collide(shp, edge_clr) for e in edge):
                return False
        cy = f.GetCourtyard(cy_layer)
        if cy.OutlineCount():
            out = pcbnew.SHAPE_POLY_SET(cy)
            out.BooleanSubtract(outline)
            if out.Area() > 0:
                return False
        return True

    target = None
    if a.near:
        r, n = a.near.split(".")
        f = next(f for f in b.GetFootprints() if f.GetReference() == r)
        target = next(p for p in f.Pads() if p.GetNumber() == n).GetPosition()

    x0, y0, x1, y1 = a.box
    fits = []
    steps_x = int((x1 - x0) / a.step) + 1
    steps_y = int((y1 - y0) / a.step) + 1
    for rot in (0, 90, 180, 270):
        fp.SetOrientationDegrees(rot)
        for i in range(steps_x):
            for j in range(steps_y):
                pos = pcbnew.VECTOR2I(mm(x0 + i * a.step), mm(y0 + j * a.step))
                fp.SetPosition(pos)
                ok = True
                for p in fp.Pads():
                    shp = p.GetEffectiveShape(layer)
                    for net, o in obstacles:
                        if net != p.GetNetname() and o.Collide(shp, clr):
                            ok = False
                            break
                    if not ok:
                        break
                if ok:
                    fp.BuildCourtyardCaches()
                    mine = fp.GetCourtyard(cy_layer)
                    if mine.OutlineCount():
                        for cy in courtyards:
                            inter = pcbnew.SHAPE_POLY_SET(mine)
                            inter.BooleanIntersection(cy)
                            if inter.Area() > 0:
                                ok = False
                                break
                if ok:
                    ok = on_board(fp)
                if ok:
                    d = (pos - target).EuclideanNorm() if target else 0
                    pads = " ".join(f"{p.GetNetname()}@({MM(p.GetPosition().x):.2f},{MM(p.GetPosition().y):.2f})"
                                    for p in fp.Pads())
                    fits.append((d, rot, MM(pos.x), MM(pos.y), pads))
    fits.sort()
    print(f"{len(fits)} fits for {a.ref}")
    shown = []
    for d, rot, x, y, pads in fits:
        if any(math.hypot(x - sx, y - sy) < 0.5 for sx, sy in shown):
            continue
        shown.append((x, y))
        print(f"  ({x:.2f}, {y:.2f}) rot {rot:3d}  dist {MM(int(d)):.2f} mm  {pads}")
        if len(shown) >= a.top:
            break


if __name__ == "__main__":
    main()
