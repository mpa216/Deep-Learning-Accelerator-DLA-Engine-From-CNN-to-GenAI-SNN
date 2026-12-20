"""Wrap Magic's flat (top-level, no .subckt) netlist into a .subckt named TOP whose ports are the
reference netlist's top-level ports, so netgen can compare it with the reference.
Usage: python3 a4_wrap_flat.py FLAT.spice REF.spice TOP OUT.spice"""
import sys, re
flat, ref, top, out = sys.argv[1:5]
# ports of TOP in the reference (join continuation lines)
lines, cur = [], ''
for ln in open(ref):
    ln = ln.rstrip('\n')
    if ln.startswith('+'): cur += ' ' + ln[1:]
    else:
        if cur: lines.append(cur)
        cur = ln
lines.append(cur)
hdr = [l for l in lines if l.lower().startswith('.subckt') and l.split()[1] == top][0]
ports = hdr.split()[2:]
body = open(flat).read()
nets = set(re.findall(r'\S+', body))
missing = [p for p in ports if p not in nets]
print('ports from reference: %d; not found as a net name in the flat netlist: %s' % (len(ports), missing))
with open(out, 'w') as f:
    f.write('.subckt %s %s\n' % (top, ' '.join(ports)))
    f.write(body)
    f.write('\n.ends\n')
print('wrote', out)
