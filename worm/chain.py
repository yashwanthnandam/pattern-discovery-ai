"""Curriculum test: chains of N worms (toy physics, 20% servo failures, posture read directly). Worm k controls its own 3 joints;
rigid connectors between worms; turns cycle through the worms. Each worm plans LOCALLY: its own posture plus its neighbours'
'rhythm' joints (p1, p2: the two outer joints of each neighbour, as discovered for pairs in Rounds 82-87).
Laws compared on the same curious babbling (equal budget):
  own      : own3 x action                                   (solo knowledge only)
  pairlaw  : own3 x action + for each neighbour (p1 x p2) x action   (the pair law carried over: the curriculum)
Planner: for each neighbour context, average-reward value iteration over the worm's own 125 postures (neighbours treated as
context). Distance in segments over 100*N turns."""
import os, sys, itertools
import numpy as np
from collections import Counter
from worm import Worm

MOV = lambda N: int(os.environ.get("MOVERS", N))
ACTS = [(j, s) for j in range(3) for s in (-1, 1)]
OWN = np.array(list(itertools.product(range(-2, 3), repeat=3)))              # 125 own postures
own_ix = lambda a3: np.dot(np.asarray(a3) + 2, [25, 5, 1])


def chain(N, seed):
    w = Worm(4 * N + 1, seed=seed, noise=0.0, fail=0.2); w.motor_to_joint = np.arange(4 * N - 1); return w


def own_joints(k): return [4 * k, 4 * k + 1, 4 * k + 2]


def rhythm_joints(k, N):
    """for each existing neighbour: its two OUTER joints (p1, p2) counted from the connector outward"""
    out = []
    if k > 0: out.append([4 * (k - 1) + 1, 4 * (k - 1) + 0])        # back neighbour: connector side is its joint 2
    if k < N - 1: out.append([4 * (k + 1) + 1, 4 * (k + 1) + 2])    # front neighbour: connector side is its joint 0
    return out


def boundary_joints(k, N):
    """each neighbour's connector-side joint (p0), encoded as a degenerate pair"""
    out = []
    if k > 0: out.append([4 * (k - 1) + 2] * 2)
    if k < N - 1: out.append([4 * (k + 1)] * 2)
    return out


def axis_disp(p0, p1):
    ax = p0[-1] - p0[0]; ax /= np.linalg.norm(ax) + 1e-9
    return float((p1.mean(0) - p0.mean(0)) @ ax)


def babble(N, seed, n):
    rng = np.random.default_rng(seed); w = chain(N, seed); recs = []; tried = Counter()
    for t in range(n):
        k = t % MOV(N); J = own_joints(k); s = tuple(w.angles); so = tuple(s[j] for j in J)
        c = [tried[(k, so, x)] for x in ACTS]; best = [x for x, v in zip(ACTS, c) if v == min(c)]
        a = best[rng.integers(len(best))]; tried[(k, so, a)] += 1
        p0 = w.pts.copy(); w.act(J[a[0]], a[1]); recs.append((k, np.array(s), ACTS.index(a), axis_disp(p0, w.pts)))
    return recs


def fit_policy(recs, N, law):
    pols = {}
    for k in range(MOV(N)):
        rows = [r for r in recs if r[0] == k]
        S = np.array([r[1] for r in rows]); A = np.array([r[2] for r in rows]); y = np.array([r[3] for r in rows])
        if isinstance(law, tuple): law_k = law[k]
        elif law == "predict_ends": law_k = "predict" if k in (0, N - 1) else "own"
        elif law == "predict_mid": law_k = "predict" if k not in (0, N - 1) else "own"
        else: law_k = law
        nbrs = (rhythm_joints(k, N) if law_k in ("pairlaw", "predict") else
                rhythm_joints(k, N)[-1:] if law == "onenbr" else
                boundary_joints(k, N) if law == "p0" else [])      # onenbr: only the front (else back) neighbour
        nf = 750 + 150 * len(nbrs)
        X = np.zeros((len(rows), nf)); idx = np.arange(len(rows))
        X[idx, own_ix(S[:, own_joints(k)]) * 6 + A] = 1
        for i, (j1, j2) in enumerate(nbrs):
            X[idx, 750 + 150 * i + ((S[:, j1] + 2) * 5 + S[:, j2] + 2) * 6 + A] = 1
        used = X.any(0); coef = np.zeros(nf); Xu = X[:, used]
        coef[used] = np.linalg.solve(Xu.T @ Xu + 1e-3 * np.eye(Xu.shape[1]), Xu.T @ y)
        # transitions over own postures
        nxt = np.zeros((125, 6), int)
        for a, (j, sg) in enumerate(ACTS):
            Q = OWN.copy(); Q[:, j] = np.clip(Q[:, j] + sg, -2, 2); nxt[:, a] = own_ix(Q)
        ctxs = list(itertools.product(range(25), repeat=len(nbrs)))
        table = {}
        if law_k == "predict" and nbrs:                 # neighbours' rhythm drifts between my turns: learn how, plan with it
            Ts = []
            for (j1, j2) in nbrs:
                c = ((S[:, j1] + 2) * 5 + S[:, j2] + 2).astype(int); T = np.full((25, 25), 0.01) + 0.5 * np.eye(25)
                for x, y_ in zip(c[:-1], c[1:]): T[x, y_] += 1
                Ts.append(T / T.sum(1, keepdims=True))
            nb = len(nbrs); shp = (125,) + (25,) * nb
            R = np.zeros(shp + (6,))
            for a_ in range(6):
                r = coef[np.arange(125) * 6 + a_].reshape((125,) + (1,) * nb)
                for i in range(nb):
                    sh = [1] * (nb + 1); sh[i + 1] = 25
                    r = r + coef[750 + 150 * i + np.arange(25) * 6 + a_].reshape(sh)
                R[..., a_] = r
            V = np.zeros(shp)
            for _ in range(100):
                EV = V
                for i, T in enumerate(Ts): EV = np.moveaxis(np.tensordot(EV, T, axes=([i + 1], [1])), -1, i + 1)
                Q = R + np.moveaxis(EV[nxt], 1, -1)     # EV[nxt]: (125,6,ctx...) -> (125,ctx...,6)
                V2 = Q.max(-1); V = V2 - V2.flat[0]
            best = Q.argmax(-1)
            for ctx in ctxs: table[ctx] = best[(slice(None),) + ctx]
            ctxs = []
        for ctx in ctxs:
            R = np.stack([coef[np.arange(125) * 6 + a] + sum(coef[750 + 150 * i + c * 6 + a] for i, c in enumerate(ctx))
                          for a in range(6)], 1)
            V = np.zeros(125)
            for _ in range(int(os.environ.get("VI", 100))):
                V2 = (R + V[nxt]).max(1); V = V2 - V2[0]
            table[ctx] = (R + V[nxt]).argmax(1)
        pols[k] = (table, nbrs)
    def choose(s, k):
        table, nbrs = pols[k]
        ctx = tuple(int((s[j1] + 2) * 5 + s[j2] + 2) for j1, j2 in nbrs)
        return ACTS[table[ctx][own_ix([s[j] for j in own_joints(k)])]]
    return choose


