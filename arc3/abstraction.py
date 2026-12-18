"""Which simplification of the frame makes the game's dynamics compact and predictable?
For several candidate state abstractions, from random play: number of distinct states (fewer = more compact) and
determinism (for (state, action) pairs seen >= 2 times, how often the next state is always the same).
The MDL-style choice: the most compact abstraction whose determinism stays high.
"""
import sys
from collections import defaultdict
from multiprocessing import Pool
import numpy as np
import agents as A


def clock_mask(frames, acts):
    """Cells that change on > 90% of steps regardless of action: clocks/counters."""
    d = np.array([a != b for a, b in zip(frames[:-1], frames[1:])])
    return d.mean(0) > 0.9


def abstractions(fr, mask):
    f = fr.copy()
    f[mask] = -1
    yield "raw", fr.tobytes()
    yield "no-clock", f.tobytes()
    b = f[:64 - 64 % 4, :64 - 64 % 4].reshape(16, 4, 16, 4)
    yield "blocks4", np.array([[np.bincount(b[i, :, j, :].ravel() + 1).argmax() for j in range(16)] for i in range(16)]).tobytes()
    cents = []
    for c in range(16):
        ys, xs = np.nonzero(f == c)
        cents.append((c, len(ys) // 4, int(ys.mean()) // 2 if len(ys) else -1, int(xs.mean()) // 2 if len(xs) else -1))
    yield "colour-centroids", str(cents).encode()


def job(game, steps=3000):
    env = A.make(game); obs = env.reset(); rng = np.random.default_rng(0)
    frames, acts = [A.frame_of(obs)], []
    for _ in range(steps):
        a = int(rng.choice(obs.available_actions))
        xy = (int(rng.integers(8)) * 8 + 4, int(rng.integers(8)) * 8 + 4) if a == 6 else (None, None)
        obs = A.act(env, a, {"x": xy[0], "y": xy[1]} if a == 6 else None)
        if obs.state.name == "GAME_OVER":
            obs = env.reset()
        acts.append((a,) + xy); frames.append(A.frame_of(obs))
    mask = clock_mask(frames, acts)
    keys = defaultdict(list)
    for fr in frames:
        for name, k in abstractions(fr, mask):
            keys[name].append(k)
    out = {"game": game, "clock_cells": int(mask.sum())}
    for name, ks in keys.items():
        trans = defaultdict(set); count = defaultdict(int)
        for s, a, s2 in zip(ks[:-1], acts, ks[1:]):
            trans[(s, a)].add(s2); count[(s, a)] += 1
        rep = [k for k, c in count.items() if c >= 2]
        det = np.mean([len(trans[k]) == 1 for k in rep]) if rep else float("nan")
        out[name] = (len(set(ks)), det, len(rep))
    return out


if __name__ == "__main__":
    games = A.DEV
    with Pool(8) as p:
        rows = p.map(job, games)
    names = ["raw", "no-clock", "blocks4", "colour-centroids"]
    print("states / determinism (pairs seen twice)  per abstraction, 3000 random steps")
    for r in rows:
        print(f"{r['game']} clock cells {r['clock_cells']:>3}: " + "  ".join(
            f"{n} {r[n][0]:>4}/{r[n][1]:.2f}({r[n][2]})" for n in names))
