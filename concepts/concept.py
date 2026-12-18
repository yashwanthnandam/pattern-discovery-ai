"""Can a learner invent a concept it was never given?

World: the grid world plus KEYS and DOORS. Picking up a key makes it vanish; nothing on
screen shows that you carry it. A door opens (and uses the key) only if you carry one.
So "walk into a door" sometimes works and sometimes doesn't: no law over visible cells
can explain it. The missing concept is invisible: "I am carrying a key".

Learners (all use the action-aligned frame, radius 2, found in Stage 1):
  observable  - Occam law search over visible cells only (Stage 1 learner)
  memory-L    - may also use the last L events (standard fix: a short history window)
  inventor    - when a law keeps failing, proposes a hidden variable h: a small counter that
                goes up on one kind of event and down on another (resets each episode).
                It must DISCOVER which events, how many values, and which laws use h.
                Kept only if the total description length (laws + exceptions) shrinks.

An "event" is what happened right in front of the agent: (before, after) of the cell
ahead, e.g. (key -> agent) or (door -> agent).
"""
import itertools
import json
import math
import sys
import numpy as np

EMPTY, WALL, AGENT, BOX, GEM, HOLE, KEY, DOOR = range(8)
NAMES = ["empty", "wall", "agent", "box", "gem", "hole", "key", "door"]
T = 8
DIRS = [(-1, 0), (0, 1), (1, 0), (0, -1)]
R = 2
W = 2 * R + 1
CENTER, AHEAD1, AHEAD2 = R * W + R, (R - 1) * W + R, (R - 2) * W + R

# ----------------------------------------------------------------------------- world


def random_world(rng, size=7, probs=(0.50, 0.10, 0.10, 0.05, 0.05, 0.10, 0.10)):
    types = np.array([EMPTY, WALL, BOX, GEM, HOLE, KEY, DOOR])
    g = rng.choice(types, size=(size, size), p=probs).astype(np.int8)
    g[0, :] = g[-1, :] = g[:, 0] = g[:, -1] = WALL
    r, c = rng.integers(1, size - 1, size=2)
    g[r, c] = AGENT
    return g


def find_agent(g):
    r, c = np.argwhere(g == AGENT)[0]
    return int(r), int(c)


STACK = False   # if True, keys stack: has_key counts keys carried; each door uses one
NEED = 1        # keys needed to open a door (a door uses up one key)


def step(g, has_key, a):
    """True physics. has_key is the hidden state (a count if STACK)."""
    g = g.copy()
    r, c = find_agent(g)
    dr, dc = DIRS[a]
    r1, c1 = r + dr, c + dc
    t = g[r1, c1]
    if t in (EMPTY, GEM):
        g[r, c], g[r1, c1] = EMPTY, AGENT
    elif t == KEY:
        g[r, c], g[r1, c1] = EMPTY, AGENT
        has_key = has_key + 1 if STACK else 1
    elif t == DOOR and has_key >= NEED:
        g[r, c], g[r1, c1] = EMPTY, AGENT
        has_key = has_key - 1 if STACK else 0
    elif t == BOX:
        r2, c2 = r1 + dr, c1 + dc
        b = g[r2, c2]
        if b in (EMPTY, GEM):
            g[r, c], g[r1, c1], g[r2, c2] = EMPTY, AGENT, BOX
        elif b == HOLE:
            g[r, c], g[r1, c1], g[r2, c2] = EMPTY, AGENT, EMPTY
    return g, has_key


def window(g, center):
    p = np.pad(g, R, constant_values=WALL)
    r, c = center
    return p[r:r + W, c:c + W]


def encode(g, a, center=None):
    return np.rot90(window(g, center or find_agent(g)), a).ravel().copy()


def collect(rng, n, episode=40, policy=None):
    """Transitions with episode boundaries. policy(g) -> action, default random."""
    data, g, hk, t, ep = [], random_world(rng), 0, 0, 0
    for _ in range(n):
        if t == episode:
            g, hk, t, ep = random_world(rng), 0, 0, ep + 1
        a = policy(g) if policy else int(rng.integers(4))
        g2, hk2 = step(g, hk, a)
        data.append(dict(g=g, a=a, g2=g2, ep=ep, t=t, has_key=hk))
        g, hk, t = g2, hk2, t + 1
    return data


