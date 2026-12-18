"""The worm DISCOVERS the structure of its reward law (linked 2-worm body, toy physics, curious babbling).
Law = sum of terms; each term = (a subset of joints, interacting) x own action. Joints are labelled RELATIVE to the actor:
o0,o1,o2 = own joints from the connector outward, p0,p1,p2 = partner joints from the connector outward (p0 = boundary).
Greedy growth from the empty law: candidates = add a new single-joint term, or merge a joint into an existing term (max size 3).
  testdrive: each candidate scored by a 60-turn drive on the real body; ALL drive moves count against the total budget.
  ranking  : (control, no extra moves) scored by held-out pairwise ranking accuracy of commands within the same posture.
Total budget 5000 moves. Fresh seeds 200-207. Compared with my hand-written law (own3 + p0) and solo gaits."""
import os, sys, itertools
os.environ["CURIOUS"] = "1"
import numpy as np
from collections import Counter
import linked as Lk, linked_factored as LF

P6 = LF.P                                       # (15625, 6) postures, positions: A joints 0,1,2 | B joints 3,4,5
REL = {0: [2, 1, 0, 3, 4, 5], 1: [3, 4, 5, 2, 1, 0]}   # relative label -> position, per actor
OWNONLY = False
FROM_SOLO = bool(int(os.environ.get("FROM_SOLO", "0")))
PAIRS = bool(int(os.environ.get("PAIRS", "0")))
DRIVE, REPS = int(os.environ.get("DRIVE", 60)), int(os.environ.get("REPS", 1))
NAMES = ["o0", "o1", "o2", "p0", "p1", "p2"]


def babble(seed, n):
    rng = np.random.default_rng(seed); w = Lk.linked(seed); recs = []; tried = Counter()
    for t in range(n):
        who = t % 2; J = Lk.A_J if who == 0 else Lk.B_J; s0 = tuple(w.angles)
        c = [tried[(s0, who, x)] for x in Lk.ACTS]; b = [x for x, v in zip(Lk.ACTS, c) if v == min(c)]
        a = b[rng.integers(len(b))]; tried[(s0, who, a)] += 1
        p0 = w.pts.copy(); w.act(J[a[0]], a[1]); jj = w.motor_to_joint[J[a[0]]]
        took = w.angles[jj] != s0[jj] or abs(s0[jj] + a[1]) > 2          # visible: the joint moved (or was already at its limit)
        if took or os.environ.get("CLEAN") != "1": recs.append((who, np.array(s0)[LF.DROP], Lk.ACTS.index(a), Lk.axis_disp(p0, w.pts)))
    return recs


def term_index(S, term, who):
    pos = [REL[who][r] for r in term]
    return np.dot(S[:, pos] + 2, 5 ** np.arange(len(pos) - 1, -1, -1))


def fit(recs, terms, who, idx=None):
    rows = [r for r in recs if r[0] == who] if idx is None else [recs[i] for i in idx if recs[i][0] == who]
    S = np.array([r[1] for r in rows]); A = np.array([r[2] for r in rows]); y = np.array([r[3] for r in rows])
    offs, o = [], 6                               # feature 0..5: per-action constant
    for t in terms:
        offs.append(o); o += 5 ** len(t) * 6
    X = np.zeros((len(rows), o)); X[np.arange(len(rows)), A] = 1
    for t, off in zip(terms, offs):
        X[np.arange(len(rows)), off + term_index(S, t, who) * 6 + A] = 1
    used = X.any(0)                                           # ridge on observed features only (stable; unseen features stay 0)
    Xu = X[:, used]; coef = np.zeros(X.shape[1])
    coef[used] = np.linalg.solve(Xu.T @ Xu + 1e-3 * np.eye(Xu.shape[1]), Xu.T @ y)
    def predict(Sq, a):
        v = np.full(len(Sq), coef[a])
        for t, off in zip(terms, offs):
            v += coef[off + term_index(Sq, t, who) * 6 + a]
        return v
    return predict


