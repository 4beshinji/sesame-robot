"""Print a KiCad DRC report, all but the silkscreen and library warnings. python3 -I drc_list.py drc.json"""
import json
import sys

d = json.load(open(sys.argv[1]))
skip = ("silk", "lib_footprint")
for v in d["unconnected_items"] + [v for v in d["violations"] if not v["type"].startswith(skip)]:
    items = " | ".join(f"{i['description']} @{i['pos']['x'] - 100:.2f},{i['pos']['y'] - 100:.2f}"
                       for i in v["items"])
    print(v["type"], "-", v["description"][-75:], "::", items)
