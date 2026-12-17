import json
from collections import defaultdict
import numpy as np

rows = json.load(open("q1_validation.json"))
models = ["QHMM(2)", "QHMM-real(2)", "HMM(4)", "OOM-grad(3)", "OOM-grad(4)", "QHMM(3)", "HMM(9)",
          "GRU(3)", "GRU(8)", "spectral", "spectral-noreset"]
fams = ["qubit", "qutrit", "hmm", "rotor"]
by = defaultdict(list)
for r in rows:
    by[(r["family"], r["N"], r["model"])].append(r)

for N in sorted({r["N"] for r in rows}):
    print(f"\n=== {N} training clicks: mean excess bits/click over 5 random worlds "
          f"(median in brackets; lower is better)")
    print(f"{'model':>17} " + " ".join(f"{f:>16}" for f in fams))
    for m in models:
        cells = []
        for f in fams:
            e = np.array([r["excess"] for r in by[(f, N, m)]], float)
            cells.append(f"{np.nanmean(e):7.4f} ({np.nanmedian(e):.4f})" if len(e) else "-")
        print(f"{m:>17} " + " ".join(f"{c:>16}" for c in cells))
    print(f"{'(hidden memory)':>17} " + " ".join(
        f"{np.mean([r['memory'] for r in by[(f, N, 'HMM(4)')]]):>16.4f}" for f in fams))

print("\nWins (best model per world):")
wins = defaultdict(lambda: defaultdict(int))
for f in fams:
    for N in sorted({r["N"] for r in rows}):
        for i in range(5):
            cand = {m: r["excess"] for m in models if m != "spectral-noreset"
                    for r in by[(f, N, m)] if r["env"] == i and np.isfinite(r["excess"])}
            if cand:
                wins[f][min(cand, key=cand.get)] += 1
for f in fams:
    print(f"  {f:>7}: " + ", ".join(f"{m} x{c}" for m, c in sorted(wins[f].items(), key=lambda x: -x[1])))

print("\nSpectral belief reset: rate of resets / rate of negative quasi-probabilities (test)")
for f in fams:
    for N in sorted({r["N"] for r in rows}):
        rs = by[(f, N, "spectral")]
        print(f"  {f:>7} N={N:>5}: resets {np.mean([r['reset_rate'] for r in rs]):.4f}  "
              f"negative predictions {np.mean([r['neg_rate'] for r in rs]):.4f}  "
              f"dims chosen {[r['d'] for r in rs]}")

print("\nParameter counts:", {m: by[("qubit", rows[0]["N"], m)][0]["params"] for m in models if by[("qubit", rows[0]["N"], m)][0]["params"]})
