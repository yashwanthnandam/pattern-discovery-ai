"""Full agent: solve BabyAI-UnlockLocalDist levels whose locked door has a NEVER-SEEN colour, by planning with a LEARNED model.
Given (prior): the mission's target door, a fully observed symbolic grid, and egocentric kinematics (turning changes direction;
'forward' moves one cell IF the agent moves). Learned (from 4-colour random play): everything about objects: whether forward moves
(blocked by walls/doors/keys?), what pickup/drop/toggle do, which key opens which door.
Planner: breadth-first search in the learned model (batched), execute, replan on surprise. Success = env reward > 0."""
import os, sys
from multiprocessing import Pool
import numpy as np
import gymnasium as gym
import minigrid  # noqa
from minigrid.core.constants import OBJECT_TO_IDX, COLOR_TO_IDX, STATE_TO_IDX
import collect as M
import generalize as G
import equal_input as E

F = M.FEATS
DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]           # MiniGrid: 0 right, 1 down, 2 left, 3 up
WALL, EMPTY = (2, 5, 0), (1, 0, 0)


def encode(o):
    if o is None:
        return EMPTY
    st = 0
    if o.type == "door":
        st = 2 if o.is_locked else (0 if o.is_open else 1)
    return (OBJECT_TO_IDX[o.type], COLOR_TO_IDX[o.color], st)


def snapshot(env):
    u = env.unwrapped; g = {}
    for x in range(u.width):
        for y in range(u.height):
            g[(x, y)] = encode(u.grid.get(x, y))
    c = u.carrying
    carry = (OBJECT_TO_IDX[c.type], COLOR_TO_IDX[c.color]) if c else (0, 0)
    return (tuple(sorted(g.items())), tuple(u.agent_pos), int(u.agent_dir), carry)


def cells(state):
    g, (x, y), d, carry = state
    g = dict(g); dx, dy = DIRS[d]; lx, ly = DIRS[(d - 1) % 4]; rx, ry = DIRS[(d + 1) % 4]
    get = lambda p: g.get(p, WALL)
    return g, {"front": (x + dx, y + dy), "front2": (x + 2 * dx, y + 2 * dy), "left": (x + lx, y + ly), "right": (x + rx, y + ry)}, get


def feats(state, a, override_front2=None):
    g, pos, get = cells(state); carry = state[3]; row = []
    fr = get(pos["front"]); opaque = fr[0] == 2 or (fr[0] == 4 and fr[2] != 0)     # walls and shut doors block the view
    for c in ("front", "front2", "left", "right"):
        v = override_front2 if (c == "front2" and override_front2) else get(pos[c])
        if c == "front2" and opaque:
            v = (0, 0, 0)
        row += list(v)
    return row + list(carry) + [a]


def step_model(states, a, predict):
    """Apply action a to a batch of states using the learned predictor."""
    Q = np.array([feats(s, a) for s in states]); P = predict(Q)
    if a == 2:      # does forward move? check whether the model predicts 'next front = old front2' with a distinguishable front2
        alt = []
        for s in states:
            g, pos, get = cells(s); f2 = get(pos["front2"])
            alt.append(feats(s, a, override_front2=WALL if f2 != WALL else EMPTY))
        P2 = predict(np.array(alt))
    out = []
    for i, s in enumerate(states):
        g, pos, get = cells(s); (x, y), d, carry = s[1], s[2], s[3]
        if a in (0, 1):
            out.append((s[0], s[1], (d - 1) % 4 if a == 0 else (d + 1) % 4, carry)); continue
        if a == 2:
            f2 = get(pos["front2"]); alt_f2 = WALL if f2 != WALL else EMPTY
            fr = get(pos["front"]); opaque = fr[0] == 2 or (fr[0] == 4 and fr[2] != 0)
            moved = (not opaque) and tuple(P[i, :3]) == f2 and tuple(P2[i, :3]) == alt_f2
            out.append((s[0], pos["front"], d, carry) if moved else s); continue
        g2 = dict(g); g2[pos["front"]] = tuple(int(v) for v in P[i, :3])
        if g2[pos["front"]][0] == 0:                  # 'unseen' prediction: treat as unchanged
            g2[pos["front"]] = get(pos["front"])
        out.append((tuple(sorted(g2.items())), s[1], d, (int(P[i, 3]), int(P[i, 4]))))
    return out


def plan(start, goal_pos, predict, max_depth=40, max_states=60000):
    prev = {start: None}; frontier = [start]
    for depth in range(max_depth):
        nxt = []
        for a in range(6):
            for s, s2 in zip(frontier, step_model(frontier, a, predict)):
                if s2 not in prev:
                    prev[s2] = (s, a); nxt.append(s2)
                    if dict(s2[0]).get(goal_pos, (0, 0, 2))[2] == 0:      # target door open
                        path = []; u = s2
                        while prev[u] is not None:
                            p, b = prev[u]; path.append(b); u = p
                        return path[::-1]
        frontier = nxt
        if not frontier or len(prev) > max_states:
            return None
    return None


