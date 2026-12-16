# PCB work with Claude

KiCad is not installed on the host and there is no sudo. KiCad 10 runs from the
official Docker image (`docker pull kicad/kicad:10.0`) through `tools/kicad-docker`,
which mounts the current directory at `/w`. Pass paths relative to the current directory.
`inkscape` on the host is a Flatpak (`flatpak install --user flathub org.inkscape.Inkscape`)
behind a `~/.local/bin/inkscape` wrapper that runs it with `--filesystem=host --filesystem=/tmp`.

Run these from `hardware/pcb/`:

```sh
# Import an EasyEDA Standard board (JSON) into KiCad
tools/kicad-docker kicad-cli pcb import -o out.kicad_pcb in.json

# DRC with zone refill; rules come from the matching .kicad_pro
tools/kicad-docker kicad-cli pcb drc --refill-zones --format json -o drc.json distro-v3.2-kicad/kicad/sesame-distro-v3.2.kicad_pcb

# Connectivity of every net (exit 1 if a net is split or a pad changed net vs the V3.1 import)
tools/kicad-docker python3 tools/net_islands.py distro-v3.2-kicad/kicad/sesame-distro-v3.2.kicad_pcb ALL \
  --ref distro-v3.2-kicad/kicad/padmap-v3.1.json

# DRC counts and new/fixed items against the untouched import (runs on the host)
python3 -I tools/drc_diff.py distro-v3.2-kicad/kicad/drc-baseline.json distro-v3.2-kicad/kicad/drc-current.json

# Route a cut-off piece of a net back to the rest of it (grid router, both layers, vias)
tools/kicad-docker python3 tools/bridge_net.py IN.kicad_pcb D1.2 OUT.kicad_pcb --width 0.4 --dry-run

# Draw a region (board mm) with net names; highlighted net in green; F, B or FB layers
tools/kicad-docker python3 tools/render_region.py BOARD 146 94 166 112 distro-v3.2-kicad/kicad/render/x.svg GND B
inkscape distro-v3.2-kicad/kicad/render/x.svg --export-type=png --export-filename=distro-v3.2-kicad/kicad/render/x.png

# Places where a stitching via fits between top and bottom fills of a net
tools/kicad-docker python3 tools/find_via_sites.py distro-v3.2-kicad/kicad/sesame-distro-v3.2.kicad_pcb D1.2 GND 0.6

# Where a footprint fits (pads clear of other copper, courtyards apart), nearest to a pad
tools/kicad-docker python3 tools/find_space.py BOARD R9 163 94 172 102 --near U7.2

# V3.2 buck re-layout, from the step-1 board (commit 808c529) to the current one
tools/kicad-docker python3 distro-v3.2-kicad/scripts/buck_relayout.py IN.kicad_pcb distro-v3.2-kicad/kicad/work.kicad_pcb
distro-v3.2-kicad/scripts/route_buck.sh distro-v3.2-kicad/kicad/work.kicad_pcb distro-v3.2-kicad/kicad/routed.kicad_pcb   # ~10 min

# V3.2 step 2: all vias to 0.5/0.3 (resize, dogleg, shove, hand fixes, local routes; ~1.5 h)
distro-v3.2-kicad/scripts/via_step.sh distro-v3.2-kicad/kicad/IN.kicad_pcb distro-v3.2-kicad/kicad/vias.kicad_pcb

# Resize vias; move or dogleg the ones that then break a rule; report the rest
tools/kicad-docker python3 tools/resize_vias.py IN.kicad_pcb OUT.kicad_pcb --check-all --reach 1.0 --dogleg 1.5

# Make room for vias at X,Y by sliding or jogging the tracks in their way
tools/kicad-docker python3 tools/shove_via.py IN.kicad_pcb OUT.kicad_pcb --reach 0.4 --why 155.05,109.87

# V3.2 step 3: clearance fixes and tracks pulled in from the board edge
distro-v3.2-kicad/scripts/clear_step.sh IN.kicad_pcb OUT.kicad_pcb
tools/kicad-docker python3 tools/edge_pull.py IN.kicad_pcb OUT.kicad_pcb --width 0.18 IO1 IO3

# V3.2 steps 4 and 5: part values to the V3.2 BOM; silkscreen cleanup
tools/kicad-docker python3 distro-v3.2-kicad/scripts/set_values.py IN.kicad_pcb OUT.kicad_pcb
tools/kicad-docker python3 distro-v3.2-kicad/scripts/silk_cleanup.py IN.kicad_pcb OUT.kicad_pcb

# V3.2 step 6: mounting holes to 2.1 mm, screw-head keep-out, IO45 off the front there
distro-v3.2-kicad/scripts/mount_step.sh IN.kicad_pcb OUT.kicad_pcb

# V3.2 step 7: reference designators moved clear of pads, silk and other parts, or hidden
tools/kicad-docker python3 distro-v3.2-kicad/scripts/silk_refs.py IN.kicad_pcb OUT.kicad_pcb

# V3.2 step 9: battery cut-off on U2 EN, battery voltage on IO3, C8/C9 at 10 V (~15 min)
distro-v3.2-kicad/scripts/bat_step.sh IN.kicad_pcb OUT.kicad_pcb

# V3.2 step 10: C2 out from under U2, VIN zone onto Q_USB's drain (kicad-happy findings)
tools/kicad-docker python3 distro-v3.2-kicad/scripts/c2_move.py IN.kicad_pcb OUT.kicad_pcb
tools/kicad-docker python3 distro-v3.2-kicad/scripts/silk_refs.py OUT.kicad_pcb OUT.kicad_pcb

# V3.2 step 11: power tracks widened, C20 to 0603, bottom test pads (~10 min)
distro-v3.2-kicad/scripts/step11.sh IN.kicad_pcb OUT.kicad_pcb

# V3.2 step 12: the fork's board name and URL on the front silkscreen
tools/kicad-docker python3 distro-v3.2-kicad/scripts/rebrand.py IN.kicad_pcb OUT.kicad_pcb

# V3.2 step 13: board values for the parts moved to JLCPCB basic parts (BOM change)
tools/kicad-docker python3 distro-v3.2-kicad/scripts/jlc_basic.py IN.kicad_pcb OUT.kicad_pcb

# V3.2 step 14: U8 CH224K -> CH224A (R4, R8 to 0 ohm; BOM change)
tools/kicad-docker python3 distro-v3.2-kicad/scripts/ch224a.py IN.kicad_pcb OUT.kicad_pcb

# V3.2 step 15: three star-struck faces in place of the V3.1 face art (front silk)
tools/kicad-docker python3 distro-v3.2-kicad/scripts/emoji.py IN.kicad_pcb OUT.kicad_pcb

# Connect pads solid to their zones (after a track cuts their thermal spokes)
tools/kicad-docker python3 tools/pad_full.py BOARD U8.11 C13.2

# Schematic from the V3.1 EasyEDA sheet with the board's values; check it against the board
tools/kicad-docker python3 tools/board_parts.py BOARD distro-v3.2-kicad/kicad/schimp/parts.json
python3 -I tools/easyeda_sch.py distro-v3.1/SCH_Sesame-Distro-Board-V3.1.json distro-v3.2-kicad/kicad/schimp/parts.json \
  distro-v3.2-kicad/kicad/sesame-distro-v3.2.kicad_sch --bom distro-v3.2-kicad/BOM_Sesame-Distro-Board-V3.2.csv \
  --title "Sesame Distro Board V3.2"
tools/kicad-docker kicad-cli sch upgrade --force distro-v3.2-kicad/kicad/sesame-distro-v3.2.kicad_sch
tools/kicad-docker kicad-cli sch export netlist --format kicadxml -o distro-v3.2-kicad/kicad/schimp/net.xml \
  distro-v3.2-kicad/kicad/sesame-distro-v3.2.kicad_sch
python3 -I tools/sch_vs_board.py distro-v3.2-kicad/kicad/schimp/net.xml distro-v3.2-kicad/kicad/schimp/parts.json

# Refill zones and save (for tools that read stored fills, e.g. kicad-happy)
tools/kicad-docker python3 tools/refill.py BOARD

# 3D render to PNG (no part bodies: the EasyEDA import has no 3D models)
tools/kicad-docker kicad-cli pcb render --side top --quality high --zoom 1.5 -o distro-v3.2-kicad/kicad/render/top.png BOARD

# Fabrication files (Gerber zip, pick-and-place in the V3.1/JLCPCB format, JLCPCB BOM, layer PNGs)
distro-v3.2-kicad/scripts/fab.sh

# DC current of a power net against IPC-2221 (resistor network, loads at pads)
tools/kicad-docker python3 tools/power_path.py BOARD 5V_SERVO L1.2 --load S0.2=0.625 --load S7.2=0.625

# Widen a net's tracks to the widest of --widths that keeps every rule (run DRC after)
tools/kicad-docker python3 tools/widen_tracks.py IN.kicad_pcb OUT.kicad_pcb 5V_SERVO --widths 1.5 1.2 1.0 0.8

# U2 loop phase margin and load-step dip (ngspice in the container)
python3 -I distro-v3.2-kicad/sim/buck_loop.py

# Board against the frame and top cover of the STEP model (build123d, on the host; from the repo root)
bash hardware/cad/tools/run.sh hardware/cad/tools/pcb_frame_fit.py fit.png

# Input ripple of U2, V3.1 against V3.2 (ngspice in the container)
python3 -I distro-v3.2-kicad/sim/buck_input.py

# Look at copper: export SVG, then convert to PNG on the host with inkscape and read it
tools/kicad-docker kicad-cli pcb export svg --mode-single --fit-page-to-board --exclude-drawing-sheet \
  --layers F.Cu,Edge.Cuts -o distro-v3.2-kicad/kicad/render/top.svg distro-v3.2-kicad/kicad/sesame-distro-v3.2.kicad_pcb
```

