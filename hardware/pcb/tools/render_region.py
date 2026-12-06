#!/usr/bin/env python3
"""Draw one region of the board as SVG, with net names, for looking at routing.

Top copper red, bottom copper blue (both half transparent), the highlighted net in
green on whichever layer, zone fills included, a 1 mm grid labelled in board mm,
and pad labels "REF.pad net". Convert to PNG on the host with inkscape.

  tools/kicad-docker python3 tools/render_region.py board.kicad_pcb X0 Y0 X1 Y1 out.svg [NET=GND] [layers=FB]
"""
import sys
from xml.sax.saxutils import escape

import pcbnew

SCALE = 40  # px per mm


def main():
    path = sys.argv[1]
    x0, y0, x1, y1 = map(float, sys.argv[2:6])
    out = sys.argv[6]
    hl = sys.argv[7] if len(sys.argv) > 7 else "GND"
    which = sys.argv[8] if len(sys.argv) > 8 else "FB"
    board = pcbnew.LoadBoard(path)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())

    def X(v):
        return (pcbnew.ToMM(v) - x0) * SCALE

    def Y(v):
        return (pcbnew.ToMM(v) - y0) * SCALE

    def poly_path(ps):
        d = []
        for oi in range(ps.OutlineCount()):
            for chain in [ps.Outline(oi)] + [ps.Hole(oi, h) for h in range(ps.HoleCount(oi))]:
                pts = [chain.CPoint(i) for i in range(chain.PointCount())]
                if pts:
                    d.append("M" + " L".join(f"{X(p.x):.1f},{Y(p.y):.1f}" for p in pts) + " Z")
        return " ".join(d)

    layers = []
    if "B" in which:
        layers.append((pcbnew.B_Cu, "#3060d0"))
    if "F" in which:
        layers.append((pcbnew.F_Cu, "#d03030"))
    w, h = (x1 - x0) * SCALE, (y1 - y0) * SCALE
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.0f}" height="{h:.0f}" '
           f'font-family="monospace"><rect width="100%" height="100%" fill="white"/>']
    for layer, color in layers:
        g = [f'<g opacity="0.55">']
        for z in board.Zones():
            if z.IsOnLayer(layer):
                c = "#20a040" if z.GetNetname() == hl else color
                g.append(f'<path d="{poly_path(z.GetFilledPolysList(layer))}" fill="{c}" fill-rule="evenodd" opacity="0.6"/>')
        for t in board.GetTracks():
            if t.GetClass() == "PCB_VIA" or t.GetLayer() != layer:
                continue
            c = "#20a040" if t.GetNetname() == hl else color
            g.append(f'<line x1="{X(t.GetStart().x):.1f}" y1="{Y(t.GetStart().y):.1f}" x2="{X(t.GetEnd().x):.1f}" '
                     f'y2="{Y(t.GetEnd().y):.1f}" stroke="{c}" stroke-width="{pcbnew.ToMM(t.GetWidth()) * SCALE:.1f}" '
                     f'stroke-linecap="round"/>')
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                if not pad.IsOnLayer(layer):
                    continue
                ps = pcbnew.SHAPE_POLY_SET()
                pad.TransformShapeToPolygon(ps, layer, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE)
                c = "#20a040" if pad.GetNetname() == hl else color
                g.append(f'<path d="{poly_path(ps)}" fill="{c}"/>')
        g.append("</g>")
        svg += g
    for t in board.GetTracks():
        if t.GetClass() == "PCB_VIA":
            p, r = t.GetPosition(), pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2 * SCALE
            c = "#20a040" if t.GetNetname() == hl else "#806000"
            svg.append(f'<circle cx="{X(p.x):.1f}" cy="{Y(p.y):.1f}" r="{r:.1f}" fill="{c}" stroke="black" stroke-width="1"/>')
            svg.append(f'<circle cx="{X(p.x):.1f}" cy="{Y(p.y):.1f}" r="{pcbnew.ToMM(t.GetDrillValue()) / 2 * SCALE:.1f}" fill="white"/>')
            svg.append(f'<text x="{X(p.x) + r:.1f}" y="{Y(p.y) - r:.1f}" font-size="9" fill="#604000">{escape(t.GetNetname())}</text>')
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            p = pad.GetPosition()
            if x0 <= pcbnew.ToMM(p.x) <= x1 and y0 <= pcbnew.ToMM(p.y) <= y1:
                svg.append(f'<text x="{X(p.x):.1f}" y="{Y(p.y):.1f}" font-size="10" text-anchor="middle" '
                           f'fill="black">{escape(fp.GetReference())}.{escape(pad.GetNumber())} {escape(pad.GetNetname())}</text>')
    for gx in range(int(x0), int(x1) + 1):
        svg.append(f'<line x1="{(gx - x0) * SCALE}" y1="0" x2="{(gx - x0) * SCALE}" y2="{h}" stroke="#999" stroke-width="0.5"/>')
        svg.append(f'<text x="{(gx - x0) * SCALE + 2}" y="10" font-size="9" fill="#555">{gx}</text>')
    for gy in range(int(y0), int(y1) + 1):
        svg.append(f'<line x1="0" y1="{(gy - y0) * SCALE}" x2="{w}" y2="{(gy - y0) * SCALE}" stroke="#999" stroke-width="0.5"/>')
        svg.append(f'<text x="2" y="{(gy - y0) * SCALE - 2}" font-size="9" fill="#555">{gy}</text>')
    svg.append("</svg>")
    with open(out, "w") as f:
        f.write("\n".join(svg))


if __name__ == "__main__":
    main()
