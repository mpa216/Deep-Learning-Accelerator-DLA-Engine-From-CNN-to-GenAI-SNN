#!/usr/bin/env python3
"""Integration checks on a LibreLane ODB of the LVDS-integrated ACV chip.

    openroad-librelane -no_init -exit -python librelane/lvds/check_integration.py <design.odb> [out.json]

Checks (each prints expected vs actual):
  1. u_lvds is placed at the configured origin, orientation R0, and FIRM/LOCKED/PLACED; so is each of the six
     secondary-ESD cells u_esd_* (a56_sec_esd, 2026-11-30).
  2. every pin of the template exists; the 9 LVDS-integration pins carry the template's boxes.
  3. each LVDS_* pad net connects exactly its port and its ESD cell's ASIG5V; each LVDS_G_* net exactly that ESD
     cell's to_gate and one u_lvds RX pin (no buffer, diode or other cell on either).
  4. u_lvds and every ESD cell: VDD/VSS on DVDD/DVSS, and PDN vias land on their Metal3 power straps / bars.
  5. no standard cell overlaps the receiver, an ESD cell, or their 10 um halos ("the cut" is respected).
  6. the macro outputs drive a nearby load (short nets), EN is connected.
  7. (routed designs) each LVDS_* net is a short drop under its own pad; each LVDS_G_* net a short hop from the
     ESD cell's to_gate stub to the RX pin below it.
  8. (routed designs) no foreign signal wire inside the macro obstructions, and no switching net on Metal1-3 beside its RX
     input strips (top margin); all other crossings reported per layer and side.
  9. every pin against the organizers' OFFICIAL template (layout_announcement/A56.def_2026-12-02): same pin set;
     a one-rectangle pin has exactly the official box; a multi-finger signal pin (the analog pads) is ONE box equal
     to the bounding box of its official fingers; the power pins carry every official rectangle.
 10. the footprint: the die area is the official one, and everything in the block (cells, macros, the PDN ring,
     wires, pins) lies inside it.
 11. ESD geometry: each ESD cell's ASIG5V bar spans exactly its pad pin's x range, and its to_gate stub covers the x of
     the receiver RX pin it feeds; both sit on the receiver's top edge.
"""
import json
import re
import sys

import odb

ODB = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else None
MACRO = "u_lvds"
ORIGIN_UM = (121.05, 800.15)            # 2026-11-30: 75.65 um lower, under the secondary-ESD row
HALO_UM = 5.0                  # FP_MACRO_*_HALO since run acv_mb_esd4 (was 10)
TEMPLATE = __file__.replace("lvds/check_integration.py", "A56_ACV_lvds.def")
OFFICIAL = __file__.replace("librelane/lvds/check_integration.py",
                            "layout_announcement/A56.def_2026-12-02/A56/project_defs/ACV/A56_ACV.def")
LVDS_PORTS = {"LVDS_SCLK_P": "RX0_P", "LVDS_SCLK_N": "RX0_N", "LVDS_MOSI_P": "RX1_P",
              "LVDS_MOSI_N": "RX1_N", "LVDS_CSN_P": "RX2_P", "LVDS_CSN_N": "RX2_N"}
# secondary ESD (2026-11-30): pad net -> u_esd_<x>.ASIG5V | u_esd_<x>.to_gate -> LVDS_G_<x> -> u_lvds.RXk_<P|N>
ESD = {p: ("u_esd_" + p[5:].lower(), "LVDS_G_" + p[5:]) for p in LVDS_PORTS}
ESD_ORIGIN_UM = {p: (123.505 + 100.0 * k, 994.35) for k, p in enumerate(LVDS_PORTS)}   # pads N02..N07
ESD_SIZE_UM = (89.495, 75.65)
ESD_STUB_X_UM = (27.635, 56.235)        # to_gate stub x range inside the cell (macros/a56_sec_esd/geometry.json)

db = odb.dbDatabase.create()
odb.read_db(db, ODB)
block = db.getChip().getBlock()
dbu = block.getDbUnitsPerMicron()
um = lambda v: v / dbu
res = {"odb": ODB, "checks": {}}
fails = 0


