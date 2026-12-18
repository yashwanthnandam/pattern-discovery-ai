"""Hardware stress test (MuJoCo). Realistic-ish faults: camera noise 0.05 segment (averaged over AVG frames), 20% silent servo
failures, 1-step command latency. Then, mid-run, one motor DIES (frozen at its current angle, or limp = no torque).
The worm must notice from surprise (its model predicted its own bend would change; repeatedly it did not) and replan its gait
on its existing model without that motor (no new babbling).
Compared over 200 actions after damage: old gait unchanged, self-repair (detect + replan), relearn from scratch
(1500 new babbling actions with the broken body), hand-designed wave (true wiring). Also reported: servo time at 2 moves/s."""
import os, sys
from collections import Counter
import numpy as np
from multiprocessing import Pool
import mujoco
from mjworm import MjWorm
import discover_body as B
import gait as Gt

NOISE, FAIL = 0.005, 0.2          # metres (0.05 segment), failure probability


class FaultyWorm(MjWorm):
    def __init__(self, seed):
        super().__init__(seed=seed, noise=NOISE, fail=FAIL)
        self.pending, self.dead = None, None

    def kill(self, motor, mode):
        self.dead = self.motor_to_joint[motor]
        if mode == "limp":
            a = self.dead                      # actuator a drives hinge j(a+1) = joint index a
            self.m.actuator_gainprm[a, 0] = 0; self.m.actuator_biasprm[a, 1] = 0; self.m.actuator_biasprm[a, 2] = 0

    def act(self, motor, sign):                # 1-step latency: execute the previous command
        prev, self.pending = self.pending, (motor, sign)
        if prev is None:
            return super().act(motor, 0)
        m, s = prev
        if self.dead is not None and self.motor_to_joint[m] == self.dead:
            s = 0                              # dead motor: command does nothing
        return super().act(m, s)


class Mind:
    """learned model (posture x action -> next posture, forward displacement) + planner with excluded motors."""
    def __init__(self, w, n, rng):
        obs, acts = B.babble(w, n, rng)
        # latency: the observed effect at t+1 belongs to the command issued at t-1
        acts = [(0, 0)] + acts[:-1]
        links, ends, self.wiring = B.discover(obs[1:], acts[1:], w.n)
        nb = {i: [j for l in links for j in l if i in l and j != i] for i in range(w.n)}
        chain = [ends[0]]
        while len(chain) < w.n:
            chain.append([j for j in nb[chain[-1]] if j not in chain][0])
        self.nb, self.mids, self.tail, self.head = nb, chain[1:-1], chain[0], chain[-1]
        self.nm = w.n_motors; nxt, disp = {}, {}
        for t, (m, s) in enumerate(acts):
            if s == 0:
                continue
            p, p2 = self.post(obs[t]), self.post(obs[t + 1])
            ax = obs[t][self.head] - obs[t][self.tail]; ax /= np.linalg.norm(ax) + 1e-9
            nxt.setdefault((p, m, s), []).append(p2); disp.setdefault((p, m, s), []).append(float((obs[t + 1].mean(0) - obs[t].mean(0)) @ ax))
        self.nxt = {k: Counter(v).most_common(1)[0][0] for k, v in nxt.items()}
        self.R = {k: np.mean(v) for k, v in disp.items()}
        self.rng = rng
        self.plan(set())

    def practice(self, w, n, rng):
        """babble n actions with the working motors only, keep the known body plan, refit the transition model."""
        good = [m for m in range(self.nm) if m not in self.excluded]
        obs = [w.observe()]; acts = []
        for _ in range(n):
            a = (int(rng.choice(good)), int(rng.choice([-1, 1]))); obs.append(w.act(*a)); acts.append(a)
        acts = [(0, 0)] + acts[:-1]; nxt, disp = {}, {}
        for t, (m, s) in enumerate(acts):
            if s == 0:
                continue
            p, p2 = self.post(obs[t]), self.post(obs[t + 1])
            ax = obs[t][self.head] - obs[t][self.tail]; ax /= np.linalg.norm(ax) + 1e-9
            nxt.setdefault((p, m, s), []).append(p2); disp.setdefault((p, m, s), []).append(float((obs[t + 1].mean(0) - obs[t].mean(0)) @ ax))
        self.nxt = {k: Counter(v).most_common(1)[0][0] for k, v in nxt.items()}
        self.R = {k: np.mean(v) for k, v in disp.items()}
        self.plan(self.excluded)

    def post(self, o):
        return Gt.posture(o, self.nb, self.mids)

    def plan(self, excluded):
        self.excluded = excluded
        A = [(m, s) for m in range(self.nm) if m not in excluded for s in (-1, 1)]
        states = sorted({k[0] for k in self.R} | set(self.nxt.values()))
        V = {s: 0.0 for s in states}
        for _ in range(200):
            V2 = {s: max([self.R[(s, m, g)] + V.get(self.nxt[(s, m, g)], 0) for m, g in A if (s, m, g) in self.R] or [0]) for s in states}
            ref = V2[states[0]]; V = {s: v - ref for s, v in V2.items()}
        self.V, self.A = V, A

    def choose(self, o):
        p = self.post(o)
        q = [(self.R[(p, m, g)] + self.V.get(self.nxt[(p, m, g)], 0), m, g) for m, g in self.A if (p, m, g) in self.R]
        if not q:
            return self.A[self.rng.integers(len(self.A))]
        return max(q)[1:]


