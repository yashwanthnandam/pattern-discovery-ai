"""E3: can an AI discover which mathematical structure (state-space geometry) its world has?

Setting (prepare-and-measure): the agent has X preparation knobs and Y measurement knobs.
For each pair (x, y) it runs the experiment m times and counts detector clicks.
It is never told what the hidden states are.

Hidden worlds (generalised probabilistic theories), all with the SAME linear dimension 3:
  triangle  - classical 3-level system (states = simplex)
  square    - "boxworld" / gbit: neither classical nor quantum
  pentagon, hexagon, octagon - theories between classical and quantum
  disk      - real qubit ("rebit"): quantum
plus two 3-D ones (linear dimension 4):
  tetra     - classical 4-level system
  ball      - qubit (Bloch ball)

Candidate representations (the agent's "mathematics"):
  linear(r)         - unconstrained rank-r factorisation (no geometry at all)
  classical(k)      - k hidden classical states; states = probability vectors
  polytope(r, k)    - states live in a polytope with k LEARNED vertices in r-1 dimensions;
                      effects are affine functions valued in [0,1] on the vertices
                      (a general polytope theory - can represent boxworld, pentagons, ...)
  rebit, qubit      - quantum: Bloch disk / Bloch ball

Protocol: 30% of the (x, y) cells are hidden (never run). Of the run cells, 20% are used to
choose the representation (held-out evidence). Score: prediction error on the hidden cells
(experiments never performed) and whether the chosen structure matches the truth.
"""
import json
import sys
import math
import itertools
from multiprocessing import Pool
import numpy as np
import torch

torch.set_default_dtype(torch.float64)

# ----------------------------------------------------------------------------- worlds


def polygon_vertices(n):
    a = 2 * np.pi * np.arange(n) / n
    return np.stack([np.cos(a), np.sin(a)], 1)


def boundary_points(world, X, rng):
    """Random states, mostly on the boundary (that is where geometry shows)."""
    kind, V = world
    pts = []
    for _ in range(X):
        if kind == "smooth":
            v = rng.normal(size=V)                   # V = dimension here
            v /= np.linalg.norm(v)
        else:
            if V.shape[1] == 2:                      # polygon: point on a random edge
                k = rng.integers(len(V))
                t = rng.random()
                v = (1 - t) * V[k] + t * V[(k + 1) % len(V)]
            else:                                    # 3-D polytope: random face mixture
                idx = rng.choice(len(V), V.shape[1], replace=False)
                w = rng.dirichlet(np.ones(len(idx)))
                v = w @ V[idx]
        r = rng.uniform(0.85, 1.0)                   # slightly mixed
        pts.append(r * v)
    return np.array(pts)


def effects(world, Y, rng):
    """Random measurement: tight in a random direction (values span [0,1] over states)."""
    kind, V = world
    dim = V if kind == "smooth" else V.shape[1]
    out = []
    for _ in range(Y):
        u = rng.normal(size=dim)
        u /= np.linalg.norm(u)
        if kind == "smooth":
            lo, hi = -1.0, 1.0
        else:
            proj = V @ u
            lo, hi = proj.min(), proj.max()
        sharp = rng.uniform(0.7, 1.0)
        out.append((u, lo, hi, sharp))
    return out


def prob_table(world, states, effs):
    P = np.empty((len(states), len(effs)))
    for j, (u, lo, hi, sharp) in enumerate(effs):
        val = (states @ u - lo) / (hi - lo)          # in [0, 1] on the whole state space
        P[:, j] = 0.5 + sharp * (val - 0.5)          # slightly unsharp measurement
    return P


WORLDS = {
    "triangle": ("poly", polygon_vertices(3)),
    "square": ("poly", polygon_vertices(4)),
    "pentagon": ("poly", polygon_vertices(5)),
    "hexagon": ("poly", polygon_vertices(6)),
    "octagon": ("poly", polygon_vertices(8)),
    "disk": ("smooth", 2),
    "tetra": ("poly", np.array([[1, 1, 1], [1, -1, -1], [-1, 1, -1], [-1, -1, 1]]) / np.sqrt(3)),
    "ball": ("smooth", 3),
}
TRUTH = {"triangle": "classical(3)", "square": "polytope(3,4)", "pentagon": "polytope(3,5)",
         "hexagon": "polytope(3,6)", "octagon": "polytope(3,8)", "disk": "rebit",
         "tetra": "classical(4)", "ball": "qubit"}

# ----------------------------------------------------------------------------- models


class Linear(torch.nn.Module):
    def __init__(self, X, Y, r):
        super().__init__()
        self.S = torch.nn.Parameter(torch.randn(X, r) * 0.5)
        self.E = torch.nn.Parameter(torch.randn(r, Y) * 0.5)
        self.size = (X + Y) * r

    def forward(self):
        return self.S @ self.E