def report(name, ok, expected, actual):
    global fails
    fails += 0 if ok else 1
    res["checks"][name] = {"ok": bool(ok), "expected": expected, "actual": actual}
    print(f"[{'PASS' if ok else 'FAIL'}] {name}\n        expected: {expected}\n        actual:   {actual}")


# 1. macro placement
inst = block.findInst(MACRO)
if inst is None:
    report("macro_placed", False, f"{MACRO} present", "missing")
    sys.exit(1)
x, y = inst.getLocation()
bb = inst.getBBox()
mw, mh = um(bb.xMax() - bb.xMin()), um(bb.yMax() - bb.yMin())
report("macro_placed",
       abs(um(x) - ORIGIN_UM[0]) < 1e-3 and abs(um(y) - ORIGIN_UM[1]) < 1e-3 and inst.getOrient() == "R0"
       and inst.getPlacementStatus() in ("FIRM", "LOCKED", "PLACED", "COVER"),
       f"origin {ORIGIN_UM} um, R0, fixed, 650 x 194.2 um",
       f"origin ({um(x):.3f}, {um(y):.3f}) um, {inst.getOrient()}, {inst.getPlacementStatus()}, {mw:.1f} x {mh:.1f} um, "
       f"master {inst.getMaster().getName()}")

esd_inst, esd_bad = {}, {}
for port, (ename, _) in ESD.items():
    e = block.findInst(ename)
    if e is None:
        esd_bad[ename] = "missing"
        continue
    esd_inst[port] = e
    ex, ey = e.getLocation()
    eb = e.getBBox()
    ok = (abs(um(ex) - ESD_ORIGIN_UM[port][0]) < 1e-3 and abs(um(ey) - ESD_ORIGIN_UM[port][1]) < 1e-3
          and e.getOrient() == "R0" and e.getPlacementStatus() in ("FIRM", "LOCKED", "PLACED", "COVER")
          and abs(um(eb.xMax() - eb.xMin()) - ESD_SIZE_UM[0]) < 1e-3
          and abs(um(eb.yMax() - eb.yMin()) - ESD_SIZE_UM[1]) < 1e-3
          and e.getMaster().getName() == "a56_sec_esd")
    if not ok:
        esd_bad[ename] = (f"origin ({um(ex):.3f}, {um(ey):.3f}), {e.getOrient()}, {e.getPlacementStatus()}, "
                          f"{um(eb.xMax() - eb.xMin()):.3f} x {um(eb.yMax() - eb.yMin()):.3f}, {e.getMaster().getName()}")
report("esd_placed", not esd_bad and len(esd_inst) == 6,
       "six a56_sec_esd cells u_esd_* at x 123.505 + 100 k, y 994.35 um (pads N02..N07), R0, fixed, 89.495 x 75.65 um",
       "all six as configured" if not esd_bad else esd_bad)

# 2. pins against the template
tmpl = open(TEMPLATE).read()
tdbu = int(re.search(r"UNITS DISTANCE MICRONS (\d+)", tmpl).group(1))
tpins = {}
for blk in tmpl.split("\nPINS ", 1)[1].split("END PINS")[0].split(" ;\n"):
    m = re.search(r"-\s+(\S+)\s+\+\s+NET", blk)
    if m:
        tpins[m.group(1)] = sorted((l, round(int(a) * dbu / tdbu), round(int(b) * dbu / tdbu),
                                    round(int(c) * dbu / tdbu), round(int(d) * dbu / tdbu))
                                   for l, a, b, c, d in re.findall(
                                       r"LAYER\s+(\S+)\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)", blk))
bterms = {bt.getName(): bt for bt in block.getBTerms()}
missing = [n for n in tpins if n not in bterms]
new_pins = ["LINK_SEL", "LINK_SEL_PU", "LINK_SEL_PD"] + list(LVDS_PORTS)
geo_bad = []
for n in new_pins:
    if n not in bterms:
        continue
    boxes = sorted((bx.getTechLayer().getName(), bx.xMin(), bx.yMin(), bx.xMax(), bx.yMax())
                   for bp in bterms[n].getBPins() for bx in bp.getBoxes())
    if boxes != tpins[n]:
        geo_bad.append(n)
