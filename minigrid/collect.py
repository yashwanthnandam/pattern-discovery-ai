"""Transitions from standard BabyAI/MiniGrid levels with symbolic observations.
Features (egocentric 7x7 view, agent at row 6 col 3 facing up): front, front2, left, right cells as (type, colour, state),
carried object (type, colour), action. Targets: next front cell (type, colour, state) and next carried (type, colour).
Policy: random, biased toward pickup/toggle when an object is in front, so interactions actually happen."""
import gymnasium as gym
import minigrid  # noqa: F401  (registers envs)
import numpy as np

import os
MIXED = os.environ.get("POLICY", "biased") == "mixed"
CELLS = {"front": (5, 3), "front2": (4, 3), "left": (6, 2), "right": (6, 4)}
FEATS = [f"{c}_{k}" for c in CELLS for k in ("type", "colour", "state")] + ["carry_type", "carry_colour", "action"]
TARGETS = ["next_front_type", "next_front_colour", "next_front_state", "next_carry_type", "next_carry_colour"]


def carried(env):
    c = env.unwrapped.carrying
    if c is None:
        return 0, 0
    from minigrid.core.constants import OBJECT_TO_IDX, COLOR_TO_IDX
    return OBJECT_TO_IDX[c.type], COLOR_TO_IDX[c.color]


def feat(img, env, a):
    row = []
    for r, c in CELLS.values():
        row += [int(v) for v in img[c, r]]          # MiniGrid images are indexed [x, y]
    return row + list(carried(env)) + [a]


def collect(env_id, n, seed):
    env = gym.make(env_id)
    rng = np.random.default_rng(seed)
    obs, _ = env.reset(seed=seed)
    X, Y, colours = [], [], []
    for _ in range(n):
        img = obs["image"]
        fx = img[3, 5]
        if MIXED and rng.random() < 0.3:
            a = int(rng.integers(6))                      # unbiased action: covers 'pickup/toggle on nothing' too
        elif fx[0] == 4 and env.unwrapped.carrying is not None and rng.random() < 0.9:
            a = 5                                         # facing a door while carrying something: try it
        elif fx[0] in (5, 4, 7) and rng.random() < 0.5:   # key, door, box in front: try to interact
            a = int(rng.choice([3, 5]))                   # pickup or toggle
        else:
            a = int(rng.choice([0, 1, 2, 2, 2, 4]))       # left, right, forward (x3), drop
        x = feat(img, env, a)
        obs, _, term, trunc, _ = env.step(a)
        img2 = obs["image"]
        y = [int(v) for v in img2[3, 5]] + list(carried(env))
        X.append(x); Y.append(y)
        if term or trunc:
            obs, _ = env.reset(seed=int(rng.integers(1 << 30)))
    return np.array(X), np.array(Y)
