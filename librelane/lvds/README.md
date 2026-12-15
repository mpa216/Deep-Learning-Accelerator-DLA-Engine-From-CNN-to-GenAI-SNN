# librelane/lvds: tools for the LVDS receiver integration (branch lvds-integration)

The full record is `analog/lvds_rx/LVDS_INTEGRATION.md`. The flow configuration is
`librelane/config_acv_lvds.yaml` (= `config_acv.yaml` + the LVDS deltas); the template it uses is
`librelane/A56_ACV_lvds.def`.

| File | What | Run (inside apic_headless, from the worktree root) |
|---|---|---|
| `make_template.py` | writes `A56_ACV_lvds.def` from the organizers' official template (`layout_announcement/A56.def_2026-12-02/`): first re-derives all 73 pins from the official frame and requires an exact match, then copies the file with each analog pin's 8 fingers as ONE bar (the router rejects multi-pin signal terminals, DRT-0302) | `python3 librelane/lvds/make_template.py` |
| `A56_ACV_lvds_pins.json` | the official template's checksum and self-check, and the 9 LVDS-integration pins (slot, terminal, rectangles in um, the merged fingers and the pad-metal clearance), written by `make_template.py` | |
| `check_integration.py` | 14 checks: receiver and ESD-cell placement, template pins, clean analog nets (pad -> ESD -> receiver), receiver and ESD power vias, the cut, receiver outputs, on a routed design the pad drops, the ESD-to-receiver hops and foreign wiring over the receiver, every pin against the official template, the footprint, and the ESD geometry against pads and RX pins | `openroad-librelane -no_init -exit -python librelane/lvds/check_integration.py <design.odb> [out.json]` |
| `build_acv_lvds_connected.sh` | harden -> power-pin weld -> sign-off tail from RC extraction (SPEF STA over 9 corners, IR drop, stream-out, DRC, XOR, LVS); extra arguments (e.g. `-c KEY=VALUE`) go to both librelane calls; `SKIP_HARDEN=1` resumes an existing run at the weld | `cd librelane && bash lvds/build_acv_lvds_connected.sh <tag> [librelane args]` |
| `kdrc.sh` | the KLayout gf180mcuD foundry deck (main, antenna, density) and the via-array rule on a chip GDS; LibreLane's own KLayout DRC step has no runset, so this is the real foundry check | `bash librelane/lvds/kdrc.sh <gds> <out dir>` |
| `collect_signoff.sh` | copies one run's sign-off evidence (DRC, LVS, XOR, antenna, STA, IR drop, weld, foundry deck, integration checks, gate-level logs) into `signoff/<dir>/`; with `EXPORT=1` also copies its GDS, `nl.v` and `pnl.v` to `gds/` and `verilog/` | `EXPORT=1 bash librelane/lvds/collect_signoff.sh <tag> <dir>` |
| `render_dryrun.tcl`, `render_layout.tcl`, `render/` | pictures of the phase-1 dry run (`dryrun_*`) and of a hardened run (`<tag>_*`: block, the receiver strip, pads to pins, the west power weld) | `QT_QPA_PLATFORM=offscreen XDG_RUNTIME_DIR=/tmp/runtime-default [RUN_TAG=<tag>] openroad-librelane -no_init -exit librelane/lvds/render_layout.tcl` |

After a phase-2 run, the power-welded database is `runs/<tag>/final/odb/_connected.odb`.
`final/odb/dla_engine_chip.odb` next to it is a stale copy from before the weld (LibreLane's save-views keeps
each state file's own name; the signed-off `acv_ring6` has the same pair). Every sign-off step reads the welded
one. Timing on the welded design: resume the same run tag `--from OpenROAD.RCX --to OpenROAD.STAPostPNR`.

**Branch `lvds-mode-b` (2026-12-15):** the layout of record is run `acv_mb_esd5ca` (`signoff/A56_modeb_esd_cellfix/`):
run `acv_mb_esd5e` below with upstream's corrected `buff_8` / `clkbuff_8` / `dlybuff_2` (the organizers' integrated
LVS compares against them) and one more antenna ECO diode, re-routed from the same placement:
`ECO_DIODES=max_length201/A bash verification/2026-12-15/scripts/eco_cells_run.sh acv_mb_esd5ca` (record:
`verification/2026-12-15/README.md`).

**Branch `lvds-mode-b` (2026-12-02):** the layout of record was run `acv_mb_esd5e` (Mode B link + six secondary-ESD
cells; `signoff/A56_modeb_esd/`): `bash lvds/build_acv_lvds_connected.sh acv_mb_esd5`, then
`bash verification/2026-11-30/scripts/eco_antenna_esd5.sh` (two antenna ECO diodes, re-route, weld, sign-off).

On branches `lvds-integration` / `main-lvds` the layout of record is run `acv_lvds7b` (in `gds/`, `verilog/`, `signoff/A56_lvds_phase3/`), on the
organizers' official template: `config_acv_lvds.yaml` as committed (antenna repair margin 82, 4 routing threads, the
receiver's top-margin obstructions) reproduces it with `bash lvds/build_acv_lvds_connected.sh <tag>`. The phase-2
layout, on the provisional template, was `acv_lvds5b` (`signoff/A56_lvds_phase2/`).

Dry run used for phase 1: `librelane config_acv_lvds.yaml --run-tag lvds_fp2 --to OpenROAD.DetailedPlacement`
(92 s; runs/ is not tracked; it predates the one-bar analog pins).
