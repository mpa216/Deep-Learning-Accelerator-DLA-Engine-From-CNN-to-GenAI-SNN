#!/usr/bin/env bash
# KLayout gf180mcuD foundry deck on a finished chip GDS -- the same passes as signoff/A56/klayout_drc/README.md:
#   main (FEOL + BEOL, deep mode, 4 threads), antenna, density, and the via-array rule Vn.2b (scripts/check_via_arrays.py).
# LibreLane's own KLayout.DRC step has no runset configured (KLAYOUT_DRC_RUNSET is null), so it checks nothing:
# this script is the real foundry-deck check.  Moved into the repository from the lvds-rx worktree's untracked
# .scratch/integ/ on 2026-12-01 (review finding PHY-5).
# run_drc.py exits 1 after any --antenna_only / --density_only run (a quirk of the script), so the result is the
# lyrdb item count (verification/2026-11-28/scripts/lyrdb_count.py -> <out>/counts.json), not those exit codes.
#   bash librelane/lvds/kdrc.sh <gds (container path)> <out dir (container path)>      (inside apic_headless)
set -u
GDS=$(realpath "$1")
OUT=$2
mkdir -p "$OUT"
OUT=$(realpath "$OUT")
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd /foss/pdks/gf180mcuD/libs.tech/klayout/tech/drc || exit 9
s=$(date +%s)
python3 run_drc.py --path="$GDS" --variant=D --topcell=dla_engine_chip --run_dir="$OUT/main" \
    --run_mode=deep --thr=4 > "$OUT/main_run.txt" 2>&1
echo "main exit $? ($(( $(date +%s) - s )) s)"
s=$(date +%s)
python3 run_drc.py --path="$GDS" --variant=D --topcell=dla_engine_chip --run_dir="$OUT/antenna" \
    --antenna_only > "$OUT/antenna_run.txt" 2>&1
echo "antenna exit $? ($(( $(date +%s) - s )) s)"
s=$(date +%s)
python3 run_drc.py --path="$GDS" --variant=D --topcell=dla_engine_chip --run_dir="$OUT/density" \
    --density_only > "$OUT/density_run.txt" 2>&1
echo "density exit $? ($(( $(date +%s) - s )) s)"
python3 "$ROOT/scripts/check_via_arrays.py" "$GDS" dla_engine_chip > "$OUT/via_array_Vn2b.txt" 2>&1
echo "via-array exit $?"
python3 "$ROOT/verification/2026-11-28/scripts/lyrdb_count.py" "$OUT/counts.json" $(find "$OUT" -name '*.lyrdb' | sort)
echo "KDRC_DONE"
