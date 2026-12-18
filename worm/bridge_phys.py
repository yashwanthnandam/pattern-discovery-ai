"""Bridge physics gate (scripted, no learning). A: 5-seg worm placed across the gap, both ends stuck (adhesion). B: 5-seg worm behind
it on the left platform, crawling forward with a fixed wave. Does B get across? Control: same but without A."""
import os, sys, numpy as np
import mj_bridge as B

def wave_step(w, k, kidx, A=2, P=6, phi=2.58, js=(1, 3)):
    j = js[kidx % len(js)]; c = kidx // len(js)
    tgt = int(round(A * np.sin(2 * np.pi * c / P + j * phi))); d = int(np.sign(tgt - w.angles[k][j]))
    if d: w.act(k, j, d)
    else: w._run()

def trial(gap, with_bridge, phi, moves=500):
    worms = ([(5, -0.1 - (0.5 - gap - 0.2) / 2 + 0, 0)] if with_bridge else []) + [(5, -0.75, 0)]
    w = B.World(worms, gap=gap, sticky=True); kB = len(worms) - 1
    if with_bridge:
        w.stick[0][:] = 1; w._run()
    sagmax = 0
    for t in range(moves):
        wave_step(w, kB, t, phi=phi)
        if with_bridge: sagmax = max(sagmax, B.H + 0.008 - w.pts(0)[:, 2].min())
        p = w.pts(kB)
        if p[:, 2].mean() < B.H - 0.06: return "B fell", round(sagmax, 3), round(p[:, 0].max(), 2)
        if p[:, 0].min() > gap + 0.01: return "B CROSSED", round(sagmax, 3), t
    return "B stuck", round(sagmax, 3), round(p[:, 0].max(), 2)

if __name__ == "__main__":
    # direction check on the platform
    for phi in (2.58, -2.58):
        w = B.World([(5, -1.2, 0)], gap=0.3); x0 = w.pts(0)[:, 0].mean()
        for t in range(200): wave_step(w, 0, t, phi=phi)
        print("phi", phi, "moves x by", round(w.pts(0)[:, 0].mean() - x0, 3), flush=True)
