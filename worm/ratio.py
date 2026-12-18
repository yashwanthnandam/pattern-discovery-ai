"""Hardware requirement: how much sideways-vs-forward friction difference does the learned gait need? (MuJoCo, 4 worms each)"""
import numpy as np
from multiprocessing import Pool
from mjworm import MjWorm
import gait as Gt
def go(args):
    ratio, seed = args
    rng = np.random.default_rng(seed)
    pol, _, _ = Gt.learn_and_plan(MjWorm(seed=seed, ratio=ratio), 1500, rng)
    w = MjWorm(seed=seed, ratio=ratio); o = w.observe(); s0 = w.pts.mean(0)
    for _ in range(200): o = w.act(*pol(o))
    return ratio, float(np.linalg.norm(w.pts.mean(0) - s0) / 0.1)
if __name__ == "__main__":
    jobs = [(r, s) for r in (1.5, 3, 5, 10) for s in range(4)]
    with Pool(8) as p: out = p.map(go, jobs)
    for r in (1.5, 3, 5, 10):
        v = [d for rr, d in out if rr == r]; print(f"sideways/forward friction ratio {r:>4}: learned gait {np.mean(v):.2f} body lengths / 200 moves  {np.round(v,1).tolist()}")
