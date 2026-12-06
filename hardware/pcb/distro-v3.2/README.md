# Sesame Distro Board V3.2 (work in progress)

V3.2 is a fix of the V3.1 board (`../distro-v3.1`). The V3.1 EasyEDA Standard
design was imported into KiCad 10, and the work continues in KiCad because KiCad
can run headless (DRC, zone fill, Gerber export, Python API).

- `kicad/sesame-distro-v3.2.kicad_pcb`: the board, imported from
  `../distro-v3.1/PCB_PCB_Sesame-Distro-Board-V3.1.json`, with JLCPCB 2-layer
  design rules set in `kicad/sesame-distro-v3.2.kicad_pro`.
- `kicad/drc-baseline.json`: DRC of the unchanged import (1089 violations, most
  of them silkscreen and via size).
- There is no KiCad schematic yet: `kicad-cli` cannot import EasyEDA schematics,
  so the netlist lives on the board pads. Use `../distro-v3.1/SCH_*.json` and its
  PNG as the reference schematic.

## Design rules (JLCPCB, 1 oz, 2 layers)

| Rule | Value |
|---|---|
| Min track / clearance | 0.127 mm |
| Min via | 0.3 mm drill, 0.5 mm diameter (new default via 0.3 / 0.6) |
| Min via annular ring | 0.1 mm |
| Hole to hole | 0.5 mm |
| Copper to board edge | 0.2 mm |

Check these against the live [JLCPCB capabilities page](https://jlcpcb.com/capabilities/pcb-capabilities) before ordering.

## Known V3.1 problems to fix

| # | Problem | Status | Evidence |
|---|---|---|---|
| 1 | GND island with no via: D1.2 (buck catch diode), C19.2, C_MUX1.1, R12.1 are cut off from GND | patched: via at (156.5, 101.0), 0.4 mm bottom track to a via at (162.3, 107.0) in the main GND; all nets whole, no new DRC items. A proper fix comes with #7 | `tools/net_islands.py` shows two GND groups; the bottom layer under the island is all signal traces, so a single stitching via does not fit. Needs local rerouting. See [issue #77](https://github.com/dorianborian/sesame-robot/issues/77) |
| 2 | C12, C13 (VSYS to GND) are 6.3 V parts (CL05A106MQ5NUNC) on a rail that sees up to 12 V | confirmed (BOM + pad nets) | Change to 25 V or higher parts |
| 3 | 97 vias at 0.2/0.3 mm and 16 at 0.375/0.55 mm: outside JLCPCB's standard 2-layer process | confirmed (DRC: 106 via_diameter, 97 drill_out_of_range, 122 annular_width) | Resize all to 0.3/0.5 minimum and clear the new clearance errors |
| 4 | 14 copper clearance errors below 0.127 mm, 13 copper-to-edge errors below 0.2 mm | confirmed (DRC) | |
| 5 | Silkscreen overlaps copper and other silk (≈400 items) | cosmetic | Clean up last |
| 7 | TPS54531 (U2) has no input capacitor near VIN/GND: the nearest VSYS caps are C13 (≈13 mm) and C12 (≈17 mm), against the datasheet layout rule. The D1 ground return is also long | found, to fix | Add a local 10 µF/25 V + 100 nF next to U2 pins 2/9 and give D1.2 a short, wide ground path to it |
| 6 | C3152552 (100 nF, C11/C_MUX1-3) has no price in the BOM, may be unavailable | to check | |

## Tools

See `../CLAUDE.md` for the commands.
