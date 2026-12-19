#!/bin/bash
# 2026-12-19: the organizers' run_full_lvs (d-m-bailey/extra_be_checks wafer.space-run1 @22e8ccf) with the
# lvs_config.json d-m-bailey posted on 2026-12-16, on GitHub main's submission files (250a7f6, exported to
# /tmp/a56chk/uprj), IP_ROOT = the upstream libraries' spice at the paths his config names.
set -u
if ! command -v magic >/dev/null 2>&1 && [[ -z ${A56_RELAUNCHED:-} ]]; then
	export A56_RELAUNCHED=1
	exec bash -lc "$(printf '%q ' bash "$0" "$@")"
fi
export LVS_ROOT=/tmp/a56chk/ebc_22e8ccf
export PDK_ROOT=${PDKR:-/tmp/obc/pdk_up}
export PDK=gf180mcuD
export IP_ROOT=/tmp/a56chk/ip_root
export UPRJ_ROOT=/tmp/a56chk/uprj
export WORK_ROOT=/tmp/a56chk/run/work
export LOG_ROOT=/tmp/a56chk/run/logs
rm -rf /tmp/a56chk/run
mkdir -p "$WORK_ROOT" "$LOG_ROOT"
cd /tmp/a56chk/run || exit 1
echo "start $(date +%T)  PDK_ROOT=$PDK_ROOT"
"$LVS_ROOT/run_full_lvs" "$UPRJ_ROOT/lvs_config.json"
status=$?
echo "run_full_lvs exit $status end $(date +%T)"
echo "== spice files read by netgen (in order)"; cat "$WORK_ROOT/spice_files"
echo "== result"
grep -E "Final result|Circuits match|do not match|property errors|black ?box" "$WORK_ROOT/lvs.report" | sort | uniq -c | head -20
exit $status
