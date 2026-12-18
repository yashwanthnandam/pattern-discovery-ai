"""Agent from PIXELS with PARTIAL view (Director step 3).
Sees only its egocentric RGB view -> perceived tiles (shape class, colour). Builds its own allocentric map by dead reckoning.
Learned (Occam rules, from random play on 4 colours, perceived features): all object laws, incl. whether forward moves,
what pickup/toggle do, which shapes block the view (estimated from data). Mission text gives the target door COLOUR only.
Stated priors: turning rotates the agent; forward moves one cell when it moves (whether it moved is read off the view);
the carried object is inferred from 'pickup made it vanish'.
Plan: BFS in the learned model over the remembered map; goal = toggling a target-colour cell that the model predicts changes.
If the target is not yet in the map: explore (go to the nearest unobserved cell). Replan after every surprise."""
import os, re, sys
from collections import Counter, deque
from multiprocessing import Pool
import numpy as np
import gymnasium as gym
import minigrid  # noqa
from minigrid.core.constants import COLOR_TO_IDX
import collect as M
import generalize as G
import pcollect as PC
import perceive as P

DIRS = [(1, 0), (0, 1), (-1, 0), (0, -1)]
EMPTY = (1, 0)


def view_tiles(env):
    u = env.unwrapped
    grid, _ = u.gen_obs_grid()
    img = grid.render(8, agent_pos=(u.agent_view_size // 2, u.agent_view_size - 1), agent_dir=3, highlight_mask=None)
    PC.perceive(env)                                    # keeps PC's cell-size calibration in step
    T = P.tiles(img, PC.CELL or 8)
    return {xy: ((PC.shape_id(h), PC.colour_id(c) if h != "empty" else 0) if h != "empty" else EMPTY) for xy, (h, c, _) in T.items()}


class Mind:
    def __init__(self, rules, opaque, wall):
        self.rules, self.opaque, self.wall = rules, opaque, wall
        self.map, self.seen, self.pos, self.d, self.carry = {}, set(), (0, 0), 0, (0, 0)
        self.memory = {}                                   # episodic memory: exact (features, action) -> observed outcome
        self.objmem = {}                                   # object-level memory for pickup/toggle outcomes

    def predict(self, Q):
        P = np.stack([G.apply_rules(self.rules[j], Q, G.SELF_OF[j]) for j in range(5)], 1)
        if self.memory or self.objmem:
            for i, q in enumerate(map(tuple, Q)):
                if q in self.memory:
                    P[i] = self.memory[q]
                elif q[-1] in (3, 5) and self.okey(q) in self.objmem:
                    P[i] = self.objmem[self.okey(q)]
        return P

    @staticmethod
    def okey(q):
        """object-level memory key: the object in front, the carried object, the action (surroundings ignored)."""
        return (q[0], q[1], q[12], q[13], q[14])

    def absorb(self, V):
        f, r = DIRS[self.d], DIRS[(self.d + 1) % 4]
        for (vx, vy), v in V.items():
            if (vx, vy) == (3, 6):
                continue
            k, s = 6 - vy, vx - 3
            cell = (self.pos[0] + f[0] * k + r[0] * s, self.pos[1] + f[1] * k + r[1] * s)
            if v != EMPTY or cell not in self.map or self.map[cell] == EMPTY:
                self.map[cell] = v
            self.seen.add(cell)

    # --- model simulation over (overrides, pos, d, carry) -----------------------------------
    def get(self, ov, c):
        return dict(ov).get(c, self.map.get(c, EMPTY))

    def feats(self, st, a, f2_override=None):
        ov, pos, d, carry = st
        f, l, r = DIRS[d], DIRS[(d - 1) % 4], DIRS[(d + 1) % 4]
        fr = self.get(ov, (pos[0] + f[0], pos[1] + f[1]))
        f2 = f2_override or self.get(ov, (pos[0] + 2 * f[0], pos[1] + 2 * f[1]))
        if fr[0] in self.opaque:
            f2 = EMPTY
        lt = self.get(ov, (pos[0] + l[0], pos[1] + l[1])); rt = self.get(ov, (pos[0] + r[0], pos[1] + r[1]))
        row = []
        for v in (fr, f2, lt, rt):
            row += [v[0], v[1], 0]
        return row + list(carry) + [a]

    def step(self, states, a):
        if a in (0, 1):
            return [(ov, pos, (d - 1) % 4 if a == 0 else (d + 1) % 4, c) for ov, pos, d, c in states]
        P1 = self.predict(np.array([self.feats(s, a) for s in states]))
        if a == 2:
            P2 = self.predict(np.array([self.feats(s, a, f2_override=self.wall) for s in states]))
            P3 = self.predict(np.array([self.feats(s, a, f2_override=EMPTY) for s in states]))
            out = []
            for i, s in enumerate(states):
                ov, pos, d, c = s; f = DIRS[d]
                moved = tuple(P2[i, :2]) == self.wall and tuple(P3[i, :2]) == EMPTY
                out.append((ov, (pos[0] + f[0], pos[1] + f[1]), d, c) if moved else s)
            return out
        out = []
        for i, s in enumerate(states):
            ov, pos, d, c = s; f = DIRS[d]; cell = (pos[0] + f[0], pos[1] + f[1])
            nv = (int(P1[i, 0]), int(P1[i, 1]))
            ov2 = dict(ov); ov2[cell] = nv
            out.append((tuple(sorted(ov2.items())), pos, d, (int(P1[i, 3]), int(P1[i, 4]))))
        return out

    def plan(self, goal, max_depth=30, max_states=int(os.environ.get("MAXS", 8000))):
        start = ((), self.pos, self.d, self.carry)
        prev = {start: None}; frontier = [start]
        for _ in range(max_depth):
            nxt = []
            for a in range(6):
                for s, s2 in zip(frontier, self.step(frontier, a)):
                    if s2 in prev:
                        continue
                    prev[s2] = (s, a); nxt.append(s2)
                    if goal(s, a, s2):
                        path = []; u = s2
                        while prev[u] is not None:
                            p, b = prev[u]; path.append(b); u = p
                        return path[::-1]
            frontier = nxt
            if not frontier or len(prev) > max_states:
                return None
        return None


def train_mind(seed, n):
    Xp, Yp, Xs, Ys = PC.collect("BabyAI-UnlockLocalDist-v0", n, seed)
    tr = ~G.uses_test_colour(Xs); X, Y = Xp[tr], Yp[tr]
    rules = [G.fit_rules(X, Y[:, j], G.SELF_OF[j], True) for j in range(5)]
    i = M.FEATS.index
    shapes = Counter(X[:, i("front_type")].tolist())
    opaque = {s for s, n_ in shapes.items() if n_ > 50 and s != 1 and (X[X[:, i("front_type")] == s][:, i("front2_type")] != 1).mean() < 0.01}
    wall_shape = max((s for s in shapes if s != 1), key=lambda s: shapes[s])
    wall_col = Counter(X[X[:, i("front_type")] == wall_shape][:, i("front_colour")].tolist()).most_common(1)[0][0]
    return rules, opaque, (wall_shape, wall_col)


def episode(env, mind_args, rng, max_steps=300):
    for _ in range(200):
        obs, _ = env.reset(seed=int(rng.integers(1 << 30)))
        u = env.unwrapped                                  # evaluation filter only: the locked door has an unseen colour
        door = [o for o in u.grid.grid if o is not None and o.type == "door" and o.is_locked]
        if door and COLOR_TO_IDX[door[0].color] in G.TEST_COLOURS:
            break
    mind = Mind(*mind_args); V = view_tiles(env); mind.absorb(V); steps = 0

    def goal(s, a, s2):
        if a != 5:
            return False
        ov, pos, d, c = s; f = DIRS[d]; cell = (pos[0] + f[0], pos[1] + f[1])
        before, after = mind.get(ov, cell), dict(s2[0]).get(cell)
        return before[0] != 1 and after is not None and after[0] != before[0]      # 'open' = toggle something that changes

    while steps < max_steps:
        path = mind.plan(goal)
        if path is None:                                   # explore: go to the nearest unobserved cell
            unseen = lambda s, a, s2: s2[1] not in mind.seen and s2[1] != s[1]
            path = mind.plan(unseen, max_depth=25) or [int(rng.choice([0, 1, 2, 2, 2]))]
            path = path[:3]
        for a in path:
            st0 = ((), mind.pos, mind.d, mind.carry)
            expect = mind.step([st0], a)[0]
            row0 = tuple(mind.feats(st0, a)) if a >= 2 else None
            Vb = V
            obs, r, term, trunc, _ = env.step(a); steps += 1
            if r > 0:
                return 1, steps
            if term or trunc:
                return 0, steps
            V = view_tiles(env)
            if a in (0, 1):
                mind.d = (mind.d - 1) % 4 if a == 0 else (mind.d + 1) % 4
            elif a == 2:
                same = sum(V.get((x, y)) == Vb.get((x, y - 1)) for x in range(7) for y in range(1, 7))
                stay = sum(V.get((x, y)) == Vb.get((x, y)) for x in range(7) for y in range(7))
                if same > stay:
                    f = DIRS[mind.d]; mind.pos = (mind.pos[0] + f[0], mind.pos[1] + f[1])
            elif a == 3 and Vb[(3, 5)] != EMPTY and V[(3, 5)] == EMPTY and mind.carry == (0, 0):
                mind.carry = Vb[(3, 5)]
            elif a == 4 and mind.carry != (0, 0) and Vb[(3, 5)] == EMPTY and V[(3, 5)] != EMPTY:
                mind.carry = (0, 0)
            if a in (3, 4, 5):
                f = DIRS[mind.d]; mind.map[(mind.pos[0] + f[0], mind.pos[1] + f[1])] = V[(3, 5)]
            mind.absorb(V)
            if row0 is not None:
                mind.memory[row0] = [V[(3, 5)][0], V[(3, 5)][1], 0, mind.carry[0], mind.carry[1]]
                if a in (3, 5):
                    mind.objmem[Mind.okey(row0)] = mind.memory[row0]
            got = ((), mind.pos, mind.d, mind.carry)
            if (got[1], got[2], got[3]) != (expect[1], expect[2], expect[3]):
                break
    return 0, steps


def run(args):
    seed, n, levels = args
    mind_args = train_mind(seed, n)
    env = gym.make("BabyAI-UnlockLocalDist-v0"); rng = np.random.default_rng(2000 + seed)
    outs = [episode(env, mind_args, rng) for _ in range(levels)]
    return [o[0] for o in outs], [o[1] for o in outs]


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]; n = int(sys.argv[2]); levels = int(sys.argv[3])
    with Pool(len(seeds)) as p:
        rows = p.map(run, [(s, n, levels) for s in seeds])
    succ = [np.mean(r[0]) for r in rows]
    steps = [s for r in rows for ok, s in zip(*r) if ok]
    print(f"pixel agent, partial view: solved {np.mean(succ):.3f} of unseen-colour levels; per seed {[round(x, 2) for x in succ]}; "
          f"mean steps when solved {np.mean(steps) if steps else float('nan'):.1f}")