def drive(w, choose, steps, mind=None, repair=False):
    """returns distance (body lengths); with repair: detects a dead motor by repeated surprise at its own joint."""
    o = w.observe(); start = w.pts.mean(0); hist = []; miss = Counter(); detected_at = None
    for t in range(steps):
        m, s = choose(o); o2 = w.act(m, s)
        if repair:
            hist.append((o, m, s))
            if len(hist) >= 2:                                  # latency: o2 shows the effect of the command 2 calls ago
                po, pm, ps = hist[-2]
                marker = mind.wiring[pm]; idx = mind.mids.index(marker) if marker in mind.mids else None
                pred = mind.nxt.get((mind.post(po), pm, ps))
                if idx is not None and pred is not None and pred[idx] != mind.post(po)[idx]:
                    if mind.post(o2)[idx] == mind.post(po)[idx]:
                        miss[pm] += 1                           # predicted my bend would change; it did not
                    else:
                        miss[pm] = 0
                    if miss[pm] >= 6 and pm not in mind.excluded:
                        mind.plan(mind.excluded | {pm}); detected_at = t
        o = o2
    return float(np.linalg.norm(w.pts.mean(0) - start) / 0.1), detected_at


def one(args):
    seed, mode = args
    rng = np.random.default_rng(seed)
    try:
        w = FaultyWorm(seed); mind = Mind(w, 1500, rng)
    except (IndexError, ValueError, KeyError):
        return {"intact body failed": 1}
    out = {}
    w = FaultyWorm(seed); out["before damage"], _ = drive(w, mind.choose, 200)
    victim = int(np.random.default_rng(seed + 50).integers(3))
    w = FaultyWorm(seed); drive(w, mind.choose, 50); w.kill(victim, mode)
    out["old gait"], _ = drive(w, mind.choose, 200)
    w = FaultyWorm(seed); drive(w, mind.choose, 50); w.kill(victim, mode)
    out["self-repair"], det = drive(w, mind.choose, 200, mind, repair=True)
    out["victim found"] = float(victim in mind.excluded)
    mind.practice(w, int(os.environ.get("PRACTICE", 300)), rng)                                  # practise PRACTICE moves with the remaining motors
    out["self-repair + practice"], _ = drive(w, mind.choose, 200)     # same damaged body it practised on
    mind.plan(set())
    out["detected dead motor right"] = float(det is not None and victim in mind.excluded or det is not None)
    try:
        w = FaultyWorm(seed); w.kill(victim, mode); m2 = Mind(w, 1500, np.random.default_rng(seed + 9))
        w = FaultyWorm(seed); w.kill(victim, mode); out["relearn from scratch"], _ = drive(w, m2.choose, 200)
    except (IndexError, ValueError, KeyError):
        out["relearn from scratch"] = 0.0; out["relearn body failed"] = 1
    w = FaultyWorm(seed); w.kill(victim, mode); inv = {j: k for k, j in enumerate(w.motor_to_joint)}; tick = [0]
    def wave(o):
        tick[0] += 1; j = tick[0] % 3; tg = int(np.round(2 * np.sin((tick[0] // 3) * 0.8 - j * 1.6)))
        return inv[j], int(np.sign(tg - w.angles[j]) or 1)
    out["hand-designed wave"], _ = drive(w, wave, 200)
    out["detect step"] = -1 if det is None else det
    return out


if __name__ == "__main__":
    os.environ.setdefault("AVG", "10")
    for mode in sys.argv[1].split(","):
        with Pool(6) as p:
            allrows = p.map(one, [(s, mode) for s in range(6)])
        rows = [r for r in allrows if "intact body failed" not in r]
        print(f"   intact body discovery failed for {6 - len(rows)}/6 worms; relearn body failed {sum(r.get('relearn body failed', 0) for r in rows)}/{len(rows)}")
        print(f"== motor dies ({mode}); noise 0.05 seg, 20% servo failures, 1-step latency; 6 worms; distance in 200 actions")
        for k in ("before damage", "old gait", "self-repair", "self-repair + practice", "relearn from scratch", "hand-designed wave", "victim found"):
            v = [r[k] for r in rows]; print(f"   {k:>22}: {np.mean(v):.2f}  {np.round(v, 1).tolist()}")
        print("   detection step after damage:", [r["detect step"] for r in rows], flush=True)
