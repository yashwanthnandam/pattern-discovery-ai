"""Bridge world: flat wheeled 3D worms (as in mj3d.py, BODY=flat) on two raised platforms separated by a gap. Optional sticky ends:
MuJoCo adhesion actuators on each worm's first and last segment, switched on/off by the controller like a joint.
Worms are chains of segments; a "joined pair" is one chain of 2n segments whose middle joint is never commanded (rigid connector).
Units: metres; segment length L = 0.1. Platforms: left one ends at x = 0, right one starts at x = GAP; top at z = H; trench floor at z = 0."""
import os, numpy as np, mujoco

L = 0.1; H = 0.12
LOWF = 'friction="0.002 0.0001 0.00001"'

def worm_xml(k, n, x0, y0, sticky, z0=None, yaw=0.0):
    body = ""; close = ""
    for i in range(n):
        joint = "" if i == 0 else f'<joint name="w{k}j{i-1}" type="hinge" axis="{"0 1 0" if i % 2 else "0 0 1"}" range="-60 60" damping="0.05"/>'
        geom = f'<geom type="box" {LOWF} contype="1" conaffinity="3" pos="{L/2} 0 0" size="{L/2 - float(os.environ.get("CRACK", 0.004))} 0.08 0.008" mass="0.05"/>'
        if os.environ.get("LIP") == "1" and i == 0:          # tapered ends: a thin sloped lip a partner can slide up
            geom += f'<geom type="box" {LOWF} contype="1" conaffinity="1" pos="-0.034 0 -0.001" euler="0 -12 0" size="0.036 0.07 0.002" mass="0.002"/>'
        if os.environ.get("LIP") == "1" and i == n - 1:
            geom += f'<geom type="box" {LOWF} contype="1" conaffinity="1" pos="{L + 0.034} 0 -0.001" euler="0 12 0" size="0.036 0.07 0.002" mass="0.002"/>'
        if sticky and i in (0, n - 1):   # sticky foot: its own body (adhesion targets it alone), touches only platforms/floor
            geom += f'<body name="w{k}f{i}" pos="{L/2} 0 -0.004"><geom type="box" {LOWF} contype="2" conaffinity="2" size="0.03 0.05 0.006" mass="0.005"/></body>'
        body += f'<body name="w{k}s{i}" pos="{x0 if i == 0 else L} {y0 if i == 0 else 0} {(H + 0.02 if z0 is None else z0) if i == 0 else 0}"' + (f' euler="0 0 {yaw}"' if i == 0 and yaw else "") + '>'
        if i == 0: body += "<freejoint/>"
        body += f'{joint}{geom}<site name="w{k}m{i}" pos="0 0 0"/>' + (f'<site name="w{k}m{n}" pos="{L} 0 0"/>' if i == n - 1 else "")
        close += "</body>"
    acts = "".join(f'<position joint="w{k}j{j}" kp="{os.environ.get("KP", "1.5")}" ctrlrange="-1.1 1.1"/>' for j in range(n - 1))
    if sticky: acts += f'<adhesion body="w{k}f0" ctrlrange="0 1" gain="{os.environ.get("ADH", "2")}"/><adhesion body="w{k}f{n-1}" ctrlrange="0 1" gain="{os.environ.get("ADH", "2")}"/>'
    return body + close, acts

def world_xml(worms, gap, sticky):
    """worms: list of (n_segments, x0, y0). Left platform x in [-3, 0], right x in [gap, 3]."""
    bodies = acts = ""
    for k, wd in enumerate(worms):
        n, x0, y0 = wd[:3]; b, a = worm_xml(k, n, x0, y0, sticky, wd[3] if len(wd) > 3 else None, wd[4] if len(wd) > 4 else 0.0); bodies += b; acts += a
    if os.environ.get("FLUSH") == "1":       # a shallow slot (ledges 2 cm lower, 0.1 m wide) at each edge: a worm lying in it is flush
        D = float(os.environ.get("D", 0.02)); DR = float(os.environ.get("DR", D)); plat = (f'<geom name="pl" type="box" {LOWF} contype="3" conaffinity="3" size="1.45 1 {H/2}" pos="-1.55 0 {H/2}"/>'
            f'<geom name="ll" type="box" {LOWF} contype="3" conaffinity="3" size="0.05 1 {(H-D)/2}" pos="-0.05 0 {(H-D)/2}"/>'
            f'<geom name="lr" type="box" {LOWF} contype="3" conaffinity="3" size="0.05 1 {(H-DR)/2}" pos="{gap + 0.05} 0 {(H-DR)/2}"/>'
            f'<geom name="pr" type="box" {LOWF} contype="3" conaffinity="3" size="1.45 1 {H/2}" pos="{gap + 1.55} 0 {H/2}"/>')
    else: plat = (f'<geom name="pl" type="box" {LOWF} contype="3" conaffinity="3" size="1.5 1 {H/2}" pos="-1.5 0 {H/2}"/>'
            f'<geom name="pr" type="box" {LOWF} contype="3" conaffinity="3" size="1.5 1 {H/2}" pos="{gap + 1.5} 0 {H/2}"/>')
    return f"""<mujoco><option timestep="0.002" gravity="0 0 -9.81" integrator="implicitfast"/>
<worldbody><light pos="0 0 2"/><geom name="floor" type="plane" size="5 5 .1" {LOWF} contype="3" conaffinity="3"/>{plat}{bodies}</worldbody>
<actuator>{acts}</actuator></mujoco>"""

