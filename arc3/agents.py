"""ARC-AGI-3 harness + baselines.

Split (fixed now, never changed): 8 DEV games for development, 17 HELD-OUT games used once at the end.
Agents:
  random  - uniform over available actions (clicks at uniform random pixels)
  graph   - training-free frame-graph explorer in the spirit of Rudakov et al. 2025 (arXiv 2512.24156):
            states = frame hashes; take untried actions first; else BFS through the known graph to the
            nearest state with untried actions. Click candidates = centres of single-colour objects.
Metric: levels completed within a budget of actions per game (and actions per level).
Usage: python agents.py [agent,...] [budget] [seeds] [games: dev|held|id,id]
"""
import hashlib
import json
import os
import sys
import time
from collections import deque
from multiprocessing import Pool
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GAMES_DIR = os.path.join(HERE, "..", "benchmarks", "arc3_games")
ALL = sorted(['ka59', 'm0r0', 'wa30', 'bp35', 'cn04', 'g50t', 's5i5', 'dc22', 'ft09', 'cd82', 'tn36', 'lf52', 'tr87',
              'sb26', 'sk48', 'lp85', 'ls20', 'su15', 'r11l', 'tu93', 'vc33', 're86', 'sc25', 'ar25', 'sp80'])
_perm = np.random.default_rng(2026).permutation(len(ALL))
DEV = sorted(ALL[i] for i in _perm[:8])
HELD = sorted(ALL[i] for i in _perm[8:])


def make(game):
    from arc_agi import Arcade
    import logging
    logging.disable(logging.INFO)
    from arc_agi import OperationMode
    return Arcade(environments_dir=GAMES_DIR, operation_mode=OperationMode.OFFLINE).make(game)


def act(env, a, data=None):
    from arcengine.enums import GameAction
    return env.step(GameAction.from_id(a), data=data)


def frame_of(obs):
    return np.array(obs.frame[-1], dtype=np.int16)


def segment(fr, max_objs=40, with_info=False):
    """Centres of 4-connected single-colour components (excluding the most common colour), small first."""
    H, W = fr.shape
    bg = int(np.bincount(fr.ravel().clip(0)).argmax())
    seen = np.zeros(fr.shape, bool)
    objs = []
    for y in range(H):
        for x in range(W):
            if seen[y, x] or fr[y, x] == bg:
                continue
            col, st, cells = fr[y, x], [(y, x)], []
            seen[y, x] = True
            while st:
                cy, cx = st.pop()
                cells.append((cy, cx))
                for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                    if 0 <= ny < H and 0 <= nx < W and not seen[ny, nx] and fr[ny, nx] == col:
                        seen[ny, nx] = True
                        st.append((ny, nx))
            ys, xs = zip(*cells)
            objs.append((len(cells), int(np.mean(xs)), int(np.mean(ys)), int(col)))
    objs.sort()
    if with_info:
        return [(x, y, c, n) for n, x, y, c in objs[:max_objs]]
    return [(x, y) for _, x, y, _ in objs[:max_objs]]


def actions_for(obs, fr):
    acts = []
    for a in obs.available_actions:
        if a == 6:
            acts += [(6, x, y) for x, y in segment(fr)]
        else:
            acts.append((a, None, None))
    return acts


KEY_MODE = os.environ.get("KEY_MODE", "raw")


def key_of(fr, level, mode=None):
    mode = mode or KEY_MODE
    if mode == "blocks4":
        b = fr.reshape(16, 4, 16, 4).transpose(0, 2, 1, 3).reshape(16, 16, 16)
        f = np.array([[np.bincount(c.ravel().clip(0, 15), minlength=16).argmax() for c in row] for row in b], np.int16)
    elif mode == "blocks2":
        b = fr.reshape(32, 2, 32, 2).transpose(0, 2, 1, 3).reshape(32, 32, 4)
        f = b.max(2).astype(np.int16)
    else:
        f = fr
    return hashlib.md5(f.tobytes() + bytes([level % 256])).hexdigest()


class RandomAgent:
    def __init__(self, rng):
        self.rng = rng

    def choose(self, obs, fr):
        a = int(self.rng.choice(obs.available_actions))
        return (a, int(self.rng.integers(64)), int(self.rng.integers(64))) if a == 6 else (a, None, None)

    def observe(self, *args):
        pass


