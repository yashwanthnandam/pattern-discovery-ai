"""Record a 3-worm bridge crossing (2 deck worms + crosser) and the no-bridge control, for the visual page. Saves JSON trajectories."""
import os, json, numpy as np
from multiprocessing import Pool
os.environ.update(FLUSH="1", D="0.018", CRACK="0.001")
import mj_bridge as B, bridge_search as S, bridge_wide as W
def rec(seed, nA, k=0):
    c = S.cand(seed); Am, P, phi, js, gh, gy, mb = c; z = B.H - 0.008; dy = [0.0, 0.02, -0.02][k]
    As = {0: [], 2: [(5, -0.095, -0.085, z), (5, -0.095, 0.085, z)], 3: [(5, -0.095, y_, z) for y_ in (-0.17, 0.0, 0.17)]}[nA]
    w = B.World(As + [(5, -0.75, dy)], gap=0.3, sticky=True); b = len(As)
    for a in range(nA):
        for q in range(4): w.m.actuator_gainprm[6 * a + q, 0] = 10; w.m.actuator_biasprm[6 * a + q, 1] = -10
        w.stick[a][:] = 1
    w._run(); frames = []; res = "stuck"
    for t in range(900):
        p = w.pts(b); ax = p[-1] - p[0]; bias = int(np.clip(round(gh * np.arctan2(ax[1], ax[0]) + gy * p[:, 1].mean()), -mb, mb))
        j = js[t % len(js)]; c_ = t // len(js); base = round(Am * np.sin(2 * np.pi * c_ / P + j * phi))
        tgt = int(np.clip(base + (bias if j % 2 else 0), -2, 2)); d = int(np.sign(tgt - w.angles[b][j])); w.act(b, j, d) if d else w._run()
        if t % 3 == 0: frames.append([np.round(w.pts(k_), 3).tolist() for k_ in range(b + 1)])
        p = w.pts(b)
        if p[:, 2].mean() < B.H - 0.06:
            for _ in range(6): w._run(); frames.append([np.round(w.pts(k_), 3).tolist() for k_ in range(b + 1)])
            res = "fell"; break
        if p[:, 0].min() > 0.41: res = "crossed"; break
    return res, frames
def check(a):
    s, k = a; return s, k, W.trial(S.cand(s), k, 2)[0]
if __name__ == "__main__":
    with Pool(8) as p:
        sc = p.map(S.fwd, range(400)); good = [s for s, dx, dy in sorted(sc, key=lambda x: -x[1]) if dx > 0.15 and dy < 0.1][:16]
        ok = [(s, k) for s, k, r in p.map(check, [(s, k) for s in good for k in (0, 1)]) if r]
    print("crossers:", ok)
    s, k = ok[0]; r2, f2 = rec(s, 2, k); r0, f0 = rec(s, 0, k)
    json.dump({"gap": 0.3, "H": B.H, "slot": 0.1, "bridge": {"result": r2, "frames": f2}, "alone": {"result": r0, "frames": f0}},
              open("viz/bridge_traj.json", "w"))
    print("saved", s, k, r2, len(f2), "frames;", r0, len(f0), "frames")
