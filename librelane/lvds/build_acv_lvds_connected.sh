#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# Build the power-connected A56/ACV block WITH the LVDS receiver macro
# (branch lvds-integration).  Same three steps as librelane/build_acv_connected.sh
# (which builds the signed-off chip), on config_acv_lvds.yaml:
#   1) harden RTL -> placement -> CTS -> routing -> fill, stop before streamout;
#   2) weld the template DVDD/DVSS pins to the PDN core ring (connect_power.py,
#      edge-agnostic; it refuses to write if any finger cannot be welded safely);
#   3) resume at RC extraction: SPEF STA (9 corners) -> IR drop -> streamout -> Magic/KLayout DRC -> XOR ->
#      extraction -> Netgen LVS -> timing checkers.
# Then (not here): SPEF STA on the connected design, the KLayout foundry deck,
# the via-array check, gate-level simulation and librelane/lvds/check_integration.py.
#
# Run inside apic_headless:
#   docker exec apic_headless bash -lc 'cd /foss/designs/.claude/worktrees/lvds-rx/librelane && bash lvds/build_acv_lvds_connected.sh acv_lvds1'
# SKIP_HARDEN=1 bash lvds/build_acv_lvds_connected.sh <tag> resumes an existing run at the weld (step 2).
# Any further arguments go to BOTH librelane calls (e.g. -c KEY=VALUE overrides), so the harden and
# the sign-off resume always run with the same settings.
# ---------------------------------------------------------------------------
set -euo pipefail
cd "$(dirname "$0")/.."
TAG=${1:-acv_lvds}
shift || true
EXTRA=("$@")
CFG=config_acv_lvds.yaml

# 1) everything up to fill insertion + cell tables; stop BEFORE streamout
#    (SKIP_HARDEN=1 resumes an existing run at step 2, e.g. after the weld refused to write)
if [ "${SKIP_HARDEN:-0}" != 1 ]; then
    librelane "$CFG" --run-tag "$TAG" --to Odb.CellFrequencyTables "${EXTRA[@]}"
fi

RUN="runs/$TAG"
CLEAN_ODB=$(ls "$RUN"/*-odb-cellfrequencytables/dla_engine_chip.odb)   # pristine, pre-streamout
FILL=$(ls -d "$RUN"/*-openroad-fillinsertion)

# 2) power-pin weld (always from the PRISTINE odb, never a patched one: re-patching stacks vias)
openroad-librelane -no_init -exit -python connect_power.py \
    "$CLEAN_ODB" "$RUN/_connected.odb" "$RUN/_connected.def"

# 3) sign-off tail on the connected design (pnl/nl from fill insertion, not final/), from RC extraction on:
#    RCX -> STAPostPNR (9 corners, SPEF) -> IR drop (measurable once the pins are welded) -> streamout -> Magic/KLayout
#    DRC -> XOR -> extraction -> Netgen LVS -> timing checkers. Until 2026-11-30 this resumed at Magic.StreamOut, which
#    skipped RCX, STAPostPNR and IR drop and left the checkers reading stale pre-route metrics (review finding F3).
librelane "$CFG" --run-tag "$TAG" --from OpenROAD.RCX \
    -e odb="$(realpath "$RUN/_connected.odb")" \
    -e def="$(realpath "$RUN/_connected.def")" \
    -e pnl="$(realpath "$FILL"/dla_engine_chip.pnl.v)" \
    -e nl="$(realpath "$FILL"/dla_engine_chip.nl.v)" \
    -c RUN_IRDROP_REPORT=true "${EXTRA[@]}"

echo "Done. Power-connected views in $RUN/final/ (gds/def/nl)."

# 4) EXPORT=1: copy the submission views of THIS run to the repo root, all three from the same run:
#    gds/dla_engine_chip.gds, verilog/dla_engine_chip.nl.v (unpowered, for gate-level simulation) and
#    verilog/dla_engine_chip.pnl.v = the powered netlist Netgen LVS matched (named by lvs_config.json for
#    the organizers' integrated LVS; review finding PHY-2: it used to name the unpowered nl.v).
if [ "${EXPORT:-0}" = 1 ]; then
    cp "$RUN/final/gds/dla_engine_chip.gds" ../gds/dla_engine_chip.gds
    cp "$FILL/dla_engine_chip.nl.v"         ../verilog/dla_engine_chip.nl.v
    cp "$FILL/dla_engine_chip.pnl.v"        ../verilog/dla_engine_chip.pnl.v
    sha256sum ../gds/dla_engine_chip.gds ../verilog/dla_engine_chip.nl.v ../verilog/dla_engine_chip.pnl.v
    echo "Exported $TAG to gds/ and verilog/."
fi
