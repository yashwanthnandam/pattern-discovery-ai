"""Transitions from PIXELS: the agent's egocentric RGB view (get_pov_render) -> perceived tiles (perceive.py).
Feature layout identical to collect.py (so the same learners and tests apply):
  <cell>_type   = discovered shape class id (door open/closed/locked are different shapes, so state is folded in)
  <cell>_colour = colour id (nearest named colour; names only define the train/test split, learners never use meaning)
  <cell>_state  = 0
Carried object: NOT visible in MiniGrid pixels. Prior (stated): after 'pickup', if the object in front vanished, the agent now carries it;
after 'drop', if an object appeared in front, it carries nothing.
Also returns the symbolic transitions (collect.py layout) of the same steps, used ONLY to define evaluation subsets."""
import numpy as np
import gymnasium as gym
import minigrid  # noqa
from minigrid.core.constants import COLORS, COLOR_TO_IDX
import collect as M
import perceive as P

SHAPES = {"empty": 1}
NAMES = list(COLORS)
RGB = np.array([COLORS[n] for n in NAMES])


def colour_id(rgb):
    if rgb == (0, 0, 0):
        return 0
    v = np.array(rgb, float); v = v / max(v.max(), 1)            # compare hue, not brightness (locked doors are drawn dimmed)
    R = RGB / RGB.max(1, keepdims=True)
    return COLOR_TO_IDX[NAMES[int(np.abs(R - v).sum(1).argmin())]]


def shape_id(h):
    if h not in SHAPES:
        SHAPES[h] = len(SHAPES) + 10            # discovered classes get fresh ids
    return SHAPES[h]


CELL, _EST = None, []
POS = {"front": (3, 5), "front2": (3, 4), "left": (2, 6), "right": (4, 6)}


def perceive(env, tile=8):
    u = env.unwrapped
    grid, vis = u.gen_obs_grid()                               # the agent's egocentric partial view
    img = grid.render(tile, agent_pos=(u.agent_view_size // 2, u.agent_view_size - 1), agent_dir=3, highlight_mask=None)
    global CELL
    if CELL is None:                                           # calibrate once: most common estimate over the first frames
        _EST.append(P.cell_size(img))
        p = max(set(_EST), key=_EST.count)
        if len(_EST) >= 20:
            CELL = p
    else:
        p = CELL
    T = P.tiles(img, p)
    if POS["front"] not in T:                                  # estimate too coarse for this frame: try smaller candidates
        for q in sorted(set(_EST) | {e // 2 for e in _EST}):
            T = P.tiles(img, q)
            if POS["front"] in T and q >= 4:
                break
    out = {}
    for c, xy in POS.items():
        h, c1, _ = T[xy]
        out[c] = (shape_id(h), colour_id(c1) if h != "empty" else 0)
    return out


def row(view, carry, a):
    r = []
    for c in ("front", "front2", "left", "right"):
        r += [view[c][0], view[c][1], 0]
    return r + list(carry) + [a]


def collect(env_id, n, seed, tile=8):
    env = gym.make(env_id); rng = np.random.default_rng(seed)
    obs, _ = env.reset(seed=seed)
    Xp, Yp, Xs, Ys = [], [], [], []
    view = perceive(env, tile); carry = (0, 0)
    for _ in range(n):
        img = obs["image"]; fx = img[3, 5]
        if M.MIXED and rng.random() < 0.3:
            a = int(rng.integers(6))
        elif fx[0] == 4 and env.unwrapped.carrying is not None and rng.random() < 0.9:
            a = 5
        elif fx[0] in (5, 4, 7) and rng.random() < 0.5:
            a = int(rng.choice([3, 5]))
        else:
            a = int(rng.choice([0, 1, 2, 2, 2, 4]))
        xs = M.feat(img, env, a); xp = row(view, carry, a)
        obs, _, term, trunc, _ = env.step(a)
        view2 = perceive(env, tile)
        if a == 3 and view["front"][0] != 1 and view2["front"][0] == 1 and carry == (0, 0):
            carry2 = view["front"]
        elif a == 4 and carry != (0, 0) and view["front"][0] == 1 and view2["front"][0] != 1:
            carry2 = (0, 0)
        else:
            carry2 = carry
        Xp.append(xp); Yp.append([view2["front"][0], view2["front"][1], 0, carry2[0], carry2[1]])
        Xs.append(xs); Ys.append([int(v) for v in obs["image"][3, 5]] + list(M.carried(env)))
        view, carry = view2, carry2
        if term or trunc:
            obs, _ = env.reset(seed=int(rng.integers(1 << 30))); view = perceive(env, tile); carry = (0, 0)
    return np.array(Xp), np.array(Yp), np.array(Xs), np.array(Ys)
