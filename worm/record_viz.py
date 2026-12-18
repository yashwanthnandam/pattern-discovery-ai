"""Record trajectories of two joined worms (toy physics) for the visual page: random moves, ignoring partner, discovered law."""
import os, json; os.environ["CURIOUS"] = "1"
import numpy as np
import linked as Lk, discover_law as D

def traj(pol, seed, turns=200, rs=99):
    w = Lk.linked(seed); w.rng = np.random.default_rng(rs); out = [w.pts.round(3).tolist()]
    for t in range(turns):
        who = t % 2; a = pol(tuple(w.angles), who); w.act((Lk.A_J if who == 0 else Lk.B_J)[a[0]], a[1])
        out.append(w.pts.round(3).tolist())
    return out

seed = int(os.environ.get("SEED", 201)); D.FROM_SOLO = True; D.DRIVE, D.REPS = 60, 2
terms, _, _ = D.search(seed, "testdrive", budget=20000, babble_n=17000)
recs = D.babble(seed, 17000)
rng = np.random.default_rng(5)
rand = lambda s, who: Lk.ACTS[rng.integers(len(Lk.ACTS))]
out = {"random": traj(rand, seed), "own": traj(D.policy(recs, [(0, 1, 2)]), seed),
       "discovered": traj(D.policy(recs, terms), seed),
       "law": " + ".join("x".join(D.NAMES[j] for j in t) for t in terms)}
for k in ("random", "own", "discovered"):
    a, b = np.array(out[k][0]), np.array(out[k][-1]); print(k, round(float(np.linalg.norm(b.mean(0) - a.mean(0))), 2))
print(out["law"]); json.dump(out, open("/private/tmp/claude-501/s/434937024989/scratchpad/viz.json", "w"))
