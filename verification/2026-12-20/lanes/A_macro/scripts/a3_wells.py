"""A3: N-well island connectivity, orig vs fix (flattened macro), and N-taps of the wells holding the
4 PCOMP shapes that LU.4c_LV flagged in the original macro.
Usage: python3 a3_wells.py ORIG.gds FIX.gds TOPCELL"""
import sys, math, klayout.db as kdb
orig_p, fix_p, top = sys.argv[1:4]
A = kdb.Layout(); A.read(orig_p); B = kdb.Layout(); B.read(fix_p)
dbu = B.dbu; um = lambda v: int(round(v / dbu))
def L(ly, l, d=0):
    li = ly.find_layer(l, d)
    return kdb.Region(ly.cell(top).begin_shapes_rec(li)) if li is not None else kdb.Region()
TR = kdb.DCplxTrans(1, 0, False, 101.825, 17.42)          # ypredec1 placement (A1)
rects = [kdb.DBox(*r).transformed(TR).to_itype(dbu) for r in
         [(20.2, 19.605, 43.245, 20.99), (20.2, 22.585, 43.245, 23.92)]]
R = kdb.Region(rects)
res = {}
for nm, ly in (('orig', A), ('fix', B)):
    NW = L(ly, 21).merged(); DNW = L(ly, 12); COMP = L(ly, 22); NP = L(ly, 32); PP = L(ly, 31); DG = L(ly, 55)
    ntap = (COMP & NP) & NW
    res[nm] = dict(NW=NW, ntap=ntap, COMP=COMP, NP=NP, PP=PP, DNW=DNW, DG=DG)
    print('%s: merged NWELL islands %d (NWELL-DNWELL islands %d), N-taps (COMP&NPLUS&NWELL) %d, total NWELL area %.4f um2'
          % (nm, NW.count(), (NW - DNW).merged().count(), ntap.merged().count(), NW.area() * dbu * dbu))
NWo, NWf = res['orig']['NW'], res['fix']['NW']
# islands touching each added rectangle
for i, r in enumerate(rects):
    rr = kdb.Region(r)
    io = NWo.interacting(rr); i_f = NWf.interacting(rr)
    print('rect %d %s: orig islands touching it %d; fix islands containing it %d'
          % (i + 1, r.to_dtype(dbu), io.count(), i_f.count()))
    for p in io.each():
        print('     orig island bbox', p.bbox().to_dtype(dbu), 'area %.3f um2' % (p.area() * dbu * dbu),
              '| touches rect on %d separate place(s)' % (kdb.Region(p) & rr.sized(1)).merged().count())
host = NWf.interacting(R)
print('fix islands holding the 2 added rects: %d' % host.count())
for p in host.each():
    inside = NWo.interacting(kdb.Region(p))
    print('   fix island bbox %s area %.3f um2; orig islands inside it: %d (areas %s)'
          % (p.bbox().to_dtype(dbu), p.area() * dbu * dbu, inside.count(),
             ['%.3f' % (q.area() * dbu * dbu) for q in inside.each()]))
    so = kdb.Region(p) - NWo.interacting(kdb.Region(p))
    print('   fix island minus that orig island = %d polys, area %.5f um2 (should equal the added area 62.56778)'
          % (so.count(), so.area() * dbu * dbu))
    print('   N-taps in the island: orig %d, fix %d'
          % (res['orig']['ntap'].merged().interacting(inside).count(),
             res['fix']['ntap'].merged().interacting(kdb.Region(p)).count()))
# all other islands identical?
oth_o = NWo.not_interacting(R); oth_f = NWf.not_interacting(R)
x = oth_o ^ oth_f
print('islands not touching the rects: orig %d, fix %d; XOR of these sets: %d polys (0 = identical)'
      % (oth_o.count(), oth_f.count(), x.count()))
# the 4 PCOMP flagged in the original (same algorithm as lucheck2.py, orig macro)
o = res['orig']
nw = (o['NW'] - o['DNW']).merged(); ncomp = o['COMP'] & o['NP']; pcomp = o['COMP'] & o['PP']
pdiff = (pcomp & nw) - o['DG']; ncomp_psub = ncomp - o['NW'] - o['DNW']
nw_c = nw.interacting(ncomp_psub.sized(um(0.999)))
n, rs = 16, um(0.25)
disk = kdb.Polygon([kdb.Point(int(round(rs * math.cos(2 * math.pi * (k + 0.5) / n))),
                              int(round(rs * math.sin(2 * math.pi * (k + 0.5) / n)))) for k in range(n)])
cover = ((ncomp & nw) & nw_c).merged()
for _ in range(60):
    cover = (cover.minkowski_sum(disk) & nw_c).merged()
viol = (pdiff & nw_c).edges().outside_part(cover)
flag = (pdiff & nw_c).interacting(viol)
print('\nlucheck2-equivalent on orig: %d violating edge pieces on %d PCOMP shapes' % (viol.count(), flag.count()))
for p in sorted(flag.each(), key=lambda p: (p.bbox().bottom, p.bbox().left)):
    pr = kdb.Region(p)
    line = '   PCOMP %-34s' % p.bbox().to_dtype(dbu)
    for nm in ('orig', 'fix'):
        well = res[nm]['NW'].interacting(pr)
        nt = res[nm]['ntap'].merged().interacting(well)
        line += ' | %s: well bbox %s, N-taps in well %d' % (nm, well.bbox().to_dtype(dbu), nt.count())
    print(line)
open('a3_flagged_pcomp.txt', 'w').write('\n'.join('%d %d %d %d' % (p.bbox().left, p.bbox().bottom, p.bbox().right, p.bbox().top)
                                                  for p in flag.each()) + '\n')
