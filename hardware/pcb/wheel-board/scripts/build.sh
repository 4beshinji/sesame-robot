#!/usr/bin/env bash
# Place, route, fill and check the wheel board. Run from hardware/pcb.
set -euo pipefail
K=wheel-board/kicad; S=wheel-board/scripts; N=sesame-wheel-board
q() { grep -v -e Font -e 'memory leak' -e Debug || true; }
rm -f $K/drc.json $K/tracks.txt  # a failed run must not leave an old report
bin=$(mktemp -d); trap 'rm -rf "$bin"' EXIT
g++ -O2 -std=c++17 -o "$bin/router" $S/router.cpp
cp $K/$N.kicad_pro $K/placed.kicad_pro
tools/kicad-docker python3 $S/place.py $K/placed.kicad_pcb $K/route.txt 2>&1 | q
"$bin/router" $K/route.txt $K/tracks.txt 2> $K/router.log || { tail -5 $K/router.log; exit 1; }
tail -1 $K/router.log
tools/kicad-docker python3 $S/finish.py $K/placed.kicad_pcb $K/tracks.txt $K/$N.kicad_pcb 2>&1 | q
tools/kicad-docker kicad-cli pcb drc --refill-zones --format json -o $K/drc.json $K/$N.kicad_pcb 2>&1 | q
python3 -I - $K/drc.json <<'P'
import collections, json, sys
d = json.load(open(sys.argv[1]))
print("unconnected:", len(d["unconnected_items"]))
c = collections.Counter((v["severity"], v["type"]) for v in d["violations"])
for k, n in sorted(c.items()):
    print(n, *k)
P