def collect(choose, N, seed, n, eps=0.2, rs=1):
    """on-policy experience: act by the current plan, with eps random moves"""
    rng = np.random.default_rng(seed * 7 + rs); w = chain(N, seed); w.rng = np.random.default_rng(seed + 1000 * rs); recs = []
    for t in range(n):
        k = t % MOV(N); s = tuple(w.angles)
        a = ACTS[rng.integers(6)] if rng.random() < eps else choose(s, k)
        p0 = w.pts.copy(); w.act(own_joints(k)[a[0]], a[1]); recs.append((k, np.array(s), ACTS.index(a), axis_disp(p0, w.pts)))
    return recs


def onpolicy(seed, N, per_worm, law="predict", rounds=2, frac=0.2):
    """babble (1-frac) of the budget, then `rounds` rounds of: act with the current plan, refit on everything"""
    total = per_worm * N; nb = int(total * (1 - frac)); recs = babble(N, seed, nb); pol = fit_policy(recs, N, law)
    for r in range(rounds):
        recs = recs + collect(pol, N, seed, (total - nb) // rounds, rs=r + 1); pol = fit_policy(recs, N, law)
    return pol


def drive(choose, N, seed, turns, rs=99):
    w = chain(N, seed); w.rng = np.random.default_rng(rs); p0 = w.pts.copy()
    for t in range(turns):
        k = t % MOV(N); a = choose(tuple(w.angles), k); w.act(own_joints(k)[a[0]], a[1])
    return float(np.linalg.norm(w.pts.mean(0) - p0.mean(0)))


if __name__ == "__main__":
    S0 = int(os.environ.get("S0", 200))
    for N in [int(x) for x in sys.argv[1].split(",")]:
        for per_worm in [int(x) for x in sys.argv[2].split(",")]:
            res = {"own": [], "pairlaw": [], "p0": [], "predict": [], "selected": []}
            for seed in range(S0, S0 + 8):
                recs = babble(N, seed, per_worm * N); trial = {}
                for law in ("own", "pairlaw", "p0", "predict"):
                    pol = fit_policy(recs, N, law)
                    res[law].append(drive(pol, N, seed, 100 * N))
                    trial[law] = np.mean([drive(pol, N, seed, 40 * N, 7 + r) for r in range(3)])   # test drives (different noise)
                res["selected"].append(res[max(trial, key=trial.get)][-1])
                cur = tuple(["own"] * MOV(N)); td = lambda L: np.mean([drive(fit_policy(recs, N, L), N, seed, 40 * N, 7 + r) for r in range(3)])
                best = td(cur)
                for k in range(MOV(N)):                      # each worm, in turn, tries alternatives; keep if the test drive improves
                    for alt in ("pairlaw", "p0", "predict"):
                        L = cur[:k] + (alt,) + cur[k + 1:]; sc = td(L)
                        if sc > best: best, cur = sc, L
                res.setdefault("perworm", []).append(drive(fit_policy(recs, N, cur), N, seed, 100 * N))
            print(f"N={N}, {per_worm}/worm: " + "  ".join(f"{k} {np.mean(v):.2f} (>own {sum(a > b for a, b in zip(v, res['own']))}/8)" for k, v in res.items()), flush=True)
