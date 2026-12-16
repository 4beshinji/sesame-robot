#!/usr/bin/env bash
# V3.2 step 9: battery cut-off divider on U2 EN, battery voltage to IO3, C8/C9 at 10 V.
# Run from hardware/pcb:  distro-v3.2-kicad/scripts/bat_step.sh IN.kicad_pcb OUT.kicad_pcb
# Placements from tools/find_space.py; each connection routed by tools/bridge_net.py.
set -euo pipefail
in=$1
out=$2
cp "${in%.kicad_pcb}.kicad_pro" "${out%.kicad_pcb}.kicad_pro"
q() { grep -v -e Font -e 'memory leak' -e assert -e Debug || true; }
kd() { local o s=0; o=$(tools/kicad-docker "$@" 2>&1) || s=$?; printf '%s\n' "$o" | q; return $s; }

kd python3 distro-v3.2-kicad/scripts/bat_protect.py "$in" "$out" \
  R16=151.8,91.5,180 R17=149.4,91.75,180 R18=161.1,99.8,90 R19=162.1,99.3,90 C21=162.5,100.7,0

route() {  # PAD TARGET [extra bridge_net options]
  local pad=$1 to=$2
  shift 2
  kd python3 tools/bridge_net.py "$out" "$pad" "$out" --to "$to" --width 0.2 --via 0.5 0.3 --grid 0.05 "$@" | tail -1
}
route U2.3 R17.1 --from-pad --width 0.15 --margin 10   # EN leaves U2 between its pins: 0.15 mm
route R16.2 R17.1 --width 0.15
route R16.1 Q_BAT.9 --margin 12                           # VSYS: down into U2's VIN zone
route R17.2 U2.7 --margin 10
route R18.1 Q_BAT.1
route R19.1 R18.2
route C21.1 R18.2
route U6.6 R18.2 --margin 15                            # IO3 sense line from the header side
# the IO3 sense line cuts the bottom GND pour: rejoin the USB-C side with a via, join C21's
# GND, connect the two pads whose spokes the new tracks cut solid, then re-place references
kd python3 distro-v3.2-kicad/scripts/bat_protect.py --finish "$out"
route C21.2 U2.7 --margin 5
kd python3 distro-v3.2-kicad/scripts/silk_refs.py "$out" "$out"