report("template_pins", not missing and not geo_bad,
       f"all {len(tpins)} template pins present; the 9 new ones with the template's boxes (1 per pin; an analog pin is one bar under its pad's 8 fingers)",
       f"{len(tpins) - len(missing)} present (missing {missing}); new-pin geometry mismatches {geo_bad}; "
       f"boxes per analog pin {[sum(len(bp.getBoxes()) for bp in bterms[n].getBPins()) for n in LVDS_PORTS if n in bterms]}")

# 3. analog nets: pad -> ESD ASIG5V, ESD to_gate -> receiver RX pin, nothing else on either
bad = {}
for port, mpin in LVDS_PORTS.items():
    ename, gname = ESD[port]
    for nname, want_it, want_bt in ((port, [(ename, "ASIG5V")], [port]),
                                    (gname, sorted([(ename, "to_gate"), (MACRO, mpin)]), [])):
        net = block.findNet(nname)
        if net is None:
            bad[nname] = "net missing"
            continue
        its = sorted((it.getInst().getName(), it.getMTerm().getName()) for it in net.getITerms())
        bts = [bt.getName() for bt in net.getBTerms()]
        if its != want_it or bts != want_bt:
            bad[nname] = {"iterms": its, "bterms": bts}
report("analog_nets_clean", not bad,
       "each LVDS_* pad net = its port + its ESD cell's ASIG5V; each LVDS_G_* net = that ESD cell's to_gate + exactly "
       "one u_lvds pin (RX0_P..RX2_N); nothing else on any of the twelve nets",
       "all twelve clean" if not bad else bad)

# 4. macro power
pw = {}
for it in inst.getITerms():
    if it.getMTerm().getSigType() in ("POWER", "GROUND"):
        pw[it.getMTerm().getName()] = it.getNet().getName() if it.getNet() else None
straps = {"VDD": [], "VSS": []}
mt = inst.getMaster()
assert inst.getOrient() == "R0", "strap mapping below assumes an unrotated macro"
for mterm in mt.getMTerms():
    if mterm.getName() in straps:
        for mpin in mterm.getMPins():
            for box in mpin.getGeometry():
                if box.getTechLayer() and box.getTechLayer().getName() == "Metal3":
                    # R0 placement: block coordinates = master coordinates + instance origin
                    straps[mterm.getName()].append(
                        odb.Rect(box.xMin() + x, box.yMin() + y, box.xMax() + x, box.yMax() + y))
vias_on = {"VDD": 0, "VSS": 0}
for pin, netname in (("VDD", "DVDD"), ("VSS", "DVSS")):
    net = block.findNet(netname)
    if net is None:
        continue
    for sw in net.getSWires():
        for sb in sw.getWires():
            if not sb.isVia():
                continue
            vx1, vy1, vx2, vy2 = sb.xMin(), sb.yMin(), sb.xMax(), sb.yMax()
            for r in straps[pin]:
                # the via's footprint overlaps the strap (its enclosure may be wider than the 2.5 um strap)
                if vx1 < r.xMax() and r.xMin() < vx2 and vy1 < r.yMax() and r.yMin() < vy2:
                    vias_on[pin] += 1
                    break
report("macro_power",
       pw.get("VDD") == "DVDD" and pw.get("VSS") == "DVSS" and vias_on["VDD"] > 0 and vias_on["VSS"] > 0,
       "VDD->DVDD, VSS->DVSS, PDN vias landing on the macro's Metal3 straps for both nets",
       f"pins {pw}; Metal3 straps VDD {len(straps['VDD'])} / VSS {len(straps['VSS'])}; "
       f"PDN vias on them: VDD {vias_on['VDD']}, VSS {vias_on['VSS']}")

