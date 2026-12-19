"""Real 3D MuJoCo video of the spoon lift (scripted gate moves; learned version reaches the same lift in 15/32 tries).
viz/lift_one.mp4: only worm A grips and bends; viz/lift_two.mp4: both worms grip and bend together."""
import os, numpy as np, mujoco, imageio
os.environ["FLUSH"] = "0"; os.environ["ADH"] = "10"; os.environ["KP"] = "1.5"
import mj_spoon as S, mj_bridge as B
X = -1.2
def clip(who, out):
    w = S.make([(5, X - 0.58, 0.0, B.H + 0.035), (5, X + 0.64, 0.0, B.H + 0.035, 180)], spm=0.05, x=X, yaw=0.0, sticky=True)
    m = w.m
    for g in range(m.ngeom):
        bn = m.body(m.geom_bodyid[g]).name; gn = m.geom(g).name
        if bn.startswith("w0"): m.geom_rgba[g] = [1, .5, .62, 1]
        elif bn.startswith("w1"): m.geom_rgba[g] = [1, .77, .32, 1]
        elif bn == "spoon": m.geom_rgba[g] = [.75, .85, 1, 1]
        elif gn in ("pl", "pr", "ll", "lr"): m.geom_rgba[g] = [.55, .6, .66, 1]
        elif gn == "floor": m.geom_rgba[g] = [.02, .02, .03, 1]
    m.light_diffuse[:] = 0.5; m.light_specular[:] = 0.1; m.vis.headlight.ambient[:] = [.35] * 3; m.vis.headlight.diffuse[:] = [.45] * 3
    r = mujoco.Renderer(m, 400, 640); cam = mujoco.MjvCamera(); cam.lookat[:] = [X + 0.02, 0, B.H + 0.04]; cam.distance = 1.0; cam.elevation = -14
    frames = []
    def go(n):
        for _ in range(n):
            w._run(); cam.azimuth = 70 + len(frames) * 0.25; r.update_scene(w.d, cam); frames.append(r.render())
    w.steps = int(0.04 / m.opt.timestep); go(20)
    w.stick[0][1] = 1
    if who == 2: w.stick[1][1] = 1
    go(15)
    for step in range(2):
        w.angles[0][2] -= 1
        if who == 2: w.angles[1][2] -= 1
        go(30)
    go(40)
    imageio.mimwrite(out, frames, fps=24, codec="libx264", quality=7); print(out, len(frames))
clip(1, "viz/lift_one.mp4"); clip(2, "viz/lift_two.mp4")
