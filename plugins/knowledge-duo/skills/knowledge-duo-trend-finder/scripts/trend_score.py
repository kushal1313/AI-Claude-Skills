#!/usr/bin/env python3
"""trend_score.py - rank trending-topic candidates with one fixed formula.

  python3 -I trend_score.py candidates.json

candidates.json: [{
  "topic": "Tirupati Space City foundation stone",
  "hours_old": 20,            # age of the newest reliable report
  "sources": 3,               # separate reliable outlets reporting it
  "outliers": [2.4, 3.1],     # optional: views / that channel's median, for videos already covering it
  "telugu_fit": 2,            # 0-2: does a Telugu viewer care? (local, India, science/space/tech)
  "visual_fit": 2,            # 0-2: can 2D cards and icons show it without clips, logos or faces?
  "risk": 0                   # 0-3: crime, politics, religious debate, celebrity gossip, death, unconfirmed claims
}]

score = freshness(0-3) + sources(0-2) + proof(0-3) + telugu_fit + visual_fit - 2*risk
  freshness: <24 h = 3, <48 h = 2, <96 h = 1, older = 0
  sources:   1 outlet = 0 (not usable), 2 = 1, 3+ = 2
  proof:     best outlier multiple: >=3x = 3, >=2x = 2, >=1.3x = 1, none measured = 0
"REALLY TRENDING" needs freshness >= 2 AND sources >= 1 point AND (proof >= 2 OR sources == 2 points).
Topics with risk >= 2 or a single source are listed as SKIP whatever they score.
"""
import json, sys

c = json.load(open(sys.argv[1], encoding="utf-8"))
rows = []
for x in c:
    h = x.get("hours_old", 999)
    fresh = 3 if h < 24 else 2 if h < 48 else 1 if h < 96 else 0
    n = x.get("sources", 0)
    src = 0 if n < 2 else 1 if n == 2 else 2
    m = max(x.get("outliers") or [0])
    proof = 3 if m >= 3 else 2 if m >= 2 else 1 if m >= 1.3 else 0
    risk = x.get("risk", 0)
    s = fresh + src + proof + x.get("telugu_fit", 0) + x.get("visual_fit", 0) - 2 * risk
    trending = fresh >= 2 and src >= 1 and (proof >= 2 or src == 2)
    verdict = "SKIP (risk)" if risk >= 2 else "SKIP (one source)" if n < 2 else "REALLY TRENDING" if trending else "not trending yet"
    rows.append((s, verdict, x["topic"], fresh, src, proof, m, risk))
rows.sort(key=lambda r: (r[1].startswith("SKIP"), -r[0]))
print(f"{'score':>5}  fresh src proof  best-x risk  verdict / topic")
for s, v, t, f, sr, p, m, r in rows:
    print(f"{s:>5}    {f}    {sr}    {p}    {m:>4.1f}   {r}   {v}: {t}")
print("\nSuggest only the top 3 that say REALLY TRENDING. If none do, say so and offer a 'What if?' instead.")
