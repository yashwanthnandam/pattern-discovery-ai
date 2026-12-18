"""Round 10: a rare-situation world. Keys stack; a door opens only if you hold >= 2 keys (it uses one).
The decisive experiment is a SEQUENCE (collect two keys, then try a door), not a visit to an object.
Arms: random, scientist4 (curiosity), typeseek (visits random object types). Same learner for all:
counters with thresholds [h>=1..3] chosen by MDL (validated in gates 0b/0c).
Score: decisive accuracy on dense held-out data = facing a door holding exactly 1 key (must stay shut)
or >= 2 keys (must open).
Usage: SEED0=500 python rare.py N_SEEDS [arms]
"""
import json
import os
import sys
from multiprocessing import Pool
import numpy as np
import concept as C
import counting as K
import scientist as S
import why_wrong as W


def setup():
    C.STACK, C.NEED, C.SIZES, C.THRESHOLDS = True, 2, (2, 3, 4, None), (1, 2, 3)


def rare_world(rng):
    g = C.random_world(rng, size=11, probs=(0.82, 0.08, 0.04, 0.02, 0.04, 0.0, 0.0))
    free = np.argwhere(g == C.EMPTY)
    pick = free[rng.choice(len(free), 5, replace=False)]
    for (r, c), t in zip(pick, (C.KEY, C.KEY, C.KEY, C.DOOR, C.DOOR)):
        g[r, c] = t
    return g


def decisive_test(n=20000):
    data = K.collect(np.random.default_rng(4343), n, size=9, probs=K.RICH_PROBS, episode=100)
    X, _, _, _ = C.featurize(data)
    hk = np.array([d["has_key"] for d in data])
    door = X[:, C.AHEAD1] == C.DOOR
    return data, door & (hk >= 1), door


def job(args):
    setup()
    S.sparse_world = rare_world
    W.decisive_test = decisive_test
    rows = S.run(args)
    return rows


if __name__ == "__main__":
    setup()
    seed0 = int(os.environ.get("SEED0", 500))
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    arms = sys.argv[2].split(",") if len(sys.argv) > 2 else ["random", "scientist4", "typeseek"]
    with Pool(8, initializer=setup) as p:
        rows = [r for rs in p.map(job, [(a, s) for s in range(seed0, seed0 + n) for a in arms]) for r in rs]
    json.dump(rows, open(f"rare_results_{seed0}.json", "w"), indent=1)
    for N in S.CHECKPOINTS:
        for a in arms:
            rs = [r for r in rows if r["n"] == N and r["policy"] == a]
            print(f"{N:>5} {a:>10}  exact {sum(r['concept_right'] for r in rs)}/{len(rs)}  "
                  f"decisive {np.mean([r['decisive'] for r in rs]):.3f}  door {np.mean([r['door'] for r in rs]):.3f}  "
                  f"evidence(door with >=2 keys) {np.mean([r['evidence'] for r in rs]):.1f}  tests {np.mean([r['tests'] for r in rs]):.1f}")
    for s in range(seed0, seed0 + n):
        print(s, " ".join(f"{a}={next(r['decisive'] for r in rows if r['seed'] == s and r['policy'] == a and r['n'] == 2000):.2f}"
                          for a in arms),
              "|", next(r["concept"] for r in rows if r["seed"] == s and r["policy"] == "scientist4" and r["n"] == 2000)[:80])
