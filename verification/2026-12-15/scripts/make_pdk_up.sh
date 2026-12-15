#!/bin/bash
# Build a throw-away PDK root that is /foss/pdks/gf180mcuD in every respect except the AS standard-cell library's
# SPICE, which is replaced by the given file (the upstream library, as the organizers' PDK carries it).  Symlinks
# only; nothing under /foss/pdks is modified.   make_pdk_up.sh <new_pdk_root> <as_spice_file>
set -eu
NEW=${1:?new pdk root}; SPICE=${2:?as spice}
SRC=/foss/pdks/gf180mcuD
AS=gf180mcu_as_sc_mcu7t3v3
rm -rf "$NEW"; mkdir -p "$NEW/gf180mcuD/libs.ref/$AS/spice"
for e in "$SRC"/* "$SRC"/.config; do [ -e "$e" ] && [ "$(basename "$e")" != libs.ref ] && ln -s "$e" "$NEW/gf180mcuD/$(basename "$e")"; done
for e in "$SRC"/libs.ref/*; do [ "$(basename "$e")" != "$AS" ] && ln -s "$e" "$NEW/gf180mcuD/libs.ref/$(basename "$e")"; done
for e in "$SRC/libs.ref/$AS"/*; do [ "$(basename "$e")" != spice ] && ln -s "$e" "$NEW/gf180mcuD/libs.ref/$AS/$(basename "$e")"; done
cp "$SPICE" "$NEW/gf180mcuD/libs.ref/$AS/spice/$AS.spice"
echo "pdk root $NEW: $AS spice = $(sha256sum "$SPICE" | cut -c1-12) ($SPICE)"
