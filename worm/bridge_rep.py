"""Director #5 step 1: replication. 24 pre-screened controllers x 4 fresh starts (dy +-0.03, heading +-5 deg) x deck conditions:
2 stuck+stiff, 2 limp (not stuck, normal servos), 1 stuck+stiff, none."""
import os, numpy as np
from multiprocessing import Pool
os.environ.update(FLUSH="1", D="0.018", CRACK="0.001")
import mj_bridge as B, bridge_search as S, mujoco
STARTS = [(0.03, 5), (-0.03, -5), (0.03, -5), (-0.03, 5)]
def trial(a):
    seed, si, cond = a; Am, P, phi, js, gh, gy, mb = S.cand(seed); dy, hd = STARTS[si]; z = B.H - 0.008
    two = [(5, -0.095, -0.085, z), (5, -0.095, 0.085, z)]
    three = [(5, -0.095, y_, z) for y_ in (-0.17, 0.0, 0.17)]; four = [(5, -0.095, y_, z) for y_ in (-0.255, -0.085, 0.085, 0.255)]
    As = {"3stuck": three, "4stuck": four, "2stuck": two, "2limp": two, "2stiff_nogrip": two, "2grip_soft": two,
          "1stuck": [(5, -0.095, 0, z)], "none": []}[cond]
    w = B.World(As + [(5, -0.75, dy)], gap=0.3, sticky=True); b = len(As)
    for a_ in range(len(As)):
        if cond in ("2stuck", "1stuck", "2stiff_nogrip", "3stuck", "4stuck"):
            for q in range(4): w.m.actuator_gainprm[6 * a_ + q, 0] = 10; w.m.actuator_biasprm[6 * a_ + q, 1] = -10
        if cond in ("2stuck", "1stuck", "2grip_soft", "3stuck", "4stuck"): w.stick[a_][:] = 1
    qa = w.m.jnt_qposadr[w.m.body_jntadr[w.m.body(f"w{b}s0").id]]; th = np.radians(hd)
    w.d.qpos[qa + 3:qa + 7] = [np.cos(th / 2), 0, 0, np.sin(th / 2)]; mujoco.mj_forward(w.m, w.d); w._run()
    for t in range(900):
        p = w.pts(b); ax = p[-1] - p[0]; bias = int(np.clip(round(gh * np.arctan2(ax[1], ax[0]) + gy * p[:, 1].mean()), -mb, mb))
        j = js[t % len(js)]; c_ = t // len(js); base = round(Am * np.sin(2 * np.pi * c_ / P + j * phi))
        tgt = int(np.clip(base + (bias if j % 2 else 0), -2, 2)); d = int(np.sign(tgt - w.angles[b][j])); w.act(b, j, d) if d else w._run()
        p = w.pts(b)
        if p[:, 2].mean() < B.H - 0.06: return 0
        if p[:, 0].min() > 0.41: return 1
    return 0
if __name__ == "__main__":
    with Pool(8) as p:
        sc = p.map(S.fwd, range(int(os.environ.get("POOL0", 0)), int(os.environ.get("POOL0", 0)) + 600)); good = [s for s, dx, dy in sorted(sc, key=lambda x: -x[1]) if dx > 0.15 and dy < 0.1][:24]
        for cond in os.environ.get("CONDS", "2stuck none 1stuck 2limp").split():
            r = p.map(trial, [(s, si, cond) for s in good for si in range(4)])
            print(f"{cond:7s}: crossed {sum(r)}/{len(r)} = {100 * sum(r) / len(r):.0f}%   controllers with >=1 crossing: {sum(1 for i in range(len(good)) if sum(r[4 * i:4 * i + 4]))}/{len(good)}", flush=True)