class Classical(torch.nn.Module):
    def __init__(self, X, Y, k):
        super().__init__()
        self.S = torch.nn.Parameter(torch.randn(X, k))
        self.E = torch.nn.Parameter(torch.randn(k, Y))
        self.size = X * (k - 1) + k * Y

    def forward(self):
        return torch.softmax(self.S, 1) @ torch.sigmoid(self.E)


class Polytope(torch.nn.Module):
    """States: convex weights over k learned vertices in R^(r-1).
    Effects: affine maps a + b.p, penalised to lie in [0,1] on every vertex.
    P[x,y] = sum_j w[x,j] * (a_y + b_y . v_j)."""

    def __init__(self, X, Y, r, k):
        super().__init__()
        self.W = torch.nn.Parameter(torch.randn(X, k))
        self.V = torch.nn.Parameter(torch.randn(k, r - 1))
        self.a = torch.nn.Parameter(torch.full((Y,), 0.5))
        self.b = torch.nn.Parameter(torch.randn(r - 1, Y) * 0.3)
        self.size = X * (k - 1) + k * (r - 1) + Y * r

    def vertex_values(self):
        return self.a[None, :] + self.V @ self.b      # (k, Y)

    def forward(self):
        return torch.softmax(self.W, 1) @ self.vertex_values()

    def penalty(self):
        f = self.vertex_values()
        return (torch.relu(f - 1) ** 2 + torch.relu(-f) ** 2).sum() * 100


class Bloch(torch.nn.Module):
    """Quantum: states = Bloch vectors |r|<=1; effects 0<=E<=I  <=>  |beta| <= alpha <= 1-|beta|."""

    def __init__(self, X, Y, dim):
        super().__init__()
        self.u = torch.nn.Parameter(torch.randn(X, dim))
        self.c = torch.nn.Parameter(torch.randn(Y, dim) * 0.5)
        self.g = torch.nn.Parameter(torch.zeros(Y))
        self.size = X * dim + Y * (dim + 1)

    def forward(self):
        n = self.u.norm(dim=1, keepdim=True).clamp_min(1e-9)
        r = self.u / n * torch.tanh(n)                                 # |r| < 1
        cn = self.c.norm(dim=1, keepdim=True).clamp_min(1e-9)
        beta = self.c / cn * 0.5 * torch.tanh(cn)                      # |beta| <= 1/2
        bl = beta.norm(dim=1)
        alpha = bl + (1 - 2 * bl) * torch.sigmoid(self.g)              # in [|b|, 1-|b|]
        return alpha[None, :] + r @ beta.T


def candidates(X, Y):
    c = {}
    for r in (2, 3, 4, 5):
        c[f"linear({r})"] = lambda r=r: Linear(X, Y, r)
    for k in (2, 3, 4, 5, 6, 8, 12):
        c[f"classical({k})"] = lambda k=k: Classical(X, Y, k)
    for r, ks in ((3, (4, 5, 6, 8, 12)), (4, (5, 6, 8))):
        for k in ks:
            c[f"polytope({r},{k})"] = lambda r=r, k=k: Polytope(X, Y, r, k)
    c["rebit"] = lambda: Bloch(X, Y, 2)
    c["qubit"] = lambda: Bloch(X, Y, 3)
    return c


def nll(P, clicks, m, mask):
    P = P.clamp(1e-4, 1 - 1e-4)
    ll = clicks * torch.log(P) + (m - clicks) * torch.log(1 - P)
    return -(ll * mask).sum() / mask.sum() / m


def compress_to_polytope(cl, X, Y, r, k):
    """Warm start: compress a fitted classical(k) model into a polytope theory with
    linear dimension r (rank-(r-1) effects around their mean, via SVD)."""
    with torch.no_grad():
        E = torch.sigmoid(cl.E)                       # (k, Y) effect values on the k states
        mean = E.mean(0)
        U, Sg, Vt = torch.linalg.svd(E - mean, full_matrices=False)
        p = Polytope(X, Y, r, k)
        p.W.copy_(cl.S)
        p.V.copy_(U[:, :r - 1] * Sg[:r - 1])
        p.b.copy_(Vt[:r - 1])
        p.a.copy_(mean)
    return p


def fit(make, clicks, m, mask, seed, restarts=4, iters=1500):
    best = None
    for s in range(restarts):
        torch.manual_seed(seed * 100 + s)
        model = make()
        if isinstance(model, Polytope):               # refine a classical hypothesis
            X, k = model.W.shape
            Y, r = model.a.shape[0], model.V.shape[1] + 1
            cl = fit(lambda: Classical(X, Y, k), clicks, m, mask, seed * 7 + s, restarts=1, iters=iters)
            model = compress_to_polytope(cl, X, Y, r, k)
        opt = torch.optim.Adam(model.parameters(), lr=0.03)
        for _ in range(iters):
            loss = nll(model(), clicks, m, mask)
            if hasattr(model, "penalty"):
                loss = loss + model.penalty()
            opt.zero_grad()
            loss.backward()
            opt.step()
        with torch.no_grad():
            v = nll(model(), clicks, m, mask).item()
        if best is None or v < best[0]:
            best = (v, model)
    return best[1]

