#!/bin/bash
# Lane C, check C1: flat (tiled) geometric XOR of every layer, main vs patched, top cell dla_engine_chip.
# -l: a layer missing in one file counts as empty (so it would show up in full); -m: heal tile cuts;
# -n 3: three threads (shared machine); -p 200: 200 um tiles.  Run inside apic_headless.
cd /tmp/a56fix/laneC
/usr/bin/time -v timeout 2700 strmxor -n 3 -p 200 -m -l -ta=dla_engine_chip -tb=dla_engine_chip \
    /tmp/a56fix/a56_main.gds /tmp/a56fix/a56_patched.gds /tmp/a56fix/laneC/xor_main_vs_patched.gds
echo "strmxor exit status: $? (0 = identical, >0 = differences or error)"
