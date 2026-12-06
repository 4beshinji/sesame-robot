# PCB work with Claude

KiCad is not installed on the host and there is no sudo. KiCad 10 runs from the
official Docker image through `tools/kicad-docker`, which mounts the current
directory at `/w`. Pass paths relative to the current directory.

Run these from `hardware/pcb/`:

```sh
# Import an EasyEDA Standard board (JSON) into KiCad
tools/kicad-docker kicad-cli pcb import -o out.kicad_pcb in.json

# DRC with zone refill; rules come from the matching .kicad_pro
tools/kicad-docker kicad-cli pcb drc --refill-zones --format json -o drc.json distro-v3.2/kicad/sesame-distro-v3.2.kicad_pcb

# Connectivity of every net (exit 1 if a net is split or a pad changed net vs the V3.1 import)
tools/kicad-docker python3 tools/net_islands.py distro-v3.2/kicad/sesame-distro-v3.2.kicad_pcb ALL \
  --ref distro-v3.2/kicad/padmap-v3.1.json

# DRC counts and new/fixed items against the untouched import (runs on the host)
python3 -I tools/drc_diff.py distro-v3.2/kicad/drc-baseline.json distro-v3.2/kicad/drc-current.json

# Route a cut-off piece of a net back to the rest of it (grid router, both layers, vias)
tools/kicad-docker python3 tools/bridge_net.py IN.kicad_pcb D1.2 OUT.kicad_pcb --width 0.4 --dry-run

# Draw a region (board mm) with net names; highlighted net in green; F, B or FB layers
tools/kicad-docker python3 tools/render_region.py BOARD 146 94 166 112 distro-v3.2/kicad/render/x.svg GND B
inkscape distro-v3.2/kicad/render/x.svg --export-type=png --export-filename=distro-v3.2/kicad/render/x.png

# Places where a stitching via fits between top and bottom fills of a net
tools/kicad-docker python3 tools/find_via_sites.py distro-v3.2/kicad/sesame-distro-v3.2.kicad_pcb D1.2 GND 0.6

# Where a footprint fits (pads clear of other copper, courtyards apart), nearest to a pad
tools/kicad-docker python3 tools/find_space.py BOARD R9 163 94 172 102 --near U7.2

# V3.2 buck re-layout, from the step-1 board (commit 808c529) to the current one
tools/kicad-docker python3 distro-v3.2/scripts/buck_relayout.py IN.kicad_pcb distro-v3.2/kicad/work.kicad_pcb
distro-v3.2/scripts/route_buck.sh distro-v3.2/kicad/work.kicad_pcb distro-v3.2/kicad/routed.kicad_pcb   # ~10 min

# Input ripple of U2, V3.1 against V3.2 (ngspice in the container)
python3 -I distro-v3.2/sim/buck_input.py

# Look at copper: export SVG, then convert to PNG on the host with inkscape and read it
tools/kicad-docker kicad-cli pcb export svg --mode-single --fit-page-to-board --exclude-drawing-sheet \
  --layers F.Cu,Edge.Cuts -o distro-v3.2/kicad/render/top.svg distro-v3.2/kicad/sesame-distro-v3.2.kicad_pcb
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
- Circuit simulation: `ngspice` is in the container (`tools/kicad-docker ngspice -b deck.cir`).
  It checks part values (caps, buck loop), not layout.
