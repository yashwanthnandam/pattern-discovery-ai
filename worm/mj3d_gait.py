"""Can a 3D worm with gravity and ISOTROPIC friction discover a gait? (On the flat model, isotropic friction gave ~0.)
Tabular learner over its own joint angles (read directly), curious babbling (least-tried move in this posture), reward = movement
of the body centre along its own axis on the floor; average-reward value iteration. Compare joint sets: all 4 (3D), yaw only
(flat bending), pitch only (up-down). Distance in segments per 200 moves; seeds = different starting headings/noise."""
import os, sys, itertools
import numpy as np
from collections import Counter, defaultdict
from multiprocessing import Pool
from mj3d import Worm3D
WH = os.environ.get('WHEELS') == '1'

def axis_xy(p):
    a = (p[-1] - p[0])[:2]; return a / (np.linalg.norm(a) + 1e-9)

def run(args):
    seed, joints, n = args
    rng = np.random.default_rng(seed); w = Worm3D(seed=seed, wheels=WH)
    A = [(j, s) for j in joints for s in (-1, 1)]; tried = Counter(); R = defaultdict(list); NX = {}
    for t in range(n):
        st = tuple(w.angles); c = [tried[(st, a)] for a in A]; best = [a for a, v in zip(A, c) if v == min(c)]
        a = best[rng.integers(len(best))]; tried[(st, a)] += 1
        p0 = w.pts; w.act(*a); p1 = w.pts
        R[(st, a)].append(float((p1.mean(0) - p0.mean(0))[:2] @ axis_xy(p0))); NX[(st, a)] = tuple(w.angles)
    Rm = {k: np.mean(v) for k, v in R.items()}; states = sorted({k[0] for k in Rm})
    V = {s: 0.0 for s in states}
    for _ in range(200):
        V2 = {s: max([Rm[(s, a)] + V.get(NX[(s, a)], 0) for a in A if (s, a) in Rm] or [0]) for s in states}
        r0 = V2[states[0]]; V = {s: v - r0 for s, v in V2.items()}
    w = Worm3D(seed=seed + 1000, wheels=WH); c0 = w.pts.mean(0)
    for t in range(200):
        st = tuple(w.angles); q = [(Rm[(st, a)] + V.get(NX[(st, a)], 0), a) for a in A if (st, a) in Rm]
        a = max(q)[1] if q else A[rng.integers(len(A))]; w.act(*a)
    learned = np.linalg.norm((w.pts.mean(0) - c0)[:2]) / 0.1
    w = Worm3D(seed=seed + 2000, wheels=WH); c0 = w.pts.mean(0)
    for t in range(200): w.act(*A[rng.integers(len(A))])
    rand = np.linalg.norm((w.pts.mean(0) - c0)[:2]) / 0.1
    return learned, rand

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 3000
    for name, J in (("3D: all joints", (0, 1, 2, 3)), ("flat: yaw only", (1, 3)), ("up-down: pitch only", (0, 2))):
        with Pool(8) as p: out = p.map(run, [(s, J, n) for s in range(700, 708)])
        L, Rr = zip(*out)
        print(f"{name:>22}: learned {np.mean(L):.2f}  random {np.mean(Rr):.2f}   per worm {np.round(L, 1).tolist()}", flush=True)
