"""Experiment Q3: do quantum walks explore better than classical ones?

A quantum walker on a 2D grid (Grover coin) spreads *ballistically*: distance grows
like t, not sqrt(t) as for a random walk. Question: is that advantage uniquely quantum,
or can a classical explorer with momentum get the same benefit?

Measured: root-mean-square distance from the start after t steps, and the
probability of being found at least 20 cells away.
"""
import json
import numpy as np

L, T = 121, 60
C = L // 2
DIRS = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def quantum_walk():
    psi = np.zeros((L, L, 4), complex)
    psi[C, C] = np.array([1, 1j, 1j, 1]) / 2          # symmetric initial coin state
    coin = np.full((4, 4), 0.5) - np.eye(4)            # Grover coin (2|s><s| - I)
    out = []
    for t in range(1, T + 1):
        psi = psi @ coin.T
        new = np.zeros_like(psi)
        for k, (dr, dc) in enumerate(DIRS):
            new[:, :, k] = np.roll(np.roll(psi[:, :, k], dr, 0), dc, 1)
        psi = new
        out.append(stats((np.abs(psi) ** 2).sum(2)))
    return out


def classical_walk(persist):
    """Exact distribution of a walker that keeps its heading with prob `persist`
    and otherwise picks a uniformly random heading (persist=0 -> plain random walk)."""
    P = np.zeros((L, L, 4))
    P[C, C] = 0.25
    M = np.full((4, 4), (1 - persist) / 4) + persist * np.eye(4)   # heading transition
    out = []
    for t in range(1, T + 1):
        P = P @ M
        new = np.zeros_like(P)
        for k, (dr, dc) in enumerate(DIRS):
            new[:, :, k] = np.roll(np.roll(P[:, :, k], dr, 0), dc, 1)
        P = new
        out.append(stats(P.sum(2)))
    return out


def stats(p):
    r, c = np.indices(p.shape)
    d2 = (r - C) ** 2 + (c - C) ** 2
    return dict(rms=float(np.sqrt((p * d2).sum())), far=float(p[d2 >= 400].sum()))


def main():
    res = {"quantum walk": quantum_walk(),
           "random walk": classical_walk(0.0),
           "momentum walk (persist 0.9)": classical_walk(0.9),
           "momentum walk (persist 0.97)": classical_walk(0.97)}
    print(f"{'t':>4} " + " ".join(f"{k:>30}" for k in res))
    for t in (10, 20, 40, 60):
        print(f"{t:>4} " + " ".join(
            f"{'rms %5.1f  P(>=20) %4.2f' % (v[t - 1]['rms'], v[t - 1]['far']):>30}" for v in res.values()))
    json.dump(res, open("q3_results.json", "w"))


if __name__ == "__main__":
    main()
