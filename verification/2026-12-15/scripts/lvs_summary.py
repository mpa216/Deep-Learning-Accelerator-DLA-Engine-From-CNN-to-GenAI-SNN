"""One line per cell comparison in a Netgen LVS report: line, layout cell, source cell, result.
usage: lvs_summary.py <lvs.report>   (| grep -v "match uniquely\." to see only the problems)"""
import sys, re
lines = open(sys.argv[1]).read().split('\n')
i = 0
cur = None
results = []
for n, l in enumerate(lines):
    m = re.match(r'^Circuit 1: (\S+)\s+\|Circuit 2: (\S+)', l)
    if m and n > 0 and lines[n-1].startswith('Subcircuit summary'):
        cur = (m.group(1), m.group(2), n+1)
    if cur and (l.startswith('Netlists match') or l.startswith('Netlists do not match') or l.startswith('Netlist mismatch')):
        results.append((cur[2], cur[0], cur[1], l.strip()))
        cur = None
for r in results:
    print(f"{r[0]:6d}  {r[1]:50s} {r[2]:45s} {r[3]}")
