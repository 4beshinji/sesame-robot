"""Place the parts of design.py on a 4-layer board and write what the router needs.
In the KiCad container: python3 place.py OUT.kicad_pcb ROUTE.txt"""
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).parent))
from design import *  # noqa: E402,F403

LIB = "/usr/share/kicad/footprints/"
OX, OY = 100.0, 100.0
mm = pcbnew.FromMM
pt = lambda x, y: pcbnew.VECTOR2I(mm(OX + x), mm(OY + y))


def zone(b, nets, net, layer, outline):
    z = pcbnew.ZONE(b)
    z.SetLayer(b.GetLayerID(layer))
    z.SetNet(nets[net])
    whole = outline is None
    pts = outline or [(0.4, NOTCH_Y + 0.4), (NOTCH_F + 0.4, NOTCH_Y + 0.4), (NOTCH_F + 0.4, 0.4),
                      (NOTCH_R - 0.4, 0.4), (NOTCH_R - 0.4, NOTCH_Y + 0.4), (W - 0.4, NOTCH_Y + 0.4),
                      (W - 0.4, H - NOTCH_Y - 0.4), (NOTCH_R - 0.4, H - NOTCH_Y - 0.4),
                      (NOTCH_R - 0.4, H - 0.4), (NOTCH_F + 0.4, H - 0.4),
                      (NOTCH_F + 0.4, H - NOTCH_Y - 0.4), (0.4, H - NOTCH_Y - 0.4)]
    for x, y in pts:
        z.AppendCorner(pt(x, y), -1)
    z.SetLocalClearance(mm(0.2))
    z.SetMinThickness(mm(0.2))
    z.SetAssignedPriority(0 if whole else 2)
    z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    full = net in ("VBAT_IN", "VBAT_P", "VM")
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if full else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(0.2))
    z.SetThermalReliefSpokeWidth(mm(0.3))
    b.Add(z)


