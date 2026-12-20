"""Minimal GDSII record reader (no klayout).  Library use:
  recs(path) -> list of (offset, rectype, datatype, payload bytes)
  structs(recs) -> {name: (start_index, end_index)}  (BGNSTR..ENDSTR inclusive)
CLI: gdsrec.py A.gds B.gds  -> per-structure comparison of record payloads."""
import struct, sys
NAMES = {0x00:'HEADER',0x01:'BGNLIB',0x02:'LIBNAME',0x03:'UNITS',0x04:'ENDLIB',0x05:'BGNSTR',0x06:'STRNAME',
         0x07:'ENDSTR',0x08:'BOUNDARY',0x09:'PATH',0x0A:'SREF',0x0B:'AREF',0x0C:'TEXT',0x0D:'LAYER',0x0E:'DATATYPE',
         0x0F:'WIDTH',0x10:'XY',0x11:'ENDEL',0x12:'SNAME',0x13:'COLROW',0x15:'NODE',0x16:'TEXTTYPE',0x17:'PRESENTATION',
         0x19:'STRING',0x1A:'STRANS',0x1B:'MAG',0x1C:'ANGLE',0x21:'PATHTYPE',0x26:'ELFLAGS',0x2A:'NODETYPE',
         0x2B:'PROPATTR',0x2C:'PROPVALUE',0x2D:'BOX',0x2E:'BOXTYPE',0x2F:'PLEX',0x30:'BGNEXTN',0x31:'ENDEXTN',0x32:'TAPENUM'}
def recs(path):
    b = open(path, 'rb').read()
    out, i = [], 0
    while i < len(b):
        n, rt, dt = struct.unpack('>HBB', b[i:i+4])
        if n < 4: raise ValueError(f'bad record length {n} at {i}')
        out.append((i, rt, dt, b[i+4:i+n]))
        i += n
        if rt == 0x04: break
    return out
def sname(p): return p.rstrip(b'\0').decode('ascii', 'replace')
def structs(rs):
    d, cur, start = {}, None, None
    for k, (off, rt, dt, p) in enumerate(rs):
        if rt == 0x05: start = k
        elif rt == 0x06: cur = sname(p)
        elif rt == 0x07: d[cur] = (start, k); cur = None
    return d
def elements(rs, s, e):
    """element tuples (records between element start and ENDEL), skipping BGNSTR/STRNAME/ENDSTR"""
    els, curr = [], None
    for off, rt, dt, p in rs[s:e+1]:
        if rt in (0x05, 0x06, 0x07): continue
        if curr is None: curr = []
        curr.append((rt, dt, p))
        if rt == 0x11: els.append(tuple(curr)); curr = None
    return els
if __name__ == '__main__':
    A, B = recs(sys.argv[1]), recs(sys.argv[2])
    for nm, rs in (('A', A), ('B', B)):
        u = [p for _, rt, _, p in rs if rt == 0x03][0]
        import struct as S
        def r8(x):  # GDS real8
            sgn = -1 if x[0] & 0x80 else 1; ex = (x[0] & 0x7f) - 64
            m = int.from_bytes(x[1:8], 'big') / (1 << 56)
            return sgn * m * 16 ** ex
        print(nm, 'records', len(rs), 'UNITS user/db', r8(u[:8]), r8(u[8:]), 'LIBNAME', [sname(p) for _, rt, _, p in rs if rt == 0x02])
    SA, SB = structs(A), structs(B)
    print('structures A', len(SA), 'B', len(SB), 'only in A', sorted(set(SA) - set(SB))[:10], 'only in B', sorted(set(SB) - set(SA))[:10])
    ndiff = 0
    for n in sorted(set(SA) & set(SB)):
        ea, eb = elements(A, *SA[n]), elements(B, *SB[n])
        if ea != eb:
            ndiff += 1
            sa, sb = set(ea), set(eb)
            print(f'DIFF {n}: elements A {len(ea)} B {len(eb)}; only-in-A {len(sa - sb)}; only-in-B {len(sb - sa)}')
            for el in sorted(sb - sa):
                desc = [(NAMES.get(rt, hex(rt)), (struct.unpack('>' + 'i' * (len(p) // 4), p) if rt == 0x10 else (struct.unpack('>h', p)[0] if rt in (0x0D, 0x0E) else ''))) for rt, dt, p in el]
                print('   +B', desc)
            for el in sorted(sa - sb):
                desc = [(NAMES.get(rt, hex(rt)), (struct.unpack('>' + 'i' * (len(p) // 4), p) if rt == 0x10 else (struct.unpack('>h', p)[0] if rt in (0x0D, 0x0E) else ''))) for rt, dt, p in el]
                print('   -A', desc)
    print('structures with element differences:', ndiff)
    # header-level differences (timestamps etc.)
    for k, ((oa, ra, da, pa), (ob, rb, db, pb)) in enumerate(zip(A[:4], B[:4])):
        if pa != pb: print('header rec', NAMES.get(ra), 'differs')
