#!/usr/bin/env python3
"""Correct rows of logs/digital_summary.tsv after the first run (2026-11-28).

The first run counted formal properties as `cell $assert` and found 0 everywhere; Yosys 0.64 keeps them as
`$check` cells with a FLAVOR attribute, so F1-F4 are re-counted from the same proof models (no proof re-run:
the models in work/digital/formal/*/model/design.il are the ones those proofs used). digital_suite.sh is fixed
for any re-run. S1 and U1 get the facts read from their raw outputs."""
import csv
import glob
import os

here = os.path.dirname(os.path.abspath(__file__))
p = glob.glob(os.path.join(here, "..", "logs", "d*tal_summary.tsv"))[0]
rows = list(csv.reader(open(p), delimiter="\t"))
fix = {
    "F1": ("formal dla_controller prove (k-induction)", "proof passes with real properties (record: 6)",
           "PASS (k-induction); 5 assert + 1 assume properties in the proof model (Yosys $check cells)", "PASS"),
    "F2": ("formal dla_serial_bridge prove",
           "record (LVDS_INTEGRATION.md s6): VACUOUS, Yosys drops the SystemVerilog bind -> 0 properties",
           "sby reports PASS, but the proof model holds 0 assert / 0 assume / 0 cover properties: it proves nothing (confirmed)",
           "VACUOUS"),
    "F3": ("formal dla_link_sel prove (k-induction, depth 70)", "passes, non-vacuous (record: 6 asserts + 1 assume)",
           "PASS; 6 assert + 1 assume + 2 cover properties in the proof model", "PASS"),
    "F4": ("formal dla_link_sel cover (depth 80)", "both covers reached (record: step 67 LVDS on, step 68 off again)",
           "PASS; c_active reached at step 67, c_back_off at step 68", "PASS"),
    "S1": ("hand-written SDC (constraints/dla_engine_chip.sdc) on the committed LVDS netlist, tt, no parasitics",
           "real 40 ns clock; every input and output constrained",
           "real 40 ns clock; setup +26.746 ns, hold +0.076 ns, 0 violations; BUT lvds_rx_x3 black-boxed (no Liberty "
           "loaded by validate_sdc.tcl) and LINK_SEL / LVDS_* absent from the SDC (unconstrained)", "GAP"),
    "U1": ("pyuvm/cocotb UVM env on dla_engine_top", "all transactions pass, functional coverage closed",
           "1 test, 23 transactions (7 directed + 16 random), 16/16 C values each; coverage op_kind 2/2, a_corner 4/4, "
           "b_corner 4/4, sign_cross 4/4, c_sign 3/3", "PASS"),
}
done = []
for r in rows[1:]:
    if r[0] in fix:
        r[1], r[3], r[4], r[5] = fix[r[0]]
        done.append(r[0])
csv.writer(open(p, "w", newline=""), delimiter="\t").writerows(rows)
print("patched", done)
