"""Build the body of the Wheel-Sesame variant around the stock Internal-Frame.

  bash hardware/cad/tools/run.sh hardware/cad/tools/wheel_body.py [--check]

- Wheel-Top-Cover: the stock top cover, stretched by STRETCH mm above the frame screws.
- Wheel-Deck: electronics deck inside the cover, held by four M2 screws from outside.
- Wheel-Bottom-Cover: the stock bottom cover with a sleeve for a 2S LiPo under it.
- Wheel-Battery-Door: closes the rear end of the sleeve.

Frame and hip joints are the stock parts, the feet come from wheel_foot.py. Writes the STLs
and Wheel-Sesame.step (whole robot); --check only runs the checks. Units are mm. Axes as in
the Sesame STEP model: -X is the front, Y is up, Z 2.38 is the mid-plane.
"""

import itertools
import math
import sys

import trimesh
from build123d import (Align, Box, Compound, Plane, Pos, Rot, Vector, export_step,
                       export_stl, import_step)

import wheel_foot as wf
from wheel_foot import ROOT, STEP, along_x, along_y, overlap, span

OUT = ROOT / "hardware/printing/stl/wheel-body"
MID = 2.38
PILOT, CLEAR = 1.75, 2.3  # M2 self-tapping

# --- top cover ---
STRETCH = 28.0
CUT = 25.9  # above the corner screw posts, below the display posts
CX0, CX1, CZ0, CZ1 = -13.6, 65.63, -16.31, 21.08  # stock outline there
SIDE, FRONT, REAR = 2.0, 2.0, 1.2  # wall; the stock rear wall is 1.2 at the USB port
NOTCH = (17.9, 33.4, 30.9)  # stock leg-cable notch: X range and top

# --- deck; boards hang below it and sit on top of it ---
DECK_Y, DECK_T = 46.0, 2.4
DX0, DX1, DZ0, DZ1 = -11.0, 63.6, MID - 16.2, MID + 16.2
TAB_X, TAB_Y = (0.5, 25.5), 43.0
POST_X, POST_DZ = (-3.4, 55.5), 13.4  # the deck has to pass the cover's corner screw posts
S2_Z, S2_HOLE_X, S2_HOLE_DZ = 3.0, 33.8, 10.2  # as the stock S2 Mini mount
S2_STANDOFF = 3.0

# --- battery sleeve; the pocket takes a pack up to 73 x 36 x 18.5 ---
PACK = (73.0, 18.5, 36.0)
POCKET_W, POCKET_H = 36.6, 19.0
WALL, FLOOR = 2.0, 2.0
SX0, SX1 = -13.6, 65.63
SY1 = -1.0  # underside of the stock bottom cover
SY0 = SY1 - POCKET_H - FLOOR
FRAME_SCREWS = ((-3.4, 2.4), (56.7, 2.4))
DOOR_T, DOOR_Y, DOOR_DZ = 2.4, SY0 + 10.0, POCKET_W / 2 + WALL + 2.0


def stock_body():
    kids = import_step(STEP).children
    pick = lambda k: Compound([s for n in kids if n.label.startswith(k) for s in n.solids()])
    return kids, {k: pick(v) for k, v in (
        ("cover", "COMPOUND"), ("frame", "Internal-Frame"), ("bottom", "Bottom-Cover"),
        ("switch", "KCD1"), ("oled", "OLED-128"), ("s2", "S2 Mini"))}


def along_z(d, z0, z1, x, y):
    return Pos(0, 0, z0) * Pos(x, y, 0) * Rot(0, -90, 0) * along_x(d, 0, z1 - z0, 0)


