#!/usr/bin/env python3
"""Report the copper islands of one net after a zone refill.

Builds connectivity from zone fill polygons, tracks, vias and pads (union-find on
shared geometry) and prints each connected group with the pads it contains. A net
that should be one piece but shows several groups has a broken connection.

Run inside the KiCad container:
  tools/kicad-docker python3 tools/net_islands.py board.kicad_pcb [NET=GND]
"""
import sys

import pcbnew


def main():
    path = sys.argv[1]
    net = sys.argv[2] if len(sys.argv) > 2 else "GND"
    board = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())

    parent = {}

    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        parent[find(a)] = find(b)

    copper = [pcbnew.F_Cu, pcbnew.B_Cu]
    # Zone islands: (zone index, layer, outline index) -> SHAPE_LINE_CHAIN-ish poly
    islands = []
    for zi, zone in enumerate(board.Zones()):
        if zone.GetNetname() != net:
            continue
        for layer in copper:
            if not zone.IsOnLayer(layer):
                continue
            polys = zone.GetFilledPolysList(layer)
            for oi in range(polys.OutlineCount()):
                single = pcbnew.SHAPE_POLY_SET()
                single.AddOutline(polys.Outline(oi))
                key = f"zone{zi}:{board.GetLayerName(layer)}#{oi}"
                islands.append((key, layer, single))
                find(key)

    # Items: (key, layers, list of points, shape for hit test)
    items = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() != net:
                continue
            key = f"{fp.GetReference()}.{pad.GetNumber()}"
            layers = [l for l in copper if pad.IsOnLayer(l)]
            items.append((key, layers, pad))
    for t in board.GetTracks():
        if t.GetNetname() != net:
            continue
        if t.GetClass() == "PCB_VIA":
            key = f"via@{pcbnew.ToMM(t.GetPosition().x):.2f},{pcbnew.ToMM(t.GetPosition().y):.2f}"
            items.append((key, copper, t))
        else:
            key = f"trk@{pcbnew.ToMM(t.GetStart().x):.2f},{pcbnew.ToMM(t.GetStart().y):.2f}"
            items.append((key, [t.GetLayer()], t))

    for key, layers, obj in items:
        find(key)
        for ikey, ilayer, poly in islands:
            if ilayer not in layers:
                continue
            shape = obj.GetEffectiveShape(ilayer)
            if poly.Collide(shape, 0):
                union(key, ikey)
    for i, (k1, l1, o1) in enumerate(items):
        for k2, l2, o2 in items[i + 1:]:
            common = set(l1) & set(l2)
            for layer in common:
                if o1.GetEffectiveShape(layer).Collide(o2.GetEffectiveShape(layer), 0):
                    union(k1, k2)
                    break

    groups = {}
    for key in list(parent):
        groups.setdefault(find(key), []).append(key)
    ordered = sorted(groups.values(), key=len, reverse=True)
    print(f"net {net}: {len(ordered)} connected group(s)")
    for g in ordered:
        pads = sorted(k for k in g if not k.startswith(("trk@", "via@", "zone")))
        zones = sorted(k for k in g if k.startswith("zone"))
        vias = sum(1 for k in g if k.startswith("via@"))
        print(f"- {len(pads)} pads, {vias} vias, zones={zones}")
        print("    " + " ".join(pads))


if __name__ == "__main__":
    main()
