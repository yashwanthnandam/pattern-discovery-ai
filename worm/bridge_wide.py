"""Wide bridge: TWO worms lie side by side in the slot (32 cm wide), both stuck; B crawls across with pre-screened forward controllers.
Compare: one bridge worm (16 cm) and no bridge."""
import os, sys, numpy as np
from multiprocessing import Pool
os.environ["FLUSH"] = "1"
import mj_bridge as B, bridge_search as S
def trial(c, k, nA):
    Am, P, phi, js, gh, gy, mb = c; dy = [0.0, 0.02, -0.02][k]; z = B.H - 0.008
    As = {0: [], 1: [(5, -0.095, 0, z)], 2: [(5, -0.095, -0.085, z), (5, -0.095, 0.085, z)]}[nA]
    w = B.World(As + [(5, -0.75, dy)], gap=0.3, sticky=True); b = len(As)
    for a in range(nA):
        for q in range(4): w.m.actuator_gainprm[6 * a + q, 0] = 10; w.m.actuator_biasprm[6 * a + q, 1] = -10
        w.stick[a][:] = 1
    w._run()
    for t in range(900):
        p = w.pts(b); ax = p[-1] - p[0]; bias = int(np.clip(round(gh * np.arctan2(ax[1], ax[0]) + gy * p[:, 1].mean()), -mb, mb))
        j = js[t % len(js)]; c_ = t // len(js); base = round(Am * np.sin(2 * np.pi * c_ / P + j * phi))
        tgt = int(np.clip(base + (bias if j % 2 else 0), -2, 2)); d = int(np.sign(tgt - w.angles[b][j])); w.act(b, j, d) if d else w._run()
        p = w.pts(b)
        if p[:, 2].mean() < B.H - 0.06: return 0, round(p[:, 0].max(), 2)
        if p[:, 0].min() > 0.41: return 1, t
    return 0, round(p[:, 0].max(), 2)
def run(a):
    seed, nA = a; c = S.cand(seed); return seed, nA, [trial(c, k, nA) for k in (0, 1)]
if __name__ == "__main__":
    with Pool(8) as p:
        sc = p.map(S.fwd, range(400)); good = [s for s, dx, dy in sorted(sc, key=lambda x: -x[1]) if dx > 0.15 and dy < 0.1][:16]
        for nA in (2, 1, 0):
            out = p.map(run, [(s, nA) for s in good])
            print(f"{nA} bridge worm(s): controllers crossing from >=1 of 2 starts {sum(1 for s, n, r in out if sum(x[0] for x in r) > 0)}/{len(out)}, both {sum(1 for s, n, r in out if sum(x[0] for x in r) == 2)}; head x when failing {sorted([x[1] for s, n, r in out for x in r if x[0] == 0])[-5:]}", flush=True)
