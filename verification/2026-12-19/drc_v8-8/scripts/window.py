"""List the shapes, per layer and per source cell, inside a chip-coordinate window
of the full-chip GDS, so the SRAM's own geometry can be told apart from what the
A56 top level or the organizers' fill cells add there."""
import sys, klayout.db as kdb
gds = sys.argv[1]
x0, y0, x1, y1 = map(float, sys.argv[2:6])
ly = kdb.Layout(); ly.read(gds)
top = ly.top_cell()
win = kdb.DBox(x0, y0, x1, y1)
stats = {}
for li in ly.layer_indexes():
    info = ly.get_info(li)
    it = top.begin_shapes_rec_touching(li, win)
    while not it.at_end():
        # first-level cell below the top (fill cell or the chip cell) and leaf cell
        path = [ly.cell(e.cell_inst().cell_index).name for e in it.path()]
        src = path[0] if path else top.name
        if len(path) > 1:
            src = path[0] + "/" + path[1]
        leaf = ly.cell(it.cell_index()).name
        key = (str(info), src if not src.startswith("SSCS_2026_09_lvs/A56") else "A56:" + leaf[:40])
        stats[key] = stats.get(key, 0) + 1
        it.next()
for k in sorted(stats):
    print("%-10s %-60s %d" % (k[0], k[1], stats[k]))
