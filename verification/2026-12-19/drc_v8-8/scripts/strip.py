import sys, klayout.db as kdb
gds, cellname = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = map(float, sys.argv[3:7])
ly = kdb.Layout(); ly.read(gds)
cell = ly.cell(cellname)
box = kdb.DBox(x0, y0, x1, y1)
for li in ly.layer_indexes():
    info = ly.get_info(li)
    it = cell.begin_shapes_rec_touching(li, box)
    rows = []
    while not it.at_end():
        sh = it.shape()
        if sh.is_text():
            rows.append("text '%s' in %s" % (sh.text_string, ly.cell(it.cell_index()).name))
        else:
            p = sh.dpolygon.transformed(it.dtrans()) if (sh.is_polygon() or sh.is_box() or sh.is_path()) else None
            rows.append("%s  from %s" % (p.bbox() if p else sh, ly.cell(it.cell_index()).name))
        it.next()
    if rows:
        print("== layer", info, len(rows))
        for r in rows[:12]:
            print("    ", r)
