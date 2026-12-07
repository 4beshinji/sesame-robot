#!/usr/bin/env python3
"""Make room for vias that break clearance by sliding the other-net tracks in the way.

For each via given (X,Y), positions near it are tried, nearest first (up to --reach;
the via's own tracks get a stub on each layer from the old spot). At a position, every
other-net track the via (or its stubs) hits is slid sideways, perpendicular to itself,
by the smallest offset that clears; its ends move too, unless an end sits on a via or
pad (then that end stays and the track pivots), and the tracks joined to a moved end
follow it. A track that cannot slide (both ends held, or no clear offset) gets a local
45-degree jog around the via instead. A slid track must clear everything else. A position whose obstacles are not
all tracks (pads, vias, holes, solid zones, the edge) is skipped.

Copper, hole, hole-to-hole and edge rules come from the board; pours below
--solid-priority refill and are not obstacles.

  tools/kicad-docker python3 tools/shove_via.py IN.kicad_pcb OUT.kicad_pcb X,Y [X,Y ...] [--reach 0.6]
"""
import argparse
import math

import pcbnew

mm, MM = pcbnew.FromMM, pcbnew.ToMM
COPPER = [pcbnew.F_Cu, pcbnew.B_Cu]


def V(p):
    """copy a point: PCB_TRACK.GetStart()/GetEnd() return live references"""
    return pcbnew.VECTOR2I(p.x, p.y)


def K(x):
    return x if isinstance(x, str) else x.m_Uuid.AsString()


