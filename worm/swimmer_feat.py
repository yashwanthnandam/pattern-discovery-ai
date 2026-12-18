"""Swimmer-v5: the learner DISCOVERS what to watch. Candidate state features (all coarse): a1, a2 = joint angles (5 bins);
v1, v2 = joint velocity signs; w = body angular-velocity sign; vx = forward-velocity tercile; pa = previous action (9).
One curious-babbling run stores raw observations; greedy forward selection adds the feature that most improves a 1000-step
test drive; every test drive counts toward the budget. Baseline: tuned sine with the same total env steps."""
import os, sys, itertools
import numpy as np, gymnasium as gym
from collections import Counter, defaultdict
from multiprocessing import Pool

K = 5; BAB = int(os.environ.get("BAB", 20000)); EDGES = np.array([-0.9, -0.3, 0.3, 0.9])
ACTS = [np.array(a, float) for a in itertools.product((-1, 0, 1), repeat=2)]
FEATS = {"a1": lambda o, pa: int(np.digitize(o[1], EDGES)), "a2": lambda o, pa: int(np.digitize(o[2], EDGES)),
         "v1": lambda o, pa: int(o[6] > 0), "v2": lambda o, pa: int(o[7] > 0), "w": lambda o, pa: int(o[5] > 0),
         "vx": lambda o, pa: int(np.digitize(o[3], [0.0, 0.1])), "pa": lambda o, pa: pa,
         # ORACLE phase variables (hand-given, for the gate only)
         "phAA": lambda o, pa: int((np.arctan2(o[2], o[1]) + np.pi) / (2 * np.pi) * 8) % 8,
         "phAV": lambda o, pa: int((np.arctan2(o[6] / 3.0, o[1]) + np.pi) / (2 * np.pi) * 8) % 8}
ORACLE = os.environ.get("ORACLE", "")

def key(o, pa, fs): return tuple(FEATS[f](o, pa) for f in fs)

def babble(seed):
    rng = np.random.default_rng(seed); e = gym.make("Swimmer-v5"); o, _ = e.reset(seed=seed); pa = 4; data = []; tried = Counter(); steps = 0
    while steps < BAB:
        s = key(o, pa, ("a1", "a2")); c = [tried[(s, i)] for i in range(9)]; b = [i for i in range(9) if c[i] == min(c)]
        a = b[rng.integers(len(b))]; tried[(s, a)] += 1; o0, pa0 = o, pa; r = 0.0
        for _ in range(K):
            o, rr, term, trunc, _ = e.step(ACTS[a]); r += rr; steps += 1
            if term or trunc: o, _ = e.reset(seed=int(rng.integers(1 << 30))); break
        data.append((o0, pa0, a, r, o)); pa = a
    return data

def fit(data, fs, rng):
    Rw = defaultdict(list); NX = defaultdict(Counter)
    for o0, pa0, a, r, o1 in data:
        s = key(o0, pa0, fs); Rw[(s, a)].append(r); NX[(s, a)][key(o1, a, fs)] += 1
    Rm = {k: np.mean(v) - 0.02 / np.sqrt(len(v)) for k, v in Rw.items()}; states = sorted({k[0] for k in Rm}); V = {s: 0.0 for s in states}
    def q(s, a):
        n = NX[(s, a)]; t = sum(n.values()); return Rm[(s, a)] + sum(c * V.get(y, 0) for y, c in n.items()) / t
    for _ in range(150):
        V2 = {s: max([q(s, a) for a in range(9) if (s, a) in Rm] or [0]) for s in states}; r0 = V2[states[0]]; V = {s: v - r0 for s, v in V2.items()}
    def pol(o, pa):
        s = key(o, pa, fs); qs = [(q(s, a), a) for a in range(9) if (s, a) in Rm]
        return max(qs)[1] if qs else int(rng.integers(9))
    return pol

def episode(pol, seed):
    e = gym.make("Swimmer-v5"); o, _ = e.reset(seed=seed); R = 0.0; pa = 4; t = 0
    while True:
        a = pol(o, pa)
        for _ in range(K):
            o, r, term, trunc, _ = e.step(ACTS[a]); R += r; t += 1
            if term or trunc: return R
        pa = a

def run(seed):
    rng = np.random.default_rng(seed); data = babble(seed); spent = BAB
    if ORACLE:
        fs = ORACLE.split(","); sc = np.mean([episode(fit(data, fs, rng), 10_000 + seed * 10 + k) for k in range(3)])
        return sc, 0.0, fs, spent
    fs = []; best = -1e9; order = []
    while True:
        cands = [f for f in FEATS if f not in fs and not f.startswith("ph")]; res = []
        for f in cands:
            res.append((episode(fit(data, fs + [f], rng), 500 + seed * 50 + len(res)), f)); spent += 1000
        sc, f = max(res)
        if sc <= best: break
        best, fs = sc, fs + [f]; order.append((f, round(sc, 1)))
        if len(fs) >= 4: break
    final = np.mean([episode(fit(data, fs, rng), 10_000 + seed * 10 + k) for k in range(3)])
    fixed = np.mean([episode(fit(data, ["a1", "a2"], rng), 10_000 + seed * 10 + k) for k in range(3)])
    return final, fixed, fs, spent

if __name__ == "__main__":
    with Pool(8) as p: out = p.map(run, range(int(sys.argv[1]) if len(sys.argv) > 1 else 4))
    print(f"discovered features: {np.mean([o[0] for o in out]):.1f}   fixed posture (a1,a2): {np.mean([o[1] for o in out]):.1f}")
    for o in out: print("  features", o[2], "score", round(o[0], 1), "fixed", round(o[1], 1), "env steps used", o[3])
