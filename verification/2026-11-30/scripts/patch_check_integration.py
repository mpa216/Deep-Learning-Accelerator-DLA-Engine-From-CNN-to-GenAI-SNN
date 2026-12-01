#!/usr/bin/env python3
"""Extend librelane/lvds/check_integration.py for the secondary-ESD row (2026-11-30): the receiver's new origin,
the six ESD cells' placement, the pad -> ESD -> receiver net chain, ESD power vias, the halo cut around the ESD
cells, the ESD-to-RX hops, and the ESD geometry against pads and RX pins.  Exact, counted substitutions.
Run from the worktree root."""
fn = "librelane/lvds/check_integration.py"
s = open(fn).read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:90])
    s = s.replace(old, new)


rep('''  1. u_lvds is placed at the configured origin, orientation R0, and FIRM/LOCKED/PLACED.''',
    '''  1. u_lvds is placed at the configured origin, orientation R0, and FIRM/LOCKED/PLACED; so is each of the six
     secondary-ESD cells u_esd_* (a56_sec_esd, 2026-11-30).''')
rep('''  3. each LVDS_* net connects exactly its port and one u_lvds pin (no buffer, diode or other cell).
  4. u_lvds VDD/VSS are on DVDD/DVSS, and PDN vias land on the macro's Metal3 power straps.
  5. no standard cell overlaps the macro or its 10 um halo ("the cut" is respected).''',
    '''  3. each LVDS_* pad net connects exactly its port and its ESD cell's ASIG5V; each LVDS_G_* net exactly that ESD
     cell's to_gate and one u_lvds RX pin (no buffer, diode or other cell on either).
  4. u_lvds and every ESD cell: VDD/VSS on DVDD/DVSS, and PDN vias land on their Metal3 power straps / bars.
  5. no standard cell overlaps the receiver, an ESD cell, or their 10 um halos ("the cut" is respected).''')
rep('''  7. (routed designs) each LVDS_* net is a short drop under its own pad.''',
    '''  7. (routed designs) each LVDS_* net is a short drop under its own pad; each LVDS_G_* net a short hop from the
     ESD cell's to_gate stub to the RX pin below it.''')
rep(''' 10. the footprint: the die area is the official one, and everything in the block (cells, macros, the PDN ring,
     wires, pins) lies inside it.
"""''',
    ''' 10. the footprint: the die area is the official one, and everything in the block (cells, macros, the PDN ring,
     wires, pins) lies inside it.
 11. ESD geometry: each ESD cell's ASIG5V bar spans exactly its pad pin's x range, and its to_gate stub covers the x of
     the receiver RX pin it feeds; both sit on the receiver's top edge.
"""''')
rep('''ORIGIN_UM = (121.05, 875.80)''',
    '''ORIGIN_UM = (121.05, 800.15)            # 2026-11-30: 75.65 um lower, under the secondary-ESD row''')
rep('''LVDS_PORTS = {"LVDS_SCLK_P": "RX0_P", "LVDS_SCLK_N": "RX0_N", "LVDS_MOSI_P": "RX1_P",
              "LVDS_MOSI_N": "RX1_N", "LVDS_CSN_P": "RX2_P", "LVDS_CSN_N": "RX2_N"}''',
    '''LVDS_PORTS = {"LVDS_SCLK_P": "RX0_P", "LVDS_SCLK_N": "RX0_N", "LVDS_MOSI_P": "RX1_P",
              "LVDS_MOSI_N": "RX1_N", "LVDS_CSN_P": "RX2_P", "LVDS_CSN_N": "RX2_N"}
# secondary ESD (2026-11-30): pad net -> u_esd_<x>.ASIG5V | u_esd_<x>.to_gate -> LVDS_G_<x> -> u_lvds.RXk_<P|N>
ESD = {p: ("u_esd_" + p[5:].lower(), "LVDS_G_" + p[5:]) for p in LVDS_PORTS}
ESD_ORIGIN_UM = {p: (123.505 + 100.0 * k, 994.35) for k, p in enumerate(LVDS_PORTS)}   # pads N02..N07
ESD_SIZE_UM = (89.495, 75.65)
ESD_STUB_X_UM = (27.635, 56.235)        # to_gate stub x range inside the cell (macros/a56_sec_esd/geometry.json)''')

rep('''# 2. pins against the template''',
    '''esd_inst, esd_bad = {}, {}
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

# 2. pins against the template''')

