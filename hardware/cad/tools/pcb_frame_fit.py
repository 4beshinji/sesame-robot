"""Check where the Distro V3.2 board sits on the Internal-Frame of the Sesame STEP model.

Reads the frame and the top cover from the STEP assembly, lists the frame's screw pilot
holes on its top face, places the board by matching its two mounting holes to the frame
pilot pair with the same spacing, then reports the board's clearance to the cover and
the frame and draws the frame and cover sections with the board outline on them.

  bash hardware/cad/tools/run.sh hardware/cad/tools/pcb_frame_fit.py [OUT.png]

Model axes: Y is up, the frame top is at Y 21.97, the board's KiCad X runs along model X and
KiCad Y along model Z (checked: this way round the board sits inside the cover opening
with its USB-C at the cover's cut-out; the other way it would leave the frame).
"""

import itertools
import math
import re
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from build123d import Box, GeomType, Polyline, Pos, Vector, extrude, import_step, make_face  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
STEP = ROOT / "hardware/cad/Sesame-ESP32-v122.step"
BOARD = ROOT / "hardware/pcb/distro-v3.2-kicad/kicad/sesame-distro-v3.2.kicad_pcb"
PILOT = 1.75  # frame pilot hole for the M2 self-tapping screws
PCB_T = 1.6


def board_data(text):
    """Edge.Cuts lines (as an ordered outline) and NPTH mounting holes of the KiCad board."""
    segs = []
    for blk in re.findall(r"\n\t\(gr_line\n(.*?)\n\t\)", text, re.S):
        if '(layer "Edge.Cuts")' in blk:
            st = re.search(r"\(start ([-\d.]+) ([-\d.]+)\)", blk)
            en = re.search(r"\(end ([-\d.]+) ([-\d.]+)\)", blk)
            segs.append(tuple(map(float, st.groups() + en.groups())))
    pts = [segs[0][:2], segs[0][2:]]
    rest = segs[1:]
    while rest:
        last = pts[-1]
        for i, s in enumerate(rest):
            if math.dist(s[:2], last) < 1e-3:
                pts.append(s[2:]); break
            if math.dist(s[2:], last) < 1e-3:
                pts.append(s[:2]); break
        else:
            raise SystemExit("board outline is not closed")
        rest.pop(i)
    holes = []
    for blk in re.findall(r'\n\t\(footprint "Hole_[^"]*"\n(.*?)\n\t\)', text, re.S):
        at = re.search(r"\(at ([-\d.]+) ([-\d.]+)", blk)
        drill = re.search(r"\(drill ([-\d.]+)", blk)
        holes.append((float(at[1]), float(at[2]), float(drill[1])))
    return pts, holes


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("pcb_frame_fit.png")
    outline, holes = board_data(BOARD.read_text())
    if len(holes) != 2:
        raise SystemExit(f"expected 2 mounting holes, found {holes}")
    asm = import_step(STEP)
    parts = {c.label: c for c in asm.children}
    frame, cover = parts["Internal-Frame"], parts["COMPOUND"]
    top = frame.bounding_box().max.Y

    pilots = []
    for f in frame.faces():
        if f.geom_type == GeomType.CYLINDER and abs(2 * f.radius - PILOT) < 0.01:
            bb = f.bounding_box()
            if abs(bb.max.Y - top) < 0.05:
                c = bb.center()
                pilots.append((round(c.X, 3), round(c.Z, 3)))
    pilots = sorted(set(pilots))
    print("frame pilot holes (x, z) on the top face Y %.2f:" % top)
    for p in pilots:
        print("  ", p)

    (hx0, hy0, d0), (hx1, hy1, _) = sorted(holes, key=lambda h: h[1])
    span = math.dist((hx0, hy0), (hx1, hy1))
    pair = min(itertools.combinations(pilots, 2), key=lambda pq: abs(math.dist(*pq) - span))
    a, b = sorted(pair, key=lambda p: p[1])
    print(f"board holes {span:.3f} mm apart, drill {d0} mm; frame pair {a} {b}, {math.dist(a, b):.3f} mm apart")

    def to_model(x, y):
        return (x - hx0 + a[0], y - hy0 + a[1])

    print(f"other board hole lands {math.dist(to_model(hx1, hy1), b):.3f} mm from its pilot hole")
    fo = [to_model(*p) for p in outline]
    pcb = extrude(make_face(Polyline(*[Vector(x, top, z) for x, z in fo])), amount=PCB_T, dir=(0, 1, 0))
    print("board in model X %.2f..%.2f, Z %.2f..%.2f" % (
        min(p[0] for p in fo), max(p[0] for p in fo), min(p[1] for p in fo), max(p[1] for p in fo)))
    print(f"board edge to cover: {pcb.distance_to(cover):.3f} mm")
    clash = pcb & frame
    print(f"board overlap with frame: {clash.volume if clash else 0:.4f} mm3")

    fig, axs = plt.subplots(1, 2, figsize=(15, 7))
    for ax, (shape, y, title) in zip(axs, [(frame, top - 0.5, "frame"), (cover, top + 1.0, "top cover")]):
        cut = shape & (Pos(26, y, 2.4) * Box(140, 0.05, 140))
        for f in cut.faces():
            if abs(f.normal_at().Y) < 0.9:
                continue
            for w in f.wires():
                pts = [v for e in w.edges() for v in e.positions([i / 8 for i in range(9)])]
                ax.fill([p.X for p in pts], [p.Z for p in pts], color="0.78", ec="k", lw=0.3)
        ax.plot([p[0] for p in fo], [p[1] for p in fo], "r-", lw=1.2, label="Distro V3.2 outline")
        ax.set_title(f"{title} section at Y {y:.2f} (top view, model X right, Z up)")
        ax.set_aspect("equal")
        ax.grid(lw=0.3)
    for x, z in pilots:
        axs[0].plot(x, z, "b.", ms=6)
    for x, y, d in holes:
        axs[0].add_patch(plt.Circle(to_model(x, y), d / 2, fill=False, ec="r"))
    axs[0].legend(loc="lower left")
    fig.savefig(out, dpi=100, bbox_inches="tight")
    print("saved", out)


if __name__ == "__main__":
    main()
