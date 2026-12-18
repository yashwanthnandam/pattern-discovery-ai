"""ARC-AGI-1 solver: DSL program search + learned local rules, chosen by MDL (Occam).

For each task:
  candidates = programs P (compositions of <= 2 primitives), optionally followed by a learned colour map,
               plus "learned local rules" (a rule-list over each cell's 3x3 neighbourhood, from compose.py's idea)
  keep the ones that reproduce EVERY training output exactly
  rank by description length (program bits + colour-map bits + rule bits), output the top 2 distinct test predictions
Baseline selection: "first-found" = the first 2 consistent candidates in enumeration order (no Occam).
Test outputs are only read by score(), after predictions are made.

Usage: python solver.py SPLIT [N_TASKS] [WORKERS]   (SPLIT = training | evaluation | arc2-training | arc2-evaluation)
"""
import itertools
import json
import math
import os
import sys
import time
from multiprocessing import Pool
import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "benchmarks")
TIME_CAP = 5.0
NC = 10                         # colours
PAD = 10                        # out-of-grid marker for neighbourhoods
MAX_BITS_PER_CHANGE = float(os.environ.get("MAX_BPC", 4.0))

# ----------------------------------------------------------------------------- primitives
def bg_of(g):
    return int(np.bincount(g.ravel(), minlength=NC).argmax())


