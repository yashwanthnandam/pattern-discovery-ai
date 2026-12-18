"""External chain task: MaMuJoCo ManySegmentSwimmer 4x2 (a 9-segment swimmer, 4 agents x 2 joints, shared team reward).
Decentralised tabular learners (one per agent, acting simultaneously, actions held K steps), curious babbling on shared experience:
  own : agent's posture = its 2 joint angles (5 bins each) -> 25 states x 9 actions
  nbr : own posture + the sign (3 bins) of each neighbour's nearest joint angle -> up to 225 states
Baselines at the same env-step budget: one travelling sine wave over all 8 joints, tuned centrally by random search; random.
Global state layout: [0] body angle, [1:9] joint angles, then velocities. Score: mean 1000-step team return."""
import os, sys, itertools
import numpy as np
from collections import Counter, defaultdict
from multiprocessing import Pool
import warnings; warnings.filterwarnings("ignore")
from gymnasium_robotics import mamujoco_v1

K = int(os.environ.get("K", 5)); BUDGET = int(os.environ.get("BUDGET", 20000))
EDGES = np.array([-0.9, -0.3, 0.3, 0.9]); ACTS = [np.array(a, float) for a in itertools.product((-1, 0, 1), repeat=2)]
NA = 4

_E = None
def env():                     # one env per process (its XML is written/deleted on creation: parallel creation collides)
    global _E
    if _E is None: _E = mamujoco_v1.parallel_env("ManySegmentSwimmer", "4x2")
    return _E

def state_of(s, k, law):
    q = s[1:9]; own = tuple(np.digitize(q[2 * k:2 * k + 2], EDGES))
    if law == "own": return own
    nb = []
    if k > 0: nb.append(int(np.sign(np.round(q[2 * k - 1] / 0.3))))
    if k < NA - 1: nb.append(int(np.sign(np.round(q[2 * k + 2] / 0.3))))
    return own + tuple(nb)

def run_ep(choose, seed, held=True):
    e = env(); e.reset(seed=seed); R = 0.0; t = 0
    while t < 1000:
        s = e.state(); acts = choose(s, t)
        for _ in range(K if held else 1):
            _, r, term, trunc, _ = e.step({a: acts[i] for i, a in enumerate(e.agents)}); R += list(r.values())[0]; t += 1
            if any(term.values()) or any(trunc.values()) or t >= 1000: return R
    return R

def learn(seed, law):
    rng = np.random.default_rng(seed); e = env(); e.reset(seed=seed)
    tried = [Counter() for _ in range(NA)]; Rw = [defaultdict(list) for _ in range(NA)]; NX = [defaultdict(Counter) for _ in range(NA)]
    steps = 0
    while steps < BUDGET:
        s = e.state(); st = [state_of(s, k, law) for k in range(NA)]; a = []
        for k in range(NA):
            c = [tried[k][(st[k], i)] for i in range(9)]; b = [i for i in range(9) if c[i] == min(c)]
            a.append(b[rng.integers(len(b))]); tried[k][(st[k], a[-1])] += 1
        r = 0.0
        for _ in range(K):
            _, rr, term, trunc, _ = e.step({ag: ACTS[a[i]] for i, ag in enumerate(e.agents)}); r += list(rr.values())[0]; steps += 1
            if any(term.values()) or any(trunc.values()): e.reset(seed=int(rng.integers(1 << 30))); break
        s2 = e.state()
        for k in range(NA): Rw[k][(st[k], a[k])].append(r); NX[k][(st[k], a[k])][state_of(s2, k, law)] += 1
    pols = []
    for k in range(NA):
        Rm = {x: np.mean(v) for x, v in Rw[k].items()}; states = sorted({x[0] for x in Rm}); V = {x: 0.0 for x in states}
        def q(x, i, V=V, Rm=Rm, k=k):
            n = NX[k][(x, i)]; tot = sum(n.values()); return Rm[(x, i)] + sum(c * V.get(y, 0) for y, c in n.items()) / tot
        for _ in range(150):
            V2 = {x: max([q(x, i) for i in range(9) if (x, i) in Rm] or [0]) for x in states}
            r0 = V2[states[0]]; V.clear(); V.update({x: v - r0 for x, v in V2.items()})
        pols.append((q, Rm))
    def choose(s, t):
        out = []
        for k in range(NA):
            q, Rm = pols[k]; x = state_of(s, k, law); qs = [(q(x, i), i) for i in range(9) if (x, i) in Rm]
            out.append(ACTS[max(qs)[1]] if qs else ACTS[rng.integers(9)])
        return out
    return choose

def sine(seed):
    rng = np.random.default_rng(seed); best = (-1e9, None)
    for i in range(BUDGET // 1000):
        A, w, phi = rng.uniform(0.2, 1.0), rng.uniform(0.05, 0.6), rng.uniform(-np.pi, np.pi)
        f = lambda s, t, A=A, w=w, phi=phi: [np.array([A * np.sin(w * t + (2 * k) * phi), A * np.sin(w * t + (2 * k + 1) * phi)]) for k in range(NA)]
        R = run_ep(f, seed * 100 + i, held=False)
        if R > best[0]: best = (R, f)
    return best[1]

def run(seed):
    import time; time.sleep(1.5 * (seed % 8)); env()
    ev = lambda p, held=True: np.mean([run_ep(p, 10_000 + seed * 10 + j, held) for j in range(2)])
    rnd = np.random.default_rng(seed + 5)
    return (ev(learn(seed, "own")), ev(learn(seed, "nbr")), ev(sine(seed), held=False),
            ev(lambda s, t: [rnd.uniform(-1, 1, 2) for _ in range(NA)], held=False))

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    with Pool(8) as p: out = np.array(p.map(run, range(n)))
    m = out.mean(0)
    print(f"ManySegmentSwimmer 4x2, {BUDGET} steps, K={K}: own {m[0]:.1f}  nbr {m[1]:.1f}  tuned central sine {m[2]:.1f}  random {m[3]:.1f}")
    print("per seed own", out[:, 0].round(1).tolist(), " nbr", out[:, 1].round(1).tolist(), " sine", out[:, 2].round(1).tolist())
    print("nbr > own on", int((out[:, 1] > out[:, 0]).sum()), "/", n)
