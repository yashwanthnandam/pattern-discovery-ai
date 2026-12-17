import json
import re
from collections import defaultdict
import numpy as np

rows = json.load(open("e3_results.json"))
VERTS = {"triangle": 3, "square": 4, "pentagon": 5, "hexagon": 6, "octagon": 8, "tetra": 4}
SMOOTH = {"disk": "rebit", "ball": "qubit"}
FAMILIES = {"linear": "linear(", "classical": "classical(", "polytope": "polytope(", "quantum": ("rebit", "qubit")}


def k_of(name):
    m = re.match(r"(classical|polytope)\((?:\d+,)?(\d+)\)", name)
    return int(m.group(2)) if m else None


def identified(world, chosen):
    if world in SMOOTH:
        return chosen == SMOOTH[world]
    return k_of(chosen) == VERTS[world]


def family_pick(res, fam):
    pref = FAMILIES[fam]
    names = [n for n in res if n.startswith(pref)]
    return min(names, key=lambda n: res[n]["sel"])


def readout_ok(world, r):
    """Geometry read off the best-scoring model (if it is a 2-D polytope)."""
    c = r["chosen"]
    if world in SMOOTH:
        return c == SMOOTH[world]
    if c.startswith("polytope(3,"):
        return r["results"][c]["eff_vertices"] == VERTS[world]
    return k_of(c) == VERTS[world]


worlds = ["triangle", "square", "pentagon", "hexagon", "octagon", "disk", "tetra", "ball"]
for m in sorted({r["m"] for r in rows}):
    print(f"\n=== {m} repeats per experiment. Error on NEVER-RUN experiments (mean abs. prob. error)")
    print(f"{'world':>9} {'naive':>6} {'1-SE':>5} {'readout':>7}  {'parsimonious choice (per instance)':<52} "
          + " ".join(f"{f:>9}" for f in FAMILIES) + f" {'AI choice':>9} {'hindsight':>9}")
    tot = defaultdict(list)
    for w in worlds:
        rs = [r for r in rows if r["world"] == w and r["m"] == m]
        ident = sum(identified(w, r["chosen"]) for r in rs)
        ident2 = sum(identified(w, r["chosen_1se"]) for r in rs)
        ident3 = sum(readout_ok(w, r) for r in rs)
        fam = {f: np.mean([r["results"][family_pick(r["results"], f)]["hidden_mae"] for r in rs]) for f in FAMILIES}
        ch = np.mean([r["results"][r["chosen"]]["hidden_mae"] for r in rs])
        hind = np.mean([min(v["hidden_mae"] for v in r["results"].values()) for r in rs])
        for f, v in fam.items():
            tot[f].append(v)
        ch2 = np.mean([r["results"][r["chosen_1se"]]["hidden_mae"] for r in rs])
        tot["AI"].append(ch); tot["AI2"].append(ch2); tot["hind"].append(hind)
        tot["id"].append(ident / len(rs)); tot["id2"].append(ident2 / len(rs)); tot["id3"].append(ident3 / len(rs))
        chosen = ", ".join(r["chosen_1se"] for r in sorted(rs, key=lambda r: r["seed"]))
        print(f"{w:>9} {ident:>4}/{len(rs)} {ident2:>3}/{len(rs)} {ident3:>5}/{len(rs)}  {chosen:<52} "
              + " ".join(f"{fam[f]:>9.4f}" for f in FAMILIES) + f" {ch:>9.4f} {hind:>9.4f}")
    print(f"{'MEAN':>9} {np.mean(tot['id']) * 100:>5.0f}% {np.mean(tot['id2']) * 100:>4.0f}% {np.mean(tot['id3']) * 100:>6.0f}%  {'(AI error with parsimony: %.4f)' % np.mean(tot['AI2']):<52} "
          + " ".join(f"{np.mean(tot[f]):>9.4f}" for f in FAMILIES)
          + f" {np.mean(tot['AI']):>9.4f} {np.mean(tot['hind']):>9.4f}")
    print(f"{'WORST':>9} {'':>20}  {'':<52} "
          + " ".join(f"{max(tot[f]):>9.4f}" for f in FAMILIES)
          + f" {max(tot['AI']):>9.4f} {max(tot['hind']):>9.4f}")
