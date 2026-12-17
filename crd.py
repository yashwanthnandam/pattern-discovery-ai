"""Causal Rule Discoverer (CRD).

A learner that does not fit one big function. It treats the world as a set of tiny,
independent local laws and runs a scientific loop:

  1. LOCALITY    - assume effects of an action are near the actor; widen the radius
                   only when an observation proves a change happened farther away.
  2. SPARSITY    - for each cell of the neighbourhood, find the *smallest* set of
                   input cells that perfectly determines its next value (Occam search).
  3. SYMMETRY    - hold competing "frames" (absolute coordinates vs. action-aligned
                   coordinates); keep whichever gives the shortest description (MDL).
  4. EXPERIMENT  - when several equally simple laws explain the past but disagree
                   about what the next action will do, take that action.

No gradients, no backprop, no pretraining. Everything is counts and set search.
"""
import itertools
import math
import numpy as np
from world import WALL, N_TYPES, find_agent, step

BASE = 7  # > max symbol value (6 cell types, 4 actions)


def window(g, center, R):
    p = np.pad(g, R, constant_values=WALL)
    r, c = center
    return p[r:r + 2 * R + 1, c:c + 2 * R + 1]


class Frame:
    """A coordinate system in which laws are written."""

    def __init__(self, name, R):
        self.name, self.R = name, R
        self.rotated = name == "action-aligned"
        self.n_cells = (2 * R + 1) ** 2
        self.D = self.n_cells + (0 if self.rotated else 1)

    def encode(self, g, a, center=None):
        w = window(g, center or find_agent(g), self.R)
        if self.rotated:
            return np.rot90(w, a).ravel().copy()  # action direction always points "up"
        return np.append(w.ravel(), a)

    def target(self, g_next, center, a):
        w = window(g_next, center, self.R)
        return (np.rot90(w, a) if self.rotated else w).ravel().copy()

    def decode(self, g, a, y):
        R = self.R
        w = y.reshape(2 * R + 1, 2 * R + 1)
        if self.rotated:
            w = np.rot90(w, -a)
        out = g.copy()
        r, c = find_agent(g)
        H, W = g.shape
        for i in range(2 * R + 1):
            for j in range(2 * R + 1):
                rr, cc = r + i - R, c + j - R
                if 0 <= rr < H and 0 <= cc < W:
                    out[rr, cc] = w[i, j]
        return out

    def cell_name(self, idx):
        if idx == self.n_cells:
            return "action"
        R = self.R
        i, j = divmod(idx, 2 * R + 1)
        if not self.rotated:
            return f"cell(dr={i - R:+d},dc={j - R:+d})"
        fwd, side = R - i, j - R
        if fwd == 0 and side == 0:
            return "self"
        return f"cell(fwd={fwd:+d},side={side:+d})"


