"""Experiment Q1: can a quantum-style representation discover hidden concepts more compactly?

An agent watches a stream of binary clicks (0/1) and must predict the next one. Behind the
clicks is a hidden mechanism it can never see. Two hidden worlds:

  spin   - a real quantum system: a qubit that precesses by a fixed angle each step and is
           *weakly* measured (each click nudges, but does not collapse, the hidden state).
  clock  - a classical system: a hidden 5-position clock that usually ticks forward and
           emits a click mostly at position 0.

Competing ways to represent "what I believe about the hidden state":

  n-gram         - no hidden concept: remember the last L clicks (what our rule learner did).
  classical HMM  - belief = probability vector over n hidden states (all entries >= 0).
  quantum HMM    - belief = density matrix of a d-level quantum system; updates are
                   quantum instruments (Kraus operators). Amplitudes can interfere.
  quasi-prob OOM - belief = a real vector with NO positivity constraint ("negative
                   probabilities" allowed), learned in closed form by linear algebra
                   (spectral method). This is the representational core of quantum
                   theory, implemented classically.

Metric: excess prediction loss (bits per click above the best achievable, computed from the
true hidden mechanism), on held-out data.
"""
import json
import time
import itertools
import numpy as np
import torch

torch.set_default_dtype(torch.float64)
torch.set_num_threads(4)
LOG2 = np.log(2)

# ----------------------------------------------------------------------------- worlds


class Spin:
    name = "spin"

    def __init__(self, theta=0.7, a=0.85, b=0.20):
        c, s = np.cos(theta / 2), np.sin(theta / 2)
        U = np.array([[c, -s], [s, c]], complex)                  # Ry(theta)
        K1 = np.diag([np.sqrt(a), np.sqrt(b)]).astype(complex)    # weak measurement
        K0 = np.diag([np.sqrt(1 - a), np.sqrt(1 - b)]).astype(complex)
        self.K = [K0 @ U, K1 @ U]
        self.state0 = np.eye(2, dtype=complex) / 2

    def init(self):
        return self.state0.copy()

    def probs(self, rho):
        return np.array([np.trace(K @ rho @ K.conj().T).real for K in self.K])

    def update(self, rho, o):
        r = self.K[o] @ rho @ self.K[o].conj().T
        return r / np.trace(r).real

    def superop_eigs(self):
        S = sum(np.kron(K, K.conj()) for K in self.K)
        return np.linalg.eigvals(S)


class Clock:
    name = "clock"

    def __init__(self, n=5, tick=0.9, hi=0.9, lo=0.1):
        T = np.zeros((n, n))
        for i in range(n):
            T[i, (i + 1) % n] = tick
            T[i, i] = 1 - tick
        self.T = T
        self.E = np.full(n, lo)
        self.E[0] = hi                     # P(click | state)
        self.state0 = np.full(n, 1 / n)

    def init(self):
        return self.state0.copy()

    def probs(self, p):
        p1 = p @ self.E
        return np.array([1 - p1, p1])

    def update(self, p, o):
        like = self.E if o == 1 else 1 - self.E
        q = p * like
        q = q / q.sum()
        return q @ self.T

    def superop_eigs(self):
        return np.linalg.eigvals(self.T)


def sample(world, rng, n_seq, length, burn=300):
    out = np.empty((n_seq, length), np.int64)
    for i in range(n_seq):
        s = world.init()
        for t in range(burn + length):
            p = world.probs(s)
            o = int(rng.random() < p[1] / p.sum())
            s = world.update(s, o)
            if t >= burn:
                out[i, t - burn] = o
    return out


def true_loss(world, seqs):
    """Bits/click of the ideal predictor (knows the mechanism, not the hidden state).
    Its belief starts at the stationary state, like every learner's."""
    total = 0.0
    for seq in seqs:
        s = _stationary(world)
        for o in seq:
            p = world.probs(s)
            total -= np.log2(p[o] / p.sum())
            s = world.update(s, o)
    return total / seqs.size


