#!/bin/bash
# 2026-12-15 copy of verification/2026-12-03/scripts/run_organizer_lvs.sh: LVS_ROOT and UPRJ_ROOT can be set from the
# environment (the organizers' scripts at a given commit; the worktree whose gds/ and verilog/ are checked).
# Run the organizers' device-level LVS on the submission, the way their integration does: their run_full_lvs
# (d-m-bailey/extra_be_checks, branch wafer.space-run1, updated 2026-11-30) on our lvs_config.json, which
# INCLUDES their tech/gf180mcuD/lvs_config.base.json.  That base adds
#     $PDK_ROOT/$PDK/libs.ref/$STD_CELL_LIBRARY/spice/*.spice
# to our LVS_SPICE_FILES, so a standard-cell library we also list ourselves would be read twice.
#
#   run_organizer_lvs.sh <tag> <lvs_config.json> [pdk_root] [--noextract-from <tag>]
#
# Inside apic_headless, after fetching the scripts to /tmp/obc/extra_be_checks (fetch_ebc.sh, job tmp).
# Work and logs go to /tmp/obc/<tag>/ (container disk, not the repo).  With --noextract-from, the layout
# extraction of an earlier run is reused (same GDS, same extraction settings).
set -u
# The EDA tools (magic, klayout, netgen) are on PATH only in a LOGIN shell of the container; a plain
# `docker exec apic_headless bash <this script>` does not load it (2026-12-03: "klayout: command not found",
# "Could not execute magic"). So re-run this script once in a login shell.
if ! command -v magic >/dev/null 2>&1 && [[ -z ${OBC_RELAUNCHED:-} ]]; then
	export OBC_RELAUNCHED=1
	exec bash -lc "$(printf '%q ' bash "$0" "$@")"
fi
TAG=${1:?usage: run_organizer_lvs.sh <tag> <lvs_config.json> [pdk_root] [--noextract-from <tag>]}
[[ $TAG =~ ^[A-Za-z0-9_.-]+$ ]] || { echo "bad tag: $TAG"; exit 1; }
CFG=$2
PDKR=${3:-/foss/pdks}
export LVS_ROOT=${LVS_ROOT:-/tmp/obc/extra_be_checks}
export PDK_ROOT=$PDKR
export PDK=gf180mcuD
export UPRJ_ROOT=${UPRJ_ROOT:-/foss/designs/.claude/worktrees/lvds-main-review}
export WORK_ROOT=/tmp/obc/$TAG/work
export LOG_ROOT=/tmp/obc/$TAG/logs
# every run starts clean: files left by an earlier, failed run (e.g. an empty layout.cells) make
# run_full_lvs skip its hierarchy check
rm -rf "/tmp/obc/$TAG"
mkdir -p "$WORK_ROOT" "$LOG_ROOT"
cd "/tmp/obc/$TAG" || exit 1
NOEXTRACT=""
if [[ ${4:-} == "--noextract-from" ]]; then
	SRC=/tmp/obc/$5
	cp -r "$SRC/work/ext" "$WORK_ROOT/ext"
	cp "$SRC"/work/layout.* "$SRC"/work/verilog.* "$WORK_ROOT/" 2>/dev/null
	cp "$SRC/logs/ext.log" "$LOG_ROOT/ext.log"
	NOEXTRACT="--noextract"
fi
echo "tag=$TAG cfg=$CFG PDK_ROOT=$PDK_ROOT $NOEXTRACT start $(date +%T)"
"$LVS_ROOT/run_full_lvs" $NOEXTRACT "$CFG"
status=$?
echo "run_full_lvs exit $status end $(date +%T)"
echo "== spice files read by netgen (in order)"
cat "$WORK_ROOT/spice_files" 2>/dev/null
echo "== netgen messages about cells defined more than once"
grep -i -E "duplicate|already (exists|defined)|redefin|overwrit" "$LOG_ROOT/lvs.log" "$WORK_ROOT/lvs.log" 2>/dev/null | sort | uniq -c | sort -rn | head -10
echo "== result"
grep -E "Final result|Circuits match|netlists do not match|property errors|black ?box" "$WORK_ROOT/lvs.report" 2>/dev/null | sort | uniq -c | head -10
exit $status
