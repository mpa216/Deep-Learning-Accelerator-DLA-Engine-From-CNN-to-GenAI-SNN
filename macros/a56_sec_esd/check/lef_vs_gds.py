#!/usr/bin/env python3
"""LEF vs GDS consistency of the a56_sec_esd macro (check 6 of check_a56_sec_esd.sh).
  - LEF SIZE equals the GDS bounding box (origin at 0, 0);
  - every LEF PIN rectangle is fully covered by drawn metal of that layer, the covering metal carries the pin's
    own label (net identity), and no other net's metal touches it;
  - every LEF OBS rectangle avoids the pins' metal (with the 0.28 um spacing it reserves);
  - the four pins exist with the expected USE.
Usage: python3 lef_vs_gds.py <macro dir>"""
import re
import sys

import klayout.db as kdb

M = sys.argv[1]
NAME = "a56_sec_esd"
lef = open(f"{M}/lef/{NAME}.lef").read()
ly = kdb.Layout()
ly.read(f"{M}/gds/{NAME}.gds")
top = ly.cell(NAME)
dbu = ly.dbu
LAYERS = {"Metal1": (34, 0), "Metal2": (36, 0), "Metal3": (42, 0)}
LABELS = {"Metal2": (36, 10), "Metal3": (42, 10)}
ok = True


def fail(msg):
    global ok
    ok = False
    print("  FAIL", msg)


size = re.search(r"SIZE ([\d.]+) BY ([\d.]+)", lef)
W, H = float(size.group(1)), float(size.group(2))
bb = top.dbbox()
if abs(bb.left) > 1e-6 or abs(bb.bottom) > 1e-6 or abs(bb.width() - W) > 1e-6 or abs(bb.height() - H) > 1e-6:
    fail(f"SIZE {W} x {H} vs GDS bbox {bb}")


def box(t):
    x0, y0, x1, y1 = (float(v) for v in t)
    return kdb.Box(int(round(x0 / dbu)), int(round(y0 / dbu)), int(round(x1 / dbu)), int(round(y1 / dbu)))


pins = {}
for m in re.finditer(r"PIN (\S+)\n(.*?)END \1", lef, re.S):
    name, body = m.group(1), m.group(2)
    use = re.search(r"USE (\S+) ;", body).group(1)
    layer = re.search(r"LAYER (\S+) ;", body).group(1)
    rects = [box(r.groups()) for r in re.finditer(r"RECT ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ;", body)]
    pins[name] = (use, layer, rects)
want = {"ASIG5V": "SIGNAL", "to_gate": "SIGNAL", "VDD": "POWER", "VSS": "GROUND"}
if {k: v[0] for k, v in pins.items()} != want:
    fail(f"pins {pins.keys()} uses {[v[0] for v in pins.values()]}")

# labels of the top cell (the wrapper's own) per layer
labels = {}
for lname, (l, d) in LABELS.items():
    li = ly.find_layer(l, d)
    if li is None:
        continue
    for sh in top.shapes(li).each(kdb.Shapes.STexts):
        labels.setdefault(lname, []).append((sh.text.string, kdb.Point(sh.text.x, sh.text.y)))

for name, (use, layer, rects) in pins.items():
    metal = kdb.Region(top.begin_shapes_rec(ly.find_layer(*LAYERS[layer]))).merged()
    for rb in rects:
        cover = metal & kdb.Region(rb)
        if cover.area() != rb.area():
            fail(f"{name}: LEF rect {rb.to_dtype(dbu)} not fully drawn on {layer}")
        owners = [p for p in metal.each() if p.touches(rb) or kdb.Region(p).interacting(kdb.Region(rb)).count()]
        if len(owners) != 1:
            fail(f"{name}: {len(owners)} metal shapes touch its rect (expected its own only)")
            continue
        own = owners[0]
        mine = [s for s, pt in labels.get(layer, []) if own.inside(pt)]
        if mine != [name]:
            fail(f"{name}: covering {layer} shape carries labels {mine}")
    print(f"  pin {name:8s} {use:7s} {layer}: {len(rects)} rect(s) drawn and labelled")

obs = re.search(r"OBS\n(.*?)\n  END", lef, re.S).group(1)
cur = None
for line in obs.splitlines():
    m = re.search(r"LAYER (\S+) ;", line)
    if m:
        cur = m.group(1)
        continue
    m = re.search(r"RECT ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+) ;", line)
    if m and cur in ("Metal2", "Metal3"):
        ob = box(m.groups())
        for name, (use, layer, rects) in pins.items():
            if layer != cur:
                continue
            for rb in rects:
                if not (ob & rb.enlarged(int(round(0.28 / dbu)), int(round(0.28 / dbu)))).empty():
                    gap = rb.enlarged(int(round(0.28 / dbu)), int(round(0.28 / dbu))) & ob
                    if gap.area() > 0:
                        fail(f"OBS {cur} {ob.to_dtype(dbu)} within 0.28 um of pin {name}")
print("6 LEF vs GDS: expected all consistent | actual", "PASS" if ok else "FAIL")
