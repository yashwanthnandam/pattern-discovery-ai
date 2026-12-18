"""Curious (least-tried command in current posture, closed loop) vs random babbling in MuJoCo, all faults on
(camera noise 0.05 segment per frame, 10-frame average, 20% servo failures). 10 FRESH worms (seeds 100-109). Budgets 500/1000.
Gait from the whole record; distance (body lengths) over 200 moves, averaged over 3 test runs."""
import os
os.environ.setdefault("AVG", "10")
import numpy as np
from collections import Counter
from multiprocessing import Pool
from mjworm import MjWorm
import discover_body as B, gait as Gt

A = [(m, s) for m in range(3) for s in (-1, 1)]
def mk(seed): return MjWorm(seed=seed, noise=0.005, fail=0.2)

def go(args):
    seed, mode, budget = args
    rng = np.random.default_rng(seed + 7); w = mk(seed); obs = [w.observe()]; acts = []
    for _ in range(30):
        a = A[rng.integers(6)]; acts.append(a); obs.append(w.act(*a))
    links, ends, _ = B.discover(np.array(obs), acts, 5)
    nb = {i: [j for l in links for j in l if i in l and j != i] for i in range(5)}
    chain = [ends[0]]
    while len(chain) < 5: chain.append([j for j in nb[chain[-1]] if j not in chain][0])
    mids = chain[1:-1]; cnt = Counter()
    for _ in range(30, budget):
        p = Gt.posture(obs[-1], nb, mids)
        if mode == "curious":
            c = [cnt[(p, x)] for x in A]; best = [x for x, v in zip(A, c) if v == min(c)]; a = best[rng.integers(len(best))]
        else:
            a = A[rng.integers(6)]
        cnt[(p, a)] += 1; acts.append(a); obs.append(w.act(*a))
    try:
        pol, _, _ = Gt.plan_from(np.array(obs), acts, mk(seed), np.random.default_rng(seed))
    except (IndexError, ValueError, KeyError):
        return seed, mode, budget, 0.0
    ds = []
    for k in range(3):
        w = mk(seed); w.rng = np.random.default_rng(1000 + k); o = w.observe(); s0 = w.pts.mean(0)
        for _ in range(200): o = w.act(*pol(o))
        ds.append(float(np.linalg.norm(w.pts.mean(0) - s0) / 0.1))
    return seed, mode, budget, float(np.mean(ds))

if __name__ == "__main__":
    jobs = [(s, m, b) for s in range(100, 110) for m in ("random", "curious") for b in (500, 1000)]
    with Pool(8) as p: out = p.map(go, jobs)
    for b in (500, 1000):
        r = np.array([d for s, m, bb, d in sorted(out) if m == "random" and bb == b])
        c = np.array([d for s, m, bb, d in sorted(out) if m == "curious" and bb == b])
        print(f"MuJoCo budget {b}: random {r.mean():.2f}  curious {c.mean():.2f}  ratio {c.mean() / r.mean():.2f}  curious wins {(c > r).sum()}/10")
        print(f"   random {np.round(r, 1).tolist()}\n   curious {np.round(c, 1).tolist()}")
