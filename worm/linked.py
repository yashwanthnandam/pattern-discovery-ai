"""Two worms linked tail-to-head by a rigid connector (toy physics, 20% servo failures). Each worm controls only its own 3
joints; they take turns (A, B, A, B, ...). Posture is read directly (body discovery was tested separately).
Conditions (equal babbling budget, shared random babbling on the linked body unless noted):
 (a) solo gaits: each worm learned its gait ALONE (on a solo body), then runs it unchanged on the linked body
 (b) independent learners: each learns on the linked body from its OWN posture only, treating the partner as environment
 (b2) independent learners that also see the partner's posture (6-joint state), each planning only its own moves,
      assuming the partner continues as observed in babbling
 (c) one central learner over all 6 joints with alternating turns (upper bound in principle; sparse data)
 (d) a single worm alone (same number of its own moves)
Distance in segment lengths per 200 turns."""
import sys
from collections import Counter, defaultdict
import numpy as np, os
from worm import Worm
CURIOUS = bool(os.environ.get('CURIOUS'))

A_J, B_J = [0, 1, 2], [4, 5, 6]          # joint 3 = rigid connector
ACTS = [(j, s) for j in range(3) for s in (-1, 1)]


def linked(seed):
    w = Worm(9, seed=seed, noise=0.0, fail=0.2); w.motor_to_joint = np.arange(7); return w


def solo(seed):
    w = Worm(5, seed=seed, noise=0.0, fail=0.2); w.motor_to_joint = np.arange(3); return w


def axis_disp(p0, p1):
    ax = p0[-1] - p0[0]; ax /= np.linalg.norm(ax) + 1e-9
    return float((p1.mean(0) - p0.mean(0)) @ ax)


def plan(model, states, acts, iters=150):
    """average-reward value iteration on a learned tabular model: model[(s,a)] = (next, reward)."""
    V = defaultdict(float)
    for _ in range(iters):
        V2 = {}
        for s in states:
            q = [model[(s, a)][1] + V[model[(s, a)][0]] for a in acts if (s, a) in model]
            V2[s] = max(q) if q else 0.0
        ref = next(iter(V2.values())); V = defaultdict(float, {s: v - ref for s, v in V2.items()})
    def pol(s, rng):
        q = [(model[(s, a)][1] + V[model[(s, a)][0]], a) for a in acts if (s, a) in model]
        return max(q)[1] if q else acts[rng.integers(len(acts))]
    return pol


def fit(records):
    nxt, rew = defaultdict(list), defaultdict(list)
    for s, a, s2, r in records:
        nxt[(s, a)].append(s2); rew[(s, a)].append(r)
    model = {k: (Counter(v).most_common(1)[0][0], float(np.mean(rew[k]))) for k, v in nxt.items()}
    states = {k[0] for k in model} | {v[0] for v in model.values()}
    return model, states


