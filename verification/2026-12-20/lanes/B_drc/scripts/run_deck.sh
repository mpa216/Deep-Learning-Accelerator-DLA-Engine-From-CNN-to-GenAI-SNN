#!/bin/bash
# Lane B: run the open-PDK GF180MCU KLayout main DRC deck (run_drc.py) on one GDS.
# usage (inside apic_headless): run_deck.sh <gds> <topcell> <run_dir>
# Deck options exactly as the task asks: --variant=D --run_mode=deep --thr=3 (no --table,
# so every rule table except antenna/density; connectivity and offgrid on by default).
# --mp=1 is the run_drc.py default (single klayout process); passed explicitly so that
# the run never fans out into several processes on the shared machine.
# Each run is capped at 45 min (timeout) and its peak RSS is recorded (/usr/bin/time -v).
set -u
GDS=$1; TOP=$2; RUN=$3
# must be started from a login shell (docker exec apic_headless bash -lc ...): the tool
# PATH (klayout) is only set there. Refuse to start otherwise.
command -v klayout >/dev/null || { echo "ERROR: klayout not on PATH (use bash -lc)"; exit 3; }
mkdir -p "$RUN"
DECK=/foss/pdks/gf180mcuD/libs.tech/klayout/tech/drc
cd "$DECK" || exit 2
T0=$(date +%s)
{
  echo "START $(date -Is)"
  echo "gds=$GDS"
  echo "sha256=$(sha256sum "$GDS" | cut -d' ' -f1)"
  echo "topcell=$TOP"
  echo "klayout_binary=$(klayout -b -v)"
  echo "cmd=python3 run_drc.py --path=$GDS --variant=D --topcell=$TOP --run_dir=$RUN --run_mode=deep --thr=3 --mp=1"
} > "$RUN/run_meta.txt"
/usr/bin/time -v -o "$RUN/time_v.txt" timeout 45m \
  python3 run_drc.py --path="$GDS" --variant=D --topcell="$TOP" --run_dir="$RUN" \
  --run_mode=deep --thr=3 --mp=1 > "$RUN/run_stdout.log" 2>&1
RC=$?
T1=$(date +%s)
{
  echo "END $(date -Is) rc=$RC elapsed_s=$((T1-T0))"
  [ "$RC" = 124 ] && echo "TIMEOUT: killed after 45 min"
  grep -E "Maximum resident set size|Elapsed \(wall" "$RUN/time_v.txt"
} >> "$RUN/run_meta.txt"
echo "DONE $RUN rc=$RC"
exit "$RC"