class GraphAgent:
    """Frame-graph explorer: untried actions first, else BFS to nearest frontier."""

    def __init__(self, rng):
        self.rng = rng
        self.edges = {}          # state -> {action: next_state}
        self.untried = {}        # state -> list of actions
        self.plan = []

    def _ensure(self, s, obs, fr):
        if s not in self.untried:
            acts = actions_for(obs, fr)
            order = self.rng.permutation(len(acts))
            self.untried[s] = [acts[i] for i in order]
            self.edges[s] = {}

    def choose(self, obs, fr):
        s = self.cur
        self._ensure(s, obs, fr)
        if self.plan:
            return self.plan.pop(0)
        if self.untried[s]:
            return self.untried[s].pop()
        # BFS to nearest state with untried actions
        prev, q = {s: None}, deque([s])
        while q:
            u = q.popleft()
            if self.untried.get(u):
                path = []
                while prev[u] is not None:
                    p, a = prev[u]
                    path.append(a)
                    u = p
                self.plan = path[::-1]
                if self.plan:
                    return self.plan.pop(0)
                break
            for a, v in self.edges.get(u, {}).items():
                if v not in prev:
                    prev[v] = (u, a)
                    q.append(v)
        return self.choose_random(obs)

    def choose_random(self, obs):
        a = int(self.rng.choice(obs.available_actions))
        return (a, int(self.rng.integers(64)), int(self.rng.integers(64))) if a == 6 else (a, None, None)

    def observe(self, s, a, s2, new_level):
        if new_level:
            self.edges, self.untried, self.plan = {}, {}, []
            return
        self.edges.setdefault(s, {})[a] = s2
        if self.plan and s2 != self.expect_after(s, a):
            self.plan = []

    def expect_after(self, s, a):
        return self.edges.get(s, {}).get(a)


class AutoGraphAgent(GraphAgent):
    """Explores randomly for PROBE steps, then picks its own state abstraction from that experience:
    the coarsest view whose dynamics stay about as deterministic as the raw view and that does not collapse
    (>= 10 states). Then explores the graph under that view."""
    PROBE = 400

    def __init__(self, rng):
        super().__init__(rng)
        self.mode, self.hist = "raw", []

    def choose(self, obs, fr):
        if len(self.hist) < self.PROBE:
            return self.choose_random(obs)
        return super().choose(obs, fr)

    def record(self, fr, a, level):
        if len(self.hist) < self.PROBE:
            self.hist.append((fr, a, level))
            if len(self.hist) == self.PROBE:
                self.mode = self.pick_mode()
                self.edges, self.untried, self.plan = {}, {}, []

    def pick_mode(self):
        stats = {}
        for m in ("raw", "blocks2", "blocks4"):
            ks = [key_of(f, l, m) for f, _, l in self.hist]
            trans, cnt = {}, {}
            for s, (_, a, _), s2 in zip(ks[:-1], self.hist[:-1], ks[1:]):
                trans.setdefault((s, a), set()).add(s2)
                cnt[(s, a)] = cnt.get((s, a), 0) + 1
            rep = [k for k, c in cnt.items() if c >= 2]
            det = np.mean([len(trans[k]) == 1 for k in rep]) if rep else 1.0
            stats[m] = (len(set(ks)), det)
        raw_det = stats["raw"][1]
        for m in ("blocks4", "blocks2"):
            n, det = stats[m]
            if n >= 10 and det >= raw_det - 0.05:
                return m
        return "raw"


def size_bucket(n):
    return 0 if n <= 4 else 1 if n <= 16 else 2 if n <= 64 else 3


class EffectAgent(GraphAgent):
    """Learns what its actions do. Effect classes: a plain action id, or a click on an object described by
    (colour, size bucket). Online counts give P(frame changes | effect class) with an optimistic prior.
    Untried actions are tried in order of predicted effect; classes that never changed anything after
    several tries are dropped (learned no-ops)."""
    NOOP_AFTER = 6

    def __init__(self, rng):
        super().__init__(rng)
        self.tries, self.changes = {}, {}
        self.cls = {}                                    # action tuple -> effect class (per frame)

    def p_change(self, c):
        return (self.changes.get(c, 0) + 1) / (self.tries.get(c, 0) + 1)     # optimistic Laplace-style prior

    def _ensure(self, s, obs, fr):
        if s in self.untried:
            return
        acts = []
        for a in obs.available_actions:
            if a == 6:
                for x, y, c, n in segment(fr, with_info=True):
                    acts.append((6, x, y)); self.cls[(6, x, y)] = (6, c, size_bucket(n))
            else:
                acts.append((a, None, None)); self.cls[(a, None, None)] = (a,)
        self.untried[s] = acts
        self.edges[s] = {}

    def choose(self, obs, fr):
        s = self.cur
        self._ensure(s, obs, fr)
        if not self.plan and self.untried[s]:
            live = [a for a in self.untried[s]
                    if not (self.tries.get(self.cls[a], 0) >= self.NOOP_AFTER and self.changes.get(self.cls[a], 0) == 0)]
            self.untried[s] = live
            if live:
                best = max(live, key=lambda a: (self.p_change(self.cls[a]), self.rng.random()))
                live.remove(best)
                return best
        return super().choose(obs, fr)

    def observe(self, s, a, s2, new_level):
        c = self.cls.get(a)
        if c is not None:
            self.tries[c] = self.tries.get(c, 0) + 1
            self.changes[c] = self.changes.get(c, 0) + int(s2 != s)
        super().observe(s, a, s2, new_level)


