"""Add the router's tracks to the placed board, set the rules, fill the zones, save.
In the KiCad container: python3 finish.py PLACED.kicad_pcb TRACKS.txt OUT.kicad_pcb"""
import sys
from pathlib import Path

import pcbnew

sys.path.insert(0, str(Path(__file__).parent))
from design import TEXT  # noqa: E402

OX, OY = 100.0, 100.0
mm = pcbnew.FromMM
pt = lambda x, y: pcbnew.VECTOR2I(mm(OX + float(x)), mm(OY + float(y)))
src, tracks, out = sys.argv[1:4]
b = pcbnew.LoadBoard(src)
nets = b.GetNetsByName()
for line in open(tracks):
    k, net, *v = line.split()
    if k == "via":
        t = pcbnew.PCB_VIA(b)
        t.SetPosition(pt(*v))
        t.SetWidth(mm(0.5))
        t.SetDrill(mm(0.3))
        t.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
    else:
        t = pcbnew.PCB_TRACK(b)
        t.SetLayer(pcbnew.B_Cu if v[0] == "1" else pcbnew.F_Cu)
        t.SetWidth(mm(float(v[1])))
        t.SetStart(pt(*v[2:4]))
        t.SetEnd(pt(*v[4:6]))
    t.SetNet(nets[net])
    b.Add(t)
# battery ground pads carry the whole current: wide spokes
for ref in ("J3", "J4"):
    for pad in b.FindFootprintByReference(ref).Pads():
        pad.SetLocalThermalSpokeWidthOverride(mm(1.2))
for f in b.GetFootprints():  # the board is too dense for references; they stay on the fab layer
    f.Reference().SetVisible(False)
for text, side, x, y, size, angle in TEXT:
    t = pcbnew.PCB_TEXT(b)
    t.SetText(text)
    t.SetLayer(pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS)
    t.SetMirrored(side == "B")
    t.SetPosition(pt(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(size * 0.15))
    t.SetTextAngleDegrees(angle)
    b.Add(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(out, b)
print(len(b.GetTracks()), "tracks and vias")
