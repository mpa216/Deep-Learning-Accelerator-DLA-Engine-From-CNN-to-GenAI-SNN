"""Lane C, check C0 (supporting C1/C3): byte-level relation between two GDS files.
Proves that TEST = REF with one contiguous block of bytes inserted, and decodes that block.
Pure python, no KLayout.  Usage: python3 -I c0_bytes.py REF.gds TEST.gds
Prints: sizes, sha256, the insertion offset, which GDS structure the offset falls in (and whether it is
exactly at that structure's ENDSTR record), and every record of the inserted block (BOUNDARY / LAYER /
DATATYPE / XY in um / ENDEL)."""
import sys, struct, hashlib

ref_path, test_path = sys.argv[1], sys.argv[2]
A, B = open(ref_path, 'rb').read(), open(test_path, 'rb').read()
print('REF ', ref_path, len(A), 'bytes sha256', hashlib.sha256(A).hexdigest())
print('TEST', test_path, len(B), 'bytes sha256', hashlib.sha256(B).hexdigest())

def records(buf):
    out, i = [], 0
    while i < len(buf):
        n, rt, dt = struct.unpack('>HBB', buf[i:i + 4])
        if n < 4:
            raise ValueError('bad record length %d at %d' % (n, i))
        out.append((i, n, rt, dt, buf[i + 4:i + n]))
        i += n
        if rt == 0x04:
            break
    return out

def real8(x):
    s = -1 if x[0] & 0x80 else 1
    e = (x[0] & 0x7f) - 64
    return s * int.from_bytes(x[1:8], 'big') / (1 << 56) * 16 ** e

RA = records(A)
units = [p for _, _, rt, _, p in RA if rt == 0x03][0]
dbu_um = real8(units[8:]) / 1e-6       # database unit in um
print('REF records', len(RA), '; database unit = %.6g um' % dbu_um)

# common prefix / suffix
p = 0
lim = min(len(A), len(B))
while p < lim and A[p] == B[p]:
    p += 1
s = 0
while s < lim and A[len(A) - 1 - s] == B[len(B) - 1 - s]:
    s += 1
ins = len(B) - len(A)
print('common prefix', p, 'bytes; common suffix', s, 'bytes; size difference', ins, 'bytes')
pure_insertion = ins > 0 and p + s >= len(A)
print('TEST == REF with one contiguous insertion:', pure_insertion)
if not pure_insertion:
    sys.exit(1)

# the insertion offset is ambiguous within [len(A)-s, p]; pick the record boundary in that window
lo, hi = len(A) - s, p
cands = [off for off, n, rt, dt, pl in RA if lo <= off <= hi]
print('record boundaries inside the ambiguity window [%d, %d]: %s' % (lo, hi, cands))
valid = [off for off in cands if A[:off] + B[off:off + ins] + A[off:] == B]
print('record-aligned offsets that reproduce TEST exactly:', valid)
if not valid:
    print('no record-aligned insertion offset found'); sys.exit(1)
# prefer the offset at which the inserted block consists of whole elements (starts with an element
# record such as BOUNDARY, ends with ENDEL); the other valid offsets are the same insertion, rotated
whole = [off for off in valid if B[off + 2] in (0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x15, 0x2D) and B[off + ins - 2] == 0x11]
off = whole[0] if whole else valid[0]
blob = B[off:off + ins]
print('insertion offset', off, '(record-aligned, whole elements: %s; verified REF[:off] + blob + REF[off:] == TEST)' % bool(whole))

# which structure, and is it the ENDSTR of that structure?
cur, rec_at = None, None
for o, n, rt, dt, pl in RA:
    if rt == 0x06:
        cur = pl.rstrip(b'\0').decode('ascii', 'replace')
    if o == off:
        rec_at = (rt, cur)
        break
names = {0x07: 'ENDSTR', 0x08: 'BOUNDARY', 0x0A: 'SREF', 0x0B: 'AREF', 0x0C: 'TEXT', 0x09: 'PATH'}
print('record at the insertion offset in REF: %s, inside structure %s' % (names.get(rec_at[0], hex(rec_at[0])), rec_at[1]))

NAMES = {0x08: 'BOUNDARY', 0x0D: 'LAYER', 0x0E: 'DATATYPE', 0x10: 'XY', 0x11: 'ENDEL', 0x26: 'ELFLAGS', 0x2B: 'PROPATTR', 0x2C: 'PROPVALUE', 0x15: 'NODE', 0x2D: 'BOX', 0x0A: 'SREF', 0x0B: 'AREF', 0x0C: 'TEXT', 0x09: 'PATH'}
print('inserted block, %d bytes:' % len(blob))
nb = 0
for o, n, rt, dt, pl in records(blob + b'\x00\x04\x04\x00'):  # sentinel ENDLIB so the reader stops cleanly
    if o >= len(blob):
        break
    if rt == 0x08:
        nb += 1
    if rt == 0x10:
        xy = struct.unpack('>' + 'i' * (len(pl) // 4), pl)
        pts = [(xy[i] * dbu_um, xy[i + 1] * dbu_um) for i in range(0, len(xy), 2)]
        xs, ys = [q[0] for q in pts], [q[1] for q in pts]
        rect = len(pts) == 5 and pts[0] == pts[-1] and len(set(xs)) == 2 and len(set(ys)) == 2
        print('   XY %s  -> %s box (%.3f,%.3f)-(%.3f,%.3f)' % (['(%.3f,%.3f)' % q for q in pts], 'axis-aligned rectangle' if rect else 'NOT a plain rectangle', min(xs), min(ys), max(xs), max(ys)))
    elif rt in (0x0D, 0x0E):
        print('   %s %d' % (NAMES[rt], struct.unpack('>h', pl)[0]))
    else:
        print('   %s' % NAMES.get(rt, hex(rt)))
print('BOUNDARY elements in the inserted block:', nb)
