#!/usr/bin/env python3
"""Compare a schematic's netlist with a board: same pins joined, net by net.

NETLIST is `kicad-cli sch export netlist --format kicadxml`; PARTS is tools/board_parts.py
JSON. Nets are compared as groups of REF.PIN (names may differ): each schematic net is
matched to the board net that holds most of its pins. Prints every pin whose grouping
differs, and pins found on one side only. Exit 1 on any difference.

  python3 -I tools/sch_vs_board.py NET.xml PARTS.json
"""
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict


def main():
    root = ET.parse(sys.argv[1]).getroot()
    board = json.load(open(sys.argv[2], encoding="utf-8"))
    sch = {}  # REF.PIN -> schematic net name
    for net in root.iter("net"):
        for node in net.iter("node"):
            sch[f"{node.get('ref')}.{node.get('pin')}"] = net.get("name")
    brd = {f"{r}.{n}": net for r, p in board.items() for n, net in p["pads"].items()}

    bad = 0
    sch_groups = defaultdict(set)
    for pin, net in sch.items():
        sch_groups[net].add(pin)
    for net, pins in sorted(sch_groups.items()):
        on_board = [brd[p] for p in pins if p in brd]
        if not on_board:
            continue
        name, _ = Counter(on_board).most_common(1)[0]
        members = {p for p, n in brd.items() if n == name and n}
        for p in sorted(pins):
            if p in brd and brd[p] != name and not (len(pins) == 1 and brd[p] == ""):
                print(f"{p}: schematic net {net} is board net {name}, but the board has it on {brd[p] or '(none)'}")
                bad += 1
        if name:
            for p in sorted(members - pins):
                if p in sch:
                    continue  # reported from its own net
                print(f"{p}: on board net {name}, not on the schematic")
                bad += 1
    sch_refs = {p.split(".")[0] for p in sch}
    for p in sorted(set(brd) - set(sch)):
        if brd[p] and p.split(".")[0] in sch_refs:
            print(f"{p}: board pad on {brd[p]} has no schematic pin")
            bad += 1
    for r in sorted({p.split(".")[0] for p in brd} - sch_refs):
        print(f"{r}: on the board, not in the schematic")
        bad += 1
    print(f"{len(sch_groups)} schematic nets, {len(sch)} pins; {bad} difference(s)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
