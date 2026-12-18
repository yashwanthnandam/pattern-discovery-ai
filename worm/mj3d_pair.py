"""3D headline: two flat wheeled worms joined head-to-tail in MuJoCo with gravity (10 segments; joint 4 = rigid connector).
Worm A controls joints [0,1,2,3], worm B [5,6,7,8]; they take turns. Each worm's reward law (ridge, additive one-hot terms x action):
  own        : own 4 angles (625 postures)
  hand       : own + partner's nearest joint (p0)
  discovered : search from the solo law (own), greedily adding partner terms (single partner joint, partner pair, or own-joint x
               partner-joint), chosen by short test drives that count toward the budget (as in Rounds 82-89)
Planning: average-reward value iteration over the joint posture of both worms (5^8 states), exact transitions, alternating turns.
Baseline: one travelling wave over all 8 joints, tuned centrally by random search at the same budget (straightens first).
Distance: centre displacement (segments) per 200 turns. Seeds S0..S0+7; random start heading/posture if RANDSTART=1."""
import os, itertools
import numpy as np
from collections import Counter
from multiprocessing import Pool
os.environ.setdefault("BODY", "flat")
from mj3d import Worm3D

AJ, BJ = [0, 1, 2, 3], [5, 6, 7, 8]
OWN = {0: AJ, 1: BJ}
PART = {0: [5, 6, 7, 8], 1: [3, 2, 1, 0]}          # partner joints, nearest the connector first (p0..p3)
ALLJ = AJ + BJ                                      # the 8 movable joints -> state digits
ACT = [(k, s) for k in range(4) for s in (-1, 1)]   # (own joint index, sign)
NS = 5 ** 8
PW = 5 ** np.arange(7, -1, -1)
BUDGET = int(os.environ.get("BUDGET", 10000)); DRIVE = 60
S_ALL = None

def pair(seed): return Worm3D(n=10, seed=seed, wheels=True)

def state(w): return np.array([w.angles[j] for j in ALLJ])

def sidx(S): return (np.asarray(S) + 2) @ PW

def axis_disp(p0, p1):
    a = (p0[-1] - p0[0])[:2]; a /= np.linalg.norm(a) + 1e-9
    return float((p1.mean(0) - p0.mean(0))[:2] @ a)

def babble(seed, n):
    rng = np.random.default_rng(seed); w = pair(seed); recs = []; tried = Counter()
    for t in range(n):
        who = t % 2; s = state(w); own = tuple(s[[ALLJ.index(j) for j in OWN[who]]])
        c = [tried[(who, own, a)] for a in range(8)]; b = [a for a in range(8) if c[a] == min(c)]
        a = b[rng.integers(len(b))]; tried[(who, own, a)] += 1
        p0 = w.pts; k, sg = ACT[a]; w.act(OWN[who][k], sg); recs.append((who, s, a, axis_disp(p0, w.pts)))
    return recs

def term_cols(S, who, term):
    """term: tuple of ('o', i) / ('p', i) -> combined one-hot index over those joints' angles"""
    idx = np.zeros(len(S), int)
    for kind, i in term:
        j = (OWN[who] if kind == "o" else PART[who])[i]; idx = idx * 5 + (S[:, ALLJ.index(j)] + 2)
    return idx

def fit_R(recs, who, terms):
    rows = [r for r in recs if r[0] == who]; S = np.array([r[1] for r in rows]); A = np.array([r[2] for r in rows])
    y = np.array([r[3] for r in rows]); offs = []; nf = 0
    for t in terms: offs.append(nf); nf += 5 ** len(t) * 8
    X = np.zeros((len(rows), nf)); r_ = np.arange(len(rows))
    for t, o in zip(terms, offs): X[r_, o + term_cols(S, who, t) * 8 + A] = 1
    used = X.any(0); Xu = X[:, used]; coef = np.zeros(nf)
    coef[used] = np.linalg.solve(Xu.T @ Xu + 1e-3 * np.eye(Xu.shape[1]), Xu.T @ y)
    cnt = np.zeros(nf); cnt[used] = Xu.sum(0)
    Sall = S_ALL; R = np.zeros((NS, 8))
    for t, o in zip(terms, offs):
        ci = term_cols(Sall, who, t)
        for a in range(8): R[:, a] += coef[o + ci * 8 + a]
    # wariness on the own-posture term (first term): rarely tried (posture, move) pairs are discounted
    ci = term_cols(Sall, who, terms[0])
    for a in range(8): R[:, a] -= 0.005 / np.sqrt(cnt[offs[0] + ci * 8 + a] + 1)
    return R

