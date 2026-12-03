#!/usr/bin/env python3
"""Which cells would Magic fail to flatten under a set of EXTRACT_FLATGLOB patterns?

    python3 verification/2026-12-03/scripts/flatglob_check.py <gds> <pattern> [<pattern> ...]   (inside apic_headless)

The organizers' extraction (extra_be_checks run_extract) reads the GDS with `gds flatglob <pattern>` + `gds flatten
yes`, then exits ("Could not flatten X because it contains N subcells") if any cell matching a pattern still has
child cells. A matching cell flattens only if every cell below it matches too.  Glob syntax: Tcl `string match`.
"""
import fnmatch
import sys

import klayout.db as kdb


def tcl_match(pattern, name):
    # Tcl string match: * ? [chars]; fnmatchcase has the same meaning for these
    return fnmatch.fnmatchcase(name, pattern)


ly = kdb.Layout()
ly.read(sys.argv[1])
patterns = sys.argv[2:]
top = ly.top_cells()[0]
used = set(top.called_cells())
matched = {ci for ci in used if any(tcl_match(p, ly.cell(ci).name) for p in patterns)}
bad = []
for ci in sorted(matched, key=lambda c: ly.cell(c).name):
    below = set(ly.cell(ci).called_cells())
    unmatched = sorted(ly.cell(c).name for c in below - matched)
    if unmatched:
        bad.append((ly.cell(ci).name, unmatched))
print(f"patterns: {patterns}")
print(f"cells matching: {len(matched)}; that would fail to flatten: {len(bad)}")
for name, children in bad[:20]:
    print(f"  {name}: unmatched below: {', '.join(children[:6])}{' ...' if len(children) > 6 else ''}")
