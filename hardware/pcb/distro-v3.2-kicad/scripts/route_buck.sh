#!/usr/bin/env bash
# V3.2 buck re-layout, step 2 of 2: route what buck_relayout.py left open.
# Run from hardware/pcb:  distro-v3.2-kicad/scripts/route_buck.sh IN.kicad_pcb OUT.kicad_pcb
# Power first (wide, needs the corridors), then the signals moved out of its way.
# Signals stay off the bottom layer under the buck: that copper is the GND return
# joining U2's thermal vias to the hot-loop stitching vias.
NOBUCK=(--avoid 147.5 95.5 159.5 104.5 B)
set -euo pipefail
in=$1 out=$2
cp "$in" "$out"
r() {
  local label=$1 pad=$2; shift 2
  printf '%-28s ' "$label"
  tools/kicad-docker python3 tools/bridge_net.py "$out" "$pad" "$out" --grid 0.05 --via 0.5 0.3 "$@" 2>&1 \
    | grep -v -e Font -e 'memory leak' | grep -E "^route|already|no route" || true
}
# join every group of NET to the largest one: each pass tries every smaller group once
whole() {
  local net=$1; shift
  for _ in 1 2 3; do
    local pads
    pads=$( { tools/kicad-docker python3 tools/net_islands.py "$out" "$net" 2>/dev/null || true; } \
          | awk '/^  - /{n++; if (n>1) {sub(/.*: /,""); print $1}}')
    [ -z "$pads" ] && return 0
    for pad in $pads; do r "$net $pad" "$pad" "$@"; done
  done
}
r "VBAT_RAW H3 -> Q_BAT"      H3.1  --to Q_BAT.1 --width 0.8 --margin 8 --via 0.9 0.5
r "VBAT_RAW R9 -> H3"         R9.2  --to H3.1    --width 0.25 --margin 8 "${NOBUCK[@]}"
r "U7_2 R9 -> U7"             R9.1  --to U7.2    --width 0.2 --margin 4 "${NOBUCK[@]}"
r "5V_SERVO L1 -> C1"         L1.2  --to C1.1    --width 0.6 --margin 16 --via 0.6 0.3 --from-pad
r "5V_SERVO L1 -> headers"    L1.2  --to S7.2    --width 0.6 --margin 16 --via 0.6 0.3 --from-pad
whole IO47                    --width 0.15 --margin 10 "${NOBUCK[@]}"   # U1.24 back to its bus tail under L1
whole 3V3                     --width 0.35 --margin 12 "${NOBUCK[@]}"
whole IO9                     --width 0.15 --margin 12 "${NOBUCK[@]}"
r "SS U2.4 -> C3"             U2.4  --to C3.2    --width 0.15 --margin 10 "${NOBUCK[@]}"
# IO45 has no free path left: hand-drawn crossing under the battery via (see the script)
tools/kicad-docker python3 distro-v3.2-kicad/scripts/io45_crossing.py "$out" "$out" 2>&1 | grep -v -e Font -e "memory leak"
whole GND                     --width 0.3 --margin 10  # anything the signal routes cut off
whole 5V_SERVO                --width 0.6 --margin 16 --via 0.6 0.3
