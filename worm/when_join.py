"""Does the worm discover WHEN joining is worth it? Episodes: a gap of random width in {1,2,3}; the worm chooses 'alone' or
'join' (joining costs 150 extra turns to meet and attach). Outcome = crossed or not (simulated with gap2.run, cached per
seed/width/option). The worm keeps success counts per (width, option) and picks with optimism for the untried (curiosity:
untried options first, then the best estimated success-per-turn). Compared with always-alone and always-join over 30 episodes.
Score = crossings per 1000 turns (an alone attempt costs 800 turns if it fails, ~400 if it succeeds; join adds 150)."""
import os, numpy as np
from functools import lru_cache
import gap2 as G

@lru_cache(None)
def outcome(seed, width, join):
    G.G1 = 6.0 + width
    return G.run(seed, join, True, turns=800) > G.G1 + 1

def cost(ok, join): return (400 if ok else 800) + (150 if join else 0)

rng = np.random.default_rng(0)
eps = [(int(rng.integers(8)), int(rng.choice([1, 2, 3]))) for _ in range(30)]
res = {}
for strat in ("always alone", "always join", "learns when to join"):
    stats = {}; crossed = turns = 0; choices = []
    for seed, wd in eps:
        if strat == "always alone": j = False
        elif strat == "always join": j = True
        else:
            def value(jj):
                s, n = stats.get((wd, jj), (0, 0))
                if n == 0: return np.inf                                   # curiosity: try the untried option first
                p = s / n; return p / ((400 * p + 800 * (1 - p)) + (150 if jj else 0))
            j = value(True) > value(False)
        ok = outcome(seed, wd, j); crossed += ok; turns += cost(ok, j)
        s, n = stats.get((wd, j), (0, 0)); stats[(wd, j)] = (s + ok, n + 1); choices.append((wd, j))
    res[strat] = (crossed, 1000 * crossed / turns)
    if strat.startswith("learns"):
        last = choices[-15:]
        print("   learned choices in the last 15 episodes, by gap width: " +
              ", ".join(f"width {w}: join {sum(j for ww, j in last if ww == w)}/{sum(1 for ww, _ in last if ww == w)}" for w in (1, 2, 3)))
for k, (c, r) in res.items():
    print(f"{k:>20}: crossed {c}/30 episodes, {r:.2f} crossings per 1000 turns")
