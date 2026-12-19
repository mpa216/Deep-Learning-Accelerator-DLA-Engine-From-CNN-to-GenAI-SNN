"""Line up the organizers' Calibre LU.4c_LV markers (chip coordinates, lyrdb) with the
edges found by lucheck2.py on the bare SRAM (SRAM-local coordinates).
Usage: python3 -I compare_markers.py SSCS_2026_09.v8-8.gf.lyrdb lu_in_well_upstream_sram.txt
Chip -> A56 block: A56_dla_engine_chip is placed at (350, 1460) with m0 (mirror in y),
so x_blk = X - 350, y_blk = 1460 - Y.  Block -> SRAM: the flagged instance
(u_dla.u_b_buffer...GEN_B_COLS[0]) sits at (189.90, 514.78), orientation N."""
import re, sys, xml.etree.ElementTree as ET

def norm(e):
    a, b = e
    return tuple(sorted([(round(a[0], 3), round(a[1], 3)), (round(b[0], 3), round(b[1], 3))]))

cal = []
for item in ET.parse(sys.argv[1]).getroot().iter("item"):
    if "LU.4c" not in item.findtext("category"):
        continue
    for v in item.iter("value"):
        m = re.match(r"edge: \(([-\d.]+),([-\d.]+);([-\d.]+),([-\d.]+)\)", v.text)
        x1, y1, x2, y2 = map(float, m.groups())
        f = lambda x, y: (x - 350.0 - 189.90, (1460.0 - y) - 514.78)
        cal.append(norm((f(x1, y1), f(x2, y2))))
ours = []
for line in open(sys.argv[2]):
    m = re.match(r"\s+\(([-\d.]+),([-\d.]+);([-\d.]+),([-\d.]+)\)", line)
    if m:
        x1, y1, x2, y2 = map(float, m.groups())
        ours.append(norm(((x1, y1), (x2, y2))))

def key(e):
    (a, b) = e
    return (a[1] == b[1], a[1], b[0])   # horizontal edges keyed by y and right end
print("Calibre markers: %d   ours: %d" % (len(cal), len(ours)))
print("%-36s %-36s %s" % ("Calibre (SRAM-local um)", "ours (in-well check)", "difference"))
same = 0
for c in sorted(cal, key=lambda e: (e[0][1] != e[1][1], e[0][1], e[1][0], e[0][0])):
    # match: same orientation, same fixed coordinate and same far end
    match = None
    for o in ours:
        if c == o:
            match = o; break
        horiz = c[0][1] == c[1][1] and o[0][1] == o[1][1]
        if horiz and abs(c[0][1] - o[0][1]) < 1e-6 and abs(c[1][0] - o[1][0]) < 1e-6:
            match = o
    if match == c:
        same += 1
        d = "identical"
    elif match:
        d = "start %.3f um further west in ours" % (c[0][0] - match[0][0])
    else:
        d = "NO MATCH"
    fmt = lambda e: "(%.3f,%.3f)-(%.3f,%.3f)" % (e[0][0], e[0][1], e[1][0], e[1][1]) if e else "-"
    print("%-36s %-36s %s" % (fmt(c), fmt(match), d))
print("identical: %d of %d" % (same, len(cal)))
