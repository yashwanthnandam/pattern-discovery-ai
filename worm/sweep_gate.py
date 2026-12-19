"""Goal 4 gate (scripted, no learning): a long broom bar (60 cm, along y) lies on the platform ahead of the worms. Worms crawl +x with
pre-screened steered crawl waves (bridge_search.fwd controller, steering to their own lane). 1 worm behind one end vs 2 worms behind both
ends. Swept = bar centre moved >= 15 cm in +x with yaw < 15 deg. A real broom: pushing one end should swing the bar round."""
import os, numpy as np, mujoco
from multiprocessing import Pool
os.environ["FLUSH"] = "0"
import bridge_search as BS, mj_bridge as B
X0 = -2.0; BARL = float(os.environ.get("BARL", 0.30)); LANE = float(os.environ.get("LANE", 0.22)); GAPX = float(os.environ.get("GAPX", 0.55))
def make(lanes, barm, barf):
    x = B.world_xml([(5, X0, y) for y in lanes], gap=5.0, sticky=False)
    x = x.replace("</worldbody>", f'<body name="bar" pos="{X0 + GAPX} 0 {B.H + 0.011}"><freejoint/><geom type="box" size="0.012 {BARL} 0.01" mass="{barm}" friction="{barf} 0.005 0.0001" contype="3" conaffinity="3"/></body></worldbody>')
    w = B.World.__new__(B.World); w.m = mujoco.MjModel.from_xml_string(x); w.d = mujoco.MjData(w.m)
    w.ns = [5] * len(lanes); w.gap = 5.0; w.sticky = False; w.ratio, w.drag = 10.0, 0.3
    w.seg = [[w.m.body(f"w{k}s{i}").id for i in range(5)] for k in range(len(lanes))]; w.allseg = [b for s in w.seg for b in s]
    w.angles = [np.zeros(4, int) for _ in lanes]; w.stick = [np.zeros(2, int) for _ in lanes]; w.steps = int(0.4 / w.m.opt.timestep); w._run(); return w
def bar(w):
    i = w.m.body("bar").id; R = w.d.xmat[i].reshape(3, 3); return w.d.xpos[i].copy(), float(np.degrees(np.arctan2(R[0, 1], R[1, 1])))
def run(a):
    seed, lanes, barm, barf = a; c = BS.cand(seed); w = make(lanes, barm, barf); b0, y0 = bar(w)
    for t in range(int(os.environ.get("ROUNDS", 200))):
        for k, ln in enumerate(lanes):
            p = w.pts(k); ax = p[-1] - p[0]; bias = int(np.clip(round(c[4] * np.arctan2(ax[1], ax[0]) + c[5] * (p[:, 1].mean() - ln)), -c[6], c[6]))
            j = c[3][t % len(c[3])]; c_ = t // len(c[3]); base = round(c[0] * np.sin(2 * np.pi * c_ / c[1] + j * c[2]))
            tgt = int(np.clip(base + (bias if j % 2 else 0), -2, 2)); d = int(np.sign(tgt - w.angles[k][j])); w.act(k, j, d) if d else w._run()
    b1, y1 = bar(w); dx = b1[0] - b0[0]; yaw = abs(((y1 - y0) + 180) % 360 - 180)
    return bool(dx >= 0.15 and yaw < 15), round(dx * 100, 1), round(yaw, 1)
if __name__ == "__main__":
    with Pool(8) as p:
        sc = p.map(BS.fwd, range(120)); good = [s for s, dx, dy in sorted(sc, key=lambda x: -x[1]) if dx > 0.15 and dy < 0.1][:8]; print("waves", good, flush=True)
        for barm, barf in [(0.05, 0.3), (0.1, 0.5)]:
            for lanes in ([LANE], [-LANE, LANE]):
                r = p.map(run, [(s, lanes, barm, barf) for s in good])
                print(f"bar {barm*1000:.0f} g mu {barf}: {len(lanes)} worm(s): swept {sum(x[0] for x in r)}/{len(r)}; dx cm {[x[1] for x in r]}; yaw {[x[2] for x in r]}", flush=True)
