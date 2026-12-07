#!/usr/bin/env python3
"""DC current in the copper of a power net: each track's current against IPC-2221.

Builds a resistor network of NET from the board: each track is a resistor (rho L / (w t)),
each via a resistor (its barrel); pads and filled zones are nodes of no resistance (zones
are optimistic: their spreading resistance is not modelled). SRC is held at 0 V and each
--load REF.PAD=AMPS draws its current; the network is solved (conjugate gradient), so
parallel paths share the current as the copper sets it.

Prints the voltage drop to each load, then every track that carries more than --show
of its IPC-2221 limit (external layer, --rise C over ambient), the worst first.

  tools/kicad-docker python3 tools/power_path.py BOARD NET SRC --load S0.2=0.7 [--load ...]
      [--oz 1] [--rise 20] [--show 0.5]

A pad name shared by several pads (Q_BAT.9, U1.41) means all of them.
"""
import argparse
import math

import pcbnew

RHO = 1.72e-8  # copper, ohm m at 20 C
PLATING = 20e-6  # via barrel copper


def ipc2221(width_mm, oz, rise):
    """External layer current (A) for a track of WIDTH mm, OZ copper, RISE C."""
    area_mil2 = (width_mm / 0.0254) * (1.378 * oz)
    return 0.048 * rise ** 0.44 * area_mil2 ** 0.725