def featurize(data):
    X = np.array([encode(d["g"], d["a"]) for d in data], np.int64)
    Y = np.array([np.rot90(window(d["g2"], find_agent(d["g"])), d["a"]).ravel() for d in data], np.int64)
    event = X[:, AHEAD1] * T + Y[:, AHEAD1]            # what happened right in front of me
    first = np.array([d["t"] == 0 for d in data])
    return X, Y, event, first

# ----------------------------------------------------------------------------- laws


def law_errors(cols, y):
    """Exceptions of the best law y = f(cols): number of examples it gets wrong."""
    if cols.shape[1] == 0:
        keys = np.zeros(len(y), np.int64)
    else:
        keys = cols @ (128 ** np.arange(cols.shape[1]))
    uk, inv = np.unique(keys, return_inverse=True)
    counts = np.bincount(inv * T + y, minlength=len(uk) * T).reshape(len(uk), T)
    return int(len(y) - counts.max(1).sum()), dict(zip(uk.tolist(), counts.argmax(1).tolist()))


def occam(Xf, y, K=3):
    """Smallest set of inputs that explains y; among equally small exact laws, the one with
    the shortest table (fewest distinct cases), i.e. the most general law.
    Returns (subset, errors, table)."""
    best = None
    for size in range(K + 1):
        exact = []
        for S in itertools.combinations(range(Xf.shape[1]), size):
            err, table = law_errors(Xf[:, S], y)
            if best is None or err < best[1]:
                best = (S, err, table)
            if err == 0:
                exact.append((len(table), S, table))
        if exact:
            _, S, table = min(exact, key=lambda e: e[0])
            return (S, 0, table)
    return best


def dl_bits(laws, n, n_inputs):
    """Description length: each law costs its inputs + table; each exception costs bits."""
    bits = 0.0
    for S, err, table in laws:
        bits += len(S) * math.log2(n_inputs) + len(table) * math.log2(T)
        bits += err * (math.log2(max(n, 2)) + math.log2(T))
    return bits


ACTIVE = [CENTER, AHEAD1, AHEAD2]   # cells whose next value is non-trivial (others persist)


def fit_laws(Xf, Y, K=3):
    return {j: occam(Xf, Y[:, j], K) for j in ACTIVE}

# ----------------------------------------------------------------------------- hidden variables


def run_hidden(event, first, inc, dec, m):
    """h_t: value BEFORE transition t. Resets to 0 at each episode start."""
    h = np.zeros(len(event), np.int64)
    cur = 0
    for i in range(len(event)):
        if first[i]:
            cur = 0
        h[i] = cur
        if event[i] == inc:
            cur = cur + 1 if m is None else min(cur + 1, m - 1)
        elif dec is not None and event[i] == dec:
            cur = max(cur - 1, 0)
    return h


SIZES = (2, 3)   # hidden-variable sizes to consider; None = unbounded counter
COMPRESS_TRIGGER = True   # also look for concepts when laws have no exceptions but could be shorter


THRESHOLDS = (1,)   # abstractions a law may use: [h >= k] for each k (default: just "h > 0")


def hw():
    """Number of hidden-variable columns: h itself plus one per threshold."""
    return 1 + len(THRESHOLDS)


def hidden_cols(h):
    """Inputs a law may use: the hidden value itself, or the abstractions 'h >= k'."""
    return np.stack([h] + [(h >= k).astype(np.int64) for k in THRESHOLDS], 1)


