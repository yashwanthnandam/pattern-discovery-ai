"""Goals 2/2b (PROTOCOL): a spoon on the platform in front of the worms. Spoon = handle (thin box, 0.30 m) + bowl
(flat box 8x6 cm, 60% of the mass) at one end, so weight is uneven. Mass SPM (kg), friction SPF. Built on mj_log's world."""
import os, numpy as np, mujoco
import mj_bridge as B, mj_log as M

def make(worms, spm=None, spf=None, x=-1.38, y=0.0, yaw=90.0, sticky=False):
    spm = float(os.environ.get("SPM", 0.2)) if spm is None else spm; spf = float(os.environ.get("SPF", 0.3)) if spf is None else spf
    x_ = B.world_xml(worms, gap=5.0, sticky=sticky)
    sp = (f'<body name="spoon" pos="{x} {y} {B.H + 0.004}" euler="0 0 {yaw}"><freejoint/>'
          f'<geom name="handle" type="box" size="0.15 0.008 {float(os.environ.get('SPT', 0.004))}" mass="{spm*0.4}" friction="{spf} 0.005 0.0001" contype="3" conaffinity="3" rgba="0.8 0.82 0.86 1"/>'
          f'<geom name="bowl" type="box" pos="0.19 0 0" size="0.04 0.03 {float(os.environ.get('SPT', 0.004))}" mass="{spm*0.6}" friction="{spf} 0.005 0.0001" contype="3" conaffinity="3" rgba="0.8 0.82 0.86 1"/></body>')
    x_ = x_.replace("</worldbody>", sp + "</worldbody>")
    w = B.World.__new__(B.World)
    w.m = mujoco.MjModel.from_xml_string(x_); w.d = mujoco.MjData(w.m)
    w.ns = [q[0] for q in worms]; w.gap = 5.0; w.sticky = sticky; w.ratio, w.drag = 10.0, 0.3
    w.seg = [[w.m.body(f"w{k}s{i}").id for i in range(n)] for k, n in enumerate(w.ns)]; w.allseg = [b for s in w.seg for b in s]
    w.angles = [np.zeros(n - 1, int) for n in w.ns]; w.stick = [np.zeros(2, int) for _ in w.ns]
    w.steps = int(0.4 / w.m.opt.timestep); w._run()
    return w

def spoon(w): return w.d.body("spoon").xpos.copy()
