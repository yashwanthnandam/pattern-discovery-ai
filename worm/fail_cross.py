"""Diagnose the 40%-failure collapse: learn with failure rate FT, execute (final 200-turn test) with failure rate FE.
Laws own / hand / discovered (search runs at the learning failure rate). Seeds 620-627, 5k."""
import os, numpy as np
from multiprocessing import Pool
import mj_law as M, discover_law as D, linked as Lk
FT, FE = float(os.environ["FT"]), float(os.environ["FE"])
NOW = {"f": FT}
def mk(seed):
    w = M.MjWorm(n=9, seed=seed, noise=0.0, fail=NOW["f"]); w.motor_to_joint = np.arange(7); return w
Lk.linked = mk
def go(seed):
    D.FROM_SOLO = True; D.DRIVE, D.REPS = 60, 1; NOW["f"] = FT
    recs = D.babble(seed, 5000); _b = D.babble; D.babble = lambda sd, n: recs[:n] if n <= len(recs) else _b(sd, n)
    pols = {"own": D.policy(recs, [(0, 1, 2)]), "hand": D.policy(recs, [(0, 1, 2), (3,)])}
    terms, _, _ = D.search(seed, "testdrive", budget=5000, babble_n=4000); pols["disc"] = D.policy(recs[:4000], terms)
    NOW["f"] = FE
    return {k: D.drive(p, seed, 200, 99) for k, p in pols.items()}
if __name__ == "__main__":
    with Pool(8) as p: out = p.map(go, range(620, 628))
    print(f"learn fail {FT} / execute fail {FE}: " + "  ".join(f"{k} {np.mean([o[k] for o in out]):.2f}" for k in ("own", "hand", "disc")))
