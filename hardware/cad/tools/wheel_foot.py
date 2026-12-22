"""Build the wheeled foot of the Wheel-Sesame variant: an N20 gear motor under the foot servo.

The servo bracket (everything above local Y -21.6) is cut unchanged from the stock foot in
the Sesame STEP model. The part is symmetric along the knee axis, so one STL fits all four
legs. The motor goes in from below, is held by a cap, and points away from the body.

  bash hardware/cad/tools/run.sh hardware/cad/tools/wheel_foot.py [--check]

Writes Wheel-Foot-*.stl and Wheel-Foot.step; --check only runs the checks. Units are mm.
Leg axes: X points away from the body, Y is up, Z is the knee axis; origin on the knee axis.
"""

import itertools
import math
import sys
from pathlib import Path

import trimesh
from build123d import (Align, Axis, Box, Compound, Cylinder, Plane, Polyline, Pos,
                       Rot, export_step, export_stl, extrude, import_step, make_face)

ROOT = Path(__file__).resolve().parents[3]
STEP = ROOT / "hardware/cad/Sesame-ESP32-v122.step"
OUT = ROOT / "hardware/printing/stl/wheel-foot"

# --- motor, from Pololu's drawing of the micro metal gearmotor with 12 CPR encoder
# (https://www.pololu.com/file/0J949/micro-metal-gearmotors-dimensions.pdf); the generic
# GA12-N20 drawing (https://www.handsontec.com/dataspecs/GA12-N20.pdf) has the same gearbox,
# can, shaft, boss and holes. Encoder boards differ: measure yours. ---
MOTOR_W, MOTOR_H = 12.0, 10.0  # gearbox section, W along the knee axis
BODY_L = 24.0  # gearbox 9 + can 15
MOTOR_L = 32.5  # gearbox face to the end of the encoder, maximum
ENC_W, ENC_UP, ENC_DOWN = 18.5, 8.0, 5.1  # encoder board, 18.5 as on Adafruit's generic N20
GRIP_L = 20.0  # length held by the cap: gearbox and can, not the encoder
SHAFT_L, SHAFT_D = 10.0, 3.0
BOSS_D = 4.6  # slot for the 4.0 mm bearing boss on the gearbox face
FACE_PITCH = 9.0  # the two M1.6 holes in the gearbox face
WHEEL_D, WHEEL_W = 32.0, 8.0  # assumed, check your wheel

# --- foot ---
AXLE_Y = -41.0
LIP = 1.5  # plate in front of the gearbox, X 0 to LIP
WHEEL_GAP = 1.8  # lip to wheel, room for the M1.6 screw heads
FIT = 0.15  # per side round the motor
NIP = 0.2  # how far the motor stands proud of the cradle, so the cap clamps it
WALL_TOP = 2.6
CAP_T = 2.0
SCREW_X, SCREW_Z = (5.0, 18.0), 8.7
HALF_W = 11.2
PILOT, CLEAR = 1.75, 2.3  # M2 self-tapping, pilot as on the stock parts
SLAB = 4.77  # half thickness of the stock foot
SPLIT = -21.63  # where the stock foot starts to taper

X1 = LIP + GRIP_L
CRADLE_TOP = AXLE_Y + MOTOR_H / 2 + FIT + WALL_TOP
CRADLE_BOT = AXLE_Y - MOTOR_H / 2 + NIP
GROUND = AXLE_Y - WHEEL_D / 2