# ----------------------------------------------------------------------------- experiment


def job(args):
    wname, seed, m = args
    torch.set_num_threads(1)
    rng = np.random.default_rng(seed)
    X = Y = 24
    world = WORLDS[wname]
    P_true = prob_table(world, boundary_points(world, X, rng), effects(world, Y, rng))
    clicks = rng.binomial(m, P_true).astype(float)
    cells = rng.permutation(X * Y)
    n_hidden, n_sel = int(0.3 * X * Y), int(0.2 * 0.7 * X * Y)
    hidden = np.zeros(X * Y); hidden[cells[:n_hidden]] = 1
    sel = np.zeros(X * Y); sel[cells[n_hidden:n_hidden + n_sel]] = 1
    train = 1 - hidden - sel
    T = lambda a: torch.tensor(a.reshape(X, Y))
    C, Ptrue = torch.tensor(clicks), torch.tensor(P_true)
    results = {}
    sel_idx = torch.tensor(sel.reshape(X, Y)).bool()
    for name, make in candidates(X, Y).items():
        model = fit(make, C, m, T(train), seed)
        with torch.no_grad():
            P = model().clamp(0, 1)
            Pc = model().clamp(1e-4, 1 - 1e-4)
            cell = -(C * torch.log(Pc) + (m - C) * torch.log(1 - Pc)) / m
            results[name] = dict(
                sel=float(cell[sel_idx].mean()), sel_cells=cell[sel_idx].tolist(),
                hidden_mae=float((torch.abs(P - Ptrue) * T(hidden)).sum() / T(hidden).sum()),
                size=model.size)
            if isinstance(model, Polytope):
                results[name]["eff_vertices"] = effective_vertices(model)
    chosen = min(results, key=lambda n: results[n]["sel"])
    return dict(world=wname, seed=seed, m=m, chosen=chosen, chosen_1se=one_se_choice(results),
                truth=TRUTH[wname], results=results)


def one_se_choice(results):
    """Parsimony: the smallest model whose held-out loss is within one standard error
    (paired, per experiment) of the best model's."""
    best = min(results, key=lambda n: results[n]["sel"])
    b = np.array(results[best]["sel_cells"])
    ok = []
    for n, r in results.items():
        d = np.array(r["sel_cells"]) - b
        se = d.std(ddof=1) / np.sqrt(len(d)) if n != best else 0.0
        if d.mean() <= se:
            ok.append(n)
    return min(ok, key=lambda n: (results[n]["size"], results[n]["sel"]))


def hull2d(P):
    P = sorted(map(tuple, P))
    if len(P) <= 2:
        return P
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in P:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def effective_vertices(model, use_tol=0.05, merge_tol=0.08, angle_tol=0.15):
    """The geometry the AI actually discovered: drop unused vertices, merge near-duplicates,
    keep only corners of the convex hull (drop points lying on an edge)."""
    with torch.no_grad():
        V = model.V.numpy()
        usage = torch.softmax(model.W, 1).max(0).values.numpy()
    V = V[usage > use_tol]
    if V.shape[1] != 2 or len(V) < 3:
        return int(len(V))
    diam = max(np.linalg.norm(a - b) for a in V for b in V)
    keep = []
    for v in V:
        if all(np.linalg.norm(v - k) > merge_tol * diam for k in keep):
            keep.append(v)
    H = [np.array(p) for p in hull2d(keep)]
    corners = 0
    for i in range(len(H)):
        a, b, c = H[i - 1], H[i], H[(i + 1) % len(H)]
        u, w = b - a, c - b
        ang = np.arccos(np.clip(u @ w / (np.linalg.norm(u) * np.linalg.norm(w)), -1, 1))
        corners += ang > angle_tol            # a real corner, not a point on a straight edge
    return int(corners)


def main():
    ms = [int(a) for a in sys.argv[1].split(",")] if len(sys.argv) > 1 else [50, 500]
    jobs = [(w, s, m) for m in ms for w in WORLDS for s in range(4)]
    out = []
    with Pool(7) as pool:
        for r in pool.imap_unordered(job, jobs):
            out.append(r)
            print(json.dumps(dict(world=r["world"], seed=r["seed"], m=r["m"], chosen=r["chosen"],
                                  chosen_1se=r["chosen_1se"], truth=r["truth"])), flush=True)
    json.dump(out, open("e3_results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
