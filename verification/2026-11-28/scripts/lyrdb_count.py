#!/usr/bin/env python3
"""Count the items of KLayout report databases (.lyrdb), per category.
    python3 lyrdb_count.py <out.json> a.lyrdb [b.lyrdb ...]
run_drc.py's exit code is not the result (it exits 1 after --antenna_only / --density_only);
the item count is."""
import json
import sys
import xml.etree.ElementTree as ET
from collections import Counter

out = {}
for path in sys.argv[2:]:
    root = ET.parse(path).getroot()
    cats = [c.findtext("name") for c in root.iter("category")]
    items = Counter()
    for it in root.iter("item"):
        items[(it.findtext("category") or "").strip("'")] += 1
    out[path] = {"categories": len(cats), "items_total": sum(items.values()),
                 "items_by_category": dict(items.most_common())}
    print(f"{path}: {len(cats)} categories, {sum(items.values())} items",
          dict(items.most_common(8)) if items else "")
json.dump(out, open(sys.argv[1], "w"), indent=1)
