#!/usr/bin/env bash
# Post-layout STA of a finished run with OpenSTA 3.1 (/foss/tools/bin/sta), all nine corners, the run's RCX SPEF and
# the sign-off SDC.  Independent of LibreLane's STAPostPNR (OpenSTA 2.7).  Run inside apic_headless:
#   TAG=acv_mb_esd3 bash verification/2026-11-30/scripts/sta_modeb_post.sh
# Output: verification/2026-11-30/logs/sta_post_<TAG>/<corner>.txt and summary.txt (expected vs actual per check).
set -u
ROOT=${ROOT:-/foss/designs/.claude/worktrees/lvds-main-review}
cd "$ROOT" || exit 9
TAG=${TAG:-acv_mb_esd3}
R=librelane/runs/$TAG
NL=$(ls $R/*-openroad-fillinsertion/dla_engine_chip.nl.v | tail -1)
RCX=$(ls -d $R/*-openroad-rcx | tail -1)
SDC=${SDC:-constraints/dla_engine_chip_modeb.sdc}
O=verification/2026-11-30/logs/sta_post_$TAG
mkdir -p $O
STA=/foss/tools/bin/sta
echo "OpenSTA: $($STA -version 2>&1 | head -1); netlist $NL; SPEF $RCX; SDC $SDC" > $O/summary.txt
for grp in "nom_tt_025C_3v30 min_tt_025C_3v30 max_tt_025C_3v30" \
           "nom_ss_125C_3v00 min_ss_125C_3v00 max_ss_125C_3v00" \
           "nom_ff_n40C_3v60 min_ff_n40C_3v60 max_ff_n40C_3v60"; do      # three at a time (memory)
  for c in $grp; do
    rc=${c%%_*}
    ROOT=$ROOT CORNER=$c NL=$NL SPEF=$RCX/$rc/dla_engine_chip.$rc.spef SDC=$SDC \
      $STA -no_splash -exit verification/2026-11-30/scripts/sta_modeb_post.tcl > $O/$c.txt 2>&1 &
  done
  wait
done
python3 verification/2026-11-30/scripts/sta_modeb_summary.py $O >> $O/summary.txt
cat $O/summary.txt
