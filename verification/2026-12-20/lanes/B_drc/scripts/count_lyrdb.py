#!/usr/bin/env python3
"""Lane B: count DRC items per category in one or two KLayout .lyrdb files.

usage: python3 count_lyrdb.py A.lyrdb [B.lyrdb] [--json out.json]

For each file: number of categories, total items, items per category (only non-zero
categories are listed).  With two files: per-category delta (B - A) and, for every
category whose count differs, the items of B that are not in A, with their cell and
their bounding box in that cell's coordinates and, when the item's cell is placed in
the top cell, in top-cell coordinates (all placements; um).

Uses klayout.rdb (the report-database API), so nested categories and hierarchical
(deep-mode) item cells are handled the way KLayout itself reads them.
"""
import json
import sys

import klayout.db as kdb
import klayout.rdb as rdb


def load(path):
    db = rdb.ReportDatabase("")
    db.load(path)
    return db


def cat_path(cat):
    names = []
    c = cat
    while c is not None:
        names.append(c.name())
        c = c.parent()
    return ".".join(reversed(names))


def all_categories(db):
    out = []

    def walk(c):
        out.append(c)
        for s in c.each_sub_category():
            walk(s)

    for c in db.each_category():
        walk(c)
    return out


def value_bbox(v):
    if v.is_box():
        return v.box()
    if v.is_polygon():
        return v.polygon().bbox()
    if v.is_edge():
        e = v.edge()
        return kdb.DBox(e.p1, e.p2)
    if v.is_edge_pair():
        ep = v.edge_pair()
        return ep.bbox()
    if v.is_path():
        return v.path().bbox()
    if v.is_text():
        return v.text().bbox()
    return None


def item_signature(db, it):
    cell = db.cell_by_id(it.cell_id())
    vals = []
    for v in it.each_value():
        vals.append(v.to_s())
    return (cell.name() if cell else "?", tuple(sorted(vals)))


def to_top(db, cell, box, top_name, depth=0):
    """Return list of boxes of `box` (in `cell` coords) transformed to the top cell."""
    if cell is None or box is None:
        return []
    if cell.name() == top_name or depth > 20:
        return [box]
    res = []
    refs = list(cell.each_reference())
    for r in refs:
        parent = db.cell_by_id(r.parent_cell_id())
        t = r.trans()
        res += to_top(db, parent, box.transformed(t), top_name, depth + 1)
    return res


def summarize(path):
    db = load(path)
    cats = all_categories(db)
    counts = {}
    for c in cats:
        n = c.num_items()
        # num_items of a parent includes its children; count leaves + own items
        if len(list(c.each_sub_category())) == 0:
            counts[cat_path(c)] = n
    total = sum(counts.values())
    return db, cats, counts, total


def main():
    args = [a for a in sys.argv[1:]]
    jout = None
    if "--json" in args:
        i = args.index("--json")
        jout = args[i + 1]
        del args[i:i + 2]
    results = {}
    dbs = []
    for p in args:
        db, cats, counts, total = summarize(p)
        dbs.append((p, db, counts))
        nz = {k: v for k, v in sorted(counts.items()) if v}
        results[p] = {"top_cell": db.top_cell_name, "categories": len(counts),
                      "items_total": total, "items_by_category": nz}
        print(f"{p}\n  top={db.top_cell_name} categories={len(counts)} items_total={total}")
        for k, v in nz.items():
            print(f"    {k}: {v}")
    if len(dbs) == 2:
        (pa, dba, ca), (pb, dbb, cb) = dbs
        keys = sorted(set(ca) | set(cb))
        delta = {k: cb.get(k, 0) - ca.get(k, 0) for k in keys}
        nzd = {k: d for k, d in delta.items() if d}
        only_a = sorted(set(ca) - set(cb))
        only_b = sorted(set(cb) - set(ca))
        print(f"DELTA (B - A): categories A={len(ca)} B={len(cb)}; "
              f"categories only in A={only_a} only in B={only_b}")
        print(f"  non-zero deltas: {nzd if nzd else 'none'}")
        results["delta"] = {"nonzero": nzd, "categories_only_in_A": only_a,
                            "categories_only_in_B": only_b}
        new_items = []
        for k in nzd:
            def items_of(db, name):
                out = []
                for c in all_categories(db):
                    if cat_path(c) == name:
                        for it in db.each_item_per_category(c.rdb_id()):
                            out.append(it)
                return out
            sig_a = {item_signature(dba, it) for it in items_of(dba, k)}
            for it in items_of(dbb, k):
                s = item_signature(dbb, it)
                if s in sig_a:
                    continue
                cell = dbb.cell_by_id(it.cell_id())
                for v in it.each_value():
                    bb = value_bbox(v)
                    tops = to_top(dbb, cell, bb, dbb.top_cell_name)
                    rec = {"category": k, "cell": cell.name() if cell else "?",
                           "value": v.to_s()[:200], "bbox_cell": str(bb),
                           "bbox_top": [str(b) for b in tops]}
                    new_items.append(rec)
                    print("  NEW", json.dumps(rec))
        results["delta"]["new_items_in_B"] = new_items
    if jout:
        with open(jout, "w") as f:
            json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
