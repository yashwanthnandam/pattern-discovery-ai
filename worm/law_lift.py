"""Goal 2 via discovered laws (the project's method). Babble: E random-action episodes (the SAME budget random search gets).
Record, after each move, each worm's own posture and what it sees of the spoon: handle-end lift, bowl-end lift, tilt.
Fit additive laws (ridge): each observed quantity ~ sum over worms of [angle one-hots, grips, grip x angle one-hots].
Plan: coordinate ascent over each worm's target posture (reachable in T moves) to maximise min(handle, bowl) - 0.3|tilt|
under the laws. Execute (grips first, then joints) on 4 fresh layouts. Conditions: pair, A_alone (B idle)."""
import os, itertools, numpy as np
from multiprocessing import Pool
import lift_learn as LL
T, E = LL.T, LL.E
def feat(pos):                                   # pos: list of per-worm postures (4 angles, 2 grips)
    f = [1.0]
    for p in pos:
        oh = np.zeros((4, 5)); oh[np.arange(4), np.array(p[:4]) + 2] = 1
        f += list(oh.ravel()) + list(p[4:]) + list((np.array(p[4:])[:, None, None] * oh[None]).ravel())
    return np.array(f)
POST = [p for p in itertools.product(range(-2, 3), repeat=4) for g in [(0, 0)]]
POST = [tuple(a) + g for a in itertools.product(range(-2, 3), repeat=4) for g in itertools.product((0, 1), repeat=2) if sum(map(abs, a)) + sum(g) <= T]
def run(a):
    seed, cond = a; rng = np.random.default_rng(seed); active = [0] if cond == "A_alone" else [0, 1]; X, Y = [], []
    TD = int(os.environ.get('TD', 0)); NB = 0 if cond == 'randpost' else E - TD
    for e in range(NB):
        w = LL.env(rng)
        for t in range(T):
            for k in active: LL.apply(w, k, int(rng.integers(10)))
            w._run(); w._run(); sc = LL.score(w)
            X.append(feat([LL.st(w, k) for k in (0, 1)])); Y.append(sc[1:])
    X, Y = (np.array(X), np.array(Y)) if X else (np.zeros((1, len(feat([(0,)*6]*2)))), np.zeros((1, 3))); W = np.linalg.solve(X.T @ X + 1.0 * np.eye(X.shape[1]), X.T @ Y)
    def val(pa, pb): la, lb, t = feat([pa, pb]) @ W; return min(la, lb) - 0.3 * abs(t)
    def ascend(pb):
        pa = (0,) * 6
        for _ in range(3):
            pa = max(POST, key=lambda p: val(p, pb))
            if 1 in active: pb = max(POST, key=lambda p: val(pa, p))
        return pa, pb
    def execute(tg):
        w = LL.env(rng)
        for k in active: w.stick[k][:] = tg[k][4:]
        w._run()
        for step in range(2):
            for k in active:
                for j in range(4): w.angles[k][j] = int(np.clip(tg[k][j], -step - 1, step + 1))
            w._run(); w._run()
        return LL.score(w)
    if cond == "randpost":                         # fair baseline (laptop-2 critique): random search over the SAME target-posture format, E tries
        best, bs = ((0,) * 6, (0,) * 6), -1e9
        for e in range(E):
            c = (POST[int(rng.integers(len(POST)))], POST[int(rng.integers(len(POST)))]); v = execute({0: c[0], 1: c[1]})[0]
            if v > bs: best, bs = c, v
        pa, pb = best
    elif TD == 0: pa, pb = ascend((0,) * 6)
    else:                                         # test drives: try the laws' top distinct plans for real, keep the best
        cands = list(dict.fromkeys([ascend((0,) * 6)] + [ascend(POST[int(rng.integers(len(POST)))] if 1 in active else (0,) * 6) for _ in range(9)]))
        per = max(1, TD // len(cands)); scores = [np.mean([execute({0: c[0], 1: c[1]})[0] for _ in range(per)]) for c in cands]
        pa, pb = cands[int(np.argmax(scores))]
    res = [execute({0: pa, 1: pb}) for _ in range(4)]
    return cond, sum(LL.ok(s) for s in res), round(float(np.mean([s[1] for s in res])), 1), round(float(np.mean([s[2] for s in res])), 1), round(float(np.mean([abs(s[3]) for s in res])), 1), pa, pb
if __name__ == "__main__":
    NS = int(os.environ.get("NS", 8)); conds = os.environ.get("CONDS", "pair,A_alone").split(",")
    with Pool(8) as p: out = p.map(run, [(s, c) for c in conds for s in range(int(os.environ.get("SEED0", 0)), int(os.environ.get("SEED0", 0)) + NS)])
    for c in conds:
        r = [o for o in out if o[0] == c]
        print(f"laws TD{os.environ.get('TD', 0)} {c:8s}: level lifts {sum(o[1] for o in r)}/{4*len(r)}; seeds >=3/4: {sum(o[1] >= 3 for o in r)}/{len(r)}; handle {np.mean([o[2] for o in r]):.1f} bowl {np.mean([o[3] for o in r]):.1f} |tilt| {np.mean([o[4] for o in r]):.1f}; plans {[ (o[5], o[6]) for o in r[:2]]}", flush=True)
