"""Q1 validation: is the quantum representation's advantage real, general, and *quantum*?

1. Unseen environments: random hidden mechanisms from 4 families, none hand-picked:
     qubit    - random 2-level quantum instruments (random Kraus pairs)
     qutrit   - random 3-level quantum instruments
     hmm      - random classical HMMs with 5 hidden states
     rotor    - a classical continuous hidden phase that rotates with noise (not quantum)
2. Matched capacity: a qubit belief has 3 real degrees of freedom. Compared against:
     HMM(4)          - 3 free belief dims, positivity (nonnegative probabilities)
     OOM-grad(3)     - 3 free belief dims, NO constraint (negative probabilities allowed),
                       trained by the same gradient method -> "pure expressiveness" control
     QHMM-real(2)    - qubit with real amplitudes only (no complex phase)
     GRU(3), GRU(8)  - flexible nonlinear classical recurrent nets
     QHMM(3), HMM(9) - matched at belief dimension 8
     spectral OOM    - closed-form learner, with and without the belief reset
3. Long horizon: train on 200-click sequences, test on 2000-click sequences.
"""
import copy
import json
import os
import sys
import time
import itertools
from multiprocessing import Pool
import numpy as np
import torch

torch.set_default_dtype(torch.float64)
LOG2 = np.log(2)

# ----------------------------------------------------------------------------- worlds


class QuantumWorld:
    def __init__(self, K):
        self.K = K
        d = K[0].shape[0]
        rho = np.eye(d, dtype=complex) / d
        for _ in range(3000):
            rho = sum(k @ rho @ k.conj().T for k in K)
        self.stat = rho / np.trace(rho).real

    def start(self):
        return self.stat.copy()

    def probs(self, s):
        p = np.array([max(np.trace(k @ s @ k.conj().T).real, 1e-15) for k in self.K])
        return p / p.sum()

    def update(self, s, o):
        r = self.K[o] @ s @ self.K[o].conj().T
        return r / np.trace(r).real


def random_quantum(d, rng):
    A = rng.normal(size=(2 * d, d)) + 1j * rng.normal(size=(2 * d, d))
    Q, _ = np.linalg.qr(A)
    return QuantumWorld([Q[:d], Q[d:]])


class HMMWorld:
    def __init__(self, T, E):
        self.T, self.E = T, E
        p = np.full(len(E), 1 / len(E))
        for _ in range(3000):
            p = p @ T
        self.stat = p

    def start(self):
        return self.stat.copy()

    def probs(self, p):
        p1 = p @ self.E
        return np.array([1 - p1, p1])

    def update(self, p, o):
        q = p * (self.E if o else 1 - self.E)
        return (q / q.sum()) @ self.T


def random_hmm(n, rng):
    T = rng.dirichlet(np.full(n, 0.3), size=n)
    E = rng.beta(0.5, 0.5, size=n)
    return HMMWorld(T, E)


class RotorWorld(HMMWorld):
    """Classical hidden phase: phi += omega + noise; P(click) = (1 + r cos phi) / 2.
    Exact filtering on a fine grid (360 bins) gives the optimal predictor."""

    def __init__(self, omega, sigma, r, bins=360):
        phi = np.arange(bins) * 2 * np.pi / bins
        shift = (phi[None, :] - phi[:, None] - omega + np.pi) % (2 * np.pi) - np.pi
        T = np.exp(-shift ** 2 / (2 * sigma ** 2))
        T /= T.sum(1, keepdims=True)
        super().__init__(T, (1 + r * np.cos(phi)) / 2)


def random_rotor(rng):
    return RotorWorld(omega=rng.uniform(0.3, 2.5), sigma=rng.uniform(0.05, 0.3), r=rng.uniform(0.6, 0.95))


def sample(world, rng, n_seq, length):
    out = np.empty((n_seq, length), np.int64)
    for i in range(n_seq):
        s = world.start()
        for t in range(length):
            o = int(rng.random() < world.probs(s)[1])
            out[i, t] = o
            s = world.update(s, o)
    return out


def optimal_loss(world, seqs):
    tot = 0.0
    for seq in seqs:
        s = world.start()
        for o in seq:
            tot -= np.log2(world.probs(s)[o])
            s = world.update(s, o)
    return tot / seqs.size

# ----------------------------------------------------------------------------- models


