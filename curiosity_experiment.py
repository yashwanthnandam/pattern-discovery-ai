"""Does curiosity matter when the informative events are rare?

Training worlds are sparse (few boxes, few holes, long episodes), so the interesting
physics (box into hole, box into gem, box into box) only happens if the agent *arranges* it.
The test is the dense 15x15 OOD world, where every interaction happens constantly.
"""
import json
import time
import numpy as np
from world import (OOD_DIST, BOX, EMPTY, WALL, GEM, HOLE, NAMES, DIRS,
                   random_world, step, test_set, find_agent)
from crd import Scientist
from curiosity import Explorer
from run_experiment import evaluate

SPARSE_DIST = dict(size=11, probs=[0.86, 0.05, 0.05, 0.02, 0.02])
EPISODE = 100
BUDGETS = [50, 100, 200, 400, 800, 1600, 3200]
SEEDS = [0, 1, 2, 3, 4]
KINDS = ["random", "novelty", "greedy", "imagination"]
BOX_OUTCOMES = [EMPTY, WALL, BOX, GEM, HOLE]   # what is behind the box I push


def box_context(g, a):
    r, c = find_agent(g)
    dr, dc = DIRS[a]
    if g[r + dr, c + dc] != BOX:
        return None
    return int(g[r + 2 * dr, c + 2 * dc])


def run(kind, seed, tests):
    rng = np.random.default_rng(seed)
    sci = Scientist(rng)
    ex = Explorer(kind, sci, rng)
    g, t = random_world(rng, **SPARSE_DIST), 0
    first_seen, rows = {}, []
    for n in range(1, BUDGETS[-1] + 1):
        if t == EPISODE:
            g, t = random_world(rng, **SPARSE_DIST), 0
            ex.new_episode()
        a = ex.act(g)
        g2 = step(g, a)
        sci.observe(g, a, g2)
        bc = box_context(g, a)
        if bc is not None and bc not in first_seen:
            first_seen[bc] = n
        stale = sci.model is not None and sci.model.frame.R != sci.R
        scheduled = kind != "imagination" and kind != "random" and (n <= 30 or n % max(5, n // 8) == 0)
        if ex.after(g, a, g2) or stale or scheduled or sci.model is None:
            sci.refit()
        g, t = g2, t + 1
        if n in BUDGETS:
            sci.refit(all_frames=True)
            row = dict(kind=kind, seed=seed, budget=n, R=sci.R, frame=sci.model.frame.name,
                       box_outcomes_seen=sum(1 for o in BOX_OUTCOMES if o in first_seen and first_seen[o] <= n),
                       experiments=ex.experiments)
            row.update({k: evaluate(lambda items: [sci.predict(g_, a_) for g_, a_ in items], ts)
                        for k, ts in tests.items()})
            rows.append(row)
            print(json.dumps(row), flush=True)
    return rows, {NAMES[k]: v for k, v in first_seen.items()}


def main():
    tests = {"OOD 15x15 dense": test_set(np.random.default_rng(12345), OOD_DIST, 1000)}
    results, firsts = [], []
    for seed in SEEDS:
        for kind in KINDS:
            t0 = time.time()
            rows, fs = run(kind, seed, tests)
            results += rows
            firsts.append(dict(kind=kind, seed=seed, first_seen=fs))
            print(f"# {kind} seed {seed}: {time.time() - t0:.1f}s first box outcomes: {fs}", flush=True)
    json.dump(dict(results=results, first_seen=firsts), open("curiosity_results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
