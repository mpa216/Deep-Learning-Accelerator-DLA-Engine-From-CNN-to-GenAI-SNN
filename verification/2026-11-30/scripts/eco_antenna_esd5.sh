#!/usr/bin/env bash
# Antenna ECO on run acv_mb_esd5 -> run acv_mb_esd5e (2026-12-02).  Inside apic_headless, from the worktree root:
#   bash verification/2026-11-30/scripts/eco_antenna_esd5.sh
# acv_mb_esd5 routed DRC-clean and LVS-clean but kept two antenna violations (both checkers: OpenROAD after detailed
# routing and the KLayout foundry deck): wire596/A (Metal3 1.08x) and wire115/A (Metal4 1.05x), whose diodes had been
# legalized 126-173 um away in a crowded SRAM channel.  This script:
#   1. writes the step config (eco_antenna_esd5.py) and runs LibreLane's Odb.InsertECODiodes on the state right before
#      detailed routing (step 46): one diode AT each pin (other cells locked, nearest free gap: 2.2 um away), global
#      routes updated for the two nets only.  The PATH puts the flow's own OpenROAD first: the container's newer
#      OpenROAD writes a database schema (0.129) the flow cannot read (0.126);
#   2. continues the flow as run acv_mb_esd5e from detailed routing to Odb.CellFrequencyTables on that database;
#   3. power weld + sign-off tail (build_acv_lvds_connected.sh with SKIP_HARDEN=1).
set -eu
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT"
export PATH=/foss/tools/openroad-librelane/bin:$PATH
E=verification/2026-11-30/work/eco_esd5
mkdir -p $E
if [ ! -f $E/out/dla_engine_chip.odb ]; then
  python3 verification/2026-11-30/scripts/eco_antenna_esd5.py
  ( cd $E && python3 -m librelane.steps run --id Odb.InsertECODiodes -c config.json \
      -i $ROOT/librelane/runs/acv_mb_esd5/46-openroad-stamidpnr-3/state_out.json -o out > run.txt 2>&1 )
fi
# the step writes its own outputs with paths relative to its directory: make them absolute
python3 - "$ROOT/$E" <<'PY'
import json, os, sys
e = sys.argv[1]
s = json.load(open(f"{e}/out/state_out.json"))
for k, v in s.items():
    if isinstance(v, str) and not os.path.isabs(v):
        s[k] = os.path.join(e, v)
json.dump(s, open(f"{e}/state_eco.json", "w"), indent=1)
print({k: v for k, v in s.items() if k in ("odb", "def", "nl", "pnl")})
PY
cd librelane
librelane config_acv_lvds.yaml --run-tag acv_mb_esd5e --from OpenROAD.DetailedRouting --to Odb.CellFrequencyTables \
    -i "$ROOT/$E/state_eco.json"
SKIP_HARDEN=1 bash lvds/build_acv_lvds_connected.sh acv_mb_esd5e
