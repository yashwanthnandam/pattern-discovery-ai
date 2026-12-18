"""Step 2: scripted inchworm B (pitch joints + its own sticky feet; no sideways wriggle) over a stuck bridge worm A, vs without A.
Gait: tail stuck -> straighten (head goes forward) -> head stuck, tail free -> arch (tail pulled forward) -> repeat. 8 start offsets."""
import os, numpy as np
from multiprocessing import Pool
import mj_bridge as B
ARCH = int(os.environ.get("ARCH", 2))
def run(args):
    with_A, k = args; dy = [-0.03, -0.015, 0, 0.015, 0.03, 0, -0.02, 0.02][k]; dx = 0.01 * k
    worms = ([(5, -0.1, 0)] if with_A else []) + [(5, -0.72 + dx, dy)]
    w = B.World(worms, gap=0.3, sticky=True); b = len(worms) - 1
    if with_A: w.stick[0][:] = 1
    w.stick[b][:] = [1, 0]; w._run(); best = -9
    for cyc in range(int(os.environ.get("CYC", 70))):
        w.stick[b][:] = [0, 1]; w._run()
        for jj, a in zip((1, 3), (2, -2)):
            while w.angles[b][jj] != a: w.act(b, jj, int(np.sign(a - w.angles[b][jj])))
        w.stick[b][:] = [1, 1]; w._run(); w.stick[b][:] = [1, 0]; w._run()
        for jj in (1, 3):
            while w.angles[b][jj] != 0: w.act(b, jj, -int(np.sign(w.angles[b][jj])))
        w.stick[b][:] = [1, 1]; w._run()
        p = w.pts(b); best = max(best, p[:, 0].max())
        if p[:, 2].mean() < B.H - 0.06: return "fell", round(best, 2)
        if p[:, 0].min() > 0.31: return "CROSSED", cyc
    return "stuck", round(best, 2)
if __name__ == "__main__":
    with Pool(8) as pool:
        for with_A in (False, True):
            r = pool.map(run, [(with_A, k) for k in range(8)])
            print(("with bridge A " if with_A else "B alone       "), "crossed", [x[0] for x in r].count("CROSSED"), "/8 ", r, flush=True)
