# Local changes to this copy of gf180mcu_as_sc_mcu7t3v3

Upstream: <https://github.com/AvalonSemiconductors/gf180mcu_as_sc_mcu7t3v3>. This copy was taken on 2026-06-12 and
is upstream commit `66751b4` ("Non-inverting latches"); its SPICE and LEF match that commit byte for byte. Changes
made here since then:

| Date | Files | Change | Record |
|---|---|---|---|
| 2026-07-02 | `pdk/libs.tech/librelane/gf180mcu_as_sc_mcu7t3v3/config.tcl`, `no_synth.cells` | LibreLane integration: `TIMING_VIOLATION_CORNERS` set, `no_synth.cells` added (same content as `synth_exclude.cells`) | `CLAUDE.md`, "3.3 V bring-up execution" |
| 2026-07-02 | `pdk/libs.ref/.../verilog/gf180mcu_as_sc_mcu7t3v3.v` | `$random()` initialisers removed from six latch / flip-flop models (Yosys lint) | same |
| 2026-07-04 | `config.tcl` | `gf180mcu_fd_io` pad Liberty appended per corner, behind a `file exists` guard | `CLAUDE.md`, "Stage 2 housekeeping" |
| **2026-12-15** | `buff_8`, `clkbuff_8`, `dlybuff_2` in `lef/`, `gds/` (per-cell and `__merged.gds`), `lib/` (3 corners), `spice/`, `cdl/`, `mag/` | **Replaced by upstream's versions** (commit `4f50a39`, 2026-12-09; these cells are unchanged upstream since 2026-07-14). Upstream `fa158eb` (2026-07-14, "EMERGENCY HOTFIX") fixed `buff_8` / `clkbuff_8`: one output finger had its drain on the internal node, a diode-connected nfet/pfet pair drawing about 0.3-0.4 mA static per cell. Upstream `d767783` (2026-06-21) resized two `dlybuff_2` transistors (nfet 0.375 → 0.36 µm, pfet 0.605 → 0.585 µm). The `buff_8` / `clkbuff_8` footprint is unchanged, but their `Y` / `A` pins moved. Verilog models are identical. Every other cell is untouched; all 57 cell types the design uses are now identical to upstream. | `verification/2026-12-15/README.md` |

Scripts for the 2026-12-15 update: `verification/2026-12-15/scripts/update_as_cells.py` (text views) and
`update_as_gds.py` (GDS views).

**The container's PDK copy is stale for those three cells.** `/foss/pdks/gf180mcuD/libs.ref/gf180mcu_as_sc_mcu7t3v3`
in `apic_headless` was merged from this directory on 2026-07-01. LibreLane runs that should use the corrected cells
must either override the library views (`verification/2026-12-15/scripts/eco_cells_run.sh`, which writes them to
a second config file) or re-merge this directory into the PDK (needs root in the container):

```
docker exec -u root apic_headless bash -c 'cp -r <repo>/3V3lib/gf180mcu_as_sc_mcu7t3v3-main/pdk/libs.ref/gf180mcu_as_sc_mcu7t3v3 /foss/pdks/gf180mcuD/libs.ref/'
```
