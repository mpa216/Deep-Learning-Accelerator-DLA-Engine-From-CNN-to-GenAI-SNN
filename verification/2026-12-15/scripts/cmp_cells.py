"""Compare standard-cell subckts between spice files, per used cell.
usage: cmp_cells.py used_cells.txt ours.spice A.spice B.spice ...  (labels = file basenames given as label=path)"""
import sys, re
def subckts(path):
    out, cur, name = {}, None, None
    for line in open(path):
        s = line.strip()
        if s.lower().startswith('.subckt'):
            name = s.split()[1]; cur = [s]
        elif s.lower().startswith('.ends') and cur is not None:
            out[name] = cur; cur = None
        elif cur is not None and s and not s.startswith('*'):
            cur.append(s)
    return out
def canon(lines):
    # device multiset with sorted s/d, ignoring device names and ad/as/pd/ps
    hdr = lines[0].split()
    pins = hdr[2:]
    devs = []
    for l in lines[1:]:
        t = l.split()
        if not t[0].upper().startswith(('X', 'M')): devs.append(('?', l)); continue
        d, g, s, b, model = t[1:6]
        params = {k.lower(): v for k, v in (p.split('=') for p in t[6:] if '=' in p)}
        devs.append((model, tuple(sorted((d, s))), g, b, params.get('w'), params.get('l')))
    return pins, sorted(map(str, devs))
used = [l.split()[1] for l in open(sys.argv[1]) if l.strip()]
libs = []
for a in sys.argv[2:]:
    lab, p = a.split('=', 1); libs.append((lab, subckts(p)))
base_lab, base = libs[0]
print(f"{'cell':42s} " + ' '.join(f"{lab:>14s}" for lab, _ in libs[1:]))
for c in used:
    row = []
    for lab, lib in libs[1:]:
        if c not in lib: row.append('MISSING'); continue
        if c not in base: row.append('base-missing'); continue
        if base[c] == lib[c]: row.append('identical'); continue
        pb, db = canon(base[c]); pl, dl = canon(lib[c])
        if pb != pl: row.append('PIN-ORDER')
        elif db == dl: row.append('same-devs')   # only names/ad/as/pd/ps/net names differ
        else: row.append('DIFFERENT')
    flag = '  <==' if any(r not in ('identical', 'same-devs', 'PIN-ORDER') for r in row) else ''
    print(f"{c:42s} " + ' '.join(f"{r:>14s}" for r in row) + flag)
