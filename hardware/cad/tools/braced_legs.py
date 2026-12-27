"""Build the braced legs: the hip and knee joints get a second bearing opposite the servo horn.

On the stock leg every joint hangs on one servo horn. Here the femur gets two bolt-on arms.
The knee arm turns on a boss of a cap over the back of the knee servo, the hip arm on a boss
of the bottom cover, right below the hip servo. The stock feet, frame and top covers stay.

  bash hardware/cad/tools/run.sh hardware/cad/tools/braced_legs.py [--check]

Writes stl/braced-legs/*.stl and Braced-Legs.step; --check only runs the checks. Units are mm.
Leg axes: X points away from the body, Y is up, Z is the knee axis (the horn is at -Z);
origin on the knee axis. Leg R2/R4 is modelled, the others are mirrored from it.
"""

import math
import sys
from pathlib import Path

import trimesh
from build123d import (Align, Axis, Box, Compound, Cone, Cylinder, GeomType, Plane, Pos, Rot,
                       export_step, export_stl, extrude, import_step, make_face, make_hull,
                       mirror, Circle, Rectangle)

ROOT = Path(__file__).resolve().parents[3]
STEP = ROOT / "hardware/cad/Sesame-ESP32-v122.step"
OUT = ROOT / "hardware/printing/stl/braced-legs"

C = math.sqrt(0.5)
KNEE = (80.9, 15.2, -44.1)  # world position of the leg origin, STAND pose
HIP_X, HIP_Z = -36.81, -7.0  # hip axis in leg axes

# --- bearings ---
BOSS_D, BORE_D = 8.0, 8.2  # 0.1 per side; 8.4 was slightly loose in PETG
PLAY = (BORE_D - BOSS_D) / 2
HUB_R = 6.6
GAP = 0.3  # between an arm and the face it turns on
ARM_T = 3.2
PILOT, CLEAR, HEAD_D, HEAD_H = 1.75, 2.3, 4.2, 1.4  # M2 self-tapping, as on the stock parts

# --- knee cap: a cup over the back of the servo, screwed to the free side of the stock foot ---
SHELL = 4.77  # half thickness of the stock foot
SERVO_BACK = 11.04  # in the model; an MG90S can be a little longer
CAP_IN, CAP_OUT = 11.6, 13.3
FOOT_SCREW = (0.02, -19.02)  # the stock hole goes right through the foot

# --- femur column ---
COL = (-18.5, -13.5)  # X; the body corner turns inside this, the foot outside
COL_TOP = 23.0  # stays below the engraved name
KNEE_ARM = CAP_OUT + GAP
KNEE_PAD = (8.0, COL_TOP)
EAR_BOT, EAR_TOP = 2.6, 5.5  # world Y; the hip servo ends at 6.05, an MG90S maybe lower
HIP_ARM = EAR_BOT - GAP - KNEE[1]  # top of the hip arm, leg Y
HIP_PAD = 7.9  # half width
TONGUE = 1.4


def span(x0, x1, y0, y1, z0, z1):
    return Pos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2) * Box(x1 - x0, y1 - y0, z1 - z0)


