"""Test 1: can the worm discover its own body plan from random motor babbling? (no labels)
Laws it looks for, from observations only:
 (a) LINKS: pairs of markers whose distance never changes (rigid segments) -> the body graph; a chain if it is a path.
 (b) WIRING: for each motor, which marker's local angle (between its two links) changes when that motor fires.
 (c) ENDS: the two markers with one link each.
Scored against the hidden truth. Also: how many babbling actions are needed."""
import sys
import numpy as np
from worm import Worm


def babble(w, n, rng):
    obs = [w.observe()]; acts = []
    for _ in range(n):
        m, s = int(rng.integers(w.n_motors)), int(rng.choice([-1, 1]))
        obs.append(w.act(m, s)); acts.append((m, s))
    return np.array(obs), acts


def discover(obs, acts, n):
    D = np.linalg.norm(obs[:, :, None, :] - obs[:, None, :, :], axis=3)     # T x n x n distances
    spread = D.std(0)
    # rigid links = the pairs whose distance varies least: cut at the largest gap in the sorted spreads (no fixed threshold)
    pairs = sorted((spread[a, b], a, b) for a in range(n) for b in range(a + 1, n))
    vals = np.array([p[0] for p in pairs]); k = int(np.argmax(np.diff(np.log(vals + 1e-6)))) + 1
    rigid = [(D[:, a, b].mean(), a, b) for _, a, b in pairs[:k]]
    # neighbours = the SHORTEST rigid connections that join everything (minimum spanning tree): a frozen joint makes markers
    # across it rigid too, but they are farther apart than true neighbours
    parent = list(range(n)); links = set()
    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    for _, a, b in sorted(rigid):
        if root(a) != root(b):
            parent[root(a)] = root(b); links.add((a, b))
    deg = {i: sum(i in l for l in links) for i in range(n)}
    ends = sorted(i for i in range(n) if deg[i] == 1)
    # local angle at each middle marker (between its two linked neighbours)
    nb = {i: [j for l in links for j in l if i in l and j != i] for i in range(n)}
    def angle(o, i):
        a, b = nb[i]
        u, v = o[a] - o[i], o[b] - o[i]
        return np.arctan2(u[0] * v[1] - u[1] * v[0], u @ v)
    wiring = {}
    for m in range(n - 2):
        change = np.zeros(n)
        for t, (mm, s) in enumerate(acts):
            if mm != m:
                continue
            for i in range(n):
                if len(nb[i]) == 2:
                    change[i] += abs(np.angle(np.exp(1j * (angle(obs[t + 1], i) - angle(obs[t], i)))))
        wiring[m] = int(change.argmax())
    return links, ends, wiring


def truth(w):
    pos_of_colour = {c: p for p, c in enumerate(w.colour_of_marker)}
    links = {tuple(sorted((w.colour_of_marker[p], w.colour_of_marker[p + 1]))) for p in range(w.n - 1)}
    ends = sorted([w.colour_of_marker[0], w.colour_of_marker[-1]])
    # joint j bends at chain position j+1
    wiring = {m: int(w.colour_of_marker[j + 1]) for m, j in enumerate(w.motor_to_joint)}
    return links, ends, wiring


if __name__ == "__main__":
    import os
    NOISE, FAIL = float(os.environ.get("NOISE", 0.02)), float(os.environ.get("FAIL", 0))
    for n_act in (50, 100, 300):
        ok_l = ok_e = ok_w = 0; trials = 20
        for seed in range(trials):
            w = Worm(n=5, seed=seed, noise=NOISE, fail=FAIL); rng = np.random.default_rng(100 + seed)
            obs, acts = babble(w, n_act, rng)
            L, E, W = discover(obs, acts, w.n)
            tL, tE, tW = truth(w)
            ok_l += L == tL; ok_e += E == tE; ok_w += W == tW
        print(f"{n_act:>4} babbling actions: body links right {ok_l}/{trials}, ends right {ok_e}/{trials}, motor wiring right {ok_w}/{trials}")
