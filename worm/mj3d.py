"""3D worm in MuJoCo with gravity: 5 capsule segments, free base, 4 servo joints alternating pitch (up-down) and yaw (sideways),
floor contact with friction. Discrete joint commands like the 2D worm (angle steps of 25 deg, +-2). Observes marker positions in 3D."""
import numpy as np, mujoco

def xml(n=5, L=0.1):
    body = ""; close = ""
    for i in range(n):
        joint = "" if i == 0 else (f'<joint name="j{i-1}" type="hinge" axis="{"0 1 0" if i % 2 else "0 0 1"}" range="-60 60" damping="0.05"/>')
        import os
        geom = (f'<geom type="box" pos="{L/2} 0 0" size="{L/2 - 0.004} 0.08 0.008" mass="0.05"/>' if os.environ.get("BODY") == "flat"
                else f'<geom type="capsule" fromto="0 0 0 {L} 0 0" size="0.018" mass="0.05"/>')
        body += f'<body name="s{i}" pos="{0 if i == 0 else L} 0 0">{joint}{geom}'
        body += f'<site name="m{i}" pos="0 0 0"/>' + (f'<site name="m{n}" pos="{L} 0 0"/>' if i == n - 1 else "")
        close += "</body>"
    import os; kp = os.environ.get("KP", "1.5")
    acts = "".join(f'<position joint="j{k}" kp="{kp}" ctrlrange="-1.1 1.1"/>' for k in range(n - 1))
    return f"""<mujoco><option timestep="0.002" gravity="0 0 -9.81" integrator="implicitfast"/>
<worldbody><light pos="0 0 2"/><geom name="floor" type="plane" size="5 5 .1" friction="0.6 0.005 0.0001"/>
<body name="root" pos="0 0 0.02"><freejoint/>{body.replace('<body name="s0" pos="0 0 0">','',1)}{close[:-7]}</body></worldbody>
<actuator>{acts}</actuator></mujoco>"""

class Worm3D:
    def __init__(self, n=5, seed=0, settle=0.4, wheels=False, ratio=10.0, drag=0.3, step=0.0):
        x = xml(n)
        if step:                       # a low step (box) just beyond each end of the worm, across its path
            box = f'<geom type="box" size="0.05 1 {step/2}" pos="{{}} 0 {step/2}" friction="0.002 0.0001 0.00001"/>'
            x = x.replace('<body name="root"', box.format(-0.08) + box.format(0.58) + '<body name="root"', 1)
        if wheels:                     # MuJoCo takes the MAX friction of the two geoms: lower both floor and body
            x = x.replace('friction="0.6 0.005 0.0001"', 'friction="0.002 0.0001 0.00001"')
            x = x.replace('<geom type="capsule"', '<geom type="capsule" friction="0.002 0.0001 0.00001"').replace('<geom type="box" pos', '<geom type="box" friction="0.002 0.0001 0.00001" pos')
        self.m = mujoco.MjModel.from_xml_string(x); self.d = mujoco.MjData(self.m); self.n = n
        self.wheels, self.ratio, self.drag = wheels, ratio, drag
        self.seg = [self.m.body(f"s{i}").id if i else self.m.body("root").id for i in range(n)]
        self.angles = np.zeros(n - 1, int); self.steps = int(settle / self.m.opt.timestep); self.rng = np.random.default_rng(seed)
        import os
        if os.environ.get("RANDSTART") == "1":       # random heading and starting posture (seeded)
            r = np.random.default_rng(seed + 12345); yaw = r.uniform(0, 2 * np.pi)
            pos_ = r.integers(-2, 3, n - 1)
            if os.environ.get("RS_PART", "both") in ("both", "yaw"): self.d.qpos[3:7] = [np.cos(yaw / 2), 0, 0, np.sin(yaw / 2)]
            if os.environ.get("RS_PART", "both") in ("both", "pose"): self.angles = pos_
        self._run()
    def _run(self):
        self.d.ctrl[:] = np.radians(25) * self.angles
        for _ in range(self.steps):
            if self.wheels: self._wheels()
            mujoco.mj_step(self.m, self.d)

    def _wheels(self):
        """passive wheels: a segment ON the floor rolls along its axis but resists sideways sliding; a lifted one feels nothing"""
        self.d.xfrc_applied[:] = 0
        touching = set()                                  # wheel grip wherever a segment actually touches something (floor or step)
        for i in range(self.d.ncon):
            c_ = self.d.contact[i]
            for g in (c_.geom1, c_.geom2): touching.add(int(self.m.geom_bodyid[g]))
        for b in self.seg:
            R = self.d.xmat[b].reshape(3, 3); t = R[:, 0]
            if b not in touching: continue
            v = np.zeros(6); mujoco.mj_objectVelocity(self.m, self.d, mujoco.mjtObj.mjOBJ_BODY, b, v, 0)
            vh = v[3:].copy(); vh[2] = 0; th = t.copy(); th[2] = 0; th /= np.linalg.norm(th) + 1e-9
            vt = (vh @ th) * th; vn = vh - vt
            self.d.xfrc_applied[b, :3] = -self.drag * (vt + self.ratio * vn)
    def act(self, j, sign):
        self.angles[j] = np.clip(self.angles[j] + sign, -2, 2); self._run()
    @property
    def pts(self):
        return np.array([self.d.site(f"m{i}").xpos.copy() for i in range(self.n + 1)])

if __name__ == "__main__":
    import time
    w = Worm3D(); t = time.time(); print("start", w.pts.round(3)[[0, -1]])
    rng = np.random.default_rng(0); hmax = 0
    for k in range(300):
        w.act(rng.integers(4), rng.choice([-1, 1])); hmax = max(hmax, w.pts[-1, 2])
        if not np.isfinite(w.pts).all(): print("UNSTABLE at", k); break
    print("300 random moves in", round(time.time() - t, 1), "s; end", w.pts.round(3)[[0, -1]], "max head height", round(hmax, 3))
