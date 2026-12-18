"""Steering gate: B crawls with the forward wave plus a yaw bias from its heading and sideways offset (feedback). With A vs without."""
import os, numpy as np
from multiprocessing import Pool
os.environ["FLUSH"] = "1"
import mj_bridge as B, bridge_flush as F
def run(args):
    with_A, k, sgn = args; dy = [-0.03, -0.015, 0, 0.015, 0.03, 0.0, -0.02, 0.02][k]
    worms = ([F.A_SPEC] if with_A else []) + [(5, -0.75 + 0.01 * k, dy)]; w = B.World(worms, gap=0.3, sticky=True); b = len(worms) - 1
    if with_A:
        kpA = float(os.environ.get("KPA", 1.5))
        for a_ in range(4): w.m.actuator_gainprm[a_, 0] = kpA; w.m.actuator_biasprm[a_, 1] = -kpA     # bridge worm's own servo stiffness
        w.stick[0][:] = 1; w._run()
    sag = 0
    Am, P, phi, js = 2, 6, -2.58, (1, 3); best = -9
    for t in range(1000):
        p = w.pts(b); ax = p[-1] - p[0]; head = np.arctan2(ax[1], ax[0]); err = head + 3.0 * p[:, 1].mean()
        bias = int(np.clip(round(sgn * 3 * err), -1, 1))
        j = js[t % len(js)]; c = t // len(js); tgt = int(np.clip(round(Am * np.sin(2 * np.pi * c / P + j * phi)) + bias, -2, 2)); d = int(np.sign(tgt - w.angles[b][j]))
        w.act(b, j, d) if d else w._run()
        p = w.pts(b); best = max(best, p[:, 0].max())
        if with_A: sag = max(sag, B.H - w.pts(0)[:, 2].min())
        if p[:, 2].mean() < B.H - 0.06: return "fell", round(best, 2), round(sag, 3)
        if p[:, 0].min() > 0.41: return "CROSSED", t, round(sag, 3)
    return "stuck", round(best, 2), round(sag, 3)
if __name__ == "__main__":
    with Pool(8) as pool:
        for sgn in (-1,):
            for with_A in (True,):
                r = pool.map(run, [(with_A, k, sgn) for k in range(8)]); o = [x[0] for x in r]
                print(f"steer sign {sgn:+d}", ("with bridge A" if with_A else "B alone      "), "crossed", o.count("CROSSED"), "/8  fell", o.count("fell"), r if with_A else "", flush=True)