NXT = None
def policy(recs, terms_by_who):
    R = [fit_R(recs, w_, terms_by_who[w_]) for w_ in (0, 1)]
    V = np.zeros((2, NS))
    for _ in range(80):
        V2 = np.stack([(R[w_] + V[1 - w_][NXT[w_]]).max(1) for w_ in (0, 1)]); V = V2 - V2[0, 0]
    best = np.stack([(R[w_] + V[1 - w_][NXT[w_]]).argmax(1) for w_ in (0, 1)])
    return lambda s, who: best[who, sidx(s)]

def drive(pol, seed, turns):
    w = pair(seed); c0 = w.pts.mean(0)
    for t in range(turns):
        who = t % 2; a = pol(state(w), who); k, sg = ACT[a]; w.act(OWN[who][k], sg)
    return float(np.linalg.norm((w.pts.mean(0) - c0)[:2]) / 0.1)

def cands(terms):
    have = set(terms); out = []
    for i in range(4):
        for t in [(("p", i),)] + [(("p", i), ("p", k)) for k in range(i + 1, 4)] + [(("o", k), ("p", i)) for k in range(4)]:
            if t not in have: out.append(terms + [t])
    return out

def init():
    global S_ALL, NXT
    S_ALL = np.array(list(itertools.product(range(-2, 3), repeat=8)))
    NXT = np.zeros((2, NS, 8), int)
    for who in (0, 1):
        for a, (k, sg) in enumerate(ACT):
            Q = S_ALL.copy(); c = ALLJ.index(OWN[who][k]); Q[:, c] = np.clip(Q[:, c] + sg, -2, 2); NXT[who, :, a] = sidx(Q)

def run(seed):
    init()
    own_t = [(("o", 0), ("o", 1), ("o", 2), ("o", 3))]
    recs = babble(seed, BUDGET); out = {}
    out["own"] = drive(policy(recs, {0: own_t, 1: own_t}), seed + 1000, 200)
    hand = own_t + [(("p", 0),)]; out["hand"] = drive(policy(recs, {0: hand, 1: hand}), seed + 1000, 200)
    # discovered: babble on (budget - search drives); both worms share the term structure; greedy, up to 2 additions
    n_search = int(os.environ.get("SEARCH", 1600)); r2 = recs[:BUDGET - n_search]; spent = 0
    terms = own_t; best = drive(policy(r2, {0: terms, 1: terms}), seed + 3000, DRIVE); spent += DRIVE
    rng = np.random.default_rng(seed)
    for step in range(2):
        cs = cands(terms); rng.shuffle(cs); improved = None
        for c in cs:
            if spent + DRIVE > n_search: break
            sc = drive(policy(r2, {0: c, 1: c}), seed + 3000, DRIVE); spent += DRIVE
            if sc > best: best, improved = sc, c
        if improved is None: break
        terms = improved
    out["discovered"] = drive(policy(r2, {0: terms, 1: terms}), seed + 1000, 200)
    out["terms"] = terms
    return out

if __name__ == "__main__":
    s0 = int(os.environ.get("S0", 720)); n = int(os.environ.get("N", 8))
    with Pool(min(n, 4)) as p: res = p.map(run, range(s0, s0 + n))
    for k in ("own", "hand", "discovered"):
        v = [r[k] for r in res]; print(f"{k:>11}: {np.mean(v):.2f}  {np.round(v, 1).tolist()}")
    print("discovered > own:", sum(r["discovered"] > r["own"] for r in res), "/", n)
    print("terms:", [" + ".join("x".join(f"{a}{b}" for a, b in t) for t in r["terms"][1:]) or "-" for r in res])