def policy(recs, terms):
    R = np.zeros((2, len(P6), 6)); nxt = np.zeros((2, len(P6), 6), int)
    for who in (0, 1):
        pr = fit(recs, terms, who)
        own = REL[who][:3]
        for a in range(6):
            R[who, :, a] = pr(P6, a)
            j, sg = Lk.ACTS[a]; Q = P6.copy()
            jpos = [0, 1, 2][j] if who == 0 else [3, 4, 5][j]
            Q[:, jpos] = np.clip(Q[:, jpos] + sg, -2, 2); nxt[who, :, a] = np.dot(Q + 2, 5 ** np.arange(5, -1, -1))
    p = 1.0
    if os.environ.get("STOCH") == "1":        # learn how often a command actually moves the joint (own reliability)
        ok = tot = 0
        for i in range(len(recs) - 1):
            who, s0, a, _ = recs[i]; s1 = recs[i + 1][1]; j, sg = Lk.ACTS[a]; jpos = [0, 1, 2][j] if who == 0 else [3, 4, 5][j]
            if -2 < s0[jpos] + sg < 2 or abs(s0[jpos] + sg) == 2:
                if abs(s0[jpos] + sg) <= 2: tot += 1; ok += int(s1[jpos] == s0[jpos] + sg)
        p = ok / max(tot, 1)
    same = np.arange(len(P6))
    Qf = lambda w, V: R[w] + p * V[1 - w][nxt[w]] + (1 - p) * V[1 - w][same][:, None]
    V = np.zeros((2, len(P6)))
    for _ in range(200):
        V2 = np.stack([Qf(w, V).max(1) for w in (0, 1)]); V = V2 - V2[0, 0]
    best = np.stack([Qf(w, V).argmax(1) for w in (0, 1)])
    return lambda s7, who: Lk.ACTS[best[who, LF.IDX(s7)]]


def drive(pol, seed, turns, rs):
    w = Lk.linked(seed); w.rng = np.random.default_rng(rs); p0 = w.pts.copy()
    for t in range(turns):
        who = t % 2; a = pol(tuple(w.angles), who); w.act((Lk.A_J if who == 0 else Lk.B_J)[a[0]], a[1])
    return float(np.linalg.norm(w.pts.mean(0) - p0.mean(0)))


def ranking_score(recs, terms):
    n = len(recs); tr = range(int(0.8 * n)); te = range(int(0.8 * n), n); ok = tot = 0
    for who in (0, 1):
        pr = fit(recs, terms, who, tr)
        groups = {}
        for i in te:
            if recs[i][0] == who:
                groups.setdefault(tuple(recs[i][1]), []).append(recs[i])
        for g in groups.values():
            acts = {}
            for r in g: acts.setdefault(r[2], []).append(r[3])
            if len(acts) < 2: continue
            S = np.array([g[0][1]]); items = [(a, np.mean(v), pr(S, a)[0]) for a, v in acts.items()]
            for (a1, y1, p1), (a2, y2, p2) in itertools.combinations(items, 2):
                if y1 != y2: ok += (y1 > y2) == (p1 > p2); tot += 1
    return ok / max(tot, 1)


def imagined(recs, terms, turns=200):
    """cross-fitted imagined test drive: plan with a law fit on one half of the experience, score the planned drive with a law
    fit on the other half (exact transition law: the commanded joint moves one step); both directions averaged. Costs no moves."""
    half = len(recs) // 2; A_, B_ = recs[:half], recs[half:]; out = []
    for tr, ev in ((A_, B_), (B_, A_)):
        pol = policy(tr, terms); pe = [fit(ev, terms, who) for who in (0, 1)]
        s = np.zeros(7, int); tot = 0.0
        for t in range(turns):
            who = t % 2; a = pol(tuple(s), who); s6 = np.array(s)[LF.DROP][None]
            tot += pe[who](s6, Lk.ACTS.index(a))[0]
            jpos = (Lk.A_J if who == 0 else Lk.B_J)[a[0]]; s[jpos] = np.clip(s[jpos] + a[1], -2, 2)
        out.append(tot)
    return float(np.mean(out))


