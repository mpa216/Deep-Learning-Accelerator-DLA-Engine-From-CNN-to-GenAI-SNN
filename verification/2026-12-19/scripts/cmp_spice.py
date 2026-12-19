import re, sys
def blocks(path):
    out, cur, name = {}, None, None
    for line in open(path, errors="replace"):
        s = line.strip()
        if s.lower().startswith(".subckt"):
            name = s.split()[1]; cur = [s]
        elif s.lower().startswith(".ends") and cur is not None:
            out[name] = " ".join(" ".join(cur).split()); cur = None
        elif cur is not None and s and not s.startswith("*"):
            cur.append(s)
    return out
used = sorted(set(re.findall(r"\b(gf180mcu_as_sc_mcu7t3v3__\w+)\s", open(sys.argv[3]).read())))
ours, up = blocks(sys.argv[1]), blocks(sys.argv[2])
same = [c for c in used if c in ours and c in up and ours[c] == up[c]]
diff = [c for c in used if c in ours and c in up and ours[c] != up[c]]
miss_up = [c for c in used if c not in up]
miss_ours = [c for c in used if c not in ours]
print("cell types used in pnl.v:", len(used))
print("identical spice ours vs upstream HEAD:", len(same))
print("DIFFERENT:", diff)
print("missing upstream:", miss_up)
print("missing in ours:", miss_ours)