class World:
    def __init__(self, worms, gap, sticky=False, settle=0.4, ratio=10.0, drag=0.3):
        self.m = mujoco.MjModel.from_xml_string(world_xml(worms, gap, sticky)); self.d = mujoco.MjData(self.m)
        self.ns = [w[0] for w in worms]; self.gap = gap; self.sticky = sticky; self.ratio, self.drag = ratio, drag
        self.seg = [[self.m.body(f"w{k}s{i}").id for i in range(n)] for k, n in enumerate(self.ns)]
        self.allseg = [b for s in self.seg for b in s]
        self.angles = [np.zeros(n - 1, int) for n in self.ns]; self.stick = [np.zeros(2, int) for _ in self.ns]
        self.steps = int(settle / self.m.opt.timestep); self._run()

    def _ctrl(self):
        if self.sticky:                  # a stuck end also grips sideways (suction foot): high friction while on, wheel-like while off
            for k, n in enumerate(self.ns):
                for e, i in ((0, 0), (1, n - 1)):
                    g = self.m.body_geomadr[self.m.body(f"w{k}f{i}").id]; self.m.geom_friction[g] = [1.0, 0.005, 0.0001] if self.stick[k][e] else [0.002, 0.0001, 0.00001]
        c = []
        for k in range(len(self.ns)):
            c += list(np.radians(25) * self.angles[k])
            if self.sticky: c += list(self.stick[k])
        self.d.ctrl[:] = c

    def _run(self):
        self._ctrl()
        for _ in range(self.steps):
            self._wheels(); mujoco.mj_step(self.m, self.d)

    def _wheels(self):
        if os.environ.get("CAP") == "1": return self._wheels_cap()
        self.d.xfrc_applied[:] = 0; touching = set()
        for i in range(self.d.ncon):
            c_ = self.d.contact[i]
            for g in (c_.geom1, c_.geom2):
                b_ = int(self.m.geom_bodyid[g]); touching.add(b_); touching.add(int(self.m.body_parentid[b_]))
        for b in self.allseg:
            if b not in touching: continue
            R = self.d.xmat[b].reshape(3, 3); t = R[:, 0]
            v = np.zeros(6); mujoco.mj_objectVelocity(self.m, self.d, mujoco.mjtObj.mjOBJ_BODY, b, v, 0)
            vh = v[3:].copy(); vh[2] = 0; th = t.copy(); th[2] = 0; th /= np.linalg.norm(th) + 1e-9
            vt = (vh @ th) * th; self.d.xfrc_applied[b, :3] = -self.drag * (vt + self.ratio * (vh - vt))

    def _wheels_cap(self):
        """Director #9 fix (CAP=1): grip only from contacts with the GROUND (world-body geoms: platforms, floor); a sticky foot passes
        its ground contact to its segment. The same anisotropic viscous force, clipped to a friction ellipse:
        along-body <= MUT*N, sideways <= MUL*N, N = that segment's summed ground normal force (mj_contactForce)."""
        self.d.xfrc_applied[:] = 0; N = {}; f6 = np.zeros(6); segset = getattr(self, "_segset", None)
        if segset is None: segset = self._segset = set(self.allseg)
        for i in range(self.d.ncon):
            c_ = self.d.contact[i]; b1, b2 = int(self.m.geom_bodyid[c_.geom1]), int(self.m.geom_bodyid[c_.geom2])
            if (b1 == 0) == (b2 == 0): continue
            b_ = b2 if b1 == 0 else b1
            if b_ not in segset: b_ = int(self.m.body_parentid[b_])
            if b_ not in segset: continue
            mujoco.mj_contactForce(self.m, self.d, i, f6); N[b_] = N.get(b_, 0.0) + abs(f6[0])
        mut, mul = float(os.environ.get("MUT", 1.0)), float(os.environ.get("MUL", 1.0)); log = getattr(self, "caplog", None)
        for b, n in N.items():
            R = self.d.xmat[b].reshape(3, 3); t = R[:, 0]
            v = np.zeros(6); mujoco.mj_objectVelocity(self.m, self.d, mujoco.mjtObj.mjOBJ_BODY, b, v, 0)
            vh = v[3:].copy(); vh[2] = 0; th = t.copy(); th[2] = 0; th /= np.linalg.norm(th) + 1e-9
            vt = (vh @ th) * th; F = -self.drag * (vt + self.ratio * (vh - vt)); fa = F @ th; fl = np.linalg.norm(F - fa * th)
            if log is not None and n > 1e-6: log.append((abs(fa) / n, fl / n))
            sc = np.hypot(fa / (mut * n + 1e-12), fl / (mul * n + 1e-12))
            if sc > 1: F = F / sc
            self.d.xfrc_applied[b, :3] = F

    def act(self, k, j, sign):          # joint move for worm k
        self.angles[k][j] = np.clip(self.angles[k][j] + sign, -2, 2); self._run()

    def set_stick(self, k, end, on):    # end 0 = tail segment, 1 = head segment
        self.stick[k][end] = int(on); self._run()

    def pts(self, k):
        return np.array([self.d.site(f"w{k}m{i}").xpos.copy() for i in range(self.ns[k] + 1)])
