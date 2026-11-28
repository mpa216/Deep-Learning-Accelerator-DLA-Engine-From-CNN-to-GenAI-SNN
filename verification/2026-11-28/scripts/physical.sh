#!/usr/bin/env bash
# Physical checks on the COMMITTED submission files of the proposed main (LVDS chip):
#   P1 provenance: committed GDS / netlist = the run of record's final views = what its sign-off steps read
#   P2 KLayout foundry deck (gf180mcuD variant D, deep), P3 antenna deck, P4 density deck
#   P5 via-array rule Vn.2b (not in the open deck), P6 GDS facts (size, pins, macro identity),
#   P7 the 10 LVDS integration checks on the welded ODB of the run of record
# Run inside apic_headless:  bash -lc 'bash verification/2026-11-28/scripts/physical.sh'
set -u
command -v klayout >/dev/null 2>&1 || export PATH="/foss/tools/bin:/foss/tools/klayout:$PATH"
ROOT=/foss/designs/.claude/worktrees/lvds-main-review
cd "$ROOT" || exit 9
V=verification/2026-11-28
W=$ROOT/$V/work/physical
mkdir -p $W $V/logs $V/data
LOG=$V/logs/physical.txt
: > $LOG
log() { echo "$*" | tee -a $LOG; }
RUN=/foss/designs/.claude/worktrees/lvds-rx/librelane/runs/acv_lvds7b
GDS=$ROOT/gds/dla_engine_chip.gds
THR=${THR:-2}

log "physical checks start $(date -Is)"
# ---------------------------------------------------------------- P1 provenance
log "######## P1 provenance"
python3 - "$ROOT" "$RUN" "$ROOT/$V/data/provenance.json" <<'PY' 2>&1 | tee -a $LOG
import glob, hashlib, json, os, sys
root, run, out = sys.argv[1:4]
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
res = {"committed": {}, "run_final": {}, "signoff_step_inputs": {}}
for rel in ["gds/dla_engine_chip.gds", "verilog/dla_engine_chip.nl.v", "macros/lvds_rx_x3/gds/lvds_rx_x3.gds",
            "info.yaml", "lvs_config.json"]:
    p = os.path.join(root, rel)
    res["committed"][rel] = sha(p) if os.path.exists(p) else None
for rel in ["final/gds/dla_engine_chip.gds", "final/nl/dla_engine_chip.nl.v"]:
    p = os.path.join(run, rel)
    res["run_final"][rel] = sha(p) if os.path.exists(p) else None
for pat in ["*-magic-drc", "*-netgen-lvs", "*-klayout-xor", "*-magic-spiceextraction", "*-openroad-stapostpnr",
            "*-openroad-checkantennas-1"]:
    for d in sorted(glob.glob(os.path.join(run, pat)))[-1:]:
        st = os.path.join(d, "state_in.json")
        if not os.path.exists(st):
            continue
        views = json.load(open(st))
        ent = {}
        for k in ("gds", "klayout_gds", "nl", "pnl", "odb", "spice"):
            v = views.get(k)
            if isinstance(v, str) and os.path.exists(v):
                ent[k] = {"path": v.replace(run, "<run>"), "sha256": sha(v)}
        res["signoff_step_inputs"][os.path.basename(d)] = ent
c_gds = res["committed"]["gds/dla_engine_chip.gds"]
c_nl = res["committed"]["verilog/dla_engine_chip.nl.v"]
res["committed_gds_equals_run_final"] = c_gds == res["run_final"]["final/gds/dla_engine_chip.gds"]
res["committed_nl_equals_run_final"] = c_nl == res["run_final"]["final/nl/dla_engine_chip.nl.v"]
res["record_gds_sha256"] = "86be45306791b07603e1ee404c52a8a3d2bb99a89cd7f1a53edd4fb294b36977"
res["record_nl_sha256"] = "41c0435b4233d53ba3b3cd056e8e751e7ad03e7755256d0907d968231c37bcf7"
res["record_macro_gds_sha256_prefix"] = "892add3b"
json.dump(res, open(out, "w"), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != "signoff_step_inputs"}, indent=1))
for step, ent in res["signoff_step_inputs"].items():
    print(step, {k: v["sha256"][:16] for k, v in ent.items()})
PY

# ---------------------------------------------------------------- P2-P4 KLayout foundry deck
cd /foss/pdks/gf180mcuD/libs.tech/klayout/tech/drc || exit 9
s=$(date +%s)
python3 run_drc.py --path="$GDS" --variant=D --topcell=dla_engine_chip --run_dir="$W/kdrc_main" \
    --run_mode=deep --thr=$THR > "$W/kdrc_main.out" 2>&1
log "P2 KLayout main deck exit $? ($(( $(date +%s) - s )) s)"
s=$(date +%s)
python3 run_drc.py --path="$GDS" --variant=D --topcell=dla_engine_chip --run_dir="$W/kdrc_antenna" \
    --antenna_only > "$W/kdrc_antenna.out" 2>&1
log "P3 KLayout antenna deck exit $? (always 1 by design; read the lyrdb) ($(( $(date +%s) - s )) s)"
s=$(date +%s)
python3 run_drc.py --path="$GDS" --variant=D --topcell=dla_engine_chip --run_dir="$W/kdrc_density" \
    --density_only > "$W/kdrc_density.out" 2>&1
log "P4 KLayout density deck exit $? (always 1 by design; read the lyrdb) ($(( $(date +%s) - s )) s)"
cd "$ROOT" || exit 9
python3 $V/scripts/lyrdb_count.py $V/data/klayout_counts.json $(find $W/kdrc_main $W/kdrc_antenna $W/kdrc_density -name '*.lyrdb' | sort) 2>&1 | tee -a $LOG
grep -h -E "Total|total|violations|DRC run|took" $W/kdrc_main.out | tail -5 | tee -a $LOG

# ---------------------------------------------------------------- P5 via arrays
s=$(date +%s)
python3 scripts/check_via_arrays.py "$GDS" dla_engine_chip > $V/logs/via_array_Vn2b.txt 2>&1
log "P5 via-array Vn.2b exit $? ($(( $(date +%s) - s )) s)"
tail -8 $V/logs/via_array_Vn2b.txt | tee -a $LOG

# ---------------------------------------------------------------- P6 GDS facts
s=$(date +%s)
python3 $V/scripts/gds_facts.py "$GDS" info.yaml \
    layout_announcement/A56.def_2026-11-26/A56/project_defs/ACV/A56_ACV.def \
    macros/lvds_rx_x3/gds/lvds_rx_x3.gds $V/data/gds_facts.json > $W/gds_facts.out 2>&1
log "P6 GDS facts exit $? ($(( $(date +%s) - s )) s)"
cat $W/gds_facts.out | tee -a $LOG

# ---------------------------------------------------------------- P7 integration checks
s=$(date +%s)
openroad-librelane -no_init -exit -python librelane/lvds/check_integration.py \
    $RUN/final/odb/_connected.odb $V/data/integration_checks.json > $V/logs/integration_checks.txt 2>&1
log "P7 integration checks exit $? ($(( $(date +%s) - s )) s)"
grep -E "PASS|FAIL|checks" $V/logs/integration_checks.txt | tail -14 | tee -a $LOG

log "physical checks end $(date -Is)"
log "PHYSICAL_EXIT 0"
