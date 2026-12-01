#!/usr/bin/env python3
"""Step config for LibreLane's Odb.InsertECODiodes on run acv_mb_esd5 (2026-12-02).

Run acv_mb_esd5 routed with DRC 0 and LVS clean, but two antenna violations remained after detailed routing, flagged by
both OpenROAD's check and the KLayout foundry deck (ANT.16 with ANT.4 / ANT.5):
  net2022 -> wire596/A  Metal3 1.08x      _11944_ -> wire115/A  Metal4 1.05x
Each net had an antenna diode, but legalization had put it 126-173 um from the pin in a crowded SRAM channel, so it
connected only through the upper metals and protected nothing.  The ECO step adds one diode per pin AT the pin (all other
cells locked, no padding, nearest free 2-site gap) and re-routes only those nets globally; detailed routing then runs
again on the otherwise unchanged design (verification/2026-11-30/scripts/eco_antenna_esd5.sh).
Writes verification/2026-11-30/work/eco_esd5/config.json.  Run from the worktree root."""
import json

SRC = "librelane/runs/acv_mb_esd5/44-openroad-repairantennas/config.json"   # has the DPL + GRT variables
d = json.load(open(SRC))
d["meta"]["step"] = "Odb.InsertECODiodes"
d["INSERT_ECO_DIODES"] = [{"target": "wire596/A", "placement": None},
                          {"target": "wire115/A", "placement": None}]
json.dump(d, open("verification/2026-11-30/work/eco_esd5/config.json", "w"), indent=1)
print("wrote config with", len(d), "keys")
