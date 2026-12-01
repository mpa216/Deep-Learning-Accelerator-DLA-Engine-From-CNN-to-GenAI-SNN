#!/usr/bin/env python3
"""make_a56_sec_esd.py -- build the placeable secondary-ESD macro a56_sec_esd from the organizers' cell.

Source: sscs-chipathon-2026 resources/Analog/secondary_ESD_m2.gds (top cell io_secondary_5p0, Apache-2.0),
vendored in src/ and checked by SHA-256.  One instance sits between each LVDS pad (ASIG5V side) and the
receiver input (to_gate side): a 40 x 10 um ppolyf_u resistor (about 90 ohm) in series, and four
10 x 10 um 6 V diodes from to_gate to each rail (diode_pd2nw_06v0 to VDD, diode_nd2ps_06v0 to VSS).

The organizers' geometry is not edited.  This script only:
  1. prefixes every cell with a56_ (and drops KLayout's $n suffixes), so the merged chip GDS cannot collide
     with another team's copy -- or edit -- of the same cell names;
  2. builds the wrapper cell a56_sec_esd: the organizers' cell mirrored about the x axis (ASIG5V on the TOP
     edge, facing the pad above; to_gate on the BOTTOM edge, facing the receiver below), 5 um side margins,
     origin at the lower-left corner, pins on the top and bottom edges;
  3. adds two full-width Metal3 power bars (VSS low, VDD high) joined by Via2 arrays to the cell's own
     Metal2 VSS/VDD strips.  The chip PDN's vertical Metal4 stripes (75 um pitch) cross every bar and drop
     Via3 onto it, as they do on the SRAM and receiver Metal3 power pins (librelane/pdn_cfg.tcl);
  4. labels the four pins (Metal2: ASIG5V, to_gate; Metal3: VDD, VSS).
Outputs: gds/a56_sec_esd.gds, lef/a56_sec_esd.lef, lib/a56_sec_esd__<corner>.lib, verilog/a56_sec_esd.v,
geometry.json (every coordinate the LEF uses, for check scripts and the chip floorplan).
Run inside apic_headless, from anywhere:  python3 macros/a56_sec_esd/make_a56_sec_esd.py
"""
import hashlib
import json
import os

import klayout.db as kdb

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src", "secondary_ESD_m2.gds")
SRC_SHA256 = "2a84dd2e2e3ea40172d1a29f2b2ca74e8896bcee56d1b4e59e2beda6f77e7ca9"
NAME = "a56_sec_esd"

ML = MR = 5.0          # side margins (um): keep standard cells and their wells away from the 6 V wells
VSS_BAR = (8.0, 13.0)  # Metal3 VSS bar, y range in wrapper coordinates (inside the VSS strip's y range)
VDD_BAR = (36.0, 41.0)  # Metal3 VDD bar
BAR_INSET = 0.5        # bar ends inset from the wrapper's side edges
OBS_GAP = 0.30         # gap between a pin shape and the obstruction drawn around it (>= Metal spacing 0.28)
STUB_H = 6.25          # height of the to_gate pin stub on the bottom edge (pure to_gate Metal2 up to here)
# The LEF to_gate pin starts PIN_LIFT above the cell's bottom edge (the drawn Metal2 still reaches the edge).  When
# the pin touched the edge, it touched the receiver's RX pin of the abutting macro, and OpenDB's
# dbNet::isConnectedByAbutment() -- which compares the two pins' rectangles regardless of layer (Metal2 here,
# Metal3 there) -- reported the net as connected, so global routing skipped it: run acv_mb_esd4 left all six
# ESD-to-receiver nets unrouted and failed LVS.  Lifted, the router joins them with a short Metal3 hop and a Via2.
PIN_LIFT = 0.5
VIA, VSPACE, VENC = 0.26, 0.36, 0.20   # Via2: size, spacing (array rule V2.2b), metal enclosure

LAY = {"M1": (34, 0), "V1": (35, 0), "M2": (36, 0), "M2_LABEL": (36, 10),
       "V2": (38, 0), "M3": (42, 0), "M3_LABEL": (42, 10)}

