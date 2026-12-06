#!/usr/bin/env python3
"""Route a connection from a cut-off piece of a net back to the rest of that net.

Finds the group of NET that holds PAD (e.g. D1.2), then runs a grid search over
both copper layers from that group's copper to any copper of NET's main group,
avoiding all other-net copper with the board clearance. Layer changes use vias
that clear both layers and keep the hole-to-hole rule. The result is drawn as
tracks and vias and saved to OUT (or printed only with --dry-run).

  tools/kicad-docker python3 tools/bridge_net.py board.kicad_pcb D1.2 out.kicad_pcb
      [--net GND] [--width 0.3] [--via 0.6 0.3] [--margin 6] [--grid 0.05] [--dry-run]

Check the result with net_islands.py and DRC; the router knows nothing about
current paths, so look at the route before keeping it.
"""
import argparse
import heapq
import math
import os
import sys

import pcbnew

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from net_islands import COPPER, net_groups  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("pad")
    ap.add_argument("out")
    ap.add_argument("--net", default=None, help="net to route (default: the net of PAD)")
    ap.add_argument("--to", default=None, help="REF.PAD whose group is the target (default: largest other group)")
    ap.add_argument("--width", type=float, default=0.3)
    ap.add_argument("--via", type=float, nargs=2, default=(0.6, 0.3))
    ap.add_argument("--margin", type=float, default=6.0)
    ap.add_argument("--grid", type=float, default=0.05)
    ap.add_argument("--via-cost", type=float, default=1.5, help="mm of track one via is worth")
    ap.add_argument("--solid-priority", type=int, default=100,
                    help="other-net zones with at least this priority are obstacles; lower ones are pours")
    ap.add_argument("--avoid", nargs=5, action="append", default=[], metavar=("X0", "Y0", "X1", "Y1", "LAYER"),
                    help="keep new copper out of this box (mm) on layer F, B or FB; repeatable")
    ap.add_argument("--from-pad", action="store_true",
                    help="start from PAD's own copper only, not from everything already joined to it")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    mm = pcbnew.FromMM
    board = pcbnew.LoadBoard(a.board)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    ds = board.GetDesignSettings()
    clr = ds.m_MinClearance + mm(0.02)
    edge_clr = ds.m_CopperEdgeClearance + mm(0.02)
    hole2hole = ds.m_HoleToHoleMin + mm(0.02)
    tw, vd, vdrill = mm(a.width), mm(a.via[0]), mm(a.via[1])

    if a.net is None:
        ref, num = a.pad.split(".")
        fpx = next(f for f in board.GetFootprints() if f.GetReference() == ref)
        a.net = next(p for p in fpx.Pads() if p.GetNumber() == num).GetNetname()
    groups, geom = net_groups(board, a.net, with_geometry=True)
    start = next(g for g in groups if a.pad in g)
    if a.to:
        main_group = next(g for g in groups if a.to in g)
        if main_group is start:
            print(f"{a.pad} and {a.to} are already connected")
            if not a.dry_run:
                pcbnew.SaveBoard(a.out, board)
            return
    else:
        others_g = [g for g in groups if a.pad not in g]
        if not others_g:
            print(f"{a.net} is already in one piece")
            if not a.dry_run:
                pcbnew.SaveBoard(a.out, board)
            return
        main_group = others_g[0]
    start_shapes = [s for k in (start if not a.from_pad else [a.pad]) for s in geom.get(k, [])]
    goal_shapes = [s for k in main_group for s in geom.get(k, [])]

    # search window: around the start group, grown by margin
    bbs = [shp.BBox() for _, shp in start_shapes]
    x0 = min(b.GetX() for b in bbs) - mm(a.margin)
    y0 = min(b.GetY() for b in bbs) - mm(a.margin)
    x1 = max(b.GetRight() for b in bbs) + mm(a.margin)
    y1 = max(b.GetBottom() for b in bbs) + mm(a.margin)
    g = mm(a.grid)
    nx, ny = (x1 - x0) // g + 1, (y1 - y0) // g + 1

    others = {l: [] for l in COPPER}
    drills = []
    smd_pads = []  # same-net SMD pads: no via-in-pad (solder wicking)
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            drills.append((t.GetPosition(), t.GetDrillValue()))
        if t.GetNetname() == a.net:
            continue
        for l in COPPER:
            if t.IsOnLayer(l):
                others[l].append(t.GetEffectiveShape(l))
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.HasHole():
                drills.append((p.GetPosition(), max(p.GetDrillSize().x, p.GetDrillSize().y)))
            if p.GetNetname() == a.net:
                if not p.HasHole() and p.GetNumber():
                    for l in COPPER:
                        if p.IsOnLayer(l):
                            smd_pads.append(p.GetEffectiveShape(l))
                continue
            for l in COPPER:
                if p.IsOnLayer(l):
                    others[l].append(p.GetEffectiveShape(l))
    for z in board.Zones():
        if z.GetNetname() == a.net or z.GetIsRuleArea():
            continue
        # Pours below --solid-priority are refilled around the new copper, so they
        # are not obstacles; higher-priority zones are fixed copper (power planes).
        if z.GetAssignedPriority() < a.solid_priority:
            continue
        for l in COPPER:
            if z.IsOnLayer(l):
                others[l].append(z.GetFilledPolysList(l))
    outline = pcbnew.SHAPE_POLY_SET()
    board.GetBoardPolygonOutlines(outline, True)

    def pt(i, j):
        return pcbnew.VECTOR2I(int(x0 + i * g), int(y0 + j * g))

    # board edge as plain segments (SquaredDistance on a closed outline is 0 inside it)
    edge_segs = []
    for oi in range(outline.OutlineCount()):
        ch = outline.Outline(oi)
        n = ch.PointCount()
        for k in range(n):
            p, q = ch.CPoint(k), ch.CPoint((k + 1) % n)
            edge_segs.append((p.x, p.y, q.x, q.y))

    def edge_dist(c):
        best = float("inf")
        for px, py, qx, qy in edge_segs:
            dx, dy = qx - px, qy - py
            L = dx * dx + dy * dy
            t = 0 if L == 0 else max(0, min(1, ((c.x - px) * dx + (c.y - py) * dy) / L))
            best = min(best, math.hypot(c.x - px - t * dx, c.y - py - t * dy))
        return best

    hole_clr = ds.m_HoleClearance + mm(0.02)
    avoid = []
    for x0_, y0_, x1_, y1_, lay in a.avoid:
        for l, ch in ((pcbnew.F_Cu, "F"), (pcbnew.B_Cu, "B")):
            if ch in lay.upper():
                avoid.append((l, mm(float(x0_)), mm(float(y0_)), mm(float(x1_)), mm(float(y1_))))

    def clear(c, r, layer):
        circ = pcbnew.SHAPE_CIRCLE(c, r)
        if not outline.Contains(c):
            return False
        if edge_dist(c) < r + edge_clr:
            return False
        for l, ax0, ay0, ax1, ay1 in avoid:
            if l == layer and ax0 - r <= c.x <= ax1 + r and ay0 - r <= c.y <= ay1 + r:
                return False
        for d, dd in drills:  # copper to any hole, other net or not
            if (d - c).EuclideanNorm() < r + dd / 2 + hole_clr:
                return False
        return not any(o.Collide(circ, clr) for o in others[layer])

    def touches(shapes, c, layer):
        # the narrower of track and via must reach: a path that starts or ends with a via
        # has no track stub, so the via itself has to overlap the copper it joins
        circ = pcbnew.SHAPE_CIRCLE(c, min(tw, vd) // 2)
        return any(l == layer and s.Collide(circ, 0) for l, s in shapes)

    free = {}
    viaok = {}

    def is_free(i, j, l):
        k = (i, j, l)
        if k not in free:
            free[k] = clear(pt(i, j), tw // 2, l)
        return free[k]

    def via_ok(i, j):
        if (i, j) not in viaok:
            c = pt(i, j)
            ok = all(clear(c, vd // 2, l) for l in COPPER)
            if ok:  # the via's own hole against other nets' copper
                hole = pcbnew.SHAPE_CIRCLE(c, vdrill // 2)
                ok = not any(o.Collide(hole, hole_clr) for l in COPPER for o in others[l])
            if ok and any(sp.Collide(pcbnew.SHAPE_CIRCLE(c, vd // 2), clr) for sp in smd_pads):
                ok = False
            if ok:
                for d, dd in drills:
                    if (d - c).EuclideanNorm() < hole2hole + (dd + vdrill) / 2:
                        ok = False
                        break
            viaok[(i, j)] = ok
        return viaok[(i, j)]

    # Dijkstra over (i, j, layer); cost in grid steps
    via_cost = mm(a.via_cost) / g
    pq, dist, prev = [], {}, {}
    for j in range(ny):
        for i in range(nx):
            for li, l in enumerate(COPPER):
                c = pt(i, j)
                if touches(start_shapes, c, l) and is_free(i, j, l):
                    dist[(i, j, li)] = 0
                    heapq.heappush(pq, (0, i, j, li))
    print(f"{len(dist)} start cells, grid {nx}x{ny}")
    goal = None
    steps = [(1, 0, 1), (-1, 0, 1), (0, 1, 1), (0, -1, 1),
             (1, 1, math.sqrt(2)), (1, -1, math.sqrt(2)), (-1, 1, math.sqrt(2)), (-1, -1, math.sqrt(2))]
    while pq:
        d, i, j, li = heapq.heappop(pq)
        if d > dist.get((i, j, li), 1e18):
            continue
        if d > 0 and touches(goal_shapes, pt(i, j), COPPER[li]):
            goal = (i, j, li)
            break
        for di, dj, w in steps:
            n = (i + di, j + dj, li)
            if 0 <= n[0] < nx and 0 <= n[1] < ny and is_free(n[0], n[1], COPPER[li]):
                nd = d + w
                if nd < dist.get(n, 1e18):
                    dist[n], prev[n] = nd, (i, j, li)
                    heapq.heappush(pq, (nd, *n))
        n = (i, j, 1 - li)
        if via_ok(i, j):
            nd = d + via_cost
            if nd < dist.get(n, 1e18):
                dist[n], prev[n] = nd, (i, j, li)
                heapq.heappush(pq, (nd, *n))
    if goal is None:
        sys.exit(f"no route found ({len(dist)} cells reached, {sum(viaok.values())} via sites); try a larger --margin or a thinner --width")

    path = [goal]
    while path[-1] in prev:
        path.append(prev[path[-1]])
    path.reverse()
    length = dist[goal] * a.grid
    print(f"route found: cost {length:.2f} mm-equivalent, {len(path)} cells")

    # turn cells into segments and vias
    netinfo = board.FindNet(a.net)
    segs, vias = [], []
    runs = [[path[0]]]
    for prev_c, cur in zip(path, path[1:]):
        if cur[2] != prev_c[2]:
            vias.append(pt(cur[0], cur[1]))
            runs.append([cur])
        else:
            runs[-1].append(cur)

    def seg_clear(p, q, layer):
        n = max(1, int(math.hypot(q[0] - p[0], q[1] - p[1]) * 2))
        for k in range(n + 1):
            x = p[0] + (q[0] - p[0]) * k / n
            y = p[1] + (q[1] - p[1]) * k / n
            c = pcbnew.VECTOR2I(int(x0 + x * g), int(y0 + y * g))
            if not clear(c, tw // 2, layer):
                return False
        return True

    # string-pull each same-layer run: keep only the corners needed to stay clear
    for run in runs:
        if len(run) < 2:
            continue
        layer = COPPER[run[0][2]]
        i = 0
        while i < len(run) - 1:
            j = len(run) - 1
            while j > i + 1 and not seg_clear(run[i], run[j], layer):
                j -= 1
            segs.append(([run[i], run[j]], layer))
            i = j

    for run, layer in segs:
        a_, b_ = pt(run[0][0], run[0][1]), pt(run[-1][0], run[-1][1])
        print(f"  track {board.GetLayerName(layer)} ({pcbnew.ToMM(a_.x):.2f},{pcbnew.ToMM(a_.y):.2f})"
              f" -> ({pcbnew.ToMM(b_.x):.2f},{pcbnew.ToMM(b_.y):.2f})")
        if not a.dry_run:
            t = pcbnew.PCB_TRACK(board)
            t.SetStart(a_)
            t.SetEnd(b_)
            t.SetWidth(tw)
            t.SetLayer(layer)
            t.SetNet(netinfo)
            board.Add(t)
    for c in vias:
        print(f"  via ({pcbnew.ToMM(c.x):.2f},{pcbnew.ToMM(c.y):.2f}) {a.via[0]}/{a.via[1]} mm")
        if not a.dry_run:
            v = pcbnew.PCB_VIA(board)
            v.SetPosition(c)
            v.SetWidth(vd)
            v.SetDrill(vdrill)
            v.SetNet(netinfo)
            board.Add(v)
    if not a.dry_run:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        pcbnew.SaveBoard(a.out, board)
        print(f"saved {a.out}")


if __name__ == "__main__":
    main()
