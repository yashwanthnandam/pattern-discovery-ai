"""Attachment when stuck, in MuJoCo (real worm-worm collisions). Two worms (each learned body, gaits and steering ALONE, hidden
wiring) in convoy toward a target beyond a gap (drag/grip ~0 for x in (G0, G1)). 'attach' = activate a magnet-like ball joint
(MuJoCo 'connect' equality between a site at A's tail and a site at B's head); it is possible only when they are within 0.6
segment. Policies: never / novelty (attach at first opportunity) / surprise (attach only when stuck: A progress < 0.3 segment
over the last 60 moves). Success = A's centroid passes G1 + 1 segment within N moves. Fresh seeds 400-407."""
import os, sys
import numpy as np
import mujoco
from multiprocessing import Pool
from mjworm import MjWorm, L, R, STEP
import steer as S

G0, G1 = float(os.environ.get("G0", 0.6)), float(os.environ.get("G1", 0.9))     # metres (segment = 0.1)
GAPON = bool(int(os.environ.get("GAPON", "1")))


def xml(poses):
    out = ""
    for w, (x, y, h, tail_local, head_local, tail_seg, head_seg) in enumerate(poses):
        body = ""
        for i in range(4):
            joint = (f'<joint name="w{w}j{i}" type="hinge" axis="0 0 1" range="-60 60" limited="true" damping="0.02"/>' if i else
                     '<joint type="slide" axis="1 0 0"/><joint type="slide" axis="0 1 0"/><joint type="hinge" axis="0 0 1"/>')
            pos = f"{L} 0 0" if i else f"{x} {y} 0"
            eul = "" if i else f' euler="0 0 {np.rad2deg(h)}"'
            sites = ""
            if i == tail_seg: sites += f'<site name="w{w}tail" pos="{tail_local} 0 0" size="0.005"/>'
            if i == head_seg: sites += f'<site name="w{w}head" pos="{head_local} 0 0" size="0.005"/>'
            body += f'<body name="w{w}s{i}" pos="{pos}"{eul}>{joint}<geom type="capsule" fromto="0 0 0 {L} 0 0" size="{R}" mass="0.05"/>{sites}'
        out += body + "</body>" * 4
    acts = "".join(f'<position joint="w{w}j{i}" kp="2" kv="0.05" ctrlrange="-1.1 1.1" ctrllimited="true"/>' for w in range(2) for i in range(1, 4))
    eq = '<equality><connect name="magnet" site1="w0tail" site2="w1head" active="false" solref="0.05 1"/></equality>'
    return f"""<mujoco><option timestep="0.002" gravity="0 0 0" integrator="implicitfast"/>
    <worldbody>{out}</worldbody><actuator>{acts}</actuator>{eq}</mujoco>"""


class Convoy:
    def __init__(self, ids):
        poses = []
        x_front = 0.0
        for k, (w, head_pos) in enumerate(ids):
            # head at chain pos 0 -> base at front, heading pi; else base at rear, heading 0
            tail_x = x_front - k * (4 * L + 0.05)            # A's tail at 0; B's head 5 cm behind A's tail
            if head_pos == 0:
                poses.append((tail_x + 4 * L, 0.0, np.pi, L, 0.0, 3, 0))   # tail = end of seg 3, head = start of seg 0
            else:
                poses.append((tail_x, 0.0, 0.0, 0.0, L, 0, 3))
            # (for B, its head must be the front end: same geometry, shifted back)
        # shift B so its head is just behind A's tail
        self.m = mujoco.MjModel.from_xml_string(xml(poses)); self.d = mujoco.MjData(self.m)
        self.ids = ids; self.segs = [[self.m.body(f"w{k}s{i}").id for i in range(4)] for k in range(2)]
        self.angles = [np.zeros(3, int), np.zeros(3, int)]
        self.tail = self.m.site("w0tail").id; self.head = self.m.site("w1head").id
        mujoco.mj_forward(self.m, self.d)

    def pts(self, k):
        p = [self.d.xpos[b][:2].copy() for b in self.segs[k]]
        last = self.segs[k][-1]; p.append((self.d.xpos[last] + self.d.xmat[last].reshape(3, 3) @ np.array([L, 0, 0]))[:2])
        return np.array(p)

    def obs(self, k):
        w = self.ids[k][0]; P = self.pts(k); o = np.zeros((5, 2))
        for pos, c in enumerate(w.colour_of_marker): o[c] = P[pos]
        return o / L

    def grip(self, x):
        return 1e-3 if (GAPON and G0 < x < G1) else 1.0

    def step(self, cmds):
        for k, (m, s) in enumerate(cmds):
            j = self.ids[k][0].motor_to_joint[m]; self.angles[k][j] = np.clip(self.angles[k][j] + s, -2, 2)
        self.d.ctrl[:] = np.concatenate(self.angles) * STEP
        for _ in range(200):
            self.d.xfrc_applied[:] = 0
            for segs in self.segs:
                for b in segs:
                    t = self.d.xmat[b].reshape(3, 3)[:, 0]; c = self.d.xpos[b] + t * L / 2
                    v6 = np.zeros(6); mujoco.mj_objectVelocity(self.m, self.d, mujoco.mjtObj.mjOBJ_BODY, b, v6, 0)
                    v = v6[3:].copy(); v[2] = 0; vt = (v @ t) * t
                    self.d.xfrc_applied[b, :3] = -0.3 * self.grip(c[0]) * (vt + 10 * (v - vt))
            mujoco.mj_step(self.m, self.d)

    def contact_dist(self):
        return float(np.linalg.norm(self.d.site_xpos[self.tail][:2] - self.d.site_xpos[self.head][:2]) / L)

    def attach(self):
        self.d.eq_active[0] = 1