def _stationary(world):
    """Stationary (unconditioned) hidden state: iterate the averaged channel."""
    if isinstance(world, Spin):
        rho = world.init()
        for _ in range(2000):
            rho = sum(K @ rho @ K.conj().T for K in world.K)
        return rho / np.trace(rho).real
    p = world.init()
    for _ in range(2000):
        p = p @ world.T
    return p

# ----------------------------------------------------------------------------- learners


def ngram_loss(train, test, L):
    """Predict from the last L clicks with KT (add-1/2) smoothing."""
    counts = {}
    for seq in train:
        for t in range(L, len(seq)):
            k = tuple(seq[t - L:t])
            counts.setdefault(k, [0.5, 0.5])[seq[t]] += 1
    total, n = 0.0, 0
    for seq in test:
        for t in range(L, len(seq)):
            c = counts.get(tuple(seq[t - L:t]), [0.5, 0.5])
            total -= np.log2(c[seq[t]] / (c[0] + c[1]))
            n += 1
    return total / n


def best_ngram(train, val, test, max_L=12):
    best = min(range(max_L + 1), key=lambda L: ngram_loss(train, val, L))
    return ngram_loss(train, test, best), best


class HMM(torch.nn.Module):
    def __init__(self, n):
        super().__init__()
        self.W = torch.nn.Parameter(torch.randn(n, n))
        self.V = torch.nn.Parameter(torch.randn(n, 2))
        self.p = torch.nn.Parameter(torch.randn(n))

    def n_params(self):
        n = self.W.shape[0]
        return n * (n - 1) + n + (n - 1)

    def nll(self, seqs):
        T = torch.softmax(self.W, 1)
        E = torch.softmax(self.V, 1)
        b = torch.softmax(self.p, 0).expand(seqs.shape[0], -1)
        total = 0.0
        for t in range(seqs.shape[1]):
            like = E[:, seqs[:, t]].T                 # (batch, n)
            q = b * like
            c = q.sum(1)
            total = total - torch.log(c).sum()
            b = (q / c[:, None]) @ T
        return total / seqs.numel() / LOG2


class QHMM(torch.nn.Module):
    """d-level quantum system; two Kraus operators K0, K1 with K0^dag K0 + K1^dag K1 = I."""

    def __init__(self, d):
        super().__init__()
        self.d = d
        self.A = torch.nn.Parameter(torch.randn(2 * d, d, dtype=torch.complex128))
        self.B = torch.nn.Parameter(torch.randn(d, d, dtype=torch.complex128))

    def n_params(self):
        d = self.d
        return 2 * (2 * d * d) - d * d + (d * d - 1)  # Stiefel manifold + density matrix

    def kraus(self):
        Q, _ = torch.linalg.qr(self.A)               # isometry => valid quantum instrument
        return Q[:self.d], Q[self.d:]

    def nll(self, seqs):
        K0, K1 = self.kraus()
        rho = self.B @ self.B.conj().T
        rho = (rho / torch.trace(rho).real).expand(seqs.shape[0], -1, -1)
        total = 0.0
        for t in range(seqs.shape[1]):
            r0 = K0 @ rho @ K0.conj().T
            r1 = K1 @ rho @ K1.conj().T
            o = seqs[:, t].to(torch.bool)[:, None, None]
            r = torch.where(o, r1, r0)
            c = torch.diagonal(r, dim1=1, dim2=2).sum(1).real
            total = total - torch.log(c.clamp_min(1e-12)).sum()
            rho = r / c[:, None, None]
        return total / seqs.numel() / LOG2


def train_torch(make, train, val, test, iters=250, restarts=2, seed=0):
    best = None
    tr = torch.tensor(train)
    for r in range(restarts):
        torch.manual_seed(seed * 100 + r)
        m = make()
        opt = torch.optim.Adam(m.parameters(), lr=0.05)
        for _ in range(iters):
            loss = m.nll(tr)
            opt.zero_grad()
            loss.backward()
            opt.step()
        with torch.no_grad():
            v = m.nll(torch.tensor(val)).item()
        if best is None or v < best[0]:
            best = (v, m)
    with torch.no_grad():
        return best[1].nll(torch.tensor(test)).item(), best[1]