def invent(X, Y, event, first, laws, shortlist=8):
    """Search hidden-variable hypotheses; keep the one that shortens the description most.
    Stage 1 (cheap screen): does adding h (or h>0) to the current laws remove exceptions?
    Stage 2 (re-think): for the most promising hypotheses, re-derive the laws from scratch
    with the new concept available - old 'superstitious' laws must be allowed to go."""
    n, D = len(X), X.shape[1]
    base_bits = dl_bits(laws.values(), n, D)
    failing = [j for j, (S, err, _) in laws.items() if err > 0]
    if not failing and not COMPRESS_TRIGGER:
        return None, base_bits
    seen = sorted(set(event.tolist()))
    screened = []
    for m in SIZES:
        for inc in seen:
            for dec in [None] + seen:
                if dec == inc:
                    continue
                h = run_hidden(event, first, inc, dec, m)
                Xh = np.concatenate([X, hidden_cols(h)], 1)
                if failing:
                    gain = sum(laws[j][1] - min(law_errors(Xh[:, list(laws[j][0]) + [c]], Y[:, j])[0]
                                                for c in range(D, D + hw())) for j in failing)
                else:
                    # compression screen: bits saved when h replaces one input of an exact law
                    gain = 0.0
                    for j, (S, err, _) in laws.items():
                        base = dl_bits([laws[j]], n, D)
                        best_j = 0.0
                        for drop in range(len(S)):
                            for c in range(D, D + hw()):
                                S2 = tuple(S[:drop] + S[drop + 1:]) + (c,)
                                e2, t2 = law_errors(Xh[:, list(S2)], Y[:, j])
                                if e2 == 0:
                                    best_j = max(best_j, base - dl_bits([(S2, 0, t2)], n, D + hw()))
                        gain += best_j
                if gain > 0:
                    screened.append((gain, inc, dec, m, h))
    # prefer bigger gain; among equal gains try every size (do not pre-judge the size)
    screened.sort(key=lambda c: c[0], reverse=True)
    best = (base_bits, None)
    for gain, inc, dec, m, h in screened[:shortlist * len(SIZES)]:
        # concept cost: which two events, plus the cap if there is one ("stop at m-1"
        # is extra information; an unbounded counter does not need it)
        concept_cost = 2 * math.log2(len(seen) + 1) + (math.log2(m) if m is not None else 0.0)
        Xh = np.concatenate([X, hidden_cols(h)], 1)
        new = {}
        for j in laws:                            # re-think every law with the new concept
            cand = occam(Xh, Y[:, j])
            new[j] = cand if dl_bits([cand], n, D + hw()) < dl_bits([laws[j]], n, D) else laws[j]
        bits = dl_bits(new.values(), n, D + hw()) + concept_cost
        if bits < best[0] - 1e-9:
            best = (bits, dict(inc=inc, dec=dec, m=m, laws=new))
    return best[1], best[0]


def describe_event(e):
    return "none" if e is None else f"{NAMES[e // T]}->{NAMES[e % T]} ahead"

# ----------------------------------------------------------------------------- learners


class Learner:
    def __init__(self, kind, L=5):
        self.kind, self.L = kind, L

    def _history(self, event, first):
        H = np.full((len(event), self.L), T * T, np.int64)   # "no event" code
        for i in range(len(event)):
            for k in range(1, self.L + 1):
                j = i - k
                if j < 0 or any(first[j + 1:i + 1]):
                    break
                H[i, k - 1] = event[j]
        return H

    def fit(self, data):
        X, Y, event, first = featurize(data)
        self.concept = None
        if self.kind == "observable":
            self.laws = fit_laws(X, Y)
        elif self.kind == "memory":
            # history inputs may only extend the best visible law (keeps search cheap)
            base = fit_laws(X, Y)
            Xm = np.concatenate([X, self._history(event, first)], 1)
            self.laws = {}
            for j, (S, err, table) in base.items():
                best = (S, err, table)
                if err > 0:
                    for extra in itertools.chain(itertools.combinations(range(X.shape[1], Xm.shape[1]), 1),
                                                 itertools.combinations(range(X.shape[1], Xm.shape[1]), 2)):
                        e2, t2 = law_errors(Xm[:, list(S) + list(extra)], Y[:, j])
                        if e2 < best[1]:
                            best = (tuple(S) + extra, e2, t2)
                self.laws[j] = best
        else:
            laws = fit_laws(X, Y)
            concept, _ = invent(X, Y, event, first, laws)
            self.laws = concept["laws"] if concept else laws
            self.concept = concept
        return self

    def evaluate(self, data):
        """Exact next-window prediction on test episodes, run online (h is tracked)."""
        X, Y, event, first = featurize(data)
        if self.kind == "memory":
            Xf = np.concatenate([X, self._history(event, first)], 1)
        elif self.concept:
            c = self.concept
            Xf = np.concatenate([X, hidden_cols(run_hidden(event, first, c["inc"], c["dec"], c["m"]))], 1)
        else:
            Xf = X
        ok = np.ones(len(X), bool)
        for j, (S, _, table) in self.laws.items():
            keys = Xf[:, list(S)] @ (128 ** np.arange(len(S))) if S else np.zeros(len(X), np.int64)
            pred = np.array([table.get(int(k), X[i, j]) for i, k in enumerate(keys)])
            ok &= pred == Y[:, j]
        return ok

    def concept_text(self):
        if not self.concept:
            return "no hidden concept"
        c = self.concept
        uses = []
        for j, n in ((CENTER, "self"), (AHEAD1, "ahead-1"), (AHEAD2, "ahead-2")):
            S = self.laws[j][0]
            if X_DIM in S:
                uses.append(f"{n} uses h")
            for i, k in enumerate(THRESHOLDS):
                if X_DIM + 1 + i in S:
                    uses.append(f"{n} uses [h>={k}]" if k > 1 else f"{n} uses [h>0]")
        size = "unbounded counter" if c["m"] is None else f"h in 0..{c['m'] - 1}"
        return (f"{size}: +1 on [{describe_event(c['inc'])}], -1 on [{describe_event(c['dec'])}]; "
                + ", ".join(uses))


