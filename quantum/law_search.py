"""Experiment Q2: does quantum search (Grover) speed up the discovery of laws?

Law discovery = search for the smallest set of input variables that explains an effect.
Cost is counted in ORACLE CALLS: one call = "check this candidate law against all my data".
(A quantum computer would run each Grover iteration as one coherent oracle call.)

Searchers:
  exhaustive     - classical, check candidates in a fixed order
  random-order   - classical, check candidates in random order
  grover (BBHT)  - quantum amplitude amplification with an unknown number of solutions,
                   simulated exactly (validated against a full state-vector simulation)
  info-greedy    - classical, uses the *structure* of the data: add the variable that most
                   reduces uncertainty (conditional entropy) about the effect
  gf2-algebra    - classical, for parity laws only: Gaussian elimination over GF(2)

Tasks:
  natural  - real laws of the grid world (push/block physics), window radius R = 2,3,4
  xor      - effect = XOR of 3 hidden variables among D (no single variable carries any
             signal), with and without 5% label noise
"""
import itertools
import math
import os
import sys
import json
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from world import TRAIN_DIST, random_world, step, find_agent   # noqa: E402
from crd import Frame                                         # noqa: E402

K_MAX = 3

# ----------------------------------------------------------------------------- oracle


class Oracle:
    """Counts every pass over the data."""

    def __init__(self, X, y, tol=0.0):
        self.X, self.y, self.tol, self.calls = X, y, tol, 0

    def cond_entropy_and_err(self, S):
        self.calls += 1
        N = len(self.y)
        if S:
            keys = self.X[:, list(S)] @ (8 ** np.arange(len(S)))
            _, inv = np.unique(keys, return_inverse=True)
        else:
            inv = np.zeros(N, np.int64)
        k = inv.max() + 1
        c = np.bincount(inv * 8 + self.y, minlength=k * 8).reshape(k, 8).astype(float)
        tot = c.sum(1, keepdims=True)
        with np.errstate(divide="ignore", invalid="ignore"):
            p = np.where(c > 0, c / tot, 1)
            H = -(c * np.log2(p)).sum() / N
        err = (N - c.max(1).sum()) / N
        return H, err

    def ok(self, S):
        return self.cond_entropy_and_err(S)[1] <= self.tol

    def ok_free(self, S):  # used only to build the ground-truth marked set (not counted)
        c = self.calls
        r = self.ok(S)
        self.calls = c
        return r


def levels(D):
    return [list(itertools.combinations(range(D), s)) for s in range(K_MAX + 1)]


def marked_sets(oracle, D):
    out, found = [], False
    for level in levels(D):
        out.append([] if found else [i for i, S in enumerate(level) if oracle.ok_free(S)])
        found = found or bool(out[-1])
    return out

# ----------------------------------------------------------------------------- searchers


def exhaustive(marked, Ns):
    calls = 0
    for N, m in zip(Ns, marked):
        if m:
            return calls + m[0] + 1
        calls += N
    return calls


def random_order(marked, Ns):
    calls = 0
    for N, m in zip(Ns, marked):
        if m:
            return calls + (N + 1) / (len(m) + 1)   # exact expectation
        calls += N
    return calls


def grover_success(j, M, N):
    th = math.asin(math.sqrt(M / N))
    return math.sin((2 * j + 1) * th) ** 2


def statevector_check(N=300, M=2, j=None):
    """Validate the closed form against a brute-force state-vector simulation."""
    j = j if j is not None else int(math.pi / 4 * math.sqrt(N / M))
    psi = np.full(N, 1 / math.sqrt(N))
    mark = np.zeros(N, bool)
    mark[:M] = True
    for _ in range(j):
        psi[mark] *= -1                       # oracle
        psi = 2 * psi.mean() - psi            # diffusion (inversion about the mean)
    return float((psi[mark] ** 2).sum()), grover_success(j, M, N)


def bbht(N, M, rng, cutoff_factor=6.0):
    """Boyer-Brassard-Hoyer-Tapp search: unknown M. Returns (calls, found)."""
    calls, m, lam = 0, 1.0, 6 / 5
    cutoff = cutoff_factor * math.sqrt(N) + 1
    while calls < cutoff:
        j = int(rng.integers(0, max(1, int(m))))
        calls += j + 1                        # j Grover iterations + 1 classical check
        if M and rng.random() < grover_success(j, M, N):
            return calls, True
        m = min(lam * m, math.sqrt(N))
    return calls, False


def grover(marked, Ns, rng):
    calls = 0
    for N, m in zip(Ns, marked):
        c, found = bbht(N, len(m), rng)
        calls += c
        if found:
            return calls
    return calls