def build_cover(stock):
    # two stock faces under the right ear touch along one edge, which leaves the mesh open
    a, b = Vector(3.55, 58.62, 14.87), Vector(4.05, 58.38, 9.13)
    seam = Plane(origin=a - (b - a).normalized() * 0.3, z_dir=b - a).location
    stock = stock + seam * Box(0.6, 0.6, (b - a).length + 0.6,
                               align=(Align.CENTER, Align.CENTER, Align.MIN))
    low = stock & span(-20, 70, 20, CUT, -20, 25)
    top = Pos(0, STRETCH, 0) * (stock & span(-20, 70, CUT, 65, -20, 25))
    y1 = CUT + STRETCH
    ring = span(CX0, CX1, CUT, y1, CZ0, CZ1)
    ring -= span(CX0 + FRONT, CX1 - REAR, CUT - 1, y1 + 1, CZ0 + SIDE, CZ1 - SIDE)
    body = low + ring + top
    # the notches and the USB port moved up with the top part: close them there
    for z0, z1 in ((CZ0, CZ0 + SIDE), (CZ1 - SIDE, CZ1)):
        body += span(NOTCH[0] - 1, NOTCH[1] + 1, y1 - 0.5, NOTCH[2] + STRETCH + 0.5, z0, z1)
    body += span(CX1 - REAR, CX1, y1 - 0.5, 28.5 + STRETCH, -6, 11)
    # and cut them at the stock height
    body -= span(NOTCH[0], NOTCH[1], CUT - 0.5, NOTCH[2], CZ0 - 1, CZ1 + 1)
    body -= span(CX1 - REAR - 1, CX1 + 1, CUT - 0.5, 28.0, -2.8, 8.5)
    # USB port of the second S2 Mini
    y = DECK_Y - S2_STANDOFF - 1.6
    body -= span(CX1 - REAR - 1, CX1 + 1, y - 4.6, y + 0.8, S2_Z - 5.7, S2_Z + 5.7)
    for x in TAB_X:
        body -= along_z(CLEAR, CZ0 - 1, CZ1 + 1, x, TAB_Y)
    for i in range(6):  # vents beside the motor drivers
        x = -3 + 5 * i
        body -= span(x, x + 2, DECK_Y + DECK_T + 1, DECK_Y + DECK_T + 7, CZ0 - 1, CZ1 + 1)
    return body


def build_deck():
    deck = span(DX0, DX1, DECK_Y, DECK_Y + DECK_T, DZ0, DZ1)
    y0 = DECK_Y - 6.0
    for z0, z1, o in ((DZ0, DZ0 + 6, DZ0), (DZ1 - 6, DZ1, DZ1)):
        for x in TAB_X:
            deck += span(x - 3.5, x + 3.5, y0, DECK_Y, z0, z1)
            deck -= along_z(PILOT, z0 - 0.1, z1 + 0.1, x, TAB_Y)
        rib = (o, o + 1.8) if o == DZ0 else (o - 1.8, o)
        deck += span(TAB_X[1], POST_X[1], DECK_Y - 4.0, DECK_Y, *rib)
    for s in (-1, 1):
        z = S2_Z + s * S2_HOLE_DZ
        deck += along_y(5.0, DECK_Y - S2_STANDOFF, DECK_Y, S2_HOLE_X, z)
        deck -= along_y(PILOT, DECK_Y - S2_STANDOFF - 1, DECK_Y + 1.4, S2_HOLE_X, z)
        # rests at the USB end, held by a zip tie through the slots
        deck += span(57, 60, DECK_Y - S2_STANDOFF, DECK_Y, z - 1.5, z + 1.5)
    for z0, z1 in ((DZ0 - 1, MID - POST_DZ), (MID + POST_DZ, DZ1 + 1)):
        deck -= span(DX0 - 1, POST_X[0], DECK_Y - 1, 50, z0, z1)
        deck -= span(POST_X[1], DX1 + 1, DECK_Y - 1, 50, z0, z1)
    # cable openings: front, middle and rear edge
    deck -= span(DX0 - 1, -7, DECK_Y - 1, 50, MID - 7, MID + 7)
    deck -= span(25.6, 29.4, DECK_Y - 1, 50, MID - 9, MID + 9)
    # zip-tie slots, module sizes differ too much for fixed posts
    for x in (-3, 5, 13, 21, 38, 46, 54):
        for z in (-10.5, -3.5, 3.5, 10.5):
            deck -= span(x - 0.9, x + 0.9, DECK_Y - 1, 50, MID + z - 2, MID + z + 2)
    return deck


