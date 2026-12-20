"""x5_bytes.py OLD.gds NEW.gds : own GDSII record walk (no shared helper). Checks that NEW = OLD with ONE contiguous
block inserted, decodes the inserted records, names the enclosing structure and the record that follows."""
import sys, struct, hashlib
RN = {0x00:'HEADER',0x01:'BGNLIB',0x02:'LIBNAME',0x03:'UNITS',0x04:'ENDLIB',0x05:'BGNSTR',0x06:'STRNAME',0x07:'ENDSTR',
      0x08:'BOUNDARY',0x09:'PATH',0x0A:'SREF',0x0B:'AREF',0x0C:'TEXT',0x0D:'LAYER',0x0E:'DATATYPE',0x0F:'WIDTH',0x10:'XY',
      0x11:'ENDEL',0x12:'SNAME',0x13:'COLROW',0x16:'TEXTTYPE',0x17:'PRESENTATION',0x19:'STRING',0x1A:'STRANS',0x1B:'MAG',
      0x1C:'ANGLE',0x21:'PATHTYPE',0x26:'ELFLAGS',0x2A:'NODETYPE',0x2B:'PROPATTR',0x2C:'PROPVALUE',0x2D:'BOX',0x2E:'BOXTYPE',0x2F:'PLEX'}
def records(b):
    off = 0
    while off < len(b):
        ln, rt, dt = struct.unpack('>HBB', b[off:off+4])
        if ln < 4: raise SystemExit(f"bad record length {ln} at {off}")
        yield off, ln, rt, dt, b[off+4:off+ln]
        off += ln
        if rt == 0x04: break
old, new = open(sys.argv[1], 'rb').read(), open(sys.argv[2], 'rb').read()
print(f"old {sys.argv[1]} {len(old)} B sha256 {hashlib.sha256(old).hexdigest()[:16]}")
print(f"new {sys.argv[2]} {len(new)} B sha256 {hashlib.sha256(new).hexdigest()[:16]}")
k = len(new) - len(old)
# first differing byte
i = 0
n = min(len(old), len(new))
while i < n and old[i] == new[i]: i += 1
# longest common suffix
j = 0
while j < n - i and old[len(old)-1-j] == new[len(new)-1-j]: j += 1
print(f"size delta {k:+d} B; common prefix {i} B; common suffix {j} B")
pure = (k > 0 and i + j >= len(old) and new[:i] == old[:i] and new[len(new)-j:] == old[len(old)-j:])
# make the insertion record-aligned: find the record boundary in NEW at/just before i
bounds = [o for o, *_ in records(new)]
ins_start = max(o for o in bounds if o <= i)
ins_end = ins_start + k
pure_aligned = new[:ins_start] + new[ins_end:] == old
print(f"NEW = OLD with {k} B inserted at record boundary {ins_start}: {pure_aligned}")
if pure_aligned:
    blk = new[ins_start:ins_end]
    print("inserted records:")
    for off, ln, rt, dt, data in records(blk + struct.pack('>HBB', 4, 0x04, 0)):
        if rt == 0x04: break
        s = RN.get(rt, hex(rt))
        if rt == 0x10:
            pts = struct.unpack('>%di' % (len(data)//4), data)
            pts = [(pts[q]/1000, pts[q+1]/1000) for q in range(0, len(pts), 2)]
            print(f"   {s:9s} {pts}")
        elif rt in (0x0D, 0x0E):
            print(f"   {s:9s} {struct.unpack('>h', data)[0]}")
        else:
            print(f"   {s:9s} len {ln}")
    # enclosing structure + following record
    cur = None; after = None
    for off, ln, rt, dt, data in records(new):
        if rt == 0x06: cur = data.rstrip(b'\0').decode()
        if off == ins_end: after = RN.get(rt, hex(rt)); break
    print(f"enclosing structure: {cur}; record right after the block: {after}")
    # same block present in the other file pair?
    if len(sys.argv) > 3:
        other = open(sys.argv[3], 'rb').read()
        print(f"block found byte-for-byte in {sys.argv[3]}: {other.count(blk)} time(s)")
# structure count / names
names = [d.rstrip(b'\0').decode() for o, l, rt, dt, d in records(new) if rt == 0x06]
print(f"structures in NEW: {len(names)}, unique {len(set(names))}, 'ypredec1_3v256x8m81' x{names.count('ypredec1_3v256x8m81')}")