def crop_content(g):
    b = bg_of(g)
    ys, xs = np.nonzero(g != b)
    if len(ys) == 0:
        return g
    return g[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def components(g):
    """Single-colour 4-connected components of non-background cells: list of (colour, cells)."""
    b, H, W = bg_of(g), g.shape[0], g.shape[1]
    seen = np.zeros(g.shape, bool)
    out = []
    for y in range(H):
        for x in range(W):
            if seen[y, x] or g[y, x] == b:
                continue
            col, stack, cells = g[y, x], [(y, x)], []
            seen[y, x] = True
            while stack:
                cy, cx = stack.pop()
                cells.append((cy, cx))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < H and 0 <= nx < W and not seen[ny, nx] and g[ny, nx] == col:
                        seen[ny, nx] = True
                        stack.append((ny, nx))
            out.append((int(col), cells))
    return out


def crop_obj(g, pick):
    comps = components(g)
    if not comps:
        return g
    col, cells = pick(comps, key=lambda c: len(c[1]))
    ys, xs = zip(*cells)
    return g[min(ys):max(ys) + 1, min(xs):max(xs) + 1]


def gravity(g, d):
    b = bg_of(g)
    r = np.rot90(g, d).copy()
    for x in range(r.shape[1]):
        col = r[:, x]
        fg = col[col != b]
        r[:, x] = np.concatenate([np.full(len(col) - len(fg), b), fg])
    return np.rot90(r, -d)


def sym_complete(g, axis):
    b = bg_of(g)
    m = np.flip(g, axis)
    out = g.copy()
    out[out == b] = m[out == b]
    return out


def downscale(g, k):
    H, W = g.shape
    if H % k or W % k:
        return None
    return g.reshape(H // k, k, W // k, k)[:, 0, :, 0]


PRIMS = {
    "rot90": lambda g: np.rot90(g, 1), "rot180": lambda g: np.rot90(g, 2), "rot270": lambda g: np.rot90(g, 3),
    "flipud": np.flipud, "fliplr": np.fliplr, "transpose": lambda g: g.T, "antitranspose": lambda g: np.rot90(g, 2).T,
    "crop": crop_content, "largest": lambda g: crop_obj(g, max), "smallest": lambda g: crop_obj(g, min),
    "up2": lambda g: np.kron(g, np.ones((2, 2), g.dtype)), "up3": lambda g: np.kron(g, np.ones((3, 3), g.dtype)),
    "down2": lambda g: downscale(g, 2), "down3": lambda g: downscale(g, 3),
    "tile2x2": lambda g: np.tile(g, (2, 2)), "tile3x3": lambda g: np.tile(g, (3, 3)),
    "tile1x2": lambda g: np.tile(g, (1, 2)), "tile2x1": lambda g: np.tile(g, (2, 1)),
    "mirror_h": lambda g: np.hstack([g, np.fliplr(g)]), "mirror_v": lambda g: np.vstack([g, np.flipud(g)]),
    "mirror4": lambda g: np.vstack([np.hstack([g, np.fliplr(g)]), np.flipud(np.hstack([g, np.fliplr(g)]))]),
    "grav_down": lambda g: gravity(g, 0), "grav_up": lambda g: gravity(g, 2),
    "grav_left": lambda g: gravity(g, 1), "grav_right": lambda g: gravity(g, 3),
    "sym_lr": lambda g: sym_complete(g, 1), "sym_ud": lambda g: sym_complete(g, 0),
    "top_half": lambda g: g[:g.shape[0] // 2], "left_half": lambda g: g[:, :g.shape[1] // 2],
}
PRIM_BITS = math.log2(len(PRIMS) + 1)


def run_prog(prog, g):
    for p in prog:
        g = PRIMS[p](g)
        if g is None or g.size == 0 or g.shape[0] > 30 or g.shape[1] > 30:
            return None
    return np.asarray(g)


# ----------------------------------------------------------------------------- learned parts
def learn_colour_map(outs, ys):
    """A consistent cell-wise colour map out -> y across all pairs, or None. Returns (map, bits)."""
    m = {}
    for o, y in zip(outs, ys):
        if o.shape != y.shape:
            return None
        for a, b in zip(o.ravel().tolist(), y.ravel().tolist()):
            if m.setdefault(a, b) != b:
                return None
    changed = {a: b for a, b in m.items() if a != b}
    return changed, len(changed) * 2 * math.log2(NC)


def neigh_feats(g):
    p = np.pad(g, 1, constant_values=PAD)
    H, W = g.shape
    f = [p[1 + dy:1 + dy + H, 1 + dx:1 + dx + W].ravel() for dy in (-1, 0, 1) for dx in (-1, 0, 1)]
    yy, xx = np.mgrid[0:H, 0:W]
    f += [(yy % 2).ravel(), (xx % 2).ravel(), (yy % 3).ravel(), (xx % 3).ravel(),
          ((yy == 0) | (yy == H - 1) | (xx == 0) | (xx == W - 1)).ravel().astype(int)]
    return np.stack(f, 1)                                    # column 4 = the cell itself


def fit_rules(X, y, self_col=4, max_rules=25, deadline=None):
    """Occam rule-list (as in concepts/compose.py, for 10 colours): default 'unchanged', then greedily the
    exact rule (<= 2 conditions cell==value) that fixes the most remaining errors."""
    n, D = X.shape
    conds = [(c, v) for c in range(D) for v in np.unique(X[:, c])]
    M = np.stack([X[:, c] == v for c, v in conds], 1)
    cand = [(i,) for i in range(len(conds))] + [p for p in itertools.combinations(range(len(conds)), 2)
                                               if conds[p[0]][0] != conds[p[1]][0]]
    outs = [("const", v) for v in range(NC)] + [("copy", c) for c in range(D)]
    ok = np.stack([y == v for v in range(NC)] + [y == X[:, c] for c in range(D)], 1)
    pred_ok = ok[:, NC + self_col].copy()
    covered = np.zeros(n, bool)
    rules = []
    while not pred_ok.all() and len(rules) < max_rules:
        if deadline and time.time() > deadline:
            return None
        best = None
        wrong = ~pred_ok
        for p in cand:
            m = M[:, p].all(1) & ~covered
            fix = (wrong & m).sum()
            if fix == 0 or (best and fix < best[0][0]):
                continue
            exact = ok[m].all(0)
            if not exact.any():
                continue
            score = (fix, -len(p))
            if best is None or score > best[0]:
                best = (score, p, int(np.flatnonzero(exact)[0]), m)
        if best is None:
            return None                                       # cannot explain exactly
        _, p, o, m = best
        rules.append(([conds[i] for i in p], outs[o]))
        covered |= m
        pred_ok[m] = True
    bits = sum(len(cs) * math.log2(D * (NC + 1)) + math.log2(NC + D) for cs, _ in rules)
    changed = int((y != X[:, self_col]).sum())
    if changed and bits / changed > MAX_BITS_PER_CHANGE:        # Occam: the rules must compress the changes
        return None
    return rules, bits


def apply_rules(rules, g):
    X = neigh_feats(g)
    out = X[:, 4].copy()
    done = np.zeros(len(X), bool)
    for cs, (kind, v) in rules:
        m = ~done
        for c, val in cs:
            m &= X[:, c] == val
        out[m] = v if kind == "const" else X[m, v]
        done |= m
    return out.reshape(g.shape)


# ----------------------------------------------------------------------------- search
def solve(task, use_rules=True, use_search=True):
    """Return list of (bits, name, test_predictions) for all candidates consistent with every train pair,
    in enumeration order (for the first-found baseline)."""
    deadline = time.time() + TIME_CAP
    xs = [np.array(p["input"]) for p in task["train"]]
    ys = [np.array(p["output"]) for p in task["train"]]
    tests = [np.array(p["input"]) for p in task["test"]]
    found = []
    progs = [()] + [(p,) for p in PRIMS] + [(a, b) for a in PRIMS for b in PRIMS] if use_search else [()]
    for prog in progs:
        if time.time() > deadline:
            break
        outs = [run_prog(prog, x) for x in xs]
        if any(o is None for o in outs):
            continue
        cm = learn_colour_map(outs, ys)
        if cm is None:
            continue
        cmap, cbits = cm
        if not use_search and (prog or cmap):
            continue
        preds = []
        for t in tests:
            o = run_prog(prog, t)
            if o is None:
                break
            preds.append(np.vectorize(lambda v: cmap.get(v, v))(o) if cmap else o)
        if len(preds) == len(tests):
            found.append((len(prog) * PRIM_BITS + cbits, "+".join(prog) or "identity", preds))
    if use_rules and all(x.shape == y.shape for x, y in zip(xs, ys)):
        X = np.concatenate([neigh_feats(x) for x in xs])
        Y = np.concatenate([y.ravel() for y in ys])
        r = fit_rules(X, Y, deadline=deadline + 5)
        if r is not None:
            rules, rbits = r
            found.append((PRIM_BITS + rbits, f"local-rules({len(rules)})", [apply_rules(rules, t) for t in tests]))
    return found


def top2(cands):
    out, seen = [], set()
    for bits, name, preds in cands:
        key = tuple(p.tobytes() + bytes(p.shape) for p in preds)
        if key not in seen:
            seen.add(key)
            out.append((name, preds))
        if len(out) == 2:
            break
    return out


def score(task, picks):
    """pass@2 per test input; the task counts as solved if every test input is solved."""
    truths = [np.array(p["output"]) for p in task["test"]]
    return all(any(np.array_equal(pr[i], t) for _, pr in picks) for i, t in enumerate(truths))


def job(path):
    task = json.load(open(path))
    t0 = time.time()
    res = {"task": os.path.basename(path)[:-5]}
    for variant, kw in (("full", {}), ("search-only", {"use_rules": False}), ("rules-only", {"use_search": False})):
        cands = solve(task, **kw)
        res[variant + ":consistent"] = bool(cands)
        res[variant + ":mdl"] = score(task, top2(sorted(cands, key=lambda c: c[0]))) if cands else False
        res[variant + ":first"] = score(task, top2(cands)) if cands else False
        if variant == "full" and cands:
            res["mdl_pick"] = sorted(cands, key=lambda c: c[0])[0][1]
    res["copy_input"] = all(np.array_equal(np.array(p["input"]), np.array(p["output"])) for p in task["test"])
    res["secs"] = round(time.time() - t0, 2)
    return res


SPLITS = {"training": "arc1/data/training", "evaluation": "arc1/data/evaluation",
          "arc2-training": "arc2/data/training", "arc2-evaluation": "arc2/data/evaluation"}

if __name__ == "__main__":
    split = sys.argv[1] if len(sys.argv) > 1 else "training"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 10_000
    workers = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    d = os.path.join(ROOT, SPLITS[split])
    paths = sorted(os.path.join(d, f) for f in os.listdir(d) if f.endswith(".json"))[:n]
    t0 = time.time()
    with Pool(workers) as p:
        rows = p.map(job, paths, chunksize=1)
    N = len(rows)
    print(f"{split}: {N} tasks, {time.time() - t0:.0f}s")
    print(f"  copy-input baseline        {sum(r['copy_input'] for r in rows):>4}/{N}")
    for v in ("full", "search-only", "rules-only"):
        cons = sum(r[v + ':consistent'] for r in rows)
        mdl, first = sum(r[v + ':mdl'] for r in rows), sum(r[v + ':first'] for r in rows)
        print(f"  {v:<12} consistent {cons:>4}  solved MDL {mdl:>4} ({100 * mdl / N:.1f}%)  first-found {first:>4}  "
              f"overfit(MDL) {cons - mdl:>4}")
    json.dump(rows, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"results_{split}.json"), "w"), indent=1)
