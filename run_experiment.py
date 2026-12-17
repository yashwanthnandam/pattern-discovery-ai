"""Compare learners by how many interactions they need to learn the world's physics,
and whether what they learn transfers to bigger, denser worlds they never saw."""
import json
import sys
import time
import numpy as np
from world import (TRAIN_DIST, OOD_DIST, random_world, step, test_set, is_interaction)
from crd import Scientist
import baseline

BUDGETS = [25, 50, 100, 200, 400, 800, 1600]
SEEDS = [0, 1, 2]
EPISODE = 20
N_TEST = 1000


def evaluate(predict_fn, tests):
    """Exact-match accuracy of the whole next frame, overall and on interaction steps."""
    preds = predict_fn([(g, a) for g, a, _ in tests])
    ok = np.array([np.array_equal(p, g2) for p, (_, _, g2) in zip(preds, tests)])
    inter = np.array([is_interaction(g, a) for g, a, _ in tests])
    return dict(all=float(ok.mean()), interaction=float(ok[inter].mean()))


def explore(seed, budget, active, checkpoints, on_checkpoint):
    rng = np.random.default_rng(seed)
    sci = Scientist(rng)
    g, t = random_world(rng, **TRAIN_DIST), 0
    for n in range(1, budget + 1):
        if t == EPISODE:
            g, t = random_world(rng, **TRAIN_DIST), 0
        a = sci.choose_action(g) if active else int(rng.integers(4))
        g2 = step(g, a)
        sci.observe(g, a, g2)
        g, t = g2, t + 1
        if active and (n <= 30 or n % max(5, n // 8) == 0):
            sci.refit()
        if n in checkpoints:
            sci.refit(all_frames=True)
            on_checkpoint(n, sci)
    return sci


def main():
    test_rng = np.random.default_rng(12345)
    tests = {"in-dist 7x7": test_set(test_rng, TRAIN_DIST, N_TEST),
             "OOD 15x15 dense": test_set(test_rng, OOD_DIST, N_TEST)}
    results = []

    for seed in SEEDS:
        for active in (True, False):
            name = "CRD (active)" if active else "CRD (random)"
            t0 = time.time()

            def on_cp(n, sci, name=name, seed=seed):
                row = dict(method=name, seed=seed, budget=n, R=sci.R,
                           frame=sci.model.frame.name,
                           dl={k: round(m.description_length(), 1)
                               for k, m in sci.candidates.items()})
                for tname, ts in tests.items():
                    row[tname] = evaluate(lambda items: [sci.predict(g, a) for g, a in items], ts)
                results.append(row)
                print(json.dumps(row), flush=True)
                if n == BUDGETS[-1] and seed == SEEDS[0]:
                    row["laws"] = sci.model.laws()

            explore(seed, BUDGETS[-1], active, set(BUDGETS), on_cp)
            print(f"# {name} seed {seed}: {time.time() - t0:.1f}s", flush=True)

        # Baseline gets the same kind of data as random-exploring CRD.
        rng = np.random.default_rng(seed)
        data, g, t = [], random_world(rng, **TRAIN_DIST), 0
        for _ in range(BUDGETS[-1]):
            if t == EPISODE:
                g, t = random_world(rng, **TRAIN_DIST), 0
            a = int(rng.integers(4))
            g2 = step(g, a)
            data.append((g, a, g2))
            g, t = g2, t + 1
        for augment in (False, True):
            name = "CNN + rot-augment" if augment else "CNN"
            t0 = time.time()
            for n in BUDGETS:
                model = baseline.train_cnn(data[:n], seed, augment=augment)
                row = dict(method=name, seed=seed, budget=n)
                for tname, ts in tests.items():
                    def pf(items, model=model):
                        # group by grid size for batching
                        return list(baseline.predict_batch(model, items))
                    row[tname] = evaluate(pf, ts)
                results.append(row)
                print(json.dumps(row), flush=True)
            print(f"# {name} seed {seed}: {time.time() - t0:.1f}s", flush=True)

    with open("results.json", "w") as f:
        json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
