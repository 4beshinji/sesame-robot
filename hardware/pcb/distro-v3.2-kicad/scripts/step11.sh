#!/usr/bin/env bash
# V3.2 step 11: power tracks widened, C20 to 0603, bare test pads on the bottom.
# Run from hardware/pcb:  distro-v3.2-kicad/scripts/step11.sh IN.kicad_pcb OUT.kicad_pcb
set -euo pipefail
in=$1
out=$2
cp "${in%.kicad_pcb}.kicad_pro" "${out%.kicad_pcb}.kicad_pro"
q() { grep -v -e Font -e 'memory leak' -e assert -e Debug || true; }
kd() { local o s=0; o=$(tools/kicad-docker "$@" 2>&1) || s=$?; printf '%s\n' "$o" | q; return $s; }

# a) every VSYS, VBUS, VBAT_RAW and CN1_2 track to the widest width that keeps the rules
kd python3 tools/widen_tracks.py "$in" "$out" VSYS --widths 1.5 1.2 1.0 0.8 0.6 --from 0.3 >/dev/null
for n in VBUS VBAT_RAW CN1_2; do
  kd python3 tools/widen_tracks.py "$out" "$out" $n --widths 1.5 1.2 1.0 0.8 0.6 --from 0.3 >/dev/null
done
# the wider tracks cut thermal spokes of three GND pads: connect them solid
kd python3 tools/pad_full.py "$out" U8.11 C13.2 C_MUX2.2
# b) C20 0805 -> 0603 (body clear of Q_USB)
kd python3 distro-v3.2-kicad/scripts/c20_0603.py "$out" "$out"
kd python3 distro-v3.2-kicad/scripts/silk_refs.py "$out" "$out" | tail -1
# c) test pads on existing vias (bottom), then refill so the stored fills are current
kd python3 distro-v3.2-kicad/scripts/test_points.py "$out" "$out"
kd python3 tools/refill.py "$out"
