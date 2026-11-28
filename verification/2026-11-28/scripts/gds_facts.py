#!/usr/bin/env python3
"""Facts about the committed GDS, checked against info.yaml, the official template and the macro GDS.

    python3 gds_facts.py <chip.gds> <info.yaml> <official A56_ACV.def> <lvds macro gds> <out.json>

1. top cell name and its bounding box (um)
2. child macro instances (SRAM x8, lvds_rx_x3 x1)
3. top-level text labels vs the 18 info.yaml pins and the official template's pin names
4. the lvds_rx_x3 cell inside the chip vs the delivered macro GDS: per-layer XOR of the
   flattened geometry (0 = the chip carries exactly the audited macro)
"""
import json
import re
import sys
from collections import Counter

import klayout.db as db
import yaml

chip_gds, info_yaml, official_def, macro_gds, out_json = sys.argv[1:6]
res = {}

ly = db.Layout()
ly.read(chip_gds)
tops = [c.name for c in ly.top_cells()]
res["top_cells"] = tops
top = ly.top_cell()
bb = top.dbbox()
res["bbox_um"] = [round(bb.left, 3), round(bb.bottom, 3), round(bb.right, 3), round(bb.top, 3)]
res["size_um"] = [round(bb.width(), 3), round(bb.height(), 3)]
res["dbu_um"] = ly.dbu

children = Counter()
for inst in top.each_inst():
    children[ly.cell(inst.cell_index).name] += 1
res["top_children_by_count"] = dict(sorted(children.items(), key=lambda kv: -kv[1])[:12])
res["sram_instances"] = sum(v for k, v in children.items() if "sram256x8" in k)
res["lvds_instances"] = sum(v for k, v in children.items() if k == "lvds_rx_x3")

# top-level labels
labels = Counter()
label_layers = Counter()
for li in ly.layer_indexes():
    info = ly.get_info(li)
    for sh in top.shapes(li).each():
        if sh.is_text():
            labels[sh.text_string] += 1
            label_layers[f"{info.layer}/{info.datatype}"] += 1
res["label_layers"] = dict(label_layers)
names = set(labels)

info = yaml.safe_load(open(info_yaml))
pins = []
def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("pins", "pinout") and isinstance(v, list):
                for p in v:
                    if isinstance(p, dict) and "name" in p:
                        pins.append(p["name"])
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)
walk(info)
res["info_yaml_pins"] = pins
res["info_yaml_pin_count"] = len(pins)
res["info_yaml_pins_missing_in_gds_labels"] = [p for p in pins if p not in names]

text = open(official_def).read()
pins_sec = text[text.find("\nPINS"):text.find("END PINS")]
tmpl = re.findall(r"^\s*-\s+(\S+)\s+\+\s+NET", pins_sec, re.M)
res["template_pin_count"] = len(tmpl)
res["template_pins_missing_in_gds_labels"] = [p for p in tmpl if p not in names]
res["gds_labels_not_in_template"] = sorted(n for n in names if n not in set(tmpl))[:40]

# the receiver inside the chip vs the delivered macro GDS
mly = db.Layout()
mly.read(macro_gds)
mtop = mly.top_cell()
cc = ly.cell("lvds_rx_x3")
xor = {}
if cc is None:
    res["lvds_xor"] = "lvds_rx_x3 cell not found in the chip GDS"
else:
    def layer_map(layout):
        return {(layout.get_info(i).layer, layout.get_info(i).datatype): i for i in layout.layer_indexes()}
    lm_c, lm_m = layer_map(ly), layer_map(mly)
    scale_ok = abs(ly.dbu - mly.dbu) < 1e-12
    total = 0
    for key in sorted(set(lm_c) | set(lm_m)):
        rc = db.Region(cc.begin_shapes_rec(lm_c[key])) if key in lm_c else db.Region()
        rm = db.Region(mtop.begin_shapes_rec(lm_m[key])) if key in lm_m else db.Region()
        if not scale_ok:
            rm = rm.transformed(db.ICplxTrans(mly.dbu / ly.dbu))
        rc.merge(); rm.merge()
        if rc.is_empty() and rm.is_empty():
            continue
        x = (rc ^ rm)
        n = x.count()
        total += n
        xor[f"{key[0]}/{key[1]}"] = {"chip_polys": rc.count(), "macro_polys": rm.count(), "xor_polys": n}
    res["lvds_macro_top"] = mtop.name
    res["lvds_xor_total"] = total
    res["lvds_xor_layers"] = xor
    cbb, mbb = cc.dbbox(), mtop.dbbox()
    res["lvds_cell_bbox_um"] = [round(v, 3) for v in (cbb.left, cbb.bottom, cbb.right, cbb.top)]
    res["lvds_macro_bbox_um"] = [round(v, 3) for v in (mbb.left, mbb.bottom, mbb.right, mbb.top)]

json.dump(res, open(out_json, "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k not in ("lvds_xor_layers", "info_yaml_pins")}, indent=1))
