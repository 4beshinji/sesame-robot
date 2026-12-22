"""List every IC pin as number, KiCad symbol pin name and net, to check design.py against the
library. In the KiCad container: python3 pins.py [REF ...]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from design import P  # noqa: E402

LIB = Path("/usr/share/kicad/symbols")


def block(text, start):
    d = 0
    for i in range(start, len(text)):
        d += (text[i] == "(") - (text[i] == ")")
        if not d:
            return text[start:i + 1]


def symbol(lib, name):
    f = LIB / f"{lib}.kicad_sym"
    t = f.read_text() if f.exists() else ""
    i = t.find(f'(symbol "{name}"')
    if i < 0:
        return None
    s = block(t, i)
    e = re.search(r'\(extends "([^"]+)"', s)
    return symbol(lib, e[1]) if e else s


def pins(sym):
    s = symbol(*sym.split(":")) if ":" in sym else None
    if not s:
        return {}
    return {m[2]: m[1] for m in re.finditer(r'\(pin .*?\(name "([^"]*)".*?\(number "([^"]*)"', s, re.S)}


if __name__ == "__main__":
    for ref in sys.argv[1:] or [r for r in P if r[0] in "UQDJ"]:
        lib = pins(P[ref]["sym"])
        print(f"{ref} {P[ref]['sym']}" + ("" if lib else "  ** no library symbol"))
        nets = P[ref]["nets"]
        for n in sorted(set(lib) | set(nets), key=lambda k: (len(k), k)):
            print(f"  {n:>3} {lib.get(n, '-'):<22} {nets.get(n, '(open)')}")
