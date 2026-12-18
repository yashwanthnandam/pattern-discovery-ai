"""Curiosity-driven babbling vs random vs systematic sweep (toy physics, all faults: noise 0.05, 20% servo failure, 10-frame avg).
All agents: first 30 random moves -> body plan (needed to read posture). Then:
  random  : uniform commands
  curious : in the current posture, the command tried least often so far (ties random)  [count-based curiosity]
  sweep   : walk the postures in fixed odometer order; at each, issue its next untried command (coverage heuristic)
Gait learned from the whole record (gait.plan_from) at budgets 200/500/2000; distance of the gait over 200 moves on a fresh worm."""
import os
os.environ.setdefault("AVG", "10")
import itertools, numpy as np
from collections import Counter
from multiprocessing import Pool
from worm import Worm
import discover_body as B, gait as Gt

def mk(seed): return Worm(5, seed=seed, noise=0.05, fail=0.2)

def babble(seed, mode, budget):
    rng = np.random.default_rng(seed + 7); w = mk(seed)
    obs = [w.observe()]; acts = []
    A = [(m, s) for m in range(3) for s in (-1, 1)]
    for _ in range(30):
        a = A[rng.integers(6)]; acts.append(a); obs.append(w.act(*a))
    links, ends, _ = B.discover(np.array(obs), acts, 5)
    nb = {i: [j for l in links for j in l if i in l and j != i] for i in range(5)}
    chain = [ends[0]]
    while len(chain) < 5: chain.append([j for j in nb[chain[-1]] if j not in chain][0])
    mids = chain[1:-1]; cnt = Counter(); order = list(itertools.product(range(-2, 3), repeat=3)); ti = 0
    _, _, wiring = B.discover(np.array(obs), acts, 5)
    jidx = {m: mids.index(wiring[m]) if wiring[m] in mids else m for m in range(3)}
    for t in range(30, budget):
        p = Gt.posture(obs[-1], nb, mids)
        if mode == "random":
            a = A[rng.integers(6)]
        elif mode == "curious":
            c = [cnt[(p, x)] for x in A]; best = [x for x, v in zip(A, c) if v == min(c)]; a = best[rng.integers(len(best))]
        else:  # sweep
            tgt = order[ti % len(order)]
            if p == tgt or all(cnt[(p, x)] > 0 for x in A) and p == tgt:
                pass
            if p == tgt:
                untried = [x for x in A if cnt[(p, x)] == 0]
                if untried: a = untried[0]
                else: ti += 1; a = A[rng.integers(6)]
            else:
                diff = [(m, tgt[jidx[m]] - p[jidx[m]]) for m in range(3) if tgt[jidx[m]] != p[jidx[m]]]
                m, d = diff[0]; a = (m, int(np.sign(d)))
                if cnt[("stuck", ti)] > 15: ti += 1
                cnt[("stuck", ti)] += 1
        cnt[(p, a)] += 1; acts.append(a); obs.append(w.act(*a))
    return np.array(obs), acts

def go(args):
    seed, mode, budget = args
    obs, acts = babble(seed, mode, budget)
    try:
        pol, _, _ = Gt.plan_from(obs, acts, mk(seed), np.random.default_rng(seed))
    except (IndexError, ValueError, KeyError):
        return seed, mode, budget, 0.0
    ds = []
    for k in range(3):                                   # 3 test runs with different noise/failure draws
        w = mk(seed); w.rng = np.random.default_rng(1000 + k); o = w.observe(); s0 = w.pts.mean(0)
        for _ in range(200): o = w.act(*pol(o))
        ds.append(float(np.linalg.norm(w.pts.mean(0) - s0)))
    return seed, mode, budget, float(np.mean(ds))

if __name__ == "__main__":
    jobs = [(s, m, b) for s in range(48) for m in ("random", "curious", "sweep") for b in (200, 500, 1000, 2000)]
    with Pool(8) as p: out = p.map(go, jobs)
    for b in (200, 500, 1000, 2000):
        v = {m: np.array([d for s, mm, bb, d in out if mm == m and bb == b]) for m in ("random", "curious", "sweep")}
        diff = v["curious"] - v["random"]
        print(f"budget {b:>4}: " + "  ".join(f"{m} {x.mean():.2f}" for m, x in v.items()) + f"   curious-random {diff.mean():+.2f} ± {diff.std() / np.sqrt(len(diff)):.2f} (se), curious wins {int((diff > 0).sum())}/{len(diff)}")
