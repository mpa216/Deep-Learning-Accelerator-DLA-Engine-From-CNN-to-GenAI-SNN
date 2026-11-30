# KLayout batch script: facts about the organizers' secondary-ESD GDS cells.
#   klayout -b -r esd_gds_facts.py -rd files="a.gds,b.gds"
# Prints: top cells, bbox (um), per-layer shape counts / area, text labels with layer and position.
import pya

files = [f for f in files.split(",") if f]  # noqa: F821  (set by -rd)
for path in files:
    ly = pya.Layout()
    ly.read(path)
    print("=" * 100)
    print("FILE", path, "dbu", ly.dbu)
    tops = [c for c in ly.top_cells()]
    print("TOP CELLS", [c.name for c in tops])
    print("ALL CELLS", sorted(c.name for c in ly.each_cell()))
    for top in tops:
        bb = top.dbbox()
        print("TOP", top.name, "bbox um: (%.3f, %.3f) - (%.3f, %.3f)  size %.3f x %.3f" % (
            bb.left, bb.bottom, bb.right, bb.top, bb.width(), bb.height()))
        for li in ly.layer_indexes():
            info = ly.get_info(li)
            reg = pya.Region(top.begin_shapes_rec(li))
            n = reg.count()
            texts = []
            it = top.begin_shapes_rec(li)
            while not it.at_end():
                sh = it.shape()
                if sh.is_text():
                    t = sh.text.transformed(it.trans())
                    texts.append("%s@(%.2f,%.2f)" % (t.string, t.x * ly.dbu, t.y * ly.dbu))
                it.next()
            if n or texts:
                area = reg.merged().area() * ly.dbu * ly.dbu
                print("  layer %3d/%-3d  polys %5d  merged area %10.1f um2  %s" % (
                    info.layer, info.datatype, n, area, ("TEXT " + " ".join(texts[:12])) if texts else ""))
