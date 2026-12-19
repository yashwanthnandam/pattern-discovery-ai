"""Real 3D video: held-out layout (A's spoon end to its right, B's to its left, never seen in practice).
viz/side_learned.mp4: worms using their own learned reach + lift laws (reach3, seed 0). viz/side_fixed.mp4: best fixed plan (seed 0)."""
import os, numpy as np, mujoco, imageio
import side_learn as SLN, side_lift as SL, mj_bridge as B
def film(L, tg, out):
    w = SL.env(L); m = w.m
    for g in range(m.ngeom):
        bn = m.body(m.geom_bodyid[g]).name; gn = m.geom(g).name
        if bn.startswith("w0"): m.geom_rgba[g] = [1, .5, .62, 1]
        elif bn.startswith("w1"): m.geom_rgba[g] = [1, .77, .32, 1]
        elif bn == "spoon": m.geom_rgba[g] = [.75, .85, 1, 1]
        elif gn in ("pl", "pr", "ll", "lr"): m.geom_rgba[g] = [.55, .6, .66, 1]
        elif gn == "floor": m.geom_rgba[g] = [.02, .02, .03, 1]
    m.light_diffuse[:] = 0.5; m.light_specular[:] = 0.1; m.vis.headlight.ambient[:] = [.35] * 3; m.vis.headlight.diffuse[:] = [.45] * 3
    r = mujoco.Renderer(m, 400, 640); cam = mujoco.MjvCamera(); cam.lookat[:] = [SL.X + 0.02, 0, B.H + 0.03]; cam.distance = 0.95; cam.elevation = -35
    fr = []; w.steps = int(0.04 / m.opt.timestep)
    def go(n):
        for _ in range(n): w._run(); cam.azimuth = 60 + len(fr) * 0.2; r.update_scene(w.d, cam); fr.append(r.render())
    go(15)
    for k in (0, 1): w.angles[k][1], w.angles[k][3] = tg[k][1], tg[k][3]
    go(20)
    for k in (0, 1): w.stick[k][:] = tg[k][4:]
    go(10)
    for step in range(2):
        for k in (0, 1):
            for j in (0, 2): w.angles[k][j] = int(np.clip(tg[k][j], -step - 1, step + 1))
        go(20)
    go(40); sc = SL.LL.score(w)
    imageio.mimwrite(out, fr, fps=24, codec="libx264", quality=7); print(out, "handle %.1f bowl %.1f tilt %.1f ok %s" % (sc[1], sc[2], sc[3], SL.LL.ok(sc)), flush=True)
if __name__ == "__main__":
    ev = np.random.default_rng(10_000); L, s = SLN.draw(ev, True); w0 = SL.env(L); o0 = [SL.offset(w0, k) for k in (0, 1)]
    print("held-out layout", L, "senses", s, "offsets", np.round(o0, 3))
    SLN.run((0, "reach3")); film(L, SLN.LAST_POL(s, o0), "viz/side_learned.mp4")
    SLN.run((0, "fixed")); film(L, SLN.LAST_POL(s), "viz/side_fixed.mp4")
