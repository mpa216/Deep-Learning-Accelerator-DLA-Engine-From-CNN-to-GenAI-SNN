"""x0_probe.py GDS CELL : independent probe of the N-well island that holds the ypredec1 tap strip.
Prints the island polygon(s), its N-taps, its PCOMP shapes, and nearby layers (SRAM-local um)."""
import sys, klayout.db as kdb
gds, cellname = sys.argv[1], sys.argv[2]
ly = kdb.Layout(); ly.read(gds); top = ly.cell(cellname); dbu = ly.dbu
def R(l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(top.begin_shapes_rec(li)) if li is not None else kdb.Region()
NW, DNW, COMP, NP, PP, DG, LVPW, NAT = R(21), R(12), R(22), R(32), R(31), R(55), R(204), R(5)
nw = NW.merged()
probe = kdb.Region(kdb.Box(int(133.5/dbu), int(39.1/dbu), int(133.6/dbu), int(39.2/dbu)))
isl = nw.interacting(probe)
print("island count:", isl.count())
for p in isl.each():
    print("island bbox", p.bbox().to_dtype(dbu), "area um2 %.4f" % (p.area()*dbu*dbu), "holes", p.holes(), "npts", p.num_points())
    print("island hull pts:", [ (round(q.x*dbu,3), round(q.y*dbu,3)) for q in p.each_point_hull()])
ntap = (COMP & NP) & isl
print("ntaps in island:", ntap.count())
for p in ntap.merged().each(): print("  ntap", p.bbox().to_dtype(dbu))
pc = (COMP & PP) & isl
print("PCOMP in island:", pc.merged().count())
for p in sorted(pc.merged().each(), key=lambda p:(p.bbox().left,p.bbox().bottom)): print("  pcomp", p.bbox().to_dtype(dbu), "rect" if p.is_box() else "poly")
win = kdb.Region(isl.bbox().enlarged(int(5/dbu)))
for name, reg in (("DNWELL",DNW),("DUALGATE",DG),("LVPWELL",LVPW),("NAT",NAT)):
    print(name, "in island bbox+5um:", (reg & win).count(), "| whole cell:", reg.count())
ncps = (COMP & NP) - NW
print("NCOMP outside NW within island bbox+5:", (ncps & win).count(), " min dist to island (um):",
      min([e.distance(0) for e in []] or [None]))
ec = isl.separation_check(ncps & win, int(5/dbu), False, kdb.Region.Euclidian)
print("NW island to NCOMP-outside-NW pairs closer than 5 um:", ec.count(),
      "min %.3f" % (min(ep.distance() for ep in ec.each())*dbu) if ec.count() else "")
