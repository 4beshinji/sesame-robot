"""Build the "Orb" top cover: a cat-eared ball with a round 1.28" GC9A01 display.

Everything below Y 28.1 is cut unchanged from the stock top cover in the Sesame STEP
model, so the frame screws, the servo-wire notches and the USB-C cut-out stay the same.
Frame, joints, servos and board are not touched.

  bash hardware/cad/tools/run.sh hardware/cad/tools/orb_cover.py

Writes Top-Cover-Orb-*.stl to hardware/printing/stl/top-covers and Top-Cover-Orb.step to
hardware/cad. Model axes as in the STEP file: -X is the front, Y is up. Units are mm.
"""

import math
from pathlib import Path

import trimesh
from build123d import (Align, Box, Compound, Cone, Cylinder, Location, Plane, Polyline, Pos,
                       Sphere, Vector, export_step, export_stl, extrude, import_step, make_face)

ROOT = Path(__file__).resolve().parents[3]
STEP = ROOT / "hardware/cad/Sesame-ESP32-v122.step"
OUT = ROOT / "hardware/printing/stl/top-covers"

# --- ball ---
C = Vector(27, 62, 2.38)  # centre; Z 2.38 is the robot's mid-plane
R = 38.0
WALL = 2.0
FLANGE_Y0, SPLIT_Y = 41.0, 44.0  # base flange; femur screw heads reach Y 39.4
JOIN_R, JOIN_AZ = 28.5, 55  # M2 screws from the base flange up into the ball
OPEN_R = 29.5  # opening between neck and ball; servo plugs reach up into it

# --- round display, distances along its axis measured from the ball centre ---
TILT = 15  # degrees up
GLASS_W = 25.0  # front of the glass
VIEW_R = 16.7  # active area is 32.4 dia, glass about 35.6 dia
MODULE_R = 19.4  # module board, up to 38.5 dia
TAB_HALF_W, TAB_LEN = 13.0, 27.0  # header tab, measured from the screen centre
MODULE_DEPTH = 6.0  # glass to retainer; fill what is left with foam
COLLAR_R, COLLAR_W = 26.0, 35.0
HOLD_R, HOLD_AZ = 23.6, (40, 140, 215, 325)

# --- details ---
SWITCH_EL = 15  # KCD1 rocker on the back, same 19.2 x 13 cut-out as stock
SWITCH_CUT = (19.2, 13.0)
HIP_AZ, HIP_EL, HIP_R0, HIP_R1 = 62, -12, 7.5, 10.0
HIP_FLOOR = 35.5  # flat groove floor, 1.2 mm deep at the outer edge
FIT = 0.12  # clearance per side on the glued-in hip rings
EAR_LEAN = 33
PILOT, CLEAR = 1.75, 2.3  # M2 self-tapping screws, pilot as on the stock parts

BASE = (Align.CENTER, Align.CENTER, Align.MIN)


def direction(az, el):
    """Unit vector; az 0 is the front (-X), 90 is +Z."""
    a, e = math.radians(az), math.radians(el)
    return Vector(-math.cos(e) * math.cos(a), math.sin(e), math.cos(e) * math.sin(a))


def frame(d):
    """Location at the ball centre with local Z along d and local Y as upward as possible."""
    x = Vector(0, 1, 0).cross(d)
    return Plane(origin=C, x_dir=x, z_dir=d).location


def cyl(r, w0, w1):
    return Pos(0, 0, w0) * Cylinder(r, w1 - w0, align=BASE)


def upright(r, y0, y1, x=C.X, z=C.Z):
    return Plane(origin=(x, y0, z), x_dir=(1, 0, 0), z_dir=(0, 1, 0)).location * \
        Cylinder(r, y1 - y0, align=BASE)


