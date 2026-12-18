"""Gap crossing WITH steering. Each worm learns alone (2000 random moves, posture read directly) three gaits: forward + k*turn,
k in {-1,0,+1}. A body (single worm, or two joined worms taking turns) steers toward a target beyond the gap: each worm, on its
turn, picks left/straight/right by the bearing of the WHOLE body's axis to the target. Gap: no grip for x in (G0, G1).
Success = centroid passes G1 + 1 within 800 turns. Also on flat ground (no gap) as a control."""
import os, sys
import numpy as np
from collections import Counter, defaultdict
import linked as Lk
from worm import Worm

G0, G1 = 6.0, float(os.environ.get("G1", 10.5))
class GapWorm(Worm):
    gap = True
    def grip(self, p):
        return 1e-3 if (self.gap and G0 < p[0] < G1) else 1.0

def heading(p):
    a = p[-1] - p[0]; return np.arctan2(a[1], a[0])

def learn_gaits(seed):
    rng = np.random.default_rng(seed); ws = Lk.solo(seed); rec = []
    for t in range(2000):
        a = Lk.ACTS[rng.integers(6)]; p0 = ws.pts.copy(); s0 = tuple(ws.angles); h0 = heading(p0)
        ws.act(a[0], a[1]); dh = float(np.angle(np.exp(1j * (heading(ws.pts) - h0))))
        rec.append((s0, a, tuple(ws.angles), Lk.axis_disp(p0, ws.pts), dh))
    g = {}
    for name, k in (("straight", 0.0), ("left", 1.0), ("right", -1.0)):
        m, st = Lk.fit([(s, a, s2, f + k * dh) for s, a, s2, f, dh in rec]); g[name] = Lk.plan(m, st, Lk.ACTS)
    return g, rng

def run(seed, joined, gap, turns=800):
    gA, rng = learn_gaits(seed); gB, _ = learn_gaits(seed + 50)
    n = 9 if joined else 5
    w = GapWorm(n, seed=seed, noise=0, fail=0.2); w.gap = gap; w.motor_to_joint = np.arange(n - 2); w.rng = np.random.default_rng(1)
    target = np.array([G1 + 30.0, 0.0])
    for t in range(turns):
        d = target - w.pts.mean(0); b = np.angle(np.exp(1j * (np.arctan2(d[1], d[0]) - heading(w.pts))))
        name = "straight" if abs(b) < 0.4 else ("left" if b > 0 else "right")
        if joined:
            who = t % 2; J = Lk.A_J if who == 0 else Lk.B_J; g = gA if who == 0 else gB
            a = g[name](tuple(w.angles[j] for j in J), rng); w.act(J[a[0]], a[1])
        else:
            a = gA[name](tuple(w.angles), rng); w.act(*a)
    return float(w.pts.mean(0)[0])

if __name__ == "__main__":
    for gap in ((True,) if os.environ.get("GAPONLY") else (False, True)):
        for joined in (False, True):
            xs = [run(s, joined, gap) for s in range(8)]
            print(f"{'gap' if gap else 'flat'} | {'two joined worms' if joined else 'single worm':>16}: centroid x {np.round(xs, 1).tolist()}  past {G1 + 1}: {sum(x > G1 + 1 for x in xs)}/8", flush=True)