def build_bottom(stock):
    zo = POCKET_W / 2 + WALL
    body = stock + span(SX0, SX1, SY0, 0.6, MID - zo, MID + zo)
    body -= span(SX0 + 2, SX1 + 1, SY0 + FLOOR, SY1, MID - POCKET_W / 2, MID + POCKET_W / 2)
    # front end wall: a window, so the pack can be pushed out
    body -= span(SX0 - 1, SX0 + 3, SY0 + 6, SY1 - 4, MID - 13, MID + 13)
    for x, z in FRAME_SCREWS:  # stock screws, driven through the empty sleeve
        body -= along_y(5.84, SY1 - 0.1, 1.0, x, z)
        body -= along_y(7.0, SY0 - 1, SY0 + FLOOR + 1, x, z)
    # battery lead: sleeve to the old battery bay, where the UBEC goes
    body -= span(44, 62, SY1 - 0.1, 5.0, 12.0, 17.0)
    for s in (-1, 1):
        z = MID + s * DOOR_DZ
        body += span(SX1 - 10, SX1, DOOR_Y - 3.2, DOOR_Y + 3.2, *sorted((z - s * 2.6, z + s * 3.0)))
        body -= along_x(PILOT, SX1 - 8, SX1 + 1, DOOR_Y, z)
    for i in range(5):  # floor vents, also save weight
        x = 6 + 9 * i
        body -= span(x, x + 4, SY0 - 1, SY0 + FLOOR + 1, MID - 11, MID + 11)
    return body


def build_door():
    x0, x1 = SX1, SX1 + DOOR_T
    zo = POCKET_W / 2 + WALL
    door = span(x0, x1, SY0, SY1, MID - zo, MID + zo)
    for s in (-1, 1):
        z = MID + s * DOOR_DZ
        door += span(x0, x1, DOOR_Y - 3.2, DOOR_Y + 3.2, *sorted((MID + s * 15, z + s * 3.0)))
        door -= along_x(CLEAR, x0 - 1, x1 + 1, DOOR_Y, z)
    # leads of the pack and of the robot, open at the top so the plug stays on
    return door - span(x0 - 1, x1 + 1, SY1 - 9, SY1 + 1, MID + 3, MID + 15)


def components(stock):
    """Envelopes of what goes inside, sizes from product listings (largest found)."""
    top = DECK_Y + DECK_T
    s2_y = DECK_Y - S2_STANDOFF - 1.6
    s2 = span(29.9, 63.4, s2_y, s2_y + 1.6, S2_Z - 12.7, S2_Z + 12.7)
    s2 += span(56.9, 64.2, s2_y - 3.3, s2_y, S2_Z - 4.6, S2_Z + 4.6)
    return {
        "lipo-2S": span(-11.5, -11.5 + PACK[0], SY0 + FLOOR + 0.1, SY0 + FLOOR + 0.1 + PACK[1],
                        MID - PACK[2] / 2, MID + PACK[2] / 2),
        "ubec-5V": span(1.0, 48.0, 4.5, 13.5, -10.0, 14.6),
        "s2-mini-2": s2,
        # the front one has to pass a screw post of the cover, so 18 mm wide at most
        "drv8833-1": span(-7.0, 11.5, top, top + 6, MID - 5, MID + 13),
        "drv8833-2": span(12.0, 30.5, top, top + 6, MID - 5, MID + 16),
        "cap-1": along_x(10, -3, 17.5, top + 5.1, MID - 10.7),
        "cap-2": along_x(10, 18, 38.5, top + 5.1, MID - 10.7),
        "icm42688": span(31, 42.5, top, top + 4, MID - 5, MID + 15),
        "ina226": span(43, 63, top, top + 5, MID - 13.5, MID + 13.5),
        "servo-plugs": span(-8, 27, 22.0, 42.0, MID - 9.8, MID + 9.8),
    }


