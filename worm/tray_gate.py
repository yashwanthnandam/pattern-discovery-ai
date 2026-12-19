"""3-worm shape task gate: a round tray (radius 0.12 m, TRM kg) on the platform; three worms placed like clock hands at 120 deg,
each pointing at the centre with its sticky last segment on the rim (placement disclosed). Scripted move per active worm: grip foot 2,
rear (j2 -> -2). Score: lift of the three rim points under the feet, and tray tilt. Level lift: all three >= 2 cm, tilt < 10 deg.
Gate: k = 1, 2, 3 active worms (all three present)."""
import os, numpy as np, mujoco
os.environ["FLUSH"] = "0"; os.environ.setdefault("ADH", "10")
import mj_bridge as B, lift_learn as LL
X = -1.2; RG = float(os.environ.get("TRG", 0.12)); NW = int(os.environ.get("TRN", 3)); PH = [360.0 * i / NW for i in range(NW)]
def make(trm=None, phis=PH, r_tray=float(os.environ.get("TRR", 0.18))):
    trm = float(os.environ.get("TRM", 0.08)) if trm is None else trm
    worms = []
    for ph in phis:
        a = np.radians(ph); worms.append((5, X + (RG + 0.45) * np.cos(a), (RG + 0.45) * np.sin(a), B.H + 0.035, ph + 180.0))
    x = B.world_xml(worms, gap=5.0, sticky=True)
    x = x.replace("</worldbody>", f'<body name="tray" pos="{X} 0 {B.H + 0.004}"><freejoint/><geom name="trayg" type="cylinder" size="{r_tray} 0.004" mass="{trm}" friction="0.5 0.005 0.0001" contype="3" conaffinity="3" rgba="0.75 0.85 1 1"/></body></worldbody>')
    w = B.World.__new__(B.World); w.m = mujoco.MjModel.from_xml_string(x); w.d = mujoco.MjData(w.m)
    w.ns = [5] * len(phis); w.gap = 5.0; w.sticky = True; w.ratio, w.drag = 10.0, 0.3
    w.seg = [[w.m.body(f"w{k}s{i}").id for i in range(5)] for k in range(len(phis))]; w.allseg = [b for s in w.seg for b in s]
    w.angles = [np.zeros(4, int) for _ in phis]; w.stick = [np.zeros(2, int) for _ in phis]; w.steps = int(0.4 / w.m.opt.timestep)
    for _ in range(4): w._run()
    w.phis = phis; w.z0 = rim(w); return w
def rim(w):
    i = w.m.body("tray").id; R = w.d.xmat[i].reshape(3, 3); c = w.d.xpos[i]
    return np.array([(c + R @ np.array([RG * np.cos(np.radians(ph)), RG * np.sin(np.radians(ph)), 0]))[2] for ph in w.phis])
def tilt(w): R = w.d.xmat[w.m.body("tray").id].reshape(3, 3); return float(np.degrees(np.arccos(np.clip(R[2, 2], -1, 1))))
def score(w): lift = (rim(w) - w.z0) * 100; return lift, tilt(w)
def ok(lift, t): return bool(lift.min() >= 2 and t < 10)
def scripted(active, trm=None):
    w = make(trm)
    for k in active: w.stick[k][1] = 1
    w._run()
    for st in range(2):
        for k in active: w.angles[k][2] = -st - 1
        w._run(); w._run()
    for _ in range(2): w._run()
    return score(w)
if __name__ == "__main__":
    for trm in [float(v) for v in os.environ.get("TRMS", "0.05,0.08,0.12").split(",")]:
        for active in ([0], [0, 1], [0, 1, 2]):
            lift, t = scripted(active, trm); print(f"tray {trm*1000:.0f} g, {len(active)} worm(s) lifting: rim lifts {np.round(lift, 1)} cm, tilt {t:.1f} deg, level lift {ok(lift, t)}", flush=True)
