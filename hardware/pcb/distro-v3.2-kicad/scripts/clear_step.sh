#!/usr/bin/env bash
# V3.2 step 3: the V3.1 clearance, hole-clearance and copper-to-edge items.
# Run from hardware/pcb:  distro-v3.2-kicad/scripts/clear_step.sh IN.kicad_pcb OUT.kicad_pcb
#  1. clear_fix.py: GATE_USB under Q_BAT, a GND stub by BOOT, VBUS round the USBC1 hole
#  2. tools/edge_pull.py: tracks along the board edge pulled in to 0.2 mm; where they
#     are squeezed against a pad row they are narrowed first (IO0 0.15 mm by R5 at the
#     top edge; IO1, IO3, USB_D+ 0.18 mm by the U6 header at the bottom edge)
set -euo pipefail
in=$1 out=$2
cp "${in%.kicad_pcb}.kicad_pro" "${out%.kicad_pcb}.kicad_pro"
q() { grep -v -e Font -e 'memory leak' || true; }
kd() { local o s=0; o=$(tools/kicad-docker "$@" 2>&1) || s=$?; printf '%s\n' "$o" | q; return $s; }
kd python3 distro-v3.2-kicad/scripts/clear_fix.py "$in" "$out"
kd python3 tools/edge_pull.py "$out" "$out" --width 0.15 IO0
kd python3 tools/edge_pull.py "$out" "$out" --width 0.18 IO1 IO3 USB_D+