class RuleModel:
    """One minimal law per output cell, found by exhaustive Occam search."""

    def __init__(self, frame, K=3):
        self.frame, self.K = frame, K

    def fit(self, X, Y):
        N, D = X.shape
        self.N = N
        n_out = Y.shape[1]
        powers = BASE ** np.arange(self.K)
        self.committee = [None] * n_out           # list of (subset, table) per output
        best = [(math.inf, None, None)] * n_out   # fallback (errors, subset, table)
        unsolved = set(range(n_out))
        for size in range(self.K + 1):
            if not unsolved:
                break
            found = {j: [] for j in unsolved}
            for S in itertools.combinations(range(D), size):
                keys = X[:, S] @ powers[:size] if size else np.zeros(N, np.int64)
                uk, inv = np.unique(keys, return_inverse=True)
                nk = len(uk)
                for j in unsolved:
                    counts = np.bincount(inv * N_TYPES + Y[:, j],
                                         minlength=nk * N_TYPES).reshape(nk, N_TYPES)
                    err = N - counts.max(1).sum()
                    if err == 0 or err < best[j][0]:
                        table = dict(zip(uk.tolist(), counts.argmax(1).tolist()))
                        if err == 0:
                            found[j].append((S, table))
                        if err < best[j][0]:
                            best[j] = (err, S, table)
            for j, members in found.items():
                if members:
                    self.committee[j] = members
                    unsolved.discard(j)
        self.errors = [0] * n_out
        for j in unsolved:  # no exact law within K inputs: keep the best approximate one
            self.committee[j] = [(best[j][1], best[j][2])]
            self.errors[j] = best[j][0]
        self.powers = powers
        return self

    def description_length(self):
        """Minimum Description Length: bits for the laws + bits for their exceptions."""
        D, T, N = self.frame.D, N_TYPES, max(self.N, 2)
        model = sum(len(c[0][0]) * math.log2(D) + len(c[0][1]) * math.log2(T)
                    for c in self.committee)
        data = sum(e * (math.log2(N) + math.log2(T)) for e in self.errors)
        return model + data

    def _votes(self, x, j):
        votes = []
        for S, table in self.committee[j]:
            k = int(x[list(S)] @ self.powers[:len(S)]) if S else 0
            votes.append(table.get(k))
        return votes

    def predict(self, x):
        y = np.empty(self.frame.n_cells, np.int8)
        for j in range(self.frame.n_cells):
            known = [v for v in self._votes(x, j) if v is not None]
            # Unseen situation: fall back to inertia (things stay as they are).
            y[j] = max(set(known), key=known.count) if known else x[j]
        return y

    def surprise_potential(self, x):
        """How many cells do my competing hypotheses disagree about (or never saw)?"""
        score = 0
        for j in range(self.frame.n_cells):
            v = self._votes(x, j)
            if None in v or len(set(v)) > 1:
                score += 1
        return score

    def laws(self):
        out = []
        for j, members in enumerate(self.committee):
            S = members[0][0]
            if len(S) == 1 and S[0] == j:
                continue  # trivial "persists" law
            out.append((self.frame.cell_name(j),
                        [[self.frame.cell_name(i) for i in m[0]] for m in members],
                        self.errors[j]))
        return out


class Scientist:
    """Collects experience, discovers locality radius and frame, chooses experiments."""

    FRAMES = ("action-aligned", "absolute")

    def __init__(self, rng, K=3, R0=1):
        self.rng, self.K, self.R = rng, K, R0
        self.data = []
        self.model = None

    def observe(self, g, a, g2):
        self.data.append((g, a, g2))
        changed = np.argwhere(g != g2)
        if len(changed):
            r, c = find_agent(g)
            reach = int(np.abs(changed - [r, c]).max())
            if reach > self.R:
                self.R = reach  # locality hypothesis refuted: widen it

    def _fit_frame(self, name):
        f = Frame(name, self.R)
        X = np.array([f.encode(g, a) for g, a, _ in self.data], np.int64)
        Y = np.array([f.target(g2, find_agent(g), a) for g, a, g2 in self.data], np.int64)
        return RuleModel(f, self.K).fit(X, Y)

    def refit(self, all_frames=False):
        """Refit laws. Frames are compared (by MDL) only when all_frames=True, or when
        there is no current model / the locality radius changed."""
        if all_frames or self.model is None or self.model.frame.R != self.R:
            cands = [self._fit_frame(n) for n in self.FRAMES]
            self.candidates = {m.frame.name: m for m in cands}
            self.model = min(cands, key=RuleModel.description_length)
        else:
            self.model = self._fit_frame(self.model.frame.name)
        return self.model

    def choose_action(self, g, eps=0.1):
        if self.model is None or self.rng.random() < eps:
            return int(self.rng.integers(4))
        scores = np.array([self.model.surprise_potential(self.model.frame.encode(g, a))
                           for a in range(4)], float)
        scores += self.rng.random(4) * 1e-3  # random tie-break
        return int(scores.argmax())

    def predict(self, g, a):
        f = self.model.frame
        if f.R < self.R:
            raise RuntimeError("model is stale; refit after radius change")
        return f.decode(g, a, self.model.predict(f.encode(g, a)))
