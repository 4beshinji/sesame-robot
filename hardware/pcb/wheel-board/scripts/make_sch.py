"""Write the schematic of design.py: every part once, each pin labelled with its net.
In the KiCad container: python3 make_sch.py OUT.kicad_sch"""
import re
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from design import P  # noqa: E402
from pins import symbol  # noqa: E402

LEFT_RIGHT = {
    "SY8120B1ABC": (["4 VIN input", "5 EN input", "2 GND power_in"],
                    ["1 BS passive", "6 LX output", "3 FB input"]),
    "ICM-42688-P": (["13 SCL input", "14 SDA bidirectional", "12 CS input", "1 AD0 input",
                     "9 FSYNC input", "4 INT1 output", "2 RESV2 passive", "3 RESV3 passive"],
                    ["8 VDD power_in", "5 VDDIO power_in", "6 GND power_in", "7 RESV7 passive",
                     "10 RESV10 passive", "11 RESV11 passive"])}
GROUPS = [("MCU", "U1 C1 C2 R1 C3 SW1 SW2 R11 LED1 R12 R13 J9"),
          ("Battery input, reverse protection, current monitor", "J1 Q1 R2 RS1 J2 J3 J4 U4 C4"),
          ("3.3 V supply", "D1 D2 C6 U5 C5 L1 C7 R3 R4"),
          ("USB", "J10 U6 R9 R10"),
          ("IMU", "U7 C8 C9 C10 R5 R6"),
          ("Right wheels", "U2 C11 C12 C15 C17 RS2 RS3 J5 J6"),
          ("Left wheels", "U3 C13 C14 C16 C18 RS4 RS5 J7 J8 R7 R8")]
FLAGS = ("GND", "VBAT_IN", "VBAT_P", "VM", "3V3", "VBUS", "VL", "VINT2", "VINT3")  # no output pin drives these
NS = uuid.UUID("5e5a3e00-0000-4000-8000-000000000001")
uid = lambda *k: str(uuid.uuid5(NS, "/".join(map(str, k))))
ROOT = uid("sheet")


def own_symbol(name):
    left, right = LEFT_RIGHT[name]
    h = (max(len(left), len(right)) + 1) * 1.27
    out = [f'(symbol "{name}" (pin_names (offset 1.016)) (exclude_from_sim no) (in_bom yes) (on_board yes)',
           f'(property "Reference" "U" (at 0 {h + 1.5} 0) (effects (font (size 1.27 1.27))))',
           f'(property "Value" "{name}" (at 0 {-h - 1.5} 0) (effects (font (size 1.27 1.27))))',
           f'(symbol "{name}_0_1" (rectangle (start -10.16 {h}) (end 10.16 {-h}) (stroke (width 0.254)'
           ' (type default)) (fill (type background))))', f'(symbol "{name}_1_1"']
    for side, x, a in ((left, -12.7, 0), (right, 12.7, 180)):
        for i, q in enumerate(side):
            n, label, kind = q.split()
            y = round((len(side) - 1) * 1.27 - 2.54 * i, 2)
            y = round(round(y / 1.27) * 1.27, 2)
            out.append(f'(pin {kind} line (at {x} {y} {a}) (length 2.54) (name "{label}" (effects (font'
                       f' (size 1.27 1.27)))) (number "{n}" (effects (font (size 1.27 1.27)))))')
    return "\n".join(out) + "))"


def lib_symbol(sym):
    lib, name = sym.split(":")
    s = own_symbol(name) if lib == "Sesame" else symbol(lib, name)
    base = re.match(r'\(symbol "([^"]+)"', s)[1]
    s = s.replace(f'(symbol "{base}_', f'(symbol "{name}_')
    return s.replace(f'(symbol "{base}"', f'(symbol "{sym}"', 1)


def pin_list(s):
    return [(m[4], float(m[1]), float(m[2]), int(float(m[3]))) for m in re.finditer(
        r'\(pin \w+ \w+\s*\(at ([-\d.]+) ([-\d.]+) ([-\d.]+)\).*?\(number "([^"]*)"', s, re.S)]


