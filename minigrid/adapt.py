"""How fast does each learner absorb a NEW law? Train on UnlockLocalDist (40k, 4 colours) + K steps of KeyCorridor
(where ordinary closed/open doors are toggled, never seen in training). Test on fresh KeyCorridor transitions."""
import sys
from multiprocessing import Pool
import numpy as np
import collect as M
import generalize as G
import equal_input as E

def run(args):
    seed, K = args
    X, Y = M.collect("BabyAI-UnlockLocalDist-v0", 20000, seed); tr = ~G.uses_test_colour(X); X, Y = X[tr], Y[tr]
    if K:
        Xk, Yk = M.collect("BabyAI-KeyCorridorS3R3-v0", K, 90_000 + seed); X, Y = np.concatenate([X, Xk]), np.concatenate([Y, Yk])
    Xt, Yt = M.collect("BabyAI-KeyCorridorS3R3-v0", 10000, 70_000 + seed)
    door = (Xt[:, M.FEATS.index("front_type")] == 4) & (Xt[:, M.FEATS.index("action")] == 5)
    D = Y.shape[1]
    Pr = np.stack([G.apply_rules(G.fit_rules(X, Y[:, j], G.SELF_OF[j], True), Xt, G.SELF_OF[j]) for j in range(D)], 1)
    return {"rules": ((Pr == Yt).all(1).mean(), (Pr == Yt).all(1)[door].mean())}

if __name__ == "__main__":
    seeds = [31, 32]
    for K in (500, 2000):
        with Pool(2) as p:
            rows = p.map(run, [(s, K) for s in seeds])
        print(f"K={K:>5} KeyCorridor steps: " + "  ".join(
            f"{k} {np.mean([r[k][0] for r in rows]):.3f} (door toggles {np.mean([r[k][1] for r in rows]):.3f})" for k in ("rules",)))
