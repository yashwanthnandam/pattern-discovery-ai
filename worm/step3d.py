"""Train on flat ground (wheels, 5k curious babbling, planes law + wariness), then test on ground with a low step beyond each end.
Distance in segments / 200 moves, flat vs step, for: yaw-only worms, pitch-only worms, curriculum (all joints)."""
import os, sys
import numpy as np
from collections import Counter
from multiprocessing import Pool
os.environ["PEN"] = "0.005"
import mj3d_factored as F
from mj3d import Worm3D

def babble(seed, n, sched):
    rng = np.random.default_rng(seed); w = Worm3D(seed=seed, wheels=True, step=float(os.environ.get("STEP_TRAIN", 0))); tried = Counter(); S, Aa, y = [], [], []
    for t in range(n):
        allowed = next(acts for f, acts in sched if t < f * n)
        st = tuple(w.angles); c = [tried[(st, a)] if a in allowed else 10**9 for a in range(8)]
        best = [a for a in range(8) if c[a] == min(c)]; a = best[rng.integers(len(best))]; tried[(st, a)] += 1
        p0 = w.pts; w.act(*F.A[a]); p1 = w.pts
        S.append(st); Aa.append(a); y.append(float((p1.mean(0) - p0.mean(0))[:2] @ F.axis_xy(p0)))
    return np.array(S), np.array(Aa), np.array(y)

def drive(pol, seed, step):
    w = Worm3D(seed=seed, wheels=True, step=step); c0 = w.pts.mean(0)
    for t in range(200): w.act(*F.A[pol[F.ix(w.angles)]])
    return float(np.linalg.norm((w.pts.mean(0) - c0)[:2]) / 0.1)

SCHED = {"yaw only": [(1.0, (2, 3, 6, 7))], "pitch only": [(1.0, (0, 1, 4, 5))],
         "curriculum": [(0.4, (0, 1, 4, 5)), (0.8, (2, 3, 6, 7)), (1.0, tuple(range(8)))]}

def run(args):
    seed, name = args; S, Aa, y = babble(seed, 5000, SCHED[name]); pol = F.fit(S, Aa, y, "planes")
    return [drive(pol, seed + 1000, h) for h in (0.0, 0.012, 0.025)]

if __name__ == "__main__":
    for name in SCHED:
        with Pool(8) as p: out = np.array(p.map(run, [(s, name) for s in range(700, 708)]))
        print(f"{name:>11}: flat {out[:,0].mean():.2f}   step 1.2cm {out[:,1].mean():.2f}   step 2.5cm {out[:,2].mean():.2f}", flush=True)