# 4b. ESD cells: VDD/VSS on DVDD/DVSS and PDN vias landing on their Metal3 bars
def strap_rects(ins, layer="Metal3"):
    sx, sy = ins.getLocation()
    assert ins.getOrient() == "R0"
    out = {"VDD": [], "VSS": []}
    for mterm in ins.getMaster().getMTerms():
        if mterm.getName() in out:
            for mp in mterm.getMPins():
                for box in mp.getGeometry():
                    if box.getTechLayer() and box.getTechLayer().getName() == layer:
                        out[mterm.getName()].append(
                            odb.Rect(box.xMin() + sx, box.yMin() + sy, box.xMax() + sx, box.yMax() + sy))
    return out


pdn_vias = {n: [sb for sw in block.findNet(n).getSWires() for sb in sw.getWires() if sb.isVia()]
            for n in ("DVDD", "DVSS") if block.findNet(n) is not None}
esd_pw = {}
for port, e in esd_inst.items():
    pins = {it.getMTerm().getName(): (it.getNet().getName() if it.getNet() else None)
            for it in e.getITerms() if it.getMTerm().getSigType() in ("POWER", "GROUND")}
    st = strap_rects(e)
    cnt = {}
    for pin, netname in (("VDD", "DVDD"), ("VSS", "DVSS")):
        cnt[pin] = sum(1 for sb in pdn_vias.get(netname, [])
                       if any(sb.xMin() < r.xMax() and r.xMin() < sb.xMax() and sb.yMin() < r.yMax()
                              and r.yMin() < sb.yMax() for r in st[pin]))
    esd_pw[e.getName()] = {"pins": pins, "vias_VDD": cnt["VDD"], "vias_VSS": cnt["VSS"]}
ok4b = len(esd_pw) == 6 and all(v["pins"].get("VDD") == "DVDD" and v["pins"].get("VSS") == "DVSS"
                                and v["vias_VDD"] > 0 and v["vias_VSS"] > 0 for v in esd_pw.values())
report("esd_power", ok4b,
       "each ESD cell: VDD->DVDD, VSS->DVSS, and PDN vias (Metal4 stripe -> Via3) on its Metal3 VDD and VSS bars",
       esd_pw)

# 5. the cut: no standard cell inside the macro + halo
h = int(HALO_UM * dbu)
keep = odb.Rect(bb.xMin() - h, bb.yMin() - h, bb.xMax() + h, bb.yMax() + h)
keeps = [keep] + [odb.Rect(e.getBBox().xMin() - h, e.getBBox().yMin() - h, e.getBBox().xMax() + h,
                           e.getBBox().yMax() + h) for e in esd_inst.values()]
inside = []
n_std = 0
for it in block.getInsts():
    m = it.getMaster()
    if m.isBlock() or it.getName() == MACRO:
        continue
    n_std += 1
    if not it.isPlaced():
        continue
    b = it.getBBox()
    if any(b.xMax() > k.xMin() and b.xMin() < k.xMax() and b.yMax() > k.yMin() and b.yMin() < k.yMax() for k in keeps):
        inside.append(it.getName())
report("cut_respected", not inside,
       f"no standard cell inside the receiver or an ESD cell + {HALO_UM:.0f} um halo (receiver x "
       f"{um(keep.xMin()):.2f}-{um(keep.xMax()):.2f}, y {um(keep.yMin()):.2f}-{um(keep.yMax()):.2f} um)",
       f"{len(inside)} of {n_std} cells inside" + (f" (first: {inside[:5]})" if inside else ""))

# 6. macro outputs: short nets into a nearby buffer (Liberty max_capacitance 30 fF on RXk_O)
#    and EN driven by the link-select logic (only meaningful after repair_design / placement)
outs = {}
for it in inst.getITerms():
    nm = it.getMTerm().getName()
    if nm not in ("RX0_O", "RX1_O", "RX2_O", "EN"):
        continue
    net = it.getNet()
    if net is None:
        outs[nm] = "unconnected"
        continue
    ok, px, py = it.getAvgXY()
    xs, ys, others = [px], [py], []
    for o in net.getITerms():
        if o.getInst().getName() == MACRO:
            continue
        okk, ox, oy = o.getAvgXY()
        if okk:
            xs.append(ox)
            ys.append(oy)
        others.append(o.getInst().getMaster().getName().split("__")[-1])
    outs[nm] = {"net": net.getName(), "other_pins": len(others), "cells": sorted(set(others)),
                "hpwl_um": round(um(max(xs) - min(xs) + max(ys) - min(ys)), 1)}
