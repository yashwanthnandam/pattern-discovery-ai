"""The worm in a real physics engine (MuJoCo): 4 capsule segments, 3 position-servo hinges, free body on a floor.
Inertia, contact and servo dynamics are simulated; 'scales' are modelled as anisotropic viscous ground drag
(sideways drag = RATIO x axial drag), applied per segment each physics step.
Same interface as worm.Worm: n, n_motors, act(motor, sign) -> observation, observe(), pts (true marker positions).
Hidden: motor->joint wiring and the marker colour order. Optional servo failure and camera noise (+ frame averaging)."""
import os
import numpy as np
import mujoco

STEP = np.deg2rad(25)
L, R = 0.1, 0.015
AVG = int(os.environ.get("AVG", 1))


def xml(n_seg, blocks=()):
    body = ""
    for i in range(n_seg):
        joint = (f'<joint name="j{i}" type="hinge" axis="0 0 1" range="-60 60" limited="true" damping="0.02"/>' if i else
                 '<joint name="rx" type="slide" axis="1 0 0"/><joint name="ry" type="slide" axis="0 1 0"/><joint name="rz" type="hinge" axis="0 0 1"/>')
        body += f'<body name="s{i}" pos="{L if i else 0} 0 0">{joint}' \
                f'<geom type="capsule" fromto="0 0 0 {L} 0 0" size="{R}" mass="0.05" rgba=".8 .5 .3 1"/>'
    body += "</body>" * n_seg
    acts = "".join(f'<position joint="j{i}" kp="2" kv="0.05" ctrlrange="-1.1 1.1" ctrllimited="true"/>' for i in range(1, n_seg))
    blk = "".join(f'<body name="b{k}" pos="{x} {y} 0.03"><joint type="slide" axis="1 0 0"/><joint type="slide" axis="0 1 0"/><joint type="hinge" axis="0 0 1"/><geom type="box" size="0.03 0.03 0.03" mass="{m}"/></body>'
                  for k, (x, y, m) in enumerate(blocks))
    return f"""<mujoco><option timestep="0.002" gravity="0 0 0" integrator="implicitfast"/>
    <worldbody>{body}{blk}</worldbody>
    <actuator>{acts}</actuator></mujoco>"""


class MjWorm:
    def __init__(self, n=5, seed=0, noise=0.002, ratio=10.0, fail=0.0, drag=0.3, settle=0.4):
        self.n, self.n_motors = n, n - 2
        self.rng = np.random.default_rng(seed)
        self.noise, self.ratio, self.fail, self.drag, self.settle = noise, ratio, fail, drag, settle
        self.motor_to_joint = self.rng.permutation(n - 2)
        self.colour_of_marker = self.rng.permutation(n)
        self.m = mujoco.MjModel.from_xml_string(xml(n - 1))
        self.d = mujoco.MjData(self.m)
        self.seg = [self.m.body(f"s{i}").id for i in range(n - 1)]
        self.angles = np.zeros(n - 2, int)
        mujoco.mj_forward(self.m, self.d)
        self.pts = self.markers()

    def markers(self):
        p = []
        for b in self.seg:
            p.append(self.d.xpos[b][:2].copy())
        last = self.seg[-1]
        p.append((self.d.xpos[last] + self.d.xmat[last].reshape(3, 3) @ np.array([L, 0, 0]))[:2])
        return np.array(p)

    def _drag(self):
        self.d.xfrc_applied[:] = 0
        for b in self.seg:
            t = self.d.xmat[b].reshape(3, 3)[:, 0]
            c = self.d.xpos[b] + t * L / 2
            v6 = np.zeros(6); mujoco.mj_objectVelocity(self.m, self.d, mujoco.mjtObj.mjOBJ_BODY, b, v6, 0)
            v = v6[3:].copy(); v[2] = 0                                 # linear velocity (at body origin) in world frame
            vt = (v @ t) * t; vn = v - vt
            f = -self.drag * (vt + self.ratio * vn)
            self.d.xfrc_applied[b, :3] = f
            # move the application point to the segment centre: add torque r x f
            self.d.xfrc_applied[b, 3:] = np.cross(c - self.d.xpos[b], f) * 0  # small; ignored for stability

    def act(self, motor, sign):
        j = self.motor_to_joint[motor]
        if self.rng.random() >= self.fail:
            self.angles[j] = np.clip(self.angles[j] + sign, -2, 2)
        self.d.ctrl[:] = self.angles * STEP
        for _ in range(int(self.settle / self.m.opt.timestep)):
            self._drag(); mujoco.mj_step(self.m, self.d)
        self.pts = self.markers()
        return self.observe()

    def observe(self):
        obs = np.zeros((self.n, 2))
        for pos, colour in enumerate(self.colour_of_marker):
            obs[colour] = self.pts[pos] + self.rng.normal(0, self.noise, (AVG, 2)).mean(0)
        return obs / L                                                  # in segment lengths, as in the toy model
