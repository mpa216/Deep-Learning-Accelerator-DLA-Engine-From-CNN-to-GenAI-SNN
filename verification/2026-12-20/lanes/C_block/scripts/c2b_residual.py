"""Lane C helper: for structures whose encodings still differ after c2b normalisation, show the
residual element differences (first N structures).  Usage: python3 -I c2b_residual.py UP.gds A56.gds [N]"""
import sys, os, struct, runpy
from collections import Counter
sys.argv, keep = sys.argv[:3], sys.argv
mod = runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'c2b_record_level.py'), run_name='c2b')
U, A, canon, NAMES = mod['U'], mod['A'], mod['canon'], mod['NAMES']
N = int(keep[3]) if len(keep) > 3 else 3
kinds = Counter(); shown = 0
for name, (bu, eu) in U.items():
    cu, ca = Counter(canon(e) for e in eu), Counter(canon(e) for e in A[name][1])
    if cu == ca:
        continue
    ou, oa = cu - ca, ca - cu
    for e in list(ou) + list(oa):
        kinds[NAMES.get(e[0][0], hex(e[0][0]))] += 1
    if shown < N:
        shown += 1
        print('== %s: %d element(s) only upstream, %d only A56' % (name, sum(ou.values()), sum(oa.values())))
        for tag, side in (('UP ', ou), ('A56', oa)):
            for e in list(side)[:2]:
                print('   %s %s' % (tag, ' '.join('%s=%s' % (NAMES.get(rt, hex(rt)), (struct.unpack('>' + 'i' * (len(p) // 4), p) if rt == 0x10 and not p.startswith(b'(') else (p.decode() if rt == 0x10 else p.hex()))) for rt, dt, p in e)[:300]))
print('\nresidual differing elements by element type (both sides):', dict(kinds))


def canon2(e):
    """canon() plus: TEXT without its MAG record (KLayout keeps text size in integer dbu, so a size like
    0.11625 um is written back as 0.116 um), AREF reduced to its set of placements (same array,
    possibly anchored at the other end with a negative pitch)."""
    c = list(canon(e))
    if c[0][0] == 0x0C:
        c = [r for r in c if r[0] != 0x1B]
    if c[0][0] == 0x0B:
        cr = [r for r in c if r[0] == 0x13][0][2]
        ncol, nrow = struct.unpack('>hh', cr)
        xy = [r for r in c if r[0] == 0x10][0][2]
        v = struct.unpack('>6i', xy)
        o, ce, re_ = (v[0], v[1]), (v[2], v[3]), (v[4], v[5])
        dc = ((ce[0] - o[0]) // ncol, (ce[1] - o[1]) // ncol)
        dr = ((re_[0] - o[0]) // nrow, (re_[1] - o[1]) // nrow)
        pts = sorted((o[0] + i * dc[0] + j * dr[0], o[1] + i * dc[1] + j * dr[1]) for i in range(ncol) for j in range(nrow))
        c = [r for r in c if r[0] not in (0x10, 0x13)] + [(0x10, 0, repr(pts).encode())]
    return tuple(c)


full = 0
for name, (bu, eu) in U.items():
    full += Counter(canon2(e) for e in eu) == Counter(canon2(e) for e in A[name][1])
print('structures identical after also ignoring TEXT MAG and reducing AREFs to their placements: %d of %d' % (full, len(U)))
