"""Leading another agent. Worm B repeats A's previous command (a responsive agent A discovered in Round 46/55).
A babbles 1500 moves, finds B's markers (contingency at lag 1), then learns B's body and gait *in terms of its own commands*
(B's motion at t+1 follows A's command at t-1) using the unchanged learner, and drives B forward.
Measured: B's distance in 200 moves when A (a) leads with the learned plan, (b) babbles randomly, (c) runs its OWN learned gait
(B copies those commands, but B's wiring differs)."""
import numpy as np
from worm import Worm
import gait as Gt, others as O


class Pair:
    def __init__(self, seed):
        self.A, self.B = Worm(5, seed=seed), Worm(5, seed=seed + 1000)
        self.B.base = np.array([0.0, 6.0]); self.B.pts = self.B._shape_with(self.B.angles, self.B.base, self.B.heading)
        self.prev = None

    def step(self, a):
        self.A.act(*a)
        if self.prev is not None:
            self.B.act(*self.prev)
        self.prev = a
        return np.concatenate([self.A.observe(), self.B.observe()])


def run(seed):
    rng = np.random.default_rng(seed)
    P = Pair(seed); obs = [np.concatenate([P.A.observe(), P.B.observe()])]; acts = []
    for _ in range(1500):
        a = (int(rng.integers(3)), int(rng.choice([-1, 1]))); acts.append(a); obs.append(P.step(a))
    obs = np.array(obs)
    lab, _ = O.classify(obs, np.array([m * 2 + (s > 0) for m, s in acts]))
    bm = [i for i in range(10) if lab[i] == "responsive other"]
    if len(bm) != 5:
        return None
    ob = obs[:, bm]
    # B's step t (obs t+1 -> t+2) is driven by A's command t
    polB, _, _ = Gt.plan_from(ob[1:], acts[:-1], P.B, rng)
    selfpol, _, _ = Gt.learn_and_plan(Worm(5, seed=seed), 1500, np.random.default_rng(seed + 1))
    out = {}
    for name in ("lead (learned model of B)", "random babbling", "A's own gait"):
        P = Pair(seed); o = np.concatenate([P.A.observe(), P.B.observe()]); start = P.B.pts.mean(0)
        for _ in range(200):
            if name.startswith("lead"):
                a = polB(o[bm])                # choose for B's posture (one-step lag ignored)
            elif name.startswith("random"):
                a = (int(rng.integers(3)), int(rng.choice([-1, 1])))
            else:
                a = selfpol(o[:5][:, :] if False else P.A.observe())
            o = P.step(a)
        out[name] = float(np.linalg.norm(P.B.pts.mean(0) - start))
    return out


if __name__ == "__main__":
    rows = [r for r in (run(s) for s in range(10)) if r]
    print(f"B's markers identified in {len(rows)}/10 scenes")
    for k in rows[0]:
        v = [r[k] for r in rows]; print(f"{k:>28}: B travels {np.mean(v):.2f} body lengths / 200 moves  {np.round(v, 1).tolist()}")
