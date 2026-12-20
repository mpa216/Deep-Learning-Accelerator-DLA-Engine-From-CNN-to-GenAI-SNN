"""Lane C helper: decode one structure's elements from two GDS files side by side (pure python).
Usage: python3 -I c2b_show_struct.py A.gds B.gds STRUCTNAME"""
import struct, sys
NAMES = {0x08:'BOUNDARY',0x09:'PATH',0x0A:'SREF',0x0B:'AREF',0x0C:'TEXT',0x0D:'LAYER',0x0E:'DATATYPE',0x0F:'WIDTH',0x10:'XY',0x11:'ENDEL',0x12:'SNAME',0x13:'COLROW',0x16:'TEXTTYPE',0x17:'PRESENTATION',0x19:'STRING',0x1A:'STRANS',0x1B:'MAG',0x1C:'ANGLE',0x21:'PATHTYPE',0x26:'ELFLAGS',0x2A:'NODETYPE',0x2B:'PROPATTR',0x2C:'PROPVALUE',0x2D:'BOX',0x2E:'BOXTYPE',0x2F:'PLEX'}
def struct_els(path, name):
    b = open(path, 'rb').read(); i = 0; cur = None; els = []; el = None
    while i < len(b):
        n, rt, dt = struct.unpack('>HBB', b[i:i+4]); p = b[i+4:i+n]; i += n
        if rt == 0x06: cur = p.rstrip(b'\0').decode()
        elif rt == 0x07:
            if cur == name: return els
            cur = None
        elif rt == 0x04: break
        elif cur == name and rt != 0x05:
            el = el or []; el.append((rt, dt, p))
            if rt == 0x11: els.append(el); el = None
def dec(el):
    out = []
    for rt, dt, p in el:
        if rt == 0x10: v = struct.unpack('>' + 'i' * (len(p) // 4), p)
        elif rt in (0x0D, 0x0E, 0x16, 0x21, 0x1A, 0x17): v = p.hex()
        elif rt in (0x12, 0x19): v = p.rstrip(b'\0').decode()
        elif rt == 0x0F: v = struct.unpack('>i', p)[0]
        else: v = p.hex()
        out.append('%s=%s' % (NAMES.get(rt, hex(rt)), v) if rt != 0x11 else 'ENDEL')
    return ' '.join(out)
a, b, name = sys.argv[1:4]
for path in (a, b):
    print('==', path, name)
    for el in struct_els(path, name): print('   ', dec(el))