def add(out, h):
    if all(K(o) != K(h) for o in out):
        out.append(h)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("out")
    ap.add_argument("spots", nargs="+")
    ap.add_argument("--reach", type=float, default=0.6)
    ap.add_argument("--step", type=float, default=0.05)
    ap.add_argument("--max-shove", type=float, default=0.8)
    ap.add_argument("--solid-priority", type=int, default=100)
    ap.add_argument("--depth", type=int, default=1, help="how many levels a shove may push on")
    ap.add_argument("--why", action="store_true", help="for a stuck via, list what blocks its own spot")
    a = ap.parse_args()
    b = pcbnew.LoadBoard(a.board)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    ds = b.GetDesignSettings()
    clr, hole_clr, h2h, edge_clr = ds.m_MinClearance, ds.m_HoleClearance, ds.m_HoleToHoleMin, ds.m_CopperEdgeClearance
    solid = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetAssignedPriority() >= a.solid_priority]
    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline, True)
    edges = []
    for oi in range(outline.OutlineCount()):
        ch = outline.Outline(oi)
        for k in range(ch.PointCount()):
            edges.append(pcbnew.SEG(ch.CPoint(k), ch.CPoint((k + 1) % ch.PointCount())))
    pads = [p for f in b.GetFootprints() for p in f.Pads()]

    def edge_ok(shape_pts_radius):
        for c, r in shape_pts_radius:
            if not outline.Contains(c):
                return False
            if min(e.Distance(c) for e in edges) < r + edge_clr:
                return False
        return True

    def near(c, r):
        box = pcbnew.BOX2I(pcbnew.VECTOR2I(c.x - r, c.y - r), pcbnew.VECTOR2L(2 * r, 2 * r))
        tr = [t for t in b.GetTracks() if t.GetBoundingBox().Intersects(box)]
        pd = [p for p in pads if p.GetBoundingBox().Intersects(box)]
        return tr, pd

    def hits(item_shape, layer, net, width_r, items, skip):
        """other-net items on layer colliding with item_shape (copper) -> list"""
        tr, pd = items
        out = []
        for t in tr:
            if K(t) in skip or t.GetNetCode() == net or not t.IsOnLayer(layer):
                continue
            if pcbnew.SHAPE.Collide(t.GetEffectiveShape(layer), item_shape, clr):
                out.append(t)
        for p in pd:
            if p.GetNetCode() == net and p.GetNetCode() != 0:
                continue
            if p.IsOnLayer(layer) and pcbnew.SHAPE.Collide(p.GetEffectiveShape(layer), item_shape, clr):
                out.append(p)
        for z in solid:
            if z.GetNetCode() != net and z.IsOnLayer(layer) and z.GetFilledPolysList(layer).Collide(item_shape, clr):
                out.append(z)
        return out

    def hole_hits(shape, net, items, skip, is_hole_dr=None, at=None):
        """holes of other nets within hole clearance of copper shape; if is_hole_dr, also hole-to-hole"""
        tr, pd = items
        out = []
        for t in tr:
            if t.GetClass() != "PCB_VIA" or K(t) in skip:
                continue
            hc = pcbnew.SHAPE_CIRCLE(t.GetPosition(), t.GetDrill() // 2)
            if t.GetNetCode() != net and pcbnew.SHAPE.Collide(shape, hc, hole_clr):
                out.append(t)
            elif is_hole_dr and (t.GetPosition() - at).EuclideanNorm() < h2h + (t.GetDrill() + is_hole_dr) / 2:
                out.append(t)
        for p in pd:
            if not p.HasHole():
                continue
            hd = max(p.GetDrillSize().x, p.GetDrillSize().y)
            hc = pcbnew.SHAPE_CIRCLE(p.GetPosition(), hd // 2)
            if p.GetNetCode() != net and pcbnew.SHAPE.Collide(shape, hc, hole_clr):
                out.append(p)
            elif is_hole_dr and (p.GetPosition() - at).EuclideanNorm() < h2h + (hd + is_hole_dr) / 2:
                out.append(p)
        return out

    def track_items(t):
        """everything near a track (the via's neighbourhood may not cover a long one)"""
        bb = t.GetBoundingBox()
        m = mm(1.5)
        box = pcbnew.BOX2I(pcbnew.VECTOR2I(bb.GetX() - m, bb.GetY() - m), pcbnew.VECTOR2L(bb.GetWidth() + 2 * m, bb.GetHeight() + 2 * m))
        return ([u for u in b.GetTracks() if u.GetBoundingBox().Intersects(box)],
                [p for p in pads if p.GetBoundingBox().Intersects(box)])

    def track_conflicts(t, items, skip):
        items = track_items(t)
        seg = pcbnew.SHAPE_SEGMENT(V(t.GetStart()), V(t.GetEnd()), t.GetWidth())
        out = hits(seg, t.GetLayer(), t.GetNetCode(), 0, items, skip | {K(t)})
        for h in hole_hits(seg, t.GetNetCode(), items, skip | {K(t)}):
            add(out, h)
        if not edge_ok([(V(t.GetStart()), t.GetWidth() / 2), (V(t.GetEnd()), t.GetWidth() / 2)]):
            out.append("edge")
        return out

    def anchored(t, p):
        """is track end p held by a via or pad of its net"""
        for v in b.GetTracks():
            if v.GetClass() == "PCB_VIA" and v.GetNetCode() == t.GetNetCode() and (v.GetPosition() - p).EuclideanNorm() < mm(0.01):
                return True
        for q in pads:
            if q.GetNetCode() == t.GetNetCode() and q.IsOnLayer(t.GetLayer()) and \
                    q.GetEffectiveShape(t.GetLayer()).Collide(pcbnew.SHAPE_CIRCLE(p, 1), 0):
                return True
        return False

    def joined(t, p):
        return [u for u in b.GetTracks() if u.GetClass() == "PCB_TRACK" and K(u) != K(t)
                and u.GetNetCode() == t.GetNetCode() and u.GetLayer() == t.GetLayer()
                and ((V(u.GetStart()) - p).EuclideanNorm() < mm(0.01) or (V(u.GetEnd()) - p).EuclideanNorm() < mm(0.01))]

    def via_conflicts(v, stubs, items):
        """other-net items that a via (and its stubs) breaks a rule with"""
        out = []
        c, net, d, dr = v.GetPosition(), v.GetNetCode(), v.GetWidth(pcbnew.F_Cu), v.GetDrill()
        cu = pcbnew.SHAPE_CIRCLE(c, d // 2)
        hole = pcbnew.SHAPE_CIRCLE(c, dr // 2)
        skip = {K(v)} | {K(x) for x in stubs}
        for l in COPPER:
            for h in hits(cu, l, net, 0, items, skip):
                add(out, h)
        for h in hole_hits(cu, net, items, skip, dr, c):
            add(out, h)
        tr, pd = items
        for t in tr:
            if K(t) in skip or t.GetNetCode() == net:
                continue
            for l in COPPER:
                if t.IsOnLayer(l) and pcbnew.SHAPE.Collide(t.GetEffectiveShape(l), hole, hole_clr):
                    add(out, t)
        for p in pd:
            if p.GetNetCode() != net:
                for l in COPPER:
                    if p.IsOnLayer(l) and pcbnew.SHAPE.Collide(p.GetEffectiveShape(l), hole, hole_clr):
                        add(out, p)
        if not edge_ok([(c, d / 2)]):
            out.append("edge")
        for s_ in stubs:
            for h in track_conflicts(s_, items, skip):
                add(out, h)
        return out

    def via_stub_widths(v, c0):
        w = {}
        for t in b.GetTracks():
            if t.GetClass() == "PCB_TRACK" and t.GetNetCode() == v.GetNetCode() and (
                    (V(t.GetStart()) - c0).EuclideanNorm() < mm(0.01) or (V(t.GetEnd()) - c0).EuclideanNorm() < mm(0.01)):
                w[t.GetLayer()] = min(w.get(t.GetLayer(), t.GetWidth()), t.GetWidth())
        return w

    def place_via(v, c0, c, widths):
        """move via v from c0 to c with stubs; returns (stubs, undo)"""
        v.SetPosition(c)
        stubs = []
        if c != c0:
            for l, w in widths.items():
                s_ = pcbnew.PCB_TRACK(b)
                s_.SetStart(c0)
                s_.SetEnd(c)
                s_.SetWidth(w)
                s_.SetLayer(l)
                s_.SetNet(v.GetNet())
                b.Add(s_)
                stubs.append(s_)

        def undo():
            for s_ in stubs:
                b.Remove(s_)
            v.SetPosition(c0)
        return stubs, undo

    def conflicts_of(movers, items):
        out = []
        for u in movers:
            if u.GetClass() == "PCB_VIA":
                for h in via_conflicts(u, [], items):
                    add(out, h)
            else:
                for h in track_conflicts(u, items, set()):
                    add(out, h)
        return [h for h in out if all(isinstance(h, str) or K(h) != K(m) for m in movers)]

    def bump(t, center, must_clear, items):
        """jog a track around center: s -> A -> B (offset) -> C (offset) -> D -> e at 45 degrees.
        For a track whose ends cannot move. Returns an undo callable or None."""
        s0, e0 = V(t.GetStart()), V(t.GetEnd())
        dv = e0 - s0
        L = math.hypot(dv.x, dv.y)
        if L == 0 or center is None:
            return None
        ux, uy = dv.x / L, dv.y / L
        nx, ny = -uy, ux
        tp = (center.x - s0.x) * ux + (center.y - s0.y) * uy
        half = mm(0.55)

        def pt(along, side):
            return pcbnew.VECTOR2I(int(s0.x + along * ux + side * nx), int(s0.y + along * uy + side * ny))
        k = 1
        while k * a.step <= a.max_shove + 1e-9:
            off = mm(k * a.step)
            if tp - half - off < mm(0.05) or tp + half + off > L - mm(0.05):
                k += 1
                continue
            for sgn in (1, -1):
                A, B = pt(tp - half - off, 0), pt(tp - half, sgn * off)
                C, D = pt(tp + half, sgn * off), pt(tp + half + off, 0)
                t.SetEnd(A)
                new = []
                for p0, p1 in [(A, B), (B, C), (C, D), (D, e0)]:
                    n_ = pcbnew.PCB_TRACK(b)
                    n_.SetStart(p0)
                    n_.SetEnd(p1)
                    n_.SetWidth(t.GetWidth())
                    n_.SetLayer(t.GetLayer())
                    n_.SetNet(t.GetNet())
                    b.Add(n_)
                    new.append(n_)

                def undo(new=new):
                    for n_ in new:
                        b.Remove(n_)
                    t.SetEnd(e0)
                if must_clear() and not conflicts_of([t] + new, items):
                    return undo
                undo()
            k += 1
        return None

    def shove(t, must_clear, items, depth, frozen, center=None):
        """move t (track: slide; via: move with stubs) until must_clear() holds and nothing it
        moved breaks a rule; tracks it then hits are shoved too, depth levels deep.
        Returns an undo callable or None."""
        if K(t) in frozen:
            return None
        frozen = frozen | {K(t)}
        if t.GetClass() == "PCB_VIA":
            c0 = t.GetPosition()
            widths = via_stub_widths(t, c0)
            n = int(a.max_shove / a.step)
            for i, j in sorted(((i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if 0 < i * i + j * j <= n * n),
                               key=lambda ij: ij[0] ** 2 + ij[1] ** 2):
                c = pcbnew.VECTOR2I(c0.x + int(i * mm(a.step)), c0.y + int(j * mm(a.step)))
                stubs, undo = place_via(t, c0, c, widths)
                if must_clear() and not via_conflicts(t, stubs, items):
                    return undo
                undo()
            return None
        if t.GetClass() != "PCB_TRACK":
            return None
        s0, e0 = V(t.GetStart()), V(t.GetEnd())
        dv = e0 - s0
        L = math.hypot(dv.x, dv.y)
        if L == 0:
            return None
        nx, ny = -dv.y / L, dv.x / L
        fs, fe = not anchored(t, s0), not anchored(t, e0)
        if not (fs or fe):
            return bump(t, center, must_clear, items)
        js = joined(t, s0) if fs else []
        je = joined(t, e0) if fe else []
        movers = [t] + js + je
        saved = [(u, V(u.GetStart()), V(u.GetEnd())) for u in movers]

        def restore():
            for u, us, ue in saved:
                u.SetStart(us)
                u.SetEnd(ue)
        k = 1
        while k * a.step <= a.max_shove + 1e-9:
            for sgn in (1, -1):
                off = pcbnew.VECTOR2I(int(sgn * nx * mm(k * a.step)), int(sgn * ny * mm(k * a.step)))
                restore()
                ns, ne = (s0 + off if fs else s0), (e0 + off if fe else e0)
                t.SetStart(ns)
                t.SetEnd(ne)
                for u, p_old, p_new in [(u, s0, ns) for u in js] + [(u, e0, ne) for u in je]:
                    if (V(u.GetStart()) - p_old).EuclideanNorm() < mm(0.01):
                        u.SetStart(p_new)
                    else:
                        u.SetEnd(p_new)
                if not must_clear():
                    continue
                cf = conflicts_of(movers, items)
                if not cf:
                    return restore
                if depth <= 0 or any(isinstance(h, str) or h.GetClass() not in ("PCB_TRACK", "PCB_VIA") for h in cf):
                    continue
                undos = []
                good = True
                for h in cf:
                    u = shove(h, lambda h=h: all(isinstance(x, str) or K(x) != K(h) for x in conflicts_of(movers, items)),
                              items, depth - 1, frozen | {K(m) for m in movers}, center)
                    if u is None:
                        good = False
                        break
                    undos.append(u)
                if good and must_clear() and not conflicts_of(movers, items):
                    def undo_all(undos=undos):
                        for u in reversed(undos):
                            u()
                        restore()
                    return undo_all
                for u in reversed(undos):
                    u()
            k += 1
        restore()
        return bump(t, center, must_clear, items)

    def cand_list():
        n = int(a.reach / a.step)
        c = sorted(((i, j) for i in range(-n, n + 1) for j in range(-n, n + 1) if i * i + j * j <= n * n),
                   key=lambda ij: ij[0] ** 2 + ij[1] ** 2)
        return c

    cands = cand_list()
    report = []
    for spot in a.spots:
        x, y = (float(v) for v in spot.split(","))
        c0 = pcbnew.VECTOR2I(mm(x), mm(y))
        v = next((t for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and (t.GetPosition() - c0).EuclideanNorm() < mm(0.03)), None)
        if v is None:
            report.append(f"  no via at {spot}")
            continue
        c0 = v.GetPosition()
        net, d, dr = v.GetNetCode(), v.GetWidth(pcbnew.F_Cu), v.GetDrill()
        ends = [t for t in b.GetTracks() if t.GetClass() == "PCB_TRACK" and t.GetNetCode() == net
                and ((V(t.GetStart()) - c0).EuclideanNorm() < mm(0.01) or (V(t.GetEnd()) - c0).EuclideanNorm() < mm(0.01))]
        widths = {}
        for t in ends:
            widths[t.GetLayer()] = min(widths.get(t.GetLayer(), t.GetWidth()), t.GetWidth())
        items = near(c0, mm(a.reach + a.max_shove + 3))
        done = None
        for i, j in cands:
            c = pcbnew.VECTOR2I(c0.x + int(i * mm(a.step)), c0.y + int(j * mm(a.step)))
            v.SetPosition(c)
            stubs = []
            if c != c0:
                for l, w in widths.items():
                    s_ = pcbnew.PCB_TRACK(b)
                    s_.SetStart(c0)
                    s_.SetEnd(c)
                    s_.SetWidth(w)
                    s_.SetLayer(l)
                    s_.SetNet(v.GetNet())
                    b.Add(s_)
                    stubs.append(s_)
            items = near(c0, mm(a.reach + a.max_shove + 3))

            def blockers():
                return via_conflicts(v, stubs, items)

            undo = []
            ok = True
            for _ in range(8):
                bl = blockers()
                if not bl:
                    break
                t = bl[0]
                if isinstance(t, str) or t.GetClass() not in ("PCB_TRACK", "PCB_VIA"):
                    ok = False
                    break
                u = shove(t, lambda t=t: all(isinstance(x, str) or K(x) != K(t) for x in blockers()),
                          items, a.depth, {K(v)} | {K(x) for x in stubs}, c)
                if u is None:
                    ok = False
                    break
                undo.append(u)
            if ok and not blockers():
                done = (c, len(undo))
                break
            for u in reversed(undo):
                u()
            for s_ in stubs:
                b.Remove(s_)
            v.SetPosition(c0)
        if done:
            c, n = done
            report.append(f"  ok    {v.GetNetname():10} via {spot} -> ({MM(c.x):.2f},{MM(c.y):.2f}), {n} track(s) slid")
        else:
            report.append(f"  STUCK {v.GetNetname():10} via {spot}")
            if a.why:
                c = c0
                stubs = []
                items = near(c0, mm(a.reach + a.max_shove + 3))
                for h in blockers():
                    if isinstance(h, str):
                        report.append("        edge")
                    elif h.GetClass() == "PCB_TRACK":
                        anc = "".join("A" if anchored(h, p) else "-" for p in (V(h.GetStart()), V(h.GetEnd())))
                        report.append(f"        track {h.GetNetname()} {b.GetLayerName(h.GetLayer())} "
                                      f"({MM(V(h.GetStart()).x):.2f},{MM(V(h.GetStart()).y):.2f})->({MM(V(h.GetEnd()).x):.2f},{MM(V(h.GetEnd()).y):.2f}) w{MM(h.GetWidth()):.2f} ends {anc}")
                    elif h.GetClass() == "PCB_VIA":
                        report.append(f"        via {h.GetNetname()} ({MM(h.GetPosition().x):.2f},{MM(h.GetPosition().y):.2f})")
                    elif h.GetClass() == "PAD":
                        report.append(f"        pad {h.GetParentFootprint().GetReference()}.{h.GetNumber()} {h.GetNetname()}")
                    else:
                        report.append(f"        {h.GetClass()} {h.GetNetname()}")
    print("\n".join(report))
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    pcbnew.SaveBoard(a.out, b)
    print(f"saved {a.out}")


if __name__ == "__main__":
    main()
