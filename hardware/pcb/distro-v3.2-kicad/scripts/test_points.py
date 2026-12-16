#!/usr/bin/env python3
"""V3.2 step 11c: bare test pads on the bottom, each centred on a via of its net.

A 1.0 mm round SMD pad (TestPoint_Pad_D1.0mm: copper and mask, no paste) on B.Cu over an
existing via needs no new track. Each net takes the via where the pad keeps the most
room to other-net copper and holes (at least the board's clearance); GND takes the GND
via nearest to the VSYS pad. Pads are excluded from the BOM and position files; the net
name is printed next to each on the bottom silkscreen.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/test_points.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

NETS = ["VSYS", "5V_SERVO", "3V3", "IO3", "VBAT_RAW", "GND"]  # BUCK_EN has no via: probe R17 pad 1
LABEL = {"5V_SERVO": "5V", "VBAT_RAW": "VBAT"}
D = 1.0  # pad diameter, mm


def main():
    src, out = sys.argv[1:3]
    mm, MM = pcbnew.FromMM, pcbnew.ToMM
    b = pcbnew.LoadBoard(src)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    ds = b.GetDesignSettings()
    clr, hole_clr, edge_clr = ds.m_MinClearance, ds.m_HoleClearance, ds.m_CopperEdgeClearance
    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline, True)
    tracks = list(b.GetTracks())
    placed = {}
    pads = [p for f in b.GetFootprints() for p in f.Pads()]

    def gap(sh, c, limit):
        """Gap (nm) between shape sh and circle c, capped at limit (binary search)."""
        if sh.Collide(c, 0):
            return -1
        if not sh.Collide(c, limit):
            return limit
        lo, hi = 0, limit
        while hi - lo > mm(0.01):
            m = (lo + hi) // 2
            lo, hi = (lo, m) if sh.Collide(c, m) else (m, hi)
        return lo

    edges = []
    for oi in range(outline.OutlineCount()):
        ch = outline.Outline(oi)
        n = ch.PointCount()
        edges += [pcbnew.SHAPE_SEGMENT(ch.CPoint(k), ch.CPoint((k + 1) % n), 0) for k in range(n)]

    def room(net, pos):
        """Smallest margin (nm) over the rule of a D pad at pos on B.Cu: clearance to
        other-net copper, hole clearance, edge clearance. >= 0 means it fits."""
        c = pcbnew.SHAPE_CIRCLE(pos, mm(D) // 2)
        lim = mm(3)
        best = lim
        near = lambda q: (q - pos).EuclideanNorm() < mm(8)
        for t in tracks:
            if t.GetClass() == "PCB_VIA":
                if not near(t.GetPosition()) or t.GetPosition() == pos:
                    continue
                d = (t.GetPosition() - pos).EuclideanNorm() - mm(D) // 2 - t.GetDrill() // 2
                best = min(best, d - hole_clr)
            if t.GetNetname() != net and t.IsOnLayer(pcbnew.B_Cu):
                if not t.GetBoundingBox().Intersects(pcbnew.BOX2I(pos - pcbnew.VECTOR2I(lim, lim),
                                                                  pcbnew.VECTOR2I(2 * lim, 2 * lim))):
                    continue
                best = min(best, gap(t.GetEffectiveShape(pcbnew.B_Cu), c, lim) - clr)
        for p in pads:
            if not near(p.GetPosition()):
                continue
            if p.HasHole():
                best = min(best, gap(p.GetEffectiveHoleShape(), c, lim) - hole_clr)
            if p.GetNetname() != net and p.IsOnLayer(pcbnew.B_Cu):
                best = min(best, gap(p.GetEffectiveShape(pcbnew.B_Cu), c, lim) - clr)
        for e in edges:
            best = min(best, gap(e, c, lim) - edge_clr)
        for q in placed.values():
            best = min(best, (q - pos).EuclideanNorm() - mm(D + 1.5))
        return best

    for net in NETS:
        vias = [t for t in tracks if t.GetClass() == "PCB_VIA" and t.GetNetname() == net]
        if net == "GND":
            ref = placed["VSYS"]
            vias = sorted(vias, key=lambda v: (v.GetPosition() - ref).EuclideanNorm())[:40]
            cands = [(room(net, v.GetPosition()), v) for v in vias]
            ok = [c for c in cands if c[0] >= mm(0.1)]
            g, v = ok[0] if ok else max(cands, key=lambda c: c[0])
        else:
            cands = [(room(net, v.GetPosition()), v) for v in vias]
            if not cands:
                print(f"{net}: no via, skipped")
                continue
            g, v = max(cands, key=lambda c: c[0])
        if g < 0:
            print(f"{net}: best via has {MM(g):.2f} mm room, skipped")
            continue
        pos = v.GetPosition()
        f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/TestPoint.pretty", "TestPoint_Pad_D1.0mm")
        f.SetReference(f"TP{len(placed) + 1}")
        f.SetValue(LABEL.get(net, net))
        f.SetPosition(pos)
        b.Add(f)
        f.Flip(pos, pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        f.SetAttributes(f.GetAttributes() | pcbnew.FP_EXCLUDE_FROM_POS_FILES | pcbnew.FP_EXCLUDE_FROM_BOM)
        for p in f.Pads():
            p.SetNet(v.GetNet())
            p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
        f.Reference().SetVisible(False)
        val = f.Value()
        val.SetVisible(True)
        val.SetLayer(pcbnew.B_SilkS)
        val.SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        val.SetTextThickness(mm(0.15))
        val.SetPosition(pcbnew.VECTOR2I(pos.x, pos.y + mm(1.55)))
        placed[net] = pos
        print(f"{f.GetReference()} {net}: via ({MM(pos.x):.2f}, {MM(pos.y):.2f}), room {MM(g):.2f} mm")
    pcbnew.SaveBoard(out, b)


if __name__ == "__main__":
    main()