def main(out):
    syms = {p["sym"]: None for p in P.values()}
    syms["power:PWR_FLAG"] = None
    for k in syms:
        syms[k] = lib_symbol(k)
    body = []
    font = "(effects (font (size 1.27 1.27))"

    def place(ref, sym, value, fp, lcsc, x, y, nets, power=False):
        pl = pin_list(syms[sym])
        body.append(f'(symbol (lib_id "{sym}") (at {x} {y} 0) (unit 1) (exclude_from_sim no) (in_bom '
                    f'{"no" if power else "yes"}) (on_board yes) (dnp no) (uuid "{uid(ref)}")')
        top = max((q[2] for q in pl), default=0)
        low = min((q[2] for q in pl), default=0)
        side = len(pl) == 2 and abs(pl[0][1] - pl[1][1]) < 0.1
        rx, ry, vy = (x + 6, y - 1.3, y + 1.3) if side else (x, y - top - 7.6, y - low + 7.6)
        for k, v, px, py, hide in (("Reference", ref, rx, ry, power), ("Value", value, rx, vy, power),
                                   ("Footprint", fp, x, y, True), ("LCSC", lcsc, x, y, True)):
            body.append(f'(property "{k}" "{v}" (at {px:.2f} {py:.2f} 0) {"(hide yes) " if hide else ""}'
                        f'{font}{" (justify left)" if side else ""}))')
        for q in pl:
            body.append(f'(pin "{q[0]}" (uuid "{uid(ref, q[0])}"))')
        body.append(f'(instances (project "sesame-wheel-board" (path "/{ROOT}" (reference "{ref}") (unit 1)))))')
        seen = set()
        for n, px, py, a in pl:
            at = (round(x + px, 2), round(y - py, 2))
            if at in seen:
                continue
            seen.add(at)
            net = nets.get(n)
            if net is None:
                body.append(f'(no_connect (at {at[0]} {at[1]}) (uuid "{uid(ref, n, "nc")}"))')
                continue
            ang = {0: 180, 180: 0, 90: 270, 270: 90}[a]
            just = "right" if ang in (180, 270) else "left"
            body.append(f'(global_label "{net}" (shape passive) (at {at[0]} {at[1]} {ang}) {font} '
                        f'(justify {just})) (uuid "{uid(ref, n, "l")}"))')

    g = 1.27
    y = 40
    listed = []
    for title, refs in GROUPS:
        refs = refs.split()
        listed += refs
        row = []
        body.append(f'(text "{title}" (exclude_from_sim no) (at 20.32 {round(y / g) * g:.2f} 0) (effects (font '
                    f'(size 3 3) bold) (justify left)) (uuid "{uid("t", title)}"))')
        x, height = 20.0, 0
        y += 10
        for ref in refs:
            pl = pin_list(syms[P[ref]["sym"]])
            w = max(abs(q[1]) for q in pl) + 17
            up, down = max(q[2] for q in pl) + 14, -min(q[2] for q in pl) + 14
            if x + 2 * w > 575:
                y += height
                x, height = 20.0, 0
            row.append(ref)
            place(ref, P[ref]["sym"], P[ref]["value"], P[ref]["fp"], P[ref]["lcsc"],
                  round(round((x + w) / g) * g, 2), round(round((y + up) / g) * g, 2), P[ref]["nets"])
            x += 2 * w
            height = max(height, up + down)
        y += height + 6
    assert sorted(listed) == sorted(P), set(listed) ^ set(P)
    for i, net in enumerate(FLAGS):
        place(f"#FLG{i + 1}", "power:PWR_FLAG", "PWR_FLAG", "", "", round((30 + 14 * i) * g * 1.0, 2),
              round(18 * g, 2), {"1": net}, power=True)
    text = "\n".join(['(kicad_sch (version 20250114) (generator "make_sch.py") (generator_version "9.0")',
                      f'(uuid "{ROOT}") (paper "A1")',
                      '(title_block (title "Sesame Wheel Board") (rev "1"))',
                      "(lib_symbols", *syms.values(), ")", *body,
                      '(sheet_instances (path "/" (page "1"))))'])
    Path(out).write_text(text + "\n")


main(sys.argv[1])
