#!/usr/bin/env bash
# Schematic checks and JLCPCB files from the built board. Run from hardware/pcb after build.sh.
set -euo pipefail
D=wheel-board; K=$D/kicad; N=sesame-wheel-board; F=$D/fab
q() { grep -v -e Font -e 'memory leak' -e Debug || true; }
W=$K/fab-work; rm -rf "$W"; mkdir -p "$W/gerber" "$F"
tools/kicad-docker sh -ec "
  python3 $D/scripts/make_sch.py $K/$N.kicad_sch
  kicad-cli sch export netlist -o $W/sch.net $K/$N.kicad_sch
  kicad-cli sch erc --severity-error --exit-code-violations -o $W/erc.rpt $K/$N.kicad_sch
  python3 $D/scripts/compare.py $W/sch.net $K/$N.kicad_pcb
  python3 tools/net_islands.py $K/$N.kicad_pcb ALL
  kicad-cli sch export pdf -o $F/Schematic_$N.pdf $K/$N.kicad_sch
  kicad-cli pcb export gerbers --check-zones --subtract-soldermask -o $W/gerber/ \
    -l F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts $K/$N.kicad_pcb
  kicad-cli pcb export drill --format excellon --excellon-units mm --excellon-separate-th -o $W/gerber/ $K/$N.kicad_pcb
  kicad-cli pcb export pos --format csv --units mm -o $W/pos.csv $K/$N.kicad_pcb" 2>&1 | q
rm -f "$F/Gerber_$N.zip"
(cd "$W/gerber" && zip -q -X "../../../fab/Gerber_$N.zip" ./*.g* ./*.drl -x "*.gbrjob")
python3 $D/scripts/bom.py "$W/pos.csv" "$F/BOM_JLCPCB_$N.csv" "$F/PickAndPlace_$N.csv"
n=$(unzip -l "$F/Gerber_$N.zip" | grep -c "sesame-wheel-board-")
[ "$n" = 12 ] || { echo "expected 10 layers and 2 drill files in the zip, found $n"; exit 1; }
echo "Gerber zip: $n files, 4 copper layers"
