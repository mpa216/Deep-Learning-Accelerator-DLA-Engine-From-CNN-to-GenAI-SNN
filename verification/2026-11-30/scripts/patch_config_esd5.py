#!/usr/bin/env python3
"""Run acv_mb_esd5 (2026-12-01).  Run acv_mb_esd4 was clean except: LVS (the six ESD-to-receiver nets unrouted:
OpenDB took the touching Metal2 / Metal3 pins for an abutment connection -- fixed in the ESD LEF, pin lifted 0.5 um)
and 2 post-route antenna nets (1.25x, 1.15x Metal4): both 839-866 um nets ending at a wire-repair buffer whose
antenna diode the legalizer had put 95-215 um away in the 66-72 % full SRAM mid channel.
  * wire-length repair 800 -> 400 um (placement and post-GRT): long Metal4/5 runs are split in half, so a gate sees
    about half the upper-metal area; it also shortens the slowest-slew nets (review PHY-7).
  * PL_TARGET_DENSITY_PCT 60 -> 57 (utilization at global placement 54.25 %): hot spots stay nearer the average,
    so antenna diodes find room next to their pins.
Exact, counted substitutions; run from the worktree root."""
fn = "librelane/config_acv_lvds.yaml"
s = open(fn, encoding="utf8").read()


def rep(old, new, n=1):
    global s
    c = s.count(old)
    assert c == n, (c, old[:100])
    s = s.replace(old, new)


rep("""DESIGN_REPAIR_MAX_WIRE_LENGTH: 800
GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH: 800""",
    """# ESD/MODE B (2026-12-01, run acv_mb_esd5): 400 um, was 800 (acv_mb_esd2..4). acv_mb_esd4's last two antenna
# violations were 839-866 um nets, mostly Metal4/5, ending at a buffer the 800 um repair had just inserted; halving
# the limit halves the upper-metal area a gate can collect.
DESIGN_REPAIR_MAX_WIRE_LENGTH: 400
GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH: 400""")
rep("""PL_TARGET_DENSITY_PCT: 60""",
    """# ESD/MODE B (2026-12-01, run acv_mb_esd5): 57 (acv_mb_esd4 placed at 54.25 % utilization with 60 and still filled
# the SRAM mid channel to 66-72 % after diode insertion).
PL_TARGET_DENSITY_PCT: 57""")
open(fn, "w", encoding="utf8").write(s)
print("patched", fn)
