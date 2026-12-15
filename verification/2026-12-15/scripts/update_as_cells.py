#!/usr/bin/env python3
"""Bring selected cells of our vendored gf180mcu_as_sc_mcu7t3v3 snapshot up to the upstream library, view by view.

Our snapshot (3V3lib/gf180mcu_as_sc_mcu7t3v3-main, taken 2026-06-12) predates two upstream fixes:
  d767783 (2026-06-21) "Slight improvement to delay buffer."  -> dlybuff_2 (one nfet 0.375 -> 0.36 um, one pfet
                                                                 0.605 -> 0.585 um)
  fa158eb (2026-07-14) "EMERGENCY HOTFIX UPDATE NOW!"         -> buff_8, clkbuff_8 (one output finger had its drain
                                                                 on the internal node: a diode-connected nfet/pfet
                                                                 pair, ~0.3-0.4 mA static current per cell)
For each named cell this replaces, in our copy, exactly that cell's block in the text views (LEF MACRO, SPICE and CDL
.subckt, the Liberty cell group of each corner) and its .mag file, with the upstream version. Every other cell, and
every other file (our libs.tech fixes, the Verilog models), is left byte-identical. The GDS views are done by
update_as_gds.py (KLayout).

usage: update_as_cells.py <upstream libs.ref/gf180mcu_as_sc_mcu7t3v3> <our libs.ref/gf180mcu_as_sc_mcu7t3v3> cell...
"""
import re
import shutil
import sys
from pathlib import Path

LIB = "gf180mcu_as_sc_mcu7t3v3"


def block_lines(text, start_re, end_re, name):
    """Return (start, end) line indices [start, end] of the block that starts at a line matching start_re."""
    lines = text.split("\n")
    s = next((i for i, l in enumerate(lines) if re.match(start_re, l)), None)
    if s is None:
        raise SystemExit(f"{name}: start of block not found ({start_re})")
    e = next((i for i in range(s + 1, len(lines)) if re.match(end_re, lines[i])), None)
    if e is None:
        raise SystemExit(f"{name}: end of block not found ({end_re})")
    return s, e


def brace_block(text, start_re, name):
    """Liberty: from the 'cell (X) {' line to its matching closing brace line."""
    lines = text.split("\n")
    s = next((i for i, l in enumerate(lines) if re.match(start_re, l)), None)
    if s is None:
        raise SystemExit(f"{name}: liberty cell group not found")
    depth = 0
    for i in range(s, len(lines)):
        depth += lines[i].count("{") - lines[i].count("}")
        if depth == 0:
            return s, i
    raise SystemExit(f"{name}: unbalanced braces")


def splice(ours_path, up_path, finder, cells, label):
    ours = Path(ours_path).read_text()
    up = Path(up_path).read_text()
    for c in cells:
        full = f"{LIB}__{c}"
        os_, oe = finder(ours, full)
        us, ue = finder(up, full)
        ol, ul = ours.split("\n"), up.split("\n")
        new_block = ul[us:ue + 1]
        changed = ol[os_:oe + 1] != new_block
        ours = "\n".join(ol[:os_] + new_block + ol[oe + 1:])
        print(f"  {label:28s} {c:10s} lines {os_ + 1}-{oe + 1} -> {len(new_block)} lines  {'replaced' if changed else 'already identical'}")
    Path(ours_path).write_text(ours)


def main():
    up_dir, our_dir, cells = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
    if not cells:
        raise SystemExit(__doc__)
    lef = lambda t, n: block_lines(t, rf"^MACRO {re.escape(n)}\s*$", rf"^END {re.escape(n)}\s*$", n)
    sub = lambda t, n: block_lines(t, rf"^\.subckt {re.escape(n)}\s", r"^\.ends", n)
    lib = lambda t, n: brace_block(t, rf"^\s*cell \(\s*\"?{re.escape(n)}\"?\s*\)\s*\{{", n)
    splice(our_dir / f"lef/{LIB}.lef", up_dir / f"lef/{LIB}.lef", lef, cells, "lef")
    splice(our_dir / f"spice/{LIB}.spice", up_dir / f"spice/{LIB}.spice", sub, cells, "spice")
    splice(our_dir / f"cdl/{LIB}.cdl", up_dir / f"cdl/{LIB}.cdl", sub, cells, "cdl")
    for corner in ("tt_025C_3v30", "ss_125C_3v00", "ff_n40C_3v60"):
        splice(our_dir / f"lib/{LIB}__{corner}.lib", up_dir / f"lib/{LIB}__{corner}.lib", lib, cells, f"lib {corner}")
    for c in cells:
        src, dst = up_dir / f"mag/{LIB}__{c}.mag", our_dir / f"mag/{LIB}__{c}.mag"
        same = dst.exists() and dst.read_bytes() == src.read_bytes()
        shutil.copyfile(src, dst)
        print(f"  {'mag':28s} {c:10s} {'already identical' if same else 'replaced'}")


if __name__ == "__main__":
    main()
