"""External task: Gymnasium MuJoCo Swimmer-v5 (a standard 3-link swimmer; return = forward progress - control cost over 1000 steps).
Our learner, adapted minimally: posture = its 2 joint angles in 5 bins each (25 postures); 9 actions (each joint torque -1/0/+1),
held for K steps; curious babbling (least-tried action in this posture); tabular model (reward mean, next-posture counts);
average-reward value iteration. Equal budget of environment steps for the baseline: a sine-wave controller
a_i(t) = A sin(w t + i*phi) tuned by random search (each candidate scored on one 1000-step episode).
Also: random actions. Scored on 1000-step episodes from fresh starts."""
import os, sys, itertools
import numpy as np
import gymnasium as gym
from collections import Counter, defaultdict
from multiprocessing import Pool

K = int(os.environ.get("K", 10)); BUDGET = int(os.environ.get("BUDGET", 20000))
EDGES = np.array([-0.9, -0.3, 0.3, 0.9])
ACTS = [np.array(a, float) for a in itertools.product((-1, 0, 1), repeat=2)]

VEL = os.environ.get("VEL") == "1"
def posture(o):                       # obs: [0] body angle, [1:3] joint angles, [3:5] body velocity, [5] ang vel, [6:8] joint vels
    p = tuple(np.digitize(o[1:3], EDGES))
    return p + tuple((o[6:8] > 0).astype(int)) if VEL else p

def episode(policy, seed):
    e = gym.make("Swimmer-v5"); o, _ = e.reset(seed=seed); R = 0.0; t = 0
    while True:
        a = policy(o, t)
        for _ in range(K if policy.__dict__.get("held") else 1):
            o, r, term, trunc, _ = e.step(a); R += r; t += 1
            if term or trunc: return R

def learner(seed):
    rng = np.random.default_rng(seed); e = gym.make("Swimmer-v5"); o, _ = e.reset(seed=seed)
    tried = Counter(); Rw = defaultdict(list); NX = defaultdict(Counter); steps = 0
    while steps < BUDGET:
        s = posture(o); c = [tried[(s, i)] for i in range(9)]; best = [i for i in range(9) if c[i] == min(c)]
        a = best[rng.integers(len(best))]; tried[(s, a)] += 1; r = 0.0
        for _ in range(K):
            o, rr, term, trunc, _ = e.step(ACTS[a]); r += rr; steps += 1
            if term or trunc: o, _ = e.reset(seed=int(rng.integers(1 << 30))); break
        Rw[(s, a)].append(r); NX[(s, a)][posture(o)] += 1
    states = sorted({k[0] for k in Rw}); V = {s: 0.0 for s in states}
    Rm = {k: np.mean(v) for k, v in Rw.items()}
    def q(s, a):
        n = NX[(s, a)]; tot = sum(n.values())
        return Rm[(s, a)] + sum(c * V.get(s2, 0.0) for s2, c in n.items()) / tot
    for _ in range(200):
        V2 = {s: max([q(s, a) for a in range(9) if (s, a) in Rm] or [0.0]) for s in states}
        r0 = V2[states[0]]; V = {s: v - r0 for s, v in V2.items()}
    def pol(o, t):
        s = posture(o); qs = [(q(s, a), a) for a in range(9) if (s, a) in Rm]
        return ACTS[max(qs)[1]] if qs else ACTS[rng.integers(9)]
    pol.held = True
    return pol

def sine(seed):
    rng = np.random.default_rng(seed); best = (-1e9, None); n = BUDGET // 1000
    for i in range(n):
        A, w, phi = rng.uniform(0.2, 1.0), rng.uniform(0.05, 0.6), rng.uniform(-np.pi, np.pi)
        f = lambda o, t, A=A, w=w, phi=phi: np.array([A * np.sin(w * t), A * np.sin(w * t + phi)])
        R = episode(f, seed * 100 + i)
        if R > best[0]: best = (R, f)
    return best[1]

def run(seed):
    lp = learner(seed); sp = sine(seed)
    rnd = np.random.default_rng(seed + 5)
    rp = lambda o, t: rnd.uniform(-1, 1, 2)
    ev = lambda p: np.mean([episode(p, 10_000 + seed * 10 + k) for k in range(3)])
    return ev(lp), ev(sp), ev(rp)

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    with Pool(8) as p: out = np.array(p.map(run, range(n)))
    print(f"Swimmer-v5, {BUDGET} env steps, K={K}: learner {out[:,0].mean():.1f}  tuned sine {out[:,1].mean():.1f}  random {out[:,2].mean():.1f}")
    print("per seed learner", out[:, 0].round(1).tolist(), " sine", out[:, 1].round(1).tolist())
    print("learner >= sine on", int((out[:, 0] >= out[:, 1]).sum()), "/", n)
