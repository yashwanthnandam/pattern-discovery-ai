"""Flush-bridge gate: A lies in the slot (top level with the platforms), both feet stuck. B crawls with random waves. With A vs without."""
import os, numpy as np
from multiprocessing import Pool
os.environ["FLUSH"] = "1"
import mj_bridge as B
A_SPEC = (5, -0.095, 0, B.H - 0.008)
def run(args):
    with_A, seed = args; rng = np.random.default_rng(seed)
    Am, P, phi = int(rng.integers(1, 3)), int(rng.integers(3, 13)), float(rng.uniform(-np.pi, np.pi)); js = [(0, 1, 2, 3), (1, 3)][seed % 2]
    worms = ([A_SPEC] if with_A else []) + [(5, -0.75, 0)]; w = B.World(worms, gap=0.3, sticky=True); b = len(worms) - 1
    if with_A: w.stick[0][:] = 1; w._run()
    best = -9
    for t in range(800):
        j = js[t % len(js)]; c = t // len(js); tgt = int(round(Am * np.sin(2 * np.pi * c / P + j * phi))); d = int(np.sign(tgt - w.angles[b][j]))
        w.act(b, j, d) if d else w._run()
        p = w.pts(b); best = max(best, p[:, 0].max())
        if p[:, 2].mean() < B.H - 0.06: return "fell", round(best, 2)
        if p[:, 0].min() > 0.41: return "CROSSED", t
    return "stuck", round(best, 2)
if __name__ == "__main__":
    with Pool(8) as pool:
        for with_A in (False, True):
            r = pool.map(run, [(with_A, s) for s in range(24)]); o = [x[0] for x in r]
            print(("with bridge A" if with_A else "B alone      "), "crossed", o.count("CROSSED"), " fell", o.count("fell"), " stuck", o.count("stuck"), "of 24", flush=True)
