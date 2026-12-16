#!/usr/bin/env python3
"""V3.2 pick-and-place in the V3.1 (EasyEDA / JLCPCB) format, carried over from V3.1.

JLCPCB takes the rotations of an EasyEDA pick-and-place file as they are, so V3.1's file
is the reference: every V3.1 row is kept and only moved by what V3.2 changed. For each
part, the change from the V3.1 import (IMPORT board) to V3.2 (BOARD) in position and
rotation is applied to its V3.1 row; the row's offset from the footprint origin (U6's
mid point is not its origin) turns with the part. A part V3.1 does not have (C20) gets
its V3.2 position and orientation directly, in the same frame. Footprints excluded from
position files (the bare test pads) are left out.

The frame, checked on every part of the import: Mid X = x - 120, Mid Y = 110 - y (mm),
Rotation = KiCad orientation (0..360).

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/pnp.py IMPORT.kicad_pcb BOARD.kicad_pcb \
      ../distro-v3.1/PickAndPlace_PCB_Sesame-Distro-Board-V3.1.csv OUT.csv
"""
import csv
import io
import math
import sys

import pcbnew

MM = pcbnew.ToMM
OX, OY = 120.0, 110.0


def parts(board):
    b = pcbnew.LoadBoard(board)
    return {f.GetReference(): (MM(f.GetPosition().x), MM(f.GetPosition().y), f.GetOrientationDegrees() % 360,
                               f.GetLayer() == pcbnew.B_Cu, f.GetFPID().GetLibItemName().wx_str(), f.GetValue())
            for f in b.GetFootprints() if not f.GetReference().startswith("Hole_")
            and not f.GetAttributes() & pcbnew.FP_EXCLUDE_FROM_POS_FILES}


def main():
    imp_path, brd_path, ref_path, out = sys.argv[1:5]
    imp, cur = parts(imp_path), parts(brd_path)
    raw = open(ref_path, "rb").read().decode("utf-16")
    rows = list(csv.DictReader(io.StringIO(raw), delimiter="\t"))
    fields = list(rows[0].keys())

    def mm_(s):
        return float(s.rstrip("m"))

    def fmt(v):
        return f"{v:.2f}mm"

    seen = set()
    for r in rows:
        ref = r["Designator"]
        seen.add(ref)
        if ref not in cur:
            raise SystemExit(f"{ref} is in V3.1 but not on the V3.2 board")
        x0, y0, a0 = imp[ref][:3]
        x1, y1, a1 = cur[ref][:3]
        da = math.radians(a1 - a0)
        # V3.1 frame is y up; KiCad y down. Offsets of the row's points from the origin:
        ox, oy = x0 - OX, OY - y0
        nx, ny = x1 - OX, OY - y1
        for kx, ky in (("Mid X", "Mid Y"), ("Ref X", "Ref Y"), ("Pad X", "Pad Y")):
            dx, dy = mm_(r[kx]) - ox, mm_(r[ky]) - oy
            rx = dx * math.cos(da) - dy * math.sin(da)
            ry = dx * math.sin(da) + dy * math.cos(da)
            r[kx], r[ky] = fmt(nx + rx), fmt(ny + ry)
        r["Rotation"] = f"{(float(r['Rotation']) + (a1 - a0)) % 360:g}"
        r["Comment"] = cur[ref][5]  # V3.2 values (e.g. U8 CH224A), not V3.1's
    for ref, (x, y, a, back, fp, val) in sorted(cur.items()):
        if ref in seen:
            continue
        mx, my = fmt(x - OX), fmt(OY - y)
        rows.append({"Designator": ref, "Footprint": fp, "Mid X": mx, "Mid Y": my, "Ref X": mx, "Ref Y": my,
                     "Pad X": mx, "Pad Y": my, "Layer": "B" if back else "T", "Rotation": f"{a:g}", "Comment": val})
        print(f"new part {ref}: {mx} {my} rot {a:g}")
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} parts written to {out}")


if __name__ == "__main__":
    main()
