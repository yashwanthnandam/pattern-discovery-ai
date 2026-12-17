"""Can curiosity go and get the evidence a concept needs?

World: large, sparse 11x11 worlds with few keys and doors; 100-step episodes. A random
wanderer rarely picks up a key AND then reaches a door, so it rarely sees the puzzle.

Both agents use the same concept-inventing learner. They differ in how they act:
  random   - uniform random moves
  curious  - imagines moves ahead with its CURRENT laws and concept, and heads for
             (a) puzzles: situations where its laws have seen contradictory outcomes, or
             (b) situations it has never seen. It relearns (and re-invents) as it goes.
"""
import json
import sys
from collections import deque
from multiprocessing import Pool
import numpy as np
import concept as C

SPARSE = (0.78, 0.08, 0.04, 0.02, 0.02, 0.03, 0.03)   # empty wall box gem hole key door
CHECKPOINTS = (500, 1000, 2000)


def sparse_world(rng):
    return C.random_world(rng, size=11, probs=SPARSE)


class Mind:
    """The learner's current laws + concept, usable for imagination."""

    def __init__(self, learner, data):
        self.lr = learner
        X, Y, event, first = C.featurize(data)
        self.concept = learner.concept
        Xf = self._inputs(X, event, first)
        self.puzzles = {}
        for j, (S, _, table) in learner.laws.items():
            keys = Xf[:, list(S)] @ (128 ** np.arange(len(S))) if S else np.zeros(len(X), np.int64)
            outcomes = {}
            for k, y in zip(keys.tolist(), Y[:, j].tolist()):
                outcomes.setdefault(k, set()).add(y)
            self.puzzles[j] = {k for k, ys in outcomes.items() if len(ys) > 1}

    def _inputs(self, X, event, first):
        if not self.concept:
            return X
        c = self.concept
        return np.concatenate([X, C.hidden_cols(C.run_hidden(event, first, c["inc"], c["dec"], c["m"]))], 1)

    def features(self, g, h, a):
        x = C.encode(g, a)
        if self.concept:
            x = np.concatenate([x, C.hidden_cols(np.array([h]))[0]])
        return x

    def interest(self, g, h, a):
        """2 = known puzzle, 1 = never seen, 0 = understood."""
        x = self.features(g, h, a)
        score = 0
        for j, (S, _, table) in self.lr.laws.items():
            k = int(x[list(S)] @ (128 ** np.arange(len(S)))) if S else 0
            if k in self.puzzles[j]:
                return 2
            if k not in table:
                score = 1
        return score

    def imagine(self, g, h, a):
        x = self.features(g, h, a)
        w = np.rot90(C.window(g, C.find_agent(g)), a).ravel().copy()
        for j, (S, _, table) in self.lr.laws.items():
            k = int(x[list(S)] @ (128 ** np.arange(len(S)))) if S else 0
            w[j] = table.get(k, x[j])
        if (w == C.AGENT).sum() != 1:
            return None
        win = np.rot90(w.reshape(C.W, C.W), -a)
        g2 = g.copy()
        r, c = C.find_agent(g)
        for i in range(C.W):
            for jj in range(C.W):
                rr, cc = r + i - C.R, c + jj - C.R
                if 0 <= rr < g.shape[0] and 0 <= cc < g.shape[1]:
                    g2[rr, cc] = win[i, jj]
        if (g2 == C.AGENT).sum() != 1:
            return None
        return g2, self.next_h(h, x[C.AHEAD1] * C.T + w[C.AHEAD1])

    def next_h(self, h, event):
        c = self.concept
        if not c:
            return 0
        if event == c["inc"]:
            return h + 1 if c["m"] is None else min(h + 1, c["m"] - 1)
        if c["dec"] is not None and event == c["dec"]:
            return max(h - 1, 0)
        return h

    def plan(self, g, h, rng, max_nodes=800):
        """Breadth-first search in imagination for the nearest interesting experiment."""
        start = (g.tobytes(), h)
        seen, queue, best = {start}, deque([(g, h, [])]), None
        nodes = 0
        while queue and nodes < max_nodes:
            s, hs, path = queue.popleft()
            nodes += 1
            for a in rng.permutation(4):
                sc = self.interest(s, hs, int(a))
                if sc == 2:
                    return path + [int(a)]
                if sc == 1 and best is None:
                    best = path + [int(a)]
            for a in rng.permutation(4):
                nxt = self.imagine(s, hs, int(a))
                if nxt is None:
                    continue
                key = (nxt[0].tobytes(), nxt[1])
                if key not in seen:
                    seen.add(key)
                    queue.append((nxt[0], nxt[1], path + [int(a)]))
        return best


