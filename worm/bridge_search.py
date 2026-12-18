"""Does ANY simple feedback controller get B across the flush bridge? Random search over crawl wave (amplitude, period, phase, joints)
and steering gains (heading, offset, sign, max bias). 64 candidates, each tried from 2 starts; report best and how many cross."""
import os, numpy as np
from multiprocessing import Pool
os.environ["FLUSH"] = "1"
import mj_bridge as B, bridge_flush as F
def trial(c, k, with_A=True):
    Am, P, phi, js, gh, gy, mb = c; dy = [0.0, 0.02, -0.02][k]
    worms = ([F.A_SPEC] if with_A else []) + [(5, -0.75, dy)]; w = B.World(worms, gap=0.3, sticky=True); b = len(worms) - 1
    if with_A:
        for a_ in range(4): w.m.actuator_gainprm[a_, 0] = 10; w.m.actuator_biasprm[a_, 1] = -10
        w.stick[0][:] = 1; w._run()
    for t in range(900):
        p = w.pts(b); ax = p[-1] - p[0]; bias = int(np.clip(round(gh * np.arctan2(ax[1], ax[0]) + gy * p[:, 1].mean()), -mb, mb))
        j = js[t % len(js)]; c_ = t // len(js); base = round(Am * np.sin(2 * np.pi * c_ / P + j * phi))
        tgt = int(np.clip(base + (bias if j % 2 else 0), -2, 2)); d = int(np.sign(tgt - w.angles[b][j]))
        w.act(b, j, d) if d else w._run()
        p = w.pts(b)
        if p[:, 2].mean() < B.H - 0.06: return 0, round(p[:, 0].max(), 2)
        if p[:, 0].min() > 0.41: return 1, t
    return 0, round(p[:, 0].max(), 2)
def cand(seed):
    r = np.random.default_rng(seed)
    return (int(r.integers(1, 3)), int(r.integers(3, 13)), float(r.uniform(-np.pi, np.pi)), [(1, 3), (0, 1, 2, 3)][r.integers(2)],
            float(r.uniform(-6, 6)), float(r.uniform(-20, 20)), int(r.integers(1, 3)))
def run(seed):
    c = cand(seed); return seed, [trial(c, k) for k in (0, 1)]
if __name__ == "__main__":
    with Pool(8) as p: out = p.map(run, range(int(os.environ.get("NC", 64))))
    wins = [(s, r) for s, r in out if sum(x[0] for x in r) > 0]
    print("candidates crossing from >=1 of 2 starts:", len(wins), "/", len(out), " both:", sum(1 for s, r in out if sum(x[0] for x in r) == 2))
    print("examples:", wins[:6])

def fwd(seed):
    """pre-screen on the open platform: does the candidate crawl forward (+x) and stay roughly straight?"""
    c = cand(seed); w = B.World([(5, -2.0, 0)], gap=0.3, sticky=True); p0 = w.pts(0)
    for t in range(200):
        p = w.pts(0); ax = p[-1] - p[0]; bias = int(np.clip(round(c[4] * np.arctan2(ax[1], ax[0]) + c[5] * p[:, 1].mean()), -c[6], c[6]))
        j = c[3][t % len(c[3])]; c_ = t // len(c[3]); base = round(c[0] * np.sin(2 * np.pi * c_ / c[1] + j * c[2]))
        tgt = int(np.clip(base + (bias if j % 2 else 0), -2, 2)); d = int(np.sign(tgt - w.angles[0][j])); w.act(0, j, d) if d else w._run()
    p = w.pts(0); return seed, float(p[:, 0].mean() - p0[:, 0].mean()), float(abs(p[:, 1].mean()))