def candidates(terms):
    used = {j for t in terms for j in t}; out = []; NJ = 3 if OWNONLY else 6
    for j in range(NJ):
        if j not in used: out.append(terms + [(j,)])
    if PAIRS:                                                # wider neighbourhood: a new interacting PAIR in one step
        for j, k in itertools.combinations(range(6), 2):
            if j not in used and k not in used: out.append(terms + [(j, k)])
    for i, t in enumerate(terms):
        if len(t) < 3:
            for j in range(NJ):
                if j not in t: out.append(terms[:i] + [tuple(sorted(t + (j,)))] + terms[i + 1:])
    return out


def search(seed, mode, budget=int(os.environ.get('BUDGET', 5000)), babble_n=int(os.environ.get('BABBLE', 2500))):
    if mode in ("ranking", "imagine"): babble_n = budget
    recs = babble(seed, babble_n); spent = babble_n
    terms = [(0, 1, 2)] if FROM_SOLO and not OWNONLY else []   # OWNONLY: same search over own-joint structures only        # start from what each worm learned ALONE: its own 3 joints interact
    p0 = policy(recs, terms)
    if mode == "halving":
        score = np.mean([drive(p0, seed, 60, 7 + k) for k in range(3)]); spent += 180
        p0 = None
    if p0 is None: pass
    else: score = (np.mean([drive(p0, seed, DRIVE, 7 + k) for k in range(REPS)]) if mode == "testdrive" else
             imagined(recs, terms) if mode == "imagine" else ranking_score(recs, terms))
    spent += DRIVE * REPS if mode == "testdrive" else 0
    while True:
        best = None
        if mode == "halving":                                   # cheap 20-turn screen for all, careful 3 x 60 for the top 2
            cs = candidates(terms); scr = []
            for c in cs:
                if spent + 20 > budget: break
                pc = policy(recs, c); scr.append((drive(pc, seed, 20, 3), c)); spent += 20
            for _, c in sorted(scr, key=lambda x: -x[0])[:2]:
                if spent + 180 > budget: break
                pc = policy(recs, c); s_ = np.mean([drive(pc, seed, 60, 7 + k) for k in range(3)]); spent += 180
                if best is None or s_ > best[0]: best = (s_, c)
            if best is None or best[0] <= score: break
            score, terms = best; continue
        for c in candidates(terms):
            if mode == "testdrive":
                if spent + DRIVE * REPS > budget: break
                pc = policy(recs, c); s = np.mean([drive(pc, seed, DRIVE, 7 + k) for k in range(REPS)]); spent += DRIVE * REPS
            elif mode == "imagine":
                s = imagined(recs, c)
            else:
                s = ranking_score(recs, c)
            if best is None or s > best[0]: best = (s, c)
        if best is None or best[0] <= score: break
        score, terms = best
    return terms, drive(policy(recs, terms), seed, 200, 99), spent


if __name__ == "__main__":
    mode = sys.argv[1]; out = []
    for seed in range(int(os.environ.get("S0", 200)), int(os.environ.get("S0", 200)) + 8):
        terms, d, spent = search(seed, mode)
        has_p0 = any(3 in t for t in terms)
        out.append((d, has_p0))
        print(f"seed {seed} [{mode}]: law = " + " + ".join("(" + "x".join(NAMES[j] for j in t) + ")" for t in terms) +
              f"  uses partner boundary {has_p0}  moves used {spent}  distance {d:.2f}", flush=True)
    print(f"{mode}: mean distance {np.mean([d for d, _ in out]):.2f}; boundary joint found {sum(h for _, h in out)}/8")
