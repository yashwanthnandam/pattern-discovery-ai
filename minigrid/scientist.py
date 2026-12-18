"""Targeted experiments against coincidences (the recurring failure).
After passive play, the agent finds which (action, object in front, object carried) situations its laws predict from WEAK evidence
(the firing rule explains few examples), and uses its planner (agent.py, full observation, seen-colour levels only) to set up
exactly those situations and try the action. Refit, repeat. Compared with spending the same extra steps on passive play.
Evaluated with the key-choice test (choose_key.py) on unseen-colour doors."""
import os, sys
from multiprocessing import Pool
import numpy as np
import gymnasium as gym
import minigrid  # noqa
from minigrid.core.constants import OBJECT_TO_IDX, COLOR_TO_IDX
import collect as M
import generalize as G
import choose_key as C
import agent as A

F = M.FEATS
REPL = bool(os.environ.get('REPLICATE'))


def support(rules, X, y, self_col):
    """number of training examples each rule actually explains (first matching rule, correct)."""
    done = np.zeros(len(X), bool); sup = []
    for cs, (kind, v) in rules:
        m = ~done
        for k, a, b in cs:
            m &= (X[:, a] == b) if k == "eq" else (X[:, a] == X[:, b]) if k == "same" else (X[:, a] != X[:, b])
        pred = v if kind == "const" else X[m, v]
        differs = y[m] != X[m, self_col]                     # count only cases where the rule makes a difference
        sup.append(int(((pred == y[m]) & differs).sum())); done |= m
    return sup


def firing_support(rules, sup, x, self_col):
    for (cs, _), s in zip(rules, sup):
        if all((x[a] == b) if k == "eq" else (x[a] == x[b]) if k == "same" else (x[a] != x[b]) for k, a, b in cs):
            return s
    return 10 ** 6                                          # default 'unchanged': backed by everything else


def seen_level(env, rng):
    while True:
        env.reset(seed=int(rng.integers(1 << 30)))
        objs = [o for o in env.unwrapped.grid.grid if o is not None and o.type in ("key", "door", "ball", "box")]
        if {COLOR_TO_IDX[o.color] for o in objs} <= G.TRAIN_COLOURS:
            return


def experiment(env, rules, sup, X, Y, rng, max_steps=60, replicate=None):
    """pick the weakest-evidence (action, front obj, carry) combo available in a fresh seen-colour level; plan to it; do it."""
    seen_level(env, rng)
    u = env.unwrapped
    objs = sorted({(OBJECT_TO_IDX[o.type], COLOR_TO_IDX[o.color]) for o in u.grid.grid if o is not None and o.type in ("key", "door", "ball", "box")})
    keys = [o for o in objs if o[0] == 5]
    combos = []
    for front in objs:
        for carry in [(0, 0)] + keys:
            if carry == front:
                continue
            for a in (3, 5):
                x = A.feats(((), (0, 0), 0, carry), a)        # placeholder row, filled below
                x = [0] * len(F); x[F.index("front_type")], x[F.index("front_colour")] = front
                x[F.index("front_state")] = 2 if front[0] == 4 else 0
                x[F.index("carry_type")], x[F.index("carry_colour")], x[F.index("action")] = carry[0], carry[1], a
                s = min(firing_support(rules[j], sup[j], x, G.SELF_OF[j]) for j in (2, 3, 4))
                seen_n = int(((X[:, F.index("front_type")] == front[0]) & (X[:, F.index("front_colour")] == front[1]) &
                              (X[:, F.index("carry_type")] == carry[0]) & (X[:, F.index("carry_colour")] == carry[1]) &
                              (X[:, F.index("action")] == a)).sum())
                s = min(s, seen_n)                               # never-tried situations are the least certain of all
                combos.append((s, rng.random(), front, carry, a))
    combos.sort()
    if replicate:                                            # replicate a surprising result if this level allows it
        for c in combos:
            if (c[2], c[3], c[4]) in replicate:
                combos.insert(0, c); break
    s, _, front, carry, a = combos[0]
    predict = lambda Q: np.stack([G.apply_rules(rules[j], Q, G.SELF_OF[j]) for j in range(5)], 1)

    def at_goal(st):
        g, pos, get = A.cells(st)
        fr = get(pos["front"])
        return (fr[0], fr[1]) == front and st[3] == carry

    # plan with BFS to a state where the target object is in front and the right thing is carried
    start = A.snapshot(env); prev = {start: None}; frontier = [start]; goal = None
    for _ in range(30):
        nxt = []
        for b in range(6):
            for st, st2 in zip(frontier, A.step_model(frontier, b, predict)):
                if st2 not in prev:
                    prev[st2] = (st, b); nxt.append(st2)
                    if at_goal(st2):
                        goal = st2; break
            if goal: break
        if goal or not nxt or len(prev) > 20000: break
        frontier = nxt
    path = []
    if goal:
        u_ = goal
        while prev[u_] is not None:
            p, b = prev[u_]; path.append(b); u_ = p
        path = path[::-1] + [a]
    newX, newY = [], []
    for b in path[:max_steps]:
        x = M.feat(env.unwrapped.gen_obs()["image"], env, b)
        obs, r, term, trunc, _ = env.step(b)
        newX.append(x); newY.append([int(v) for v in obs["image"][3, 5]] + list(M.carried(env)))
        if term or trunc:
            break
    surprised = None
    if goal and newX:
        pred = predict(np.array([newX[-1]]))[0]
        if (pred != np.array(newY[-1])).any():
            surprised = (front, carry, a)
    return newX, newY, s, bool(goal), surprised


