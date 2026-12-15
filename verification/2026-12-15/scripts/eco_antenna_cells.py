#!/usr/bin/env python3
"""Step config for LibreLane's Odb.InsertECODiodes on the standard-cell ECO (2026-12-15).

Run acv_mb_esd5c (corrected buff_8 / clkbuff_8 / dlybuff_2, re-routed from the acv_mb_esd5e database) routed with 0
DRC, but OpenROAD's post-route antenna check flagged one marginal net:
  net202 -> max_length201/A   Metal4   401.08 / 400 (1.003x)
As on 2026-12-02 (verification/2026-11-30/scripts/eco_antenna_esd5.py), the fix is one antenna diode AT the pin (all
other cells locked, nearest free gap), with only that net re-routed globally; detailed routing then runs again on the
otherwise unchanged database (eco_cells_run.sh with ECO_STATE pointing at this step's output).
Writes verification/2026-12-15/work/eco_ant/config.json.  Run from the worktree root (container paths):
    python3 eco_antenna_cells.py <inst/pin> [<inst/pin> ...]        (default: max_length201/A)"""
import json
import sys
from pathlib import Path

ROOT = "/foss/designs/.claude/worktrees/lvs-as-cell-fix"
SRC = "/foss/designs/.claude/worktrees/lvds-main-review/librelane/runs/acv_mb_esd5/44-openroad-repairantennas/config.json"
OLD = "/foss/pdks/gf180mcuD/libs.ref/gf180mcu_as_sc_mcu7t3v3"
NEW = f"{ROOT}/3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3"
d = json.load(open(SRC))
for k in ("LIB", "CELL_LEFS", "CELL_GDS", "CELL_SPICE_MODELS", "CELL_CDLS", "CELL_MAGS"):   # the corrected library
    if k in d:
        d[k] = json.loads(json.dumps(d[k]).replace(OLD, NEW))
d["meta"]["step"] = "Odb.InsertECODiodes"
d["INSERT_ECO_DIODES"] = [{"target": t, "placement": None} for t in (sys.argv[1:] or ["max_length201/A"])]
out = Path(f"{ROOT}/verification/2026-12-15/work/eco_ant")
out.mkdir(parents=True, exist_ok=True)
json.dump(d, open(out / "config.json", "w"), indent=1)
print("wrote", out / "config.json", "with", len(d), "keys; target", d["INSERT_ECO_DIODES"])
