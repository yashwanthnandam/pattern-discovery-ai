"""Can the learner invent COUNTING, and count beyond what it has experienced?

World: keys stack (you can carry several); each door uses one key.
Learners:
  observable    - visible laws only
  switch-only   - concept invention restricted to an on/off switch (2 values)
  inventor      - may invent a switch, a 3- or 4-value counter, or an unbounded counter;
                  laws may use the count h or the abstraction [h > 0]
Tests:
  same worlds     - like training
  key-rich worlds - 11x11, many keys, 150-step episodes: counts go beyond any count seen
                    in training (extrapolation)
"""
import json
import sys
import numpy as np
import concept as C

TRAIN_PROBS = (0.50, 0.08, 0.08, 0.04, 0.04, 0.14, 0.12)   # empty wall box gem hole key door
RICH_PROBS = (0.45, 0.08, 0.06, 0.03, 0.03, 0.22, 0.13)


def collect(rng, n, size=7, probs=TRAIN_PROBS, episode=40):
    orig = C.random_world
    C.random_world = lambda r: orig(r, size=size, probs=probs)
    try:
        return C.collect(rng, n, episode=episode)
    finally:
        C.random_world = orig


def masks(data, train_max):
    door = np.array([d["g"][tuple(np.add(C.find_agent(d["g"]), C.DIRS[d["a"]]))] == C.DOOR for d in data])
    count = np.array([d["has_key"] for d in data])
    return {"door": door, "door, holding >=2 keys": door & (count >= 2),
            "door, holding >max keys": door & (count > train_max)}


def main():
    C.STACK = True
    budgets = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else [1000, 2000]
    seeds = range(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    tests = {"same worlds": collect(np.random.default_rng(999), 6000, episode=80),
             "key-rich worlds": collect(np.random.default_rng(998), 9000, size=11, probs=RICH_PROBS, episode=150)}
    rows = []
    for N in budgets:
        for s in seeds:
            train = collect(np.random.default_rng(s), N)
            train_max = max(d["has_key"] for d in train)
            for name, sizes in (("observable", None), ("switch-only", (2,)), ("inventor", (2, 3, 4, None))):
                if sizes:
                    C.SIZES = sizes
                lr = C.Learner("observable" if sizes is None else "inventor").fit(train)
                for tname, test in tests.items():
                    ok = lr.evaluate(test)
                    row = dict(N=N, seed=s, learner=name, test=tname, train_max=train_max,
                               concept=lr.concept_text(), all=float(ok.mean()))
                    for k, mk in masks(test, train_max).items():
                        row[k] = float(ok[mk].mean()) if mk.any() else None
                        row["n " + k] = int(mk.sum())
                    rows.append(row)
                print(json.dumps({k: rows[-1][k] for k in ("N", "seed", "learner", "train_max", "concept")}), flush=True)
    json.dump(rows, open("counting_results.json", "w"), indent=1)

    keys = ["door", "door, holding >=2 keys", "door, holding >max keys"]
    for tname in tests:
        print(f"\n{tname}: door-prediction accuracy")
        print(f"{'N':>6} {'learner':>12} " + " ".join(f"{k:>24}" for k in keys))
        for N in budgets:
            for name in ("observable", "switch-only", "inventor"):
                rs = [r for r in rows if r["N"] == N and r["learner"] == name and r["test"] == tname]
                vals = [np.mean([r[k] for r in rs if r.get(k) is not None]) if any(r.get(k) is not None for r in rs)
                        else float("nan") for k in keys]
                print(f"{N:>6} {name:>12} " + " ".join(f"{v:>24.3f}" for v in vals))
    print("\nMax keys ever held in training:", sorted({r["train_max"] for r in rows}))
    print("Concepts invented by the inventor (largest budget):")
    for r in rows:
        if r["N"] == budgets[-1] and r["learner"] == "inventor" and r["test"] == "same worlds":
            print(f"  seed {r['seed']}: {r['concept']}")


if __name__ == "__main__":
    main()
