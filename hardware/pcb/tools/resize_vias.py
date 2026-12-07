#!/usr/bin/env python3
"""Bring every via up to a minimum size, nudging the ones that then hit other copper.

1. Vias below --min (diameter, drill) get that size. Vias whose annular ring is too
   thin but whose diameter is fine keep their diameter and get a smaller drill
   (down to the minimum drill), so they do not grow.
2. Each via that changed is checked: copper clearance to other nets on both layers,
   hole clearance, hole-to-hole and board edge. A via that fails is moved to the
   nearest free spot within --reach, and the ends of its tracks move with it (each
   moved track is checked too). Vias that cannot be placed are listed and left at
   the new size in place, for a hand fix.
3. With --dogleg R, a via that cannot move that way moves up to R mm while its tracks
   stay where they are: a short stub on each layer joins the old spot to the new one.

Low-priority pours (below --solid-priority) are not obstacles: they refill.
Rules come from the board's design settings.

  tools/kicad-docker python3 tools/resize_vias.py IN.kicad_pcb OUT.kicad_pcb [--min 0.5 0.3] [--reach 0.5]
"""
import argparse
import math

import pcbnew

COPPER = [pcbnew.F_Cu, pcbnew.B_Cu]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("out")
    ap.add_argument("--min", type=float, nargs=2, default=(0.5, 0.3), metavar=("DIA", "DRILL"))
    ap.add_argument("--annular", type=float, default=0.1)
    ap.add_argument("--reach", type=float, default=0.5)
    ap.add_argument("--check-all", action="store_true", help="check and nudge every via, not only resized ones")
    ap.add_argument("--dogleg", type=float, default=0.0, metavar="R",
                    help="if no straight move fits, move up to R mm and add a stub per layer")
    ap.add_argument("--step", type=float, default=0.025)
    ap.add_argument("--solid-priority", type=int, default=100)
    a = ap.parse_args()
    mm, MM = pcbnew.FromMM, pcbnew.ToMM
    b = pcbnew.LoadBoard(a.board)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    ds = b.GetDesignSettings()
    clr = ds.m_MinClearance
    hole_clr = ds.m_HoleClearance
    h2h = ds.m_HoleToHoleMin
    edge_clr = ds.m_CopperEdgeClearance
    min_d, min_drill, ring = mm(a.min[0]), mm(a.min[1]), mm(a.annular)

    # ---- 1. resize ----
    changed = []
    for t in b.GetTracks():
        if t.GetClass() != "PCB_VIA":
            continue
        d, dr = t.GetWidth(pcbnew.F_Cu), t.GetDrill()
        nd, ndr = d, dr
        if dr < min_drill:
            ndr = min_drill
        if nd < min_d:
            nd = min_d
        if (nd - ndr) / 2 < ring:
            # thin ring: shrink the drill if that is enough, else grow the via
            if nd - 2 * ring >= min_drill:
                ndr = nd - 2 * ring
            else:
                nd = ndr + 2 * ring
        if (nd, ndr) != (d, dr):
            t.SetWidth(nd)
            t.SetDrill(ndr)
            changed.append((t, (MM(d), MM(dr)), (MM(nd), MM(ndr))))
    print(f"resized {len(changed)} vias")

    # ---- geometry helpers ----
    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline, True)
    edge_segs = []
    for oi in range(outline.OutlineCount()):
        ch = outline.Outline(oi)
        n = ch.PointCount()
        for k in range(n):
            p, q = ch.CPoint(k), ch.CPoint((k + 1) % n)
            edge_segs.append((p.x, p.y, q.x, q.y))

    def seg_dist(c, px, py, qx, qy):
        dx, dy = qx - px, qy - py
        L = dx * dx + dy * dy
        t = 0 if L == 0 else max(0, min(1, ((c.x - px) * dx + (c.y - py) * dy) / L))
        return math.hypot(c.x - px - t * dx, c.y - py - t * dy)

    def edge_dist(c):
        return min(seg_dist(c, *s) for s in edge_segs)

    solid_zones = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetAssignedPriority() >= a.solid_priority]

    def local_items(c, net, skip, r=mm(2.5 + max(a.reach, a.dogleg))):
        """other-net copper shapes per layer and all holes near c"""
        others = {l: [] for l in COPPER}
        holes = []
        box = pcbnew.BOX2I(pcbnew.VECTOR2I(c.x - r, c.y - r), pcbnew.VECTOR2L(2 * r, 2 * r))
        for t in b.GetTracks():
            if t.m_Uuid.AsString() in skip or not t.GetBoundingBox().Intersects(box):
                continue
            if t.GetClass() == "PCB_VIA":
                holes.append((t.GetPosition(), t.GetDrill(), t.GetNetname()))
            if t.GetNetname() == net:
                continue
            for l in COPPER:
                if t.IsOnLayer(l):
                    others[l].append(t.GetEffectiveShape(l))
        for fp in b.GetFootprints():
            if not fp.GetBoundingBox().Intersects(box):
                continue
            for p in fp.Pads():
                if p.HasHole():
                    holes.append((p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y), p.GetNetname()))
                if p.GetNetname() == net and p.GetNetname():
                    continue
                for l in COPPER:
                    if p.IsOnLayer(l):
                        others[l].append(p.GetEffectiveShape(l))
        for z in solid_zones:
            if z.GetNetname() == net:
                continue
            for l in COPPER:
                if z.IsOnLayer(l):
                    others[l].append(z.GetFilledPolysList(l))
        return others, holes

    def via_fits(c, d, dr, others, holes):
        if not outline.Contains(c) or edge_dist(c) < d / 2 + edge_clr:
            return False
        cu = pcbnew.SHAPE_CIRCLE(c, d // 2)
        hole = pcbnew.SHAPE_CIRCLE(c, dr // 2)
        for l in COPPER:
            for o in others[l]:
                if o.Collide(cu, clr) or o.Collide(hole, hole_clr):
                    return False
        for hp, hd, _ in holes:
            if (hp - c).EuclideanNorm() < h2h + (hd + dr) / 2:
                return False
        return True

    def track_fits(a_, b_, w, layer, others, holes, net):
        seg = pcbnew.SHAPE_SEGMENT(a_, b_, w)
        for o in others[layer]:
            if o.Collide(seg, clr):
                return False
        for hp, hd, hnet in holes:
            if hnet != net and seg.Collide(pcbnew.SHAPE_CIRCLE(hp, hd // 2), hole_clr):
                return False
        return True

    # ---- 2. check and nudge ----
    tracks = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK"]
    moved, stuck = [], []
    step = mm(a.step)
    reach = int(a.reach / a.step)
    def ring_cands(n):
        return sorted(((i, j) for i in range(-n, n + 1) for j in range(-n, n + 1)
                       if 0 < i * i + j * j <= n * n), key=lambda ij: ij[0] ** 2 + ij[1] ** 2)
    cands = ring_cands(reach)
    dog_cands = ring_cands(int(a.dogleg / a.step)) if a.dogleg else []
    doglegged = []
    if a.check_all:
        done = {v.m_Uuid.AsString() for v, _, _ in changed}
        for t in b.GetTracks():
            if t.GetClass() == "PCB_VIA" and t.m_Uuid.AsString() not in done:
                sz = (MM(t.GetWidth(pcbnew.F_Cu)), MM(t.GetDrill()))
                changed.append((t, sz, sz))
    for v, old, new in changed:
        c0 = v.GetPosition()
        net = v.GetNetname()
        d, dr = v.GetWidth(pcbnew.F_Cu), v.GetDrill()
        ends = []  # (track, which end) of same-net tracks ending on the via
        for t in tracks:
            if t.GetNetname() != net:
                continue
            if (t.GetStart() - c0).EuclideanNorm() < mm(0.01):
                ends.append((t, "s"))
            elif (t.GetEnd() - c0).EuclideanNorm() < mm(0.01):
                ends.append((t, "e"))
        skip = {v.m_Uuid.AsString()} | {t.m_Uuid.AsString() for t, _ in ends}
        others, holes = local_items(c0, net, skip)
        if via_fits(c0, d, dr, others, holes):
            continue
        best = None
        for i, j in cands:
            c = pcbnew.VECTOR2I(c0.x + i * step, c0.y + j * step)
            if not via_fits(c, d, dr, others, holes):
                continue
            ok = True
            for t, which in ends:
                far = t.GetEnd() if which == "s" else t.GetStart()
                if not track_fits(far, c, t.GetWidth(), t.GetLayer(), others, holes, net):
                    ok = False
                    break
            if ok:
                best = c
                break
        if best is None and dog_cands:
            # keep the tracks; join old spot and new via with a stub on each layer
            widths = {}
            for t, _ in ends:
                widths[t.GetLayer()] = min(widths.get(t.GetLayer(), t.GetWidth()), t.GetWidth())
            for i, j in dog_cands:
                c = pcbnew.VECTOR2I(c0.x + i * step, c0.y + j * step)
                if via_fits(c, d, dr, others, holes) and all(
                        track_fits(c0, c, w, l, others, holes, net) for l, w in widths.items()):
                    for l, w in widths.items():
                        s_ = pcbnew.PCB_TRACK(b)
                        s_.SetStart(c0)
                        s_.SetEnd(c)
                        s_.SetWidth(w)
                        s_.SetLayer(l)
                        s_.SetNet(v.GetNet())
                        b.Add(s_)
                    v.SetPosition(c)
                    doglegged.append((v, c0, c))
                    break
            else:
                stuck.append((v, old, new))
            continue
        if best is None:
            stuck.append((v, old, new))
            continue
        v.SetPosition(best)
        for t, which in ends:
            if which == "s":
                t.SetStart(best)
            else:
                t.SetEnd(best)
        moved.append((v, c0, best))

    for v, c0, c in moved:
        print(f"  moved {v.GetNetname():10} via ({MM(c0.x):.2f},{MM(c0.y):.2f}) -> ({MM(c.x):.2f},{MM(c.y):.2f})"
              f"  {MM((c - c0).EuclideanNorm()):.2f} mm")
    for v, c0, c in doglegged:
        print(f"  dogleg {v.GetNetname():10} via ({MM(c0.x):.2f},{MM(c0.y):.2f}) -> ({MM(c.x):.2f},{MM(c.y):.2f})"
              f"  {MM((c - c0).EuclideanNorm()):.2f} mm")
    for v, old, new in stuck:
        p = v.GetPosition()
        print(f"  STUCK {v.GetNetname():10} via ({MM(p.x):.2f},{MM(p.y):.2f}) {old[0]}/{old[1]} -> {new[0]:.2f}/{new[1]:.2f}")
    print(f"{len(changed)} checked, {len(moved)} moved, {len(doglegged)} doglegged, {len(stuck)} need a hand fix")
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(a.out, b)
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