Notes:
- `python3` inside the container has the `pcbnew` module; save edits with
  `pcbnew.SaveBoard(path, board)`.
- KiCad's ratsnest does not flag a zone island that holds pads (islands are kept),
  so check the ground net with `tools/net_islands.py`, not DRC alone.
- `.kicad_pcb` is plain S-expression text. Small edits can be made directly, but
  edit through `pcbnew` for anything that touches geometry or zones.
- After every change: DRC to `drc-current.json`, `drc_diff.py` against the baseline, and
  `net_islands.py ALL --ref`. A change is good when the pad map is unchanged, no net is
  split and DRC shows no new items.
- `bridge_net.py` options: `--to REF.PAD` target group, `--from-pad` start at that pad
  only (not at copper already joined to it), `--avoid X0 Y0 X1 Y1 F|B|FB` keep-out box
  (repeatable), `--solid-priority` (zones below it are pours that refill, not
  obstacles). It keeps clearance, hole clearance, hole-to-hole and edge rules.
- A board copy needs its `.kicad_pro` next to it (same base name): without it DRC and
  `pcbnew` run with zero clearances and every check passes.
- A 0.5/0.3 via needs 0.40 mm from its centre to other copper, not 0.38: the hole
  clearance (0.254 from the drill) is the larger rule.
- `PCB_TRACK.GetStart()` / `GetEnd()` return live references: copy a point
  (`pcbnew.VECTOR2I(p.x, p.y)`) before moving the track, or the saved point moves too.
  Board items are not hashable; key them by `m_Uuid.AsString()`.
- Circuit simulation: `ngspice` is in the container (`tools/kicad-docker ngspice -b deck.cir`).
  It checks part values (caps, buck loop), not layout.
