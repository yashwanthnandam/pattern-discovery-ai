"""E1: can an agent choose its own mathematics by evidence?

The agent gets ONLY its N clicks. It trains every candidate representation on 80% and
judges them on the remaining 20% (no extra data, unlike the validation runs).

  fixed model  - always use one representation (what most AI systems do)
  select       - use the representation with the best held-out evidence
  combine      - Bayesian mixture: weights start from held-out evidence and keep
                 updating click by click, so it can blend or switch representations
  oracle       - best fixed model for that world in hindsight (unachievable reference)
"""
import json
import os
import sys
from multiprocessing import Pool
import numpy as np
import torch
from q1_validation import make_env, sample, optimal_loss, train

LIBRARY = ["QHMM(2)", "HMM(4)", "HMM(9)", "OOM-grad(4)", "GRU(3)"] if os.environ.get("FAST") == "1" else \
    ["QHMM(2)", "QHMM(3)", "HMM(4)", "HMM(9)", "OOM-grad(4)", "GRU(3)"]
FAMILIES = ["qubit", "qutrit", "hmm", "rotor"]


def world_data(family, i, N):
    w, mem = make_env(family, i)
    test = sample(w, np.random.default_rng(7 + i), 10, 2000)
    data = sample(w, np.random.default_rng(100 + i + N), N // 200, 200)
    k = max(1, len(data) // 5)
    return w, mem, data[:-k], data[-k:], test


def job(args):
    family, i, N, name = args
    w, mem, tr, sel, test = world_data(family, i, N)
    _, params, m = train(name, tr, sel, test, seed=i)
    with torch.no_grad():
        sel_bits = float(m.nll(torch.tensor(sel), steps=True).sum())
        test_steps = m.nll(torch.tensor(test), steps=True).numpy()   # (10, 2000) bits
    return dict(family=family, env=i, N=N, model=name, sel_bits=sel_bits,
                test_steps=test_steps.tolist(), opt=optimal_loss(w, test), memory=mem)


def mixture_bits(sel_bits, steps):
    """Bayesian model averaging. Prior = posterior after the selection data; within each
    test sequence the weights keep updating on every click (only past clicks are used)."""
    names = list(steps)
    logw0 = -np.array([sel_bits[n] for n in names]) * np.log(2)
    total, count = 0.0, 0
    S = np.stack([np.array(steps[n]) for n in names])        # (models, seqs, T) bits
    for s in range(S.shape[1]):
        logw = logw0 - logw0.max()
        for t in range(S.shape[2]):
            logp = -S[:, s, t] * np.log(2)                     # log p_m(observed click)
            w = np.exp(logw - logw.max())
            w /= w.sum()
            p = float((w * np.exp(logp)).sum())
            total -= np.log2(p)
            count += 1
            logw = logw + logp
    return total / count


def world_rows(N, worlds, workers):
    jobs = [(f, i, N, m) for f, i in worlds for m in LIBRARY]
    jobs.sort(key=lambda j: "QHMM(3)" in j[3] or "GRU" in j[3], reverse=True)
    with Pool(workers) as pool:
        res = pool.map(job, jobs)
    by_world = {}
    for r in res:
        by_world.setdefault((r["family"], r["env"]), {})[r["model"]] = r
    rows = []
    for (f, i), ms in sorted(by_world.items()):
        opt = next(iter(ms.values()))["opt"]
        fixed = {n: float(np.mean(ms[n]["test_steps"])) - opt for n in LIBRARY}
        sel_bits = {n: ms[n]["sel_bits"] for n in LIBRARY}
        chosen = min(sel_bits, key=sel_bits.get)
        row = dict(family=f, env=i, N=N, fixed=fixed, chosen=chosen, select=fixed[chosen],
                   combine=mixture_bits(sel_bits, {n: ms[n]["test_steps"] for n in LIBRARY}) - opt,
                   oracle=min(fixed.values()), oracle_model=min(fixed, key=fixed.get))
        rows.append(row)
        print(json.dumps(row), flush=True)
    return rows


def summarize(rows):
    for N in sorted({r.get("N", 2000) for r in rows}):
        rs_N = [r for r in rows if r.get("N", 2000) == N]
        n_worlds = len(rs_N) // len(FAMILIES)
        print(f"\nMean excess bits/click, {N} clicks, ~{n_worlds} worlds per family (lower is better)")
        cols = LIBRARY + ["select", "combine", "oracle"]
        print(f"{'family':>8} " + " ".join(f"{c:>11}" for c in cols))
        for f in FAMILIES + ["ALL"]:
            rs = [r for r in rs_N if f in ("ALL", r["family"])]
            vals = [np.mean([r["fixed"][c] if c in LIBRARY else r[c] for r in rs]) for c in cols]
            print(f"{f:>8} " + " ".join(f"{v:>11.4f}" for v in vals))
        worst = {c: max(np.mean([r["fixed"][c] if c in LIBRARY else r[c] for r in rs_N if r["family"] == f])
                        for f in FAMILIES) for c in cols}
        print(f"{'WORST':>8} " + " ".join(f"{worst[c]:>11.4f}" for c in cols))
        gap = np.array([r["combine"] - r["oracle"] for r in rs_N])
        best_fixed = min(LIBRARY, key=lambda c: np.mean([r["fixed"][c] for r in rs_N]))
        adv = np.array([r["fixed"][best_fixed] - r["combine"] for r in rs_N])
        print(f"combine - oracle: mean {gap.mean():.4f} (95% CI +-{1.96 * gap.std(ddof=1) / np.sqrt(len(gap)):.4f})")
        print(f"best fixed ({best_fixed}) - combine: mean {adv.mean():.4f} "
              f"(95% CI +-{1.96 * adv.std(ddof=1) / np.sqrt(len(adv)):.4f}); combine better in "
              f"{(adv > 0).sum()}/{len(adv)} worlds")


def main():
    """usage: e1_selector.py N[,N2] [n_env] [shard k/n] [workers]
              e1_selector.py --merge file1.json file2.json ..."""
    if sys.argv[1] == "--merge":
        rows = [r for p in sys.argv[2:] for r in json.load(open(p))]
        summarize(rows)
        return
    sizes = [int(x) for x in sys.argv[1].split(",")]
    n_env = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    k, n = map(int, (sys.argv[3] if len(sys.argv) > 3 else "0/1").split("/"))
    workers = int(sys.argv[4]) if len(sys.argv) > 4 else 7
    worlds = [(f, i) for f in FAMILIES for i in range(n_env)][k::n]
    rows = []
    for N in sizes:
        rows += world_rows(N, worlds, workers)
    out = f"e1_rows_{'-'.join(map(str, sizes))}_env{n_env}_shard{k}of{n}.json"
    json.dump(rows, open(out, "w"), indent=1)
    print(f"# wrote {out}")
    summarize(rows)


if __name__ == "__main__":
    main()
