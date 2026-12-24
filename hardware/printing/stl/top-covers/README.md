# Top Cover Styles

## Enclosed v100
Current modern version of sesame top cover, includes 5mm x 2mm magnet slots for hats! Front display wires are covered, supports multicolor details.

## Cat v100
Modern Version of the enclosed top cover with cat ears instead of stubby ears! Updated with all current features with magnet support for hats, and multicolor details.

## No Ears v100
Template for designing your own ears for Sesame. The areas right next to where the ears ussually go is a little thin so this version is only really meant for desiging ears onto. (Includes all previously mentioned features)

## Orb (fork variant, not test-printed yet)
Cat-eared ball with a round 1.28" GC9A01 (240x240, SPI) display instead of the OLED. Fits the stock frame, joints and rocker switch.

<img src="../../assets/topcover-orb-preview.png" alt="topcover-orb-preview" width="50%">

| File (`Top-Cover-Orb-*.stl`) | Qty | Notes |
| --- | --- | --- |
| `Base` | 1 | Prints upside down, as exported |
| `Ball` | 1 | Supports inside the dome and under the display collar |
| `Display-Retainer` | 1 | Fill the gap behind the display module with foam |
| `Hip-Ring-x4` | 4 | Orange; glue into the grooves |
| `Ear-Bands` | 1 | Red; optional, load as a part of `Ball` for multicolor. Otherwise paint the grooves |

Extra screws: 8 of M2 x 5 mm self-threading (4 for the retainer, 4 from below into the ball). Join the ball to the base before the cover goes on the frame.

The display seat takes a module board up to 38.5 mm in diameter, with a header tab up to 23 mm wide that ends at most 27 mm from the screen centre. Measure your module first; the sizes are constants at the top of [orb_cover.py](../../../cad/tools/orb_cover.py). In the firmware set `ROUND_DISPLAY` to `true`; see its [README](../../../../firmware/README.md#round-display-orb-top-cover) for the wiring.
