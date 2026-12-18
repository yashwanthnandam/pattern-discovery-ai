"""3D wheeled worm, all 4 joints, 5k curious babbling. Reward law structures fitted (ridge) on the same experience:
  full   : one-hot(all 4 angles) x action            (625 x 8; the failing tabular case)
  planes : one-hot(pitch angles) x action + one-hot(yaw angles) x action   (25 x 8 each: the single-plane skills, combined)
  planes+: planes + one-hot(all 4) x action, ridge-shrunk (a full correction on top)
Exact transitions (commanded joint moves one step); average-reward value iteration over 625 postures. Also: law chosen by
3 test drives of 60 moves. Distance in segments / 200 moves."""
import os, itertools
import numpy as np
from collections import Counter
from multiprocessing import Pool
from mj3d import Worm3D

P = np.array(list(itertools.product(range(-2, 3), repeat=4)))
ix = lambda a: int(np.dot(np.asarray(a) + 2, [125, 25, 5, 1]))
A = [(j, s) for j in range(4) for s in (-1, 1)]
NXT = np.zeros((625, 8), int)
for a, (j, s) in enumerate(A):
    Q = P.copy(); Q[:, j] = np.clip(Q[:, j] + s, -2, 2); NXT[:, a] = [ix(q) for q in Q]

MARK = os.environ.get("MARKERS") == "1"
_CAL = {}
def calibrate(seed, n=200):
    """self-discovery of posture reading: random moves, then for each joint pick the bend component (vertical/sideways) that
    varies most and its sign from the correlation with the joint's own commands. n moves (counted by the caller)."""
    import angles3d as A3
    rng = np.random.default_rng(seed + 77); w = Worm3D(seed=seed, wheels=True); Bs = []; Cs = []
    for t in range(n):
        w.act(int(rng.integers(4)), int(rng.choice([-1, 1]))); Bs.append(A3.bends(w.pts + rng.normal(0, 0.002, w.pts.shape))); Cs.append(w.angles.copy())
    Bs = np.array(Bs); Cs = np.array(Cs); comp = Bs.var(0).argmax(1)
    sign = np.array([np.sign(np.corrcoef(Bs[:, j, comp[j]], Cs[:, j])[0, 1]) for j in range(4)])
    return comp, sign

def read_angles(w, seed):
    if not MARK: return tuple(w.angles)
    import angles3d as A3
    if seed not in _CAL: _CAL[seed] = calibrate(seed)
    comp, sign = _CAL[seed]; B = A3.bends(w.pts + np.random.normal(0, 0.002, w.pts.shape))
    return tuple(int(np.clip(np.round(sign[j] * B[j, comp[j]] / 25), -2, 2)) for j in range(4))

HOLD = os.environ.get("HOLD") == "1"
def act_seen(w, a, seed):
    """do move a; with HOLD, if the SEEN posture didn't change, keep holding the same command (wait) up to 2 more times.
    Returns the number of moves used (each wait counts as a move)."""
    before = read_angles(w, seed); w.act(*A[a]); used = 1
    while HOLD and used < 3 and read_angles(w, seed) == before:
        w._run(); used += 1
    return used

def axis_xy(p):
    v = (p[-1] - p[0])[:2]; return v / (np.linalg.norm(v) + 1e-9)

def feats(S, a, law):
    pit = (S[:, 0] + 2) * 5 + S[:, 2] + 2; yaw = (S[:, 1] + 2) * 5 + S[:, 3] + 2; full = (S + 2) @ [125, 25, 5, 1]
    cols = []
    if law in ("planes", "planes+"): cols += [pit * 8 + a, 200 + yaw * 8 + a]
    if law == "full": cols += [full * 8 + a]
    if law == "planes+": cols += [400 + full * 8 + a]
    return cols

