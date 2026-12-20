#!/bin/bash
# x8: open-PDK KLayout DRC deck (main, variant D, deep, 3 threads) on the PR #6 macro; run inside apic_headless (login shell)
mkdir -p /tmp/a56fix/challenge/drc_fix && cd /foss/pdks/gf180mcuD/libs.tech/klayout/tech/drc && \
timeout 2400 python3 run_drc.py --path=/tmp/a56fix/sram256_fix_pr6.gds --variant=D \
  --topcell=gf180mcu_ocd_ip_sram__sram256x8m8wm1 --run_dir=/tmp/a56fix/challenge/drc_fix --run_mode=deep --thr=3 \
  > /tmp/a56fix/challenge/drc_fix/run.log 2>&1
# count: python3 - (regex over <item><category>) on drc_fix/sram256_fix_pr6_main.lyrdb
