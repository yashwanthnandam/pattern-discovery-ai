"""Explorers: different answers to "what should I do next?"

random      - uniform random actions (no curiosity)
novelty     - count-based curiosity: go where I have been least (curiosity about *places*)
greedy      - hypothesis curiosity, 1 step: take the action my laws disagree about
imagination - hypothesis curiosity + planning: search *inside my own learned model*
              for the nearest situation my laws can't confidently predict, then go
              there and run that experiment. Plans are dropped the moment reality
              contradicts the imagined trajectory (surprise -> relearn -> replan).
"""
from collections import deque, defaultdict
import numpy as np
from world import DIRS, AGENT, find_agent


class Explorer:
    def __init__(self, kind, sci, rng, max_nodes=1500, idle_wait=15):
        self.kind, self.sci, self.rng = kind, sci, rng
        self.max_nodes, self.idle_wait = max_nodes, idle_wait
        self.plan, self.expect, self.idle = [], None, 0
        self.visits = defaultdict(int)
        self.experiments = 0

    def new_episode(self):
        self.plan, self.expect = [], None
        self.visits.clear()

    # ---- called by the loop ----------------------------------------------------
    def act(self, g):
        self.visits[find_agent(g)] += 1
        k = self.kind
        if k == "random" or self.sci.model is None:
            return int(self.rng.integers(4))
        if k == "novelty":
            return self._novelty(g)
        if k == "greedy":
            return self.sci.choose_action(g, eps=0.05)
        return self._imagination(g)

    def after(self, g, a, g2):
        """Returns True if the model should be refit now."""
        if self.kind != "imagination":
            return False
        surprised = self.expect is not None and not np.array_equal(self.expect, g2)
        experiment_done = self.expect is not None and not self.plan
        if surprised or experiment_done:
            self.plan = []
            self.expect = None
            return True
        self.expect = None
        return False

    # ---- strategies -----------------------------------------------------------
    def _novelty(self, g):
        r, c = find_agent(g)
        counts = np.array([self.visits[(r + dr, c + dc)] for dr, dc in DIRS], float)
        counts += self.rng.random(4) * 1e-3
        return int(counts.argmin())

    def _imagination(self, g):
        if not self.plan:
            if self.idle > 0:          # recently found nothing to learn: wander a bit
                self.idle -= 1
                return self._novelty(g)
            self.plan = self._search(g) or []
            if not self.plan:
                self.idle = self.idle_wait
                return self._novelty(g)
            self.experiments += 1
        a = self.plan.pop(0)
        # remember what I expect, so reality can contradict me
        self.expect = self.sci.predict(g, a)
        return a

    def _search(self, g):
        """Breadth-first search through imagined futures for an informative experiment."""
        model, frame = self.sci.model, self.sci.model.frame
        seen = {g.tobytes()}
        queue = deque([(g, [])])
        nodes = 0
        while queue and nodes < self.max_nodes:
            s, path = queue.popleft()
            nodes += 1
            order = self.rng.permutation(4)
            for a in order:
                if model.surprise_potential(frame.encode(s, int(a))) > 0:
                    return path + [int(a)]
            for a in order:
                s2 = self.sci.predict(s, int(a))
                if (s2 == AGENT).sum() != 1:
                    continue  # my half-learned model imagined an impossible world
                key = s2.tobytes()
                if key not in seen:
                    seen.add(key)
                    queue.append((s2, path + [int(a)]))
        return None
