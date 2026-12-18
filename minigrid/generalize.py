"""Do learned laws generalise to UNSEEN COLOURS on a standard BabyAI level (UnlockLocalDist, distractor keys)?
Train only on transitions whose objects are red/green/blue/purple; test on transitions involving yellow/grey.
Learners: Occam rule-list (+ optional relational conditions 'column A == column B', chosen only if they shorten the
description), the same rule-list without relations, ID3 tree, MLP, 1-NN, lookup table.
Key case: toggling a locked door: it opens iff the carried key has the door's colour."""
import itertools
import sys
from multiprocessing import Pool
import numpy as np
import torch
import collect as M

F, TG = M.FEATS, M.TARGETS
COL = [F.index(c) for c in F if c.endswith("colour")]
import os
KIND = {"type": [F.index(c) for c in F if c.endswith("_type")], "colour": COL, "state": [F.index(c) for c in F if c.endswith("_state")]}
if os.environ.get("REL", "colour") == "kind":   # relations between ALL same-kind attribute pairs (types, colours, states)
    REL_PAIRS = [p for cols in KIND.values() for p in itertools.combinations(cols, 2)]
else:
    REL_PAIRS = list(itertools.combinations(COL, 2))
COND_COST = float(os.environ.get("COND_COST", 2))   # description cost of one condition, in units of explained examples
TRAIN_COLOURS, TEST_COLOURS = {0, 1, 2, 3}, {4, 5}
SELF_OF = {0: F.index("front_type"), 1: F.index("front_colour"), 2: F.index("front_state"),
           3: F.index("carry_type"), 4: F.index("carry_colour")}


def uses_test_colour(X):
    objs = []
    for c in ("front", "front2", "left", "right"):
        t, col = X[:, F.index(c + "_type")], X[:, F.index(c + "_colour")]
        objs.append(((t >= 4) & np.isin(col, list(TEST_COLOURS))))     # objects (not empty/wall/floor)
    carry = (X[:, F.index("carry_type")] > 0) & np.isin(X[:, F.index("carry_colour")], list(TEST_COLOURS))
    return np.any(objs, 0) | carry


def fit_rules(X, y, self_col, relations, max_rules=40):
    n, D = X.shape
    conds = [("eq", c, v) for c in range(D) for v in np.unique(X[:, c])]
    if relations:
        conds += [("same", a, b) for a, b in REL_PAIRS] + [("diff", a, b) for a, b in REL_PAIRS]
    def mask(cd):
        k, a, b = cd
        return X[:, a] == b if k == "eq" else (X[:, a] == X[:, b]) if k == "same" else (X[:, a] != X[:, b])
    Mx = np.stack([mask(cd) for cd in conds], 1)
    cand = [(i,) for i in range(len(conds))] + list(itertools.combinations(range(len(conds)), 2))
    if relations:   # 3-condition laws of the form: action == a  &  <any condition>  &  <relation>
        A = F.index("action")
        act = [i for i, c in enumerate(conds) if c[0] == "eq" and c[1] == A]
        rel = [i for i, c in enumerate(conds) if c[0] != "eq"]
        cand += [(a, j, r) for a in act for j in range(len(conds)) if j not in (a,) and j not in rel for r in rel]
    vals = sorted(set(y.tolist()) | set(range(12)))
    outs = [("const", v) for v in vals] + [("copy", c) for c in range(D)]
    ok = np.stack([y == v for v in vals] + [y == X[:, c] for c in range(D)], 1)
    pred_ok = ok[:, len(vals) + self_col].copy()
    covered, rules = np.zeros(n, bool), []
    while not pred_ok.all() and len(rules) < max_rules:
        best, wrong = None, ~pred_ok
        for p in cand:
            m = Mx[:, p].all(1) & ~covered
            fix = (wrong & m).sum()
            if fix == 0 or (best and fix < best[0][0]):
                continue
            ex = ok[m].all(0)
            if not ex.any():
                continue
            # description length: each rule costs ~ its conditions; a rule that replaces several colour-specific
            # rules wins because it fixes their points at once
            score = (fix - COND_COST * len(p), -len(p))
            if best is None or score > best[0]:
                best = (score, p, int(np.flatnonzero(ex)[0]), m)
        if best is None or best[0][0] <= 0:                # a rule must pay for its own description
            break
        _, p, o, m = best
        rules.append(([conds[i] for i in p], outs[o]))
        covered |= m; pred_ok[m] = True
    return rules


def apply_rules(rules, X, self_col):
    out, done = X[:, self_col].copy(), np.zeros(len(X), bool)
    for cs, (kind, v) in rules:
        m = ~done
        for k, a, b in cs:
            m &= (X[:, a] == b) if k == "eq" else (X[:, a] == X[:, b]) if k == "same" else (X[:, a] != X[:, b])
        out[m] = v if kind == "const" else X[m, v]
        done |= m
    return out


