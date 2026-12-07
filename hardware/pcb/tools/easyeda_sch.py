#!/usr/bin/env python3
"""EasyEDA Standard schematic (JSON) to a KiCad schematic, with values from a KiCad board.

kicad-cli cannot import EasyEDA schematics (only boards), so this converts the shapes
itself. Runs on the host (plain Python, no KiCad):

- Each part (LIB) becomes a symbol of its own, drawn as in EasyEDA: rectangles, circles,
  lines and paths (arcs as straight chords), pins with their names and numbers. All pins
  are passive (the EasyEDA symbols carry no reliable electrical types).
- Wires, junctions and no-connect flags are copied; EasyEDA net ports become global
  labels, and GND and the supply nets (--power) become power symbols.
- Value and Footprint come from the board (tools/board_parts.py JSON), so the schematic
  shows the board's parts; MPN, manufacturer and LCSC part come from --bom (the V3.x
  BOM CSV) when given.
- A board part the EasyEDA sheet does not have is added in a column on the right, each
  pin with a global label of its board net. A pin the sheet marks no-connect but the
  board connects loses the flag and gets a label of its board net.

Coordinates: 1 EasyEDA unit = 10 mil = 0.254 mm; y is down in both.

  python3 -I tools/easyeda_sch.py SCH.json PARTS.json OUT.kicad_sch [--bom BOM.csv]
      [--project NAME] [--title TEXT] [--power GND 3V3 ...]

Then: tools/kicad-docker kicad-cli sch upgrade --force OUT.kicad_sch (KiCad's own format),
and compare the netlist with the board (tools/sch_vs_board.py).
"""
import argparse
import csv
import json
import math
import re
import uuid

U = 0.254  # mm per EasyEDA unit
FONT = "(effects (font (size 1.27 1.27)))"
FONT_HIDE = "(effects (font (size 1.27 1.27)) (hide yes))"


def uid():
    return str(uuid.uuid4())


def q(s):
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def f(v):
    return f"{round(v, 4):g}"


class Sheet:
    def __init__(self, ox, oy):
        self.ox, self.oy = ox, oy  # EasyEDA point that maps to (0, 0) mm

    def pt(self, x, y):
        return (float(x) - self.ox) * U, (float(y) - self.oy) * U


