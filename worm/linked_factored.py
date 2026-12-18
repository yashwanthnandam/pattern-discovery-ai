"""Central learner for the linked 6-joint body that GENERALISES across postures: reward = additive (own-half posture x action)
+ (partner-half posture x action) terms, fit by least squares on the shared babbling. Transition law: the commanded joint moves
one step (clipped), the others stay (the obvious law; servo failures ignored). Vectorised value iteration over all
2 x 15625 states. Compared on the same seeds to (a) solo gaits and (b) independent learners from linked.py."""
import os, sys, itertools
import numpy as np
from collections import Counter
import linked as Lk
FACT = os.environ.get('FACT', 'full')

P = np.array(list(itertools.product(range(-2, 3), repeat=6)))           # 15625 postures
DROP = [0, 1, 2, 4, 5, 6]                                                  # remove the rigid connector joint
IDX = lambda s: int(np.dot(np.array(s)[DROP] + 2, 5 ** np.arange(5, -1, -1)))
own_ix = lambda s3: np.dot(s3 + 2, [25, 5, 1])                            # 0..124


def central_factored(recs):
    R = np.zeros((2, len(P), 6)); nxt = np.zeros((2, len(P), 6), int)
    for who in (0, 1):
        J, K = (Lk.A_J, Lk.B_J) if who == 0 else (Lk.B_J, Lk.A_J)
        jo = [j if j < 3 else j - 1 for j in J]; ko = [j if j < 3 else j - 1 for j in K]   # positions in the 6-tuple
        rows = [(np.array(s0)[DROP], Lk.ACTS.index(a), r) for wh, s0, a, s1, r in recs if wh == who]
        bnd = ko[0] if who == 0 else ko[-1]                    # partner joint next to the connector
        def feats(S, a):                                       # S: (N,6) postures -> list of (N,) feature indices
            if FACT == "full":
                return [own_ix(S[:, jo]) * 6 + a, 750 + own_ix(S[:, ko]) * 6 + a]
            if FACT == "boundary":
                return [own_ix(S[:, jo]) * 6 + a, 750 + (S[:, bnd] + 2) * 6 + a]
            return [(k * 5 + S[:, k] + 2) * 6 + a for k in range(6)]            # perjoint
        NF = {"full": 1500, "boundary": 780, "perjoint": 180}[FACT]
        S = np.array([r[0] for r in rows]); acts_ = np.array([r[1] for r in rows]); y = np.array([r[2] for r in rows])
        X = np.zeros((len(rows), NF))
        for a in range(6):
            m = acts_ == a
            for f in feats(S[m], a):
                X[np.where(m)[0], f] = 1
        coef = np.linalg.lstsq(X, y, rcond=None)[0]
        for a in range(6):
            R[who, :, a] = sum(coef[f] for f in feats(P, a))
            j, sg = Lk.ACTS[a]; Q = P.copy(); Q[:, jo[j]] = np.clip(Q[:, jo[j]] + sg, -2, 2)
            nxt[who, :, a] = np.dot(Q + 2, 5 ** np.arange(5, -1, -1))
    V = np.zeros((2, len(P)))
    for _ in range(300):
        V2 = np.stack([(R[w] + V[1 - w][nxt[w]]).max(1) for w in (0, 1)]); V = V2 - V2[0, 0]
    best = np.stack([(R[w] + V[1 - w][nxt[w]]).argmax(1) for w in (0, 1)])
    return lambda s6, who: Lk.ACTS[best[who, IDX(s6)]]


if __name__ == "__main__":
    budget, n = int(sys.argv[1]), int(sys.argv[2])
    import linked
    orig_run = linked.run
    res = {"factored central": [], "(b) independent": [], "(a) solo gaits": []}
    for seed in range(n):
        # reproduce the shared babbling exactly as linked.run does, by capturing recs
        captured = {}
        def fit_hook(records, _f=linked.fit):
            return _f(records)
        rng = np.random.default_rng(seed); w = linked.linked(seed); recs = []; tried = Counter()
        for t in range(budget):
            who = t % 2; J = Lk.A_J if who == 0 else Lk.B_J; s0 = tuple(w.angles)
            if Lk.CURIOUS:
                c = [tried[(s0, who, x)] for x in Lk.ACTS]; bestx = [x for x, v in zip(Lk.ACTS, c) if v == min(c)]
                a = bestx[rng.integers(len(bestx))]; tried[(s0, who, a)] += 1
            else:
                a = Lk.ACTS[rng.integers(6)]
            p0 = w.pts.copy(); w.act(J[a[0]], a[1]); recs.append((who, s0, a, tuple(w.angles), Lk.axis_disp(p0, w.pts)))
        pol = central_factored(recs)
        w = linked.linked(seed); w.rng = np.random.default_rng(99); p0 = w.pts.copy()
        for t in range(200):
            who = t % 2; a = pol(tuple(w.angles), who); w.act((Lk.A_J if who == 0 else Lk.B_J)[a[0]], a[1])
        res["factored central"].append(float(np.linalg.norm(w.pts.mean(0) - p0.mean(0))))
        r = orig_run(seed, budget); res["(b) independent"].append(r["b"]); res["(a) solo gaits"].append(r["a"])
    print(f"budget {budget}, curious={Lk.CURIOUS}, factorisation={FACT}, {n} seeds")
    for k, v in res.items():
        print(f"  {k:>18}: {np.mean(v):6.2f}  {np.round(v, 1).tolist()}")