def fit_tree(X, y, feats=None, depth=0):
    feats = list(range(X.shape[1])) if feats is None else feats
    maj = int(np.bincount(y).argmax())
    if len(set(y.tolist())) == 1 or not feats or depth > 8:
        return maj
    def H(v):
        p = np.bincount(v) / len(v); p = p[p > 0]; return -(p * np.log2(p)).sum()
    best = min(feats, key=lambda f: sum((X[:, f] == v).mean() * H(y[X[:, f] == v]) for v in np.unique(X[:, f])))
    return (best, maj, {int(v): fit_tree(X[X[:, best] == v], y[X[:, best] == v], [f for f in feats if f != best], depth + 1)
                        for v in np.unique(X[:, best])})


def apply_tree(node, x):
    while isinstance(node, tuple):
        f, maj, kids = node
        node = kids.get(int(x[f]), maj)
    return node


def onehot(X, maxv=16):
    return np.concatenate([np.eye(maxv)[X[:, c].clip(0, maxv - 1)] for c in range(X.shape[1])], 1)


def fit_mlp(X, Y, seed):
    torch.manual_seed(seed)
    net = torch.nn.Sequential(torch.nn.Linear(16 * X.shape[1], 128), torch.nn.ReLU(), torch.nn.Linear(128, 16 * Y.shape[1]))
    opt = torch.optim.Adam(net.parameters(), 3e-3)
    xt, yt = torch.tensor(onehot(X), dtype=torch.float32), torch.tensor(Y.clip(0, 15))
    for _ in range(1500):
        out = net(xt).view(-1, Y.shape[1], 16)
        loss = torch.nn.functional.cross_entropy(out.reshape(-1, 16), yt.reshape(-1))
        opt.zero_grad(); loss.backward(); opt.step()
    return net


def run(args):
    seed, n = args
    X, Y = M.collect("BabyAI-UnlockLocalDist-v0", n, seed)
    tr = ~uses_test_colour(X)
    Xtr, Ytr = X[tr], Y[tr]
    Xte, Yte = M.collect("BabyAI-UnlockLocalDist-v0", 40000, 10_000 + seed)
    unseen = uses_test_colour(Xte)
    i = F.index
    unlock = (Xte[:, i("action")] == 5) & (Xte[:, i("front_type")] == 4) & (Xte[:, i("front_state")] == 2) & (Xte[:, i("carry_type")] == 5)
    preds = {}
    for name, rel in (("rules+relations", True), ("rules", False)):
        rs = [fit_rules(Xtr, Ytr[:, j], SELF_OF[j], rel) for j in range(Y.shape[1])]
        preds[name] = np.stack([apply_rules(rs[j], Xte, SELF_OF[j]) for j in range(Y.shape[1])], 1)
        if name == "rules+relations":
            rel_rules = [r for rl in rs for r in rl if any(c[0] != "eq" for c in r[0])]
    trees = [fit_tree(Xtr, Ytr[:, j]) for j in range(Y.shape[1])]
    preds["tree"] = np.array([[apply_tree(trees[j], x) for j in range(Y.shape[1])] for x in Xte])
    net = fit_mlp(Xtr, Ytr, seed)
    with torch.no_grad():
        preds["mlp"] = net(torch.tensor(onehot(Xte), dtype=torch.float32)).view(-1, Y.shape[1], 16).argmax(2).numpy()
    uq, idx = np.unique(Xtr, axis=0, return_index=True)
    out = np.empty_like(Yte)
    for s in range(0, len(Xte), 4000):
        d = (Xte[s:s + 4000, None, :] != uq[None]).sum(2); out[s:s + 4000] = Ytr[idx][d.argmin(1)]
    preds["1nn"] = out
    row = dict(seed=seed, n=n, n_train=int(tr.sum()), n_unseen=int(unseen.sum()), n_unlock_unseen=int((unlock & unseen).sum()),
               relational_rules=[str(r) for r in rel_rules][:4])
    for k, p in preds.items():
        ok = (p == Yte).all(1)
        row[k] = (float(ok[~unseen].mean()), float(ok[unseen].mean()),
                  float(ok[unlock & unseen].mean()) if (unlock & unseen).any() else float("nan"))
    return row


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")] if len(sys.argv) > 1 else [0, 1, 2, 3]
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 40000
    with Pool(len(seeds)) as p:
        rows = p.map(run, [(s, n) for s in seeds])
    print(f"train transitions (seen colours only) ~{np.mean([r['n_train'] for r in rows]):.0f}; unseen-colour test ~{np.mean([r['n_unseen'] for r in rows]):.0f}; "
          f"unlock attempts with unseen colours ~{np.mean([r['n_unlock_unseen'] for r in rows]):.0f}")
    print(f"{'learner':>16} {'seen colours':>13} {'UNSEEN colours':>15} {'unlock, unseen':>15}")
    for k in ("rules+relations", "rules", "tree", "mlp", "1nn"):
        a = np.array([r[k] for r in rows])
        print(f"{k:>16} {np.nanmean(a[:, 0]):>13.3f} {np.nanmean(a[:, 1]):>15.3f} {np.nanmean(a[:, 2]):>15.3f}")
    print("relational rules found (seed 0):", rows[0]["relational_rules"])