short = all(isinstance(v, dict) and v["other_pins"] >= 1 and v["hpwl_um"] < 120
            for k, v in outs.items() if k != "EN")
report("macro_outputs_buffered", short and isinstance(outs.get("EN"), dict),
       "each RXk_O net: >= 1 load, half-perimeter < 120 um (about 30 fF with the load); EN connected",
       outs)

# 7./8. routing (only on a routed design: skipped while the LVDS nets carry no wires)
D = odb.dbWireDecoder


def segments(net):
    """(kind, layer, x0, y0, x1, y1) per routed path segment ("seg") and via ("via")."""
    w = net.getWire()
    if w is None:
        return
    dec = odb.dbWireDecoder()
    dec.begin(w)
    layer, prev = None, None
    op = dec.next()
    while op != D.END_DECODE:
        if op in (D.PATH, D.JUNCTION, D.SHORT, D.VWIRE):
            layer, prev = dec.getLayer(), None
        elif op in (D.POINT, D.POINT_EXT):
            p = dec.getPoint() if op == D.POINT else dec.getPoint_ext()[:2]
            if prev is not None and layer is not None and (p[0], p[1]) != (prev[0], prev[1]):
                yield ("seg", layer.getName(), prev[0], prev[1], p[0], p[1])
            prev = p
        elif op in (D.VIA, D.TECH_VIA):
            v = dec.getVia() if op == D.VIA else dec.getTechVia()
            if prev is not None:
                yield ("via", v.getName(), prev[0], prev[1], prev[0], prev[1])
            if layer is not None:
                bl, tl = v.getBottomLayer(), v.getTopLayer()
                layer = tl if layer.getName() == bl.getName() else bl
        op = dec.next()