X_DIM = W * W

# ----------------------------------------------------------------------------- experiment


def delay_since_key(data):
    """Steps since the key was picked up (for door attempts while carrying a key)."""
    out, last = [], None
    for d in data:
        if d["t"] == 0:
            last = None
        out.append(None if last is None else d["t"] - last)
        r, c = find_agent(d["g"])
        dr, dc = DIRS[d["a"]]
        if d["g"][r + dr, c + dc] == KEY:
            last = d["t"]
    return out


def main():
    budgets = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else [200, 500, 1000, 2000]
    seeds = range(int(sys.argv[2]) if len(sys.argv) > 2 else 5)
    test = collect(np.random.default_rng(999), 6000, episode=80)
    door = np.array([d["g"][tuple(np.add(find_agent(d["g"]), DIRS[d["a"]]))] == DOOR for d in test])
    delay = delay_since_key(test)
    carrying = np.array([d["has_key"] == 1 for d in test])
    long_ = np.array([door[i] and carrying[i] and delay[i] is not None and delay[i] > 10 for i in range(len(test))])
    results = []
    for N in budgets:
        for s in seeds:
            train = collect(np.random.default_rng(s), N)
            for name, L in (("observable", None), ("memory", 5), ("inventor", None)):
                lr = Learner(name if name != "memory" else "memory", L=L or 5).fit(train)
                ok = lr.evaluate(test)
                row = dict(N=N, seed=s, learner=name, all=float(ok.mean()), door=float(ok[door].mean()),
                           door_long_delay=float(ok[long_].mean()), concept=lr.concept_text())
                results.append(row)
                print(json.dumps(row), flush=True)
    json.dump(results, open("concept_results.json", "w"), indent=1)
    print(f"\n(test: {door.sum()} door attempts, {long_.sum()} of them >10 steps after picking up a key)")
    print(f"{'N':>6} {'learner':>11} {'all':>7} {'door':>7} {'door, key >10 steps ago':>24}")
    for N in budgets:
        for name in ("observable", "memory", "inventor"):
            rs = [r for r in results if r["N"] == N and r["learner"] == name]
            print(f"{N:>6} {name:>11} {np.mean([r['all'] for r in rs]):>7.3f} {np.mean([r['door'] for r in rs]):>7.3f}"
                  f" {np.mean([r['door_long_delay'] for r in rs]):>24.3f}")
    print("\nConcepts invented (largest budget):")
    for r in results:
        if r["N"] == budgets[-1] and r["learner"] == "inventor":
            print(f"  seed {r['seed']}: {r['concept']}")


if __name__ == "__main__":
    main()