class HMM(torch.nn.Module):
    def __init__(self, n):
        super().__init__()
        self.W = torch.nn.Parameter(torch.randn(n, n))
        self.V = torch.nn.Parameter(torch.randn(n, 2))
        self.p = torch.nn.Parameter(torch.randn(n))

    def nll(self, x, steps=False):
        per = []
        T, E = torch.softmax(self.W, 1), torch.softmax(self.V, 1)
        b = torch.softmax(self.p, 0).expand(x.shape[0], -1)
        tot = 0.0
        for t in range(x.shape[1]):
            q = b * E[:, x[:, t]].T
            c = q.sum(1)
            per.append(-torch.log(c))
            tot = tot - torch.log(c).sum()
            b = (q / c[:, None]) @ T
        if steps:
            return torch.stack(per, 1) / LOG2
        return tot / x.numel() / LOG2


class QHMM(torch.nn.Module):
    def __init__(self, d, real=False):
        super().__init__()
        dt = torch.float64 if real else torch.complex128
        self.d = d
        self.A = torch.nn.Parameter(torch.randn(2 * d, d, dtype=dt))
        self.B = torch.nn.Parameter(torch.randn(d, d, dtype=dt))

    def nll(self, x, steps=False):
        per = []
        Q, _ = torch.linalg.qr(self.A)
        K0, K1 = Q[:self.d], Q[self.d:]
        rho = self.B @ self.B.conj().T
        rho = (rho / torch.trace(rho).real).expand(x.shape[0], -1, -1)
        tot = 0.0
        for t in range(x.shape[1]):
            r0, r1 = K0 @ rho @ K0.conj().T, K1 @ rho @ K1.conj().T
            r = torch.where(x[:, t].bool()[:, None, None], r1, r0)
            c = torch.diagonal(r, dim1=1, dim2=2).sum(1).real.clamp_min(1e-12)
            per.append(-torch.log(c))
            tot = tot - torch.log(c).sum()
            rho = r / c[:, None, None]
        if steps:
            return torch.stack(per, 1) / LOG2
        return tot / x.numel() / LOG2


class OOMGrad(torch.nn.Module):
    """Unconstrained linear belief (quasi-probabilities), same optimiser as the others."""

    def __init__(self, d):
        super().__init__()
        self.B = torch.nn.Parameter(torch.randn(2, d, d) * 0.3 + torch.eye(d) * 0.5)
        self.b0 = torch.nn.Parameter(torch.randn(d))
        self.w = torch.nn.Parameter(torch.randn(d))
        self.resets = 0

    def nll(self, x, steps=False):
        per = []
        b = self.b0.expand(x.shape[0], -1)
        tot = 0.0
        for t in range(x.shape[1]):
            nb = torch.einsum("oij,bj->boi", self.B, b)          # (batch, 2, d)
            q = nb @ self.w                                       # quasi-probabilities
            qc = q.clamp_min(1e-4)
            p = qc / qc.sum(1, keepdim=True)
            o = x[:, t]
            per.append(-torch.log(p[torch.arange(len(o)), o]))
            tot = tot - torch.log(p[torch.arange(len(o)), o]).sum()
            sel = nb[torch.arange(len(o)), o]
            # predictions are invariant to rescaling the belief, so renormalise by its
            # length (keeping the sign that makes the quasi-probabilities positive):
            # same expressiveness, no numerical blow-up
            sgn = torch.sign(sel @ self.w).detach()
            sgn = torch.where(sgn == 0, torch.ones_like(sgn), sgn)
            b = sel * sgn[:, None] / sel.norm(dim=1, keepdim=True).clamp_min(1e-12)
        if steps:
            return torch.stack(per, 1) / LOG2
        return tot / x.numel() / LOG2


class GRU(torch.nn.Module):
    def __init__(self, h):
        super().__init__()
        self.rnn = torch.nn.GRU(2, h, batch_first=True)
        self.out = torch.nn.Linear(h, 2)
        self.h0 = torch.nn.Parameter(torch.zeros(1, 1, h))

    def nll(self, x, steps=False):
        per = []
        inp = torch.nn.functional.one_hot(x[:, :-1], 2).double()
        y, _ = self.rnn(inp, self.h0.expand(1, x.shape[0], -1).contiguous())
        logits = torch.cat([self.out(self.h0[0]).expand(x.shape[0], 1, 2), self.out(y)], 1)
        ce = torch.nn.functional.cross_entropy(logits.reshape(-1, 2), x.reshape(-1), reduction="none")
        if steps:
            return ce.reshape(x.shape) / LOG2
        return ce.mean() / LOG2