routed = any(block.findNet(p) is not None and block.findNet(p).getWire() is not None for p in LVDS_PORTS)
if routed:
    # 7. each analog pad net: a short, straight drop from its pad pin row to its macro pin
    rt, bad7 = {}, []
    for port in LVDS_PORTS:
        net = block.findNet(port)
        segs = list(segments(net)) if net is not None else []
        wl = [s for s in segs if s[0] == "seg"]
        length = sum(abs(s[4] - s[2]) + abs(s[5] - s[3]) for s in wl)
        xs = [v for s in wl for v in (s[2], s[4])]
        pin_x = [v for bt in net.getBTerms() for bp in bt.getBPins() for bx in bp.getBoxes()
                 for v in (bx.xMin(), bx.xMax())] if net is not None else []
        within = bool(xs) and bool(pin_x) and min(xs) >= min(pin_x) - 5 * dbu and max(xs) <= max(pin_x) + 5 * dbu
        rt[port] = {"length_um": round(um(length), 1), "layers": sorted({s[1] for s in wl}),
                    "vias": sum(1 for s in segs if s[0] == "via"),
                    "x_um": [round(um(min(xs)), 2), round(um(max(xs)), 2)] if xs else None,
                    "under_own_pad": within}
        if not wl or length > 100 * dbu or not within:
            bad7.append(port)
    report("lvds_routes", not bad7,
           "each LVDS_* net routed as a short drop (< 100 um; the pad row is 39 um above the ESD row's top) "
           "that stays under its own pad (x within the pad's pin span +- 5 um)",
           rt if not bad7 else {"bad": bad7, "routes": rt})
    # 7b. each LVDS_G_* net: a short hop from the ESD cell's to_gate stub down to its RX pin strip
    rg, bad7b = {}, []
    for port, mpin in LVDS_PORTS.items():
        gnet = block.findNet(ESD[port][1])
        segs = list(segments(gnet)) if gnet is not None else []
        wl = [q for q in segs if q[0] == "seg"]
        length = sum(abs(q[4] - q[2]) + abs(q[5] - q[3]) for q in wl)
        e = esd_inst.get(port)
        ex0 = e.getBBox().xMin() if e else 0
        xs = [v for q in segs for v in (q[2], q[4])]
        stub = (ex0 + int(round(ESD_STUB_X_UM[0] * dbu)), ex0 + int(round(ESD_STUB_X_UM[1] * dbu)))
        within = bool(xs) and min(xs) >= stub[0] - 5 * dbu and max(xs) <= stub[1] + 5 * dbu
        rg[ESD[port][1]] = {"length_um": round(um(length), 2), "layers": sorted({q[1] for q in wl}),
                            "vias": sum(1 for q in segs if q[0] == "via"), "within_stub_x": within}
        if not segs or length > 30 * dbu or not within:
            bad7b.append(ESD[port][1])
    report("esd_to_rx_routes", not bad7b,
           "each LVDS_G_* net a short hop (< 30 um of wire) inside the x span of its ESD cell's to_gate stub +- 5 um",
           rg if not bad7b else {"bad": bad7b, "routes": rg})

    # 8. foreign wiring over the receiver. The LEF obstructs Metal1-3 over the 600 x 144 um core only;
    #    the 25 um margin around it is a STANDARD-CELL-free margin (handoff sections 12 and 14.2), open to routing.
    #    Graded: (a) no foreign wire inside an obstruction on its layer (a real conflict), and
    #    (b) none on Metal1-3 in the TOP margin, where the six RX input strips run up to the pads
    #    (nothing in the LEF keeps wires off it, so this catches a run that routes beside the inputs).
    #    Reported: every crossing per layer and side; Metal4/5 over the core is allowed by the LEF
    #    (handoff: an optional Metal4/5 ROUTING_OBSTRUCTIONS over the input stage would keep it off).
    #    STATIC nets are exempt from (b) but listed: the link-select path (LINK_SEL -> 2-FF sync ->
    #    lvds_en -> buffer -> EN) only changes when the host flips LINK_SEL, and the bridge ignores the
    #    LVDS lanes for 64 clocks after every switch, so it cannot put switching noise on the inputs.
    LOW = ("Metal1", "Metal2", "Metal3")
    STATIC_NETS = {"LINK_SEL", "lvds_en"}
    obs = {}
    for ob in mt.getObstructions():
        if ob.getTechLayer() is not None:
            obs.setdefault(ob.getTechLayer().getName(), []).append(
                (ob.xMin() + x, ob.yMin() + y, ob.xMax() + x, ob.yMax() + y))
    core_top = max(r[3] for ly in LOW for r in obs.get(ly, []))
    core_bot = min(r[1] for ly in LOW for r in obs.get(ly, []))
    core_l = min(r[0] for ly in LOW for r in obs.get(ly, []))
    core_r = max(r[2] for ly in LOW for r in obs.get(ly, []))

    def side(cx, cy):
        if cy > core_top:
            return "top"
        if cy < core_bot:
            return "bottom"
        if cx < core_l:
            return "left"
        if cx > core_r:
            return "right"
        return "core"

    mine = {it.getNet().getName() for it in inst.getITerms() if it.getNet() is not None}
    over, nets_over, in_obs, in_top, static_top = {}, {}, set(), set(), {}
    for net in block.getNets():
        if net.getName() in mine or net.getSigType() in ("POWER", "GROUND"):
            continue
        for s in segments(net):
            if s[0] != "seg":
                continue
            x0, x1 = sorted((s[2], s[4]))
            y0, y1 = sorted((s[3], s[5]))
            ix0, ix1 = max(x0, bb.xMin()), min(x1, bb.xMax())
            iy0, iy1 = max(y0, bb.yMin()), min(y1, bb.yMax())
            if ix0 > ix1 or iy0 > iy1:
                continue
            ln = max(ix1 - ix0, iy1 - iy0)
            if ln <= 0:
                continue
            key = (s[1], side((ix0 + ix1) / 2, (iy0 + iy1) / 2))
            over[key] = over.get(key, 0) + ln
            nets_over.setdefault(key, set()).add(net.getName())
            w = db.getTech().findLayer(s[1]).getWidth() // 2          # the wire's real extent
            wr = (x0 - w, y0 - w, x1 + w, y1 + w)
            if any(wr[0] < r[2] and r[0] < wr[2] and wr[1] < r[3] and r[1] < wr[3] for r in obs.get(s[1], [])):
                in_obs.add((s[1], net.getName()))
            if s[1] in LOW and key[1] == "top":
                if net.getName() in STATIC_NETS:
                    k = f"{net.getName()} {s[1]}"
                    static_top[k] = static_top.get(k, 0) + ln
                else:
                    in_top.add((s[1], net.getName()))
    info = {f"{ly} {sd}": {"um": round(um(v), 1), "nets": sorted(nets_over[(ly, sd)])[:5]}
            for (ly, sd), v in sorted(over.items())}
    report("over_macro_routing", not in_obs and not in_top,
           "no foreign signal wire inside the receiver's LEF obstructions (Metal1-3 over its core), and no "
           "switching net on Metal1-3 in its top margin beside the six RX input strips (the static link-select "
           "nets LINK_SEL / lvds_en are listed, not graded); other crossings (the bottom and side margins, "
           "Metal4/5) are allowed and only reported",
           {"inside_obstructions": sorted(in_obs), "metal1_3_top_margin": sorted(in_top),
            "static_nets_in_top_margin_um": {k: round(um(v), 1) for k, v in sorted(static_top.items())},
            "crossings_by_layer_and_side": info})
