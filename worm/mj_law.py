"""The discovered coordination law in MuJoCo: two worms joined by a rigid connector (a 9-marker MuJoCo chain; joint 3 is held
at 0), each controlling its own 3 joints, turns alternate, 20% servo failures. Same experience (curious babbling) for three laws:
own-joints-only (o0xo1xo2), my hand-written law (+p0), and the law found by search-from-solo (test drives count to budget).
Distance in segments per 200 turns. Fresh seeds 600-607."""
import os, sys
os.environ["CURIOUS"] = "1"
import numpy as np
from multiprocessing import Pool
from mjworm import MjWorm
import linked as Lk, discover_law as D

def mj_linked(seed):
    w = MjWorm(n=9, seed=seed, noise=0.0, fail=float(os.environ.get("FAIL", 0.2)), drag=float(os.environ.get("DRAG", 0.3)), ratio=float(os.environ.get("RATIO", 10)), settle=float(os.environ.get("SETTLE", 0.4))); w.motor_to_joint = np.arange(7); return w
Lk.linked = mj_linked
_drive = D.drive
D.drive = lambda pol, seed, turns, rs: _drive(pol, seed, turns, rs) / 0.1       # metres -> segments

def go(seed):
    budget = int(os.environ.get("BUDGET", 5000)); D.FROM_SOLO = True; D.DRIVE, D.REPS = 60, 1
    recs = D.babble(seed, budget)
    _b = D.babble; D.babble = lambda sd, n: recs[:n] if n <= len(recs) else _b(sd, n)   # reuse the same experience (prefix)
    own = D.drive(D.policy(recs, [(0, 1, 2)]), seed, 200, 99)
    hand = D.drive(D.policy(recs, [(0, 1, 2), (3,)]), seed, 200, 99)
    terms, disc, spent = D.search(seed, "testdrive", budget=budget, babble_n=budget - 1000)
    return seed, own, hand, disc, terms

if __name__ == "__main__":
    with Pool(8) as p:
        out = p.map(go, range(int(os.environ.get('S0', 600)), int(os.environ.get('S0', 600)) + 8))
    for k, name in ((1, "own joints only"), (2, "hand-written (+p0)"), (3, "discovered (search from solo)")):
        v = [o[k] for o in out]; print(f"{name:>30}: {np.mean(v):.2f}  {np.round(v, 1).tolist()}")
    print("discovered > own:", sum(o[3] > o[1] for o in out), "/8;  discovered > hand:", sum(o[3] > o[2] for o in out), "/8")
    print("discovered laws:", [" + ".join("x".join(D.NAMES[j] for j in t) for t in o[4]) for o in out])
