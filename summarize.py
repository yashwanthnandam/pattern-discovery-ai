import json
from collections import defaultdict
import numpy as np

rows = json.load(open("results.json"))
agg = defaultdict(list)
for r in rows:
    for t in ("in-dist 7x7", "OOD 15x15 dense"):
        agg[(r["method"], t, r["budget"])].append(r[t]["interaction"])
methods = ["CRD (active)", "CRD (random)", "CNN", "CNN + rot-augment"]
budgets = sorted({r["budget"] for r in rows})
for t in ("in-dist 7x7", "OOD 15x15 dense"):
    print(f"\n{t} - exact next-frame accuracy on interaction steps (mean of seeds)")
    print(f"{'budget':>8} " + " ".join(f"{m:>18}" for m in methods))
    for b in budgets:
        print(f"{b:>8} " + " ".join(f"{np.mean(agg[(m, t, b)]):>18.3f}" for m in methods))
for r in rows:
    if "laws" in r:
        print(f"\nLaws found by {r['method']} (seed 0, {r['budget']} interactions, R={r['R']}, frame={r['frame']}):")
        for out, subsets, err in r["laws"]:
            print(f"  next[{out}] <- f({', '.join(subsets[0])})  exceptions={err}")