def learned(seed):
    plan, pose, (tail, head) = S.learn(MjWorm(seed=seed), 1500, np.random.default_rng(seed))
    gaits = {"straight": plan(0.0), "left": plan(1.0), "right": plan(-1.0)}
    w = MjWorm(seed=seed); head_pos = int(np.where(w.colour_of_marker == head)[0][0])
    return w, head_pos, gaits, pose


def run(args):
    seed, policy, moves = args
    A, B = learned(seed), learned(seed + 1000)
    sc = Convoy([(A[0], A[1]), (B[0], B[1])])
    target = np.array([G1 / L + 30, 0.0]); hist = []; attached = None
    offered = None; goal_mode = False; stuck_at = None
    if policy == "start":
        sc.attach(); attached = 0
    for t in range(moves):
        cmds = []
        for k, (w, hp, g, pose) in enumerate((A, B)):
            o = sc.obs(k); c, h = pose(o)
            tgt = target
            if goal_mode and attached is None and k == 1:
                # return to the remembered situation where an untried action (attach) was available:
                # back worm's head near the front worm's tail, at the logged offset
                tgt = sc.d.site_xpos[sc.tail][:2] / L + offered
            if attached is not None:                    # steer by the whole joined body: from B's centroid to A's centroid
                ax = sc.pts(0).mean(0) - sc.pts(1).mean(0); h = np.arctan2(ax[1], ax[0]); c = (sc.pts(0).mean(0) + sc.pts(1).mean(0)) / 2 / L
            d = tgt - c; b = np.angle(np.exp(1j * (np.arctan2(d[1], d[0]) - h)))
            cmds.append(g["straight" if abs(b) < 0.4 else ("left" if b > 0 else "right")](o))
        sc.step(cmds)
        hist.append(sc.pts(0).mean(0)[0] / L)
        stuck = len(hist) > 60 and hist[-1] - hist[-61] < 0.3
        possible = sc.contact_dist() < 0.6
        if possible and offered is None:              # remember the situation in which 'attach' was first offered (untried)
            offered = (sc.d.site_xpos[sc.head][:2] - sc.d.site_xpos[sc.tail][:2]) / L
        if policy == "goal" and stuck and offered is not None and stuck_at is None:
            goal_mode, stuck_at = True, t
        if attached is None and possible and (policy == "novelty" or (policy == "surprise" and stuck) or (policy == "goal" and goal_mode)):
            sc.attach(); attached = t
    return seed, policy, bool(hist[-1] > G1 / L + 1), attached, (stuck_at if policy == 'goal' else round(hist[-1], 1))


if __name__ == "__main__":
    moves = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    pols = sys.argv[1].split(",")
    with Pool(8) as p:
        out = p.map(run, [(s, pol, moves) for pol in pols for s in range(int(os.environ.get('SEED0', 400)), int(os.environ.get('SEED0', 400)) + 8)])
    for pol in pols:
        rows = [o for o in out if o[1] == pol]
        print(f"{pol:>9} (gap {'on' if GAPON else 'off'}): crossed {sum(r[2] for r in rows)}/8; attached at {[r[3] for r in rows]}; last field (goal: stuck at; else final x) {[r[4] for r in rows]}", flush=True)
