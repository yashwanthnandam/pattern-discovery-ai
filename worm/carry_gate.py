"""Goal 3 gate: carry a rod on their backs. A 1 m square beam (3 x 2 cm section; a round rod just rolls off) is laid crosswise (along y) on the worms' backs
(placement disclosed). 1 worm under its centre (lane 0) vs 2 worms under its ends (lanes +/-LANE). Pre-screened straight crawl
waves, ROUNDS rounds. Carried = rod centre still >= 1.5 cm above the platform top and moved >= 20 cm in +x."""
import os, numpy as np, mujoco
from multiprocessing import Pool
os.environ["FLUSH"] = "0"
import bridge_search as BS, mj_bridge as B
X0 = -2.0
def make(lanes, rodm, rodf):
    x = B.world_xml([(5, X0, y) for y in lanes], gap=5.0, sticky=False)
    x = x.replace("</worldbody>", f'<body name="rod" pos="{X0 + 0.25} 0 {B.H + 0.06}" ><freejoint/><geom type="box" size="0.015 0.5 0.01" mass="{rodm}" friction="{rodf} 0.005 0.0001" contype="3" conaffinity="3" rgba="0.6 0.4 0.2 1"/></body></worldbody>')
    w = B.World.__new__(B.World); w.m = mujoco.MjModel.from_xml_string(x); w.d = mujoco.MjData(w.m)
    w.ns = [5] * len(lanes); w.gap = 5.0; w.sticky = False; w.ratio, w.drag = 10.0, 0.3
    w.seg = [[w.m.body(f"w{k}s{i}").id for i in range(5)] for k in range(len(lanes))]; w.allseg = [b for s in w.seg for b in s]
    w.angles = [np.zeros(4, int) for _ in lanes]; w.stick = [np.zeros(2, int) for _ in lanes]; w.steps = int(0.4 / w.m.opt.timestep); w._run(); return w
def rod(w): return w.d.body("rod").xpos.copy()
def run(a):
    seed, lanes, rodm, rodf = a; Am, P, phi, js, gh, gy, mb = BS.cand(seed); w = make(lanes, rodm, rodf); r0 = rod(w)
    for t in range(int(os.environ.get("ROUNDS", 200))):
        for k in range(len(lanes)):
            j = js[t % len(js)]; c_ = t // len(js); tgt = int(np.clip(round(Am * np.sin(2 * np.pi * c_ / P + j * phi)), -2, 2))
            d = int(np.sign(tgt - w.angles[k][j])); w.act(k, j, d) if d else w._run()
    r = rod(w); up = r[2] - B.H; return bool(up >= 0.015 and r[0] - r0[0] >= 0.2), round((r[0] - r0[0]) * 100, 1), round(up * 100, 1)
if __name__ == "__main__":
    L = float(os.environ.get("LANE", 0.3))
    with Pool(8) as p:
        sc = p.map(BS.fwd, range(120)); good = [s for s, dx, dy in sorted(sc, key=lambda x: -x[1]) if dx > 0.15 and dy < 0.1][:8]
        for rodm, rodf in [(0.05, 0.3), (0.1, 0.5)]:
            for lanes in ([0.0], [-L, L]):
                r = p.map(run, [(s, lanes, rodm, rodf) for s in good])
                print(f"rod {rodm*1000:.0f} g friction {rodf}, {len(lanes)} worm(s): carried {sum(x[0] for x in r)}/8  (moved cm, height cm) {[x[1:] for x in r]}", flush=True)
