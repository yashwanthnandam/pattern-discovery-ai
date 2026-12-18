"""Round 20/25 transfer test, but from PIXELS. Train on seen colours only; test on unseen-colour transitions and on unlock attempts
with unseen colours. Learners: rules (+relations), tree and MLP with equal relation bits. Subsets defined from symbolic labels only."""
import os, sys
from multiprocessing import Pool
import numpy as np
import pcollect as PC
import generalize as G
import equal_input as E
import collect as M

def run(seed):
    n = int(os.environ.get("NSTEPS", 20000))
    Xp, Yp, Xs, Ys = PC.collect("BabyAI-UnlockLocalDist-v0", n, seed)
    tr = ~G.uses_test_colour(Xs)
    Xpt, Ypt, Xst, Yst = PC.collect("BabyAI-UnlockLocalDist-v0", 20000, 10_000 + seed)
    unseen = G.uses_test_colour(Xst); i = M.FEATS.index
    unlock = (Xst[:, i("action")] == 5) & (Xst[:, i("front_type")] == 4) & (Xst[:, i("front_state")] == 2) & (Xst[:, i("carry_type")] == 5)
    D = Yp.shape[1]; res = {}
    rs = [G.fit_rules(Xp[tr], Yp[tr][:, j], G.SELF_OF[j], True) for j in range(D)]
    P = np.stack([G.apply_rules(rs[j], Xpt, G.SELF_OF[j]) for j in range(D)], 1); res["rules"] = P
    ts = [G.fit_tree(E.aug(Xp[tr]), Yp[tr][:, j]) for j in range(D)]
    A = E.aug(Xpt); res["tree"] = np.stack([[G.apply_tree(t, q) for q in A] for t in ts], 1)
    ms = [E.fit_mlp_aug(Xp[tr], Yp[tr][:, j], seed) for j in range(D)]; res["mlp"] = np.stack([m(Xpt) for m in ms], 1)
    # perception check: does perceived carry agree with the true carry?
    carry_ok = float(((Ypt[:, 3] != 0) == (Yst[:, 3] != 0)).mean())
    out = {k: ((p == Ypt).all(1)[~unseen].mean(), (p == Ypt).all(1)[unseen].mean(), (p == Ypt).all(1)[unlock & unseen].mean()) for k, p in res.items()}
    out["carry_ok"] = carry_ok; out["n_unlock"] = int((unlock & unseen).sum())
    return out

if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]
    with Pool(len(seeds)) as p:
        rows = p.map(run, seeds)
    print(f"perceived-carry agrees with truth {np.mean([r['carry_ok'] for r in rows]):.3f}; unlock attempts with unseen colours ~{np.mean([r['n_unlock'] for r in rows]):.0f}/seed")
    print(f"{'learner (from pixels)':>22} {'seen':>7} {'UNSEEN':>8} {'unlock, unseen':>15}")
    for k in ("rules", "tree", "mlp"):
        a = np.array([r[k] for r in rows]); print(f"{k:>22} {a[:,0].mean():>7.3f} {a[:,1].mean():>8.3f} {np.nanmean(a[:,2]):>15.3f}")
