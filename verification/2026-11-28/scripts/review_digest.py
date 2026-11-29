#!/usr/bin/env python3
"""Digest of the review workflow (3 reviewers + 1 adversarial verifier).

    python3 review_digest.py <workflow output or journal.jsonl> <out_dir>

Writes <out_dir>/review_final.json (findings + verdicts + strengths + missing topics, merged per finding) and prints a
compact table: id, area, reviewer severity -> verifier verdict / corrected severity, title."""
import json
import os
import sys

src, out_dir = sys.argv[1], sys.argv[2]
os.makedirs(out_dir, exist_ok=True)
text = open(src).read()
result = None
if src.endswith(".jsonl"):
    reviews, verdict = [], None
    for line in text.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        r = e.get("result")
        if isinstance(r, dict) and "findings" in r:
            reviews.append(r)
        elif isinstance(r, dict) and "verdicts" in r:
            verdict = r
    result = {"reviews": reviews, "verification": verdict,
              "strengths": [f"[{a}] {s}" for a, r in zip(["digital", "physical", "lvds"], reviews) for s in r.get("strengths", [])],
              "notes": {a: r.get("notes", "") for a, r in zip(["digital", "physical", "lvds"], reviews)}}
else:
    i = text.find("{")
    result = json.JSONDecoder().raw_decode(text[i:])[0]

findings = result.get("findings")
if findings is None:                         # journal form: rebuild ids the way the workflow does
    findings, areas = [], ["digital", "physical", "lvds"]
    for a, r in zip(areas, result["reviews"]):
        for i, f in enumerate(r["findings"]):
            findings.append({**f, "id": f"{a.upper()[:3]}-{i + 1}", "area": a})
ver = (result.get("verification") or {})
vmap = {v["id"]: v for v in ver.get("verdicts", [])}
merged = []
for f in findings:
    v = vmap.get(f["id"], {})
    merged.append({**f, "verdict": v.get("verdict"), "verified_severity": v.get("corrected_severity"),
                   "verifier_checked": v.get("checked"), "verifier_note": v.get("note")})
order = {"critical": 0, "major": 1, "minor": 2, "info": 3, None: 4}
merged.sort(key=lambda f: (f["verdict"] == "refuted", order.get(f["verified_severity"] or f["severity"], 4), f["id"]))
json.dump({"findings": merged, "strengths": result.get("strengths", []), "notes": result.get("notes", {}),
           "missing_topics": ver.get("missing_topics", [])}, open(os.path.join(out_dir, "review_final.json"), "w"), indent=1)
for f in merged:
    print(f"{f['id']:7} {f['area'][:4]:4} {f['severity'][:5]:5} -> {str(f['verdict'])[:9]:9} {str(f['verified_severity'])[:5]:5} | {f['title'][:150]}")
print("\nMISSING TOPICS:")
for m in ver.get("missing_topics", []):
    print("-", m[:300])
print(f"\n{len(merged)} findings; verdicts: " + ", ".join(f"{k}={sum(1 for f in merged if f['verdict'] == k)}"
                                                   for k in ("confirmed", "partly", "refuted", None)))
