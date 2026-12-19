#!/usr/bin/env python3
"""Check the submission against the organizers' rules of 2026-12-01 (chipathon Discord) and 2026-12-16.

    python3 verification/2026-12-03/scripts/check_organizer_rules.py [--template DEF] [--json OUT] [--ip-root DIR]

Run inside apic_headless (it needs the klayout Python module).  It reads lvs_config.json, info.yaml, the GDS that
lvs_config.json names and the netlists it lists, and prints expected next to actual for each rule.  Netlists the
config takes from the organizers' common IP area ($IP_ROOT) are read from --ip-root (default: the IP_ROOT
environment variable); without either, from our local mirrors of those libraries (IP_MIRRORS below), which are
byte-identical to upstream for every file the design uses (verification/2026-12-19/README.md).

  R1 devices    the device types in the layout (they are frozen once the final configuration forms go out):
                PDK marker layers per block, and the leaf device models in the LVS netlists
  R2 file size  every file the submission needs is below GitHub's 100 MB limit (gzip anything bigger)
  R3 PR_bndry   exactly one PR_bndry (0/0) shape in the top cell, equal to the template's DIEAREA, and nothing
                drawn outside it
  R4 hierarchy  the GDS is hierarchical: standard cells and macros are cell instances, not flattened shapes
                (repeated on 2026-12-16: "DO NOT flatten digital layouts")
  R5 netlists   no cell is defined twice in the netlists lvs_config.json lists (within a file or across files)
  R6 names      the top-level names match by case: TOP_SOURCE, TOP_LAYOUT, the GDS top cell, the GDS file
                name and the Verilog top module
  R7 TOP_LAYOUT TOP_LAYOUT is literally the same string as TOP_SOURCE
  and, from the organizers' earlier notes (layout_announcement/layout_info.txt):
  R8 pins       the info.yaml pins are the organizers' user pins, and every project pin they map them to
                (A56_ACV_interface.yaml: SCLK -> SCLK_CS, SCLK_SL, ..., SCLK_IN) has a text label in the top cell
  R9 cell names our own cells (outside the shared standard-cell and SRAM IP) without the a56_ prefix, which
                could clash with another team's cells when the chip GDS is merged (information only)
  and, from 2026-12-16 (Mitch Bailey on Discord; d-m-bailey's lvs_config.json on the A56 issue):
  R10 common IP standard cells and IP come from the organizers' common area ($IP_ROOT), not from our repo or our
                own spice files; only our own macros and netlist come from $UPRJ_ROOT; and lvs_config.json is
                the file the organizers posted (verification/2026-12-19/lvs_config_organizers_2026-12-16.json)
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import klayout.db as kdb
import yaml

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE = ROOT / "layout_announcement/A56.def_2026-12-02/A56/project_defs/ACV/A56_ACV.def"
INTERFACE = TEMPLATE.parent / "A56_ACV_interface.yaml"
SHARED_IP = ("gf180mcu_as_sc_mcu7t3v3__", "gf180mcu_ocd_ip_sram__")   # libraries every team may use
SHARED_LIBS = ("gf180mcu_as_sc_mcu7t3v3", "gf180mcu_ocd_ip_sram")      # their names in netlist paths
# Local stand-ins for the organizers' $IP_ROOT (layout of their paths: $IP_ROOT/<library repo>/...).
IP_MIRRORS = {
    "gf180mcu_as_sc_mcu7t3v3/": ROOT / "3V3lib/gf180mcu_as_sc_mcu7t3v3-main",   # upstream repo layout
    "gf180mcu_ocd_ip_sram/cells/": ROOT,          # cells/<macro>/<file> -> <macro>/<file> at the repo root
}
ORGANIZERS_CFG = ROOT / "verification/2026-12-19/lvs_config_organizers_2026-12-16.json"
GITHUB_LIMIT = 100 * 1024 ** 2      # GitHub rejects files above 100 MB
GITHUB_WARN = 50 * 1024 ** 2        # and warns above 50 MB

# Marker / mask layers of the GF180MCU PDK (gf180mcu.lyp) that identify device families.
DEVICE_LAYERS = {
    (55, 0): "Dualgate (5 V / 6 V gate oxide)",
    (112, 1): "V5_XTOR (5 V transistor marker)",
    (5, 0): "NAT (native transistor)",
    (12, 0): "DNWELL (deep n-well)",
    (204, 0): "LVPWELL",
    (49, 0): "SAB (unsalicided poly / diffusion)",
    (62, 0): "Resistor",
    (110, 5): "RES_MK (resistor marker)",
    (123, 5): "HVPOLYRS (high-value poly resistor)",
    (227, 0): "FHRES",
    (117, 5): "CAP_MK (MIM capacitor)",
    (117, 10): "MIM_L_MK",
    (75, 0): "FuseTop (MIM top plate)",
    (166, 5): "MOS_CAP_MK",
    (115, 5): "DIODE_MK",
    (24, 0): "ESD implant",
    (24, 5): "ESD_MK",
    (241, 0): "Schottky_diode",
    (178, 0): "ZENER",
    (118, 5): "LVS_BJT",
    (127, 5): "DRC_BJT",
    (226, 0): "LDMOS_XTOR",
    (173, 5): "OTP_MK",
    (80, 5): "EFUSE_MK",
    (220, 0): "POLYFUSE",
    (151, 5): "IND_MK (inductor)",
    (108, 5): "SramCore",
}
UNIQUE_PREFIXES = ("gf180mcu_as_sc_mcu7t3v3__", "gf180mcu_ocd_ip_sram__", "a56_", "dla_engine_chip")

results = []


def record(rule, check, expected, actual, verdict):
    results.append(dict(rule=rule, check=check, expected=expected, actual=actual, verdict=verdict))
    print(f"[{verdict:4}] {rule:3} {check}\n         expected: {expected}\n         actual:   {actual}")


def expand(value, env):
    for _ in range(5):
        new = re.sub(r"\$(\w+)", lambda m: env.get(m.group(1), m.group(0)), value)
        if new == value:
            break
        value = new
    return value


def resolve(value, env):
    """A path of lvs_config.json -> Path.  $IP_ROOT (the organizers' common IP area) is env["IP_ROOT"] when given;
    otherwise $IP_ROOT/<library>/... maps onto our local mirror of that library (IP_MIRRORS)."""
    path = expand(value, env)
    if path.startswith("$IP_ROOT/"):
        rest = path[len("$IP_ROOT/"):]
        for prefix, local in IP_MIRRORS.items():
            if rest.startswith(prefix):
                return local / rest[len(prefix):]
    return Path(path)


def rel(path):
    """Path relative to the repo when inside it, else absolute (files of the common IP area)."""
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def read_template(path):
    text = path.read_text()
    units = int(re.search(r"UNITS\s+DISTANCE\s+MICRONS\s+(\d+)", text).group(1))
    x0, y0, x1, y1 = map(int, re.search(r"DIEAREA\s*\(\s*(-?\d+)\s+(-?\d+)\s*\)\s*\(\s*(-?\d+)\s+(-?\d+)\s*\)",
                                        text).groups())
    design = re.search(r"^DESIGN\s+(\S+)\s*;", text, re.M).group(1)
    return design, units, (x0 / units, y0 / units, x1 / units, y1 / units)


def spice_lines(path):
    """Logical lines of a SPICE file: continuations joined, comments dropped."""
    out = []
    for raw in path.read_text(errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("*"):
            continue
        line = line.split(";")[0].split(" $ ")[0].rstrip()
        if line.startswith("+") and out:
            out[-1] += " " + line[1:].strip()
        else:
            out.append(line)
    # parameters may be written "w = '2*0.5u'": glue "=" and drop the expressions, so that every
    # name=value pair is one token
    return [re.sub(r"\s*=\s*", "=", re.sub(r"'[^']*'|\{[^}]*\}", "x", line)) for line in out]


def parse_spice(path):
    """-> (subckt names in order, includes, Counter of instance models)."""
    subckts, includes, models = [], [], Counter()
    for line in spice_lines(path):
        tok = line.split()
        head = tok[0].lower()
        if head == ".subckt" and len(tok) > 1:
            subckts.append(tok[1])
        elif head in (".include", ".inc", ".lib"):
            includes.append(" ".join(tok[1:]))
        elif head[0] in "xmdrcq" and not head.startswith("."):
            bare = [t for t in tok[1:] if "=" not in t]
            if not bare:
                continue
            if head[0] == "x":
                models[bare[-1]] += 1
            elif head[0] == "m" and len(bare) >= 5:
                models[bare[4]] += 1
            elif head[0] in "dq" and len(bare) >= 3:
                models[bare[-1]] += 1
            elif head[0] in "rc" and len(bare) >= 3 and not re.match(r"^[\d.+-]", bare[2]):
                models[bare[2]] += 1
    return subckts, includes, models


def parse_verilog(path):
    text = path.read_text(errors="replace")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return re.findall(r"^\s*module\s+([\\\w$]+)", text, re.M)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--template", default=str(TEMPLATE))
    ap.add_argument("--json", default=None, help="write the results here")
    ap.add_argument("--ip-root", default=os.environ.get("IP_ROOT"),
                    help="the organizers' common IP area (default: $IP_ROOT; without it, our local mirrors)")
    args = ap.parse_args()

    cfg_path = ROOT / "lvs_config.json"
    cfg = json.loads(cfg_path.read_text())
    env = {"UPRJ_ROOT": str(ROOT), "PDK": "gf180mcuD"}
    if args.ip_root:
        env["IP_ROOT"] = args.ip_root
    # Scalar keys in file order, as the organizers' set_lvs_env.py reads them (STD_CELL_LIBRARY, SRAM_MACRO,
    # TOP_SOURCE, TOP_LAYOUT, LAYOUT_FILE).  Their INCLUDE_CONFIGS also set TOP_SOURCE / TOP_LAYOUT / LAYOUT_FILE
    # (lvs_config.sram.json), but ours come after the include and win; R10 checks that order.
    for key, value in cfg.items():
        if isinstance(value, str):
            env[key] = expand(value, env)
    gds_path = resolve(cfg["LAYOUT_FILE"], env)
    spice_cfg = [f for f in cfg.get("LVS_SPICE_FILES", []) if f]
    spice_files = [resolve(f, env) for f in spice_cfg]
    verilog_files = [resolve(f, env) for f in cfg.get("LVS_VERILOG_FILES", []) if f]
    common = [p for f, p in zip(spice_cfg, spice_files) if f.startswith("$IP_ROOT/")]   # not part of our submission
    design, units, die = read_template(Path(args.template))
    print(f"repo      {ROOT}\ntemplate  {args.template} (DESIGN {design}, {units}/um, DIEAREA {die} um)\n"
          f"layout    {gds_path}\n$IP_ROOT  {args.ip_root or 'unset: our local mirrors (IP_MIRRORS)'}\n")

    # ---------------------------------------------------------------- R2 file sizes
    files = [gds_path] + [p for p in spice_files if p not in common] + verilog_files + [cfg_path, ROOT / "info.yaml"]
    missing = [str(f) for f in files if not f.exists()]
    big = [(rel(f), f.stat().st_size) for f in files if f.exists()]
    worst = max(big, key=lambda x: x[1])
    over = [b for b in big if b[1] > GITHUB_LIMIT]
    warn = [b for b in big if GITHUB_WARN < b[1] <= GITHUB_LIMIT]
    record("R2", "files the submission needs (in our repo) exist and fit GitHub (no file > 100 MB; gzip if bigger)",
           "all present, each < 100 MB (GitHub warns > 50 MB)",
           f"{len(files) - len(missing)}/{len(files)} present{' MISSING: ' + ', '.join(missing) if missing else ''};"
           f" largest {worst[0]} = {worst[1] / 1024 ** 2:.1f} MB",
           "FAIL" if missing or over else ("WARN" if warn else "PASS"))

    # ---------------------------------------------------------------- GDS
    ly = kdb.Layout()
    ly.read(str(gds_path))
    tops = ly.top_cells()
    top = tops[0]
    dbu = ly.dbu
    li_of = {(ly.get_info(i).layer, ly.get_info(i).datatype): i for i in ly.layer_indexes()}
    used = set(top.called_cells()) | {top.cell_index()}

    # R3 PR_bndry
    pr_li = li_of.get((0, 0))
    top_pr = [s for s in top.shapes(pr_li).each()] if pr_li is not None else []
    top_pr_boxes = [(round(s.bbox().left * dbu, 3), round(s.bbox().bottom * dbu, 3),
                     round(s.bbox().right * dbu, 3), round(s.bbox().top * dbu, 3)) for s in top_pr]
    exact = len(top_pr) == 1 and top_pr[0].is_box() and top_pr_boxes[0] == tuple(round(v, 3) for v in die)
    record("R3", "top cell has ONE PR_bndry (0/0) shape, exactly the template DIEAREA",
           f"1 box = {tuple(round(v, 3) for v in die)} um ({die[2] - die[0]:g} x {die[3] - die[1]:g})",
           f"{len(top_pr)} shape(s) in top cell '{top.name}': {top_pr_boxes}",
           "PASS" if exact else "FAIL")
    iface = yaml.safe_load(INTERFACE.read_text()) if INTERFACE.exists() else None
    if iface:
        slot = tuple(float(v) for v in iface["size_microns"])
        got = (top_pr_boxes[0][2] - top_pr_boxes[0][0], top_pr_boxes[0][3] - top_pr_boxes[0][1]) if top_pr_boxes \
            else None
        record("R3", "PR_bndry size = the slot size in the organizers' interface file (A56_ACV_interface.yaml)",
               f"{slot[0]:g} x {slot[1]:g} um (usable area {iface.get('usable_area')} um2)",
               f"{got[0]:g} x {got[1]:g} um" if got else "no boundary",
               "PASS" if got and abs(got[0] - slot[0]) < 1e-6 and abs(got[1] - slot[1]) < 1e-6 else "FAIL")
    sub_pr = Counter()
    if pr_li is not None:
        for ci in used:
            c = ly.cell(ci)
            if ci != top.cell_index() and not c.shapes(pr_li).is_empty():
                sub_pr[c.name] += c.shapes(pr_li).size()
    record("R3", "PR_bndry shapes inside sub-cells (macro / standard-cell boundaries, kept hierarchical)",
           "information only: only the top cell's boundary sets the block size",
           f"{sum(sub_pr.values())} shape(s) in {len(sub_pr)} sub-cell(s): " +
           (", ".join(f"{k} x{v}" for k, v in sorted(sub_pr.items())[:8]) or "none"),
           "INFO")
    phys = kdb.Box()
    for (lay, dt), li in li_of.items():
        if (lay, dt) == (0, 0):
            continue
        b = top.bbox(li) if hasattr(top, "bbox") else top.bbox_per_layer(li)
        if not b.empty():
            phys += b
    pb = (phys.left * dbu, phys.bottom * dbu, phys.right * dbu, phys.top * dbu)
    inside = pb[0] >= die[0] - 1e-9 and pb[1] >= die[1] - 1e-9 and pb[2] <= die[2] + 1e-9 and pb[3] <= die[3] + 1e-9
    record("R3", "everything drawn (all layers except 0/0) lies inside the template die",
           f"inside {tuple(round(v, 3) for v in die)} um",
           f"drawn bbox ({pb[0]:.3f}, {pb[1]:.3f}, {pb[2]:.3f}, {pb[3]:.3f}) um",
           "PASS" if inside else "FAIL")

    # R4 hierarchy
    n_inst = top.child_instances()
    n_children = len(list(top.each_child_cell()))
    hier = len(tops) == 1 and n_inst > 0 and n_children > 1
    record("R4", "layout is hierarchical (not flattened), one top cell",
           "1 top cell; standard cells and macros placed as cell instances",
           f"{len(tops)} top cell(s) ({', '.join(t.name for t in tops)}); {len(used)} cells used; "
           f"{n_inst} instances of {n_children} distinct child cells in the top cell",
           "PASS" if hier else "FAIL")

    # R8 pins vs info.yaml
    labels = defaultdict(set)
    for (lay, dt), li in li_of.items():
        for s in top.shapes(li).each():
            if s.is_text():
                labels[s.text_string].add(f"{lay}/{dt}")
    info_pins = re.findall(r"^\s*-\s*name:\s*([\w\[\]]+)", (ROOT / "info.yaml").read_text(), re.M)
    if iface:
        mapping = defaultdict(list)
        for p in iface["pins"]:
            mapping[p["user_pin_name"]].append(p["project_pin"])
        project = {pp for v in mapping.values() for pp in v}
        user_diff = sorted(set(info_pins) ^ set(mapping))
        unlabelled = sorted(project - set(labels))
        extra = sorted(set(labels) - project)
        record("R8", "info.yaml pins = the organizers' user pins; every mapped project pin labelled in the top cell",
               f"{len(mapping)} user pins = info.yaml; {len(project)} project pins, all labelled, no others",
               f"info.yaml {len(info_pins)} pins, interface {len(mapping)} user pins"
               + (f" (differ: {', '.join(user_diff)})" if user_diff else " (same set)")
               + f"; {len(project) - len(unlabelled)}/{len(project)} project pins labelled"
               + (f", missing {', '.join(unlabelled)}" if unlabelled else "")
               + (f"; extra labels {', '.join(extra)}" if extra else "; no extra labels"),
               "PASS" if not (user_diff or unlabelled or extra) else "FAIL")
    else:
        no_label = [p for p in info_pins if p not in labels and not any(l.startswith(p + "_") for l in labels)]
        record("R8", "every info.yaml pin has a text label (or name_* labels) in the top cell",
               f"{len(info_pins)} info.yaml pins, all labelled",
               f"{len(info_pins) - len(no_label)}/{len(info_pins)} labelled"
               + (f"; missing: {', '.join(no_label)}" if no_label else ""),
               "PASS" if not no_label else "FAIL")

    # R9 cell names: our own cells = everything outside the shared standard-cell and SRAM IP
    shared = set()
    for ci in top.each_child_cell():
        c = ly.cell(ci)
        if c.name.startswith(SHARED_IP):
            shared |= set(c.called_cells()) | {ci}
    own = sorted(ly.cell(ci).name for ci in used - shared)
    odd = [n for n in own if not n.startswith(UNIQUE_PREFIXES)]
    record("R9", "our own cells (outside the shared std-cell / SRAM IP) without the a56_ prefix (information only)",
           "a56_* or dla_engine_chip (unique to this project)",
           f"{len(used)} cells: {len(shared)} shared IP, {len(own)} own; {len(odd)} own without prefix: "
           f"{', '.join(odd[:12])}{' ...' if len(odd) > 12 else ''}",
           "INFO" if odd else "PASS")

    # R1 device marker layers, per top-level child block
    blocks = {}
    for ci in top.each_child_cell():
        c = ly.cell(ci)
        blocks[c.name] = set(c.called_cells()) | {ci}
    present = {}
    for key, desc in DEVICE_LAYERS.items():
        li = li_of.get(key)
        if li is None:
            continue
        holders = {ci for ci in used if not ly.cell(ci).shapes(li).is_empty()}
        if not holders:
            continue
        owners = set()
        for bname, cells in blocks.items():
            if holders & cells:
                owners.add("standard cells" if bname.startswith("gf180mcu_as_sc_mcu7t3v3__") else bname)
        if top.cell_index() in holders:
            owners.add(top.name + " (top)")
        present[f"{key[0]}/{key[1]} {desc}"] = sorted(owners)
    record("R1", "device marker layers in the layout, and which blocks carry them",
           "the device set stays as built once the configuration form is final",
           "; ".join(f"{k}: {', '.join(v)}" for k, v in present.items()) or "none",
           "INFO")

    # ---------------------------------------------------------------- R5 netlists
    defs = defaultdict(list)          # lower-case name -> [(file, exact name)]
    leaf_models = Counter()
    per_file = {}
    for f in spice_files:
        sub, inc, models = parse_spice(f)
        per_file[f] = (len(sub), inc)
        for s in sub:
            defs[s.lower()].append((f.name, s))
        leaf_models.update(models)
    for f in verilog_files:
        mods = parse_verilog(f)
        per_file[f] = (len(mods), [])
        for m in mods:
            defs[m.lower()].append((f.name, m))
    dups = {k: v for k, v in defs.items() if len(v) > 1}
    record("R5", "no cell defined twice across the lvs_config.json netlists (case-insensitive, SPICE rules)",
           "0 duplicate definitions",
           f"{len(defs)} definitions in {len(spice_files) + len(verilog_files)} files "
           f"({', '.join(f'{p.name}: {n}' for p, (n, _) in per_file.items())}); "
           f"{len(dups)} duplicate(s)" + (": " + "; ".join(f"{k} in {v}" for k, v in list(dups.items())[:6])
                                         if dups else ""),
           "PASS" if not dups else "FAIL")
    # The organizers' base config (extra_be_checks tech/gf180mcuD/lvs_config.base.json, every branch) also reads
    #     $PDK_ROOT/$PDK/libs.ref/$STD_CELL_LIBRARY/spice/*.spice
    # before our list, so a standard-cell library the config lists as well is read twice if their PDK carries it.
    lib = cfg.get("STD_CELL_LIBRARY", "")
    listed_std = [(f, p) for f, p in zip(spice_cfg, spice_files)
                  if lib and (f"/{lib}/" in str(p) or p.name.startswith(lib))]
    if listed_std:
        raw, path = listed_std[0]
        n_std = len(parse_spice(path)[0])
        src = "the common-area copy" if raw.startswith("$IP_ROOT/") else "our copy"
        record("R5", "the organizers' base config also reads $PDK_ROOT/$PDK/libs.ref/$STD_CELL_LIBRARY/spice/*.spice",
               "each cell read once",
               f"lvs_config.json also lists {src} of {lib} ({n_std} cells, {raw}): if the organizers' PDK carries "
               f"{lib}, netgen reads those {n_std} cells twice ('Duplicate cell'; the copy read last, the listed "
               "one, wins). Harmless: every cell the design uses is identical in upstream (their PDK and common "
               "area) and in our mirror (verification/2026-12-15/README.md, verification/2026-12-19/README.md)",
               "INFO")
    incs = {p.name: i for p, (_, i) in per_file.items() if i}
    record("R5", ".include / .lib statements inside those netlists (could pull in a second copy)",
           "none", json.dumps(incs) if incs else "none", "PASS" if not incs else "WARN")
    defined = set(defs)
    leaves = {m: n for m, n in leaf_models.items() if m.lower() not in defined}
    record("R1", "leaf device models instantiated in the LVS netlists",
           "the device set stays as built once the configuration form is final",
           ", ".join(f"{m} x{n}" for m, n in sorted(leaves.items(), key=lambda x: -x[1])),
           "INFO")

    # ---------------------------------------------------------------- R6 / R7 names
    vtop = [m for f in verilog_files for m in parse_verilog(f)]
    names6 = {
        "TOP_SOURCE": cfg["TOP_SOURCE"],
        "TOP_LAYOUT (expanded)": env["TOP_LAYOUT"],
        "GDS top cell": top.name,
        "GDS file name": gds_path.stem,
        "Verilog top module": vtop[0] if len(vtop) == 1 else ",".join(vtop),
    }
    same = len(set(names6.values())) == 1
    record("R6", "top-level block names match exactly, case included",
           f"all = '{cfg['TOP_SOURCE']}'",
           "; ".join(f"{k} '{v}'" for k, v in names6.items()),
           "PASS" if same else "FAIL")
    literal = cfg["TOP_LAYOUT"] == cfg["TOP_SOURCE"]
    record("R7", "TOP_LAYOUT is the same string as TOP_SOURCE in lvs_config.json",
           f"TOP_LAYOUT = \"{cfg['TOP_SOURCE']}\" (literally)",
           f"TOP_LAYOUT = \"{cfg['TOP_LAYOUT']}\" -> '{env['TOP_LAYOUT']}'",
           "PASS" if literal else ("WARN" if env["TOP_LAYOUT"] == cfg["TOP_SOURCE"] else "FAIL"))

    # ---------------------------------------------------------------- R10 common IP area (2026-12-16)
    own = [f for f in spice_cfg if not f.startswith("$IP_ROOT/")] + [f for f in cfg.get("LVS_VERILOG_FILES", []) if f]
    shared_elsewhere = [f for f in own if any(lib_ in expand(f, env) for lib_ in SHARED_LIBS)]
    not_uprj = [f for f in own if not f.startswith("$UPRJ_ROOT/")]
    common_missing = [rel(p) for p in common if not p.exists()]
    record("R10", "standard-cell / IP netlists come from the organizers' common area ($IP_ROOT), not from our repo",
           "every standard-cell and SRAM netlist under $IP_ROOT; only our own macros and netlist under $UPRJ_ROOT",
           f"$IP_ROOT: {', '.join(f for f in spice_cfg if f.startswith('$IP_ROOT/')) or 'none'}; "
           f"$UPRJ_ROOT: {', '.join(own)}; shared IP from elsewhere: {', '.join(shared_elsewhere) or 'none'}; "
           f"other roots: {', '.join(not_uprj) or 'none'}; $IP_ROOT files read from "
           f"{args.ip_root or 'our local mirrors'}{': MISSING ' + ', '.join(common_missing) if common_missing else ''}",
           "PASS" if common and not shared_elsewhere and not not_uprj and not common_missing else "FAIL")
    if ORGANIZERS_CFG.exists():
        ref = json.loads(ORGANIZERS_CFG.read_text())
        same_order = list(cfg.items()) == list(ref.items())
        diff_keys = sorted(k for k in set(cfg) | set(ref) if cfg.get(k) != ref.get(k))
        record("R10", "lvs_config.json is the file the organizers run (d-m-bailey, A56 issue, 2026-12-16)",
               f"same keys, values and key order as {rel(ORGANIZERS_CFG)} (order matters to their set_lvs_env.py: "
               "SRAM_MACRO before INCLUDE_CONFIGS, our TOP_* and LAYOUT_FILE after it)",
               "identical, same key order" if same_order else
               ("same content, different key order" if cfg == ref else f"differs in {', '.join(diff_keys)}"),
               "PASS" if same_order else ("WARN" if cfg == ref else "FAIL"))
    else:
        record("R10", "lvs_config.json is the file the organizers run (d-m-bailey, A56 issue, 2026-12-16)",
               f"{rel(ORGANIZERS_CFG)} present", "reference copy missing", "WARN")

    counts = Counter(r["verdict"] for r in results)
    print("\nsummary:", dict(counts))
    if args.json:
        Path(args.json).write_text(json.dumps(dict(template=args.template, layout=str(gds_path),
                                                   results=results, summary=counts), indent=1) + "\n")
    return 1 if counts.get("FAIL") else 0


if __name__ == "__main__":
    sys.exit(main())