def run(seed, budget):
    rng = np.random.default_rng(seed)
    # ---- shared random babbling on the linked body (turns alternate)
    w = linked(seed); recs = []; tried = Counter()
    for t in range(budget):
        who = t % 2; J = A_J if who == 0 else B_J
        s0 = tuple(w.angles)
        if CURIOUS:                                          # least-tried command in (full posture, whose turn)
            c = [tried[(s0, who, x)] for x in ACTS]; best = [x for x, v in zip(ACTS, c) if v == min(c)]
            a = best[rng.integers(len(best))]; tried[(s0, who, a)] += 1
        else:
            a = ACTS[rng.integers(6)]
        p0 = w.pts.copy()
        w.act(J[a[0]], a[1]); recs.append((who, s0, a, tuple(w.angles), axis_disp(p0, w.pts)))
    # (b) own posture only; transition = own posture after own move + partner's following move, reward over both moves
    pols = {}
    for who in (0, 1):
        J = A_J if who == 0 else B_J; mine = []
        for i in range(len(recs) - 1):
            wh, s0, a, s1, r = recs[i]
            if wh != who: continue
            _, _, _, s2, r2 = recs[i + 1]
            mine.append((tuple(s0[j] for j in J), a, tuple(s2[j] for j in J), r + r2))
        m, st = fit(mine); pols[("b", who)] = (plan(m, st, ACTS), J, "own")
        # (b2) sees the full 6-joint state
        mine2 = []
        for i in range(len(recs) - 1):
            wh, s0, a, s1, r = recs[i]
            if wh != who: continue
            _, _, _, s2, r2 = recs[i + 1]
            mine2.append((s0, a, s2, r + r2))
        m, st = fit(mine2); pols[("b2", who)] = (plan(m, st, ACTS), J, "full")
    # (c) central: state = (full posture, whose turn)
    cen = [((s0, wh), a, (s1, 1 - wh), r) for wh, s0, a, s1, r in recs]
    m, st = fit(cen); pc = plan(m, st, ACTS)
    # (a) solo gaits learned alone with the same per-worm budget
    for who in (0, 1):
        ws = solo(seed * 10 + who); rec = []
        for t in range(budget // 2):
            a = ACTS[rng.integers(6)]; p0 = ws.pts.copy(); s0 = tuple(ws.angles)
            ws.act(a[0], a[1]); rec.append((s0, a, tuple(ws.angles), axis_disp(p0, ws.pts)))
        m, st = fit(rec); pols[("a", who)] = (plan(m, st, ACTS), A_J if who == 0 else B_J, "own")
    out = {}
    def go(choose):
        w = linked(seed); w.rng = np.random.default_rng(99); p0 = w.pts.copy()
        for t in range(200):
            who = t % 2; j, s = choose(w, who); w.act(j, s)
        return float(np.linalg.norm(w.pts.mean(0) - p0.mean(0)))
    for c in ("a", "b", "b2"):
        def choose(w, who, c=c):
            pol, J, view = pols[(c, who)]
            st = tuple(w.angles[j] for j in J) if view == "own" else tuple(w.angles)
            a = pol(st, rng); return J[a[0]], a[1]
        out[c] = go(choose)
    out["c"] = go(lambda w, who: (lambda a: ((A_J if who == 0 else B_J)[a[0]], a[1]))(pc((tuple(w.angles), who), rng)))
    out["random"] = go(lambda w, who: ((A_J if who == 0 else B_J)[rng.integers(3)], int(rng.choice([-1, 1]))))
    # (d) single worm alone, 200 of its own moves, gait from budget//2 babbling
    ws = solo(seed); rec = []
    for t in range(budget // 2):
        a = ACTS[rng.integers(6)]; p0 = ws.pts.copy(); s0 = tuple(ws.angles)
        ws.act(a[0], a[1]); rec.append((s0, a, tuple(ws.angles), axis_disp(p0, ws.pts)))
    m, st = fit(rec); ps = plan(m, st, ACTS); ws = solo(seed); ws.rng = np.random.default_rng(99); p0 = ws.pts.copy()
    for t in range(200):
        a = ps(tuple(ws.angles), rng); ws.act(*a)
    out["d"] = float(np.linalg.norm(ws.pts.mean(0) - p0.mean(0)))
    return out


if __name__ == "__main__":
    budget = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
    names = {"a": "(a) solo gaits, unchanged", "b": "(b) independent, own posture", "b2": "(b2) independent, sees partner",
             "c": "(c) central brain, 6 joints", "random": "random", "d": "(d) one worm alone"}
    rows = [run(s, budget) for s in range(int(sys.argv[2]) if len(sys.argv) > 2 else 4)]
    print(f"babbling budget {budget}; distance (segments) in 200 turns, mean over {len(rows)} seeds")
    for k, n in names.items():
        v = [r[k] for r in rows]; print(f"  {n:>32}: {np.mean(v):6.2f}  {np.round(v, 1).tolist()}")
