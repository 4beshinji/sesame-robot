"""JLCPCB BOM and placement file. python3 -I bom.py KICAD_POS.csv OUT_BOM.csv OUT_PNP.csv
Only the SMT parts on top; connectors and wires are soldered by hand."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from design import P  # noqa: E402

# JLCPCB angle minus KiCad angle. U5 and Q1 were measured against V3.2 (rot_ref.py); for the
# others it is the usual offset of the package: check them in the order preview.
OFFSET = {"U5": 270, "Q1": 270, "U6": 270, "U2": 270, "U3": 270, "U4": 270}
pos = {r["Ref"]: r for r in csv.DictReader(open(sys.argv[1]))}
smt = {r: p for r, p in P.items() if p["lcsc"] and p["side"] == "F"}
assert set(smt) <= set(pos), set(smt) - set(pos)
lines = {}
for r, p in smt.items():
    lines.setdefault((p["value"], p["fp"].split(":")[1], p["lcsc"]), []).append(r)
with open(sys.argv[2], "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for (v, fp, c), refs in lines.items():
        w.writerow([v, ",".join(refs), fp, c])
with open(sys.argv[3], "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
    for r in smt:
        q = pos[r]
        assert q["Side"] == "top"
        w.writerow([r, f"{float(q['PosX']):.3f}mm", f"{float(q['PosY']):.3f}mm", "Top",
                    f"{(float(q['Rot']) + OFFSET.get(r, 0)) % 360:.0f}"])
print(f"{len(lines)} BOM lines, {len(smt)} parts placed; by hand: {', '.join(sorted(set(P) - set(smt)))}")
