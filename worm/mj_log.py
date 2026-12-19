"""Challenge 1 (CHALLENGES.md): heavy log to a target. Flat wheeled 3D worms (mj_bridge bodies) on open floor, a free log
(box) in front of them. Gate: one worm cannot move the log meaningfully; several pushing together can.
Units: metres. Log: 0.9 m long (LOGW half-width 0.45) across the worms' path, mass and floor friction set by env LOGM, LOGF."""
import os, numpy as np, mujoco
import mj_bridge as B

def make(worms, logm=None, logf=None, log_x=0.12):
    logm = float(os.environ.get("LOGM", 1.0)) if logm is None else logm; logf = float(os.environ.get("LOGF", 0.5)) if logf is None else logf
    x = B.world_xml(worms, gap=5.0, sticky=False)              # gap 5 m: effectively one long left platform
    log = f'<body name="log" pos="{log_x} 0 {B.H + 0.03}"><freejoint/><geom name="logg" type="box" size="0.04 {float(os.environ.get('LOGW', 0.45))} 0.03" mass="{logm}" friction="{logf} 0.005 0.0001" contype="3" conaffinity="3" rgba="0.5 0.35 0.2 1"/></body>'
    x = x.replace("</worldbody>", log + "</worldbody>")
    w = B.World.__new__(B.World)
    w.m = mujoco.MjModel.from_xml_string(x); w.m.opt.noslip_iterations = int(os.environ.get('NOSLIP', 10)); w.d = mujoco.MjData(w.m)
    w.ns = [q[0] for q in worms]; w.gap = 5.0; w.sticky = False; w.ratio, w.drag = 10.0, 0.3
    w.seg = [[w.m.body(f"w{k}s{i}").id for i in range(n)] for k, n in enumerate(w.ns)]; w.allseg = [b for s in w.seg for b in s]
    w.angles = [np.zeros(n - 1, int) for n in w.ns]; w.stick = [np.zeros(2, int) for _ in w.ns]
    w.steps = int(0.4 / w.m.opt.timestep); w._run()
    return w

def log_x(w): return float(w.d.body("log").xpos[0])
