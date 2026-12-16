#!/usr/bin/env python3
"""TPS54531 (U2) control loop: phase margin, and the 5V_SERVO dip on a servo load step.

Small-signal model of the peak-current-mode buck, with the board's parts:
  output:      L1 4.7 uH; C1 820 uF electrolytic (ESR swept, its datasheet is not at hand);
               C8 + C9 10 uF 10 V X5R 0603 at 5.76 V (DC bias leaves about 4 uF each)
  feedback:    R2 62 k / R12 10 k  ->  VOUT = 0.8 V x 7.2 = 5.76 V
  compensator: COMP to GND through C6 3.3 nF + R14 33 k, and C19 47 pF
  TPS54531 (SLVSBI5B, 6.5): VREF 0.8 V, gm_EA 92 uA/V, EA DC gain 800 V/V,
               switch current to COMP 20 A/V, fsw 570 kHz

Loop gain T(s) = (VREF/VOUT) gm_EA Zc(s) gm_ps Zo(s) He(s), with Zo the load in parallel
with the output capacitors and He the current loop's sampling double pole at fsw/2
(Ridley, Q = 2/pi). Printed: crossover and phase margin per load and C1 ESR.

The load step is an ngspice run of the averaged model (inductor current = gm_ps x COMP
voltage, EA as a gm stage into the compensator), 0.5 A -> 3 A in 1 us: dip and recovery.

  python3 -I distro-v3.2-kicad/sim/buck_loop.py     (from hardware/pcb)
"""
import cmath
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")

VREF, GM_EA, AV_EA, GM_PS, FSW = 0.8, 92e-6, 800.0, 20.0, 570e3
R_TOP, R_BOT = 62e3, 10e3
VOUT = VREF * (1 + R_TOP / R_BOT)
RC, CC, CHF = 33e3, 3.3e-9, 47e-12
L = 4.7e-6
C_EL = 820e-6
C_CER, ESR_CER = 2 * 4e-6, 0.003  # C8 + C9 after DC bias at 5.76 V
ESRS = (0.03, 0.08, 0.15)  # C1 ESR, low-ESR 8x12 mm 10 V electrolytic range
LOADS = (0.3, 1.0, 3.0, 5.0)


def loop(f, iload, esr):
    s = 2j * math.pi * f
    ro = AV_EA / GM_EA
    zc = 1 / (1 / ro + 1 / (RC + 1 / (s * CC)) + s * CHF)
    z_el = esr + 1 / (s * C_EL)
    z_cer = ESR_CER + 1 / (s * C_CER)
    zo = 1 / (iload / VOUT + 1 / z_el + 1 / z_cer)
    wn = math.pi * FSW
    he = 1 / (1 + s / (wn * 2 / math.pi) + s * s / wn ** 2)
    return (VREF / VOUT) * GM_EA * zc * GM_PS * zo * he


def margins(iload, esr):
    """Every frequency where |T| falls through 1, with the phase margin there."""
    fs = [10 ** (k / 400) for k in range(400, 2600)]  # 10 Hz .. 3 MHz
    out, prev = [], None
    for f in fs:
        t = loop(f, iload, esr)
        if prev is not None and abs(prev) >= 1 > abs(t):
            pm = 180 + math.degrees(cmath.phase(t))
            out.append((f, pm - 360 if pm > 180 else pm))
        prev = t
    return out


def transient():
    esr = 0.08
    deck = f"""* TPS54531 averaged current-mode model, 5V_SERVO load step
VREF ref 0 {VREF}
* error amplifier: gm stage into the compensator (and its own output resistance)
GEA 0 comp ref fb {GM_EA}
REA comp 0 {AV_EA / GM_EA}
RC comp cc {RC}
CC cc 0 {CC}
CHF comp 0 {CHF}
* current loop: inductor (average) current follows COMP, clamped at 0
BIL 0 out I = max({GM_PS} * v(comp), 0)
* output capacitors
RESR out c1 {esr}
C1 c1 0 {C_EL} IC={VOUT}
RCER out c2 {ESR_CER}
C2 c2 0 {C_CER} IC={VOUT}
* feedback divider
RT out fb {R_TOP}
RB fb 0 {R_BOT}
* load: 0.5 A, plus 2.5 A from 2 ms (1 us edge)
ILOAD out 0 PWL(0 0.5 2m 0.5 2.001m 3.0 6m 3.0 6.001m 0.5)
.ic v(out)={VOUT} v(comp)={0.5 / GM_PS} v(cc)={0.5 / GM_PS}
.tran 1u 10m 0 1u UIC
.control
run
meas tran vpre AVG v(out) from=1.5m to=2m
meas tran vmin MIN v(out) from=2m to=4m
meas tran vpost AVG v(out) from=5m to=6m
meas tran vmax MAX v(out) from=6m to=8m
.endc
.end
"""
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "loop_step.cir")
    with open(path, "w") as f:
        f.write(deck)
    rel = os.path.relpath(path, os.getcwd())
    res = subprocess.run(["tools/kicad-docker", "ngspice", "-b", rel], capture_output=True, text=True)
    vals = {m.group(1).lower(): float(m.group(2))
            for m in re.finditer(r"^(\w+)\s*=\s*([-+0-9.eE]+)", res.stdout, re.M)}
    if not vals:
        sys.exit(res.stdout + res.stderr)
    return esr, vals


def main():
    print(f"VOUT = {VOUT:.2f} V (R2 {R_TOP / 1e3:g} k / R12 {R_BOT / 1e3:g} k)")
    print(f"compensator zero {1 / (2 * math.pi * RC * CC) / 1e3:.2f} kHz,"
          f" high-frequency pole {1 / (2 * math.pi * RC * CHF) / 1e3:.0f} kHz\n")
    print("crossover and phase margin (deg); in brackets the lowest margin at an earlier crossing")
    print(f"{'load':>6} " + " ".join(f"{'C1 ESR ' + format(e * 1e3, 'g') + ' mohm':>30}" for e in ESRS))
    for il in LOADS:
        cells = []
        for esr in ESRS:
            fc, pm = margins(il, esr)[-1]  # the last crossing sets the bandwidth
            low = min(p for _, p in margins(il, esr))
            cells.append(f"fc {fc / 1e3:5.1f} kHz PM {pm:5.1f}" + (f" ({low:.0f})" if low < pm - 1 else ""))
        print(f"{il:5.1f}A " + " ".join(f"{c:>30}" for c in cells))
    esr, v = transient()
    print(f"\nload step 0.5 -> 3 A (C1 ESR {esr * 1e3:g} mohm, averaged model):")
    print(f"  before {v['vpre']:.3f} V, dip to {v['vmin']:.3f} V ({(v['vpre'] - v['vmin']) * 1e3:.0f} mV)"
          f", settles {v['vpost']:.3f} V;"
          f" release overshoot to {v['vmax']:.3f} V")


if __name__ == "__main__":
    main()
