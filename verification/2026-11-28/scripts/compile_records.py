#!/usr/bin/env python3
"""Compile the RECORDED verification data of the proposed main into flat CSV/JSON files.

    python3 verification/2026-11-28/scripts/compile_records.py      (from the worktree root)

Writes into verification/2026-11-28/data/:
  analog_checks.csv         every check of every analog gate: full pre-layout tier, layout, post-layout (TBL)
  analog_gates.csv          one row per gate: phase, status, expected vs actual run count, checks, least margin
  sta_corners.csv           9-corner setup/hold slack and max-cap/max-slew counts, LVDS layout vs all-digital
  key_metrics.csv           power, size, instance counts, DRC/LVS/antenna counts: LVDS layout vs all-digital
  known_limits.json         the receiver package's KNOWN_LIMITS (what the macro does not guarantee)
"""
import csv
import json
import os
import re

ROOT = os.getcwd()
OUT = os.path.join(ROOT, "verification/2026-11-28/data")
os.makedirs(OUT, exist_ok=True)
A = os.path.join(ROOT, "analog/lvds_rx/results")


def load(p):
    with open(p) as f:
        return json.load(f)


# ------------------------------------------------------------------ analog gates
check_rows, gate_rows = [], []
for label, path in [("prelayout_full", "gates.json"), ("layout", "gates_layout.json"), ("postlayout", "gates_postlayout.json")]:
    p = os.path.join(A, path)
    if not os.path.exists(p):
        continue
    g = load(p)
    for gid, gate in g.get("gates", {}).items():
        checks = gate.get("checks", []) or []
        margins = []
        for c in checks:
            m = c.get("margin")
            if isinstance(m, (int, float)):
                margins.append((m, c.get("metric")))
            check_rows.append({
                "table": label, "gate": gid, "title": gate.get("title", ""), "phase": gate.get("phase", ""),
                "metric": c.get("metric", c.get("path", "")), "where": json.dumps(c.get("where", "")) if c.get("where") else "",
                "expected_limit": c.get("limit", ""), "actual_worst": c.get("worst", ""), "worst_run": c.get("worst_run", ""),
                "margin": c.get("margin", ""), "n_runs": c.get("n", ""), "status": c.get("status", ""),
                "reasons": "; ".join(c.get("reasons", []) or [])[:200],
            })
        least = min(margins) if margins else ("", "")
        gate_rows.append({
            "table": label, "gate": gid, "title": gate.get("title", ""), "phase": gate.get("phase", ""),
            "status": gate.get("status", ""), "expected_runs": gate.get("expected_runs", ""),
            "actual_runs": gate.get("actual_runs", ""), "n_checks": len(checks),
            "checks_passed": sum(1 for c in checks if c.get("status") == "PASS"),
            "least_margin": least[0], "least_margin_metric": least[1],
            "table_generated": g.get("generated", ""), "table_green": g.get("green", ""),
        })
for name, rows in [("analog_checks.csv", check_rows), ("analog_gates.csv", gate_rows)]:
    if rows:
        with open(os.path.join(OUT, name), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
print(f"analog: {len(gate_rows)} gate rows, {len(check_rows)} check rows")

# ------------------------------------------------------------------ STA per corner + key metrics
lv = load(os.path.join(ROOT, "signoff/A56_lvds_phase3/metrics.json"))
ad = load(os.path.join(ROOT, "signoff/A56/metrics.json"))
# the layout-stage metrics (size, instance classes, antenna diodes, wirelength) of the LVDS run of record
st1 = os.path.join(ROOT, "signoff/A56_lvds_phase3/stage1_metrics.json")
if os.path.exists(st1):
    for k, v in load(st1).items():
        lv.setdefault(k, v)
corners = sorted({k.split("corner:")[1] for k in lv if "corner:" in k and k.startswith("timing__setup__ws")})
sta = []
for c in corners:
    sta.append({
        "corner": c,
        "lvds_setup_ws_ns": lv.get(f"timing__setup__ws__corner:{c}"), "alldigital_setup_ws_ns": ad.get(f"timing__setup__ws__corner:{c}"),
        "lvds_hold_ws_ns": lv.get(f"timing__hold__ws__corner:{c}"), "alldigital_hold_ws_ns": ad.get(f"timing__hold__ws__corner:{c}"),
        "lvds_setup_vio": lv.get(f"timing__setup_vio__count__corner:{c}"), "lvds_hold_vio": lv.get(f"timing__hold_vio__count__corner:{c}"),
        "lvds_max_cap_flags": lv.get(f"design__max_cap_violation__count__corner:{c}"),
        "alldigital_max_cap_flags": ad.get(f"design__max_cap_violation__count__corner:{c}"),
        "lvds_max_slew_flags": lv.get(f"design__max_slew_violation__count__corner:{c}"),
        "alldigital_max_slew_flags": ad.get(f"design__max_slew_violation__count__corner:{c}"),
    })
with open(os.path.join(OUT, "sta_corners.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(sta[0]))
    w.writeheader()
    w.writerows(sta)

pat = re.compile(r"^(power__|design__die__|design__core__|design__instance__(count|area)|design__instance__utilization|"
                 r"route__wirelength$|route__drc_errors$|antenna__|antenna_diodes_count|global_route__wirelength|"
                 r"magic__drc|design__lvs_error|design__xor|"
                 r"design__max_(cap|slew|fanout)_violation__count$|timing__(setup|hold)__(ws|tns)$|"
                 r"timing__(setup|hold)_vio__count$|design__power_grid|ir__)")
keys = sorted(k for k in set(lv) | set(ad) if pat.search(k) and "corner:" not in k)
km = [{"metric": k, "lvds_acv_lvds7b": lv.get(k, ""), "alldigital_acv_ring6": ad.get(k, "")} for k in keys]
with open(os.path.join(OUT, "key_metrics.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["metric", "lvds_acv_lvds7b", "alldigital_acv_ring6"])
    w.writeheader()
    w.writerows(km)
print(f"sta: {len(sta)} corners; key metrics: {len(km)}")

# ------------------------------------------------------------------ LVS device counts from the netgen reports
lvs = {}
for tag, p in [("lvds", "signoff/A56_lvds_phase3/netgen_lvs.rpt"), ("alldigital", "signoff/A56/netgen_lvs.rpt")]:
    t = open(os.path.join(ROOT, p), errors="replace").read()
    m = re.findall(r"Number of devices:\s*(\d+)\s*\|\s*Number of devices:\s*(\d+)", t)
    n = re.findall(r"Number of nets:\s*(\d+)\s*\|\s*Number of nets:\s*(\d+)", t)
    lvs[tag] = {"devices": m[-1] if m else None, "nets": n[-1] if n else None,
                "match_uniquely": "Circuits match uniquely" in t}
json.dump(lvs, open(os.path.join(OUT, "lvs_counts.json"), "w"), indent=1)
print("lvs", lvs)

kl = os.path.join(ROOT, "macros/lvds_rx_x3/KNOWN_LIMITS.json")
if os.path.exists(kl):
    json.dump(load(kl), open(os.path.join(OUT, "known_limits.json"), "w"), indent=1)
    print("known limits copied")
