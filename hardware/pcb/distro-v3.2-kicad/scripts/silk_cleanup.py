#!/usr/bin/env python3
"""V3.2 step 5: silkscreen cleanup.

- Value fields off the silk. The import printed every part value ("HX PH254-01-03-Z-L11.5
  pcb pin header" on each servo header, resistor values in a TrueType font too thin to
  print); they made most of the silk overlap items. References stay.
- Silk text below 0.8 mm high goes to 0.8 mm, with a stroke of at least 0.15 mm, where
  the bigger text stays off the pads and other text (most header pin labels next to
  U6 do not, and stay 0.6 mm).
- Footprint outline pieces that run over another part's pad (left by the step-1 buck
  re-layout, which moved parts together) are removed; the fab would clip them anyway.
  Outline pieces over the part's own pads are left for the fab to clip.
- The "V3.1" in the logo (four silk polygons right of the face) becomes a "V3.2" text
  of the same height. Run once: on a board that already says V3.2 it does nothing.

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/silk_cleanup.py IN.kicad_pcb OUT.kicad_pcb
"""
import sys

import pcbnew

mm, MM = pcbnew.FromMM, pcbnew.ToMM
MIN_H, MIN_W = 0.8, 0.15
SILK = (pcbnew.F_SilkS, pcbnew.B_SilkS)


def over_pad(t, pads, texts):
    """Text on a pad's mask opening (plus 0.05 mm), or on another silk text."""
    cu = pcbnew.F_Cu if t.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Cu
    s = t.GetEffectiveShape(t.GetLayer())
    bb = t.GetBoundingBox()
    big = pcbnew.BOX2I(bb.GetOrigin(), bb.GetSize())
    big.Inflate(mm(0.5))
    for _, p in pads:
        if p.IsOnLayer(cu) and big.Intersects(p.GetBoundingBox()) and pcbnew.SHAPE.Collide(
                s, p.GetEffectiveShape(cu), max(p.GetSolderMaskExpansion(cu), 0) + mm(0.05)):
            return True
    return any(o.GetLayer() == t.GetLayer() and o.m_Uuid.AsString() != t.m_Uuid.AsString()
               and o.IsVisible() and bb.Intersects(o.GetBoundingBox()) for o in texts)


def grow_text(t, what, pads, texts):
    """Grow to MIN_H, unless the bigger text would then touch a pad or other text."""
    if t.GetLayer() not in SILK or not t.IsVisible():
        return 0
    h = MM(t.GetTextHeight())
    if h >= MIN_H - 1e-6:
        return 0
    size, width = t.GetTextSize(), t.GetTextThickness()
    k = MIN_H / h
    t.SetTextSize(pcbnew.VECTOR2I(mm(MM(t.GetTextWidth()) * k), mm(MIN_H)))
    t.SetTextThickness(max(width, mm(MIN_W)))
    if over_pad(t, pads, texts):
        t.SetTextSize(size)
        t.SetTextThickness(width)
        print(f"  text {what!r} stays {h:.2f} mm (would run onto a pad or text)")
        return 0
    print(f"  text {what!r} {h:.2f} -> {MIN_H} mm")
    return 1


def _inside(bb, x0, y0, x1, y1):
    return (MM(bb.GetLeft()) >= x0 and MM(bb.GetRight()) <= x1
            and MM(bb.GetTop()) >= y0 and MM(bb.GetBottom()) <= y1)


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)
    pads = [(f.GetReference(), p) for f in b.GetFootprints() for p in f.Pads()]
    hidden = grown = cut = 0
    for f in b.GetFootprints():
        v = f.Value()
        if v.IsVisible():
            v.SetVisible(False)
            hidden += 1
    texts = [f.Reference() for f in b.GetFootprints()] + [
        d for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT)]
    for t in texts:
        grown += grow_text(t, t.GetText(), pads, texts)

    doomed = []
    for f in b.GetFootprints():
        for g in [g for g in f.GraphicalItems()]:
            if g.GetClass() != "PCB_SHAPE" or g.GetLayer() not in SILK:
                continue
            cu = pcbnew.F_Cu if g.GetLayer() == pcbnew.F_SilkS else pcbnew.B_Cu
            s = g.GetEffectiveShape(g.GetLayer())
            bb = g.GetBoundingBox()
            bb.Inflate(mm(1))
            for o, p in pads:
                if o == f.GetReference() or not p.IsOnLayer(cu) or not bb.Intersects(p.GetBoundingBox()):
                    continue
                if pcbnew.SHAPE.Collide(s, p.GetEffectiveShape(cu), mm(0.1)):
                    print(f"  cut {f.GetReference()} outline piece over {o}.{p.GetNumber()}")
                    doomed.append((f, g))
                    break
    for f, g in doomed:
        f.Remove(g)
    cut = len(doomed)
    marks = [d for d in b.GetDrawings() if d.GetLayer() == pcbnew.F_SilkS and not isinstance(d, pcbnew.PCB_TEXT)
             and d.GetShape() == pcbnew.SHAPE_T_POLY and _inside(d.GetBoundingBox(), 176.1, 93.2, 181.4, 95.0)]
    if len(marks) == 4:
        for d in marks:
            b.Remove(d)
        t = pcbnew.PCB_TEXT(b)
        t.SetText("V3.2")
        t.SetLayer(pcbnew.F_SilkS)
        t.SetTextSize(pcbnew.VECTOR2I(mm(1.3), mm(1.5)))
        t.SetTextThickness(mm(0.3))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_LEFT)
        t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        t.SetPosition(pcbnew.VECTOR2I(mm(176.24), mm(94.11)))
        b.Add(t)
        print("  logo V3.1 -> V3.2")
    print(f"{hidden} value fields hidden, {grown} texts grown, {cut} outline pieces cut")
    pcbnew.SaveBoard(dst, b)


if __name__ == "__main__":
    main()
