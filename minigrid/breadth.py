"""Breadth (Director step 3): train ONCE on BabyAI-UnlockLocalDist with 4 colours, freeze, and test next-step prediction on
OTHER standard levels (new layouts, all colours, balls/boxes). Learners get equal inputs (REL=kind relation bits).
Reports exact-match accuracy of (next front cell, next carried) on all transitions and on 'interaction' transitions
(pickup/drop/toggle), where the laws matter."""
import os, sys
from multiprocessing import Pool
import numpy as np
import collect as M
import generalize as G
import equal_input as E

TARGETS = ["BabyAI-UnlockLocalDist-v0", "MiniGrid-DoorKey-8x8-v0", "BabyAI-UnlockPickupDist-v0",
           "BabyAI-BlockedUnlockPickup-v0", "BabyAI-KeyCorridorS3R3-v0", "BabyAI-UnlockToUnlock-v0"]


def run(seed):
    X, Y = M.collect("BabyAI-UnlockLocalDist-v0", 40000, seed)
    tr = ~G.uses_test_colour(X); Xtr, Ytr = X[tr], Y[tr]
    D = Y.shape[1]
    rules = [G.fit_rules(Xtr, Ytr[:, j], G.SELF_OF[j], True) for j in range(D)]
    trees = [G.fit_tree(E.aug(Xtr), Ytr[:, j]) for j in range(D)]
    mlps = [E.fit_mlp_aug(Xtr, Ytr[:, j], seed) for j in range(D)]
    preds = {"rules": lambda Q: np.stack([G.apply_rules(rules[j], Q, G.SELF_OF[j]) for j in range(D)], 1),
             "tree": lambda Q: np.stack([[G.apply_tree(trees[j], q) for q in E.aug(Q)] for j in range(D)], 1),
             "mlp": lambda Q: np.stack([mlps[j](Q) for j in range(D)], 1)}
    out = {}
    for env in TARGETS:
        Xt, Yt = M.collect(env, 10000, 70_000 + seed)
        inter = np.isin(Xt[:, M.FEATS.index("action")], [3, 4, 5])
        for k, f in preds.items():
            ok = (f(Xt) == Yt).all(1)
            out[(env, k)] = (ok.mean(), ok[inter].mean())
    return out


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]
    with Pool(len(seeds)) as p:
        rows = p.map(run, seeds)
    print(f"{'level (trained only on UnlockLocalDist, 4 colours)':<34} {'rules':>13} {'tree+rel':>13} {'mlp+rel':>13}   [all / interactions]")
    for env in TARGETS:
        cells = []
        for k in ("rules", "tree", "mlp"):
            a = np.array([r[(env, k)] for r in rows])
            cells.append(f"{a[:, 0].mean():.3f}/{a[:, 1].mean():.3f}")
        print(f"{env:<34} " + " ".join(f"{c:>13}" for c in cells))
