import json
from collections import defaultdict
import numpy as np

d = json.load(open("curiosity_results.json"))
acc, cov = defaultdict(list), defaultdict(list)
for r in d["results"]:
    acc[(r["kind"], r["budget"])].append(r["OOD 15x15 dense"]["interaction"])
    cov[(r["kind"], r["budget"])].append(r["box_outcomes_seen"])
kinds = ["random", "novelty", "greedy", "imagination"]
budgets = sorted({r["budget"] for r in d["results"]})
print("OOD dense accuracy on interaction steps (mean over seeds) | box outcomes discovered /5")
print(f"{'budget':>7} " + " ".join(f"{k:>18}" for k in kinds))
for b in budgets:
    print(f"{b:>7} " + " ".join(f"{np.mean(acc[(k, b)]):>10.3f} ({np.mean(cov[(k, b)]):.1f}/5)" for k in kinds))

print("\nFirst step at which each rare event was produced (median over seeds; '-' = never in 3200)")
events = ["box", "hole", "gem"]
for k in kinds:
    cells = []
    for e in events:
        v = [f["first_seen"].get(e) for f in d["first_seen"] if f["kind"] == k]
        never = sum(x is None for x in v)
        vals = [x for x in v if x is not None]
        s = f"{int(np.median(vals))}" if vals else "-"
        cells.append(f"box->{e}: {s:>5}" + (f" ({never} never)" if never else ""))
    print(f"{k:>12}: " + "   ".join(cells))