def cyl(d, z0, z1, x=0.0, y=0.0):
    c = Cylinder(d / 2, z1 - z0, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return Pos(x, y, z0) * c


def hull(*sketches):
    edges = [e for s in sketches for e in s.edges()]
    return make_face(make_hull(edges))


def boss(z0, z1):
    """Bearing boss along +Z with a lead-in at the free end."""
    tip = Cone(BOSS_D / 2, BOSS_D / 2 - 0.5, 0.5, align=(Align.CENTER, Align.CENTER, Align.MIN))
    return cyl(BOSS_D, z0, z1 - 0.5) + Pos(0, 0, z1 - 0.5) * tip


def arm(pad_x, pad_y, neck_y, screws, tongue):
    """Flat arm in XY, Z 0 (bearing side) to ARM_T: hub at the origin, pad on the column end."""
    px, w = sum(pad_x) / 2, pad_x[1] - pad_x[0]
    neck = Pos(px, sum(neck_y) / 2) * Rectangle(w, neck_y[1] - neck_y[0])
    a = extrude(hull(Circle(HUB_R), neck), ARM_T, dir=(0, 0, 1))
    a += span(*pad_x, *pad_y, 0, ARM_T)
    a -= cyl(BORE_D, -1, ARM_T + 1)
    a -= span(px - 1.4 - 0.15, px + 1.4 + 0.15, tongue[0] - 0.15, tongue[1] + 0.15, -1, TONGUE + 0.2)
    for y in screws:
        a -= cyl(CLEAR, -1, ARM_T + 1, px, y)
        a -= cyl(HEAD_D, ARM_T - HEAD_H, ARM_T + 1, px, y)
    return a


KNEE_SCREWS, KNEE_TONGUE = (10.4, 20.6), (13.0, 18.0)
HIP_SCREWS, HIP_TONGUE = (-5.3, 5.3), (-2.5, 2.5)
# arm XY (Z up on the outside) to leg axes; for the hip: X stays, arm Y is leg Z, arm Z is down
TO_HIP = Pos(HIP_X, HIP_ARM, HIP_Z) * Rot(90, 0, 0)


def build_knee_arm():
    return Pos(0, 0, KNEE_ARM) * arm(COL, KNEE_PAD, KNEE_PAD, KNEE_SCREWS, KNEE_TONGUE)


def build_hip_arm():
    pad = tuple(x - HIP_X for x in COL)
    return TO_HIP * arm(pad, (-HIP_PAD, HIP_PAD), (-5.5, 5.5), HIP_SCREWS, HIP_TONGUE)


def build_cap():
    c = span(-8.4, 8.4, -17.5, 8.2, SHELL, CAP_OUT)
    c += span(-7.5, 7.5, -22.9, -17.5, SHELL, CAP_OUT)
    c -= span(-6.36, 6.43, -16.8, 6.47, SHELL - 1, CAP_IN)
    c -= span(-2.8, 2.8, 6.0, 9.0, SHELL - 1, 8.3)  # servo cable
    c -= cyl(CLEAR, SHELL - 1, CAP_OUT + 1, *FOOT_SCREW)
    c -= cyl(HEAD_D + 0.2, SHELL + 1.9, CAP_OUT + 1, *FOOT_SCREW)
    return c + boss(CAP_OUT - 0.1, KNEE_ARM + ARM_T - 0.2)


def femur_column():
    """What the femur gets, in leg axes; one flat face at Z -20.9 so it prints without support."""
    px = sum(COL) / 2
    col = span(*COL, 4.0, COL_TOP, -20.9, -0.65)
    col += span(*COL, *KNEE_PAD, -1.0, KNEE_ARM)
    col += span(*COL, HIP_ARM, 8.0, -20.9, HIP_Z + HIP_PAD)
    col += span(px - 1.4, px + 1.4, *KNEE_TONGUE, KNEE_ARM - 1, KNEE_ARM + TONGUE)
    col += span(px - 1.4, px + 1.4, HIP_ARM - TONGUE, HIP_ARM + 1,
                HIP_Z + HIP_TONGUE[0], HIP_Z + HIP_TONGUE[1])
    holes = [cyl(PILOT, KNEE_ARM - 7, KNEE_ARM + 3, px, y) for y in KNEE_SCREWS]
    holes += [TO_HIP * cyl(PILOT, -7, 3, px - HIP_X, y) for y in HIP_SCREWS]
    return col, holes


def ear():
    """World-axes ear for the R2 hip and the space the hip arm turns in."""
    x, z = 49.9, -23.0
    down = Pos(x, EAR_BOT, z) * Rot(90, 0, 0)
    e = down * cyl(14.0, EAR_BOT - EAR_TOP, 0)
    e += span(x - 7, x + 7, EAR_BOT, EAR_TOP, z, -16.0)
    e += down * boss(-0.1, GAP + ARM_T + 0.1)  # ends level with the cover: starts on the print bed
    return e, span(x - 7.2, 67, -2, EAR_BOT, -33, -15.8)


def solid(shape):
    return Compound(shape.solids())


def overlap(a, b):
    r = a & b
    if r is None:
        return 0.0
    return sum(s.volume for s in (r if isinstance(r, list) else r.solids()))


def load():
    kids = {}
    for n in import_step(STEP).children:
        if n.solids():
            kids.setdefault(n.label, []).append(Compound(n.solids()))
    return kids


def hip_axis(femur):
    """World X and Z of the horn screw hole on the hip axis."""
    top = femur.bounding_box().max.Y
    f = max((f for f in femur.faces() if f.geom_type == GeomType.CYLINDER
             and abs(f.radius - 1.25) < 0.02 and abs(f.axis_of_rotation.direction.Y) > 0.99
             and f.bounding_box().max.Y > top - 4),
            key=lambda f: math.dist((f.center().X, f.center().Z), CENTRE_OF_FEET[label_of(femur)]))
    p = f.axis_of_rotation.position
    return p.X, p.Z


CENTRE_OF_FEET = {"R2": (80.9, -44.1), "L2": (80.9, 48.9), "R1": (-29.8, -44.1), "L1": (-29.8, 48.9)}


def label_of(femur):
    c = femur.bounding_box().center()
    return ("L" if c.Z > 0 else "R") + ("2" if c.X > 26 else "1")


def build():
    kids = load()
    femurs = {label_of(k): k for n, ks in kids.items() if n.startswith("femur") for k in ks}
    axes = {n: hip_axis(f) for n, f in femurs.items()}
    mid_x = Plane((sum(axes[n][0] for n in axes) / 4, 0, 0), z_dir=(1, 0, 0))
    mid_z = Plane((0, 0, sum(axes[n][1] for n in axes) / 4), z_dir=(0, 0, 1))
    leg = Plane(origin=KNEE, x_dir=(C, 0, -C), z_dir=(C, 0, C))
    place = {"R2": lambda s: s, "R1": lambda s: mirror(s, mid_x), "L2": lambda s: mirror(s, mid_z),
             "L1": lambda s: mirror(mirror(s, mid_x), mid_z)}

    col, holes = femur_column()
    world = lambda s: solid(leg.from_local_coords(solid(s)))
    col, holes = world(col), [world(h) for h in holes]
    parts = {"cap": world(build_cap()), "knee_arm": world(build_knee_arm()),
             "hip_arm": world(build_hip_arm())}
    legs = {}
    for n, f in femurs.items():
        p = place[n]
        b = f + p(col)
        for h in holes:
            b -= p(h)
        legs[n] = {"femur": solid(b), **{k: solid(p(s)) for k, s in parts.items()}}
    cover = kids["Bottom-Cover"][0]
    e, room = ear()
    for p in place.values():
        cover = cover - p(room)
    for p in place.values():
        cover = cover + p(e)
    return kids, femurs, axes, legs, solid(cover)


# --- checks -------------------------------------------------------------------------------

def gap(a, b):
    """Clearance in mm, or minus the overlap in mm3."""
    d = a.distance_to(b)
    return d if d > 1e-6 else -overlap(a, b)


def check(kids, femurs, axes, legs, cover):
    ok = True

    def report(name, value, good):
        nonlocal ok
        ok &= bool(good)
        print(f"{'ok  ' if good else 'FAIL'} {name}: {value}", flush=True)

    for n, (x, z) in sorted(axes.items()):
        print(f"     hip axis {n}: x {x:.2f} z {z:.2f}")
    r2 = legs["R2"]
    for n, p in [(f"{k} {m}", s) for k, l in legs.items() for m, s in l.items()] + [("cover", cover)]:
        good = len(p.solids()) == 1 and p.is_valid
        if not good or n.startswith("R2") or n == "cover" or n.endswith("femur"):
            report(f"{n} is one valid solid", f"{p.volume / 1000:.2f} cm3", good)

    foot = kids["foot-joint-R4"][0]
    servos = kids["SG90 - Micro Servo 9g - Tower Pro v4"]
    near = lambda x, z: min(servos, key=lambda s: math.dist(
        (s.bounding_box().center().X, s.bounding_box().center().Z), (x, z)))
    knee_servo, hip_servo = near(74.3, -46.2), near(45.3, -25.9)

    hx, hz = axes["R2"]
    hip = Axis((hx, 0, hz), (0, 1, 0))
    knee = Axis(KNEE, (C, 0, C))
    body = {"frame": kids["Internal-Frame"][0], "cover": cover, "top": kids["COMPOUND"][0],
            "hip servo": hip_servo}
    fixed = {"femur": r2["femur"], "knee arm": r2["knee_arm"], "hip arm": r2["hip_arm"]}
    lower = {"foot": foot, "cap": r2["cap"]}
    jobs, floor, stock = [], {}, {}

    def add(name, a, b, least):
        jobs.append((name, a, b))
        floor[name] = least

    # static fits; the bosses run in the bores with PLAY all round
    add("cap to knee servo", r2["cap"], knee_servo, 0.1)
    add("cap to knee arm", r2["cap"], r2["knee_arm"], PLAY - 0.05)
    ears = cover & span(43, 55.5, 0, 6, -31, -17.2)
    add("cover ear to hip servo", solid(ears), hip_servo, 0.4)
    was = gap(kids["Bottom-Cover"][0], hip_servo)
    add(f"cover to hip servo (stock {was:.2f})", cover, hip_servo, was - 0.01)
    add("cover to frame (they touch)", cover, body["frame"], -0.5)
    add("cap to foot (they touch)", r2["cap"], foot, -0.5)
    add("knee arm to femur (they touch)", r2["knee_arm"], r2["femur"], -0.5)
    add("hip arm to femur (they touch)", r2["hip_arm"], r2["femur"], -0.5)

    # knee sweep, 0 STAND to 180 straight up: foot side against femur side
    for a in range(0, 181, 15):
        for m, s in lower.items():
            t = s.rotate(knee, a)
            for fn, f in fixed.items():
                if (m, fn) != ("cap", "knee arm"):
                    add(f"knee {a}: {m} to {fn}", t, f, 0.5)
    # hip sweep, 0 fore-aft, 45 STAND, 90 sideways; the poses use 0 to 100
    for yaw in range(0, 101, 10):
        for fn, f in fixed.items():
            t = f.rotate(hip, yaw - 45)
            for bn, b in body.items():
                if (fn, bn) == ("femur", "hip servo"):
                    continue  # the horn sits in the femur, as on the stock part
                least = PLAY - 0.05 if (fn, bn) == ("hip arm", "cover") else 0.5
                if fn == "femur":  # where the stock femur is closer than that, no closer than it
                    was = gap(femurs["R2"].rotate(hip, yaw - 45), b)
                    stock[bn] = min(stock.get(bn, (1e9, 0)), (was, yaw))
                    least = min(least, was - 0.01)
                add(f"hip {yaw}: {fn} to {bn}", t, b, least)
    # both legs of one end fore-aft (bow, pushup): the knees come closest there
    mid_z = Plane((0, 0, sum(z for _, z in axes.values()) / 4), z_dir=(0, 0, 1))
    pair = Compound([s for n in ("knee_arm", "cap") for s in r2[n].solids()]).rotate(hip, -45)
    add("R2 to L2, both fore-aft", pair, mirror(pair, mid_z), 2.0)

    res = {n: gap(a, b) for n, a, b in jobs}
    groups = {}
    for n, d in res.items():
        key = n.split(": ")[-1] if ": " in n else n
        sweep = n.split(" ")[0] + " sweep, " if ": " in n else ""
        groups.setdefault(sweep + key, []).append((d - floor[n], d, n))
    for g, v in groups.items():
        m, d, n = min(v)
        where = f" (at {n.split(':')[0]})" if ": " in n else ""
        text = f"{d:.2f} mm" if d >= 0 else f"overlap {-d:.2f} mm3"
        report(g, text + where, m >= 0)

    for bn, (d, yaw) in stock.items():
        print(f"     stock femur to {bn}: {d:.2f} (at hip {yaw})")

    # the arms must not be what the robot lies on
    low = r2["hip_arm"].bounding_box().min.Y - cover.bounding_box().min.Y
    report("hip arm above the bottom of the cover", f"{low:.2f} mm", low >= 0)
    # mirrored legs: the same amount of material was added to every femur
    added = [legs[n]["femur"].volume - femurs[n].volume for n in legs]
    report("material added per femur", " ".join(f"{v / 1000:.2f}" for v in added) + " cm3",
           max(added) - min(added) < 15)
    return ok


def write_stl(shape, name):
    shape = Pos(0, 0, -shape.bounding_box().min.Z) * shape
    path = OUT / f"{name}.stl"
    export_stl(shape, path, tolerance=0.03, angular_tolerance=0.15)
    mesh = trimesh.load(path)
    size = " x ".join(f"{v:.1f}" for v in mesh.extents)
    good = mesh.is_watertight and mesh.body_count == 1
    print(f"{'ok  ' if good else 'FAIL'} {path.name}: {size} mm, watertight {mesh.is_watertight}")
    return good


def main():
    kids, femurs, axes, legs, cover = build()
    ok = check(kids, femurs, axes, legs, cover)
    if "--check" not in sys.argv:
        OUT.mkdir(parents=True, exist_ok=True)
        # print orientation: the horn side of each femur on the bed
        for n, l in sorted(legs.items()):
            sx, sz = (1 if n[1] == "2" else -1), (1 if n[0] == "R" else -1)
            up = Plane(origin=(0, 0, 0), x_dir=(sx * C, 0, -sz * C), z_dir=(sx * C, 0, sz * C))
            ok &= write_stl(up.to_local_coords(l["femur"]), f"Braced-{n}")
        flip = Rot(180, 0, 0)
        ok &= write_stl(solid(build_cap()), "Knee-Cap-x4")
        ok &= write_stl(solid(flip * build_knee_arm()), "Knee-Arm-R2-L1-x2")
        ok &= write_stl(solid(flip * mirror(build_knee_arm(), Plane.YZ)), "Knee-Arm-R1-L2-x2")
        ok &= write_stl(solid(Rot(90, 0, 0) * build_hip_arm()), "Hip-Arm-x4")
        ok &= write_stl(solid(Rot(90, 0, 0) * cover), "Bottom-Cover-Braced")
        named = []
        for shape, label in [(cover, "Bottom-Cover-Braced"), (kids["Internal-Frame"][0], "Internal-Frame")] + [
                (s, f"{n}-{k}") for n, l in sorted(legs.items()) for k, s in l.items()] + [
                (ks[0], n) for n, ks in kids.items() if n.startswith("foot-joint")]:
            c = Compound(shape.solids())
            c.label = label
            named.append(c)
        export_step(Compound(label="Braced-Legs", children=named), ROOT / "hardware/cad/Braced-Legs.step")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
