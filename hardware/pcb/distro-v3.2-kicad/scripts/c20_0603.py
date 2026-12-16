#!/usr/bin/env python3
"""V3.2 step 11b: C20 from 0805 to 0603 (Samsung CL10A106MA8NRNC, 10 uF 25 V X5R, LCSC C96446).

C20's 0805 body (1.25 mm) sat in a 1.21 mm gap between U2's and Q_USB's nominal bodies
(kicad-happy PM-001). An 0603 body is 0.8 mm wide. Same centre and rotation; the VIN and
hot-loop GND zones refill onto the smaller pads.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/c20_0603.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

src, out = sys.argv[1:3]
b = pcbnew.LoadBoard(src)
old = b.FindFootprintByReference("C20")
nets = {p.GetNumber(): p.GetNet() for p in old.Pads()}
new = pcbnew.FootprintLoad("/usr/share/kicad/footprints/Capacitor_SMD.pretty", "C_0603_1608Metric")
new.SetReference("C20")
new.SetValue("10uF 25V")
new.SetOrientation(old.GetOrientation())
new.SetPosition(old.GetPosition())
new.Reference().SetVisible(old.Reference().IsVisible())
for p in new.Pads():
    p.SetNet(nets[p.GetNumber()])
b.Remove(old)
b.Add(new)
pcbnew.SaveBoard(out, b)
