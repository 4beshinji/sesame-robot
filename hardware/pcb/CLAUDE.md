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

# Connectivity of one net through zone fills, tracks, vias and pads
tools/kicad-docker python3 tools/net_islands.py distro-v3.2/kicad/sesame-distro-v3.2.kicad_pcb GND

# Places where a stitching via fits between top and bottom fills of a net
tools/kicad-docker python3 tools/find_via_sites.py distro-v3.2/kicad/sesame-distro-v3.2.kicad_pcb D1.2 GND 0.6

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
- Run DRC after every change and compare its counts with `distro-v3.2/kicad/drc-baseline.json`.
