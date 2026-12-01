#!/usr/bin/env bash
# Gather the sign-off evidence of one finished run into signoff/<dir>/ (tracked; runs/ is git-ignored), and with
# EXPORT=1 copy its GDS and netlists to the submission paths.  Run on the host or in apic_headless, from anywhere:
#   bash librelane/lvds/collect_signoff.sh <tag> <signoff dir name>        e.g.  acv_mb_esd5 A56_modeb_esd
# Expects (all optional except the run itself; a missing input is reported, not fatal):
#   verification/2026-11-30/work/kdrc_<short>/           KLayout foundry deck (librelane/lvds/kdrc.sh)
#   verification/2026-11-30/work/integration_checks_<tag>.json
#   verification/2026-11-30/logs/sta_post_<tag>/summary.txt   OpenSTA 3.1, nine corners (scripts/sta_modeb_post.sh)
#   verification/2026-11-30/logs/gls_G*.txt              gate-level simulation (scripts/gls_modeb.sh)
set -u
TAG=${1:?run tag}
NAME=${2:?signoff dir name}
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
R=$ROOT/librelane/runs/$TAG
O=$ROOT/signoff/$NAME
V=$ROOT/verification/2026-11-30
SHORT=${TAG#acv_mb_}
mkdir -p "$O/klayout_drc" "$O/sta_opensta31"
note() { echo "  $*"; }
cpq() { if [ -f "$1" ]; then cp "$1" "$2"; note "$(basename "$2")"; else note "MISSING $1"; fi; }

cpq "$(ls "$R"/*-magic-drc/reports/drc.magic.rpt | tail -1)" "$O/magic_drc.rpt"
cpq "$(ls "$R"/*-netgen-lvs/reports/lvs.netgen.rpt | tail -1)" "$O/netgen_lvs.rpt"
cpq "$(ls "$R"/*-klayout-xor/xor.xml | tail -1)" "$O/xor.xml"
A=$(ls -d "$R"/*-openroad-checkantennas-1 | tail -1)
cpq "$A/reports/antenna_summary.rpt" "$O/antenna_summary.rpt"
cpq "$A/reports/antenna.rpt" "$O/antenna_detail.rpt"
cpq "$(ls -d "$R"/*-openroad-stapostpnr | tail -1)/summary.rpt" "$O/sta_9corner_summary.rpt"
IR=$(ls -d "$R"/*-openroad-irdropreport 2>/dev/null | tail -1)
[ -n "$IR" ] && for f in "$IR"/*.rpt "$IR"/reports/*.rpt; do [ -f "$f" ] && cpq "$f" "$O/irdrop_$(basename "$f")"; done
cpq "$R/final/metrics.json" "$O/metrics.json"
python3 - "$R" "$O" <<'PY'
import glob, json, sys
r, o = sys.argv[1], sys.argv[2]
st = sorted(glob.glob(f"{r}/*-odb-cellfrequencytables/state_out.json"))[-1]
json.dump(json.load(open(st))["metrics"], open(f"{o}/stage1_metrics.json", "w"), indent=1)
PY
note "stage1_metrics.json"
HL=$V/work/harden_$TAG.log
# (the weld's table header can share a line with an OpenROAD swig warning, so match it anywhere and trim the prefix)
[ -f "$HL" ] && sed -n '/net   edge/,/^via masters/p' "$HL" | sed -E 's/^.*(net   edge)/\1/' > "$O/power_weld.txt" \
    && note "power_weld.txt ($(wc -l < "$O/power_weld.txt") lines)"
K=$V/work/kdrc_$SHORT
if [ -d "$K" ]; then
  for k in main antenna density; do
    f=$(find "$K/$k" -name '*.lyrdb' 2>/dev/null | head -1)
    [ -n "$f" ] && cp "$f" "$O/klayout_drc/dla_engine_chip_$k.lyrdb"
  done
  cpq "$K/counts.json" "$O/klayout_drc/counts.json"
  cpq "$K/via_array_Vn2b.txt" "$O/klayout_drc/via_array_Vn2b.txt"
  [ -f "$V/work/kdrc_$SHORT.txt" ] && grep -vE "^\[INFO\]" "$V/work/kdrc_$SHORT.txt" > "$O/klayout_drc/summary.txt"
else
  note "MISSING $K (run librelane/lvds/kdrc.sh)"
fi
cpq "$V/work/integration_checks_$TAG.json" "$O/integration_checks.json"
S=$V/logs/sta_post_$TAG
[ -f "$S/summary.txt" ] && cp "$S/summary.txt" "$O/sta_opensta31/summary.txt" && note "sta_opensta31/summary.txt"
for g in G1 G2 G3; do [ -f "$V/logs/gls_$g.txt" ] && cp "$V/logs/gls_$g.txt" "$O/gls_$g.txt" && note "gls_$g.txt"; done

if [ "${EXPORT:-0}" = 1 ]; then
  FILL=$(ls -d "$R"/*-openroad-fillinsertion | tail -1)
  cp "$R/final/gds/dla_engine_chip.gds" "$ROOT/gds/dla_engine_chip.gds"
  cp "$FILL/dla_engine_chip.nl.v" "$ROOT/verilog/dla_engine_chip.nl.v"
  cp "$FILL/dla_engine_chip.pnl.v" "$ROOT/verilog/dla_engine_chip.pnl.v"
  ( cd "$ROOT" && sha256sum gds/dla_engine_chip.gds verilog/dla_engine_chip.nl.v verilog/dla_engine_chip.pnl.v ) \
      | tee "$O/exported_sha256.txt"
fi
ls -la "$O" "$O/klayout_drc" "$O/sta_opensta31" | awk 'NF > 5 {print $5, $9}'
