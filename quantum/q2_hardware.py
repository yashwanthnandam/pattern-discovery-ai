"""Q2-hardware: could a real quantum computer give a measurable advantage on law search?

(a) Noisy hardware (today): simulate Grover with random Pauli errors (Monte-Carlo
    trajectories on a full state vector) and find how much noise per iteration destroys
    the speed-up.
(b) Gate cost of OUR oracle: "is this 3-variable XOR law consistent with 300 samples?"
    (c) Fault-tolerant hardware (future): wall-clock crossover vs a classical CPU core.

Assumptions are explicit constants below; change them and rerun.
"""
import math
import json
import numpy as np

# ----------------------------------------------------------------------------- (a) noise


def noisy_grover_success(n_qubits, j, eps, rng, trials=400):
    """Success probability after j Grover iterations when every qubit suffers a random
    Pauli error with probability eps after each iteration. Marked item: index 0."""
    N = 2 ** n_qubits
    idx = np.arange(N)
    succ = 0.0
    for _ in range(trials):
        psi = np.full(N, 1 / math.sqrt(N), complex)
        for _ in range(j):
            psi[0] *= -1                                  # oracle
            psi = 2 * psi.mean() - psi                    # diffusion
            for q in range(n_qubits):
                if rng.random() < eps:
                    bit = (idx >> q) & 1
                    kind = rng.integers(3)
                    if kind in (0, 1):                    # X or Y: flip qubit q
                        psi = psi[idx ^ (1 << q)]
                    if kind in (1, 2):                    # Y or Z: phase on |1>
                        psi = psi * np.where(bit == 1, -1, 1)
        succ += abs(psi[0]) ** 2
    return succ / trials


def best_expected_calls(n_qubits, eps, rng):
    """Expected oracle calls to find the item with restarts, using the best iteration count."""
    N = 2 ** n_qubits
    j_opt = int(math.pi / 4 * math.sqrt(N))
    best = math.inf
    for j in sorted({max(1, int(j_opt * f)) for f in (0.1, 0.2, 0.35, 0.5, 0.75, 1.0)}):
        p = noisy_grover_success(n_qubits, j, eps, rng)
        best = min(best, (j + 1) / max(p, 1e-9))
    return best

# ----------------------------------------------------------------------------- (b) gates


def oracle_toffolis(D, k=3, n=300):
    """Lower-bound-style estimate for 'does XOR of the k selected variables match y on
    all n samples (up to a tolerance)?', with the dataset hard-wired as classical data:
      per sample: k table lookups over D bits (QROM ~ D Toffolis each)
                  + add 1 to a log2(n)-bit mismatch counter (~log2 n Toffolis)
      then compare counter to threshold; everything is uncomputed (x2)."""
    per_sample = k * D + math.ceil(math.log2(n))
    return 2 * n * per_sample


# ----------------------------------------------------------------------------- (c) clock

CLASSICAL_CHECK_SECONDS = 20e-9   # bit-packed: 3 XORs over 5 words + popcount, ~20 ns
TOFFOLI_RATES = {                 # logical Toffoli gates per second (fault tolerant)
    "published-estimate scale (~1e5/s; cf. Gidney-Ekera 2019 RSA estimate)": 1e5,
    "optimistic (1e7/s)": 1e7,
    "very optimistic (1e9/s)": 1e9,
}
TWO_QUBIT_GATES_PER_TOFFOLI = 6   # textbook decomposition


def crossover(D, rate):
    N = math.comb(D, 3)
    t_classical = N / 2 * CLASSICAL_CHECK_SECONDS
    t_quantum = math.pi / 4 * math.sqrt(N) * oracle_toffolis(D) / rate
    return N, t_classical, t_quantum


def human(s):
    for unit, size in (("years", 3.15e7), ("days", 86400), ("hours", 3600), ("min", 60), ("s", 1)):
        if s >= size:
            return f"{s / size:.3g} {unit}"
    return f"{s:.2g} s"


def main():
    rng = np.random.default_rng(0)
    out = {}
    n_q = 10
    N = 2 ** n_q
    print(f"(a) Noisy Grover, {n_q} qubits (N={N}). Classical random search needs ~{N // 2} checks.")
    out["noisy"] = []
    for eps in (0.0, 0.001, 0.003, 0.01, 0.03, 0.1):
        calls = best_expected_calls(n_q, eps, rng)
        out["noisy"].append(dict(eps_per_qubit_per_iter=eps, expected_calls=calls))
        print(f"   error/qubit/iteration {eps:<6} -> expected oracle calls {calls:8.0f}"
              f"   ({N / 2 / calls:4.1f}x fewer than classical)")

    print("\n(b) Our oracle's cost (3-variable XOR law, 300 samples):")
    out["oracle"] = []
    for D in (16, 32, 64, 128):
        g = oracle_toffolis(D)
        per_qubit = g * TWO_QUBIT_GATES_PER_TOFFOLI / (math.ceil(math.log2(math.comb(D, 3))) + 40)
        err_today = 1 - (1 - 1e-3) ** per_qubit
        out["oracle"].append(dict(D=D, toffolis=g, error_per_qubit_per_iter_at_p_0_001=err_today))
        print(f"   D={D:<4} {g:>9,} Toffolis per Grover iteration;"
              f" at 0.1% two-qubit error -> per-qubit error per iteration ~ {min(err_today, 1):.3f}")

    print("\n(c) Fault-tolerant crossover: wall-clock to find the law, one CPU core vs one QPU")
    out["crossover"] = []
    for label, rate in TOFFOLI_RATES.items():
        print(f"   Toffoli rate: {label}")
        for D in (64, 256, 1024, 4096, 16384):
            N, tc, tq = crossover(D, rate)
            out["crossover"].append(dict(rate=rate, D=D, N=N, classical_s=tc, quantum_s=tq))
            win = "QUANTUM faster" if tq < tc else "classical faster"
            print(f"      D={D:<6} candidates={N:.2e}  classical {human(tc):>12}  quantum {human(tq):>12}  -> {win}")
    print("\n   Break-even problem size (first D where the QPU wins):")
    out["break_even"] = []
    for label, rate in TOFFOLI_RATES.items():
        D = 64
        while crossover(D, rate)[2] >= crossover(D, rate)[1] and D < 1e15:
            D = int(D * 1.1) + 1
        N, tc, _ = crossover(D, rate)
        out["break_even"].append(dict(rate=rate, D=D, N=N, seconds=tc))
        print(f"      {label}: D ~ {D:.2g} variables, {N:.2g} candidate laws,"
              f" each machine needs ~{human(tc)}")
    json.dump(out, open("q2_hardware.json", "w"), indent=1)


if __name__ == "__main__":
    main()
