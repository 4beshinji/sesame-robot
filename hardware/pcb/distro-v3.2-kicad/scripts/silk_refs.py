#!/usr/bin/env python3
"""V3.2 step 7: reference designators placed where they can be read.

The references still sat where the V3.1 import put them, and after the buck re-layout and
the via work most of them lay on other parts' outlines, on pads or on each other.

Each reference keeps its place when it is clear. Otherwise it is tried, at 0 and 90
degrees, on every side of its part (outside the part's pads and silk, slid along that
side, up to 2 mm out) and on the part's own body between its pads, and goes to the clear place nearest the part.
"Clear" is: off every pad's mask opening and every other silk item by MARGIN, off other
parts' courtyards and the boxes round their pads and silk (a reference on another part
reads as that part's), and inside the
board outline by EDGE. The servo header labels S0-S7 are left where they are; H3 and H4 (the power switch
pads, named by the "POWER SW" text) are hidden; the button names
BOOT and RST go first, beside their button (not on it), and may touch their own outline
and come to 0.03 mm of the board edge (BOOT sits against the top edge). A reference with no clear place is hidden (it stays on the
fab layer and in the BOM / pick-and-place, which is what assembly uses).

  tools/kicad-docker python3 distro-v3.2-kicad/scripts/silk_refs.py IN.kicad_pcb OUT.kicad_pcb
"""
import math
import re
import sys

import pcbnew

mm, MM = pcbnew.FromMM, pcbnew.ToMM
MARGIN = mm(0.1)  # to pads (beyond their mask opening) and silk lines
TEXT_GAP = mm(0.25)  # to other text, so two labels do not read as one
EDGE = mm(0.15)  # to the board outline
STEP = mm(0.25)
SILK = pcbnew.F_SilkS
FIXED = re.compile(r"S[0-7]$")
HIDE = ("H3", "H4")  # the power switch pads: "POWER SW" already names them
MUST = ("BOOT", "RST")  # button names: placed first, may touch their own outline, never hidden


def box(item, layer=None):
    b = item.GetBoundingBox()
    return pcbnew.BOX2I(b.GetOrigin(), b.GetSize())


