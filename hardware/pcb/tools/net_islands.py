#!/usr/bin/env python3
"""Check copper connectivity of a board, net by net, after a zone refill.

Builds connectivity from zone fill polygons, tracks, vias and pads (union-find on
touching copper) and reports nets that fall apart into several groups. With
--ref it also compares every pad's net with a reference pad map, so a reroute
that moves a pad to a different net is caught.

Run inside the KiCad container:
  tools/kicad-docker python3 tools/net_islands.py board.kicad_pcb [NET|ALL] [--ref padmap.json] [--dump padmap.json]

Exit status is 1 when any checked net is split or the pad map differs.
"""
import argparse
import json
import sys

import pcbnew

COPPER = [pcbnew.F_Cu, pcbnew.B_Cu]


def pad_map(board):
    out = {}
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNumber():
                out[f"{fp.GetReference()}.{pad.GetNumber()}"] = pad.GetNetname()
    return out


def net_groups(board, net, with_geometry=False):
    """Connected groups of NET that hold a pad. With with_geometry, also return
    {key: [(layer, shape-or-poly)]} for every piece of copper."""
    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)

    islands = []
    for zi, zone in enumerate(board.Zones()):
        if zone.GetNetname() != net:
            continue
        for layer in COPPER:
            if not zone.IsOnLayer(layer):
                continue
            polys = zone.GetFilledPolysList(layer)
            for oi in range(polys.OutlineCount()):
                single = pcbnew.SHAPE_POLY_SET()
                single.AddOutline(polys.Outline(oi))
                key = f"zone{zi}:{board.GetLayerName(layer)}#{oi}"
                islands.append((key, layer, single))
                find(key)

    items = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() != net or not pad.GetNumber():
                continue
            layers = [l for l in COPPER if pad.IsOnLayer(l)]
            name = f"{fp.GetReference()}.{pad.GetNumber()}"
            same = sum(k.split("~")[0] == name for k, _, _ in items)  # pads may share a number
            items.append((f"{name}~{same + 1}" if same else name, layers, pad))
    for t in board.GetTracks():
        if t.GetNetname() != net:
            continue
        p = t.GetPosition() if t.GetClass() == "PCB_VIA" else t.GetStart()
        kind = "via" if t.GetClass() == "PCB_VIA" else "trk"
        key = f"{kind}@{pcbnew.ToMM(p.x):.3f},{pcbnew.ToMM(p.y):.3f}#{len(items)}"
        layers = COPPER if kind == "via" else [t.GetLayer()]
        items.append((key, layers, t))

    shapes = {}
    for key, layers, obj in items:
        find(key)
        for layer in layers:
            shapes[(key, layer)] = obj.GetEffectiveShape(layer)
        for ikey, ilayer, poly in islands:
            if ilayer in layers and poly.Collide(shapes[(key, ilayer)], 0):
                union(key, ikey)
    for i, (k1, l1, _) in enumerate(items):
        for k2, l2, _ in items[i + 1:]:
            for layer in set(l1) & set(l2):
                if shapes[(k1, layer)].Collide(shapes[(k2, layer)], 0):
                    union(k1, k2)
                    break

    groups = {}
    for key in list(parent):
        groups.setdefault(find(key), []).append(key)
    # only groups that hold a pad matter; bare copper islands are reported separately
    with_pads = [g for g in groups.values() if any(not k.startswith(("trk@", "via@", "zone")) for k in g)]
    with_pads = sorted(with_pads, key=len, reverse=True)
    if not with_geometry:
        return with_pads
    geom = {}
    for (key, layer), shape in shapes.items():
        geom.setdefault(key, []).append((layer, shape))
    for key, layer, poly in islands:
        geom.setdefault(key, []).append((layer, poly))
    return with_pads, geom


def describe(group):
    pads = sorted(k for k in group if not k.startswith(("trk@", "via@", "zone")))
    vias = sum(1 for k in group if k.startswith("via@"))
    return f"{len(pads)} pads, {vias} vias: " + " ".join(pads)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("board")
    ap.add_argument("net", nargs="?", default="ALL")
    ap.add_argument("--ref", help="reference pad->net JSON to compare against")
    ap.add_argument("--dump", help="write this board's pad->net map as JSON")
    a = ap.parse_args()

    board = pcbnew.LoadBoard(a.board)
    if board.GetCopperLayerCount() == 4:
        COPPER.extend([pcbnew.In1_Cu, pcbnew.In2_Cu])
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    bad = False

    pm = pad_map(board)
    if a.dump:
        with open(a.dump, "w") as f:
            json.dump(pm, f, indent=0, sort_keys=True)
    if a.ref:
        ref = json.load(open(a.ref))
        diffs = [(k, ref.get(k), pm.get(k)) for k in sorted(set(ref) | set(pm)) if ref.get(k) != pm.get(k)]
        print(f"pad map vs {a.ref}: {len(diffs)} difference(s)")
        for k, r, c in diffs:
            print(f"  {k}: {r!r} -> {c!r}")
        bad |= bool(diffs)

    nets = sorted({n for n in pm.values() if n}) if a.net == "ALL" else [a.net]
    split = 0
    for net in nets:
        groups = net_groups(board, net)
        if len(groups) > 1 or a.net != "ALL":
            print(f"net {net}: {len(groups)} group(s)")
            for g in groups:
                print("  - " + describe(g))
        if len(groups) > 1:
            split += 1
    print(f"{len(nets)} net(s) checked, {split} split")
    bad |= split > 0
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