def info_greedy(oracle, D):
    oracle.calls = 0
    if oracle.ok(()):
        return oracle.calls, 0
    G = []
    for _ in range(K_MAX):
        best = None
        for j in range(D):
            if j in G:
                continue
            H, err = oracle.cond_entropy_and_err(tuple(sorted(G + [j])))
            if best is None or H < best[0]:
                best = (H, j, err)
        G.append(best[1])
        if best[2] <= oracle.tol:
            return oracle.calls, len(G)
    # greedy path failed: fall back to exhaustive search, level by level
    for s in range(1, K_MAX + 1):
        for S in itertools.combinations(range(D), s):
            if oracle.ok(S):
                return oracle.calls, s
    return oracle.calls, None


def gf2_solve(X, y):
    """Find w with Xw = y over GF(2) by Gaussian elimination (1 pass, polynomial time)."""
    A = np.concatenate([X, y[:, None]], 1).astype(np.uint8) % 2
    n, D = X.shape
    row, piv = 0, []
    for col in range(D):
        r = next((r for r in range(row, n) if A[r, col]), None)
        if r is None:
            continue
        A[[row, r]] = A[[r, row]]
        for rr in range(n):
            if rr != row and A[rr, col]:
                A[rr] ^= A[row]
        piv.append(col)
        row += 1
    if A[row:, D].any():
        return None                           # inconsistent (noise breaks the algebra)
    w = np.zeros(D, np.uint8)
    for i, col in enumerate(piv):
        w[col] = A[i, D]
    return w

# ----------------------------------------------------------------------------- tasks


def natural_task(R, n=300, seed=0):
    rng = np.random.default_rng(seed)
    f = Frame("action-aligned", R)
    X, Ys = [], []
    for _ in range(n):
        g = random_world(rng, **TRAIN_DIST)
        a = int(rng.integers(4))
        g2 = step(g, a)
        X.append(f.encode(g, a))
        Ys.append(f.target(g2, find_agent(g), a))
    X, Ys = np.array(X), np.array(Ys)
    c = (2 * R + 1) * R + R                   # centre index
    w = 2 * R + 1
    targets = {"self": c, "ahead-1": c - w, "ahead-2": c - 2 * w}
    return X, {k: Ys[:, j] for k, j in targets.items()}


def xor_task(D, k=3, n=300, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    X = rng.integers(0, 2, (n, D))
    hidden = rng.choice(D, k, replace=False)
    y = X[:, hidden].sum(1) % 2
    flip = rng.random(n) < noise
    return X, (y ^ flip).astype(np.int64), sorted(hidden.tolist())


def run_case(X, y, tol, rng, trials=30):
    D = X.shape[1]
    oracle = Oracle(X, y, tol)
    marked = marked_sets(oracle, D)
    Ns = [len(l) for l in levels(D)]
    min_size = next((s for s, m in enumerate(marked) if m), None)
    ig_calls, ig_size = info_greedy(oracle, D)
    return dict(D=D, space=sum(Ns[:(min_size or K_MAX) + 1]), min_law_size=min_size,
                n_solutions=len(marked[min_size]) if min_size is not None else 0,
                exhaustive=exhaustive(marked, Ns),
                random_order=round(random_order(marked, Ns), 1),
                grover=round(float(np.mean([grover(marked, Ns, rng) for _ in range(trials)])), 1),
                info_greedy=ig_calls, info_greedy_minimal=(ig_size == min_size))


def main():
    rng = np.random.default_rng(0)
    out = {"statevector_check": [statevector_check(300, 1), statevector_check(2300, 3)]}
    print("state-vector vs closed form:", out["statevector_check"])

    out["natural"] = []
    for R in (2, 3, 4):
        X, targets = natural_task(R)
        for name, y in targets.items():
            row = dict(target=name, R=R, **run_case(X, y, 0.0, rng))
            out["natural"].append(row)
            print(json.dumps(row), flush=True)

    out["xor"] = []
    for noise in (0.0, 0.05):
        for D in (12, 16, 24, 32, 48, 64):
            X, y, hidden = xor_task(D, noise=noise, seed=D)
            row = dict(noise=noise, **run_case(X, y, 0.0 if noise == 0 else 0.2, rng))
            w = gf2_solve(X, y)
            row["gf2_solved"] = bool(w is not None and sorted(np.flatnonzero(w).tolist()) == hidden)
            out["xor"].append(row)
            print(json.dumps(row), flush=True)
    json.dump(out, open("q2_results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