def episode(env, predict, rng):
    for _ in range(100):
        env.reset(seed=int(rng.integers(1 << 30)))
        u = env.unwrapped
        door = [(x, y) for x in range(u.width) for y in range(u.height)
                if (o := u.grid.get(x, y)) is not None and o.type == "door" and o.is_locked]
        if door and COLOR_TO_IDX[u.grid.get(*door[0]).color] in G.TEST_COLOURS:
            break
    goal = door[0]; steps = 0
    for _ in range(int(os.environ.get('REPLANS', 4))):   # replan on surprise
        p = plan(snapshot(env), goal, predict)
        if not p:
            return 0, steps
        for a in p:
            expect = step_model([snapshot(env)], a, predict)[0]
            x_real = M.feat(env.unwrapped.gen_obs()["image"], env, a)
            obs, r, term, trunc, _ = env.step(a); steps += 1
            if hasattr(predict, "surprise") and snapshot(env) != expect and not (r > 0 or term or trunc):
                predict.surprise(x_real, [int(v) for v in obs["image"][3, 5]] + list(M.carried(env)))
            if r > 0:
                return 1, steps
            if term or trunc:
                return 0, steps
            if snapshot(env) != expect:
                break
    return 0, steps


class Learner:
    """Rules learner that keeps its experience and refits the targets it got wrong when surprised."""
    def __init__(self, X, Y):
        self.X, self.Y = X, Y; self.D = Y.shape[1]
        self.rs = [G.fit_rules(X, Y[:, j], G.SELF_OF[j], True) for j in range(self.D)]
        self.refits = 0

    def __call__(self, Q):
        return np.stack([G.apply_rules(self.rs[j], Q, G.SELF_OF[j]) for j in range(self.D)], 1)

    def surprise(self, x, y):
        x, y = np.array([x]), np.array([y]); wrong = np.flatnonzero(self(x)[0] != y[0])
        reps = 3                                            # a surprise is a vivid observation: count it a few times
        self.X = np.concatenate([self.X] + [x] * reps); self.Y = np.concatenate([self.Y] + [y] * reps)
        for j in wrong:
            self.rs[j] = G.fit_rules(self.X, self.Y[:, j], G.SELF_OF[j], True); self.refits += 1


def make_predictors(seed, n):
    X, Y = M.collect("BabyAI-UnlockLocalDist-v0", n, seed); tr = ~G.uses_test_colour(X); X, Y = X[tr], Y[tr]
    D = Y.shape[1]; which = os.environ.get("LEARNERS", "rules,tree").split(",")
    preds = {}
    if "rules" in which:
        rs = [G.fit_rules(X, Y[:, j], G.SELF_OF[j], True) for j in range(D)]
        preds["rules"] = lambda Q: np.stack([G.apply_rules(rs[j], Q, G.SELF_OF[j]) for j in range(D)], 1)
    if "tree" in which:
        ts = [G.fit_tree(E.aug(X), Y[:, j]) for j in range(D)]
        preds["tree"] = lambda Q: np.stack([[G.apply_tree(t, q) for q in E.aug(Q)] for t in ts], 1)
    if "mlp" in which:
        ms = [E.fit_mlp_aug(X, Y[:, j], seed) for j in range(D)]
        preds["mlp"] = lambda Q: np.stack([m(Q) for m in ms], 1)
    return preds


def run(args):
    seed, n, levels = args
    preds = make_predictors(seed, n); res = {}
    if os.environ.get("SURPRISE"):
        X, Y = M.collect("BabyAI-UnlockLocalDist-v0", n, seed); tr = ~G.uses_test_colour(X)
        preds = {"rules+surprise": Learner(X[tr], Y[tr])}
    for k, f in preds.items():
        env = gym.make("BabyAI-UnlockLocalDist-v0"); rng = np.random.default_rng(1000 + seed)
        outs = [episode(env, f, rng) for _ in range(levels)]
        res[k] = (np.mean([o[0] for o in outs]), np.mean([o[1] for o in outs if o[0]] or [np.nan]))
    return res


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]; n = int(sys.argv[2]); levels = int(sys.argv[3])
    with Pool(len(seeds)) as p:
        rows = p.map(run, [(s, n, levels) for s in seeds])
    for k in rows[0]:
        print(f"{k:>6}: solved {np.mean([r[k][0] for r in rows]):.3f} of unseen-colour levels  per seed {[round(r[k][0], 2) for r in rows]}"
              f"  mean steps when solved {np.nanmean([r[k][1] for r in rows]):.1f}")
