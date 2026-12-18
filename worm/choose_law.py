"""Can the agent choose its own law (factorisation) by held-out prediction error? For each seed/budget: fit full / boundary /
perjoint reward laws on 80% of the shared babbling, score mean squared error on the other 20%. Report the pick and whether the
picked law is also the one that crawls best."""
import os, sys, numpy as np
os.environ["CURIOUS"] = "1"
import linked_factored as LF, linked as Lk
from collections import Counter

def design(rows, who, fact):
    LF.FACT = fact
    J, K = (Lk.A_J, Lk.B_J) if who == 0 else (Lk.B_J, Lk.A_J)
    jo = [j if j < 3 else j - 1 for j in J]; ko = [j if j < 3 else j - 1 for j in K]; bnd = ko[0] if who == 0 else ko[-1]
    NF = {"full": 1500, "boundary": 780, "perjoint": 180}[fact]
    S = np.array([r[0] for r in rows]); A = np.array([r[1] for r in rows]); X = np.zeros((len(rows), NF))
    for a in range(6):
        m = np.where(A == a)[0]; Sm = S[m]
        fs = ([LF.own_ix(Sm[:, jo]) * 6 + a, 750 + LF.own_ix(Sm[:, ko]) * 6 + a] if fact == "full" else
              [LF.own_ix(Sm[:, jo]) * 6 + a, 750 + (Sm[:, bnd] + 2) * 6 + a] if fact == "boundary" else
              [(k * 5 + Sm[:, k] + 2) * 6 + a for k in range(6)])
        for f in fs: X[m, f] = 1
    return X, np.array([r[2] for r in rows])

budget = int(sys.argv[1]); picks = Counter()
for seed in range(8):
    rng = np.random.default_rng(seed); w = Lk.linked(seed); recs = []; tried = Counter()
    for t in range(budget):
        who = t % 2; J = Lk.A_J if who == 0 else Lk.B_J; s0 = tuple(w.angles)
        c = [tried[(s0, who, x)] for x in Lk.ACTS]; b = [x for x, v in zip(Lk.ACTS, c) if v == min(c)]
        a = b[rng.integers(len(b))]; tried[(s0, who, a)] += 1
        p0 = w.pts.copy(); w.act(J[a[0]], a[1]); recs.append((who, s0, a, tuple(w.angles), Lk.axis_disp(p0, w.pts)))
    err = {}
    for fact in ("full", "boundary", "perjoint"):
        e = []
        for who in (0, 1):
            rows = [(np.array(s0)[LF.DROP], Lk.ACTS.index(a), r) for wh, s0, a, s1, r in recs if wh == who]
            X, y = design(rows, who, fact); n = int(0.8 * len(y))
            coef = np.linalg.lstsq(X[:n], y[:n], rcond=None)[0]; e.append(np.mean((X[n:] @ coef - y[n:]) ** 2))
        err[fact] = float(np.mean(e))
    pick = min(err, key=err.get); picks[pick] += 1
    print(f"seed {seed}: held-out error " + ", ".join(f"{k} {v:.4f}" for k, v in err.items()) + f" -> picks {pick}")
print(f"budget {budget}: picks {dict(picks)}")