rep('''# 3. analog nets touch only their port and the macro pin
bad = {}
for port, mpin in LVDS_PORTS.items():
    net = block.findNet(port)
    if net is None:
        bad[port] = "net missing"
        continue
    its = [(it.getInst().getName(), it.getMTerm().getName()) for it in net.getITerms()]
    bts = [bt.getName() for bt in net.getBTerms()]
    if its != [(MACRO, mpin)] or bts != [port]:
        bad[port] = {"iterms": its, "bterms": bts}
report("analog_nets_clean", not bad,
       "each LVDS_* net = its port + exactly one u_lvds pin (RX0_P..RX2_N), nothing else",
       "all six clean" if not bad else bad)''',
    '''# 3. analog nets: pad -> ESD ASIG5V, ESD to_gate -> receiver RX pin, nothing else on either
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
       "all twelve clean" if not bad else bad)''')

rep('''# 5. the cut: no standard cell inside the macro + halo''',
    '''# 4b. ESD cells: VDD/VSS on DVDD/DVSS and PDN vias landing on their Metal3 bars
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

# 5. the cut: no standard cell inside the macro + halo''')

rep('''keep = odb.Rect(bb.xMin() - h, bb.yMin() - h, bb.xMax() + h, bb.yMax() + h)
inside = []''',
    '''keep = odb.Rect(bb.xMin() - h, bb.yMin() - h, bb.xMax() + h, bb.yMax() + h)
keeps = [keep] + [odb.Rect(e.getBBox().xMin() - h, e.getBBox().yMin() - h, e.getBBox().xMax() + h,
                           e.getBBox().yMax() + h) for e in esd_inst.values()]
inside = []''')
rep('''    if b.xMax() > keep.xMin() and b.xMin() < keep.xMax() and b.yMax() > keep.yMin() and b.yMin() < keep.yMax():
        inside.append(it.getName())
report("cut_respected", not inside,
       f"no standard cell inside the macro + {HALO_UM:.0f} um halo, x {um(keep.xMin()):.2f}-{um(keep.xMax()):.2f}, "
       f"y {um(keep.yMin()):.2f}-{um(keep.yMax()):.2f} um",''',
    '''    if any(b.xMax() > k.xMin() and b.xMin() < k.xMax() and b.yMax() > k.yMin() and b.yMin() < k.yMax() for k in keeps):
        inside.append(it.getName())
report("cut_respected", not inside,
       f"no standard cell inside the receiver or an ESD cell + {HALO_UM:.0f} um halo (receiver x "
       f"{um(keep.xMin()):.2f}-{um(keep.xMax()):.2f}, y {um(keep.yMin()):.2f}-{um(keep.yMax()):.2f} um)",''')

rep('''    report("lvds_routes", not bad7,
           "each LVDS_* net routed as a short drop (< 100 um; the pad row is 39 um above the macro top) "
           "that stays under its own pad (x within the pad's pin span +- 5 um)",
           rt if not bad7 else {"bad": bad7, "routes": rt})''',
    '''    report("lvds_routes", not bad7,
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
           rg if not bad7b else {"bad": bad7b, "routes": rg})''')

rep('''print(f"INTEGRATION_CHECKS {'PASS' if fails == 0 else 'FAIL'} ({fails} failed)")''',
    '''# 11. ESD geometry against the pads and the receiver pins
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
          and t[0].yMin() == rx_top and r[0].yMax() == rx_top)
    geo[port] = {"pad_x": [round(um(pad[0].xMin()), 3), round(um(pad[0].xMax()), 3)] if pad else None,
                 "ASIG5V_x": [round(um(a[0].xMin()), 3), round(um(a[0].xMax()), 3)] if a else None,
                 "to_gate_x": [round(um(t[0].xMin()), 3), round(um(t[0].xMax()), 3)] if t else None,
                 mpin + "_x": [round(um(r[0].xMin()), 3), round(um(r[0].xMax()), 3)] if r else None}
    if not ok:
        bad11.append(port)
report("esd_geometry", not bad11,
       "each ESD cell's ASIG5V bar = its pad pin's x span exactly; its to_gate stub covers its RX pin's x, and both "
       "sit on the receiver's top edge (the ESD row abuts the receiver)",
       geo if not bad11 else {"bad": bad11, "geometry": geo})

print(f"INTEGRATION_CHECKS {'PASS' if fails == 0 else 'FAIL'} ({fails} failed)")''')
open(fn, "w").write(s)
print("patched", fn)