class DSU:
    def __init__(self):
        self.p = {}

    def find(self, x):
        self.p.setdefault(x, x)
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("net")
    ap.add_argument("src")
    ap.add_argument("--load", action="append", default=[], metavar="REF.PAD=AMPS")
    ap.add_argument("--oz", type=float, default=1.0)
    ap.add_argument("--rise", type=float, default=20.0)
    ap.add_argument("--show", type=float, default=0.5, help="list tracks above this fraction of the IPC limit")
    a = ap.parse_args()
    t_cu = 35e-6 * a.oz
    MM = pcbnew.ToMM

    b = pcbnew.LoadBoard(a.board)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    net = a.net
    tracks = [t for t in b.GetTracks() if t.GetNetname() == net]
    pads = [(f"{f.GetReference()}.{p.GetNumber()}", p) for f in b.GetFootprints() for p in f.Pads()
            if p.GetNetname() == net]
    zones = [z for z in b.Zones() if z.GetNetname() == net and not z.GetIsRuleArea()]
    cu_layers = (pcbnew.F_Cu, pcbnew.B_Cu)

    def key(layer, p):
        return ("pt", layer, round(p.x / 1000), round(p.y / 1000))  # 1 um grid

    res = []  # (u, v, R, track or None)
    shorts = []  # (u, v): zero resistance
    points = []  # (node, layer, point)
    segs = [t for t in tracks if t.GetClass() == "PCB_TRACK"]
    for t in tracks:
        if t.GetClass() == "PCB_VIA":
            p = t.GetPosition()
            d = t.GetDrillValue() / 1e9
            nf, nb = key(pcbnew.F_Cu, p), key(pcbnew.B_Cu, p)
            res.append((nf, nb, RHO * 1.6e-3 / (math.pi * d * PLATING), None))
            points += [(nf, pcbnew.F_Cu, p), (nb, pcbnew.B_Cu, p)]
    for t in segs:
        s, e = t.GetStart(), t.GetEnd()
        points += [(key(t.GetLayer(), s), t.GetLayer(), s), (key(t.GetLayer(), e), t.GetLayer(), e)]
    # split each track at every point that lies on it (T junctions, vias on a track)
    for t in segs:
        s, e = t.GetStart(), t.GetEnd()
        L = math.hypot(e.x - s.x, e.y - s.y)
        on = {(0.0, key(t.GetLayer(), s)), (1.0, key(t.GetLayer(), e))}
        for node, layer, p in points:
            if layer == t.GetLayer() and t.HitTest(p, 0):
                f = 0.0 if L == 0 else ((p.x - s.x) * (e.x - s.x) + (p.y - s.y) * (e.y - s.y)) / L / L
                on.add((min(max(f, 0.0), 1.0), node))  # HitTest counts the width: clamp
        on = sorted(on)
        w = t.GetWidth() / 1e9
        for (f0, n0), (f1, n1) in zip(on, on[1:]):
            if n0 == n1:
                continue
            res.append((n0, n1, max(RHO * (f1 - f0) * L / 1e9 / (w * t_cu), 1e-7), t))
    # tracks whose copper overlaps without a shared point (a wide track's end over a stub)
    for i, t in enumerate(segs):
        st = t.GetEffectiveShape(t.GetLayer())
        for u in segs[i + 1:]:
            if u.GetLayer() != t.GetLayer() or not st.Collide(u.GetEffectiveShape(u.GetLayer()), 0):
                continue
            ends_t = (t.GetStart(), t.GetEnd())
            ends_u = (u.GetStart(), u.GetEnd())
            p, q = min(((p, q) for p in ends_t for q in ends_u),
                       key=lambda pq: math.hypot(pq[0].x - pq[1].x, pq[0].y - pq[1].y))
            shorts.append((key(t.GetLayer(), p), key(u.GetLayer(), q)))
    pad_nodes = {}
    for name, p in pads:
        pn = ("pad", name)  # pads of one name are one node
        pad_nodes[name] = pn
        for layer in cu_layers:
            if not p.IsOnLayer(layer):
                continue
            ps = p.GetEffectiveShape(layer)
            for node, l, pt in points:
                if l == layer and p.HitTest(pt, 0, layer):
                    shorts.append((pn, node))
            for t in segs:  # a track that runs into the pad without ending on its centre
                if t.GetLayer() == layer and ps.Collide(t.GetEffectiveShape(layer), 0):
                    s, e = t.GetStart(), t.GetEnd()
                    c = p.GetPosition()
                    near = s if math.hypot(s.x - c.x, s.y - c.y) <= math.hypot(e.x - c.x, e.y - c.y) else e
                    shorts.append((pn, key(layer, near)))
            for z in zones:
                if z.IsOnLayer(layer) and z.GetFilledPolysList(layer).Collide(ps):
                    shorts.append((pn, ("zone", z.m_Uuid.AsString(), layer)))
    for z in zones:
        for layer in cu_layers:
            if z.IsOnLayer(layer):
                fill = z.GetFilledPolysList(layer)
                for node, l, pt in points:
                    if l == layer and fill.Contains(pt):
                        shorts.append((("zone", z.m_Uuid.AsString(), layer), node))

    dsu = DSU()
    for u, v in shorts:
        dsu.union(u, v)
    if a.src not in pad_nodes:
        raise SystemExit(f"no pad {a.src} on {net}")
    ground = dsu.find(pad_nodes[a.src])
    loads = {}
    for spec in a.load:
        name, amps = spec.split("=")
        if name not in pad_nodes:
            raise SystemExit(f"no pad {name} on {net}")
        n = dsu.find(pad_nodes[name])
        loads[n] = loads.get(n, 0.0) + float(amps)

    adj = {}
    for u, v, r, _ in res:
        u, v = dsu.find(u), dsu.find(v)
        if u != v:
            adj.setdefault(u, []).append((v, 1 / r))
            adj.setdefault(v, []).append((u, 1 / r))
    seen, stack = {ground}, [ground]
    while stack:
        for v, _ in adj.get(stack.pop(), []):
            if v not in seen:
                seen.add(v)
                stack.append(v)
    for n in loads:
        if n not in seen:
            raise SystemExit(f"a load is not connected to {a.src}")
    idx = {n: i for i, n in enumerate(sorted((n for n in seen if n != ground), key=str))}

    # G v = -I (loads draw current), v[source] = 0; Jacobi-preconditioned conjugate gradient
    N = len(idx)
    rhs = [0.0] * N
    for n, amps in loads.items():
        if n != ground:
            rhs[idx[n]] = -amps
    diag = [0.0] * N
    off = [[] for _ in range(N)]
    for n, i in idx.items():
        for m, g in adj.get(n, []):
            diag[i] += g
            if m != ground:
                off[i].append((idx[m], g))

    def mul(x):
        return [diag[i] * x[i] - sum(g * x[j] for j, g in off[i]) for i in range(N)]

    x = [0.0] * N
    r = rhs[:]
    z = [r[i] / diag[i] for i in range(N)]
    p = z[:]
    rz = sum(r[i] * z[i] for i in range(N))
    for _ in range(20 * N + 100):
        if rz == 0:
            break
        ap_ = mul(p)
        alpha = rz / sum(p[i] * ap_[i] for i in range(N))
        x = [x[i] + alpha * p[i] for i in range(N)]
        r = [r[i] - alpha * ap_[i] for i in range(N)]
        if max(abs(v) for v in r) < 1e-9:
            break
        z = [r[i] / diag[i] for i in range(N)]
        rz2 = sum(r[i] * z[i] for i in range(N))
        p = [z[i] + rz2 / rz * p[i] for i in range(N)]
        rz = rz2

    def volt(n):
        n = dsu.find(n)
        return 0.0 if n == ground else x[idx[n]] if n in idx else float("nan")

    total = sum(loads.values())
    print(f"{net}: {a.src} feeding {total:g} A")
    for spec in a.load:
        name = spec.split("=")[0]
        print(f"  drop to {name:10} {-volt(pad_nodes[name]) * 1e3:6.0f} mV")
    rows = []
    loss = 0.0
    for u, v, rr, t in res:
        i_ = (volt(u) - volt(v)) / rr
        if math.isnan(i_):
            continue
        loss += i_ * i_ * rr
        if t is None:
            continue
        w = MM(t.GetWidth())
        lim = ipc2221(w, a.oz, a.rise)
        rows.append((abs(i_) / lim, abs(i_), w, lim, t))
    print(f"  copper loss {loss * 1e3:.0f} mW")
    rows.sort(key=lambda r: -r[0])
    done = set()
    for frac, amps, w, lim, t in rows:
        u = t.m_Uuid.AsString()
        if frac < a.show or u in done:
            continue
        done.add(u)
        s, e = t.GetStart(), t.GetEnd()
        print(f"  {frac * 100:4.0f} % of IPC: {amps:4.2f} A in {w:.2f} mm (limit {lim:.1f} A at +{a.rise:g} C)"
              f" {t.GetLayerName()} ({MM(s.x):.1f},{MM(s.y):.1f})-({MM(e.x):.1f},{MM(e.y):.1f})")


if __name__ == "__main__":
    main()
