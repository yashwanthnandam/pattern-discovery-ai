"""Real 3D video of the FOUR heterogeneous worms (worms 1, 3 inverted rearing; worm 2 weaker) running the plan their LEARNED laws chose
(tray_learn_n.py laws arm, TD=1, saved with SAVE=dir), on an unseen evaluation layout; plus the same laws with worms 0 and 1 swapped.
Same step timing as the learner (frames captured inside the step loop). Usage: PLAN=path/plan_laws_<seed>.pkl SEED=<seed>."""
import os, pickle, numpy as np, mujoco, imageio
os.environ.setdefault("TRN", "4"); os.environ.setdefault("TRR", "0.18"); os.environ.setdefault("TRG", "0.15")
import tray_gate as T, mj_bridge as B, tray_learn_n as TL
COL = [[1, .5, .62, 1], [1, .77, .32, 1], [.55, .85, .55, 1], [.6, .7, 1, 1], [.8, .6, 1, 1], [.4, .9, .9, 1], [1, .95, .4, 1], [.95, .55, .3, 1]]; OUT = os.environ.get('OUT', 'tray4')
P = pickle.load(open(os.environ["PLAN"], "rb")); SEED = int(os.environ.get("SEED", 0))
def clip(lift_p, law, out):
    ev = np.random.default_rng(10_000 + SEED); L, w = TL.draw(ev); m = w.m
    for g in range(m.ngeom):
        bn = m.body(m.geom_bodyid[g]).name; gn = m.geom(g).name
        if bn[:1] == "w" and bn[1:2].isdigit(): m.geom_rgba[g] = COL[int(bn[1])]
        elif bn == "tray": m.geom_rgba[g] = [.85, .85, .9, 1]
        elif gn in ("pl", "pr", "ll", "lr"): m.geom_rgba[g] = [.55, .6, .66, 1]
        elif gn == "floor": m.geom_rgba[g] = [.02, .02, .03, 1]
    m.light_diffuse[:] = 0.5; m.light_specular[:] = 0.1; m.vis.headlight.ambient[:] = [.35] * 3; m.vis.headlight.diffuse[:] = [.45] * 3
    r = mujoco.Renderer(m, 400, 640); cam = mujoco.MjvCamera(); cam.lookat[:] = [T.X, 0, B.H + 0.04]; cam.distance = float(os.environ.get("CAMD", 1.25)); cam.elevation = -12
    fr = []; every = max(1, w.steps // 10)
    def run_filmed():
        w._ctrl()
        for i in range(w.steps):
            w._wheels(); mujoco.mj_step(m, w.d)
            if i % every == 0: cam.azimuth = 135 + len(fr) * 0.6; r.update_scene(w.d, cam); fr.append(r.render())
    w._run = run_filmed
    for _ in range(3): run_filmed()
    tg = {}
    for k in range(T.NW):
        o = TL.offset(w, k); j1, j3 = min(((a, b) for a in range(-2, 3) for b in range(-2, 3)), key=lambda ab: abs(o + law[k][ab[0] + 2] + law[k][5 + ab[1] + 2]))
        q = lift_p[k]; tg[k] = (q[0], j1, q[1], j3, q[2], q[3])
    o0, o1, lift, t = TL.execute(w, tg, list(range(T.NW)))
    for _ in range(4): run_filmed()
    imageio.mimwrite(out, fr, fps=24, codec="libx264", quality=7); print(out, tg, np.round(lift, 1), round(t, 1), T.ok(lift, t), flush=True)
lp, law = dict(P["lift_p"]), dict(P["law"]); clip(lp, law, f"viz/{OUT}_learned.mp4")
sp, sl = dict(lp), dict(law); sp[0], sp[1] = lp[1], lp[0]; sl[0], sl[1] = law[1], law[0]; clip(sp, sl, f"viz/{OUT}_swapped.mp4")