def path_points(d):
    """Vertices of an SVG path (M, L, H, V, A, C, Q, Z, relative too); curves become chords."""
    toks = re.findall(r"[MLHVACQZmlhvacqz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    pts, polys = [], []
    x = y = 0.0
    i, cmd = 0, None
    nargs = {"M": 2, "L": 2, "H": 1, "V": 1, "A": 7, "C": 6, "Q": 4, "Z": 0}
    while i < len(toks):
        t = toks[i]
        if re.match(r"[A-Za-z]", t):
            cmd = t
            i += 1
            if cmd in "Zz":
                if pts:
                    pts.append(pts[0])
                continue
        n = nargs[cmd.upper()]
        a = [float(v) for v in toks[i:i + n]]
        i += n
        rel = cmd.islower()
        c = cmd.upper()
        if c == "M":
            if len(pts) > 1:
                polys.append(pts)
            x, y = (x + a[0], y + a[1]) if rel else (a[0], a[1])
            pts = [(x, y)]
            cmd = "l" if rel else "L"
            continue
        if c == "L":
            x, y = (x + a[0], y + a[1]) if rel else (a[0], a[1])
        elif c == "H":
            x = x + a[0] if rel else a[0]
        elif c == "V":
            y = y + a[0] if rel else a[0]
        else:  # A, C, Q: end point only
            x, y = (x + a[-2], y + a[-1]) if rel else (a[-2], a[-1])
        pts.append((x, y))
    if len(pts) > 1:
        polys.append(pts)
    return polys


def stroke():
    return "(stroke (width 0.1524) (type default)) (fill (type none))"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("sch")
    ap.add_argument("parts")
    ap.add_argument("out")
    ap.add_argument("--bom")
    ap.add_argument("--project", default="sesame-distro-v3.2")
    ap.add_argument("--title", default="")
    ap.add_argument("--power", nargs="*", default=["GND", "3V3", "5V_SERVO", "VBUS", "VSYS", "VBAT_RAW"])
    a = ap.parse_args()

    doc = json.load(open(a.sch, encoding="utf-8"))
    shapes = doc["schematics"][0]["dataStr"]["shape"]
    board = json.load(open(a.parts, encoding="utf-8"))
    bom = {}
    if a.bom:
        for r in csv.DictReader(open(a.bom, encoding="utf-8")):
            for ref in r["Designator"].split(","):
                bom[ref.strip()] = r
    sheet = Sheet(-20, -830)  # frame at (0, -806) .. (1149, 0); 5 mm margin, on the 1.27 grid
    root = uid()
    lib, items, placed = [], [], []
    nc_points = {}  # (x, y) mm -> no_connect index in items
    pins_at = {}  # (x, y) mm -> (ref, pin number)

    def props(ref, value, footprint, x, y, extra=(), refpos=None, valpos=None, hide_ref=False):
        rx, ry = refpos or (x, y - 2.54)
        vx, vy = valpos or (x, y + 2.54)
        left = "(effects (font (size 1.27 1.27)) (justify left))"  # EasyEDA texts start at their point
        rfont = FONT_HIDE if hide_ref else (left if refpos else FONT)
        vfont = left if valpos else FONT
        out = [f"(property \"Reference\" {q(ref)} (at {f(rx)} {f(ry)} 0) {rfont})",
               f"(property \"Value\" {q(value)} (at {f(vx)} {f(vy)} 0) {vfont})",
               f"(property \"Footprint\" {q(footprint)} (at {f(x)} {f(y)} 0) {FONT_HIDE})",
               f"(property \"Datasheet\" \"\" (at {f(x)} {f(y)} 0) {FONT_HIDE})"]
        for k, v in extra:
            out.append(f"(property {q(k)} {q(v)} (at {f(x)} {f(y)} 0) {FONT_HIDE})")
        return out

    def bom_props(ref):
        r = bom.get(ref)
        if not r:
            return []
        return [(k, r[c]) for k, c in (("MPN", "Manufacturer Part"), ("Manufacturer", "Manufacturer"),
                                       ("LCSC", "Supplier Part")) if r.get(c)]

    def instance(lib_id, ref, x, y, pins, value, footprint, extra=(), in_bom=True, refpos=None, valpos=None):
        body = [f"(symbol (lib_id {q(lib_id)}) (at {f(x)} {f(y)} 0) (unit 1) (exclude_from_sim no)"
                f" (in_bom {'yes' if in_bom else 'no'}) (on_board yes) (dnp no) (uuid {q(uid())})"]
        body += props(ref, value, footprint, x, y, extra, refpos, valpos)
        body += [f"(pin {q(p)} (uuid {q(uid())}))" for p in pins]
        body.append(f"(instances (project {q(a.project)} (path {q('/' + root)} (reference {q(ref)}) (unit 1))))")
        body.append(")")
        items.append("\n  ".join(body))

    # ---------- parts ----------
    for s in shapes:
        if not s.startswith("LIB"):
            continue
        sub = s.split("#@$")
        head = sub[0].split("~")
        lx, ly = float(head[1]), float(head[2])
        ref = next((p.split("~")[12] for p in sub if p.startswith("T~P")), None)
        if ref is None or ref not in board:
            if ref not in (None, "A"):
                print(f"skipped {ref}: not on the board")
            continue
        bp = board[ref]
        ox, oy = sheet.pt(lx, ly)
        lid = f"conv:{ref}"
        g, pins = [], []

        def rel(x, y):  # symbol coordinates: relative to the origin, y up
            px, py = sheet.pt(x, y)
            return px - ox, -(py - oy)

        for p in sub[1:]:
            t = p.split("~")
            k = t[0]
            if k == "R":
                x, y, w, h = float(t[1]), float(t[2]), float(t[5]), float(t[6])
                (x0, y0), (x1, y1) = rel(x, y), rel(x + w, y + h)
                g.append(f"(rectangle (start {f(x0)} {f(y0)}) (end {f(x1)} {f(y1)}) {stroke()})")
            elif k == "E":
                cx, cy = rel(t[1], t[2])
                g.append(f"(circle (center {f(cx)} {f(cy)}) (radius {f(float(t[3]) * U)}) {stroke()})")
            elif k in ("PL", "PG"):
                v = [float(n) for n in t[1].split()]
                ps = [rel(v[i], v[i + 1]) for i in range(0, len(v) - 1, 2)]
                if k == "PG":
                    ps.append(ps[0])
                g.append("(polyline (pts " + " ".join(f"(xy {f(x)} {f(y)})" for x, y in ps) + f") {stroke()})")
            elif k in ("PT", "A"):
                d = t[1]
                for poly in path_points(d):
                    ps = [rel(x, y) for x, y in poly]
                    g.append("(polyline (pts " + " ".join(f"(xy {f(x)} {f(y)})" for x, y in ps) + f") {stroke()})")
            elif k == "P":
                parts = p.split("^^")
                h = parts[0].split("~")
                num, px, py = h[3], float(h[4]), float(h[5])
                m = re.search(r"([hv])\s*(-?[\d.]+)", parts[2])
                if m:
                    ln = float(m.group(2))
                    ang = {("h", True): 0, ("h", False): 180, ("v", True): 270, ("v", False): 90}[(m.group(1), ln > 0)]
                    length = abs(ln) * U
                else:
                    ang, length = 0, 0
                name_f = parts[3].split("~")
                num_f = parts[4].split("~")
                name = name_f[4] if len(name_f) > 4 else num
                if len(num_f) > 4 and num_f[4]:
                    num = num_f[4]  # the shown number (JST1's pin field says P1..P4)
                x, y = rel(px, py)
                pins.append((num, x, y, ang, length, name, name_f[0] == "1", num_f[0] == "1"))
                pins_at[tuple(round(v, 3) for v in sheet.pt(px, py))] = (ref, num)
        show_names = any(pn[6] for pn in pins)
        pin_s = []
        for num, x, y, ang, length, name, _, _ in pins:
            pin_s.append(f"(pin passive line (at {f(x)} {f(y)} {ang}) (length {f(length)})"
                         f" (name {q(name)} {FONT}) (number {q(num)} {FONT}))")
        lib.append(f"(symbol {q(lid)} (pin_names (offset 0.254){'' if show_names else ' (hide yes)'})"
                   f" (exclude_from_sim no) (in_bom yes) (on_board yes)\n    "
                   + "\n    ".join(props(ref[:1] if ref[0].isalpha() else "U", bp["value"], bp["footprint"], 0, 0))
                   + f"\n    (symbol {q(ref + '_0_1')} " + " ".join(g) + ")"
                   + f"\n    (symbol {q(ref + '_1_1')} " + " ".join(pin_s) + "))")
        tp = {p.split("~")[1]: sheet.pt(p.split("~")[2], p.split("~")[3]) for p in sub if p.startswith("T~P") or p.startswith("T~N")}
        instance(lid, ref, ox, oy, [pn[0] for pn in pins], bp["value"], bp["footprint"], bom_props(ref),
                 refpos=tp.get("P"), valpos=tp.get("N"))
        placed.append(ref)

    # ---------- wires, junctions, no-connects ----------
    wire_pts = []
    for s in shapes:
        t = s.split("~")
        if t[0] == "W":
            v = [float(n) for n in t[1].split()]
            ps = [sheet.pt(v[i], v[i + 1]) for i in range(0, len(v) - 1, 2)]
            for (x0, y0), (x1, y1) in zip(ps, ps[1:]):
                items.append(f"(wire (pts (xy {f(x0)} {f(y0)}) (xy {f(x1)} {f(y1)}))"
                             f" (stroke (width 0) (type default)) (uuid {q(uid())}))")
                wire_pts.append(((x0, y0), (x1, y1)))
        elif t[0] == "J":
            x, y = sheet.pt(t[1], t[2])
            items.append(f"(junction (at {f(x)} {f(y)}) (diameter 0) (color 0 0 0 0) (uuid {q(uid())}))")
        elif t[0] == "O":
            x, y = sheet.pt(t[1], t[2])
            nc_points[(round(x, 3), round(y, 3))] = len(items)
            items.append(f"(no_connect (at {f(x)} {f(y)}) (uuid {q(uid())}))")

    # ---------- net flags ----------
    power_syms = {}
    pwr_n = [0]

    def power(name, x, y, rot):
        if name not in power_syms:
            gnd = name == "GND"
            shape = ("(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27))"
                     if gnd else "(polyline (pts (xy 0 0) (xy 0 1.27)) ") + f" {stroke()})"
            if not gnd:
                shape += f" (polyline (pts (xy -0.762 1.27) (xy 0.762 1.27)) {stroke()})"
            power_syms[name] = (f"(symbol {q('power:' + name)} (power) (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))"
                                f" (exclude_from_sim no) (in_bom yes) (on_board yes)\n    "
                                + "\n    ".join(props("#PWR", name, "", 0, 0))
                                + f"\n    (symbol {q(name + '_0_1')} {shape})"
                                + f"\n    (symbol {q(name + '_1_1')} (pin power_in line (at 0 0 {270 if gnd else 90}) (length 0)"
                                  f" (name {q(name)} {FONT_HIDE}) (number \"1\" {FONT_HIDE}))))")
        pwr_n[0] += 1
        ref = f"#PWR{pwr_n[0]:03d}"
        items.append(f"(symbol (lib_id {q('power:' + name)}) (at {f(x)} {f(y)} {rot}) (unit 1) (exclude_from_sim no)"
                     f" (in_bom yes) (on_board yes) (dnp no) (uuid {q(uid())})\n  "
                     + "\n  ".join(props(ref, name, "", x, y, hide_ref=True))
                     + f"\n  (pin \"1\" (uuid {q(uid())}))"
                     + f"\n  (instances (project {q(a.project)} (path {q('/' + root)} (reference {q(ref)}) (unit 1)))))")

    def label(name, x, y, rot):
        just = "right" if rot in (180, 270) else "left"
        items.append(f"(global_label {q(name)} (shape passive) (at {f(x)} {f(y)} {rot}) (fields_autoplaced yes)"
                     f" (effects (font (size 1.27 1.27)) (justify {just})) (uuid {q(uid())})"
                     f" (property \"Intersheetrefs\" \"${{INTERSHEET_REFS}}\" (at {f(x)} {f(y)} 0) {FONT_HIDE}))")

    for s in shapes:
        if not s.startswith("F~"):
            continue
        sec = s.split("^^")
        h = sec[0].split("~")
        x, y = sheet.pt(h[2], h[3])
        rot = int(float(h[4] or 0)) % 360
        name = sec[2].split("~")[0]
        if name in a.power:
            # EasyEDA GND flag: rotation is the direction the symbol body points from the pin
            prot = {0: 90, 90: 0, 180: 270, 270: 180}.get(rot, 0) if name == "GND" else {0: 270, 90: 180, 180: 90, 270: 0}.get(rot, 0)
            power(name, x, y, prot)
        else:
            label(name, x, y, {0: 0, 90: 90, 180: 180, 270: 270}.get(rot, 0))

    # ---------- PWR_FLAG on each supply (all pins are passive: nothing drives them) ----------
    flagged = set()
    for s in shapes:
        if not s.startswith("F~"):
            continue
        sec = s.split("^^")
        name = sec[2].split("~")[0]
        if name in a.power and name not in flagged:
            flagged.add(name)
            h = sec[0].split("~")
            x, y = sheet.pt(h[2], h[3])
            ref = f"#FLG{len(flagged):02d}"
            items.append(f"(symbol (lib_id \"power:PWR_FLAG\") (at {f(x)} {f(y)} 0) (unit 1) (exclude_from_sim no)"
                         f" (in_bom yes) (on_board yes) (dnp no) (uuid {q(uid())})\n  "
                         + "\n  ".join(props(ref, "PWR_FLAG", "", x, y, hide_ref=True))
                         + f"\n  (pin \"1\" (uuid {q(uid())}))"
                         + f"\n  (instances (project {q(a.project)} (path {q('/' + root)} (reference {q(ref)}) (unit 1)))))")
    if flagged:
        power_syms["PWR_FLAG"] = ("(symbol \"power:PWR_FLAG\" (power) (pin_numbers (hide yes)) (pin_names (offset 0) (hide yes))"
                                  " (exclude_from_sim no) (in_bom yes) (on_board yes)\n    "
                                  + "\n    ".join(props("#FLG", "PWR_FLAG", "", 0, 0))
                                  + f"\n    (symbol \"PWR_FLAG_0_0\" (pin power_out line (at 0 0 90) (length 0)"
                                    f" (name \"pwr\" {FONT_HIDE}) (number \"1\" {FONT_HIDE})))"
                                  + f"\n    (symbol \"PWR_FLAG_0_1\" (polyline (pts (xy 0 0) (xy 0 1.27) (xy -1.016 1.905)"
                                    f" (xy 0 2.54) (xy 1.016 1.905) (xy 0 1.27)) {stroke()})))")

    # ---------- pins the sheet leaves unconnected but the board connects ----------
    for pt, (ref, num) in pins_at.items():
        net = board[ref]["pads"].get(num, "")
        if pt in nc_points and net:
            items[nc_points[pt]] = ""
            label(net, pt[0], pt[1], 180)
            print(f"{ref}.{num}: no-connect on the sheet, {net} on the board: label added")

    # ---------- board parts the sheet does not have ----------
    col_x, row_y = 305.0, 20.32
    for ref in sorted(set(board) - set(placed), key=lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))):
        bp = board[ref]
        pads = sorted(bp["pads"], key=lambda n: (len(n), n))
        lid = f"conv:{ref}"
        h = 2.54 * max(len(pads), 2)
        pin_s = []
        for i, n in enumerate(pads):
            py = h / 2 - 1.27 - 2.54 * i
            pin_s.append(f"(pin passive line (at -5.08 {f(py)} 0) (length 2.54) (name {q(n)} {FONT}) (number {q(n)} {FONT}))")
        lib.append(f"(symbol {q(lid)} (pin_names (offset 0.254) (hide yes)) (exclude_from_sim no) (in_bom yes) (on_board yes)\n    "
                   + "\n    ".join(props(ref[:1], bp["value"], bp["footprint"], 0, 0))
                   + f"\n    (symbol {q(ref + '_0_1')} (rectangle (start -2.54 {f(h / 2)}) (end 2.54 {f(-h / 2)}) {stroke()}))"
                   + f"\n    (symbol {q(ref + '_1_1')} " + " ".join(pin_s) + "))")
        cy = row_y + h / 2
        instance(lid, ref, col_x, cy, pads, bp["value"], bp["footprint"], bom_props(ref), in_bom=not bp["no_bom"])
        for i, n in enumerate(pads):
            net = bp["pads"][n]
            py = cy - (h / 2 - 1.27 - 2.54 * i)
            if net:
                label(net, col_x - 5.08, py, 180)
        print(f"{ref}: added from the board ({', '.join(bp['pads'][n] or '-' for n in pads)})")
        row_y += h + 7.62
        if row_y > 180:
            row_y, col_x = 20.32, col_x + 30.48

    out = [f"(kicad_sch (version 20231120) (generator \"easyeda_sch\") (generator_version \"1\")",
           f"  (uuid {q(root)})", "  (paper \"A3\")",
           f"  (title_block (title {q(a.title)}) (comment 1 \"Converted from the EasyEDA V3.1 schematic by tools/easyeda_sch.py\"))",
           "  (lib_symbols", "    " + "\n    ".join(lib + list(power_syms.values())), "  )"]
    out += ["  " + i for i in items if i]
    out.append(f"  (sheet_instances (path \"/\" (page \"1\")))")
    out.append(")")
    open(a.out, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print(f"{len(placed)} parts from the sheet, {len(board) - len(placed)} added, "
          f"{len(wire_pts)} wires, {pwr_n[0]} power symbols")


if __name__ == "__main__":
    main()
