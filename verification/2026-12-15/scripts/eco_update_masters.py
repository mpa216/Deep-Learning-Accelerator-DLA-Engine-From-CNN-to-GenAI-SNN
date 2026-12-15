"""ECO: give standard-cell masters in a placed/global-routed OpenDB the pin and obstruction geometry of a corrected LEF.

The pre-detailed-route database of run acv_mb_esd5e still carries the 2026-06-12 abstracts of buff_8, clkbuff_8 and
dlybuff_2. Upstream's 2026-07-14 hotfix moved the Y pin of buff_8 / clkbuff_8 (and their A pin by 0.08 um), so the
detailed router must see the corrected abstracts before it connects to them. Footprint (SIZE, site, rails) is
unchanged, so placement, global routes (guides) and every other cell stay exactly as they are.

OpenDB cannot delete a master's pin boxes (dbBox_destroy leaves them in place), so the masters are replaced instead:
  1. read the corrected macros under temporary names (<cell>__ecotmp) and move every instance onto them;
  2. destroy the old masters (now unreferenced);
  3. read the corrected macros again under their real names and move every instance back; destroy the temporaries.
dbInst.swapMaster keeps location, orientation, placement status and every pin connection (matched by pin name).
The result is checked: same instances, same connections, each master's geometry equal to the corrected LEF.

usage (inside apic_headless, with the FLOW's OpenROAD: the container's newer one writes a schema the flow can't read):
  /foss/tools/openroad-librelane/bin/openroad -no_init -exit -python eco_update_masters.py \
      <in.odb> <tech.lef> <corrected library.lef> <workdir> <out.odb> <out.def> cell [cell ...]
"""
import re
import sys
from pathlib import Path

import odb

LIB = "gf180mcu_as_sc_mcu7t3v3"


def boxes_of(geoms):
    return sorted((b.getTechLayer().getName(), b.xMin(), b.yMin(), b.xMax(), b.yMax()) for b in geoms
                  if not b.isVia())


def master_shape(m):
    return {"size": (m.getWidth(), m.getHeight()),
            "pins": {t.getName(): (t.getIoType(), t.getSigType(), [boxes_of(p.getGeometry()) for p in t.getMPins()])
                     for t in m.getMTerms()},
            "obs": boxes_of(m.getObstructions())}


def find(dbx, name):
    for lib in dbx.getLibs():
        m = lib.findMaster(name)
        if m:
            return m
    return None


def macro_lef(full_lef, names, suffix):
    """A LEF holding only the named MACRO blocks, renamed with suffix (MACRO, FOREIGN and END lines)."""
    text = Path(full_lef).read_text()
    out = ["VERSION 5.7 ;", 'BUSBITCHARS "[]" ;', 'DIVIDERCHAR "/" ;']
    for n in names:
        m = re.search(rf"^MACRO {re.escape(n)}\s*$.*?^END {re.escape(n)}\s*$", text, re.S | re.M)
        assert m, n
        block = m.group(0)
        block = re.sub(rf"^MACRO {re.escape(n)}\s*$", f"MACRO {n}{suffix}", block, flags=re.M)
        block = re.sub(rf"^(\s*FOREIGN) {re.escape(n)}\b", rf"\1 {n}{suffix}", block, flags=re.M)
        block = re.sub(rf"^END {re.escape(n)}\s*$", f"END {n}{suffix}", block, flags=re.M)
        out.append(block)
    out.append("END LIBRARY")
    return "\n".join(out) + "\n"


def connections(block, names):
    conn = {}
    for inst in block.getInsts():
        if inst.getMaster().getName() in names:
            conn[inst.getName()] = (inst.getMaster().getName(), inst.getLocation(), inst.getOrient(),
                                    inst.getPlacementStatus(),
                                    sorted((it.getMTerm().getName(), it.getNet().getName() if it.getNet() else None)
                                           for it in inst.getITerms()))
    return conn


def main():
    in_odb, tech_lef, lib_lef, work, out_odb, out_def = sys.argv[1:7]
    names = [f"{LIB}__{c}" for c in sys.argv[7:]]
    Path(work).mkdir(parents=True, exist_ok=True)

    db = odb.dbDatabase.create()
    odb.read_db(db, in_odb)
    block = db.getChip().getBlock()
    ref = odb.dbDatabase.create()               # the corrected abstracts on their own, for the final check
    odb.read_lef(ref, tech_lef)
    odb.read_lef(ref, lib_lef)

    before = connections(block, set(names))
    n_all_before = {}
    for inst in block.getInsts():
        n_all_before[inst.getMaster().getName()] = n_all_before.get(inst.getMaster().getName(), 0) + 1
    for n in names:
        o, r = master_shape(find(db, n)), master_shape(find(ref, n))
        if o["size"] != r["size"] or {p: v[:2] for p, v in o["pins"].items()} != {p: v[:2] for p, v in r["pins"].items()}:
            raise SystemExit(f"{n}: size, pin names or pin directions differ -- not a drop-in abstract")
        print(f"{n}: {sum(1 for v in before.values() if v[0] == n)} instances; pins whose geometry changes: "
              f"{[p for p in o['pins'] if o['pins'][p][2] != r['pins'][p][2]]}; obstruction boxes "
              f"{len(o['obs'])} -> {len(r['obs'])}")

    tmp_lef, fix_lef = Path(work) / "eco_tmp.lef", Path(work) / "eco_fix.lef"
    tmp_lef.write_text(macro_lef(lib_lef, names, "__ecotmp"))
    fix_lef.write_text(macro_lef(lib_lef, names, ""))

    # 1. temporaries
    odb.read_lef(db, str(tmp_lef))
    for inst in block.getInsts():
        n = inst.getMaster().getName()
        if n in names:
            assert inst.swapMaster(find(db, n + "__ecotmp")), inst.getName()
    # 2. old masters out
    for n in names:
        old = find(db, n)
        odb.dbMaster_destroy(old)
        if find(db, n) is not None:
            raise SystemExit(f"{n}: old master could not be destroyed")
    # 3. corrected masters under the real names, instances back, temporaries out
    odb.read_lef(db, str(fix_lef))
    for inst in block.getInsts():
        n = inst.getMaster().getName()
        if n.endswith("__ecotmp"):
            assert inst.swapMaster(find(db, n[: -len("__ecotmp")])), inst.getName()
    for n in names:
        odb.dbMaster_destroy(find(db, n + "__ecotmp"))
        if find(db, n + "__ecotmp") is not None:
            raise SystemExit(f"{n}__ecotmp: temporary master could not be destroyed")

    # checks
    after = connections(block, set(names))
    if before != after:
        diff = [k for k in before if before[k] != after.get(k)]
        raise SystemExit(f"instances/connections changed for {len(diff)} instances, e.g. {diff[:3]}")
    n_all_after = {}
    for inst in block.getInsts():
        n_all_after[inst.getMaster().getName()] = n_all_after.get(inst.getMaster().getName(), 0) + 1
    if n_all_before != n_all_after:
        raise SystemExit("instance count per master changed")
    for n in names:
        if master_shape(find(db, n)) != master_shape(find(ref, n)):
            raise SystemExit(f"{n}: geometry after the ECO differs from the corrected LEF")
    print(f"check: {len(after)} instances keep name, master name, location, orientation, status and every pin "
          f"connection; instance count per master unchanged ({sum(n_all_after.values())} instances); "
          f"geometry of {len(names)} masters = corrected LEF")

    odb.write_db(db, out_odb)
    odb.write_def(block, out_def)
    print(f"wrote {out_odb} and {out_def}")


main()