else:
    print("[SKIP] lvds_routes, over_macro_routing: the LVDS nets carry no routing yet")

# 9. every pin against the official template
off = open(OFFICIAL).read()
odbu = int(re.search(r"UNITS DISTANCE MICRONS (\d+)", off).group(1))
opins = {}
for blk in off.split("\nPINS ", 1)[1].split("END PINS")[0].split(" ;\n"):
    m = re.search(r"-\s+(\S+)\s+\+\s+NET\s+\S+.*?\+\s+USE\s+(\w+)", blk, re.S)
    if m:
        opins[m.group(1)] = (m.group(2), sorted(
            (l, round(int(a) * dbu / odbu), round(int(b) * dbu / odbu), round(int(c) * dbu / odbu),
             round(int(d) * dbu / odbu))
            for l, a, b, c, d in re.findall(r"LAYER\s+(\S+)\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)", blk)))
dpins = {}
for n, bt in bterms.items():
    dpins[n] = sorted((bx.getTechLayer().getName(), bx.xMin(), bx.yMin(), bx.xMax(), bx.yMax())
                      for bp in bt.getBPins() for bx in bp.getBoxes())
o_missing = sorted(n for n in opins if n not in dpins)
o_extra = sorted(n for n in dpins if n not in opins)
o_bad, n_exact, n_bar, n_power = [], 0, 0, 0
for n, (use, rects) in opins.items():
    if n not in dpins:
        continue
    got = dpins[n]
    if use in ("POWER", "GROUND"):
        ok = all(r in got for r in rects)
        n_power += ok
    elif len(rects) > 1:
        bar = [(rects[0][0], min(r[1] for r in rects), min(r[2] for r in rects),
                max(r[3] for r in rects), max(r[4] for r in rects))]
        ok = got == bar
        n_bar += ok
    else:
        ok = got == rects
        n_exact += ok
    if not ok:
        o_bad.append(n)
report("official_template", not o_missing and not o_extra and not o_bad,
       f"the {len(opins)} pins of the official template, no other pin: one-rectangle pins with exactly the official "
       "box, each multi-finger analog pin as ONE box = the bounding box of its official fingers, the power pins "
       "carrying every official rectangle",
       f"{len(opins) - len(o_missing)} of {len(opins)} present (missing {o_missing}, extra {o_extra}); exact "
       f"{n_exact}, analog bars {n_bar}, power pins complete {n_power}; mismatches {o_bad}")