def span(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def neck_solid(o, top):
    """Side profile of the neck, inset by o, from Y 28.1 to top."""
    fx, bx = -13.6, 65.63
    f = lambda y: fx + max(0, y - 30) * 9.1 / 11 + (o * 1.30 if y > 30 else o)
    b = lambda y: bx - max(0, y - 36.4) - (o * 1.41 if y > 36.4 else o)
    kf = 30 - o * 0.36
    kb = 36.4 - o * 0.41
    f0, b0 = fx + o, bx - o
    prof = [(f0, 28.1), (f0, kf), (f(top), top), (b(top), top), (b0, kb), (b0, 28.1)]
    face = make_face(Polyline(*[(x, y, 0) for x, y in prof], close=True))
    z0, z1 = -16.31 + o, 21.08 - o
    s = Pos(0, 0, z0) * extrude(face, z1 - z0, dir=(0, 0, 1))
    # corner chamfers of the stock cover
    plan = [(fx + o, z0 + 3.3), (fx + o + 3.3, z0), (bx - o - 1.3, z0), (bx - o, z0 + 1.3),
            (bx - o, z1 - 1.3), (bx - o - 1.3, z1), (fx + o + 3.3, z1), (fx + o, z1 - 3.3)]
    pf = make_face(Polyline(*[(x, 20, z) for x, z in plan], close=True))
    return s & extrude(pf, 40, dir=(0, 1, 0))


def join_points():
    for a in (JOIN_AZ, 180 - JOIN_AZ, -JOIN_AZ, JOIN_AZ - 180):
        yield (C.X + JOIN_R * math.cos(math.radians(a)), C.Z + JOIN_R * math.sin(math.radians(a)))


def tab_envelope():
    return frame(direction(0, TILT)) * Pos(0, -TAB_LEN / 2, GLASS_W - MODULE_DEPTH / 2) \
        * Box(2 * TAB_HALF_W - 3, TAB_LEN, MODULE_DEPTH)


def build_base(stock):
    keep = stock & span(-20, 70, 20, 28.1, -20, 25)
    neck = neck_solid(0, FLANGE_Y0) - neck_solid(WALL, FLANGE_Y0 - WALL)
    neck -= span(17.9, 33.4, 28, 30.9, -20, 25)  # upper part of the servo-wire notches
    flange = Pos(*C) * Sphere(R) & span(-20, 80, FLANGE_Y0, SPLIT_Y, -50, 50)
    opening = upright(OPEN_R, FLANGE_Y0 - 3, SPLIT_Y + 1) & \
        span(-1.5, 58.5, 30, 50, -16.31 + WALL, 21.08 - WALL)
    body = keep + neck + flange - opening - tab_envelope()
    body -= span(-0.3, 24.5, 28, 41.6, 6, 16.4)  # servo plugs on S0-S7 of the Distro V3.2 board
    for x, z in join_points():
        body -= upright(CLEAR / 2, 40, 45, x, z) + upright(2.3, 40, FLANGE_Y0 + 1.4, x, z)
    return body


def hip_zone(grow=0.0):
    w0 = 20 if grow else HIP_FLOOR
    ann = cyl(HIP_R1 + grow, w0, 45) - cyl(HIP_R0 - grow, w0, 45)
    return [frame(direction(a, HIP_EL)) * ann
            for a in (HIP_AZ, 180 - HIP_AZ, -HIP_AZ, HIP_AZ - 180)]


def ear_bands():
    k = (10.5 - 1.2) / 28  # cone slope
    out = []
    for w0, w1 in ((43.5, 50.0), (52.0, 54.0)):
        r = lambda w: 10.5 - (w - 34) * k
        band = Pos(0, 0, w0) * (Cone(r(w0) + .01, r(w1) + .01, w1 - w0, align=BASE)
                                - Cone(r(w0) - .5, r(w1) - .5, w1 - w0, align=BASE))
        out.append(band)
    return out


def ear_locations():
    for s in (1, -1):
        a = math.radians(EAR_LEAN)
        yield frame(Vector(0, math.cos(a), s * math.sin(a)))


def build_ball():
    disp, sw = frame(direction(0, TILT)), frame(direction(180, SWITCH_EL))
    outer = Pos(*C) * Sphere(R)
    inner = Pos(*C) * Sphere(R - WALL)
    for loc in ear_locations():
        outer += loc * Pos(0, 0, 34) * Cone(10.5, 1.2, 28, align=BASE)
    outer += disp * cyl(COLLAR_R, 20, COLLAR_W)
    outer -= disp * cyl(COLLAR_R, COLLAR_W, 60)  # ball cap in front of the collar
    outer -= sw * cyl(30, 35.4, 60)  # flat for the switch
    # room for the display behind its seat; the wall in front of it stays solid
    cavity = inner - disp * cyl(60, GLASS_W, 60) - sw * cyl(16, 33.2, 60)
    for hip in hip_zone(1.6):  # keep the wall under the hip grooves
        cavity -= hip - Pos(*C) * Sphere(R - WALL - 1.0)
    ball = outer - cavity
    # sight cone and short fins
    seat = GLASS_W + 1.6
    ball -= disp * (cyl(VIEW_R, GLASS_W - 1, seat + .01)
                    + Pos(0, 0, seat) * Cone(VIEW_R, 23.0, COLLAR_W - seat + .01, align=BASE))
    fin = Pos(19.6, 0, seat + 2) * Box(5.2, 1.8, 5.5)
    ring = cyl(24, seat - .8, COLLAR_W) - cyl(VIEW_R + .3, 20, 40)
    for a in (90, 162, 234, 306, 18):
        ball += disp * (Location((0, 0, 0), (0, 0, a)) * fin & ring)
    # locating ring, open at the header tab, and four posts for the retainer
    tab = Pos(0, -20, GLASS_W - 5) * Box(2 * TAB_HALF_W, 40, 10)
    hold = cyl(MODULE_R + 1.4, GLASS_W - 3, GLASS_W + .5) - cyl(MODULE_R, 0, 40) - tab
    for a in HOLD_AZ:
        x, y = HOLD_R * math.cos(math.radians(a)), HOLD_R * math.sin(math.radians(a))
        hold += Pos(x, y) * cyl(2.7, GLASS_W - MODULE_DEPTH, GLASS_W + .5)
    for a in HOLD_AZ:
        x, y = HOLD_R * math.cos(math.radians(a)), HOLD_R * math.sin(math.radians(a))
        hold -= Pos(x, y) * cyl(PILOT / 2, 0, GLASS_W - .2)
    ball += disp * hold
    ball -= tab_envelope()  # thins the wall where the header tab comes close to it
    ball -= sw * Pos(0, 0, 40) * Box(*SWITCH_CUT, 30)
    for hip in hip_zone():
        ball -= hip
    for loc in ear_locations():
        for band in ear_bands():
            ball -= loc * band
    for x, z in join_points():
        ball += upright(3.0, SPLIT_Y, SPLIT_Y + 7, x, z) & Pos(*C) * Sphere(R - .5)
        ball -= upright(PILOT / 2, SPLIT_Y - 1, SPLIT_Y + 5.5, x, z)
    return ball & span(-60, 120, SPLIT_Y, 160, -80, 80)


def build_retainer():
    w1 = GLASS_W - MODULE_DEPTH
    r = cyl(HOLD_R + 3, w1 - 2, w1) - cyl(14, 0, 40)
    r -= Pos(0, -20, w1) * Box(2 * TAB_HALF_W, 40, 10)
    for a in HOLD_AZ:
        r -= Pos(HOLD_R * math.cos(math.radians(a)), HOLD_R * math.sin(math.radians(a))) * \
            cyl(CLEAR / 2, 0, 40)
    return frame(direction(0, TILT)) * r & span(-60, 120, SPLIT_Y + 1, 160, -80, 80)


def build_hip_ring(az):
    ring = cyl(HIP_R1 - FIT, HIP_FLOOR, 45) - cyl(HIP_R0 + FIT, HIP_FLOOR, 45)
    return frame(direction(az, HIP_EL)) * ring & Pos(*C) * Sphere(R)


def parts():
    asm = import_step(STEP)
    cover = next(c for c in asm.children if c.label == "COMPOUND")
    stock = max(cover.solids(), key=lambda s: s.volume)
    ball = build_ball()
    p = {"Base": build_base(stock), "Ball": ball, "Display-Retainer": build_retainer(),
         "Hip-Ring-x4": build_hip_ring(HIP_AZ)}
    rings = [build_hip_ring(a) for a in (HIP_AZ, 180 - HIP_AZ, -HIP_AZ, HIP_AZ - 180)]
    bands = [loc * b for loc in ear_locations() for b in ear_bands()]
    return p, rings, bands


def write_stl(shape, name):
    path = OUT / f"Top-Cover-Orb-{name}.stl"
    export_stl(shape, path, tolerance=0.03, angular_tolerance=0.15)
    m = trimesh.load(path)  # the sphere seam leaves zero-area triangles
    m.update_faces(m.nondegenerate_faces())
    m.update_faces(m.unique_faces())
    m.remove_unreferenced_vertices()
    if not m.is_watertight:
        raise SystemExit(f"{path.name} is not watertight")
    m.export(path)


def main():
    p, rings, bands = parts()
    for name, s in p.items():
        n = len(s.solids())
        bb = s.bounding_box()
        print(f"{name}: {n} solid(s), valid {s.is_valid}, {s.volume / 1000:.1f} cm3, "
              f"X {bb.min.X:.1f}..{bb.max.X:.1f} Y {bb.min.Y:.1f}..{bb.max.Y:.1f} "
              f"Z {bb.min.Z:.1f}..{bb.max.Z:.1f}")
        if n != 1 or not s.is_valid:
            raise SystemExit(f"{name} is not one valid solid")
    # printing orientation: base upside down on its flange, the others flat, Z up
    up = {"Base": Plane(origin=(C.X, SPLIT_Y, C.Z), x_dir=(1, 0, 0), z_dir=(0, -1, 0)),
          "Ball": Plane(origin=(C.X, SPLIT_Y, C.Z), x_dir=(1, 0, 0), z_dir=(0, 1, 0)),
          "Display-Retainer": Plane(frame(direction(0, TILT)) * Pos(0, 0, GLASS_W - MODULE_DEPTH - 2)),
          "Hip-Ring-x4": Plane(frame(direction(HIP_AZ, HIP_EL)))}
    for name, s in p.items():
        q = up[name].location.inverse() * s
        q = Pos(0, 0, -q.bounding_box().min.Z) * q
        write_stl(q, name)
    both = Compound(up["Ball"].location.inverse() * b for b in bands)
    write_stl(both, "Ear-Bands")
    asm = []
    for name, s in [("Base", p["Base"]), ("Ball", p["Ball"]), ("Display-Retainer", p["Display-Retainer"])] \
            + [("Hip-Ring", r) for r in rings] + [("Ear-Band", b) for b in bands]:
        c = Compound(s.solids()); c.label = name; asm.append(c)
    export_step(Compound(label="Top-Cover-Orb", children=asm), ROOT / "hardware/cad/Top-Cover-Orb.step")


if __name__ == "__main__":
    main()