def learned_nxt(S, Aa):
    """what each move actually does to the SEEN posture: most common next posture; unseen pairs fall back to the exact rule"""
    from collections import Counter, defaultdict
    cnt = defaultdict(Counter); idx = (S + 2) @ [125, 25, 5, 1]
    for t in range(len(S) - 1): cnt[(idx[t], Aa[t])][idx[t + 1]] += 1
    N = NXT.copy()
    for (s, a), c in cnt.items(): N[s, a] = c.most_common(1)[0][0]
    return N

def fit(S, Aa, y, law):
    nf = 400 + 5000; X = np.zeros((len(y), nf)); r = np.arange(len(y))
    for c in feats(S, Aa, law): X[r, c] = 1
    used = X.any(0); Xu = X[:, used]; lam = np.where(np.arange(nf)[used] >= 400, 3.0 if law == "planes+" else 1e-3, 1e-3)
    coef = np.zeros(nf); coef[used] = np.linalg.solve(Xu.T @ Xu + np.diag(lam), Xu.T @ y)
    R = np.zeros((625, 8))
    for a in range(8):
        R[:, a] = sum(coef[c] for c in feats(P, np.full(625, a), law))
    PEN = float(os.environ.get("PEN", 0))
    if PEN:                                            # be wary of rarely-tried (posture, move) pairs
        cnt = np.zeros((625, 8)); np.add.at(cnt, ((S + 2) @ [125, 25, 5, 1], Aa), 1)
        R = R - PEN / np.sqrt(cnt + 1)
    NX = learned_nxt(S, Aa) if os.environ.get("LEARNT") == "1" else NXT
    V = np.zeros(625)
    for _ in range(150):
        V2 = (R + V[NX]).max(1); V = V2 - V2[0]
    return (R + V[NX]).argmax(1)

def drive(pol, seed, n):
    w = Worm3D(seed=seed, wheels=True); c0 = w.pts.mean(0)
    t = 0
    while t < n: t += act_seen(w, pol[ix(read_angles(w, seed - 1000))], seed - 1000)
    return float(np.linalg.norm((w.pts.mean(0) - c0)[:2]) / 0.1)

def run(seed, n=int(os.environ.get("NB", 5000))):
    rng = np.random.default_rng(seed); w = Worm3D(seed=seed, wheels=True); tried = Counter(); S, Aa, y = [], [], []
    CUR = os.environ.get("CURR", "")                  # "2": pitch-only 40%, yaw-only 40%, all 20%; "1": 50/50 planes only
    phases = {"1": [(0.5, (0, 1, 4, 5)), (1.0, (2, 3, 6, 7))], "2": [(0.4, (0, 1, 4, 5)), (0.8, (2, 3, 6, 7)), (1.0, tuple(range(8)))]}
    t = 0
    while t < n:
        allowed = next((acts for f, acts in phases[CUR] if t < f * n), tuple(range(8))) if CUR else tuple(range(8))
        st = read_angles(w, seed); c = [tried[(st, a)] if a in allowed else 10**9 for a in range(8)]; best = [a for a in range(8) if c[a] == min(c)]
        a = best[rng.integers(len(best))]; tried[(st, a)] += 1
        p0 = w.pts; t += act_seen(w, a, seed); p1 = w.pts
        S.append(st); Aa.append(a); y.append(float((p1.mean(0) - p0.mean(0))[:2] @ axis_xy(p0)))
    S, Aa, y = np.array(S), np.array(Aa), np.array(y); out = {}; trial = {}
    for law in ("full", "planes", "planes+"):
        pol = fit(S, Aa, y, law); out[law] = drive(pol, seed + 1000, 200); trial[law] = drive(pol, seed + 3000, 60)
    out["selected"] = out[max(trial, key=trial.get)]
    return out

if __name__ == "__main__":
    with Pool(8) as p: res = p.map(run, range(int(os.environ.get("S0", 700)), int(os.environ.get("S0", 700)) + 8))
    for k in res[0]:
        v = [r[k] for r in res]; print(f"{k:>9}: {np.mean(v):.2f}  {np.round(v, 1).tolist()}")
