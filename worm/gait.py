"""Test 2: discover a gait. Using only its discovered body plan (links, ends, wiring), the worm:
 1. reads its own posture as the bend at each middle marker (in steps of 25 deg, discovered from observations);
 2. learns from babbling: (posture, motor, sign) -> next posture and displacement along its own axis (tail end -> head end);
 3. plans the repeating cycle of actions with the best average forward displacement (value iteration on its learned model).
Compared with random wriggling and a hand-designed travelling wave. Distance = displacement along the initial axis."""
import itertools
import numpy as np
from worm import Worm, STEP
import discover_body as B


def posture(o, nb, mids):
    out = []
    for i in mids:
        a, b = nb[i]; u, v = o[a] - o[i], o[b] - o[i]
        ang = np.arctan2(u[0] * v[1] - u[1] * v[0], u @ v)
        out.append(int(np.clip(np.round((np.pi - abs(ang)) * np.sign(ang) / STEP), -2, 2)))
    return tuple(out)


def learn_and_plan(w, n_babble, rng):
    obs, acts = B.babble(w, n_babble, rng)
    return plan_from(obs, acts, w, rng)


def plan_from(obs, acts, w, rng):
    """the same learner, from any (observations, actions) record: obs[t+1] follows acts[t]."""
    links, ends, wiring = B.discover(obs, acts, w.n)
    nb = {i: [j for l in links for j in l if i in l and j != i] for i in range(w.n)}
    # order middle markers along the chain from ends[0]
    chain = [ends[0]]
    while len(chain) < w.n:
        nxt = [j for j in nb[chain[-1]] if j not in chain]
        if not nxt: break
        chain.append(nxt[0])
    mids = chain[1:-1]; tail, head = chain[0], chain[-1]
    axis = lambda o: (o[head] - o[tail]) / (np.linalg.norm(o[head] - o[tail]) + 1e-9)
    model_next, model_disp = {}, {}
    for t, (m, s) in enumerate(acts):
        p, p2 = posture(obs[t], nb, mids), posture(obs[t + 1], nb, mids)
        c, c2 = obs[t].mean(0), obs[t + 1].mean(0)
        model_next.setdefault((p, m, s), []).append(p2)
        model_disp.setdefault((p, m, s), []).append(float((c2 - c) @ axis(obs[t])))
    from collections import Counter
    model_next = {k: Counter(v).most_common(1)[0][0] for k, v in model_next.items()}   # most common outcome, not the last one
    R = {k: np.mean(v) for k, v in model_disp.items()}
    states = sorted({k[0] for k in R} | set(model_next.values()))
    A = [(m, s) for m in range(w.n_motors) for s in (-1, 1)]
    # average-reward value iteration (relative), unknown transitions excluded
    V = {s: 0.0 for s in states}
    for _ in range(300):
        V2 = {}
        for s in states:
            q = [R[(s, m, sg)] + V.get(model_next[(s, m, sg)], 0) for m, sg in A if (s, m, sg) in R]
            V2[s] = max(q) if q else 0.0
        ref = V2[states[0]]; V = {s: v - ref for s, v in V2.items()}
    def policy(o):
        p = posture(o, nb, mids)
        q = [(R[(p, m, sg)] + V.get(model_next[(p, m, sg)], 0), m, sg) for m, sg in A if (p, m, sg) in R]
        if not q:
            m, sg = A[rng.integers(len(A))]; return m, sg
        _, m, sg = max(q); return m, sg
    return policy, (links, ends, wiring), (tail, head)


def run_policy(w, choose, steps):
    o = w.observe(); start = w.pts.mean(0); ax0 = (w.pts[-1] - w.pts[0]); ax0 /= np.linalg.norm(ax0)
    for _ in range(steps):
        m, s = choose(o); o = w.act(m, s)
    return float(np.linalg.norm(w.pts.mean(0) - start))   # net distance travelled (any direction)


if __name__ == "__main__":
    import os
    NOISE, FAIL = float(os.environ.get("NOISE", 0.02)), float(os.environ.get("FAIL", 0))
    _W = Worm
    Worm = lambda n=5, seed=0: _W(n=n, seed=seed, noise=NOISE, fail=FAIL)
    res = {"learned gait": [], "random wriggling": [], "hand-designed wave": []}
    for seed in range(10):
        rng = np.random.default_rng(500 + seed)
        w = Worm(n=5, seed=seed)
        policy, _, _ = learn_and_plan(w, 2000, rng)
        w2 = Worm(n=5, seed=seed); w2.angles[:] = w.angles; w2.pts = w2._shape_with(w2.angles, w2.base, w2.heading)
        res["learned gait"].append(run_policy(w2, policy, 200))
        w3 = Worm(n=5, seed=seed)
        res["random wriggling"].append(run_policy(w3, lambda o: (int(rng.integers(w3.n_motors)), int(rng.choice([-1, 1]))), 200))
        # hand-designed travelling wave using the TRUE wiring (an engineer's gait, for reference)
        w4 = Worm(n=5, seed=seed); inv = {j: m for m, j in enumerate(w4.motor_to_joint)}
        target = lambda t: [int(np.round(2 * np.sin(t * 0.8 - j * 1.6))) for j in range(w4.n_motors)]
        tick = [0]
        def wave(o):
            tick[0] += 1; tg = target(tick[0] // w4.n_motors); j = tick[0] % w4.n_motors
            return inv[j], int(np.sign(tg[j] - w4.angles[j]) or 1)
        res["hand-designed wave"].append(run_policy(w4, wave, 200))
        # oracle-ish reference: the same planner given 20x more babbling (near-complete model)
        w5 = Worm(n=5, seed=seed); pol5, _, _ = learn_and_plan(w5, 40000, np.random.default_rng(900 + seed))
        w6 = Worm(n=5, seed=seed); w6.angles[:] = w5.angles; w6.pts = w6._shape_with(w6.angles, w6.base, w6.heading)
        res.setdefault("planner, 20x babbling", []).append(run_policy(w6, pol5, 200))
    for k, v in res.items():
        print(f"{k:>20}: distance in 200 actions {np.mean(v):.2f} body lengths (per worm {np.round(v, 1).tolist()})")
