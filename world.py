"""A tiny physical world with hidden laws the learner must discover.

Cell types: empty, wall, agent, box, gem, hole.
Hidden laws (never shown to the learner):
  - agent moves into empty/gem cells (gem is consumed)
  - agent pushes a box if the cell beyond it is empty/gem (gem is crushed)
  - a box pushed into a hole fills it (both vanish, floor remains)
  - walls, holes, and blocked boxes stop the agent
"""
import numpy as np

EMPTY, WALL, AGENT, BOX, GEM, HOLE = range(6)
N_TYPES = 6
NAMES = ["empty", "wall", "agent", "box", "gem", "hole"]
DIRS = [(-1, 0), (0, 1), (1, 0), (0, -1)]  # up, right, down, left

TRAIN_DIST = dict(size=7, probs=[0.55, 0.10, 0.15, 0.10, 0.10])   # empty wall box gem hole
OOD_DIST = dict(size=15, probs=[0.30, 0.15, 0.30, 0.10, 0.15])


def random_world(rng, size, probs):
    interior_types = np.array([EMPTY, WALL, BOX, GEM, HOLE])
    g = rng.choice(interior_types, size=(size, size), p=probs).astype(np.int8)
    g[0, :] = g[-1, :] = g[:, 0] = g[:, -1] = WALL
    r, c = rng.integers(1, size - 1, size=2)
    g[r, c] = AGENT
    return g


def find_agent(g):
    r, c = np.argwhere(g == AGENT)[0]
    return int(r), int(c)


def step(g, a):
    g = g.copy()
    r, c = find_agent(g)
    dr, dc = DIRS[a]
    r1, c1 = r + dr, c + dc
    t = g[r1, c1]
    if t in (EMPTY, GEM):
        g[r, c], g[r1, c1] = EMPTY, AGENT
    elif t == BOX:
        r2, c2 = r1 + dr, c1 + dc
        b = g[r2, c2]
        if b in (EMPTY, GEM):
            g[r, c], g[r1, c1], g[r2, c2] = EMPTY, AGENT, BOX
        elif b == HOLE:
            g[r, c], g[r1, c1], g[r2, c2] = EMPTY, AGENT, EMPTY
    return g


def test_set(rng, dist, n):
    """Random (state, action, next_state) triples."""
    out = []
    for _ in range(n):
        g = random_world(rng, **dist)
        a = int(rng.integers(4))
        out.append((g, a, step(g, a)))
    return out


def is_interaction(g, a):
    """True if the action targets a non-empty cell (where the physics is non-trivial)."""
    r, c = find_agent(g)
    dr, dc = DIRS[a]
    return g[r + dr, c + dc] != EMPTY