def span(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def plate(points, half):
    """XY polygon, extruded to Z -half..half."""
    face = make_face(Polyline(*[(x, y, 0) for x, y in points], close=True))
    return Pos(0, 0, -half) * extrude(face, 2 * half, dir=(0, 0, 1))


def along_x(d, x0, x1, y, z=0.0):
    c = Cylinder(d / 2, x1 - x0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(x0, y, z) * Rot(0, 90, 0) * c


def along_y(d, y0, y1, x, z):
    c = Cylinder(d / 2, y1 - y0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(x, y0, z) * Rot(-90, 0, 0) * c


def stock():
    """Stock R4 foot and R2 femur in leg axes."""
    c = math.sqrt(0.5)
    leg = Plane(origin=(80.9, 15.2, -44.1), x_dir=(c, 0, -c), z_dir=(c, 0, c))
    kids = {n.label: n for n in import_step(STEP).children}
    return [leg.to_local_coords(Compound(kids[k].solids()))
            for k in ("foot-joint-R4", "femurjoint-R2")]


def build_foot(foot):
    top = foot & span(-20, 20, SPLIT, 20, -10, 10)
    # cut the engraved "R4" out with some of the wall, and put a plain wall back
    top -= span(8.9, 20, -20.6, 3.3, -3.6, 3.6)
    top += span(8.9, 9.54, -20.6, 3.3, -3.6, 3.6)
    # the rib stays below Y -25: with the knee at 180 the femur is right above that
    neck = plate([(-2.0, SPLIT + 1), (-2.0, SPLIT), (0, SPLIT - 2.0), (0, CRADLE_TOP - 1),
                  (X1, CRADLE_TOP - 1), (X1, CRADLE_TOP + 1), (11, -25.5), (9.5, -21.6), (6.5, -20.6),
                  (6.5, SPLIT + 1)], SLAB)
    # the neck widens to the cradle at 45 degrees, so the load does not meet a sharp corner
    f = HALF_W - SLAB
    side = make_face(Polyline((0, CRADLE_TOP - 1, -HALF_W), (0, CRADLE_TOP, -HALF_W),
                              (0, CRADLE_TOP + f, -SLAB), (0, CRADLE_TOP + f, SLAB),
                              (0, CRADLE_TOP, HALF_W), (0, CRADLE_TOP - 1, HALF_W), close=True))
    flare = extrude(side, 9.5, dir=(1, 0, 0))
    body = top + neck + flare + span(0, X1, CRADLE_BOT, CRADLE_TOP, -HALF_W, HALF_W)
    w = MOTOR_W / 2 + FIT
    body -= span(LIP, X1 + 1, CRADLE_BOT - 1, AXLE_Y + MOTOR_H / 2 + FIT, -w, w)
    body -= along_x(BOSS_D, -1, LIP + 1, AXLE_Y)
    body -= span(-1, LIP + 1, CRADLE_BOT - 1, AXLE_Y, -BOSS_D / 2, BOSS_D / 2)
    for s in (-1, 1):
        body -= along_x(1.9, -1, LIP + 1, AXLE_Y, s * FACE_PITCH / 2)
        for x in SCREW_X:
            body -= along_y(PILOT, CRADLE_BOT - 1, CRADLE_BOT + 8, x, s * SCREW_Z)
    # zip tie for the motor cable, through the rib
    body -= span(12.5, 16.0, CRADLE_TOP + 1.5, CRADLE_TOP + 3.5, -10, 10)
    return body


def build_cap():
    y1 = CRADLE_BOT - NIP
    cap = span(0, X1, y1 - CAP_T, y1, -HALF_W, HALF_W)
    for s in (-1, 1):
        for x in SCREW_X:
            cap -= along_y(CLEAR, y1 - CAP_T - 1, y1 + 1, x, s * SCREW_Z)
    return cap


def envelopes():
    motor = span(LIP, LIP + BODY_L, AXLE_Y - MOTOR_H / 2, AXLE_Y + MOTOR_H / 2,
                 -MOTOR_W / 2, MOTOR_W / 2)
    motor += span(LIP + BODY_L, LIP + MOTOR_L, AXLE_Y - ENC_DOWN, AXLE_Y + ENC_UP,
                  -ENC_W / 2, ENC_W / 2)
    motor += along_x(SHAFT_D, LIP - SHAFT_L, LIP, AXLE_Y)
    wheel = along_x(WHEEL_D, -WHEEL_GAP - WHEEL_W, -WHEEL_GAP, AXLE_Y)
    return motor, wheel - along_x(SHAFT_D + 0.02, -50, 50, AXLE_Y)


def overlap(a, b):
    r = a & b
    if r is None:
        return 0.0
    return sum(s.volume for s in (r if isinstance(r, list) else r.solids()))


def check(foot, cap, motor, wheel, femur, stock_foot):
    ok = True

    def report(name, value, good):
        nonlocal ok
        ok &= good
        print(f"{'ok  ' if good else 'FAIL'} {name}: {value}")

    for n, p in (("foot", foot), ("cap", cap)):
        report(f"{n} is one valid solid", f"{p.volume / 1000:.2f} cm3",
               len(p.solids()) == 1 and p.is_valid)
    servo = span(-6.21, 6.28, -16.6, 6.3, -20, 12) + span(-6.0, 6.0, -21.17, 10.93, -7.2, -4.78)
    pairs = [("foot/motor", foot, motor), ("foot/wheel", foot, wheel), ("foot/cap", foot, cap),
             ("cap/motor", cap, motor), ("cap/wheel", cap, wheel), ("servo/wheel", servo, wheel)]
    for n, a, b in pairs:
        v = overlap(a, b)
        report(f"{n} overlap", f"{v:.2f} mm3", v < 0.5)
    v = overlap(servo, foot) - overlap(servo, stock_foot)
    report("servo/foot overlap added to the stock foot's", f"{v:.2f} mm3", abs(v) < 0.1)
    gap = wheel.distance_to(foot)
    report("wheel to foot", f"{gap:.2f} mm", gap >= 1.5)

    # knee sweep: 0 is STAND, 90 REST, 180 straight up; new parts only, against the femur
    low = [foot & span(-30, 60, -80, SPLIT, -30, 30), cap, motor, wheel]
    worst = max((sum(overlap(p.rotate(Axis.Z, a), femur) for p in low), a)
                for a in range(0, 181, 15))
    report("femur overlap over knee 0-180", f"{worst[0]:.2f} mm3 (at {worst[1]})", worst[0] < 0.5)
    near = min((p.rotate(Axis.Z, a).distance_to(femur), a) for p in low for a in (0, 90, 165, 180))
    report("closest to femur", f"{near[0]:.1f} mm (at {near[1]})", near[0] >= 1.0)
    for a in (0, 20, 40):
        y = min(p.rotate(Axis.Z, a).bounding_box().min.Y for p in (low[0], cap, motor))
        report(f"foot above the floor, knee {a}", f"{y - GROUND:.1f} mm", y - GROUND > 3)

    # hip sweep over the gait and drive range against the body's bounding boxes, leg R2/R4
    body = [((-13.6, -1.0, -24.7), (65.6, 6.3, 29.5)), ((-13.6, 6.3, -31.7), (65.6, 22.0, 36.4)),
            ((-13.6, 22.0, -16.3), (65.6, 60.2, 21.1))]
    pts = [v for p in low for b in [p.bounding_box()] for v in itertools.product(
        *[[lo + (hi - lo) * i / 6 for i in range(7)] for lo, hi in
          ((b.min.X, b.max.X), (b.min.Y, b.max.Y), (b.min.Z, b.max.Z))])]

    def body_gap(knee, yaw):  # yaw 0 is fore-aft, 45 STAND, 90 sideways
        ck, sk = math.cos(math.radians(knee)), math.sin(math.radians(knee))
        ch, sh = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        least = 1e9
        for px, py, pz in pts:
            x, y, z = px * ck - py * sk + 36.8, px * sk + py * ck + 15.2, pz + 7.07
            w = (49.9 + x * ch + z * sh, y, -23.0 - x * sh + z * ch)
            for lo, hi in body:
                least = min(least, math.dist(w, [min(max(w[i], lo[i]), hi[i]) for i in range(3)]))
        return least

    for yaw in (0, 15, 30, 45, 60, 75, 90):
        free = [k for k in range(0, 181, 15) if body_gap(k, yaw) >= 2]
        top = next((k - 15 for k in range(0, 181, 15) if k not in free), 180)
        # 60 covers the gait's lift (42); only a full lift near the body can touch it
        report(f"knee free of the body boxes, hip {yaw}", f"0-{top}", top >= 60)
    return ok


def write_stl(shape, name):
    path = OUT / f"{name}.stl"
    export_stl(shape, path, tolerance=0.03, angular_tolerance=0.15)
    mesh = trimesh.load(path)
    size = " x ".join(f"{v:.1f}" for v in mesh.extents)
    print(f"{'ok  ' if mesh.is_watertight else 'FAIL'} {path.name}: {size} mm, watertight "
          f"{mesh.is_watertight}")
    return mesh.is_watertight


def main():
    stock_foot, femur = stock()
    foot, cap = build_foot(stock_foot), build_cap()
    motor, wheel = envelopes()
    ok = check(foot, cap, motor, wheel, femur, stock_foot)
    if "--check" not in sys.argv:
        OUT.mkdir(parents=True, exist_ok=True)
        drop = lambda s: Pos(0, 0, -s.bounding_box().min.Z) * s
        ok &= write_stl(drop(foot), "Wheel-Foot-x4")  # on its side: strong along the leg
        ok &= write_stl(drop(Rot(90, 0, 0) * cap), "Wheel-Foot-Cap-x4")
        named = []
        for shape, label in ((foot, "Wheel-Foot"), (cap, "Cap"), (motor, "N20-envelope"),
                             (wheel, "Wheel-envelope")):
            c = Compound(shape.solids())
            c.label = label
            named.append(c)
        export_step(Compound(label="Wheel-Foot", children=named),
                    ROOT / "hardware/cad/Wheel-Foot.step")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
