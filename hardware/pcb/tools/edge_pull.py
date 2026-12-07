#!/usr/bin/env python3
"""Pull track corners in from straight board-edge segments to the copper-to-edge rule.

For each track corner closer to an Edge.Cuts line segment than the edge clearance plus
half the track width (plus --extra), the corner moves straight away from that edge by
the shortfall, together with every other track end of the net at the same spot. A
corner on a pad or via is left alone and reported. The edge clearance comes from the
board's design settings (keep the .kicad_pro next to the board).

With --width W, tracks too close to the edge are first narrowed to W (where wider), for
a track squeezed between the edge and a pad row; the corners then move only as far as
the narrower track still needs.

  tools/kicad-docker python3 tools/edge_pull.py IN.kicad_pcb OUT.kicad_pcb [--extra 0.005] [--width W] [NET ...]
"""
import argparse
import math

import pcbnew

mm, MM = pcbnew.FromMM, pcbnew.ToMM


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("out")
    ap.add_argument("nets", nargs="*", help="only these nets (default: all)")
    ap.add_argument("--extra", type=float, default=0.005, help="mm beyond the rule")
    ap.add_argument("--width", type=float, help="narrow moved tracks to this width (mm)")
    a = ap.parse_args()
    b = pcbnew.LoadBoard(a.board)
    clr = MM(b.GetDesignSettings().m_CopperEdgeClearance) + a.extra

    edges = []
    for d in b.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts and d.GetShape() == pcbnew.SHAPE_T_SEGMENT:
            s, e = d.GetStart(), d.GetEnd()
            edges.append(((MM(s.x), MM(s.y)), (MM(e.x), MM(e.y))))
    inside = b.GetBoardEdgesBoundingBox().Centre()
    cx, cy = MM(inside.x), MM(inside.y)

    tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and (not a.nets or t.GetNetname() in a.nets)]

    def too_close(t):
        half = MM(t.GetWidth()) / 2
        for p in (t.GetStart(), t.GetEnd()):
            px, py = MM(p.x), MM(p.y)
            for (x0, y0), (x1, y1) in edges:
                dx, dy = x1 - x0, y1 - y0
                L = math.hypot(dx, dy)
                u = ((px - x0) * dx + (py - y0) * dy) / (L * L)
                if 0 <= u <= 1 and abs((px - x0) * dy - (py - y0) * dx) / L < clr + half - 1e-4:
                    return True
        return False

    if a.width:
        for t in tracks:
            if t.GetWidth() > mm(a.width) and too_close(t):
                t.SetWidth(mm(a.width))
                print(f"  {t.GetNetname()}: track narrowed to {a.width} mm")
    fixed = set()
    for net in sorted({t.GetNetname() for t in tracks}):
        mine = [t for t in tracks if t.GetNetname() == net]
        for t in mine:
            half = MM(t.GetWidth()) / 2
            for get in ("GetStart", "GetEnd"):
                p = getattr(t, get)()
                px, py = MM(p.x), MM(p.y)
                for (x0, y0), (x1, y1) in edges:
                    dx, dy = x1 - x0, y1 - y0
                    L = math.hypot(dx, dy)
                    u = ((px - x0) * dx + (py - y0) * dy) / (L * L)
                    if not 0 <= u <= 1:
                        continue
                    nx, ny = -dy / L, dx / L  # unit normal, pointed inward below
                    if (cx - x0) * nx + (cy - y0) * ny < 0:
                        nx, ny = -nx, -ny
                    dist = (px - x0) * nx + (py - y0) * ny
                    short = clr + half - dist
                    if short <= 1e-4:
                        continue
                    if b.GetPad(p) is not None or any(v.GetClass() == "PCB_VIA" and v.GetNetname() == net
                                                      and (v.GetPosition() - p).EuclideanNorm() < mm(0.01)
                                                      for v in b.GetTracks()):
                        print(f"  {net}: corner ({px:.2f},{py:.2f}) is on a pad or via; left")
                        continue
                    q = pcbnew.VECTOR2I(mm(px + nx * short), mm(py + ny * short))
                    old = pcbnew.VECTOR2I(p.x, p.y)
                    for o in mine:
                        if (o.GetStart() - old).EuclideanNorm() < mm(0.001):
                            o.SetStart(q)
                        if (o.GetEnd() - old).EuclideanNorm() < mm(0.001):
                            o.SetEnd(q)
                    print(f"  {net}: ({px:.2f},{py:.2f}) -> ({MM(q.x):.3f},{MM(q.y):.3f})  {short:.3f} mm in")
                    fixed.add(net)
                    px, py = MM(q.x), MM(q.y)
    print(f"{len(fixed)} net(s) pulled in")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(a.out, b)


if __name__ == "__main__":
    main()
