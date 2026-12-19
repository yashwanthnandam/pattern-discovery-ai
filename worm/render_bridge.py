"""Render the bridge runs as real 3D video straight from MuJoCo (what is actually simulated), camera following the crossing worm.
Clips: over 3 stiff worms, over 2, and the same crawler with no bridge. Saves viz/bridge_<name>.mp4."""
import os, sys, numpy as np, mujoco, imageio
os.environ.update(FLUSH="1", D="0.018", CRACK="0.001")
import mj_bridge as B, bridge_search as S

def run(seed, nA, k, name, W=640, H=360, every=2, maxt=900):
    Am, P, phi, js, gh, gy, mb = S.cand(seed); z = B.H - 0.008; dy = [0.0, 0.02, -0.02][k]
    As = {0: [], 2: [(5, -0.095, -0.085, z), (5, -0.095, 0.085, z)], 3: [(5, -0.095, y_, z) for y_ in (-0.17, 0.0, 0.17)]}[nA]
    w = B.World(As + [(5, -0.75, dy)], gap=0.3, sticky=True); b = len(As); m = w.m
    for a in range(nA):
        for q in range(4): m.actuator_gainprm[6 * a + q, 0] = 10; m.actuator_biasprm[6 * a + q, 1] = -10
        w.stick[a][:] = 1
    for g in range(m.ngeom):                                     # colours: deck worms amber, crawler pink, platforms soil, trench dark
        bn = m.body(m.geom_bodyid[g]).name; gn = m.geom(g).name
        if bn.startswith(f"w{b}"): m.geom_rgba[g] = [1.0, 0.5, 0.62, 1]
        elif bn[:1] == "w" and bn[1:2].isdigit(): m.geom_rgba[g] = [1.0, 0.77, 0.32, 1]
        elif gn in ("pl", "pr"): m.geom_rgba[g] = [0.55, 0.6, 0.66, 1]
        elif gn in ("ll", "lr"): m.geom_rgba[g] = [0.42, 0.46, 0.5, 1]
        elif gn == "floor": m.geom_rgba[g] = [0.02, 0.02, 0.03, 1]
    m.light_diffuse[:] = 0.5; m.light_specular[:] = 0.1
    m.vis.headlight.ambient[:] = [0.35, 0.35, 0.35]; m.vis.headlight.diffuse[:] = [0.45, 0.45, 0.45]
    w._run(); r = mujoco.Renderer(m, H, W); cam = mujoco.MjvCamera(); cam.azimuth, cam.elevation, cam.distance = 125, -22, 1.2
    frames = []; res = "stopped at the edge"
    def shot():
        p = w.pts(b); cam.lookat[:] = [np.clip(p[:, 0].mean(), -0.4, 0.6), 0.0, B.H - 0.03]; r.update_scene(w.d, cam); frames.append(r.render())
    shot()
    for t in range(maxt):
        p = w.pts(b); ax = p[-1] - p[0]; bias = int(np.clip(round(gh * np.arctan2(ax[1], ax[0]) + gy * p[:, 1].mean()), -mb, mb))
        j = js[t % len(js)]; c_ = t // len(js); base = round(Am * np.sin(2 * np.pi * c_ / P + j * phi))
        tgt = int(np.clip(base + (bias if j % 2 else 0), -2, 2)); d = int(np.sign(tgt - w.angles[b][j])); w.act(b, j, d) if d else w._run()
        if t % every == 0: shot()
        p = w.pts(b)
        if p[:, 2].mean() < B.H - 0.06:
            for _ in range(8): w._run(); shot()
            res = "fell"; break
        if p[:, 0].min() > 0.41:
            for _ in range(6): w._run(); shot()
            res = "crossed"; break
    if res == "stopped at the edge": frames = frames[::2]
    imageio.mimwrite(f"viz/bridge_{name}.mp4", frames, fps=24, codec="libx264", quality=7, macro_block_size=8, pixelformat="yuv420p")
    return name, res, len(frames)

if __name__ == "__main__":
    from multiprocessing import Pool
    with Pool(3) as p:
        for o in p.starmap(run, [(100, 3, 0, "three"), (311, 2, 1, "two"), (311, 0, 1, "none")]): print(o, flush=True)
