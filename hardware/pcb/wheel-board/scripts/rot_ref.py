"""Rotation offsets for JLCPCB from parts the V3.2 board shares: how far its placement file's
angle is from KiCad's for the same pads. In the KiCad container: python3 rot_ref.py"""
import csv
import math

import pcbnew

D = "distro-v3.2-kicad/"
old = pcbnew.LoadBoard(D + "kicad/sesame-distro-v3.2.kicad_pcb")
new = pcbnew.LoadBoard("wheel-board/kicad/sesame-wheel-board.kicad_pcb")
rot = {r["Designator"]: float(r["Rotation"])
       for r in csv.DictReader(open(D + "PickAndPlace_Sesame-Distro-Board-V3.2.csv"))}
parts = {}
for r in csv.DictReader(open(D + "BOM_JLCPCB_Sesame-Distro-Board-V3.2.csv")):
    parts[r["LCSC Part #"]] = r["Designator"].split(",")[0]


def pads(f, n):
    q = {p.GetNumber(): p.GetPosition() for p in f.Pads() if p.GetNumber() in n}
    m = [sum(v.x for v in q.values()) / len(q), sum(v.y for v in q.values()) / len(q)]
    return {k: ((v.x - m[0]) / 1e6, -(v.y - m[1]) / 1e6) for k, v in q.items()}


for f in new.GetFootprints():
    c = f.GetFieldText("LCSC") if f.HasField("LCSC") else ""
    if c not in parts:
        continue
    g = old.FindFootprintByReference(parts[c])
    n = {p.GetNumber() for p in f.Pads()} & {p.GetNumber() for p in g.Pads()} - {"", "41", "5", "SH"}
    a, b = pads(g, n), pads(f, n)
    best = []
    for d in range(0, 360, 90):
        t = math.radians(d - rot[parts[c]])
        e = max(math.hypot(x * math.cos(t) - y * math.sin(t) - b[k][0],
                           x * math.sin(t) + y * math.cos(t) - b[k][1]) for k, (x, y) in a.items())
        best.append((round(e, 2), d))
    e, d = min(best)
    k = f.GetOrientationDegrees() % 360
    print(f"{f.GetReference()} {c} {len(n)} pads: KiCad {k:.0f}, JLCPCB {d}, offset {(d - k) % 360:.0f}, "
          f"worst pad error {e} mm")
