"""Discover what the agent controls: for each colour, how its centroid moves under each action.
A colour is CONTROLLED if its displacement depends on the action (consistent per action, different across actions)."""
import numpy as np
from collections import defaultdict, Counter


def centroids(fr):
    out = {}
    for c in np.unique(fr):
        ys, xs = np.nonzero(fr == c)
        if 0 < len(ys) < 0.3 * fr.size:                # ignore background-sized colours
            out[int(c)] = (ys.mean(), xs.mean(), len(ys))
    return out


def discover(transitions, min_frac=0.6):
    """transitions: list of (frame, action_id, next_frame). Returns {colour: {action: (dy, dx)}} for controlled colours."""
    disp = defaultdict(lambda: defaultdict(list))
    for f, a, f2 in transitions:
        c1, c2 = centroids(f), centroids(f2)
        for c in c1.keys() & c2.keys():
            if c1[c][2] == c2[c][2]:                       # same size: a rigid move (or no move)
                disp[c][a].append((round(c2[c][0] - c1[c][0]), round(c2[c][1] - c1[c][1])))
    controlled = {}
    for c, per_a in disp.items():
        modes = {}
        for a, ds in per_a.items():
            if len(ds) < 5:
                continue
            m, k = Counter(ds).most_common(1)[0]
            if k / len(ds) >= min_frac:
                modes[a] = m
        moving = {a: m for a, m in modes.items() if m != (0, 0)}
        if len(set(moving.values())) >= 2:                # different actions move it differently
            controlled[c] = modes
    return controlled
