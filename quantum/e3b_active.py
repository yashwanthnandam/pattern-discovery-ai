"""E3b: can curiosity (designed experiments) reveal the geometry that random experiments hide?

Same worlds and candidate mathematics as E3, now with 40 preparation x 40 measurement knobs.
Both agents have the same total budget of detector shots.

  passive - spreads all shots evenly over random knob pairs
  curious - spends 30% like the passive agent, fits its candidate geometries, then puts the
            remaining shots where its top hypotheses disagree most (in units of shot noise),
            in 3 rounds, refitting the top hypotheses after each round

Never-run experiments (30% of knob pairs) are reserved for testing; the selection cells
(used for choosing the model) are identical for both agents.
"""
import json
import sys
from multiprocessing import Pool
import numpy as np
import torch
from e3_geometry import (WORLDS, TRUTH, boundary_points, effects, prob_table, candidates,
                         fit, nll, one_se_choice, effective_vertices, Polytope)

X = Y = 40
BUDGET = 150_000          # detector shots in total
SEL_SHOTS = 100           # shots per selection cell (same for both agents)


def evaluate_all(C, M, train_mask, sel_mask, hidden_mask, Ptrue, seed, names=None):
    cands = candidates(X, Y)
    results, models = {}, {}
    sel_idx = sel_mask.bool()
    for name in (names or cands):
        model = fit(cands[name], C, M, train_mask, seed, restarts=3, iters=1200)
        with torch.no_grad():
            Pc = model().clamp(1e-4, 1 - 1e-4)
            Msafe = M.clamp_min(1)
            cell = -(C * torch.log(Pc) + (M - C) * torch.log(1 - Pc)) / Msafe
            results[name] = dict(
                sel=float(cell[sel_idx].mean()), sel_cells=cell[sel_idx].tolist(),
                hidden_mae=float((torch.abs(model().clamp(0, 1) - Ptrue) * hidden_mask).sum() / hidden_mask.sum()),
                size=model.size)
            if isinstance(model, Polytope):
                results[name]["eff_vertices"] = effective_vertices(model)
        models[name] = model
    return results, models


def nll_counts(P, C, M, mask):
    """Binomial NLL with per-cell shot counts M (cells with M=0 contribute nothing)."""
    P = P.clamp(1e-4, 1 - 1e-4)
    ll = C * torch.log(P) + (M - C) * torch.log(1 - P)
    return -(ll * mask).sum() / (M * mask).sum()


def job(args):
    wname, seed, strategy = args
    torch.set_num_threads(1)
    import e3_geometry
    e3_geometry.nll = nll_counts                    # allow different shot counts per cell
    rng = np.random.default_rng(seed)
    world = WORLDS[wname]
    Ptrue = prob_table(world, boundary_points(world, X, rng), effects(world, Y, rng))
    shots_rng = np.random.default_rng(seed + 999)   # same detector noise stream per agent
    cells = rng.permutation(X * Y)
    n_hidden, n_sel = int(0.3 * X * Y), int(0.1 * X * Y)
    hidden = np.zeros(X * Y); hidden[cells[:n_hidden]] = 1
    sel = np.zeros(X * Y); sel[cells[n_hidden:n_hidden + n_sel]] = 1
    runnable = cells[n_hidden + n_sel:]
    M = np.zeros(X * Y); C = np.zeros(X * Y)

    def run(cell_ids, shots):
        for c in cell_ids:
            k = int(shots)
            if k <= 0:
                continue
            C[c] += shots_rng.binomial(k, Ptrue.flat[c])
            M[c] += k

    run(np.flatnonzero(sel), SEL_SHOTS)
    budget = BUDGET - SEL_SHOTS * n_sel
    first = budget if strategy == "passive" else int(0.3 * budget)
    run(runnable, first // len(runnable))           # even spread over all runnable pairs
    T = lambda a: torch.tensor(a.reshape(X, Y))
    train_mask = lambda: T((M > 0) & (sel == 0)).double()

    if strategy == "curious":
        res, models = evaluate_all(T(C), T(M), train_mask(), T(sel), T(hidden), torch.tensor(Ptrue), seed)
        top = sorted(res, key=lambda n: res[n]["sel"])[:4]
        remaining = budget - first
        for rnd in range(3):
            with torch.no_grad():
                preds = torch.stack([models[n]().clamp(1e-3, 1 - 1e-3) for n in top]).numpy().reshape(len(top), -1)
            p = preds.mean(0)
            spread = preds.max(0) - preds.min(0)
            # disagreement in units of the noise one more batch of shots would have
            score = spread / np.sqrt(p * (1 - p))
            score[hidden == 1] = -1
            score[sel == 1] = -1
            pick = np.argsort(-score)[:60]              # the 60 most diagnostic experiments
            shots = (remaining // 3) // len(pick)
            run(pick, shots)
            res_top, m_top = evaluate_all(T(C), T(M), train_mask(), T(sel), T(hidden), torch.tensor(Ptrue), seed, names=top)
            models.update(m_top)
            top = sorted(res_top, key=lambda n: res_top[n]["sel"])[:4]

    res, _ = evaluate_all(T(C), T(M), train_mask(), T(sel), T(hidden), torch.tensor(Ptrue), seed)
    chosen = min(res, key=lambda n: res[n]["sel"])
    return dict(world=wname, seed=seed, strategy=strategy, chosen=chosen, chosen_1se=one_se_choice(res),
                truth=TRUTH[wname], shots=int(M.sum()), results=res)


def main():
    worlds = sys.argv[1].split(",") if len(sys.argv) > 1 else ["triangle", "square", "pentagon", "hexagon", "octagon", "disk"]
    jobs = [(w, s, st) for w in worlds for s in range(4) for st in ("curious", "passive")]
    out = []
    with Pool(7) as pool:
        for r in pool.imap_unordered(job, jobs):
            out.append(r)
            print(json.dumps({k: r[k] for k in ("world", "seed", "strategy", "chosen", "chosen_1se", "shots")}), flush=True)
    json.dump(out, open("e3b_results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
