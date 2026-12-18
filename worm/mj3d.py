"""3D worm in MuJoCo with gravity: 5 capsule segments, free base, 4 servo joints alternating pitch (up-down) and yaw (sideways),
floor contact with friction. Discrete joint commands like the 2D worm (angle steps of 25 deg, +-2). Observes marker positions in 3D."""
import numpy as np, mujoco

def xml(n=5, L=0.1):
    body = ""; close = ""
    for i in range(n):
        joint = "" if i == 0 else (f'<joint name="j{i-1}" type="hinge" axis="{"0 1 0" if i % 2 else "0 0 1"}" range="-60 60" damping="0.05"/>')
        body += f'<body name="s{i}" pos="{0 if i == 0 else L} 0 0">{joint}<geom type="capsule" fromto="0 0 0 {L} 0 0" size="0.018" mass="0.05"/>'
        body += f'<site name="m{i}" pos="0 0 0"/>' + (f'<site name="m{n}" pos="{L} 0 0"/>' if i == n - 1 else "")
        close += "</body>"
    acts = "".join(f'<position joint="j{k}" kp="1.5" ctrlrange="-1.1 1.1"/>' for k in range(n - 1))
    return f"""<mujoco><option timestep="0.002" gravity="0 0 -9.81" integrator="implicitfast"/>
<worldbody><light pos="0 0 2"/><geom name="floor" type="plane" size="5 5 .1" friction="0.6 0.005 0.0001"/>
<body name="root" pos="0 0 0.02"><freejoint/>{body.replace('<body name="s0" pos="0 0 0">','',1)}{close[:-7]}</body></worldbody>
<actuator>{acts}</actuator></mujoco>"""

class Worm3D:
    def __init__(self, n=5, seed=0, settle=0.4):
        self.m = mujoco.MjModel.from_xml_string(xml(n)); self.d = mujoco.MjData(self.m); self.n = n
        self.angles = np.zeros(n - 1, int); self.steps = int(settle / self.m.opt.timestep); self.rng = np.random.default_rng(seed)
        self._run()
    def _run(self):
        self.d.ctrl[:] = np.radians(25) * self.angles
        for _ in range(self.steps): mujoco.mj_step(self.m, self.d)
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
