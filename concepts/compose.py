"""Round 9: do laws generalise to combinations never seen in training?

Key/door world; the hidden 'carrying a key' value h is GIVEN (only generalisation is tested).
Inputs (all learners): the 3 active cells (self, ahead-1, ahead-2) + h. Outputs: next value of the 3 cells.
Training leaves out these (ahead-1, ahead-2) combinations entirely:
    door with box behind, door with gem behind, box with key behind.
What the world does there (written down before running):
    door+box / door+gem: blocked if h = 0; if h = 1 the agent walks through and the thing behind is untouched.
    box+key: the box is blocked (keys are not pushable-into), nothing changes.
Learners:
  rules  - Occam rule list (NEW): default "cell unchanged"; greedily add the exception rule that fixes the
           most remaining errors, where a rule is "if <=2 conditions (cell == value) then output = constant or
           copy of a cell", and a rule must be exact on everything it covers. Fewest, most general rules.
  table  - lookup table over all 4 inputs (the current law form); unseen -> unchanged
  tree   - ID3 decision tree (multi-way splits, majority fallback for unseen values)
  mlp    - small neural net on one-hot inputs
  1nn    - nearest neighbour (Hamming)
"""
import itertools
import sys
from multiprocessing import Pool
import numpy as np
import torch
import concept as C

COLS = [C.CENTER, C.AHEAD1, C.AHEAD2]
HELD = {(C.DOOR, C.BOX), (C.DOOR, C.GEM), (C.BOX, C.KEY)}
DENSE = (0.30, 0.08, 0.14, 0.08, 0.06, 0.17, 0.17)


def dataset(seed, n, probs=None):
    orig = C.random_world
    if probs:
        C.random_world = lambda r: orig(r, probs=probs)
    try:
        data = C.collect(np.random.default_rng(seed), n)
    finally:
        C.random_world = orig
    X, Y, _, _ = C.featurize(data)
    h = np.array([d["has_key"] for d in data])
    Xi = np.stack([X[:, c] for c in COLS] + [h], 1)          # self, ahead1, ahead2, h
    Yo = np.stack([Y[:, c] for c in COLS], 1)
    held = np.array([(a, b) in HELD for a, b in zip(Xi[:, 1], Xi[:, 2])])
    return Xi, Yo, held


# ----------------------------------------------------------------------------- rule learner
def fit_rules(X, y, self_col, max_rules=30):
    n, D = X.shape
    conds = [(c, v) for c in range(D) for v in np.unique(X[:, c])]
    M = np.stack([X[:, c] == v for c, v in conds], 1)
    cand = [(i,) for i in range(len(conds))] + [p for p in itertools.combinations(range(len(conds)), 2)
                                               if conds[p[0]][0] != conds[p[1]][0]]
    outs = [("const", v) for v in range(C.T)] + [("copy", c) for c in range(D)]
    ok = np.stack([y == v for v in range(C.T)] + [y == X[:, c] for c in range(D)], 1)   # n x outs
    pred_ok = ok[:, C.T + self_col].copy()                 # default: unchanged
    covered = np.zeros(n, bool)
    rules = []
    for _ in range(max_rules):
        best = None
        for p in cand:
            m = M[:, p].all(1) & ~covered
            if not m.any():
                continue
            fix_base = (~pred_ok & m).sum()
            if fix_base == 0:
                continue
            exact = ok[m].all(0)                           # outputs right on everything covered
            if not exact.any():
                continue
            o = int(np.flatnonzero(exact)[0])
            score = (fix_base, -len(p))
            if best is None or score > best[0]:
                best = (score, p, o, m)
        if best is None:
            break
        _, p, o, m = best
        rules.append(([conds[i] for i in p], outs[o]))
        covered |= m
        pred_ok[m] = True
    return rules


def apply_rules(rules, X, self_col):
    out = X[:, self_col].copy()
    done = np.zeros(len(X), bool)
    for cs, (kind, v) in rules:
        m = ~done
        for c, val in cs:
            m &= X[:, c] == val
        out[m] = v if kind == "const" else X[m, v]
        done |= m
    return out


# ----------------------------------------------------------------------------- baselines
def fit_table(X, y):
    keys = X @ (16 ** np.arange(X.shape[1]))
    t = {}
    for k, v in zip(keys.tolist(), y.tolist()):
        t.setdefault(k, []).append(v)
    return {k: max(set(v), key=v.count) for k, v in t.items()}


def apply_table(t, X, self_col):
    keys = X @ (16 ** np.arange(X.shape[1]))
    return np.array([t.get(k, X[i, self_col]) for i, k in enumerate(keys.tolist())])


