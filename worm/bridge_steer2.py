import os, numpy as np
from multiprocessing import Pool
os.environ["FLUSH"] = "1"
import mj_bridge as B, bridge_flush as F
def run(args):
    with_A, k, gh, gy = args; dy = [-0.03, -0.015, 0, 0.015, 0.03, 0.0, -0.02, 0.02][k]
    worms = ([F.A_SPEC] if with_A else []) + [(5, -0.75 + 0.01 * k, dy)]; w = B.World(worms, gap=0.3, sticky=True); b = len(worms) - 1
    if with_A:
        for a_ in range(4): w.m.actuator_gainprm[a_, 0] = 10; w.m.actuator_biasprm[a_, 1] = -10
        w.stick[0][:] = 1; w._run()
    best = -9
    for t in range(1000):
        p = w.pts(b); ax = p[-1] - p[0]; err = gh * np.arctan2(ax[1], ax[0]) + gy * p[:, 1].mean()
        bias = int(np.clip(round(err), -1, 1))
        j = (1, 3)[t % 2]; c = t // 2; tgt = int(np.clip(round(2 * np.sin(2 * np.pi * c / 6 + j * -2.58)) + bias, -2, 2)); d = int(np.sign(tgt - w.angles[b][j]))
        w.act(b, j, d) if d else w._run()
        p = w.pts(b); best = max(best, p[:, 0].max())
        if p[:, 2].mean() < B.H - 0.06: return "fell"
        if p[:, 0].min() > 0.41: return "CROSSED"
    return "stuck"
if __name__ == "__main__":
    combos = [(gh, gy) for gh in (3, -3) for gy in (10, -10, 0)]
    with Pool(8) as pool:
        for gh, gy in combos:
            o = pool.map(run, [(True, k, gh, gy) for k in range(8)])
            print(f"heading gain {gh:+d} offset gain {gy:+d}: with bridge crossed {o.count('CROSSED')}/8 fell {o.count('fell')}", flush=True)