MODELS = {
    "HMM(4)": lambda: HMM(4), "HMM(9)": lambda: HMM(9),
    "QHMM(2)": lambda: QHMM(2), "QHMM-real(2)": lambda: QHMM(2, real=True),
    "QHMM(3)": lambda: QHMM(3), "OOM-grad(3)": lambda: OOMGrad(3), "OOM-grad(4)": lambda: OOMGrad(4),
    "GRU(3)": lambda: GRU(3), "GRU(8)": lambda: GRU(8),
}


def n_params(m):
    return sum(p.numel() * (2 if p.is_complex() else 1) for p in m.parameters())


FAST = os.environ.get("FAST") == "1"


def train(name, train_x, val_x, test_x, seed, screens=None, screen_iters=None, iters=None, batch=10):
    """Same search budget for every model: several short random-start screens, then the
    best start is trained further. Minibatches of sequences keep cost independent of N.
    FAST=1: 3 screens x 40 steps, at most 300 further steps, early stopping with patience
    (stop after PATIENCE=4 checks of 50 steps without validation improvement). Optional
    WINDOW=n trains on random n-click windows; default 0 = off, because windows were found
    to hurt the classical models in a check."""
    screens = screens or (3 if FAST else 5)
    screen_iters = screen_iters or (40 if FAST else 60)
    iters = iters or (300 if FAST else 800)
    patience = int(os.environ.get("PATIENCE", 4)) if FAST else 10 ** 9
    window = int(os.environ.get("WINDOW", 0)) or None if FAST else None
    torch.set_num_threads(1)
    tr = torch.tensor(train_x)
    gen = torch.Generator().manual_seed(seed)

    def run(m, opt, n):
        for _ in range(n):
            idx = torch.randperm(len(tr), generator=gen)[:batch]
            xb = tr[idx]
            if window and xb.shape[1] > window:      # sequences start at stationarity,
                s0 = int(torch.randint(0, xb.shape[1] - window + 1, (1,), generator=gen))
                xb = xb[:, s0:s0 + window]           # so any window is a valid sample
            loss = m.nll(xb)
            if not torch.isfinite(loss):
                return False
            opt.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(m.parameters(), 10.0)
            opt.step()
        return True

    starts = []
    for r in range(screens):
        torch.manual_seed(seed * 100 + r)
        m = MODELS[name]()
        opt = torch.optim.Adam(m.parameters(), lr=0.05 if "GRU" not in name else 0.02)
        if run(m, opt, screen_iters):
            with torch.no_grad():
                v = m.nll(tr[:50]).item()
            if np.isfinite(v):
                starts.append((v, r, m, opt))
    if not starts:
        return float("nan"), 0, None
    _, _, m, opt = min(starts, key=lambda s: s[0])
    va = torch.tensor(val_x)
    with torch.no_grad():
        best = (m.nll(va).item(), copy.deepcopy(m.state_dict()))
    stale = 0
    for _ in range(iters // 50):          # early stopping on validation, for every model
        if not run(m, opt, 50):
            break
        with torch.no_grad():
            v = m.nll(va).item()
        if np.isfinite(v) and v < best[0]:
            best, stale = (v, copy.deepcopy(m.state_dict())), 0
        else:
            stale += 1
            if stale >= patience:
                break
    m.load_state_dict(best[1])
    with torch.no_grad():
        return m.nll(torch.tensor(test_x)).item(), n_params(m), m


class Spectral:
    def __init__(self, d, L=4, reset=True):
        self.d, self.L, self.reset = d, L, reset

    def fit(self, seqs):
        L = self.L
        idx = {w: i for i, w in enumerate(itertools.product([0, 1], repeat=L))}
        W = len(idx)
        P_TH, P_ToH, P_H, n = np.zeros((W, W)), np.zeros((2, W, W)), np.zeros(W), 0
        for seq in seqs:
            s = tuple(seq.tolist())
            for t in range(len(s) - 2 * L):
                h, rest = idx[s[t:t + L]], s[t + L:]
                P_H[h] += 1
                P_TH[idx[rest[:L]], h] += 1
                P_ToH[rest[0], idx[rest[1:L + 1]], h] += 1
                n += 1
        P_TH /= n; P_ToH /= n; P_H /= n
        U = np.linalg.svd(P_TH)[0][:, :self.d]
        M = np.linalg.pinv(U.T @ P_TH)
        self.Bo = [U.T @ P_ToH[o] @ M for o in (0, 1)]
        self.b_inf = np.linalg.pinv((U.T @ P_TH).T) @ P_H
        self.b1 = U.T @ P_TH.sum(1)     # stationary state
        return self

    def loss(self, seqs):
        tot, n, resets, negs = 0.0, 0, 0, 0
        for seq in seqs:
            b = self.b1.copy()
            for o in seq:
                q = np.array([self.b_inf @ B @ b for B in self.Bo])
                negs += int((q < 0).any())
                q = np.clip(q, 1e-3, None)
                q /= q.sum()
                tot -= np.log2(q[o]); n += 1
                nb = self.Bo[o] @ b
                z = self.b_inf @ nb
                if self.reset:
                    if z > 1e-3 and np.all(np.isfinite(nb)):
                        b = nb / z
                    else:
                        b, resets = self.b1.copy(), resets + 1
                else:
                    b = nb / (z if abs(z) > 1e-12 else 1e-12)
                    if not np.all(np.isfinite(b)) or np.abs(b).max() > 1e6:
                        b = np.nan_to_num(b, nan=0.0, posinf=1e6, neginf=-1e6)
        return tot / n, resets / n, negs / n

# ----------------------------------------------------------------------------- driver


def make_env(family, i):
    fam_id = ["qubit", "qutrit", "hmm", "rotor"].index(family)   # deterministic across processes
    rng = np.random.default_rng(1000 * fam_id + i)
    while True:
        w = {"qubit": lambda: random_quantum(2, rng), "qutrit": lambda: random_quantum(3, rng),
             "hmm": lambda: random_hmm(5, rng), "rotor": lambda: random_rotor(rng)}[family]()
        probe = sample(w, rng, 4, 500)
        p1 = np.clip(probe.mean(), 1e-9, 1 - 1e-9)
        h0 = -(p1 * np.log2(p1) + (1 - p1) * np.log2(1 - p1))
        memory = h0 - optimal_loss(w, probe)   # bits/click that knowing the past is worth
        if memory > 0.03:           # discard near-memoryless worlds (nothing hidden to learn)
            return w, memory


def job(args):
    family, i, N, name = args
    w, mem = make_env(family, i)
    rng = np.random.default_rng(7 + i)
    test = sample(w, rng, 10, 2000)                 # long horizon
    val = sample(w, rng, 10, 200)
    tr = sample(w, np.random.default_rng(100 + i + N), N // 200, 200)
    opt = optimal_loss(w, test)
    t0 = time.time()
    if name.startswith("spectral"):
        reset = "noreset" not in name
        best = None
        for d in (2, 3, 4, 5, 6, 8):
            s = Spectral(d, reset=reset).fit(tr)
            vl = s.loss(val)[0]
            if best is None or vl < best[0]:
                best = (vl, d, s)
        loss, reset_rate, neg_rate = best[2].loss(test)
        extra = dict(d=best[1], reset_rate=reset_rate, neg_rate=neg_rate)
        params = None
    else:
        loss, params, _ = train(name, tr, val, test, seed=i)
        extra = {}
    return dict(family=family, env=i, N=N, model=name, excess=loss - opt, memory=mem,
                params=params, secs=round(time.time() - t0, 1), **extra)


def main():
    families = ["qubit", "qutrit", "hmm", "rotor"]
    n_env = int(sys.argv[1]) if len(sys.argv) > 1 else 5
    names = list(MODELS) + ["spectral", "spectral-noreset"]
    sizes = [int(x) for x in sys.argv[2].split(",")] if len(sys.argv) > 2 else [2000, 10000]
    rows, done = [], set()
    for path in sys.argv[3:]:                      # resume: reuse finished jobs from old logs
        for line in open(path):
            if line.startswith("{"):
                r = json.loads(line)
                if r["N"] in sizes and r["env"] < n_env:
                    rows.append(r)
                    done.add((r["family"], r["env"], r["N"], r["model"]))
    jobs = [(f, i, N, m) for N in sizes for f in families for i in range(n_env) for m in names
            if (f, i, N, m) not in done]
    print(f"# reusing {len(rows)} finished jobs, running {len(jobs)}", flush=True)
    # longest jobs first for better load balancing
    jobs.sort(key=lambda j: (j[2], "GRU" in j[3] or "(9)" in j[3] or "(3)" in j[3]), reverse=True)
    with Pool(7) as pool:
        for r in pool.imap_unordered(job, jobs):
            rows.append(r)
            print(json.dumps(r), flush=True)
    json.dump(rows, open("q1_validation.json", "w"), indent=1)


if __name__ == "__main__":
    main()
