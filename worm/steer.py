"""Learned steering. From the same babbling, the worm learns per (posture, motor, sign): next posture, forward displacement
along its own tail->head axis, and the change in its heading. It then plans three repeating gaits on its learned model,
maximising forward + k * turning for k in {-K, 0, +K} (right / straight / left). To reach a target it switches gait by the
target's bearing. Test: reach random targets 8 body lengths away (success = within 1.5 body lengths, 400 actions).
Baseline: the straight gait only (the previous result)."""
import sys
from collections import Counter
import numpy as np
from mjworm import MjWorm
import discover_body as B
import gait as Gt


def learn(w, n_babble, rng):
    obs, acts = B.babble(w, n_babble, rng)
    links, ends, wiring = B.discover(obs, acts, w.n)
    nb = {i: [j for l in links for j in l if i in l and j != i] for i in range(w.n)}
    chain = [ends[0]]
    while len(chain) < w.n:
        chain.append([j for j in nb[chain[-1]] if j not in chain][0])
    mids, tail, head = chain[1:-1], chain[0], chain[-1]
    def pose(o):
        a = o[head] - o[tail]; return o.mean(0), np.arctan2(a[1], a[0])
    nxt, fwd, turn = {}, {}, {}
    for t, (m, s) in enumerate(acts):
        p, p2 = Gt.posture(obs[t], nb, mids), Gt.posture(obs[t + 1], nb, mids)
        (c, h), (c2, h2) = pose(obs[t]), pose(obs[t + 1])
        k = (p, m, s)
        nxt.setdefault(k, []).append(p2)
        fwd.setdefault(k, []).append(float((c2 - c) @ np.array([np.cos(h), np.sin(h)])))
        turn.setdefault(k, []).append(float(np.angle(np.exp(1j * (h2 - h)))))
    nxt = {k: Counter(v).most_common(1)[0][0] for k, v in nxt.items()}
    F = {k: np.mean(v) for k, v in fwd.items()}; T = {k: np.mean(v) for k, v in turn.items()}
    states = sorted({k[0] for k in F} | set(nxt.values()))
    A = [(m, s) for m in range(w.n_motors) for s in (-1, 1)]
    def plan(kw):
        V = {s: 0.0 for s in states}
        for _ in range(200):
            V2 = {s: max([F[(s, m, g)] + kw * T[(s, m, g)] + V.get(nxt[(s, m, g)], 0) for m, g in A if (s, m, g) in F] or [0])
                  for s in states}
            ref = V2[states[0]]; V = {s: v - ref for s, v in V2.items()}
        def pol(o):
            p = Gt.posture(o, nb, mids)
            q = [(F[(p, m, g)] + kw * T[(p, m, g)] + V.get(nxt[(p, m, g)], 0), m, g) for m, g in A if (p, m, g) in F]
            if not q:
                return A[rng.integers(len(A))]
            return max(q)[1:]
        return pol
    return plan, pose, (tail, head)


def reach(w, gaits, pose, target, steps=400, steer=True):
    for t in range(steps):
        o = w.observe(); c, h = pose(o)
        d = target - c
        if np.linalg.norm(d) < 1.5:
            return True, t
        bearing = np.angle(np.exp(1j * (np.arctan2(d[1], d[0]) - h)))
        g = "straight" if (not steer or abs(bearing) < 0.4) else ("left" if bearing > 0 else "right")
        w.act(*gaits[g](o))
    return False, steps


if __name__ == "__main__":
    K = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
    res = {"steering": [], "straight only": []}
    for seed in range(6):
        rng = np.random.default_rng(seed)
        plan, pose, _ = learn(MjWorm(seed=seed), 1500, rng)
        gaits = {"straight": plan(0.0), "left": plan(+K), "right": plan(-K)}
        for trial in range(4):
            ang = np.random.default_rng(100 * seed + trial).uniform(-np.pi, np.pi)
            for name, st in (("steering", True), ("straight only", False)):
                w = MjWorm(seed=seed)
                c0, _ = pose(w.observe())
                ok, t = reach(w, gaits, pose, c0 + 8 * np.array([np.cos(ang), np.sin(ang)]), steer=st)
                res[name].append(ok)
        print(f"worm {seed}: steering {sum(res['steering'][-4:])}/4, straight-only {sum(res['straight only'][-4:])}/4", flush=True)
    for k, v in res.items():
        print(f"{k:>14}: reached {sum(v)}/{len(v)} targets")
