"""Fair centralised baseline for the joined MuJoCo pair (same set-up as mj_law.py: 9-marker chain, joint 3 held, 20% servo
failures, turns alternate A/B): ONE travelling wave over both worms' 6 joints, tuned by random search with the same 5k-move
budget (25 candidates x 200 turns), best re-scored on a fresh drive. Seeds 600-607 and 610-617 (compare discovered 12.87 / 10.78)."""
import os
import numpy as np
from multiprocessing import Pool
from mjworm import MjWorm
import linked as Lk

def pair(seed):
    w = MjWorm(n=9, seed=seed, noise=0.0, fail=float(os.environ.get("FAIL", 0.2)), drag=float(os.environ.get("DRAG", 0.3)), ratio=float(os.environ.get("RATIO", 10)), settle=float(os.environ.get("SETTLE", 0.4))); w.motor_to_joint = np.arange(7); return w

def drive(params, seed, rs, turns=200):
    A, P, phi = params; w = pair(seed); w.rng = np.random.default_rng(rs); c0 = w.pts.mean(0); k = [0, 0]
    for t in range(turns):
        who = t % 2; J = Lk.A_J if who == 0 else Lk.B_J; c = k[who] // 3
        for tries in range(3):
            j = J[k[who] % 3]; tgt = int(round(A * np.sin(2 * np.pi * c / P + j * phi))); d = int(np.sign(tgt - w.angles[j]))
            k[who] += 1; c = k[who] // 3
            if d: break
        w.act(j, d or 1)
    return float(np.linalg.norm(w.pts.mean(0) - c0) / 0.1)

def run(seed):
    rng = np.random.default_rng(seed); best = (-1, None)
    for i in range(25):
        p = (int(rng.integers(1, 3)), int(rng.integers(3, 13)), float(rng.uniform(-np.pi, np.pi)))
        s = drive(p, seed, 7)
        if s > best[0]: best = (s, p)
    return drive(best[1], seed, 99)

if __name__ == "__main__":
    for s0 in [int(x) for x in os.environ.get('S0S', '600,610').split(',')]:
        with Pool(8) as p: v = p.map(run, range(s0, s0 + 8))
        print(f"seeds {s0}-{s0+7}: tuned central wave {np.mean(v):.2f}  {np.round(v, 1).tolist()}", flush=True)
