# Sesame Distro Board V3.2 (work in progress)

V3.2 is a fix of the V3.1 board (`../distro-v3.1`). The V3.1 EasyEDA Standard
design was imported into KiCad 10, and the work continues in KiCad because KiCad
can run headless (DRC, zone fill, Gerber export, Python API).

- `kicad/sesame-distro-v3.2.kicad_pcb`: the board, imported from
  `../distro-v3.1/PCB_PCB_Sesame-Distro-Board-V3.1.json`, with JLCPCB 2-layer
  design rules set in `kicad/sesame-distro-v3.2.kicad_pro`.
- `kicad/drc-baseline.json`: DRC of the unchanged import (1090 items, most of
  them silkscreen and via size). `kicad/drc-current.json`: DRC of the board now
  (399 items, none of them copper: silkscreen, courtyards, the U8 footprint keep-out,
  paste margins, USBC1's own pad-to-hole, starved thermals on pads joined by tracks).
- `scripts/`: the edits to the V3.1 board as scripts, so they can be read, rerun
  and changed (see "Buck stage re-layout" below).
- `BOM_Sesame-Distro-Board-V3.2.csv`: the V3.1 BOM with the V3.2 changes (C12/C13,
  C11/C_MUX1-3, new C20 = Samsung CL21A106KAYNNNE,
  [LCSC C15850](https://www.lcsc.com/product-detail/C15850.html)). The board's Value
  fields match it (`scripts/set_values.py`). Check stock and prices before ordering.
- `sim/`: ngspice model of U2's input network, V3.1 against V3.2.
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
| 1 | GND island with no via: D1.2 (buck catch diode), C19.2, C_MUX1.1, R12.1 are cut off from GND | fixed by the buck re-layout (#7): D1.2 now sits in the hot-loop GND zone with C20 and U2, stitched to the bottom pour | `tools/net_islands.py` shows two GND groups; the bottom layer under the island is all signal traces, so a single stitching via does not fit. Needs local rerouting. See [issue #77](https://github.com/dorianborian/sesame-robot/issues/77) |
| 2 | C12, C13 (VSYS to GND) are 6.3 V parts (CL05A106MQ5NUNC) on a rail that sees up to 12 V | fixed: 2.2 µF 25 V X5R 0402, Samsung CL05A225KA5NUNC ([LCSC C307418](https://www.lcsc.com/product-detail/C307418.html)); C20 is the buck's bulk input cap now | BOM + pad nets |
| 3 | 97 vias at 0.2/0.3 mm and 16 at 0.375/0.55 mm: outside JLCPCB's standard 2-layer process | fixed: every via at least 0.5/0.3, see "Via resize" below | DRC: 106 via_diameter, 97 drill_out_of_range, 122 annular_width before |
| 4 | 14 copper clearance errors below 0.127 mm, 13 copper-to-edge errors below 0.2 mm | fixed (step 2 and `scripts/clear_step.sh`, see "Clearance and edge" below); 2 hole-clearance items left inside the USBC1 footprint | DRC |
| 5 | Silkscreen overlaps copper and other silk (≈400 items) | reduced: see "Silkscreen" below; about 260 cosmetic items left | |
| 7 | TPS54531 (U2) has no input capacitor near VIN/GND: the nearest VSYS caps are C13 (≈13 mm) and C12 (≈17 mm), against the datasheet layout rule. The D1 ground return is also long | fixed: buck re-layout, see below | |
| 8 | VBAT_RAW ran ≈45 mm at 0.5 mm, under U2, from H3 to Q_BAT | fixed: 9 mm at 0.8 mm on the bottom layer | |
| 9 | Buck power copper was 0.2 mm (U2 VIN and PH feed) and 0.5 mm (5V_SERVO); compensation parts C6/R14 were 12 mm from U2; R2 sensed 5 V at the servo header through a trunk under U2 | fixed: zones for VIN, PH and the hot-loop GND, 0.6 mm 5V_SERVO feeds, all feedback parts under U2 pins 5 to 7, sense at L1 | |
| 6 | C3152552 (100 nF, C11/C_MUX1-3) has no price in the BOM, may be unavailable | replaced: 100 nF 50 V X7R 0402, Walsin 0402B104K500CT ([LCSC C152814](https://www.lcsc.com/product-detail/C152814.html)), a JLCPCB basic part | |
| 10 | Mounting holes 2.032 mm NPTH: about the M2 screw's own diameter, and IO45 ran under the screw head (1.33 mm from the lower hole) | fixed: holes 2.1 mm, front-copper keep-out of 2.2 mm radius, IO45 moved to the back; see "Mounting holes" below | `hardware/cad/tools/pcb_frame_fit.py` |

## Tools

See `../CLAUDE.md` for the commands.

## Buck stage re-layout (#1, #7, #8, #9)

Made by two scripts, run in order on the step-1 board (see `../CLAUDE.md`):

1. `scripts/buck_relayout.py`: rips up the buck copper and the traces in its way,
   moves parts, adds C20, the zones, fixed short traces and vias.
2. `scripts/route_buck.sh`: routes what is left open with `tools/bridge_net.py`
   (signals keep off the bottom layer under the buck), draws the IO45 crossing
   (`scripts/io45_crossing.py`), and rejoins any GND or 5V_SERVO piece the
   signal routes cut off.

What changed:

- U2 turned 180°: VIN (pin 2) and BOOT face the input side, PH (pin 8) faces L1.
- **C20, 10 µF 25 V X5R 0805 (new part; candidate Samsung CL21A106KAYNNNE)** next
  to U2 pin 2. Hot loop C20 → U2 → D1 on a top-layer GND zone, 5 stitching vias
  to the bottom pour, 6 thermal vias in U2's pad. VSYS and PH are zones too.
- L1 1.3 mm lower; R12, R2 (divider) and C6, C19, R14 (compensation) under U2
  pins 5 to 7, their GND taken from pin 7. R2 senses 5 V at L1 instead of at the
  servo header. R9 moved next to U7.
- VBAT_RAW: H3 to Q_BAT direct, 0.8 mm, one 0.8/0.4 via.
- 5V_SERVO: L1 to C1 and to the headers at 0.6 mm; the old 0.5 mm trunk is kept
  as a second feed from L1.
- Rerouted because they were in the way: 3V3, IO9, IO45, IO47, SS (U2_4), U7_2.

Checks:

- `tools/net_islands.py ALL --ref`: no net split; the only pad change against
  V3.1 is the new C20 (VSYS, GND).
- DRC: 1090 → 936. No new clearance or short. New items are courtyard overlaps
  (7 → 19: the small parts around U2 sit closer than their courtyards, the pads
  pass the clearance rule) and 2 starved thermals to the low-priority GND pour on
  pads that are already joined by tracks.
- `sim/buck_input.py` (ngspice, estimated parasitics, 3 A load, 570 kHz):

  | Input | V3.1 VIN ripple | V3.2 VIN ripple |
  |---|---|---|
  | 12 V (USB-PD) | 2.79 V p-p, min 10.44 V | 0.49 V p-p, min 11.67 V |
  | 7.4 V (2S battery) | 3.05 V p-p, min 5.65 V | 0.62 V p-p, min 6.96 V |

  C20 carries about 1.2 A RMS at 12 V; C12/C13 drop from 0.85 A to 0.27 A.

Left as it was (for later steps or a later pass):

- The V3.1 3V3 and VBUS tracks still cross the bottom GND pour under the hot loop
  (x ≈ 155 to 156).
- IO47 now has 4 vias around the buck; IO45 crosses under the battery via with
  0.13 mm track and about 0.13 mm clearance on each side.
- Hole-clearance, via-size and edge items of the V3.1 small vias: step 2 (#3, #4).

## Via resize (#3)

`scripts/via_step.sh` (about 1.5 h) takes the buck re-layout board to all vias at
0.5/0.3 mm or larger, JLCPCB's 2-layer minimum
([capabilities](https://jlcpcb.com/capabilities/pcb-capabilities),
[via size vs annular ring](https://jlcpcb.com/help/answers/detail/110-minimum-via-size-vs.-minimum-annular-ring-size)):

1. `tools/resize_vias.py`: resize, then move each via that breaks a rule to the
   nearest spot that clears it, straight (its tracks follow) or with a short dogleg
   stub per layer.
2. `tools/shove_via.py`: for the vias still stuck, slide the tracks in their way
   (free ends move, joined tracks follow), or jog them round the via.
3. `scripts/via_hand.py`, where nothing fits:
   - C_MUX1 0.15 mm down, for the U8_1 via.
   - The U3_3 corner at R7 re-laid without the top GND link under R7, which frees the
     CC2 via.
   - The GND via between EN and IO1 removed; C5.2 gets a new GND route.
   - IO45's hop over CN1_2: CN1_2 0.08 mm NW, GATE_BAT's diagonal to U7.10 0.34 mm E.
   - IO9's via off the IO47 diagonal; IO8 on the top layer from JST1.4 all the way,
     and the 3V3 run it crossed rerouted (0.38 mm).
4. `tools/bridge_net.py` routes C5.2 (GND), R7.1 (GND) and C11.2 (3V3) back.

Checks: no net split, pad map unchanged (apart from C20); DRC 936 → 598. All via
size, annular, drill and hole-to-hole items are gone, hole clearance 101 → 5 (3 VBUS
tracks by a USBC1 NPTH, 2 inside the USBC1 footprint), clearance 4 → 2. No new item.

## Clearance and edge (#4)

`scripts/clear_step.sh`:

- `scripts/clear_fix.py`:
  - GATE_USB under Q_BAT 0.01 mm up, clear of Q_BAT pads 1-4.
  - A GND stub by BOOT.1 0.02 mm shorter.
  - VBUS from USBC1.B4A9 bent round the USBC1 locating hole. The top stub is now
    0.3 mm wide for 0.9 mm.
- `tools/edge_pull.py` pulls edge tracks in to 0.2 mm from the board edge. The tracks
  squeezed between the edge and a pad row are narrowed first: IO0 to 0.15 mm by R5,
  and IO1, IO3 and USB_D+ to 0.18 mm along the U6 header.

DRC 598 → 580: copper-to-edge 13 → 0, clearance 2 → 0, hole clearance 5 → 2. No new
item, no net split. The 2 left are USBC1's own GND pads (A1B12, B1A12) at 0.244 mm
from its own locating holes, as the footprint is drawn.

## Silkscreen (#5)

`scripts/silk_cleanup.py`:

- The Value fields are hidden. The import printed every part value, for example
  "HX PH254-01-03-Z-L11.5 pcb pin header" on each servo header. References stay.
- Silk text is raised to 0.8 mm where the bigger text stays clear of pads and other
  text. 14 labels stay at 0.6 or 0.72 mm, mostly the U6 header pin labels.
- 51 outline pieces that ran over other parts' pads are removed. Most were left by the
  buck re-layout.
- The logo reads V3.2.

DRC 580 → 399. Silk over copper 199 → 77 and silk overlap 199 → 180 (most of what is
left is reference text over dense 0402 parts). Copper is unchanged.

## Mounting holes (#10)

The board is held by two M2 self-tapping screws at the USB end into the
Internal-Frame. `hardware/cad/tools/pcb_frame_fit.py` (build123d, see
`../../cad/tools/`) reads `hardware/cad/Sesame-ESP32-v122.step` and checks the fit:

- The frame top has 1.75 mm pilot holes; the pair at model (62.363, -9.643) and
  (62.363, -5.325) is 4.318 mm apart, the same as the board's two holes, so the hole
  position is kept.
- Placed on that pair, the board sits inside the top cover's opening with 0.27 mm to
  the cover at the closest point and no overlap with the frame; USBC1 faces the cover's
  cut-out.
- The frame's other pilot holes under the board fall on the S0 header, Q_USB, the U6
  header and the ESP32 antenna keep-out, so no hole is added.

`scripts/mount_step.sh` (`scripts/mount_holes.py`, then `tools/bridge_net.py`):

- Both holes 2.032 -> 2.1 mm, so an M2 screw clears them at the -0.08 mm drill
  tolerance. 0.50 mm of board is left between each hole and the edge, about 0.16 mm
  at worst-case JLCPCB tolerances (outline ±0.2, drill +0.13, position ±0.075); V3.1
  had 0.54 mm. 2.2 mm was rejected: 0.45 mm, about 0.11 mm at worst case. The
  top cover wall is 0.4-0.5 mm past the board edge there, so the outline cannot grow.
- A front-copper rule area (no tracks or vias) of radius 2.2 mm round each hole for the
  screw head (4.0 mm pan head). Pads and the GND pour may stay: LED1.1 (GND) is just
  outside the head.
- IO45 left the front: its via at (176.388, 96.03) and the two front tracks past the
  lower hole are removed, and a back route with one via at (183.37, 100.63) joins
  the edge run. The bottom GND pour around the holes, cut off by this route and with no
  pad in it, is gone; the front GND pour there stays.

Checks: no net split, pad map unchanged (apart from C20), DRC 399 -> 399 with no new item.

