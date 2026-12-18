"""Fairness check (Director): give the tree and the MLP the SAME relational inputs the rule-list may use:
for every pair of colour columns, a bit 'same colour' (the 'different' bit is its complement). Re-run the key-choice test."""
import itertools, os, sys
from multiprocessing import Pool
import numpy as np
import torch
import collect as M
import generalize as G
import choose_key as C

PAIRS = list(itertools.combinations(G.COL, 2))


def aug(X):
    return np.concatenate([X, np.stack([(X[:, a] == X[:, b]).astype(int) for a, b in PAIRS], 1)], 1)


def fit_mlp_aug(X, y, seed, hidden=128):
    torch.manual_seed(seed)
    feats = lambda Z: np.concatenate([G.onehot(Z), aug(Z)[:, Z.shape[1]:]], 1)
    xt = torch.tensor(feats(X), dtype=torch.float32); yt = torch.tensor(y.clip(0, 15))
    net = torch.nn.Sequential(torch.nn.Linear(xt.shape[1], hidden), torch.nn.ReLU(), torch.nn.Linear(hidden, 16))
    opt = torch.optim.Adam(net.parameters(), 3e-3)
    for _ in range(1500):
        loss = torch.nn.functional.cross_entropy(net(xt), yt); opt.zero_grad(); loss.backward(); opt.step()
    def f(Q):
        with torch.no_grad():
            return net(torch.tensor(feats(Q), dtype=torch.float32)).argmax(1).numpy()
    return f


def run(seed):
    n = int(os.environ.get("NSTEPS", 40000))
    X, Y = M.collect("BabyAI-UnlockLocalDist-v0", n, seed)
    tr = ~G.uses_test_colour(X); Xtr, ytr = X[tr], Y[tr][:, 2]
    r = G.fit_rules(Xtr, ytr, G.SELF_OF[2], True)
    t = G.fit_tree(aug(Xtr), ytr)
    models = {"rules+relations": lambda Q: G.apply_rules(r, Q, G.SELF_OF[2]),
              "tree+relation bits": lambda Q: np.array([G.apply_tree(t, q) for q in aug(Q)]),
              "mlp+relation bits": fit_mlp_aug(Xtr, ytr, seed)}
    rng = np.random.default_rng(seed); eps = C.episodes(200, 50_000 + seed); res = {}
    for name, f in models.items():
        ok = 0
        for d, keys in eps:
            opens = [k for k, s in zip(keys, f(C.query_rows(d, keys))) if s == 0]
            ok += int(rng.choice(opens if opens else keys) == d)
        res[name] = ok / len(eps)
    return res


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]
    with Pool(len(seeds)) as p:
        rows = p.map(run, seeds)
    for k in rows[0]:
        print(f"{k:>20}: right key {np.mean([r[k] for r in rows]):.3f}  per seed {[round(r[k], 2) for r in rows]}")
