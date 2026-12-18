"""Cooperation test in MuJoCo: two worms (each with its own hidden wiring and marker colours, each having learned its own
gait alone, from scratch) face a block with DRY friction (MuJoCo frictionloss on its slide joints: it does not move until the
push exceeds a threshold). Step 1: calibrate a block one worm cannot move but two together can.
Worm i is placed head-first toward the block, using the head it discovered itself."""
import os, sys
import numpy as np
import mujoco
from mjworm import MjWorm, L, R, STEP
import gait as Gt

BH = 0.1      # block half-size


def xml2(poses, fric, n_seg=4):
    out = ""
    for w, (x, y, h) in enumerate(poses):
        body = ""
        for i in range(n_seg):
            joint = (f'<joint name="w{w}j{i}" type="hinge" axis="0 0 1" range="-60 60" limited="true" damping="0.02"/>' if i else
                     f'<joint type="slide" axis="1 0 0"/><joint type="slide" axis="0 1 0"/><joint type="hinge" axis="0 0 1"/>')
            pos = f"{L} 0 0" if i else f"{x} {y} 0"
            quat = "" if i else f' euler="0 0 {np.rad2deg(h)}"'
            body += f'<body name="w{w}s{i}" pos="{pos}"{quat}>{joint}<geom type="capsule" fromto="0 0 0 {L} 0 0" size="{R}" mass="0.05"/>'
        out += body + "</body>" * n_seg
    acts = "".join(f'<position joint="w{w}j{i}" kp="2" kv="0.05" ctrlrange="-1.1 1.1" ctrllimited="true"/>'
                   for w in range(len(poses)) for i in range(1, n_seg))
    blk = (f'<body name="block" pos="0 0 0"><joint name="bx" type="slide" axis="1 0 0" frictionloss="{fric}"/>'
           f'<joint name="by" type="slide" axis="0 1 0" frictionloss="{fric}"/>'
           f'<geom type="box" size="{BH} {BH} 0.03" mass="0.2"/></body>')
    return f"""<mujoco><option timestep="0.002" gravity="0 0 0" integrator="implicitfast"/>
    <worldbody>{out}{blk}</worldbody><actuator>{acts}</actuator></mujoco>"""


class Scene:
    """worms: list of (MjWorm-identity used for wiring/colours, policy, head_chain_pos) ; ys: lateral offsets."""
    def __init__(self, worms, ys, fric, active):
        self.worms, self.active = worms, active
        poses = []
        for (w, _, head_pos), y in zip(worms, ys):
            # head at chain position 0 (base) -> body extends away (-x): base at front, heading pi
            front = -BH - 0.02
            poses.append((front, y, np.pi) if head_pos == 0 else (front - (w.n - 1) * L, y, 0.0))
        self.m = mujoco.MjModel.from_xml_string(xml2(poses, fric)); self.d = mujoco.MjData(self.m)
        self.segs = [[self.m.body(f"w{k}s{i}").id for i in range(4)] for k in range(len(worms))]
        self.angles = [np.zeros(3, int) for _ in worms]
        self.blk = self.m.body("block").id
        mujoco.mj_forward(self.m, self.d)

    def pts(self, k):
        p = [self.d.xpos[b][:2].copy() for b in self.segs[k]]
        last = self.segs[k][-1]
        p.append((self.d.xpos[last] + self.d.xmat[last].reshape(3, 3) @ np.array([L, 0, 0]))[:2])
        return np.array(p)

    def obs(self, k):
        w = self.worms[k][0]; P = self.pts(k); o = np.zeros((5, 2))
        for pos, c in enumerate(w.colour_of_marker):
            o[c] = P[pos]
        return o / L

    def step(self):
        for k, (w, pol, _) in enumerate(self.worms):
            if not self.active[k]:
                continue
            o = self.obs(k)
            m, s = pol(o, self.d.xpos[self.blk][:2] / L) if getattr(pol, "sees_block", False) else pol(o)
            j = w.motor_to_joint[m]
            self.angles[k][j] = np.clip(self.angles[k][j] + s, -2, 2)
        self.d.ctrl[:] = np.concatenate(self.angles) * STEP
        for _ in range(200):
            self.d.xfrc_applied[:] = 0
            for segs in self.segs:
                for b in segs:
                    t = self.d.xmat[b].reshape(3, 3)[:, 0]
                    v6 = np.zeros(6); mujoco.mj_objectVelocity(self.m, self.d, mujoco.mjtObj.mjOBJ_BODY, b, v6, 0)
                    v = v6[3:].copy(); v[2] = 0; vt = (v @ t) * t
                    self.d.xfrc_applied[b, :3] = -0.3 * (vt + 10 * (v - vt))
            mujoco.mj_step(self.m, self.d)

    def block_moved(self):
        return float(np.linalg.norm(self.d.xpos[self.blk][:2]) / L)


def learned_worms(seeds):
    out = []
    for s in seeds:
        w = MjWorm(seed=s); pol, (links, ends, wiring), (tail, head) = Gt.learn_and_plan(w, 1500, np.random.default_rng(s))
        head_pos = int(np.where(w.colour_of_marker == head)[0][0])
        out.append((MjWorm(seed=s), pol, head_pos))
    return out


if __name__ == "__main__":
    worms = learned_worms([0, 1])
    for fric in [float(f) for f in sys.argv[1].split(",")]:
        r = {}
        for name, act in (("worm A alone", [1, 0]), ("worm B alone", [0, 1]), ("both", [1, 1])):
            sc = Scene(worms, [-0.03, 0.03], fric, act)
            for _ in range(150):
                sc.step()
            r[name] = sc.block_moved()
        print(f"block friction {fric}: block moved (body lengths) " + ", ".join(f"{k} {v:.2f}" for k, v in r.items()), flush=True)