class SpectralOOM:
    """Quasi-probability model learned by SVD of the history/future co-occurrence matrix."""

    def __init__(self, d, L=4):
        self.d, self.L = d, L

    def fit(self, seqs):
        L = self.L
        words = list(itertools.product([0, 1], repeat=L))
        idx = {w: i for i, w in enumerate(words)}
        W = len(words)
        P_TH = np.zeros((W, W))
        P_ToH = np.zeros((2, W, W))
        P_H = np.zeros(W)
        P_T = np.zeros(W)
        n_th = n_toh = n_h = n_t = 0
        for seq in seqs:
            s = tuple(seq.tolist())
            for t in range(len(s) - 2 * L):
                h, rest = idx[s[t:t + L]], s[t + L:]
                P_H[h] += 1; n_h += 1
                P_T[idx[s[t:t + L]]] += 1; n_t += 1
                P_TH[idx[rest[:L]], h] += 1; n_th += 1
                P_ToH[rest[0], idx[rest[1:L + 1]], h] += 1; n_toh += 1
        P_TH /= n_th; P_ToH /= n_toh; P_H /= n_h; P_T /= n_t
        U = np.linalg.svd(P_TH)[0][:, :self.d]
        M = np.linalg.pinv(U.T @ P_TH)
        self.B = [U.T @ P_ToH[o] @ M for o in (0, 1)]
        self.b_inf = np.linalg.pinv((U.T @ P_TH).T) @ P_H
        self.b1 = U.T @ P_T
        return self

    def loss(self, seqs):
        total, n = 0.0, 0
        for seq in seqs:
            b = self.b1.copy()
            for o in seq:
                q = np.array([self.b_inf @ B @ b for B in self.B])
                q = np.clip(q, 1e-3, None)        # quasi-probabilities can go negative
                q /= q.sum()
                total -= np.log2(q[o])
                n += 1
                nb = self.B[o] @ b
                z = self.b_inf @ nb
                # quasi-probability states can drift outside the valid region; if the
                # normaliser is non-physical, fall back to the stationary belief
                b = nb / z if z > 1e-3 and np.all(np.isfinite(nb)) else self.b1.copy()
        return total / n

    def eigs(self):
        return np.linalg.eigvals(self.B[0] + self.B[1])


# ----------------------------------------------------------------------------- experiment

def main():
    results = {}
    SEQ_LEN = 200
    sizes = [2_000, 10_000, 50_000]
    for World in (Spin, Clock):
        w = World()
        rng = np.random.default_rng(0)
        test = sample(w, rng, 20, 500)
        val = sample(w, rng, 10, 500)
        opt_loss = true_loss(w, test)
        res = dict(optimal_bits=opt_loss, rows=[])
        print(f"\n=== {w.name}: optimal predictor {opt_loss:.4f} bits/click", flush=True)
        for N in sizes:
            train = sample(w, np.random.default_rng(N), N // SEQ_LEN, SEQ_LEN)

            def log(model, size, loss, extra=None):
                row = dict(N=N, model=model, size=size, excess=loss - opt_loss, **(extra or {}))
                res["rows"].append(row)
                print(json.dumps(row), flush=True)

            loss, L = best_ngram(train, val, test)
            log("n-gram", L, loss)
            for d in (2, 3, 4, 5, 6, 8):
                o = SpectralOOM(d).fit(train)
                log("quasi-prob OOM", d, o.loss(test),
                    dict(eigs=sorted([[round(e.real, 3), round(e.imag, 3)] for e in o.eigs()])))
            t0 = time.time()
            for n in (2, 3, 4, 6, 8, 12):
                loss, m = train_torch(lambda n=n: HMM(n), train, val, test)
                log("classical HMM", n, loss, dict(params=m.n_params()))
            for d in (2, 3):
                loss, m = train_torch(lambda d=d: QHMM(d), train, val, test)
                log("quantum HMM", d, loss, dict(params=m.n_params()))
            print(f"# torch models N={N}: {time.time() - t0:.0f}s", flush=True)
        res["true_eigs"] = sorted([[round(e.real, 3), round(e.imag, 3)] for e in w.superop_eigs()])
        results[w.name] = res
    json.dump(results, open("q1_results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
