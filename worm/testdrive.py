"""Choose the law by a short TEST DRIVE (60 turns of each candidate's policy on the real linked body) instead of prediction
error; evaluate the chosen policy for 200 turns (fresh run). Budget = babbling + 180 test-drive moves."""
import os, sys, numpy as np
os.environ["CURIOUS"] = "1"
from collections import Counter
import linked_factored as LF, linked as Lk

def drive(pol, seed, turns, rs):
    w = Lk.linked(seed); w.rng = np.random.default_rng(rs); p0 = w.pts.copy()
    for t in range(turns):
        who = t % 2; a = pol(tuple(w.angles), who); w.act((Lk.A_J if who == 0 else Lk.B_J)[a[0]], a[1])
    return float(np.linalg.norm(w.pts.mean(0) - p0.mean(0)))

budget = int(sys.argv[1]); chosen, picks, oracle = [], Counter(), []
for seed in range(8):
    rng = np.random.default_rng(seed); w = Lk.linked(seed); recs = []; tried = Counter()
    for t in range(budget):
        who = t % 2; J = Lk.A_J if who == 0 else Lk.B_J; s0 = tuple(w.angles)
        c = [tried[(s0, who, x)] for x in Lk.ACTS]; b = [x for x, v in zip(Lk.ACTS, c) if v == min(c)]
        a = b[rng.integers(len(b))]; tried[(s0, who, a)] += 1
        p0 = w.pts.copy(); w.act(J[a[0]], a[1]); recs.append((who, s0, a, tuple(w.angles), Lk.axis_disp(p0, w.pts)))
    pols = {}
    for f in ("full", "boundary", "perjoint"):
        LF.FACT = f; pols[f] = LF.central_factored(recs)
    trial = {f: drive(p, seed, 60, 7) for f, p in pols.items()}
    pick = max(trial, key=trial.get); picks[pick] += 1
    final = {f: drive(p, seed, 200, 99) for f, p in pols.items()}
    chosen.append(final[pick]); oracle.append(max(final.values()))
print(f"budget {budget}+180: test-drive picks {dict(picks)}; chosen law crawls {np.mean(chosen):.2f} "
      f"(best-in-hindsight {np.mean(oracle):.2f}) per seed {np.round(chosen, 1).tolist()}")
