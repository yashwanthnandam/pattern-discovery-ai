"""Learned laws for ARC-AGI-3 on top of the 4x4-block view (16x16 cells).
Per cell features: own colour, 4 neighbour colours, action, click relation (cell is the clicked cell / has the clicked colour),
offset from the controlled sprite (clipped to ±3 blocks) when one was discovered. Targets: the cell's next colour.
Learner: the Occam rule-list from minigrid/generalize.py (no relations), fitted on all changed cells + an equal sample of unchanged."""
import os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "minigrid"))
import generalize as G   # noqa: E402

PAD = 16
COLS = ["own", "up", "down", "left", "right", "action", "clicked", "same_as_clicked", "dy", "dx"]


def blocks(fr):
    f = fr.reshape(16, 4, 16, 4).transpose(0, 2, 1, 3).reshape(16, 16, 16)
    out = np.zeros((16, 16), int)
    for c in range(16):
        out = np.where((f == c).sum(2) > (f == out[..., None]).sum(2), c, out)
    return out


def cell_feats(b, action, click=None, sprite=None):
    p = np.pad(b, 1, constant_values=PAD)
    up, down, left, right = p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]
    yy, xx = np.mgrid[0:16, 0:16]
    clicked = np.zeros((16, 16), int); same = np.zeros((16, 16), int)
    if click is not None:
        cy, cx = min(click[1] // 4, 15), min(click[0] // 4, 15)
        clicked[cy, cx] = 1; same = (b == b[cy, cx]).astype(int)
    if sprite is not None:
        dy = np.clip(yy - sprite[0], -3, 3) + 3; dx = np.clip(xx - sprite[1], -3, 3) + 3
    else:
        dy = dx = np.full((16, 16), 7)
    F = np.stack([b, up, down, left, right, np.full((16, 16), action), clicked, same, dy, dx], -1)
    return F.reshape(-1, len(COLS))


def sprite_pos(b, colour):
    ys, xs = np.nonzero(b == colour)
    return (int(ys.mean()), int(xs.mean())) if len(ys) else None


def dataset(transitions, sprite_colour, rng, balance=True):
    Xs, ys = [], []
    for fr, a, click, fr2 in transitions:
        b, b2 = blocks(fr), blocks(fr2)
        sp = sprite_pos(b, sprite_colour) if sprite_colour is not None else None
        Xs.append(cell_feats(b, a, click, sp)); ys.append(b2.ravel())
    X, y = np.concatenate(Xs), np.concatenate(ys)
    if balance:
        ch = np.flatnonzero(X[:, 0] != y); un = np.flatnonzero(X[:, 0] == y)
        keep = np.concatenate([ch, rng.choice(un, min(len(un), max(len(ch), 2000)), replace=False)])
        X, y = X[keep], y[keep]
    return X, y


def fit(X, y):
    return G.fit_rules(X, y, 0, False, max_rules=60)


def predict(rules, X):
    return G.apply_rules(rules, X, 0)
