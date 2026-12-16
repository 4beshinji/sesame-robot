#!/usr/bin/env python3
"""V3.2 step 9: battery under-voltage cut-off of the servo buck, battery voltage to IO3,
C8/C9 at a 10 V rating.

- R16 200 k (VSYS to U2 EN) and R17 45.3 k (EN to GND): U2 (TPS54531) starts at about
  6.57 V and stops at 5.97 V (SLVSBI5B 7.3.4: EN 1.25 V, 1 uA pull-up, 3 uA hysteresis;
  Ren1 = (Vstart - Vstop) / 3 uA, Ren2 = VEN / ((Vstart - VEN) / Ren1 + 1 uA)).
  Below 3.0 V a cell the servos lose power. EN sees 2.4 V at 12 V in (max 6 V).
- R18 100 k (VBAT_RAW to IO3), R19 33 k and C21 100 nF (IO3 to GND): the battery voltage
  divided by 4.03 on IO3 (ADC1 channel 2), 2.08 V at 8.4 V. IO3 also goes to the
  expansion header (U6.6), which loses it as a free pin.
- C8, C9: 10 uF 10 V X5R 0603 (Samsung CL10A106KP8NNNC, LCSC C19702, JLCPCB basic)
  in place of 22 uF 6.3 V at 5.76 V; about the same capacitance is left after DC bias.

Each new part is placed at X Y ROT given on the command line (from tools/find_space.py);
routing is done afterwards with tools/bridge_net.py (see bat_step.sh).

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/bat_protect.py IN.kicad_pcb OUT.kicad_pcb \
      R16=X,Y,ROT R17=... R18=... R19=... C21=...
  tools/kicad-docker python3 distro-v3.2-kicad/scripts/bat_protect.py --finish BOARD.kicad_pcb

--finish, after routing: the IO3 sense line cuts the bottom GND pour, so a GND via at
(166.62, 98.30) rejoins the USB-C side; R19 pad 2 and USBC1 pad 1, whose spokes the new
tracks cut, connect solid to the pour.
"""
import sys

import pcbnew

LIB = "/usr/share/kicad/footprints"
PARTS = {  # ref: (library, footprint, value, pad 1 net, pad 2 net)
    "R16": ("Resistor_SMD", "R_0402_1005Metric", "200k", "VSYS", "BUCK_EN"),
    "R17": ("Resistor_SMD", "R_0402_1005Metric", "47k", "BUCK_EN", "GND"),
    "R18": ("Resistor_SMD", "R_0402_1005Metric", "100k", "VBAT_RAW", "IO3"),
    "R19": ("Resistor_SMD", "R_0402_1005Metric", "33k", "IO3", "GND"),
    "C21": ("Capacitor_SMD", "C_0402_1005Metric", "100nF", "IO3", "GND"),
}


def finish(path):
    mm = pcbnew.FromMM
    b = pcbnew.LoadBoard(path)
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(mm(166.62), mm(98.30)))
    v.SetWidth(mm(0.5))
    v.SetDrill(mm(0.3))
    v.SetNet(b.FindNet("GND"))
    b.Add(v)
    for ref, num in (("R19", "2"), ("USBC1", "1")):
        p = [p for p in b.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]
        p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.SaveBoard(path, b)


def main():
    if sys.argv[1] == "--finish":
        finish(sys.argv[2])
        return
    src, out = sys.argv[1:3]
    place = {}
    for arg in sys.argv[3:]:
        ref, xyr = arg.split("=")
        x, y, r = (float(v) for v in xyr.split(","))
        place[ref] = (x, y, r)
    mm = pcbnew.FromMM
    b = pcbnew.LoadBoard(src)

    def net(name):
        n = b.FindNet(name)
        if n is None:
            n = pcbnew.NETINFO_ITEM(b, name)
            n.thisown = 0
            b.Add(n)
        return n

    u2en = [p for p in b.FindFootprintByReference("U2").Pads() if p.GetNumber() == "3"][0]
    u2en.SetNet(net("BUCK_EN"))
    for ref in ("C8", "C9"):
        b.FindFootprintByReference(ref).SetValue("10uF 10V")

    for i, (ref, (lib, name, value, n1, n2)) in enumerate(PARTS.items()):
        f = b.FindFootprintByReference(ref)
        if f is None:
            f = pcbnew.FootprintLoad(f"{LIB}/{lib}.pretty", name)
            f.SetReference(ref)
            b.Add(f)
        f.SetValue(value)
        x, y, r = place.get(ref, (100 + 3 * i, 80, 0))  # off the board until placed
        f.SetOrientationDegrees(r)
        f.SetPosition(pcbnew.VECTOR2I(mm(x), mm(y)))
        for p in f.Pads():
            p.SetNet(net(n1 if p.GetNumber() == "1" else n2))
    pcbnew.SaveBoard(out, b)


if __name__ == "__main__":
    main()
