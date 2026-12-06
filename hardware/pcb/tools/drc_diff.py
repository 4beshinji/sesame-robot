#!/usr/bin/env python3
"""Compare two kicad-cli DRC JSON reports: counts per type, then new and fixed items.

Items are matched by type plus the descriptions of the objects involved (positions
are left out, since lengths and positions change when copper moves). Runs on the
host; no KiCad needed.

  python3 tools/drc_diff.py before.json after.json
"""
import collections
import json
import sys


def keyed(report):
    out = collections.Counter()
    for v in report["violations"] + report.get("unconnected_items", []):
        objs = tuple(sorted(i["description"] for i in v["items"]))
        out[(v["type"], objs)] += 1
    return out


def main():
    a, b = (json.load(open(p)) for p in sys.argv[1:3])
    ka, kb = keyed(a), keyed(b)
    ta = collections.Counter(t for (t, _), n in ka.items() for _ in range(n))
    tb = collections.Counter(t for (t, _), n in kb.items() for _ in range(n))
    print(f"{'type':28} {'before':>7} {'after':>7}")
    for t in sorted(set(ta) | set(tb), key=lambda t: -max(ta[t], tb[t])):
        mark = "" if ta[t] == tb[t] else ("  +" if tb[t] > ta[t] else "  -")
        print(f"{t:28} {ta[t]:7} {tb[t]:7}{mark}")
    print(f"{'total':28} {sum(ta.values()):7} {sum(tb.values()):7}")
    new = kb - ka
    fixed = ka - kb
    print(f"\nnew ({sum(new.values())}):")
    for (t, objs), n in sorted(new.items()):
        print(f"  {t}: {' / '.join(objs)}" + (f" x{n}" if n > 1 else ""))
    print(f"\nfixed ({sum(fixed.values())}):")
    for (t, objs), n in sorted(fixed.items()):
        print(f"  {t}: {' / '.join(objs)}" + (f" x{n}" if n > 1 else ""))


if __name__ == "__main__":
    main()