def leg_parts(kids, foot, cap):
    """The four wheel feet with motor and wheel in STAND, in robot axes."""
    c = math.sqrt(0.5)
    motor, wheel = wf.envelopes()
    out = []
    for name, (x, z, sx, sz) in {"R3": (-29.8, -43.9, -1, -1), "R4": (80.9, -44.1, 1, -1),
                                 "L3": (-29.7, 48.7, -1, 1), "L4": (80.9, 48.9, 1, 1)}.items():
        o = (sx * c, 0, sz * c)
        loc = Plane(origin=(x, 15.2, z), x_dir=o, z_dir=(-o[2], 0, o[0])).location
        for part, label in ((foot, "Wheel-Foot"), (cap, "Cap"), (motor, "N20"), (wheel, "Wheel")):
            q = Compound((loc * part).solids())
            q.label = f"{label}-{name}"
            out.append(q)
    return out


def check(P, stock, comp, feet):
    ok = True

    def report(name, value, good):
        nonlocal ok
        ok &= bool(good)
        print(f"{'ok  ' if good else 'FAIL'} {name}: {value}", flush=True)

    for n, p in P.items():
        solids = len(p.solids())
        report(f"{n} valid", f"{p.volume / 1000:.1f} cm3, {solids} solid(s)",
               p.is_valid and solids == 1)
    moved = {k: Pos(0, STRETCH, 0) * stock[k] for k in ("switch", "oled")}
    cover, deck, bottom, door = P.values()
    base = {k: overlap(stock["cover"], stock[k]) for k in ("switch", "oled")}
    for k in moved:  # the stock model has small press-fit overlaps of its own
        v = overlap(cover, moved[k]) - base[k]
        report(f"cover/{k} overlap added to stock", f"{v:.2f} mm3", v < 1)
    pairs = [("cover", cover, "frame", stock["frame"]), ("cover", cover, "deck", deck),
             ("cover", cover, "s2-mini-1", stock["s2"]), ("deck", deck, "s2-mini-1", stock["s2"]),
             ("deck", deck, "switch", moved["switch"]), ("deck", deck, "oled", moved["oled"]),
             ("bottom", bottom, "door", door)]
    for an, a, bn, b in pairs:
        v = overlap(a, b)
        report(f"{an}/{bn} overlap", f"{v:.2f} mm3", v < 0.5)
    v = overlap(bottom, stock["frame"]) - overlap(stock["bottom"], stock["frame"])
    report("bottom/frame overlap added to stock", f"{v:.2f} mm3", v < 0.5)
    hard = {"cover": cover, "deck": deck, "bottom": bottom, "door": door, "frame": stock["frame"],
            **moved, "s2-mini-1": stock["s2"]}
    for n, c in comp.items():
        hits = {k: round(overlap(c, h), 1) for k, h in hard.items()}
        hits.update({m: round(overlap(c, d), 1) for m, d in comp.items() if m != n})
        hits = {k: v for k, v in hits.items() if v > 0.5}
        report(f"{n} fits", hits or "clear", not hits)
    loaded = [deck] + [comp[k] for k in ("s2-mini-2", "drv8833-1", "drv8833-2", "cap-1", "cap-2",
                                         "icm42688", "ina226")]
    v = max(overlap(Pos(0, -d, 0) * p, cover) for p in loaded for d in (3, 8, 14, 19, 22, 25))
    report("loaded deck goes in from below, overlap", f"{v:.2f} mm3", v < 0.5)
    v = max(overlap(Pos(d, 0, 0) * comp["lipo-2S"], bottom) for d in (10, 40, 70))
    report("battery slides out to the rear, overlap", f"{v:.2f} mm3", v < 0.5)
    floor = 15.2 + wf.GROUND
    report("belly above the floor", f"{SY0 - floor:.1f} mm", SY0 - floor > 12)

    # knee and hip sweep of the wheel feet against the body's boxes, rear right leg; the
    # front legs mirror it, except that the door is only at the rear
    boxes = []
    for p in (cover, bottom, door, stock["frame"]):
        b = p.bounding_box()
        boxes.append((tuple(b.min), tuple(b.max)))
    pts = []
    for p in feet:
        b = p.bounding_box()
        pts += itertools.product(*[[lo + (hi - lo) * i / 5 for i in range(6)] for lo, hi in (
            (b.min.X, b.max.X), (b.min.Y, b.max.Y), (b.min.Z, b.max.Z))])

    def gap(knee, yaw):
        ck, sk = math.cos(math.radians(knee)), math.sin(math.radians(knee))
        ch, sh = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        least = 1e9
        for px, py, pz in pts:
            x, y, z = px * ck - py * sk + 36.8, px * sk + py * ck + 15.2, pz + 7.07
            w = (49.9 + x * ch + z * sh, y, -23.0 - x * sh + z * ch)
            for lo, hi in boxes:
                least = min(least, math.dist(w, [min(max(w[i], lo[i]), hi[i]) for i in range(3)]))
        return least

    for yaw in range(0, 91, 15):
        g = {k: gap(k, yaw) for k in range(0, 181, 15)}
        top = next((k - 15 for k in g if g[k] < 2), 180)
        report(f"knee free of the body, hip {yaw}",
               f"0-{top}, {min(v for k, v in g.items() if k <= 90):.1f} mm at 0-90", top >= 90)
    return ok