# 10. footprint inside the official die
die = block.getDieArea()
odie = [round(int(v) * dbu / odbu) for v in re.search(
    r"DIEAREA\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)\s+\(\s*(-?\d+)\s+(-?\d+)\s*\)", off).groups()]
bb = block.getBBox()
inst_x = max(i.getBBox().xMax() for i in block.getInsts())
inst_y = max(i.getBBox().yMax() for i in block.getInsts())
sw = [b for n in block.getNets() if n.isSpecial() for s in n.getSWires() for b in s.getWires()]
sw_x = max(b.xMax() for b in sw) if sw else 0
inside = (bb.xMin() >= odie[0] and bb.yMin() >= odie[1] and bb.xMax() <= odie[2] and bb.yMax() <= odie[3])
report("footprint", [die.xMin(), die.yMin(), die.xMax(), die.yMax()] == odie and inside,
       f"die = the official {um(odie[2]):g} x {um(odie[3]):g} um, and the bounding box of everything in the block "
       "inside it",
       f"die {um(die.xMax()):g} x {um(die.yMax()):g} um; block bounding box x {um(bb.xMin()):.2f}-{um(bb.xMax()):.2f}, "
       f"y {um(bb.yMin()):.2f}-{um(bb.yMax()):.2f} um; furthest cell or macro edge x {um(inst_x):.2f} / "
       f"y {um(inst_y):.2f} um; furthest power wire x {um(sw_x):.2f} um")

# 11. ESD geometry against the pads and the receiver pins
def pin_rects(ins, pname, layer):
    sx, sy = ins.getLocation()
    return [odb.Rect(b.xMin() + sx, b.yMin() + sy, b.xMax() + sx, b.yMax() + sy)
            for mt_ in ins.getMaster().getMTerms() if mt_.getName() == pname
            for mp in mt_.getMPins() for b in mp.getGeometry()
            if b.getTechLayer() is not None and b.getTechLayer().getName() == layer]


geo, bad11 = {}, []
rx_top = block.findInst(MACRO).getBBox().yMax()
for port, mpin in LVDS_PORTS.items():
    e = esd_inst.get(port)
    if e is None or port not in bterms:
        bad11.append(port)
        continue
    pad = [bx for bp in bterms[port].getBPins() for bx in bp.getBoxes()]
    a = pin_rects(e, "ASIG5V", "Metal2")
    t = pin_rects(e, "to_gate", "Metal2")
    r = pin_rects(block.findInst(MACRO), mpin, "Metal3")
    ok = (len(pad) == 1 and len(a) == 1 and len(t) == 1 and len(r) == 1
          and a[0].xMin() == pad[0].xMin() and a[0].xMax() == pad[0].xMax()
          and t[0].xMin() <= r[0].xMin() and r[0].xMax() <= t[0].xMax()
          and t[0].yMin() - rx_top == int(round(0.5 * dbu)) and r[0].yMax() == rx_top)   # LEF pin lifted 0.5 um
          # (so OpenDB does not take the Metal2 / Metal3 pin pair for an abutment connection)
    geo[port] = {"pad_x": [round(um(pad[0].xMin()), 3), round(um(pad[0].xMax()), 3)] if pad else None,
                 "ASIG5V_x": [round(um(a[0].xMin()), 3), round(um(a[0].xMax()), 3)] if a else None,
                 "to_gate_x": [round(um(t[0].xMin()), 3), round(um(t[0].xMax()), 3)] if t else None,
                 mpin + "_x": [round(um(r[0].xMin()), 3), round(um(r[0].xMax()), 3)] if r else None}
    if not ok:
        bad11.append(port)
report("esd_geometry", not bad11,
       "each ESD cell's ASIG5V bar = its pad pin's x span exactly; its to_gate pin covers its RX pin's x and starts "
       "0.5 um above the receiver's top edge (the ESD row abuts the receiver; the drawn stub reaches the edge)",
       geo if not bad11 else {"bad": bad11, "geometry": geo})

print(f"INTEGRATION_CHECKS {'PASS' if fails == 0 else 'FAIL'} ({fails} failed)")
if OUT:
    json.dump(res, open(OUT, "w"), indent=1)
