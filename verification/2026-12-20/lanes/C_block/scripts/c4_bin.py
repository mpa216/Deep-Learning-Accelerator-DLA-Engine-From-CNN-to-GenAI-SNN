"""Lane C, check C4 (post-processing of lucheck2.py outputs; lucheck2.py itself is run unmodified).
Usage (container): python3 c4_bin.py A56.gds FULL_BLOCK_LUCHECK.txt BARE_MACRO_LUCHECK.txt
Bins every violating edge of the full-block run into the SRAM instance whose footprint holds it,
converts it to SRAM-local coordinates and compares, per instance, with the bare-macro edge set
(the 14 edges of the unfixed upstream macro).  Edges outside every SRAM footprint are listed
separately with the top-level macro/IP instance (if any) whose footprint holds them."""
import re, sys
import klayout.db as kdb

SRAM = 'gf180mcu_ocd_ip_sram__sram256x8m8wm1'
gds, full_txt, bare_txt = sys.argv[1:4]
EDGE = re.compile(r'^\s+\((-?[\d.]+),(-?[\d.]+);(-?[\d.]+),(-?[\d.]+)\)\s*$')
COUNT = re.compile(r'violating PCOMP edge pieces .*: (\d+)')


def parse(path):
    edges, count, lines = [], None, open(path).read().splitlines()
    for ln in lines:
        m = EDGE.match(ln)
        if m:
            x1, y1, x2, y2 = map(float, m.groups())
            edges.append((x1, y1, x2, y2))
        m = COUNT.search(ln)
        if m:
            count = int(m.group(1))
    tail = [ln for ln in lines if ln.startswith('wall') or ln.startswith('exit')]
    return edges, count, tail


def norm(e, dx=0.0, dy=0.0):
    a = (round(e[0] - dx, 3), round(e[1] - dy, 3))
    b = (round(e[2] - dx, 3), round(e[3] - dy, 3))
    return tuple(sorted([a, b]))


ly = kdb.Layout()
ly.read(gds)
top = ly.top_cells()[0]
sc = ly.cell(SRAM)
srams = sorted([(inst.dbbox(), inst.dcplx_trans) for inst in top.each_inst() if inst.cell_index == sc.cell_index()],
               key=lambda s: (s[0].bottom, s[0].left))
assert all(t.angle == 0 and not t.is_mirror() and t.mag == 1 for _, t in srams), 'non-R0 SRAM instance: local conversion below assumes R0'
# other macro / IP instances in the top cell (cells used at most 8 times that have child cells or are not std cells)
macros = [(inst.dbbox(), ly.cell(inst.cell_index).name) for inst in top.each_inst()
          if ly.cell(inst.cell_index).name in ('lvds_rx_x3', 'a56_sec_esd')]

bare, bare_n, _ = parse(bare_txt)
ref = sorted(norm(e) for e in bare)
print('bare-macro reference (%s): %d edges (count line says %s)' % (bare_txt, len(ref), bare_n))
full, full_n, tail = parse(full_txt)
print('full-block run (%s): %d edges parsed, count line says %s; %s' % (full_txt, len(full), full_n, ' | '.join(tail)))
assert full_n is None or full_n == len(full), 'parsed edge count differs from the reported count'

per = {k: [] for k in range(len(srams))}
outside = []
for e in full:
    p1, p2 = kdb.DPoint(e[0], e[1]), kdb.DPoint(e[2], e[3])
    hit = [k for k, (bb, t) in enumerate(srams) if bb.contains(p1) and bb.contains(p2)]
    if hit:
        k = hit[0]
        d = srams[k][1].disp
        per[k].append(norm(e, d.x, d.y))
    else:
        where = [nm for bb, nm in macros if bb.contains(p1) or bb.contains(p2)]
        outside.append((e, where[0] if where else 'top-level (standard-cell area / other)'))

total_in = 0
for k, (bb, t) in enumerate(srams):
    got = sorted(per[k])
    total_in += len(got)
    print('SRAM#%d @ %s: %2d edges; SRAM-local set == bare-macro set: %s' % (k, t.disp, len(got), got == ref))
    if got != ref:
        print('    only in full-block run:', sorted(set(got) - set(ref)))
        print('    only in bare macro    :', sorted(set(ref) - set(got)))
print('edges inside SRAM footprints: %d (expected 14 x %d = %d for an unfixed block, 0 for a fixed one)' % (total_in, len(srams), 14 * len(srams)))
print('edges OUTSIDE every SRAM footprint: %d' % len(outside))
for e, where in outside[:60]:
    print('    (%.3f,%.3f;%.3f,%.3f)  in %s' % (e[0], e[1], e[2], e[3], where))
if len(outside) > 60:
    print('    ... %d more' % (len(outside) - 60))
