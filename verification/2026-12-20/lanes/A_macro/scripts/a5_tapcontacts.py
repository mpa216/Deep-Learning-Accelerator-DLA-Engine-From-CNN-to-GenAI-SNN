"""A5 side check: are the N-taps (COMP & NPLUS inside NWELL) contacted (CONTACT 33/0 inside the tap)?
Lists uncontacted taps and checks the taps that set the distances reported in A5.
Usage: python3 a5_tapcontacts.py GDS TOP"""
import sys, klayout.db as kdb
gds, top = sys.argv[1:3]
ly = kdb.Layout(); ly.read(gds); t = ly.cell(top); dbu = ly.dbu
L = lambda l: kdb.Region(t.begin_shapes_rec(ly.find_layer(l, 0)))
NW, COMP, NP, CO, M1 = L(21).merged(), L(22), L(32), L(33), L(34)
ntap = (COMP & NP & NW).merged()
unc = ntap.not_interacting(CO & ntap)
print('%s: N-taps %d, with >=1 CONTACT inside %d, without %d' % (gds.split('/')[-1], ntap.count(), ntap.count() - unc.count(), unc.count()))
for p in list(unc.each())[:10]: print('   uncontacted tap', p.bbox().to_dtype(dbu), 'area %.3f' % (p.area() * dbu * dbu))
for b in [(122.0, 38.925, 144.965, 39.485), (12.945, 66.935, 13.965, 67.295)]:
    r = kdb.Region(kdb.DBox(*b).to_itype(dbu))
    tp = ntap.interacting(r)
    print('tap near %s: %d tap polygon(s), contacts inside: %d' % (b, tp.count(), (CO & tp).merged().count()))
