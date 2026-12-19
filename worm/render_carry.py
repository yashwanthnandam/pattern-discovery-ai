"""Real 3D video of the spoon carry: two worms lift the spoon level, then run the wave pair (A=5, B=14) that the laws (seed 0) and
search (seeds 0, 1) chose, on evaluation layout 0 of seed 0. Also one worm crawling (B only holds). Frames captured inside the step loop."""
import os, numpy as np, mujoco, imageio
os.environ["FLUSH"] = "0"; os.environ.setdefault("ADH", "10"); os.environ.setdefault("KP", "1.5")
import mj_spoon as S, mj_bridge as B, carry_spoon as CS, carry_learn as CL
COL = [[1, .5, .62, 1], [1, .77, .32, 1]]
def clip(ia, ib, out):
    L = CL.draw(np.random.default_rng(10_000)); sh, m = L; X = CS.X + sh
    worms = [(5, X - 0.13 - 0.45, 0.0, B.H + 0.035), (5, X + 0.19 + 0.45, 0.0, B.H + 0.035, 180)]
    w = S.make(worms, spm=m, x=X, y=0.0, yaw=0.0, sticky=True); mm = w.m
    for g in range(mm.ngeom):
        bn = mm.body(mm.geom_bodyid[g]).name; gn = mm.geom(g).name
        if bn[:1] == "w" and bn[1:2].isdigit(): mm.geom_rgba[g] = COL[int(bn[1])]
        elif bn == "spoon": mm.geom_rgba[g] = [.85, .85, .9, 1]
        elif gn == "floor": mm.geom_rgba[g] = [.02, .02, .03, 1]
    mm.light_diffuse[:] = 0.5; mm.vis.headlight.ambient[:] = [.35] * 3; mm.vis.headlight.diffuse[:] = [.45] * 3
    r = mujoco.Renderer(mm, 400, 640); cam = mujoco.MjvCamera(); cam.lookat[:] = [X + 0.05, 0, B.H + 0.05]; cam.distance = 1.6; cam.elevation = -12; cam.azimuth = 90
    fr = []; every = max(1, w.steps // 6)
    def run_filmed():
        w._ctrl()
        for i in range(w.steps):
            w._wheels(); mujoco.mj_step(mm, w.d)
            if i % every == 0: r.update_scene(w.d, cam); fr.append(r.render())
    w._run = run_filmed
    for _ in range(3): w._run()
    z0a, z0b, _, c0 = CS.ends(w); w.stick[0][1] = 1; w.stick[1][1] = 1
    for _ in range(3): w._run()
    for step in range(2):
        w.act(0, 2, -1); w.act(1, 2, -1)
        for _ in range(2): w._run()
    _, _, _, c1 = CS.ends(w); wa = CL.LIB[ia] if ia is not None else CL.HOLD; wb = CL.LIB[ib] if ib is not None else CL.HOLD
    for t in range(CS.ROUNDS):
        for k, wv in ((0, wa), (1, wb)):
            for j in wv["js"]: w.angles[k][j] = CS.tgt(wv, j, t)
        w._run()
    za, zb, tl, c2 = CS.ends(w)
    imageio.mimwrite(out, fr, fps=30, codec="libx264", quality=7); print(out, "dx cm", round((c2 - c1)[0] * 100, 1), "ends up", round((za - z0a) * 100, 1), round((zb - z0b) * 100, 1), "tilt", round(tl, 1), len(fr), flush=True)
clip(5, 14, "viz/carry_two.mp4"); clip(5, None, "viz/carry_one.mp4")
