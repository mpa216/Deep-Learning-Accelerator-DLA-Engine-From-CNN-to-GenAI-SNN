import sys, klayout.db as kdb

chip_gds, lyrdb = sys.argv[1], sys.argv[2]
ly = kdb.Layout(); ly.read(chip_gds)
top = ly.top_cell()
dbu = ly.dbu
print("top:", top.name, "dbu", dbu, "bbox", top.dbbox())
print("top-level instances:")
a56 = None
lvs = ly.cell("SSCS_2026_09_lvs")
for inst in lvs.each_inst():
    c = ly.cell(inst.cell_index)
    print("  %-40s %s  bbox=%s" % (c.name, inst.dcplx_trans, inst.dbbox()))
    if "dla_engine_chip" in c.name or c.name.startswith("A56"):
        a56 = inst

import xml.etree.ElementTree as ET, re
edges = []
for item in ET.parse(lyrdb).getroot().iter('item'):
    if "LU.4c" not in item.findtext('category'):
        continue
    for v in item.iter('value'):
        m = re.match(r"edge: \(([-\d.]+),([-\d.]+);([-\d.]+),([-\d.]+)\)", v.text)
        if m:
            x1,y1,x2,y2 = map(float, m.groups())
            edges.append(kdb.DEdge(x1,y1,x2,y2))
print("LU edges:", len(edges))
bb = kdb.DBox()
for e in edges:
    bb += e.bbox()
print("error bbox (chip):", bb)

if a56 is None:
    print("A56 instance not found"); sys.exit(1)
cell = ly.cell(a56.cell_index)
t = a56.dcplx_trans
ti = t.inverted()
print("A56 cell:", cell.name, "trans", t, "cell bbox (local)", cell.dbbox())
lbb = ti * bb
print("error bbox (A56-local):", lbb)
for e in edges:
    print("   local edge", ti * e)

# Instances (any depth) of A56 overlapping the error box grown by 20 um
win = lbb.enlarged(20, 20)
print("instances under A56 overlapping", win)
it = cell.begin_instances_rec_overlapping(win)
rows = []
while not it.at_end():
    ic = it.inst_cell()
    dt = it.dtrans() * it.inst_dtrans()
    ibox = dt * ic.dbbox()
    rows.append((round(ibox.bottom,3), round(ibox.left,3), ic.name, it.cell().name, str(dt), str(ibox)))
    it.next()
rows.sort()
for r in rows:
    print("  %-48s in %-22s at %-28s box=%s" % (r[2], r[3], r[4], r[5]))
print("count", len(rows))
