# Sesame Distro Board V3.2, KiCad fork (work in progress)

This is the fork's own board. It is not upstream's Distro Board V3.2, which is a separate
redesign in `../distro-v3.2`: their fabrication files, BOMs and parts are not interchangeable.

V3.2 is a fix of the V3.1 board (`../distro-v3.1`). The V3.1 EasyEDA Standard
design was imported into KiCad 10, and the work continues in KiCad because KiCad
can run headless (DRC, zone fill, Gerber export, Python API).

- `kicad/sesame-distro-v3.2.kicad_pcb`: the board, imported from
  `../distro-v3.1/PCB_PCB_Sesame-Distro-Board-V3.1.json`, with JLCPCB 2-layer
  design rules set in `kicad/sesame-distro-v3.2.kicad_pro`.
- `kicad/drc-baseline.json`: DRC of the unchanged import (1090 items, most of
  them silkscreen and via size). `kicad/drc-current.json`: DRC of the board now
  (174 items, none of them copper: silkscreen, courtyards, the U8 footprint keep-out,
  paste margins, USBC1's own pad-to-hole, starved thermals on pads joined by tracks).
- `scripts/`: the edits to the V3.1 board as scripts, so they can be read, rerun
  and changed (see "Buck stage re-layout" below).
- `BOM_Sesame-Distro-Board-V3.2.csv`: the V3.1 BOM with the V3.2 changes (C12/C13,
  C11/C_MUX1-3, new C20 = Samsung CL10A106MA8NRNC 0603,
  [LCSC C96446](https://www.lcsc.com/product-detail/C96446.html)). The board's Value
  fields match it (`scripts/set_values.py`). Check stock and prices before ordering.
- `sim/`: ngspice model of U2's input network, V3.1 against V3.2.
- `kicad/sesame-distro-v3.2.kicad_sch` (PDF: `SCH_Sesame-Distro-Board-V3.2.pdf`): the
  V3.1 EasyEDA schematic converted by `tools/easyeda_sch.py`, with the V3.2 values and
  parts; its netlist is the board's, pin for pin (see "Schematic" below).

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
| 6 | C3152552 (100 nF, C11/C_MUX1-3) has no price in the BOM, may be unavailable | replaced: 100 nF 50 V X7R 0402, Samsung CL05B104KB54PNC ([LCSC C307331](https://www.lcsc.com/product-detail/C307331.html)), a JLCPCB basic part (step 13; Walsin C152814 before, an extended part) | |
| 10 | Mounting holes 2.032 mm NPTH: about the M2 screw's own diameter, and IO45 ran under the screw head (1.33 mm from the lower hole) | fixed: holes 2.1 mm, front-copper keep-out of 2.2 mm radius, IO45 moved to the back; see "Mounting holes" below | `hardware/cad/tools/pcb_frame_fit.py` |
| 11 | Battery + feed (CN1 to the power switch) 0.2 mm: 436 % of its IPC-2221 current at 4.4 A; one 0.5 mm 5V_SERVO path to the eight headers: 255 % at 5 A | fixed: battery feed 1.0 mm; header chain 1.5 mm and a second 0.8 mm feed from L1; see "Power feeds" below | `tools/power_path.py` |
| 12 | No battery under-voltage cut-off (upstream #47): the buck runs a 2S pack down until U2's internal 3.5 V lockout; nothing reads the battery voltage. C8/C9 are 6.3 V parts at 5.76 V | fixed: U2 EN divider stops the servo supply below 5.77 V; battery voltage on IO3; C8/C9 10 V; see "Battery protection" below | |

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

## Reference designators (#5, step 7)

`scripts/silk_refs.py` moves the references, which were still where the V3.1 import put
them (on other parts, on pads, on each other):

- A reference stays where it is if it is clear. Otherwise it goes to the nearest clear
  place beside its part (either orientation, up to 2 mm out) or on its own body between
  its pads. Clear means 0.1 mm off pad mask openings and silk lines, 0.25 mm off other
  text, off other parts' courtyards and pad/silk boxes, and 0.15 mm inside the edge.
- S0-S7 (where each servo plugs in) stay under their headers. BOOT and RST are placed
  first, beside their buttons; BOOT sits 0.03 mm inside the top edge, against its own
  outline.
- H3 and H4 (the power switch pads, labelled "POWER SW") are hidden, and so is every
  reference with no clear place: 35 in all, mostly 0402 passives round the buck and the
  USB input. They stay on the fab layer and in the BOM and pick-and-place files.

DRC 399 -> 171: silk overlap 180 -> 30, silk over copper 77 -> 2. What is left is part
outlines touching each other where the parts sit close (C13/C_MUX2, R9/C4, BOOT/R5,
C6/R12) and BOOT's text on its own outline. Copper is unchanged.

## Power feeds (#11)

- **Battery +** (CN1.2 to the power switch H4): the V3.1 track was 0.2 mm, 21 mm on the
  back. Now 1.0 mm: down the back past USB-C (between its shell legs), one 0.8/0.4 via,
  then on top to H4; 0.8 mm for the 0.9 mm next to the via, clear of 3V3. A 0.2 mm GND
  link between USB-C shell pads 1 and 2 on the back gave way (the shell is grounded on
  top), and shell pad 4 connects solid to the bottom pour instead of by spokes.
- **5V_SERVO**: the header chain S0-S7 on top is 1.5 mm (was 0.5; the S6-S7 link on the
  back stays 0.5 so the GND pour under C5 stays joined). A second 0.8 mm feed runs from
  L1.2 to the header chain between S1 and S2: under the WROOM module's pin row on the
  back and top, four 0.8/0.4 vias, clear of the R2 sense track. The V3.1 trunk (L1 to S7,
  0.5 mm) stays in parallel; the two share 5 A about 2.1 / 2.9 A. C1 to S7 is 1.5-2 mm.
- `tools/widen_tracks.py` widens a net's tracks as far as the rules allow;
  `tools/bridge_net.py` routed both feeds.

## Battery protection (#12, step 9)

`scripts/bat_step.sh` (parts and nets in `scripts/bat_protect.py`):

- **Servo cut-off**: R16 200 k from VSYS to U2 EN, R17 47 k from EN to GND
  (SLVSBI5B 7.3.4: EN 1.25 V, 1 uA pull-up and 3 uA hysteresis). U2 starts at 6.37 V
  and stops at 5.77 V, 2.9 V a cell. EN is 2.4 V at 12 V from USB-C (max 6 V). R17 is
  next to U2 (above the BOOT button); R16 is at the VSYS copper over C3, and a 0.15 mm
  EN track joins them.
  This stops the servos only: U3 (3V3) still runs the ESP32 from the battery. The
  firmware has to read IO3 and go to deep sleep to stop the drain; the cut-off is the
  last resort behind it.
- **Battery voltage on IO3**: R18 100 k from VBAT_RAW, R19 33 k and C21 100 nF to GND,
  next to C1. IO3 = VBAT / 4.03 (2.08 V at 8.4 V, 1.43 V at 5.77 V), ADC1 channel 2.
  IO3 is also on the expansion header (U6.6) and is a strapping pin (JTAG source,
  read only when an eFuse selects it), so it is not a free pin any more. The sense track
  runs from U6.6 on both layers to the divider; it cut the bottom GND pour, so a GND
  via at (166.62, 98.30) rejoins the USB-C side.
- **C8, C9**: 10 uF 10 V X5R 0603 (Samsung CL10A106KP8NNNC, LCSC C19702, JLCPCB basic)
  in place of 22 uF 6.3 V; after DC bias at 5.76 V both are about 4 uF.
- New parts: R16 C25764, R17 C25792 (JLCPCB basic); R18, R19, C21 reuse the R9, R14 and
  C11 parts. USBC1 pad 1 and R19 pad 2 connect solid to the pour (their spokes were cut).
- `tools/find_space.py` now also keeps parts inside the board outline (it put R16/R17
  over the top edge at y 90.82 before).

## kicad-happy findings (step 10)

[kicad-happy](https://github.com/aklofas/kicad-happy) (`analyze_pcb.py --full`,
`analyze_gerbers.py`; pure Python, no KiCad needed) was run on the board and the Gerber
zip. It reads the zone fills stored in the file, so refill first (`tools/refill.py`).
`scripts/c2_move.py` fixes the two real problems it found on the board:

- **C2 under U2**: the buck re-layout had put C2 (BOOT capacitor, 0402) between U2's
  pins 1 and 8, under the SOIC body. DRC showed only a courtyard overlap. C2 is now
  upright to the right of U2's body at (152.65, 99.10), 0.3 mm tracks to pins 1 and 8;
  two hot-loop GND stitching vias moved to (153.40, 98.25) and (153.30, 100.25).
- **VIN zone on Q_USB**: the VSYS zone around U2 pin 2 and C20 met Q_USB's drain pad by
  0.15 mm. Its right edge moves from x 153.75 to 154.6.

The rest, checked against the board:

| Finding | Verdict |
|---|---|
| GND in 2 islands (C21.2) | False: C21's GND track overlaps the bottom pour along its length, but kicad-happy only joins a track to a fill at its end points. KiCad and `net_islands.py` see it connected. |
| Courtyard overlaps around U2, C19/C6, R2/R12, R14 | Courtyards only. Bodies (pads and nominal package size) are apart. |
| C20 with Q_USB | Real, small: C20's 0805 body (1.25 mm) sat in a 1.21 mm gap between U2's (4.9 mm) and Q_USB's (3.1 mm) nominal bodies. Fixed in step 11: C20 is an 0603 (0.8 mm). |
| Parts 0.16-0.46 mm from the edge (C3, C13, C_MUX2, R5, U6, H3/H4 as in V3.1; R16, R17 new) | Copper keeps the 0.2 mm edge rule. Order with edge rails (JLCPCB adds them for assembly). |
| No fiducials | As in V3.1; JLCPCB assembles without them. |
| Via ring 0.1 mm (0.5/0.3) | Inside JLCPCB's 2-layer standard; below IPC Class 2 (0.125 mm). |
| 0.13-0.15 mm signal tracks | Above JLCPCB's 0.127 mm minimum. |
| No thermal vias on Q_BAT, Q_USB, U8 | Load switches and the PD chip dissipate little (Q_BAT about 0.2 W at 4.4 A). As in V3.1. |
| Paste flashes fewer than copper | Every SMD pad has paste; the rest are THT pads, vias and the test pads. |
| Test point coverage; via in pad TP1-TP6 | Step 11 adds six bare test pads for bring-up, not for ICT. Each sits on an open via on purpose: no paste, no solder, only a probe. |

## Step 11: power tracks, C20, test pads

`scripts/step11.sh`:

- **Power tracks**: every VSYS, VBUS, VBAT_RAW and CN1_2 track goes to the widest of
  1.5/1.2/1.0/0.8/0.6 mm that keeps all rules (`tools/widen_tracks.py`). The VSYS stub
  at Q_BAT is now 0.8 mm (224 % -> 159 % of IPC at 4.4 A). VBUS's drop is 61 mV at 2.3 A
  (was 84 mV). The bottlenecks left are hemmed in by other nets: VBUS's 0.5 mm bottom
  track between U8_1 and IO9, and VBAT_RAW's and CN1_2's 0.8 mm. They are over 100 % only
  near the buck's 5 A limit, and only for a few mm. U8.11, C13.2 and C_MUX2.2 connect solid
  to the pour (the wider tracks cut their spokes; `tools/pad_full.py`).
- **C20**: 0603 in place of 0805 (`scripts/c20_0603.py`; Samsung CL10A106MA8NRNC,
  10 uF 25 V X5R, LCSC C96446). Its body clears Q_USB and U2. At 8 V it keeps less
  capacitance than the 0805; C12 and C13 still sit on VSYS next to it.
- **Test pads**: TP1-TP6, 1 mm bare pads on the bottom, each on an existing via, net name
  on the bottom silkscreen (`scripts/test_points.py`): VSYS, 5V, 3V3, IO3, VBAT, GND.
  No new copper and no BOM line. BUCK_EN has no via: probe R17 pad 1 on the top.
- **U7 part number**: LTC4416EMS#TRPBF (tape and reel, LCSC C580905, about $4.1) in
  place of LTC4416EMS#PBF (tube, C694754, $7.8): the same chip in different packaging.
  A cheaper circuit was looked at and not taken: TI TPS2121 (about $0.9, replaces U7
  and both FETs) has 56 mohm and a 4.5 A current limit; at the buck's 5 A out (4.4 A
  from the battery) that is 0.25 V and 1 W lost, against about 0.04 V with the
  CSD25402Q3A FETs, and the limit would cut servo current peaks.

## Board name (step 12)

The front silkscreen carried the upstream author's board name and URL ("SESAME DISTRO",
"www.doriantodd.com"). Apache 2.0 (the repository's licence) allows selling the board
but grants no right to those names (section 6), so `scripts/rebrand.py` replaces them
with "TANGLETETRA" and "tangle-tech.com", same place and size. DRC 173 -> 174: the old
URL already touched R9's silk outline once; the "g" descenders now touch it twice
(cosmetic, silk on silk).

Step 15 (`scripts/emoji.py`): the V3.1 face art under the name becomes three star-struck
faces in silk (2.0 mm circles at 0.15 mm, filled star eyes and grin). DRC unchanged.

## JLCPCB basic parts (step 13)

JLCPCB's Economic PCBA charges $3 for each extended part (a part not in its basic or
preferred list). Checked against the daily basic/preferred list of
[jlcpcb-parts-database](https://github.com/CDFER/jlcpcb-parts-database) (2026-11-20),
four extended parts had a basic or preferred stand-in:

| Parts | Was | Now |
|---|---|---|
| C2, C7, C18 | 100 nF Vishay VJ0402Y104KXJPW1BC (C3891429) | 100 nF 50 V X7R Samsung CL05B104KB54PNC (C307331, basic) |
| C11, C_MUX1-3, C21 | 100 nF 50 V Walsin 0402B104K500CT (C152814) | the same C307331 |
| C10 | 1 uF Y5V Yageo CC0402MRY5V6BB105 (C527031) | 1 uF 25 V X5R Samsung CL05A105KA5NQNC (C52923, basic, as C5) |
| R2 | 62 k 0.1 % Yageo RT0603BRD0762KL (C136961) | 62 k 1 % Uniroyal 0603WAF6202T5E (C23221, preferred) |

R2 at 1 % with R12 at 1 % puts VOUT within about 1.5 % of 5.76 V. Left extended: C12/C13
(no basic 2.2 uF 0402 above 6.3 V), R6 (no basic 45.3 k), the ICs, FETs, L1, U4, D1, USBC1,
the switches and the through-hole parts. `scripts/jlc_basic.py` sets C2, C7 and C18 to
"100nF 50V" on the board; the BOM has 40 lines.

## CH224A for CH224K (step 14)

JLCPCB had no stock of U8, the USB PD sink CH224K (C970725). WCH's CH224 datasheet
(V2.1, section 7.2.1) replaces a CH224K in single-resistor mode with the CH224A on the same
PCB (WCH recommends the CH224A over the CH224K): same ESSOP-10 pinout, and

- R4 (VBUS to pin 1) 1 k -> 0 ohm: CH224A's pin 1 is VHV, fed from VBUS directly with a
  1 uF cap (C10, 25 V since step 13).
- R8 (VBUS to pin 8) 10 k -> 0 ohm: pin 8 is VBUS sense, shorted to VHV.
- R11 on CFG1 stays 24 k: 12 V in the CH224A table, as in the CH224K's.

BOM: U8 CH224A (LCSC C42459160, about $0.24); R4, R8 0402WGF0000TCE (C17168, basic).
`scripts/ch224a.py` sets the three values on the board. `scripts/pnp.py` now writes the
board's values into the pick-and-place Comment column (it kept V3.1's: C12/C13 read 10 uF,
C8/C9 22 uF).

## Schematic

`tools/easyeda_sch.py` converts the V3.1 EasyEDA schematic
(`../distro-v3.1/SCH_*.json`) into `kicad/sesame-distro-v3.2.kicad_sch`; KiCad cannot
import EasyEDA schematics itself. Symbols are drawn as in EasyEDA, all pins passive;
GND and the supplies are power symbols with a PWR_FLAG each, other net ports global
labels. Values and footprints come from the board (`tools/board_parts.py`), MPN and
LCSC from the V3.2 BOM. The V3.2 parts the V3.1 sheet lacks (C20, C21, R16-R19, TP1-TP6)
sit in a column on the right with a label on each pin, and U2 EN gets BUCK_EN.

- `tools/sch_vs_board.py`: the schematic's netlist against the board, pin by pin: 72
  nets, 251 pins, no difference.
- ERC (`kicad/erc-current.json`): warnings only (symbols embedded, not in a library;
  footprint names without a library; 12 off-grid wire ends from EasyEDA).
- kicad-happy `analyze_schematic.py`: finds the dividers (R2/R12 5.76 V, R6/R7 3.32 V,
  R16/R17 EN, R18/R19 IO3) and both regulators. Its errors are VM-001 on IO1-3, IO14,
  IO45, IO47 and IO48: the expansion header U6 carries 5V_SERVO next to them, so it
  takes those pins for a 5 V domain. Nothing on the board drives them above 3.3 V; a
  5 V device plugged into U6 would.

The board's footprints are not linked to the symbols by UUID. In KiCad, "Update PCB
from Schematic" with "Re-link footprints to schematic symbols based on their reference
designators" ties them together.

## Fabrication files

`scripts/fab.sh` writes, from the board:

- `Gerber_Sesame-Distro-Board-V3.2.zip`: copper, mask, paste, silk, outline, and PTH and
  NPTH drill files (Excellon, mm). Upload as is.
- `PickAndPlace_Sesame-Distro-Board-V3.2.csv`: V3.1's EasyEDA file (whose rotations JLCPCB
  takes as they are) with each part moved and turned by what V3.2 changed
  (`scripts/pnp.py`; the frame, Mid X = x - 120 and Mid Y = 110 - y, holds on every part
  of the import). The parts V3.1 does not have get new rows; the test pads (excluded from
  position files) get none.
- `BOM_JLCPCB_Sesame-Distro-Board-V3.2.csv`: Comment, Designator, Footprint, LCSC Part #,
  from the V3.2 BOM. The script fails if a placed part is missing from it or the other
  way round.
- `kicad/render/fab/*.png`: each layer plotted by KiCad, to look at before ordering.

## Checks before ordering

Run on the current board (`tools/power_path.py`, `sim/buck_loop.py`, KiCad DRC):

- **Connectivity**: every pad on the same net as in the V3.1 import, apart from the new
  parts (C20, C21, R16-R19) and U2 EN (`net_islands.py`). V3.1 is a working board, so the circuit is V3.1's.
- **DRC**: no copper item (clearance, short, unconnected, hole, via, edge).
- **Power copper** (IPC-2221, 1 oz outer layer, current for a 20 C rise; drop and loss
  from the resistor network of the net; after the power-feed changes below):

  | Net (path) | Load | Worst track | Share of IPC limit | Drop |
  |---|---|---|---|---|
  | CN1_2 (battery + to the power switch) | 4.4 A (5 A out, 6.4 V battery) | 0.8 mm neck at the via | 159 % | 65 mV |
  | CN1_2 | 2 A | same | 72 % | 29 mV |
  | 5V_SERVO (L1 to S0-S7) | 5 A (0.625 A per header) | 0.5 mm old trunk (2.1 A of it) | 108 % | 57 mV at S0 |
  | 5V_SERVO | 1.9 A | | < 50 % | 22 mV |
  | VBAT_RAW (switch to Q_BAT) | 4.4 A | 0.80 mm | 159 % | 27 mV |
  | VSYS (Q_BAT to U2) | 4.4 A | 0.80 mm stub at Q_BAT | 159 % (short; zone after it) | 4 mV |
  | VBUS (USB-C to Q_USB) | 2.3 A (12 V PD) | 0.50 mm bottom track past U8 | 117 % | 61 mV |
  | 3V3 (U4 to U1) | 0.5 A | 0.35 mm | < 50 % | 20 mV |

  Before the changes: CN1_2 was 0.2 mm (436 % at 4.4 A, 198 % at 2 A) and 5V_SERVO one
  0.5 mm path (255 % at 5 A, 171 mV at S0). The rest are V3.1's widths; over 100 % only
  near the buck's 5 A limit.
- **Buck loop** (`sim/buck_loop.py`): VOUT is 5.76 V (R2 62 k / R12 10 k, as in V3.1).
  Phase margin 70-130 deg from 0.3 to 5 A and C1 ESR 30-150 mohm, crossover 2 kHz
  (36-54 kHz once C1's ESR zero is low). A 0.5 -> 3 A step dips 150 mV (2.6 %).
  C8/C9 are 10 V parts now (they were 6.3 V at 91 % of rating). The buck leaves
  regulation below about 6.5 V in (93 % max duty), so between 6.5 V and the 5.77 V
  cut-off the servos get somewhat less than 5.76 V.
- **USB**: D+ 63 mm, D- 56 mm, 0.2 mm, two vias each. ESP32-S3 USB is full speed
  (12 Mbit/s), where 7 mm of skew (about 40 ps) and an uncontrolled impedance do not
  matter.

## Bring-up

1. Before power: no short from VSYS, 5V_SERVO, 3V3 or VBUS to GND (meter, both ways).
   The bottom test pads TP1-TP6 carry VSYS, 5V, 3V3, IO3, VBAT and GND.
2. Bench supply, 7.4 V, 0.3 A limit, into CN1 (BAT +/-), switch on, no servos, no
   module flashed: VSYS 7.4 V, 5V_SERVO 5.76 V, 3V3 3.3 V; LED1 on. Current should be
   tens of mA.
3. USB-C from a PD charger: U8 (CH224A) asks for 12 V; VBUS 12 V, VSYS follows the
   higher source (U7 LTC4416).
4. Flash the firmware over USB-C (ESP32S3 Dev Module, USB CDC on boot), check the serial
   console at 115200 and the OLED on JST1.
5. Battery cut-off: bench supply into CN1, servos off. Ramp up: 5V_SERVO comes on near
   6.4 V; ramp down: it goes off near 5.8 V. IO3 reads VBAT / 4.03 (1.84 V at 7.4 V).
   With `BATTERY_SENSE_PIN 3` in the firmware, `bat` on the serial console shows the
   voltage, and below 6.2 V for 10 s the robot goes to deep sleep (`firmware/README.md`).
6. One servo on S0, then all eight; raise the limit to 3 A. `rn wf` / `/api/command`.
   Watch 5V_SERVO for dips while all servos move, and feel the CN1 trace on the back
   (CN1 to the power switch) and the 5V_SERVO trunk under the headers for heat.