def write_stl(shape, name):
    path = OUT / f"{name}.stl"
    shape = Pos(0, 0, -shape.bounding_box().min.Z) * shape
    export_stl(shape, path, tolerance=0.03, angular_tolerance=0.15)
    mesh = trimesh.load(path)
    size = " x ".join(f"{v:.1f}" for v in mesh.extents)
    print(f"{'ok  ' if mesh.is_watertight else 'FAIL'} {path.name}: {size} mm, watertight "
          f"{mesh.is_watertight}")
    return mesh.is_watertight


def build():
    kids, stock = stock_body()
    P = {"Wheel-Top-Cover": build_cover(stock["cover"]), "Wheel-Deck": build_deck(),
         "Wheel-Bottom-Cover": build_bottom(stock["bottom"]), "Wheel-Battery-Door": build_door()}
    return kids, stock, P, components(stock)


def main():
    kids, stock, P, comp = build()
    foot, cap = wf.build_foot(wf.stock()[0]), wf.build_cap()
    motor, wheel = wf.envelopes()
    low = foot & span(-30, 60, -80, wf.SPLIT, -30, 30)
    ok = check(P, stock, comp, [low, cap, motor, wheel])
    if "--check" not in sys.argv:
        OUT.mkdir(parents=True, exist_ok=True)
        # print orientation: cover upright, deck top face down, sleeve standing on its rear end
        ok &= write_stl(Rot(90, 0, 0) * P["Wheel-Top-Cover"], "Wheel-Top-Cover")
        ok &= write_stl(Rot(-90, 0, 0) * P["Wheel-Deck"], "Wheel-Deck")
        ok &= write_stl(Rot(0, 90, 0) * P["Wheel-Bottom-Cover"], "Wheel-Bottom-Cover")
        ok &= write_stl(Rot(0, 90, 0) * P["Wheel-Battery-Door"], "Wheel-Battery-Door")
        parts = []
        for shape, label in [*((p, n) for n, p in P.items()), (stock["frame"], "Internal-Frame"),
                             *((c, n) for n, c in comp.items())]:
            c = Compound(shape.solids())
            c.label = label
            parts.append(c)
        for n in kids:
            if n.label.startswith(("femur-joint", "femurjoint")):
                c = Compound(n.solids())
                c.label = "Hip-Joint-" + n.label[-2:]
                parts.append(c)
        parts += leg_parts(kids, foot, cap)
        export_step(Compound(label="Wheel-Sesame", children=parts),
                    ROOT / "hardware/cad/Wheel-Sesame.step")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