class EffectMaskAgent(EffectAgent):
    """EffectAgent + learns which screen rows change regardless of what it does (animations, countdown bars)
    and ignores them, both for 'did my action change anything?' and for recognising states."""
    def __init__(self, rng):
        super().__init__(rng)
        self.row_changes, self.steps = np.zeros(64), 0
        self.mask = np.zeros((64, 64), bool)

    def see(self, fr, fr2):
        self.steps += 1
        self.row_changes += (fr != fr2).any(1)
        if self.steps in (50, 200, 800):
            new = np.repeat((self.row_changes / self.steps > 0.85)[:, None], 64, 1)
            if (new != self.mask).any():
                self.mask = new
                self.edges, self.untried, self.plan = {}, {}, []      # states are now named differently

    def view(self, fr):
        f = fr.copy()
        f[self.mask] = -1
        return f


def colour_hist(fr):
    return np.bincount(fr.ravel().clip(0, 15), minlength=16).astype(float)


class GoalAgent(EffectMaskAgent):
    """Infers the goal from completed levels: the overall change in colour counts from the start to the end of
    a solved level (e.g. 'colour 9 disappears'). On later levels, when choosing which unexplored state to go to,
    it prefers states that moved the colour counts in that direction (minus a small cost per step of distance).
    Before any level is solved it behaves exactly like EffectMaskAgent."""
    def __init__(self, rng):
        super().__init__(rng)
        self.goal = None
        self.h = {}                     # state -> colour histogram
        self.level_start = None
        self.last_hist = None

    def see(self, fr, fr2):
        super().see(fr, fr2)
        h2 = colour_hist(fr2)
        if self.level_start is None:
            self.level_start = colour_hist(fr)
        self.last_hist, self.cur_hist = colour_hist(fr), h2

    def score(self, s):
        if self.goal is None or s not in self.h:
            return 0.0
        return float(np.dot(self.h[s] - self.level_start, self.goal))

    def choose(self, obs, fr):
        self.h.setdefault(self.cur, colour_hist(fr))
        if self.goal is None or self.plan:
            return super().choose(obs, fr)
        s = self.cur
        self._ensure(s, obs, fr)
        if self.untried[s]:
            return super().choose(obs, fr)
        # BFS over the known graph; pick the frontier state with best goal score minus distance cost
        prev, q, dist, best = {s: None}, deque([s]), {s: 0}, None
        while q:
            u = q.popleft()
            if self.untried.get(u) and u != s:
                val = self.score(u) - 0.5 * dist[u]
                if best is None or val > best[0]:
                    best = (val, u)
            for a, v in self.edges.get(u, {}).items():
                if v not in prev:
                    prev[v] = (u, a); dist[v] = dist[u] + 1; q.append(v)
        if best is None:
            return super().choose(obs, fr)
        u, path = best[1], []
        while prev[u] is not None:
            p, a = prev[u]; path.append(a); u = p
        self.plan = path[::-1]
        return self.plan.pop(0)

    def observe(self, s, a, s2, new_level):
        if new_level and self.level_start is not None and self.last_hist is not None:
            delta = self.last_hist - self.level_start          # what this level's solution changed
            n = np.abs(delta).sum()
            if n > 0:
                g = delta / n
                self.goal = g if self.goal is None else 0.5 * (self.goal + g)
            self.level_start, self.h = None, {}
        super().observe(s, a, s2, new_level)


