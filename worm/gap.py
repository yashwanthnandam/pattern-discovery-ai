"""Physics gate for 'attach to cross a gap': a gap in the floor (no grip for x in (G0, G1)), longer than one worm (4 segments).
Single worm vs two worms joined end-to-end (8 segments), each running its own solo gait (learned alone, curious babbling).
Success = the body's centroid gets past G1 + 1 within 600 turns."""
import os; os.environ["CURIOUS"] = "1"
import numpy as np, linked as Lk
from worm import Worm
G0, G1 = float(os.environ.get("G0", 6.0)), float(os.environ.get("G1", 10.5))

class GapWorm(Worm):
    def grip(self, p):
        return 1e-3 if G0 < p[0] < G1 else 1.0

def solo_policy(seed):
    rng = np.random.default_rng(seed); ws = Lk.solo(seed); rec = []
    for t in range(2000):
        a = Lk.ACTS[rng.integers(6)]; p0 = ws.pts.copy(); s0 = tuple(ws.angles)
        ws.act(a[0], a[1]); rec.append((s0, a, tuple(ws.angles), Lk.axis_disp(p0, ws.pts)))
    m, st = Lk.fit(rec); return Lk.plan(m, st, Lk.ACTS), rng

res = {"single worm": [], "two joined worms": []}
for seed in range(8):
    pA, rng = solo_policy(seed); pB, _ = solo_policy(seed + 50)
    w = GapWorm(5, seed=seed, noise=0, fail=0.2); w.motor_to_joint = np.arange(3); w.rng = np.random.default_rng(1)
    for t in range(600): a = pA(tuple(w.angles), rng); w.act(*a)
    res["single worm"].append(float(w.pts.mean(0)[0]))
    w = GapWorm(9, seed=seed, noise=0, fail=0.2); w.motor_to_joint = np.arange(7); w.rng = np.random.default_rng(1)
    for t in range(600):
        who = t % 2; J = Lk.A_J if who == 0 else Lk.B_J; pol = pA if who == 0 else pB
        a = pol(tuple(w.angles[j] for j in J), rng); w.act(J[a[0]], a[1])
    res["two joined worms"].append(float(w.pts.mean(0)[0]))
for k, v in res.items():
    print(f"{k:>17}: centroid x after 600 turns {np.round(v, 1).tolist()}  crossed (x > {G1 + 1}) {sum(x > G1 + 1 for x in v)}/8")