CORNERS = {  # name: (process, temperature, voltage) -- same set as the SRAM and receiver views
    "tt_025C_3v30": (1.0, 25.0, 3.3),
    "ss_125C_3v00": (1.0, 125.0, 3.0),
    "ff_n40C_3v60": (1.0, -40.0, 3.6),
}
# Pin capacitance to ground (pF) at the LVDS common mode (1.2 V), ngspice AC on the extracted cell with the
# gf180mcuD typical models (check/pin_caps.log).  The 90 ohm resistor is in series, so at these frequencies
# both pins see the same diode capacitance.  Informational only: no timing arc runs through this cell.
PIN_CAP_PF = {"to_gate": 0.0, "ASIG5V": 0.0}   # filled from check/pin_caps.json when present
DIODE_AREA_UM2 = 800.0   # 4 x 100 um2 N+ (nd2ps) + 4 x 100 um2 P+ (pd2nw) on to_gate


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def main():
    got = sha256(SRC)
    assert got == SRC_SHA256, "source GDS changed: %s" % got

    ly = kdb.Layout()
    ly.read(SRC)
    dbu = ly.dbu

    def u(v):            # um -> dbu
        return int(round(v / dbu))

    def d(v):            # dbu -> um, rounded to the 0.005 grid
        return round(v * dbu, 4)

    tops = [c for c in ly.top_cells()]
    assert len(tops) == 1 and tops[0].name == "io_secondary_5p0", [c.name for c in tops]
    org = tops[0]

    # 1. a56_ prefix on every cell
    renames = {}
    for c in ly.each_cell():
        renames[c.cell_index()] = (c.name, "a56_" + c.name.split("$")[0])
    news = [n for _, n in renames.values()]
    assert len(set(news)) == len(news), news
    for ci, (_, new) in renames.items():
        ly.rename_cell(ci, new)

    # 2. wrapper: mirror about x (y -> -y), then shift so the cell's bbox sits at (ML, 0)
    bb = org.dbbox()
    W = round(ML + bb.width() + MR, 4)
    H = round(bb.height(), 4)
    tx, ty = ML - bb.left, bb.top
    wr = ly.create_cell(NAME)
    wr.insert(kdb.CellInstArray(org.cell_index(), kdb.Trans(0, True, u(tx), u(ty))))

    li = {k: ly.layer(*v) for k, v in LAY.items()}

    def region(key):
        return kdb.Region(wr.begin_shapes_rec(li[key])).merged()

    # pin labels of the organizers' cell, transformed into wrapper coordinates
    labels = {}
    it = wr.begin_shapes_rec(li["M2_LABEL"])
    while not it.at_end():
        sh = it.shape()
        if sh.is_text():
            t = sh.text.transformed(it.trans())
            labels[t.string] = kdb.Point(t.x, t.y)
        it.next()
    assert set(labels) == {"VDD", "VSS", "ASIG5V", "to_gate"}, labels

    m2 = region("M2")
    owner = {}
    for p in m2.each():
        hit = [n for n, pt in labels.items() if p.inside(pt)]
        assert len(hit) == 1, (hit, p.bbox())
        owner[hit[0]] = p
    assert set(owner) == set(labels)

    asig = owner["ASIG5V"].bbox()
    assert owner["ASIG5V"].num_points() == 4 and asig.top == u(H), asig
    tog = kdb.Region(owner["to_gate"])
    stub = (tog & kdb.Region(kdb.Box(0, 0, u(W), u(STUB_H)))).merged()
    assert stub.count() == 1 and stub.bbox().bottom == 0, stub
    stub_box = stub.bbox()
    assert stub.area() == stub_box.area(), "to_gate stub is not a rectangle"
    vdd_strip, vss_strip = owner["VDD"].bbox(), owner["VSS"].bbox()
    assert owner["VDD"].num_points() == 4 and owner["VSS"].num_points() == 4

    # the cell must have no Metal3 / Via2 of its own (the Metal2 version) -- the bars are free to go anywhere
    assert region("M3").is_empty() and region("V2").is_empty()

    # 3. Metal3 power bars + Via2 arrays onto the Metal2 strips
    bars = {"VSS": kdb.Box(u(BAR_INSET), u(VSS_BAR[0]), u(W - BAR_INSET), u(VSS_BAR[1])),
            "VDD": kdb.Box(u(BAR_INSET), u(VDD_BAR[0]), u(W - BAR_INSET), u(VDD_BAR[1]))}
    strips = {"VSS": vss_strip, "VDD": vdd_strip}
    nvia = {}
    for net, bar in bars.items():
        wr.shapes(li["M3"]).insert(bar)
        ov = bar & strips[net]
        assert not ov.empty() and ov.width() > u(2) and ov.height() > u(2), (net, ov)
        x0, y0 = ov.left + u(VENC), ov.bottom + u(VENC)
        nx = int((ov.width() - 2 * u(VENC) + u(VSPACE)) // u(VIA + VSPACE))
        ny = int((ov.height() - 2 * u(VENC) + u(VSPACE)) // u(VIA + VSPACE))
        # centre the array in the overlap
        sx = (ov.width() - 2 * u(VENC) - (nx * u(VIA) + (nx - 1) * u(VSPACE))) // 2
        sy = (ov.height() - 2 * u(VENC) - (ny * u(VIA) + (ny - 1) * u(VSPACE))) // 2
        for i in range(nx):
            for j in range(ny):
                xa = x0 + sx + i * u(VIA + VSPACE)
                ya = y0 + sy + j * u(VIA + VSPACE)
                wr.shapes(li["V2"]).insert(kdb.Box(xa, ya, xa + u(VIA), ya + u(VIA)))
        nvia[net] = nx * ny
        # this bar's vias sit only inside ov, which must not touch the other net's strip
        other = strips["VDD" if net == "VSS" else "VSS"]
        assert (ov & other).empty(), (net, ov, other)

    # 4. labels on the wrapper
    def label(key, text, box):
        c = box.center()
        wr.shapes(li[key]).insert(kdb.Text(text, kdb.Trans(c.x, c.y)))
    label("M2_LABEL", "ASIG5V", asig)
    label("M2_LABEL", "to_gate", stub_box)
    label("M3_LABEL", "VDD", bars["VDD"])
    label("M3_LABEL", "VSS", bars["VSS"])
    # 5. place-and-route boundary (PR_bndry, layer 0/0) = the LEF outline, so the GDS bbox equals the LEF SIZE
    #    (the side margins hold no drawn shape).  The foundry deck only grid- and angle-checks this layer.
    wr.shapes(ly.layer(0, 0)).insert(kdb.Box(0, 0, u(W), u(H)))

    out_gds = os.path.join(HERE, "gds", NAME + ".gds")
    opt = kdb.SaveLayoutOptions()
    opt.format = "GDS2"
    opt.gds2_write_timestamps = False      # reproducible bytes: same input -> same SHA-256
    # 1 nm database units like every other library in the chip (the organizers' file uses 5 nm): Magic's streamout
    # copies macro GDS read-only and refuses another scale ("Incompatible scale factor of 5e-09, must be 1e-9",
    # run acv_mb_esd2). Every coordinate is on the 5 nm grid, so the conversion is exact.
    opt.dbu = 0.001
    opt.add_cell(wr.cell_index())          # the wrapper and everything under it, nothing else
    ly.write(out_gds, opt)

    # ---- LEF ----------------------------------------------------------------------------------
    full = kdb.Region(kdb.Box(0, 0, u(W), u(H)))
    # the to_gate PIN starts PIN_LIFT above the bottom edge (see PIN_LIFT); the drawn stub below it is obstructed
    tog_pin = kdb.Box(stub_box.left, stub_box.bottom + u(PIN_LIFT), stub_box.right, stub_box.top)
    pin_m2 = kdb.Region(asig) + kdb.Region(tog_pin)
    obs_m2 = full - pin_m2.sized(u(OBS_GAP))
    # Metal3: open over the bars (power pins) and over the two signal pins, the to_gate column right down to the
    # bottom edge (the router reaches the stub with Metal3 coming up from the receiver's RX strip and drops a Via2
    # onto it); blocked elsewhere, so no wire runs over the 6 V wells and the to_gate comb.
    open_m3 = (kdb.Region(bars["VSS"]) + kdb.Region(bars["VDD"]) + kdb.Region(asig)
               + kdb.Region(stub_box)).sized(u(OBS_GAP))
    obs_m3 = full - open_m3

    def rects(reg):
        out = []
        for p in reg.merged().each():
            for t in p.decompose_trapezoids(kdb.Polygon.TD_htrapezoids):
                b = t.bbox()
                assert t.num_points() == 4 and t.area() == b.area(), "non-Manhattan OBS"
                out.append(b)
        return sorted(out, key=lambda b: (b.bottom, b.left))

    def r(b):
        return "RECT %.3f %.3f %.3f %.3f ;" % (d(b.left), d(b.bottom), d(b.right), d(b.top))

    cap = dict(PIN_CAP_PF)
    capf = os.path.join(HERE, "check", "pin_caps.json")
    if os.path.exists(capf):
        cap.update(json.load(open(capf)))

    lef = []
    lef.append("# %s.lef -- GENERATED by make_a56_sec_esd.py from src/secondary_ESD_m2.gds (sha256 %s,"
               % (NAME, SRC_SHA256))
    lef.append("# the organizers' io_secondary_5p0, Apache-2.0) mirrored about x, 5 um side margins, Metal3 VDD/VSS"
               " bars.  Do not edit by hand.")
    lef += ["VERSION 5.7 ;", "  NOWIREEXTENSIONATPIN ON ;", 'DIVIDERCHAR "/" ;', 'BUSBITCHARS "[]" ;',
            "MACRO %s" % NAME, "  CLASS BLOCK ;", "  FOREIGN %s 0 0 ;" % NAME, "  ORIGIN 0.000 0.000 ;",
            "  SIZE %.3f BY %.3f ;" % (W, H), "  SYMMETRY X Y ;"]

    def pin(name, use, layer, boxes, diff=None):
        lef.append("  PIN %s" % name)
        lef.append("    DIRECTION INOUT ;")
        lef.append("    USE %s ;" % use)
        if diff is not None:
            lef.append("    ANTENNADIFFAREA %.4f ;" % diff)
        lef.append("    PORT")
        lef.append("      LAYER %s ;" % layer)
        for b in boxes:
            lef.append("        " + r(b))
        lef.append("    END")
        lef.append("  END %s" % name)

    # ANTENNADIFFAREA: the eight diodes hang on to_gate; ASIG5V reaches them through the poly resistor,
    # which conducts during processing, so the same diodes protect it (the cell has no gate of its own).
    pin("ASIG5V", "SIGNAL", "Metal2", [asig], DIODE_AREA_UM2)
    pin("to_gate", "SIGNAL", "Metal2", [tog_pin], DIODE_AREA_UM2)
    pin("VDD", "POWER", "Metal3", [bars["VDD"]])
    pin("VSS", "GROUND", "Metal3", [bars["VSS"]])
    lef.append("  OBS")
    lef.append("      LAYER Metal1 ;")
    lef.append("        " + r(full.bbox()))
    lef.append("      LAYER Metal2 ;")
    lef += ["        " + r(b) for b in rects(obs_m2)]
    lef.append("      LAYER Metal3 ;")
    lef += ["        " + r(b) for b in rects(obs_m3)]
    lef.append("  END")
    lef.append("END %s" % NAME)
    lef.append("END LIBRARY")
    open(os.path.join(HERE, "lef", NAME + ".lef"), "w").write("\n".join(lef) + "\n")

    # ---- Liberty (blackbox: pins, capacitance, no arcs) ------------------------------------------
    for cname, (proc, temp, volt) in CORNERS.items():
        lib = ["/* %s__%s.lib -- GENERATED by make_a56_sec_esd.py.  Blackbox Liberty of the secondary-ESD cell:"
               % (NAME, cname),
               "   two analog pins joined by a 90 ohm poly resistor, diode capacitance from check/pin_caps.json,",
               "   no timing arcs (the LVDS pad nets are analog and untimed).  Do not edit by hand. */",
               "library (%s__%s) {" % (NAME, cname),
               "  delay_model : table_lookup;", '  time_unit : "1ns";', '  voltage_unit : "1V";',
               '  current_unit : "1mA";', '  pulling_resistance_unit : "1kohm";', '  leakage_power_unit : "1nW";',
               "  capacitive_load_unit (1, pf);",
               "  nom_process : %.1f;" % proc, "  nom_temperature : %.1f;" % temp, "  nom_voltage : %.2f;" % volt,
               "  operating_conditions (%s) {" % cname, "    process : %.1f;" % proc,
               "    temperature : %.1f;" % temp, "    voltage : %.2f;" % volt, "  }",
               "  default_operating_conditions : %s;" % cname,
               "  voltage_map (VDD, %.2f);" % volt, "  voltage_map (VSS, 0.0);",
               "  default_max_transition : 1.000;",
               "  input_threshold_pct_rise : 50.0;", "  input_threshold_pct_fall : 50.0;",
               "  output_threshold_pct_rise : 50.0;", "  output_threshold_pct_fall : 50.0;",
               "  slew_lower_threshold_pct_rise : 10.0;", "  slew_upper_threshold_pct_rise : 90.0;",
               "  slew_lower_threshold_pct_fall : 10.0;", "  slew_upper_threshold_pct_fall : 90.0;",
               "  slew_derate_from_library : 1.0;",
               "  cell (%s) {" % NAME, "    area : %.2f;" % (W * H), "    is_macro_cell : true;",
               "    dont_touch : true;", "    dont_use : true;",
               "    pg_pin (VDD) {", "      voltage_name : VDD;", "      pg_type : primary_power;", "    }",
               "    pg_pin (VSS) {", "      voltage_name : VSS;", "      pg_type : primary_ground;", "    }"]
        for p in ("ASIG5V", "to_gate"):
            lib += ["    pin (%s) {" % p, "      direction : inout;", "      related_power_pin : VDD;",
                    "      related_ground_pin : VSS;", "      is_analog : true;",
                    "      capacitance : %.5f;" % cap.get(p, 0.0), "    }"]
        lib += ["  }", "}"]
        open(os.path.join(HERE, "lib", "%s__%s.lib" % (NAME, cname)), "w").write("\n".join(lib) + "\n")

    geo = {"name": NAME, "source": "src/secondary_ESD_m2.gds", "source_sha256": SRC_SHA256,
           "size_um": [W, H], "org_bbox_um": [bb.left, bb.bottom, bb.right, bb.top],
           "transform": "mirror about x, then shift (%.3f, %.3f) um" % (tx, ty),
           "cells_renamed": {o: n for o, n in renames.values()},
           "ASIG5V_m2": [d(asig.left), d(asig.bottom), d(asig.right), d(asig.top)],
           "to_gate_stub_m2": [d(stub_box.left), d(stub_box.bottom), d(stub_box.right), d(stub_box.top)],
           "to_gate_lef_pin_m2": [d(tog_pin.left), d(tog_pin.bottom), d(tog_pin.right), d(tog_pin.top)],
           "to_gate_full_bbox_m2": [d(x) for x in (owner["to_gate"].bbox().left, owner["to_gate"].bbox().bottom,
                                                   owner["to_gate"].bbox().right, owner["to_gate"].bbox().top)],
           "VDD_strip_m2": [d(vdd_strip.left), d(vdd_strip.bottom), d(vdd_strip.right), d(vdd_strip.top)],
           "VSS_strip_m2": [d(vss_strip.left), d(vss_strip.bottom), d(vss_strip.right), d(vss_strip.top)],
           "VDD_bar_m3": [d(x) for x in (bars["VDD"].left, bars["VDD"].bottom, bars["VDD"].right, bars["VDD"].top)],
           "VSS_bar_m3": [d(x) for x in (bars["VSS"].left, bars["VSS"].bottom, bars["VSS"].right, bars["VSS"].top)],
           "via2_count": nvia, "pin_cap_pf": cap, "gds_sha256": sha256(out_gds)}
    json.dump(geo, open(os.path.join(HERE, "geometry.json"), "w"), indent=1)
    print(json.dumps(geo, indent=1))


if __name__ == "__main__":
    main()
