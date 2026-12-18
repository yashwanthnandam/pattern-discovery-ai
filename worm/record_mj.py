"""Record the joined MuJoCo pair (seed 602): own joints only vs discovered law, same experience (5k), for the visual page."""
import os, json; os.environ["CURIOUS"] = "1"
import numpy as np
import mj_law as M, discover_law as D, linked as Lk
seed = 602; recs = D.babble(seed, 5000)
_b = D.babble; D.babble = lambda sd, n: recs[:n] if n <= len(recs) else _b(sd, n)
D.FROM_SOLO = True; D.DRIVE, D.REPS = 60, 1
terms, _, _ = D.search(seed, "testdrive", budget=5000, babble_n=4000)
def traj(pol):
    w = Lk.linked(seed); w.rng = np.random.default_rng(99); out = [(w.pts / 0.1).round(3)[:, :2].tolist()]
    for t in range(200):
        who = t % 2; a = pol(tuple(w.angles), who); w.act((Lk.A_J if who == 0 else Lk.B_J)[a[0]], a[1])
        out.append((w.pts / 0.1).round(3)[:, :2].tolist())
    return out
out = {"own": traj(D.policy(recs, [(0, 1, 2)])), "discovered": traj(D.policy(recs, terms)),
       "law": " + ".join("x".join(D.NAMES[j] for j in t) for t in terms)}
for k in ("own", "discovered"):
    a, b = np.array(out[k][0]), np.array(out[k][-1]); print(k, round(float(np.linalg.norm(b.mean(0) - a.mean(0))), 2))
print(out["law"]); json.dump(out, open("/private/tmp/claude-501/s/434937024989/scratchpad/vizmj.json", "w"))