def keychoice(rules2, seed):
    rng = np.random.default_rng(seed); ok = 0; eps = C.episodes(200, 50_000 + seed)
    for d, keys in eps:
        opens = [k for k, s in zip(keys, G.apply_rules(rules2, C.query_rows(d, keys), G.SELF_OF[2])) if s == 0]
        ok += int(rng.choice(opens if opens else keys) == d)
    return ok / len(eps)


def run(args):
    seed, n, n_exp = args
    X, Y = M.collect("BabyAI-UnlockLocalDist-v0", n, seed); tr = ~G.uses_test_colour(X); X, Y = X[tr], Y[tr]
    fit = lambda X, Y: [G.fit_rules(X, Y[:, j], G.SELF_OF[j], True) for j in range(5)]
    rules = fit(X, Y); base = keychoice(rules[2], seed)
    env = gym.make("BabyAI-UnlockLocalDist-v0"); rng = np.random.default_rng(seed + 77)
    Xs, Ys, steps, reached = X, Y, 0, 0
    replicate = {}
    for e in range(n_exp):
        sup = [support(rules[j], Xs, Ys[:, j], G.SELF_OF[j]) for j in range(5)]
        nx, ny, s, ok, surprised = experiment(env, rules, sup, Xs, Ys, rng, replicate=replicate if REPL else None)
        if surprised:
            replicate[surprised] = replicate.get(surprised, 0) + 1
        replicate = {k: v for k, v in replicate.items() if v <= 6}
        reached += ok; steps += len(nx)
        if nx:
            Xs = np.concatenate([Xs, np.array(nx)]); Ys = np.concatenate([Ys, np.array(ny)])
        if (e + 1) % 10 == 0:
            rules = fit(Xs, Ys)
    sci = keychoice(rules[2], seed)
    # control: the same number of extra steps spent on passive play
    Xc, Yc = M.collect("BabyAI-UnlockLocalDist-v0", n + steps, seed); trc = ~G.uses_test_colour(Xc)
    ctrl = keychoice(G.fit_rules(Xc[trc], Yc[trc][:, 2], G.SELF_OF[2], True), seed)
    return dict(seed=seed, passive=base, scientist=sci, control_same_steps=ctrl, extra_steps=steps, reached=reached)


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]; n = int(sys.argv[2]); n_exp = int(sys.argv[3])
    with Pool(len(seeds)) as p:
        rows = p.map(run, [(s, n, n_exp) for s in seeds])
    for r in rows:
        print(r)
    for k in ("passive", "scientist", "control_same_steps"):
        print(f"{k:>20}: right key {np.mean([r[k] for r in rows]):.3f}  per seed {[round(r[k], 2) for r in rows]}")
    print(f"extra steps used by experiments: mean {np.mean([r['extra_steps'] for r in rows]):.0f}; experiments that reached their set-up: {np.mean([r['reached'] for r in rows]):.1f}/{n_exp}")
