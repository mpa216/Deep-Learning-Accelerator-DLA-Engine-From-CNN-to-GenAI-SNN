"""Lane C, supporting note for C2: HOW do the SRAM structures in the A56 GDS differ from upstream at the
record level (C2 proved the geometry is identical)?  Pure python, no KLayout.
Usage: python3 -I c2b_record_level.py UPSTREAM_SRAM.gds A56.gds
For every structure of UPSTREAM: same-named structure in A56; elements compared (a) in order, byte for
byte, (b) as multisets (order ignored), (c) as multisets after dropping ELFLAGS/PLEX/property records.
(d) as multisets after dropping identity STRANS records and putting every BOUNDARY's vertex list in a
canonical cyclic order (KLayout's writer omits identity STRANS and writes polygons in its own vertex order).
Also lists which record types occur only on one side."""
import struct, sys
from collections import Counter

NAMES = {0x08: 'BOUNDARY', 0x09: 'PATH', 0x0A: 'SREF', 0x0B: 'AREF', 0x0C: 'TEXT', 0x0D: 'LAYER', 0x0E: 'DATATYPE',
         0x0F: 'WIDTH', 0x10: 'XY', 0x11: 'ENDEL', 0x12: 'SNAME', 0x13: 'COLROW', 0x16: 'TEXTTYPE', 0x17: 'PRESENTATION',
         0x19: 'STRING', 0x1A: 'STRANS', 0x1B: 'MAG', 0x1C: 'ANGLE', 0x21: 'PATHTYPE', 0x26: 'ELFLAGS', 0x15: 'NODE',
         0x2A: 'NODETYPE', 0x2B: 'PROPATTR', 0x2C: 'PROPVALUE', 0x2D: 'BOX', 0x2E: 'BOXTYPE', 0x2F: 'PLEX',
         0x05: 'BGNSTR', 0x06: 'STRNAME', 0x07: 'ENDSTR'}


def structures(path):
    b = open(path, 'rb').read()
    out, i, cur, els, el, bgn = {}, 0, None, None, None, None
    while i < len(b):
        n, rt, dt = struct.unpack('>HBB', b[i:i + 4])
        p = b[i + 4:i + n]
        i += n
        if rt == 0x05:
            els, bgn = [], p
        elif rt == 0x06:
            cur = p.rstrip(b'\0').decode('ascii', 'replace')
        elif rt == 0x07:
            out[cur] = (bgn, els); cur = None
        elif rt == 0x04:
            break
        elif cur is not None:
            if el is None:
                el = []
            el.append((rt, dt, p))
            if rt == 0x11:
                els.append(tuple(el)); el = None
    return out


U, A = structures(sys.argv[1]), structures(sys.argv[2])
same_order = same_multiset = same_stripped = same_norm = differ = missing = 0
rt_u, rt_a = Counter(), Counter()
bgn_same = 0
STRIP = {0x26, 0x2F, 0x2B, 0x2C}   # ELFLAGS, PLEX, PROPATTR, PROPVALUE
examples = []


def canon(el):
    out = []
    for rt, dt, p in el:
        if rt == 0x1A and p == b'\x00\x00':
            continue                                   # identity STRANS
        if rt == 0x10 and el[0][0] == 0x08:              # BOUNDARY vertex list -> canonical cyclic order
            v = struct.unpack('>' + 'i' * (len(p) // 4), p)
            pts = [(v[i], v[i + 1]) for i in range(0, len(v), 2)]
            if pts[0] == pts[-1]:
                pts = pts[:-1]
            cands = []
            for seq in (pts, pts[::-1]):
                for k in range(len(seq)):
                    cands.append(tuple(seq[k:] + seq[:k]))
            p = repr(min(cands)).encode()
        out.append((rt, dt, p))
    return tuple(out)


for name, (bu, eu) in U.items():
    if name not in A:
        missing += 1
        continue
    ba, ea = A[name]
    bgn_same += bu == ba
    for e in eu:
        for rt, _, _ in e: rt_u[rt] += 1
    for e in ea:
        for rt, _, _ in e: rt_a[rt] += 1
    if eu == ea:
        same_order += 1
    elif Counter(eu) == Counter(ea):
        same_multiset += 1
    elif Counter(tuple(r for r in e if r[0] not in STRIP) for e in eu) == Counter(tuple(r for r in e if r[0] not in STRIP) for e in ea):
        same_stripped += 1
    elif Counter(canon(e) for e in eu) == Counter(canon(e) for e in ea):
        same_norm += 1
    else:
        differ += 1
        if len(examples) < 5:
            examples.append((name, len(eu), len(ea)))
print('UPSTREAM structures %d, A56 structures %d, upstream structures missing in A56: %d' % (len(U), len(A), missing))
print('  element lists identical byte for byte, same order : %d' % same_order)
print('  identical elements, different order               : %d' % same_multiset)
print('  identical after dropping ELFLAGS/PLEX/properties   : %d' % same_stripped)
print('  identical after dropping identity STRANS + canonical polygon vertex order: %d' % same_norm)
print('  different element encodings otherwise              : %d   examples (name, #el upstream, #el A56): %s' % (differ, examples))
print('  BGNSTR time stamps identical: %d of %d' % (bgn_same, len(U) - missing))
print('record types in these structures, upstream vs A56 (count):')
for rt in sorted(set(rt_u) | set(rt_a)):
    if rt_u[rt] != rt_a[rt]:
        print('   %-12s upstream %8d   A56 %8d' % (NAMES.get(rt, hex(rt)), rt_u[rt], rt_a[rt]))
print('   (record types with equal counts are not listed)')