def main(out, route):
    b = pcbnew.NewBoard(out)
    b.SetCopperLayerCount(4)
    names = sorted({n for p in P.values() for n in p["nets"].values()})
    nets = {}
    for n in names:
        nets[n] = pcbnew.NETINFO_ITEM(b, n)
        b.Add(nets[n])
    for ref, p in P.items():
        lib, name = p["fp"].split(":")
        f = pcbnew.FootprintLoad(LIB + lib + ".pretty", name)
        f.SetFPID(pcbnew.LIB_ID(lib, name))
        f.SetReference(ref)
        f.SetValue(p["value"])
        b.Add(f)
        f.SetPosition(pt(p["x"], p["y"]))
        if p["side"] == "B":
            f.Flip(f.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
            # pin 1 stays at the low-X end, long side of the shroud towards the middle
            for r in (0, 180):
                f.SetOrientationDegrees(r)
                last = max(f.Pads(), key=lambda q: int(q.GetNumber() or 0))
                if last.GetPosition().x > f.GetPosition().x:
                    break
        else:
            f.SetOrientationDegrees(p["rot"])
        if p["lcsc"]:
            f.SetField("LCSC", p["lcsc"])
            f.GetField("LCSC").SetVisible(False)
        if ref == "U1":  # its 0.2 mm thermal vias are too small for the cheap process
            for pad in [q for q in f.Pads() if q.GetNumber() == "41" and q.HasHole()]:
                f.Remove(pad)
        for pad in f.Pads():
            if pad.GetNumber() in SOLID.get(ref, ()):
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
            n = p["nets"].get(pad.GetNumber())
            if n:
                pad.SetNet(nets[n])
    for i, (x, y) in enumerate(HOLES):
        f = pcbnew.FootprintLoad(LIB + "MountingHole.pretty", "MountingHole_2.2mm_M2")
        f.SetReference(f"H{i + 1}")
        f.Reference().SetVisible(False)
        f.SetAttributes(pcbnew.FP_EXCLUDE_FROM_BOM | pcbnew.FP_EXCLUDE_FROM_POS_FILES
                        | pcbnew.FP_BOARD_ONLY)
        b.Add(f)
        f.SetPosition(pt(x, y))
    edge = [(0, NOTCH_Y), (NOTCH_F, NOTCH_Y), (NOTCH_F, 0), (NOTCH_R, 0), (NOTCH_R, NOTCH_Y),
            (W, NOTCH_Y), (W, H - NOTCH_Y), (NOTCH_R, H - NOTCH_Y), (NOTCH_R, H), (NOTCH_F, H),
            (NOTCH_F, H - NOTCH_Y), (0, H - NOTCH_Y)]
    for a, c in zip(edge, edge[1:] + edge[:1]):
        s = pcbnew.PCB_SHAPE(b)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(pt(*a))
        s.SetEnd(pt(*c))
        s.SetLayer(pcbnew.Edge_Cuts)
        s.SetWidth(mm(0.1))
        b.Add(s)
    for z in ZONES:
        zone(b, nets, *z)
    pcbnew.SaveBoard(out, b)

    # --- router input: polygons in board mm; layers 0 = F, 1 = B
    ids = {n: i + 1 for i, n in enumerate(names)}
    L = [f"board {W} {H}"]
    for n in names:
        L.append(f"net {ids[n]} {n} {width(n)}")
    fm = lambda v, o: round(v / 1e6 - o, 4)
    c0 = 0
    for f in b.GetFootprints():
        for pad in f.Pads():
            for li, layer in enumerate((pcbnew.F_Cu, pcbnew.B_Cu)):
                if not pad.IsOnLayer(layer):
                    continue
                s = pcbnew.SHAPE_POLY_SET()
                pad.TransformShapeToPolygon(s, layer, 0, mm(0.005), pcbnew.ERROR_OUTSIDE)
                o = s.Outline(0)
                q = [(fm(o.CPoint(i).x, OX), fm(o.CPoint(i).y, OY)) for i in range(o.PointCount())]
                n = ids.get(pad.GetNetname(), 0)
                c = pad.GetPosition()
                L.append(f"pad {n} {li} {f.GetReference()}.{pad.GetNumber() or '-'} "
                         f"{int(pad.HasHole())} {fm(c.x, OX)} {fm(c.y, OY)} {len(q)} "
                         + " ".join(f"{x} {y}" for x, y in q))
            if pad.HasHole():
                c = pad.GetPosition()
                L.append(f"hole {fm(c.x, OX)} {fm(c.y, OY)} "
                         f"{max(pad.GetDrillSize().x, pad.GetDrillSize().y) / 2e6}")
        for z in f.Zones():  # keep-outs of the footprint (antenna)
            o = z.Outline().Outline(0)
            q = [(fm(o.CPoint(i).x, OX), fm(o.CPoint(i).y, OY)) for i in range(o.PointCount())]
            L.append(f"keep {len(q)} " + " ".join(f"{x} {y}" for x, y in q))
    for x, y in HOLES:
        L.append(f"head {x} {y} 2.3")
    for a, c in zip(edge, edge[1:] + edge[:1]):
        L.append(f"edge {a[0]} {a[1]} {c[0]} {c[1]}")
    for net, layer, q in ZONES:
        if q:
            k = "plane" if layer.startswith("In") else "pour"
            L.append(f"{k} {ids[net]} {len(q)} " + " ".join(f"{x} {y}" for x, y in q))
        elif layer == "In1.Cu":
            L.append(f"plane {ids[net]} 4 0 0 {W} 0 {W} {H} 0 {H}")
    for net, vs in VIAS.items():
        L += [f"via {ids[net]} {x} {y}" for x, y in vs]
    for net, (pin, (x, y)) in KELVIN.items():
        L.append(f"tap {ids[net]} {pin} {x} {y}")
    Path(route).write_text("\n".join(L) + "\n")

    # courtyard overlaps, front and back apart
    for side in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
        fs = [(f.GetReference(), f.GetCourtyard(side)) for f in b.GetFootprints()
              if f.GetReference() != "U1" and not f.GetCourtyard(side).IsEmpty()]
        for i, (r1, a) in enumerate(fs):
            for r2, c in fs[i + 1:]:
                s = pcbnew.SHAPE_POLY_SET(a)
                s.BooleanIntersection(c)
                if s.Area() > 1e9:
                    print(f"courtyards overlap: {r1} {r2} {s.Area() / 1e12:.2f} mm2")


main(*sys.argv[1:3])
