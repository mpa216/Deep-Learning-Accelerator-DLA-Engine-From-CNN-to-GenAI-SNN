#!/usr/bin/env bash
# Standard-cell ECO on the layout of record (run acv_mb_esd5e) -> runs acv_mb_esd5c / acv_mb_esd5ca (2026-12-15).
# Inside apic_headless, from this worktree's root:
#   bash verification/2026-12-15/scripts/eco_cells_run.sh acv_mb_esd5c                                  (cells only)
#   ECO_DIODES=max_length201/A bash verification/2026-12-15/scripts/eco_cells_run.sh acv_mb_esd5ca     (run of record)
#
# Why: the organizers' integrated LVS (SSCS_2026_09 v8-4, report of 2026-12-15) compares our layout against the
# current upstream gf180mcu_as_sc_mcu7t3v3, and three cells of our 2026-06-12 snapshot differ from it:
# buff_8 and clkbuff_8 (upstream hotfix fa158eb, 2026-07-14: one output finger was wired as a diode on the internal
# node) and dlybuff_2 (d767783, 2026-06-21: two transistors resized). 3V3lib/ now carries upstream's version of
# those three cells (update_as_cells.py, update_as_gds.py); this script rebuilds the layout with them:
#   1. eco_update_masters.py: in the database right before detailed routing (the same one acv_mb_esd5e routed: run
#      acv_mb_esd5 step 46 + the two antenna ECO diodes), replace the three masters' abstracts with the corrected LEF
#      (same footprint; buff_8 / clkbuff_8 Y and A pins moved). Placement and global routes are untouched;
#   2. detailed routing -> fill -> cell tables (LibreLane, config_acv_lvds.yaml), then the power weld and the
#      sign-off tail (build_acv_lvds_connected.sh, SKIP_HARDEN=1, EXPORT=1), every step reading the corrected
#      library views from 3V3lib/ (-c overrides below) instead of the snapshot copy in /foss/pdks.
set -eu
ROOT=/foss/designs/.claude/worktrees/lvs-as-cell-fix
TAG=${1:-acv_mb_esd5c}
cd "$ROOT"
export PATH=/foss/tools/openroad-librelane/bin:$PATH    # the flow's OpenROAD (database schema the flow can read)
E=verification/2026-12-15/work/eco_cells
SRC_STATE=/foss/designs/.claude/worktrees/lvds-main-review/verification/2026-11-30/work/eco_esd5/state_eco.json
SRC_RESOLVED=/foss/designs/.claude/worktrees/lvds-main-review/librelane/runs/acv_mb_esd5e/resolved.json
ASLIB=$ROOT/3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3
mkdir -p $E

# 1. corrected masters in the pre-route database
if [ ! -f $E/dla_engine_chip.odb ]; then
  SRC_ODB=$(python3 -c "import json; print(json.load(open('$SRC_STATE'))['odb'])")
  openroad -no_init -exit -python verification/2026-12-15/scripts/eco_update_masters.py \
    "$SRC_ODB" /foss/pdks/gf180mcuD/libs.ref/gf180mcu_as_sc_mcu7t3v3/techlef/gf180mcu_as_sc_mcu7t3v3__nom.tlef \
    "$ASLIB/lef/gf180mcu_as_sc_mcu7t3v3.lef" $E $E/dla_engine_chip.odb $E/dla_engine_chip.def buff_8 clkbuff_8 dlybuff_2
fi
python3 - "$SRC_STATE" "$ROOT/$E" <<'PY'
import json, sys
s = json.load(open(sys.argv[1]))
s["odb"] = f"{sys.argv[2]}/dla_engine_chip.odb"
s["def"] = f"{sys.argv[2]}/dla_engine_chip.def"
json.dump(s, open(f"{sys.argv[2]}/state_fix.json", "w"), indent=1)
PY

# 2. library overrides: every library view whose content changed (LIB, CELL_LEFS, CELL_GDS, CELL_SPICE_MODELS,
#    CELL_CDLS, CELL_MAGS), as the flow resolved them from /foss/pdks, taken from 3V3lib/ instead. They go in a second
#    config file (LibreLane merges config files in order; -c cannot express LIB's dict, and splits lists on commas).
#    With two config files the design directory defaults to the last file's folder, so --design-dir pins it to
#    librelane/ for config_acv_lvds.yaml's dir:: paths.
python3 - "$SRC_RESOLVED" "$ASLIB" "$ROOT/$E/overrides.json" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
old = "/foss/pdks/gf180mcuD/libs.ref/gf180mcu_as_sc_mcu7t3v3"
ov = {k: json.loads(json.dumps(r[k]).replace(old, sys.argv[2]))
      for k in ("LIB", "CELL_LEFS", "CELL_GDS", "CELL_SPICE_MODELS", "CELL_CDLS", "CELL_MAGS")}
json.dump(ov, open(sys.argv[3], "w"), indent=1)
print("library overrides:", {k: (len(v) if isinstance(v, (list, dict)) else v) for k, v in ov.items()})
PY
OVR=("$ROOT/$E/overrides.json" --design-dir .)

# 3. optional antenna ECO diodes (ECO_DIODES="inst/pin ..."), as on 2026-12-02: run acv_mb_esd5c (no diodes) left
#    one marginal antenna net after detailed routing, net202 -> max_length201/A (Metal4, 1.003x), so the run of record
#    acv_mb_esd5ca adds one diode at that pin (LibreLane Odb.InsertECODiodes; only that net is re-routed globally).
STATE=$ROOT/$E/state_fix.json
if [ -n "${ECO_DIODES:-}" ]; then
  A=verification/2026-12-15/work/eco_ant
  if [ ! -f $A/out/dla_engine_chip.odb ]; then
    python3 verification/2026-12-15/scripts/eco_antenna_cells.py $ECO_DIODES
    ( cd $A && python3 -m librelane.steps run --id Odb.InsertECODiodes -c config.json -i "$STATE" -o out > run.txt 2>&1 )
  fi
  python3 - "$ROOT/$A" <<'PY'
import json, os, sys
e = sys.argv[1]
s = json.load(open(f"{e}/out/state_out.json"))
for k, v in s.items():                      # the step writes its outputs relative to its own directory
    if isinstance(v, str) and not os.path.isabs(v):
        s[k] = os.path.join(e, v)
json.dump(s, open(f"{e}/state_ant.json", "w"), indent=1)
print({k: v for k, v in s.items() if k in ("odb", "def")})
PY
  STATE=$ROOT/$A/state_ant.json
fi

cd librelane
librelane config_acv_lvds.yaml --run-tag "$TAG" --from OpenROAD.DetailedRouting --to Odb.CellFrequencyTables \
    -i "$STATE" "${OVR[@]}"
SKIP_HARDEN=1 EXPORT=1 bash lvds/build_acv_lvds_connected.sh "$TAG" "${OVR[@]}"
