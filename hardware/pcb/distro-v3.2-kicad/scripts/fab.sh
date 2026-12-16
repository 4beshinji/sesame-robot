#!/usr/bin/env bash
# V3.2 fabrication files for JLCPCB: Gerbers + drill (zip), pick-and-place, BOM.
# Run from hardware/pcb:  distro-v3.2-kicad/scripts/fab.sh
# Writes distro-v3.2-kicad/Gerber_Sesame-Distro-Board-V3.2.zip,
#        distro-v3.2-kicad/PickAndPlace_Sesame-Distro-Board-V3.2.csv (V3.1 format, see pnp.py),
#        distro-v3.2-kicad/BOM_JLCPCB_Sesame-Distro-Board-V3.2.csv (Comment, Designator, Footprint, LCSC)
# and a PNG of every layer in distro-v3.2-kicad/kicad/render/fab/ for checking by eye.
set -euo pipefail
D=distro-v3.2-kicad
K=$D/kicad
B=$K/sesame-distro-v3.2.kicad_pcb
W=$K/fab-work
rm -rf "$W"; mkdir -p "$W/gerber" "$K/render/fab"
q() { grep -v -e Font -e 'memory leak' -e assert -e Debug || true; }
kd() { local o s=0; o=$(tools/kicad-docker "$@" 2>&1) || s=$?; printf '%s\n' "$o" | q; return $s; }

kd kicad-cli pcb export gerbers --check-zones --subtract-soldermask -o "$W/gerber/" \
  -l F.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts "$B"
kd kicad-cli pcb export drill --format excellon --excellon-units mm --excellon-separate-th \
  -o "$W/gerber/" "$B"
rm -f "$D/Gerber_Sesame-Distro-Board-V3.2.zip"
(cd "$W/gerber" && zip -q -X "../../../Gerber_Sesame-Distro-Board-V3.2.zip" ./*.g?? ./*.gm1 ./*.drl)

# pick-and-place from V3.1's (JLCPCB-proven rotations), moved by what V3.2 changed
git show 7cf7c41:hardware/pcb/distro-v3.2/kicad/sesame-distro-v3.2.kicad_pcb > "$W/import.kicad_pcb"
cp "$K/sesame-distro-v3.2.kicad_pro" "$W/import.kicad_pro"
kd python3 $D/scripts/pnp.py "$W/import.kicad_pcb" "$B" \
  distro-v3.1/PickAndPlace_PCB_Sesame-Distro-Board-V3.1.csv "$D/PickAndPlace_Sesame-Distro-Board-V3.2.csv"

# JLCPCB BOM from the V3.2 BOM, checked against the placement file
python3 -I - "$D/BOM_Sesame-Distro-Board-V3.2.csv" "$D/PickAndPlace_Sesame-Distro-Board-V3.2.csv" \
  "$D/BOM_JLCPCB_Sesame-Distro-Board-V3.2.csv" <<'EOF'
import csv, sys
bom, pnp, out = sys.argv[1:4]
rows = list(csv.DictReader(open(bom, encoding="utf-8-sig")))
refs = {r["Designator"] for r in csv.DictReader(open(pnp))}
seen = set()
with open(out, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
    for r in rows:
        d = [x.strip() for x in r["Designator"].split(",")]
        seen.update(d)
        w.writerow([r["Name"], ",".join(d), r["Footprint"], r["Supplier Part"]])
missing, extra = refs - seen, seen - refs
print(f"BOM: {len(rows)} lines, {len(seen)} parts; placed but not in BOM: {sorted(missing) or 'none'};"
      f" in BOM but not placed: {sorted(extra) or 'none'}")
if missing or extra:
    sys.exit(1)
EOF

# a PNG per layer, plotted by KiCad as the Gerbers were (same plotter and settings)
for l in F.Cu B.Cu F.Paste F.Silkscreen B.Silkscreen F.Mask B.Mask; do
  n=${l/./_}
  kd kicad-cli pcb export svg --mode-single --fit-page-to-board --exclude-drawing-sheet --check-zones \
    --layers "$l,Edge.Cuts" -o "$K/render/fab/$n.svg" "$B"
  inkscape "$K/render/fab/$n.svg" --export-type=png --export-width=1600 --export-background=white \
    --export-filename="$K/render/fab/$n.png" 2>/dev/null
done
unzip -l "$D/Gerber_Sesame-Distro-Board-V3.2.zip"
