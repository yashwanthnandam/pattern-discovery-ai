"""Tuned central wave for the 3D flat pair (same budget: BUDGET/200 candidates x 200 turns), straightening first.
Wave over the 8 movable joints (global index g = 0..7), joint subset pitch / yaw / all. Turns alternate A/B like the learner."""
import os, numpy as np
from multiprocessing import Pool
os.environ.setdefault("BODY", "flat")
import mj3d_pair as M

def drive(p, seed, n=200):
    A, P, phi, sub = p; w = M.pair(seed); c0 = w.pts.mean(0); t = 0
    for j in M.ALLJ:
        while w.angles[j] != 0 and t < n: w.act(j, -int(np.sign(w.angles[j]))); t += 1
    k = [0, 0]
    while t < n:
        who = t % 2; js = [j for j in M.OWN[who] if sub == "all" or (sub == "pitch") == (j % 2 == 0)]
        for tries in range(len(js) + 1):
            j = js[k[who] % len(js)]; c = k[who] // len(js); g = M.ALLJ.index(j)
            tgt = int(round(A * np.sin(2 * np.pi * c / P + g * phi))); d = int(np.sign(tgt - w.angles[j])); k[who] += 1
            if d: break
        w.act(j, d or 1); t += 1
    return float(np.linalg.norm((w.pts.mean(0) - c0)[:2]) / 0.1)

def run(seed):
    rng = np.random.default_rng(seed); best = (-1, None)
    for i in range(int(os.environ.get("BUDGET", 10000)) // 200):
        p = (int(rng.integers(1, 3)), int(rng.integers(3, 13)), float(rng.uniform(-np.pi, np.pi)), ["pitch", "yaw", "all"][rng.integers(3)])
        s = drive(p, seed)
        if s > best[0]: best = (s, p)
    return drive(best[1], seed + 1000)

if __name__ == "__main__":
    s0 = int(os.environ.get("S0", 720)); n = int(os.environ.get("N", 8))
    with Pool(min(n, 8)) as p: v = p.map(run, range(s0, s0 + n))
    print(f"tuned central wave: {np.mean(v):.2f}  {np.round(v, 1).tolist()}")
