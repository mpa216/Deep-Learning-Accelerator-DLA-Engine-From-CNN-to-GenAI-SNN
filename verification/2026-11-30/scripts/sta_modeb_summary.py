#!/usr/bin/env python3
"""Summarize the nine per-corner logs of sta_modeb_post.sh (OpenSTA 3.1) as expected vs actual.
   python3 sta_modeb_summary.py <dir with <corner>.txt>"""
import glob
import os
import re
import sys

D = sys.argv[1]
CORNERS = ["nom_tt_025C_3v30", "min_tt_025C_3v30", "max_tt_025C_3v30", "nom_ss_125C_3v00", "min_ss_125C_3v00",
           "max_ss_125C_3v00", "nom_ff_n40C_3v60", "min_ff_n40C_3v60", "max_ff_n40C_3v60"]


def sections(txt):
    out, cur = {}, None
    for line in txt.splitlines():
        m = re.match(r"^#### (.*)$", line)
        if m:
            cur = m.group(1).split(" (")[0].split(":")[0].strip()
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def table_slacks(txt, kind):
    """Slacks of the rows of every 'kind' (max_delay/setup | min_delay/hold) end-format table in txt."""
    res = []
    for blk in re.split(r"\n(?=(?:max_delay/setup|min_delay/hold) group)", txt):
        if not blk.lstrip().startswith(kind):
            continue
        for m in re.finditer(r"\s(-?\d+\.\d+)\s+\((MET|VIOLATED)\)", blk):
            res.append(float(m.group(1)))
    return res


rows = []
fails = 0
for c in CORNERS:
    f = os.path.join(D, c + ".txt")
    if not os.path.exists(f):
        rows.append((c, "missing log"))
        fails += 1
        continue
    txt = open(f).read()
    if "STA_CORNER_DONE" not in txt:
        rows.append((c, "did not finish: " + " ".join(l for l in txt.splitlines() if "Error" in l)[:200]))
        fails += 1
        continue
    S = sections(txt)
    ws = dict(re.findall(r"worst slack (max|min) (-?[\d.]+)", S.get("WORST SLACK", "")))
    ddr_s = table_slacks(S.get("DDR CAPTURE", ""), "max_delay/setup")
    ddr_h = table_slacks(S.get("DDR CAPTURE", ""), "min_delay/hold")
    dly = {}
    cur = None
    for line in S.get("RECEIVER OUTPUT BUFFERS", "").splitlines():
        m = re.search(r"Instance:? *(u_rxbuf_\w+)", line) or re.search(r"(u_rxbuf_\w+)/A", line)
        if m:
            cur = m.group(1)
        m = re.match(r"^\s*Delay = (-?[\d.]+)", line)
        if m and cur:
            dly.setdefault(cur, []).append(float(m.group(1)))
    # report_dcalc does not always print the instance; fall back to call order
    if not dly:
        vals = [float(v) for v in re.findall(r"^\s*Delay = (-?[\d.]+)", S.get("RECEIVER OUTPUT BUFFERS", ""), re.M)]
        n = len(vals) // 3 if vals else 0
        for i, b in enumerate(("u_rxbuf_lclk", "u_rxbuf_data", "u_rxbuf_frm")):
            if n:
                dly[b] = vals[i * n:(i + 1) * n]
    caps = [float(v) for v in re.findall(r"Total capacitance:\s*(-?[\d.]+)", S.get("RECEIVER OUTPUT NETS", ""))]
    cen_h = table_slacks(S.get("SRAM CEN HOLD", ""), "min_delay/hold")
    cdc = table_slacks(S.get("CLOCK-DOMAIN CROSSINGS", ""), "max_delay/setup")
    miso = table_slacks(S.get("MISO_OUT", ""), "max_delay/setup")
    unc = re.search(r"There (?:are|is) (\d+) unconstrained endpoint", S.get("UNCONSTRAINED ENDPOINTS", ""))
    unc_n = int(unc.group(1)) if unc else 0
    viol = len(re.findall(r"VIOLATED", S.get("MAX SLEW / MAX CAPACITANCE VIOLATORS", "")))

    def mn(v):
        return min(v) if v else None

    dmax = max((max(v) for k, v in dly.items() if k != "u_rxbuf_lclk" and v), default=None)
    dmin = min((min(v) for k, v in dly.items() if k != "u_rxbuf_lclk" and v), default=None)
    checks = [
        ("setup WNS >= 0", ws.get("max"), lambda v: v is not None and float(v) >= 0),
        ("hold WNS >= 0", ws.get("min"), lambda v: v is not None and float(v) >= 0),
        ("DDR setup >= 0", mn(ddr_s), lambda v: v is not None and v >= 0),
        ("DDR hold >= 0", mn(ddr_h), lambda v: v is not None and v >= 0),
        ("data/frame buffer delay in [0.00, 0.40] ns", (dmin, dmax),
         lambda v: v[0] is not None and v[0] >= 0.0 and v[1] <= 0.40),
        ("RXk_O load <= 0.030 pF", max(caps) if caps else None, lambda v: v is not None and v <= 0.030),
        ("SRAM CEN hold >= 0", mn(cen_h), lambda v: v is not None and v >= 0),
        ("CDC max_delay >= 0", mn(cdc), lambda v: v is None or v >= 0),
        ("MISO_OUT setup >= 0", mn(miso), lambda v: v is None or v >= 0),
        ("unconstrained endpoints = 9 (6 LVDS pads + 3 synchroniser D pins)", unc_n, lambda v: v == 9),
        ("max slew / max cap violators = 0", viol, lambda v: v == 0),
    ]
    out = []
    for name, val, ok in checks:
        good = ok(val)
        fails += 0 if good else 1
        if isinstance(val, tuple):
            sval = "%s..%s" % tuple("-" if x is None else "%.3f" % x for x in val)
        elif isinstance(val, float):
            sval = "%.3f" % val
        else:
            sval = str(val)
        out.append(f"{'PASS' if good else 'FAIL'} {name}: {sval}")
    rows.append((c, "\n    ".join(out)))

print("\n==== OpenSTA 3.1 post-layout summary (expected vs actual per corner)")
for c, r in rows:
    print(f"  {c}\n    {r}")
print(f"STA_SUMMARY {'PASS' if fails == 0 else 'FAIL'} ({fails} failed checks)")
