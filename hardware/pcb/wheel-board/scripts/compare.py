"""Check that schematic netlist, design.py and board agree pin by pin, and that the copper of
each net is one piece. In the KiCad container: python3 compare.py NETLIST.net BOARD.kicad_pcb"""
import re
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).parent))
from design import P  # noqa: E402

want = {(r, n): net for r, p in P.items() for n, net in p["nets"].items()}
text = Path(sys.argv[1]).read_text()
sch = {}
for part in re.split(r'\(net\s+\(code', text)[1:]:
    name = re.search(r'\(name "([^"]*)"', part)[1].lstrip("/")
    for m in re.finditer(r'\(node\s+\(ref "([^"]+)"\)\s+\(pin "([^"]+)"', part):
        if not name.startswith("unconnected-") and not m[1].startswith("#"):
            sch[m[1], m[2]] = name
b = pcbnew.LoadBoard(sys.argv[2])
brd = {(f.GetReference(), p.GetNumber()): p.GetNetname() for f in b.GetFootprints()
       for p in f.Pads() if p.GetNetname()}
bad = 0
for name, other in (("schematic", sch), ("board", brd)):
    for k in sorted(set(want) | set(other)):
        if want.get(k) != other.get(k):
            bad += 1
            print(f"{name}: {k[0]}.{k[1]} is {other.get(k)}, design says {want.get(k)}")
b.BuildConnectivity()
open_ = b.GetConnectivity().GetUnconnectedCount(False)
print(f"{len(want)} pins, {len(sch)} in schematic, {len(brd)} on board, {bad} differ, {open_} unconnected")
sys.exit(bool(bad or open_))
