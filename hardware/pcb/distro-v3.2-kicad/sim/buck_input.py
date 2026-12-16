#!/usr/bin/env python3
"""Compare the TPS54531 input network of V3.1 and V3.2 with ngspice.

The buck's input current is modelled as a pulse (load current during the on time,
zero otherwise) drawn at U2's VIN pin. What differs between the boards is what
feeds that pin: capacitors (with DC-bias derating, ESR, ESL) and the copper
between them and the pin. The source (USB-PD or battery through Q_USB/Q_BAT) is a
voltage behind a resistance and an inductance.

Writes one deck per case to sim/out/, runs ngspice in the KiCad container, and
prints VIN ripple, the worst spike, and the RMS current of each capacitor.

  python3 -I distro-v3.2-kicad/sim/buck_input.py     (from hardware/pcb)

All parasitics are estimates; see the PARTS and PATHS tables. The point is the
difference between the two layouts, not absolute numbers.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
FSW = 570e3   # TPS54531 fixed switching frequency
VOUT = 5.0
IOUT = 3.0    # servo load
TEDGE = 10e-9  # switch-node current edge

# Effective capacitance after DC bias (manufacturer curves, rounded down).
# (C at 7.4 V, C at 12 V, ESR, ESL)
PARTS = {
    # Samsung CL05A106MQ5NUNC, 10 uF 6.3 V X5R 0402 (V3.1 C12/C13). Above its rating
    # at both voltages; at 12 V it is overstressed, the value is a guess.
    "10u_6V3_0402": (2.0e-6, 1.2e-6, 0.010, 0.4e-9),
    # 2.2 uF 25 V X5R 0402 (V3.2 C12/C13, as in the community fix)
    "2u2_25V_0402": (1.4e-6, 0.9e-6, 0.012, 0.4e-9),
    # Samsung CL21A106KAYNNNE, 10 uF 25 V X5R 0805 (V3.2 C20)
    "10u_25V_0805": (6.0e-6, 4.0e-6, 0.005, 0.5e-9),
    # 100 nF 0402 (C_MUX2)
    "100n_0402": (0.1e-6, 0.09e-6, 0.03, 0.4e-9),
}

# Copper from each capacitor group to U2 VIN: (R ohm, L henry)
# V3.1: VSYS reached pin 2 through a 0.2 mm track and four 0.2 mm vias, ~25 mm from
# C12 (near U7) and ~15 mm from C13/C_MUX2. Thin track ~1 nH/mm, 1 oz 0.5 mohm/sq.
# V3.2: C20 sits on a VSYS copper zone ~2 mm from pin 2; C12/C13 still far but now
# joined through the VSYS zone and Q_USB's drain pad rather than the 0.2 mm track.
CASES = {
    "V3.1": {
        "caps": [("C12", "10u_6V3_0402", 0.070, 22e-9), ("C13", "10u_6V3_0402", 0.050, 15e-9),
                 ("C_MUX2", "100n_0402", 0.050, 15e-9)],
        "source": (0.12, 80e-9),   # source to pin 2, through the same 0.2 mm feed
    },
    "V3.2": {
        "caps": [("C20", "10u_25V_0805", 0.002, 1.5e-9), ("C12", "2u2_25V_0402", 0.020, 12e-9),
                 ("C13", "2u2_25V_0402", 0.015, 8e-9), ("C_MUX2", "100n_0402", 0.015, 8e-9)],
        "source": (0.06, 60e-9),
    },
}

SUPPLIES = {"USB-PD 12 V": 12.0, "2S battery 7.4 V": 7.4}


def deck(case, vin):
    c = CASES[case]
    d = VOUT / vin / 0.9  # duty with ~90 % efficiency
    period = 1 / FSW
    ton = d * period
    lines = [f"* {case} input network at {vin} V",
             f"VS src 0 {vin}",
             f"RS src s1 {c['source'][0]}",
             f"LS s1 vin {c['source'][1]}"]
    for name, part, r, l in c["caps"]:
        cv = PARTS[part][0] if vin < 10 else PARTS[part][1]
        esr, esl = PARTS[part][2], PARTS[part][3]
        lines += [f"R{name}p vin {name}a {r}", f"L{name}p {name}a {name}b {l + esl}",
                  f"V{name}i {name}b {name}c 0",  # ammeter
                  f"R{name}e {name}c {name}d {esr}", f"C{name} {name}d 0 {cv} IC={vin}"]
    # buck input current: IOUT during on time
    lines.append(f"IU2 vin 0 PULSE(0 {IOUT} 20u {TEDGE} {TEDGE} {ton - TEDGE} {period})")
    lines.append(f".tran 1n 60u 40u UIC")
    meas = [".meas tran vmax MAX v(vin)", ".meas tran vmin MIN v(vin)", ".meas tran vavg AVG v(vin)"]
    for name, _, _, _ in c["caps"]:
        meas.append(f".meas tran irms_{name.lower()} RMS i(V{name}i)")
    lines += [".control", "run"] + [m.replace(".meas", "meas") for m in meas] + [".endc", ".end"]
    return "\n".join(lines) + "\n"


def run(path):
    rel = os.path.relpath(path, os.getcwd())
    res = subprocess.run(["tools/kicad-docker", "ngspice", "-b", rel], capture_output=True, text=True)
    vals = {}
    for m in re.finditer(r"^(\w+)\s*=\s*([-+0-9.eE]+)", res.stdout, re.M):
        vals[m.group(1).lower()] = float(m.group(2))
    if not vals:
        sys.exit(res.stdout + res.stderr)
    return vals


def main():
    os.makedirs(OUT, exist_ok=True)
    print(f"buck input, {IOUT} A out at {VOUT} V, {FSW / 1e3:.0f} kHz, {TEDGE * 1e9:.0f} ns edges\n")
    for sup, vin in SUPPLIES.items():
        print(f"== {sup}")
        print(f"{'case':6} {'VIN p-p':>9} {'min':>7} {'max':>7}   cap RMS currents")
        for case in CASES:
            path = os.path.join(OUT, f"{case}_{vin:g}V.cir")
            with open(path, "w") as f:
                f.write(deck(case, vin))
            v = run(path)
            caps = "  ".join(f"{n}={v[f'irms_{n.lower()}']:.2f}A" for n, *_ in CASES[case]["caps"])
            print(f"{case:6} {v['vmax'] - v['vmin']:8.2f}V {v['vmin']:6.2f}V {v['vmax']:6.2f}V   {caps}")
        print()


if __name__ == "__main__":
    main()