class ObjectAgent(EffectAgent):
    """Discovers which objects it controls (objects.discover) from a short random probe, then names states by
    the positions of controlled objects + a coarse colour inventory (+ level), instead of by pixels.
    If nothing controllable is found (click-only games), it falls back to the 4x4-block view."""
    PROBE = 300

    def __init__(self, rng):
        super().__init__(rng)
        self.trans, self.controlled, self.prev_fr = [], None, None

    def see(self, fr, fr2):
        if self.controlled is None:
            self.trans.append((fr, self._last_a, fr2))
            if len(self.trans) >= self.PROBE:
                import objects as O
                self.controlled = O.discover(self.trans)
                self.edges, self.untried, self.plan = {}, {}, []

    def choose(self, obs, fr):
        if self.controlled is None:
            acts = [a for a in obs.available_actions if a != 6] or [6]
            a = int(self.rng.choice(acts))
            out = (a, int(self.rng.integers(64)), int(self.rng.integers(64))) if a == 6 else (a, None, None)
        else:
            out = super().choose(obs, fr)
        self._last_a = out[0]
        return out

    def key(self, fr, level):
        if not self.controlled:
            return key_of(fr, level, "blocks4")
        import objects as O
        cents = O.centroids(fr)
        pos = tuple((c, round(cents[c][0]), round(cents[c][1])) if c in cents else (c, -1, -1) for c in sorted(self.controlled))
        inv = tuple((np.bincount(fr.ravel().clip(0, 15), minlength=16) // 8).tolist())
        return hashlib.md5(str((pos, inv, level)).encode()).hexdigest()


AGENTS = {"object": ObjectAgent, "goal": GoalAgent, "random": RandomAgent, "graph": GraphAgent, "auto": AutoGraphAgent, "effect": EffectAgent,
          "effect-mask": EffectMaskAgent}


def play(args):
    agent_name, game, seed, budget = args
    rng = np.random.default_rng(seed)
    env = make(game)
    obs = env.reset()
    agent = AGENTS[agent_name](rng)
    fr = frame_of(obs)
    level = obs.levels_completed
    keyf = (agent.key if hasattr(agent, "key") else
            lambda f, l: key_of(agent.view(f) if hasattr(agent, "view") else f, l, getattr(agent, "mode", None)))
    agent.cur = keyf(fr, level)
    level_at, t0 = [], time.time()
    for n in range(1, budget + 1):
        a = agent.choose(obs, fr)
        data = {"x": a[1], "y": a[2]} if a[0] == 6 else None
        obs2 = act(env, a[0], data)
        if obs2 is None:
            break
        if obs2.state.name in ("GAME_OVER",):
            obs2 = env.reset()
        fr2 = frame_of(obs2)
        if hasattr(agent, "see"):
            agent.see(fr, fr2)
        new_level = obs2.levels_completed > level
        if new_level:
            level_at.append(n)
        level = max(level, obs2.levels_completed)
        if hasattr(agent, "record"):
            agent.record(fr2, a, level)
        s2 = keyf(fr2, level)
        agent.observe(agent.cur, a, s2, new_level)
        agent.cur, obs, fr = s2, obs2, fr2
        if obs.state.name == "WIN":
            break
    return dict(agent=agent_name, game=game, seed=seed, levels=level, win_levels=obs.win_levels, mode=getattr(agent, "mode", KEY_MODE),
                level_at=level_at, steps=n, secs=round(time.time() - t0, 1))


if __name__ == "__main__":
    agents = sys.argv[1].split(",") if len(sys.argv) > 1 else ["random", "graph"]
    budget = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
    seeds = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    which = sys.argv[4] if len(sys.argv) > 4 else "dev"
    games = DEV if which == "dev" else HELD if which == "held" else which.split(",")
    print("DEV games:", DEV)
    jobs = [(a, g, s, budget) for a in agents for g in games for s in range(seeds)]
    t0 = time.time()
    with Pool(8) as p:
        rows = p.map(play, jobs, chunksize=1)
    print(f"{len(jobs)} runs in {time.time() - t0:.0f}s, budget {budget} actions")
    for g in games:
        line = f"  {g}: "
        for a in agents:
            rs = [r for r in rows if r["game"] == g and r["agent"] == a]
            line += f"{a} {np.mean([r['levels'] for r in rs]):.2f}/{rs[0]['win_levels']}   "
        print(line)
    for a in agents:
        rs = [r for r in rows if r["agent"] == a]
        print(f"  TOTAL {a}: mean levels/game {np.mean([r['levels'] for r in rs]):.2f}; games with >=1 level "
              f"{sum(np.mean([r['levels'] for r in rs if r['game'] == g]) > 0 for g in games)}/{len(games)}")
    json.dump(rows, open(os.path.join(HERE, f"results_{which}_{'-'.join(agents)}_{budget}_{KEY_MODE}.json"), "w"), indent=1)
