#!/usr/bin/env bash
# V3.2 step 2: every via to at least 0.5/0.3 mm (JLCPCB 2-layer minimum).
# Run from hardware/pcb:  distro-v3.2-kicad/scripts/via_step.sh IN.kicad_pcb OUT.kicad_pcb   (~1.5 h, mostly the shove)
#  1. resize; move the ones that then break a rule, straight or with a dogleg stub
#     (tools/resize_vias.py)
#  2. vias still breaking a rule: slide or jog the tracks in their way (tools/shove_via.py);
#     the U3_3 pair at R7 is left to via_hand.py, which re-lays that corner
#  3. hand fixes where no shove fits (via_hand.py), and two local routes they need
set -euo pipefail
in=$1 out=$2
cp "${in%.kicad_pcb}.kicad_pro" "${out%.kicad_pcb}.kicad_pro"
q() { grep -v -e Font -e 'memory leak' || true; }
# run in the container, drop font/leak noise, keep the exit status
kd() { local o s=0; o=$(tools/kicad-docker "$@" 2>&1) || s=$?; printf '%s\n' "$o" | q; return $s; }
kd python3 tools/resize_vias.py "$in" "$out" | grep -v -e '^  moved' -e STUCK
kd python3 tools/resize_vias.py "$out" "$out" --check-all --reach 1.0 --dogleg 1.5 | grep -v '^  moved'
kd python3 tools/shove_via.py "$out" "$out" --reach 0.4 \
  155.05,109.87 157.41,99.22 174.60,103.27 159.37,92.52 143.40,113.20 171.79,116.98 157.43,114.72 \
  170.67,96.03 169.40,96.03 172.91,109.60 156.58,114.83 155.81,113.81 \
  155.42,113.23 150.71,111.28 161.40,95.78
kd python3 distro-v3.2-kicad/scripts/via_hand.py "$out" "$out"
# C5.2 lost its GND via; USBC1's GND lost the link under R7; 3V3 lost its run under IO8
for spec in C5.2:0.2:4 R7.1:0.25:6 C11.2:0.38:4; do
  IFS=: read -r pad w m <<<"$spec"
  kd python3 tools/bridge_net.py "$out" "$pad" "$out" --width "$w" --margin "$m" --grid 0.05 --via 0.5 0.3 \
    | grep -E "^route|no route"
done