def main():
    src, dst = sys.argv[1], sys.argv[2]
    b = pcbnew.LoadBoard(src)

    outline = pcbnew.SHAPE_POLY_SET()
    b.GetBoardPolygonOutlines(outline, False)

    def body_box(fp):
        """Pads and own silk of the part."""
        bb = None
        for it in list(fp.Pads()) + [g for g in fp.GraphicalItems() if g.GetLayer() == SILK]:
            ib = box(it)
            if bb is None:
                bb = ib
            else:
                bb.Merge(ib)
        return bb or box(fp)

    # obstacles: (bbox, shape, owner uuid or None, clearance)
    obst = []
    for fp in b.GetFootprints():
        fid = fp.m_Uuid.AsString()
        for p in fp.Pads():
            if p.IsOnLayer(pcbnew.F_Cu) or p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                lay = pcbnew.F_Cu if p.IsOnLayer(pcbnew.F_Cu) else pcbnew.F_Mask
                clr = max(p.GetSolderMaskExpansion(pcbnew.F_Cu), 0) + MARGIN
                obst.append((box(p), p.GetEffectiveShape(lay), None, clr))
            if p.GetDrillSize().x:
                obst.append((box(p), p.GetEffectiveHoleShape(), None, MARGIN))
        for g in fp.GraphicalItems():
            if g.GetLayer() == SILK and g.IsVisible() if hasattr(g, "IsVisible") else g.GetLayer() == SILK:
                obst.append((box(g), g.GetEffectiveShape(SILK), ("silk", fid), MARGIN))
        # other parts' courtyards: a reference on another part reads as that part's
        fp.BuildCourtyardCaches()
        cy = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cy.OutlineCount():
            obst.append((cy.BBox(), cy, fid, 0))
        # and the box round its pads and silk: some courtyards cover the pads only
        # (C1's is a strip inside its 8 mm circle)
        bb = body_box(fp)
        body = pcbnew.SHAPE_POLY_SET()
        body.NewOutline()
        for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()),
                     (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
            body.Append(x, y)
        obst.append((body.BBox(), body, fid, 0))
        v = fp.Value()
        if v.IsVisible() and v.GetLayer() == SILK:
            obst.append((box(v), v.GetEffectiveShape(SILK), fid, MARGIN))
    for d in b.GetDrawings():
        if d.GetLayer() == SILK:
            gap = TEXT_GAP if d.GetClass() == "PCB_TEXT" else MARGIN
            obst.append((box(d), d.GetEffectiveShape(SILK), None, gap))

    refs = [fp for fp in b.GetFootprints() if fp.Reference().IsVisible() and fp.Reference().GetLayer() == SILK]
    # the servo header labels S0-S7 tell the user where each servo plugs in: they stay
    # under their headers, as placed, and block the others
    fixed = [fp for fp in refs if FIXED.match(fp.GetReference())]
    refs = [fp for fp in refs if fp not in fixed]

    def clear(fp, t, placed, relaxed=False):
        s = t.GetEffectiveShape(SILK)
        tb = box(t)
        grown = pcbnew.BOX2I(tb.GetOrigin(), tb.GetSize())
        grown.Inflate(mm(0.03) if relaxed else EDGE)
        for x, y in ((grown.GetLeft(), grown.GetTop()), (grown.GetRight(), grown.GetTop()),
                     (grown.GetLeft(), grown.GetBottom()), (grown.GetRight(), grown.GetBottom())):
            if not outline.Contains(pcbnew.VECTOR2I(x, y)):
                return False
        fid = fp.m_Uuid.AsString()
        probe = pcbnew.BOX2I(tb.GetOrigin(), tb.GetSize())
        probe.Inflate(mm(0.6))
        for ob, os_, owner, clr in obst + placed:
            if owner == fid or (relaxed and owner == ("silk", fid)) or not probe.Intersects(ob):
                continue
            if pcbnew.SHAPE.Collide(s, os_, clr):
                return False
        return True


    placed = [(box(fp.Reference()), fp.Reference().GetEffectiveShape(SILK), "ref", TEXT_GAP) for fp in fixed]
    count = {"kept": 0, "moved": 0, "hidden": 0}

    def block(t):
        placed.append((box(t), t.GetEffectiveShape(SILK), "ref", TEXT_GAP))

    def hide(fp):
        fp.Reference().SetVisible(False)
        count["hidden"] += 1
        print("hidden:", fp.GetReference())

    def place(fp, relaxed=False):
        t = fp.Reference()
        p0 = pcbnew.VECTOR2I(t.GetPosition().x, t.GetPosition().y)
        a0 = t.GetTextAngleDegrees()
        bb = body_box(fp)
        c = bb.Centre()
        best = None
        for ang in (0.0, 90.0):
            t.SetTextAngleDegrees(ang)
            t.SetPosition(c)
            tb = box(t)
            hw, hh = tb.GetWidth() // 2, tb.GetHeight() // 2
            # on the part's own body, where it has no pads (large parts: U1, U8, USBC1...)
            cands = [] if relaxed else [
                (x, y) for x in range(bb.GetLeft() + hw, bb.GetRight() - hw + 1, STEP)
                for y in range(bb.GetTop() + hh, bb.GetBottom() - hh + 1, STEP)]
            for extra in range(9):
                gap = MARGIN + mm(0.05) + extra * STEP
                top, bot = bb.GetTop() - gap - hh, bb.GetBottom() + gap + hh
                left, right = bb.GetLeft() - gap - hw, bb.GetRight() + gap + hw
                xs = range(bb.GetLeft() - hw, bb.GetRight() + hw + 1, STEP)
                ys = range(bb.GetTop() - hh, bb.GetBottom() + hh + 1, STEP)
                cands += [(x, top) for x in xs] + [(x, bot) for x in xs]
                cands += [(left, y) for y in ys] + [(right, y) for y in ys]
            for x, y in cands:
                d = math.hypot(x - c.x, y - c.y) + (0 if ang == a0 % 180 else mm(0.3))
                if best is not None and d >= best[0]:
                    continue
                t.SetPosition(pcbnew.VECTOR2I(int(x), int(y)))
                if clear(fp, t, placed, relaxed):
                    best = (d, ang, int(x), int(y))
        if best:
            _, ang, x, y = best
            t.SetTextAngleDegrees(ang)
            t.SetPosition(pcbnew.VECTOR2I(x, y))
            block(t)
            count["moved"] += 1
        else:
            t.SetTextAngleDegrees(a0)
            t.SetPosition(p0)
            hide(fp)

    # the button names first: where they are if clear, else beside their button
    for fp in [fp for fp in refs if fp.GetReference() in MUST]:
        if clear(fp, fp.Reference(), placed, True):
            block(fp.Reference())
            count["kept"] += 1
        else:
            place(fp, True)
    for fp in [fp for fp in refs if fp.GetReference() in HIDE]:
        hide(fp)
    others = [fp for fp in refs if fp.GetReference() not in MUST + HIDE]
    # big parts first: the small ones in crowded places have the most choice left last
    others.sort(key=lambda fp: -body_box(fp).GetArea())
    # references already clear (also of each other) stay, and block the rest
    rest = []
    for fp in others:
        if clear(fp, fp.Reference(), placed):
            block(fp.Reference())
            count["kept"] += 1
        else:
            rest.append(fp)
    for fp in rest:
        place(fp)
    print("references kept {kept}, moved {moved}, hidden {hidden}".format(**count))
    pcbnew.SaveBoard(dst, b)


if __name__ == "__main__":
    main()
