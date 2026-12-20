#!/bin/bash
# Lane C, check C4: run the (unmodified) in-well LU.4c emulation lucheck2.py on the WHOLE block,
# top cell dla_engine_chip, for one GDS given as $1 (main or patched); output goes to $2.
# Single-threaded (flat KLayout Regions); 45 min limit.  Run inside apic_headless.
cd /tmp/a56fix/laneC
/usr/bin/time -f "wall %e s, maxrss %M kB" timeout 2700 python3 /tmp/a56fix/lucheck2.py "$1" dla_engine_chip > "$2" 2>&1
echo "exit status: $?" >> "$2"