def run(args):
    policy, seed = args
    rng = np.random.default_rng(seed)
    test = C.collect(np.random.default_rng(999), 6000, episode=80)     # dense test worlds
    door_mask = np.array([d["g"][tuple(np.add(C.find_agent(d["g"]), C.DIRS[d["a"]]))] == C.DOOR for d in test])
    carry_mask = door_mask & np.array([d["has_key"] == 1 for d in test])
    data, g, hk, t, ep, h_belief = [], sparse_world(rng), 0, 0, 0, 0
    mind, plan, rows, evidence = None, [], [], 0
    refit_at = set(range(50, CHECKPOINTS[-1] + 1, 50))
    for n in range(1, CHECKPOINTS[-1] + 1):
        if t == 100:
            g, hk, t, ep, h_belief, plan = sparse_world(rng), 0, 0, ep + 1, 0, []
        if policy == "curious" and mind is not None and rng.random() > 0.1:
            if not plan:
                plan = mind.plan(g, h_belief, rng) or [int(rng.integers(4))]
            a = plan.pop(0)
        else:
            a = int(rng.integers(4))
        g2, hk2 = C.step(g, hk, a)
        tgt = g[tuple(np.add(C.find_agent(g), C.DIRS[a]))]
        evidence += int(tgt == C.DOOR and hk == 1)
        data.append(dict(g=g, a=a, g2=g2, ep=ep, t=t, has_key=hk))
        if mind is not None:
            x = C.encode(g, a)
            y_ahead = np.rot90(C.window(g2, C.find_agent(g)), a).ravel()[C.AHEAD1]
            h_belief = mind.next_h(h_belief, x[C.AHEAD1] * C.T + y_ahead)
        g, hk, t = g2, hk2, t + 1
        if n in refit_at:
            lr = C.Learner("inventor").fit(data)
            mind = Mind(lr, data)
            plan = []
            # recompute my belief about the hidden variable for the current episode
            h_belief = 0
            if lr.concept:
                for d in data[-t:] if t else []:
                    x = C.encode(d["g"], d["a"])
                    ya = np.rot90(C.window(d["g2"], C.find_agent(d["g"])), d["a"]).ravel()[C.AHEAD1]
                    h_belief = mind.next_h(h_belief, x[C.AHEAD1] * C.T + ya)
        if n in CHECKPOINTS:
            ok = mind.lr.evaluate(test)
            c = mind.concept
            right = bool(c and c["inc"] == C.KEY * C.T + C.AGENT and c["dec"] == C.DOOR * C.T + C.AGENT)
            rows.append(dict(policy=policy, seed=seed, n=n, concept_right=right, concept=mind.lr.concept_text(),
                             door=float(ok[door_mask].mean()), door_carrying=float(ok[carry_mask].mean()),
                             evidence=evidence))
            print(json.dumps(rows[-1]), flush=True)
    return rows


def main():
    seeds = range(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
    jobs = [(p, s) for s in seeds for p in ("random", "curious")]
    with Pool(min(7, len(jobs))) as pool:
        rows = [r for rs in pool.map(run, jobs) for r in rs]
    json.dump(rows, open("curious_concepts.json", "w"), indent=1)
    print(f"\n{'moves':>6} {'agent':>8} {'concept right':>14} {'door acc':>9} {'door, carrying':>15} {'evidence*':>10}")
    for n in CHECKPOINTS:
        for p in ("random", "curious"):
            rs = [r for r in rows if r["n"] == n and r["policy"] == p]
            print(f"{n:>6} {p:>8} {sum(r['concept_right'] for r in rs):>11}/{len(rs)} "
                  f"{np.mean([r['door'] for r in rs]):>9.3f} {np.mean([r['door_carrying'] for r in rs]):>15.3f} "
                  f"{np.mean([r['evidence'] for r in rs]):>10.1f}")
    print("* evidence = door attempts while actually carrying a key (the decisive experiment)")


if __name__ == "__main__":
    main()