def fit_tree(X, y, feats=None, depth=0):
    feats = list(range(X.shape[1])) if feats is None else feats
    maj = int(np.bincount(y, minlength=C.T).argmax())
    if len(set(y.tolist())) == 1 or not feats or depth > 6:
        return maj

    def H(v):
        p = np.bincount(v, minlength=C.T) / len(v)
        p = p[p > 0]
        return -(p * np.log2(p)).sum()
    best = min(feats, key=lambda f: sum((X[:, f] == v).mean() * H(y[X[:, f] == v]) for v in np.unique(X[:, f])))
    rest = [f for f in feats if f != best]
    return (best, maj, {int(v): fit_tree(X[X[:, best] == v], y[X[:, best] == v], rest, depth + 1)
                        for v in np.unique(X[:, best])})


def apply_tree(node, x):
    while isinstance(node, tuple):
        f, maj, kids = node
        node = kids.get(int(x[f]), maj)
    return node


def onehot(X):
    return np.concatenate([np.eye(C.T)[X[:, c]] if c < 3 else X[:, c:c + 1] for c in range(X.shape[1])], 1)


def fit_mlp(X, Y, seed):
    torch.manual_seed(seed)
    net = torch.nn.Sequential(torch.nn.Linear(3 * C.T + 1, 64), torch.nn.ReLU(), torch.nn.Linear(64, 3 * C.T))
    opt = torch.optim.Adam(net.parameters(), 3e-3)
    xt, yt = torch.tensor(onehot(X), dtype=torch.float32), torch.tensor(Y)
    for _ in range(1500):
        out = net(xt).view(-1, 3, C.T)
        loss = torch.nn.functional.cross_entropy(out.reshape(-1, C.T), yt.reshape(-1))
        opt.zero_grad(); loss.backward(); opt.step()
    return net


def run(args):
    seed, n = args
    Xtr, Ytr, held_tr = dataset(seed, n)
    Xtr, Ytr = Xtr[~held_tr], Ytr[~held_tr]                       # never see the held-out combinations
    Xte, Yte, held_te = dataset(10_000 + seed, 20000, probs=DENSE)
    preds = {}
    rules = [fit_rules(Xtr, Ytr[:, j], j) for j in range(3)]
    preds["rules"] = np.stack([apply_rules(rules[j], Xte, j) for j in range(3)], 1)
    preds["table"] = np.stack([apply_table(fit_table(Xtr, Ytr[:, j]), Xte, j) for j in range(3)], 1)
    trees = [fit_tree(Xtr, Ytr[:, j]) for j in range(3)]
    preds["tree"] = np.array([[apply_tree(trees[j], x) for j in range(3)] for x in Xte])
    net = fit_mlp(Xtr, Ytr, seed)
    with torch.no_grad():
        preds["mlp"] = net(torch.tensor(onehot(Xte), dtype=torch.float32)).view(-1, 3, C.T).argmax(2).numpy()
    # 1-NN by Hamming distance over the 4 inputs (ties -> first)
    uniq, idx = np.unique(Xtr, axis=0, return_index=True)
    lab = Ytr[idx]
    d = (Xte[:, None, :] != uniq[None, :, :]).sum(2)
    preds["1nn"] = lab[d.argmin(1)]
    row = dict(seed=seed, n=n, n_rules=sum(len(r) for r in rules))
    for k, p in preds.items():
        ok = (p == Yte).all(1)
        row[k] = (float(ok[~held_te].mean()), float(ok[held_te].mean()))
    row["held_n"] = int(held_te.sum())
    if seed == 400 and n == 2000:
        row["rules_text"] = [[f"{' & '.join(f'{['self','a1','a2','h'][c]}={C.NAMES[v] if c < 3 else v}' for c, v in cs)}"
                              f" -> {kind} {C.NAMES[v] if kind == 'const' else ['self','a1','a2','h'][v]}"
                              for cs, (kind, v) in r] for r in rules]
    return row


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")] if len(sys.argv) > 1 else list(range(400, 408))
    sizes = [int(s) for s in sys.argv[2].split(",")] if len(sys.argv) > 2 else [1000, 2000]
    with Pool(8) as p:
        rows = p.map(run, [(s, n) for n in sizes for s in seeds])
    print(f"held-out test steps per seed: ~{np.mean([r['held_n'] for r in rows]):.0f}")
    print(f"{'N':>5} {'learner':>6} {'seen combos':>12} {'UNSEEN combos':>14}")
    for n in sizes:
        rs = [r for r in rows if r["n"] == n]
        for k in ("rules", "table", "tree", "mlp", "1nn"):
            print(f"{n:>5} {k:>6} {np.mean([r[k][0] for r in rs]):>12.3f} {np.mean([r[k][1] for r in rs]):>14.3f}"
                  f"   (min unseen {min(r[k][1] for r in rs):.3f})")
        print(f"      rules per learner (3 outputs): {np.mean([r['n_rules'] for r in rs]):.1f}")
    for r in rows:
        if "rules_text" in r:
            for name, rl in zip(("self", "ahead-1", "ahead-2"), r["rules_text"]):
                print(f"  {name}: default unchanged; " + " | ".join(rl))
