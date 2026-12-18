"""Fair baseline for the 3D wheeled worm: a travelling wave in joint-angle space, tuned by random search with the SAME move budget
the learner had (5k moves; each candidate scored on one 200-move drive -> 25 candidates). Wave: target angle of joint j at cycle
position c is round(A * sin(2*pi*c/P + j*phi)); each move steps one joint (cyclically over the active joints) toward its
target, exactly the learner's action set. Active joints chosen at random among {pitch, yaw, all}. Best candidate re-scored on
a fresh drive. Compare: learned 12.3-12.4 (Rounds 99-102)."""
import os, sys
import numpy as np
from multiprocessing import Pool
from mj3d import Worm3D

SETS = {"pitch": (0, 2), "yaw": (1, 3), "all": (0, 1, 2, 3)}

def drive(params, seed, n=200):
    A, P, phi, js = params; w = Worm3D(seed=seed, wheels=True); c0 = w.pts.mean(0); k = 0; c = 0
    t0 = 0
    for j in range(4):                              # fair baseline: first straighten every joint (moves counted)
        while w.angles[j] != 0 and t0 < n: w.act(j, -int(np.sign(w.angles[j]))); t0 += 1
    for t in range(t0, n):
        j = js[k % len(js)]; tgt = int(round(A * np.sin(2 * np.pi * c / P + j * phi)))
        d = int(np.sign(tgt - w.angles[j]))
        if d == 0:                                  # already there: advance the cycle, take the next joint
            k += 1; c += 1 if k % len(js) == 0 else 0
            j = js[k % len(js)]; tgt = int(round(A * np.sin(2 * np.pi * c / P + j * phi))); d = int(np.sign(tgt - w.angles[j])) or 1
        w.act(j, d); k += 1
        if k % len(js) == 0: c += 1
    return float(np.linalg.norm((w.pts.mean(0) - c0)[:2]) / 0.1)

def run(seed, budget=int(os.environ.get("BUDGET", 5000))):
    rng = np.random.default_rng(seed); best = (-1, None)
    for i in range(budget // 200):
        params = (int(rng.integers(1, 3)), int(rng.integers(3, 13)), float(rng.uniform(-np.pi, np.pi)),
                  SETS[["pitch", "yaw", "all"][rng.integers(3)]])
        s = drive(params, seed)
        if s > best[0]: best = (s, params)
    return drive(best[1], seed + 1000), best[1]

if __name__ == "__main__":
    with Pool(8) as p: out = p.map(run, range(int(os.environ.get("S0", 700)), int(os.environ.get("S0", 700)) + 8))
    v = [o[0] for o in out]
    print(f"tuned wave (equal budget): {np.mean(v):.2f}  per worm {np.round(v, 1).tolist()}")
    print("best params:", [(o[1][0], o[1][1], round(o[1][2], 2), o[1][3]) for o in out])
