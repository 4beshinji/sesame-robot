#!/usr/bin/env python3
"""Widen the tracks of a net as far as the board allows, each to the widest of --widths that fits.

Every track of NET at least --from wide is tried at each width of --widths, widest first,
and keeps the first that is clear of other-net copper (clearance), holes (hole clearance),
the board edge (copper-to-edge clearance) and keep-out rule areas that forbid tracks.
Tracks are done one after another on the live board, so each sees the ones widened
before it. Low-priority pours (below --solid-priority) are not obstacles: they refill.
Rules come from the board's design settings; run DRC afterwards.

  tools/kicad-docker python3 tools/widen_tracks.py IN.kicad_pcb OUT.kicad_pcb 5V_SERVO \
      --widths 1.5 1.2 1.0 0.8 [--from 0.5]
"""
import argparse
import math

import pcbnew

COPPER = [pcbnew.F_Cu, pcbnew.B_Cu]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("out")
    ap.add_argument("net")
    ap.add_argument("--widths", type=float, nargs="+", required=True)
    ap.add_argument("--from", dest="min_from", type=float, default=0.5,
                    help="only tracks at least this wide (leave signal stubs alone)")
    ap.add_argument("--solid-priority", type=int, default=100)
    a = ap.parse_args()
    mm, MM = pcbnew.FromMM, pcbnew.ToMM
    b = pcbnew.LoadBoard(a.board)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    ds = b.GetDesignSettings()
    clr, hole_clr, edge_clr = ds.m_MinClearance, ds.m_HoleClearance, ds.m_CopperEdgeClearance

    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline, True)
    edge_segs = []
    for oi in range(outline.OutlineCount()):
        ch = outline.Outline(oi)
        n = ch.PointCount()
        edge_segs += [pcbnew.SHAPE_SEGMENT(ch.CPoint(k), ch.CPoint((k + 1) % n), 0) for k in range(n)]
    keepouts = [z for z in b.Zones() if z.GetIsRuleArea() and z.GetDoNotAllowTracks()]
    solid = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetAssignedPriority() >= a.solid_priority
             and z.GetNetname() != a.net]

    def fits(t, w):
        layer = t.GetLayer()
        seg = pcbnew.SHAPE_SEGMENT(t.GetStart(), t.GetEnd(), w)
        if any(e.Collide(seg, edge_clr) for e in edge_segs):
            return False
        for z in keepouts:
            if z.IsOnLayer(layer) and z.Outline().Collide(seg, 0):
                return False
        for z in solid:
            if z.IsOnLayer(layer) and z.GetFilledPolysList(layer).Collide(seg, clr):
                return False
        box = t.GetBoundingBox()
        box.Inflate(w + mm(1))
        for o in b.GetTracks():
            if not o.GetBoundingBox().Intersects(box):
                continue
            if o.GetClass() == "PCB_VIA" and o.GetNetname() != a.net:
                if seg.Collide(pcbnew.SHAPE_CIRCLE(o.GetPosition(), o.GetDrill() // 2), hole_clr):
                    return False
            if o.GetNetname() != a.net and o.IsOnLayer(layer) and o.GetEffectiveShape(layer).Collide(seg, clr):
                return False
        for fp in b.GetFootprints():
            if not fp.GetBoundingBox().Intersects(box):
                continue
            for p in fp.Pads():
                mine = p.GetNetname() == a.net and p.GetNetname()
                if p.HasHole() and not mine and p.GetEffectiveHoleShape().Collide(seg, hole_clr):
                    return False
                if not mine and p.IsOnLayer(layer) and p.GetEffectiveShape(layer).Collide(seg, clr):
                    return False
        return True

    tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetname() == a.net
              and t.GetWidth() >= mm(a.min_from) - 1]
    for t in sorted(tracks, key=lambda t: -t.GetLength()):
        w0 = t.GetWidth()
        for w in sorted(a.widths, reverse=True):
            if mm(w) <= w0:
                break
            if fits(t, mm(w)):
                t.SetWidth(mm(w))
                break
        s, e = t.GetStart(), t.GetEnd()
        print(f"{t.GetLayerName():12} ({MM(s.x):.2f},{MM(s.y):.2f})-({MM(e.x):.2f},{MM(e.y):.2f})"
              f" {MM(w0):.2f} -> {MM(t.GetWidth()):.2f} mm")
    pcbnew.SaveBoard(a.out, b)


if __name__ == "__main__":
    main()
