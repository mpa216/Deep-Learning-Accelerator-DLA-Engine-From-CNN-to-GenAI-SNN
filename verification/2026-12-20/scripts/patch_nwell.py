"""Add the OCD SRAM N-well latch-up fix (RTimothyEdwards/gf180mcu_ocd_ip_sram PR #6, commit d112027)
to a GDS that already contains the unfixed sram256x8m8wm1 hierarchy.
It copies, byte for byte, the BOUNDARY elements that the fixed upstream GDS has in ypredec1_3v256x8m81
and the unfixed upstream GDS lacks, and inserts them just before that structure's ENDSTR in the target.
Usage: patch_nwell.py UNFIXED_UPSTREAM.gds FIXED_UPSTREAM.gds TARGET_IN.gds TARGET_OUT.gds"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gdsrec as G
CELL = 'ypredec1_3v256x8m81'
unf, fix, tin, tout = sys.argv[1:5]
U, F, T = G.recs(unf), G.recs(fix), G.recs(tin)
units = lambda rs: [p for _, rt, _, p in rs if rt == 0x03][0]
assert units(U) == units(F) == units(T), 'database units differ'
SU, SF, ST = G.structs(U), G.structs(F), G.structs(T)
eu, ef = G.elements(U, *SU[CELL]), G.elements(F, *SF[CELL])
new = [el for el in ef if el not in set(eu)]
assert len(ef) - len(eu) == len(new) == 2, (len(ef), len(eu), len(new))
assert all(el[1][0] == 0x0D and el[1][2] == b'\x00\x15' and el[2][2] == b'\x00\x00' for el in new), 'not NWELL 21/0'
et = G.elements(T, *ST[CELL])
assert not any(el in set(et) for el in new), 'target already has the fix'
blob = b''.join(len(p).__add__(4).to_bytes(2, 'big') + bytes([rt, dt]) + p for el in new for rt, dt, p in el)
src = open(tin, 'rb').read()
cut = T[ST[CELL][1]][0]                      # byte offset of ENDSTR of the target's ypredec1
assert src[cut + 2] == 0x07
open(tout, 'wb').write(src[:cut] + blob + src[cut:])
print(f'inserted {len(new)} elements ({len(blob)} bytes) into {CELL} at byte {cut}; {len(src)} -> {len(src) + len(blob)} bytes')
