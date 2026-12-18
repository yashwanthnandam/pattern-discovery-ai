"""Gap gate: random crawling waves (no sticky ends). Outcome per run: crossed (all segments past the gap on the right platform),
fell (some segment below the platform top), or stuck. One worm (5 segs) vs joined pair (10 segs, middle joint never moved)."""
import os, sys, numpy as np
from multiprocessing import Pool
import mj_bridge as B

def run(args):
    n, gap, seed = args; rng = np.random.default_rng(seed)
    A, P, phi = int(rng.integers(1, 3)), int(rng.integers(3, 13)), float(rng.uniform(-np.pi, np.pi))
    sub = ["yaw", "pitch", "all"][rng.integers(3)]
    w = B.World([(n, -n * B.L + 0.02, 0)], gap=gap)
    js = [j for j in range(n - 1) if not (n == 10 and j == 4) and (sub == "all" or (sub == "pitch") == (j % 2 == 0))]
    k = 0; fell = False; best = -9
    for t in range(500):
        j = js[k % len(js)]; c = k // len(js); k += 1
        tgt = int(round(A * np.sin(2 * np.pi * c / P + j * phi))); d = int(np.sign(tgt - w.angles[0][j]))
        if d: w.act(0, j, d)
        else: w._run()
        p = w.pts(0)
        if p[:, 2].mean() < B.H - 0.06: fell = True; break
        best = max(best, p[:, 0].min())
        if p[:, 0].min() > gap + 0.01: return "crossed"
    return "fell" if fell else "stuck"

if __name__ == "__main__":
    with Pool(8) as pool:
        for gap in [float(g) for g in os.environ.get("GAPS", "0.2 0.3").split()]:
            for n in (5, 10):
                r = pool.map(run, [(n, gap, s) for s in range(24)])
                print(f"gap {gap:.2f} m  {'one worm ' if n == 5 else 'joined pair'}: crossed {r.count('crossed'):2d}  fell {r.count('fell'):2d}  stuck {r.count('stuck'):2d}  (of 24 random waves)", flush=True)
