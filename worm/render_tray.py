"""Real 3D video of the three-worm tray (scripted gate moves): viz/tray_two.mp4 (2 worms lift: tray tips), viz/tray_three.mp4 (3: level)."""
import os, numpy as np, mujoco, imageio
os.environ.setdefault("TRR", "0.18"); os.environ.setdefault("TRG", "0.15")
import tray_gate as T, mj_bridge as B
COL = [[1, .5, .62, 1], [1, .77, .32, 1], [.55, .85, .55, 1]]
def clip(active, out):
    w = T.make(0.08); m = w.m
    for g in range(m.ngeom):
        bn = m.body(m.geom_bodyid[g]).name; gn = m.geom(g).name
        if bn[:1] == "w" and bn[1:2].isdigit(): m.geom_rgba[g] = COL[int(bn[1])]
        elif bn == "tray": m.geom_rgba[g] = [.75, .85, 1, 1]
        elif gn in ("pl", "pr", "ll", "lr"): m.geom_rgba[g] = [.55, .6, .66, 1]
        elif gn == "floor": m.geom_rgba[g] = [.02, .02, .03, 1]
    m.light_diffuse[:] = 0.5; m.light_specular[:] = 0.1; m.vis.headlight.ambient[:] = [.35] * 3; m.vis.headlight.diffuse[:] = [.45] * 3
    r = mujoco.Renderer(m, 400, 640); cam = mujoco.MjvCamera(); cam.lookat[:] = [T.X, 0, B.H + 0.04]; cam.distance = 1.5; cam.elevation = -25
    fr = []; every = max(1, w.steps // 10)
    def run_filmed():                             # identical dynamics to World._run (same step count), frames captured inside it
        w._ctrl()
        for i in range(w.steps):
            w._wheels(); mujoco.mj_step(m, w.d)
            if i % every == 0: cam.azimuth = 30 + len(fr) * 0.4; r.update_scene(w.d, cam); fr.append(r.render())
    def go(n):
        for _ in range(n // 10 or 1): run_filmed()
    go(10)
    for k in active: w.stick[k][1] = 1
    go(10)
    for st in range(2):
        for k in active: w.angles[k][2] = -st - 1
        go(20)
    go(40); lift, t = T.score(w)
    imageio.mimwrite(out, fr, fps=24, codec="libx264", quality=7); print(out, np.round(lift, 1), round(t, 1), flush=True)
clip([0, 1], "viz/tray_two.mp4"); clip([0, 1, 2], "viz/tray_three.mp4")
