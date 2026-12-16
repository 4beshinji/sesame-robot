#!/usr/bin/env bash
# V3.2 step 6: mounting holes for M2 self-tapping screws into the frame.
# Run from hardware/pcb:  distro-v3.2-kicad/scripts/mount_step.sh IN.kicad_pcb OUT.kicad_pcb
#  1. mount_holes.py: holes to 2.1 mm, screw-head keep-out on the front, IO45 cut there
#  2. tools/bridge_net.py: IO45 (U6.10 side) back to U1.26 on the back, off the keep-out
set -euo pipefail
in=$1 out=$2
cp "${in%.kicad_pcb}.kicad_pro" "${out%.kicad_pcb}.kicad_pro"
q() { grep -v -e Font -e 'memory leak' -e 'assert' || true; }
kd() { local o s=0; o=$(tools/kicad-docker "$@" 2>&1) || s=$?; printf '%s\n' "$o" | q; return $s; }
kd python3 distro-v3.2-kicad/scripts/mount_holes.py "$in" "$out"
kd python3 tools/bridge_net.py "$out" U6.10 "$out" --to U1.26 --width 0.2 --via 0.5 0.3 \
  --avoid 180.4 91.0 185.0 100.3 F
