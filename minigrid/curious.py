"""Curiosity as experiment design on BabyAI: query-by-committee.
The agent keeps a committee of competing law-sets (rule lists with relations fitted on two bootstrap halves, plus rule lists
without relations), refitted every REFIT steps on its seen-colour experience. At each step it prefers the action whose
outcome the committee disagrees about (prob 0.8 when any disagreement exists); otherwise the same biased-random policy as
passive collection. Same step budget. Evaluation: the key-choice test of choose_key.py with the rules+relations learner."""
import sys, time
from multiprocessing import Pool
import numpy as np
import gymnasium as gym
import minigrid  # noqa
import collect as M
import generalize as G
import choose_key as C

REFIT = 4000


def committee(X, Y, rng):
    keep = ~G.uses_test_colour(X); X, Y = X[keep], Y[keep]
    members = []
    for rel, boot in ((True, True), (True, True), (False, False)):
        idx = rng.choice(len(X), len(X)) if boot else np.arange(len(X))
        members.append([G.fit_rules(X[idx], Y[idx, j], G.SELF_OF[j], rel) for j in range(Y.shape[1])])
    return members


def predict(member, Q):
    return np.stack([G.apply_rules(member[j], Q, G.SELF_OF[j]) for j in range(len(member))], 1)


def collect_curious(n, seed):
    env = gym.make("BabyAI-UnlockLocalDist-v0"); rng = np.random.default_rng(seed)
    obs, _ = env.reset(seed=seed); X, Y, com, n_cur = [], [], None, 0
    for t in range(n):
        if t and t % REFIT == 0:
            com = committee(np.array(X), np.array(Y), rng)
        img = obs["image"]; fx = img[3, 5]; a = None
        if com is not None:
            Q = np.array([M.feat(img, env, b) for b in range(6)])
            if not G.uses_test_colour(Q).any():
                P = [predict(m, Q) for m in com]
                dis = np.array([len({tuple(p[b]) for p in P}) for b in range(6)])
                if dis.max() > 1 and rng.random() < 0.8:
                    a = int(rng.choice(np.flatnonzero(dis == dis.max()))); n_cur += 1
        if a is None:
            if fx[0] == 4 and env.unwrapped.carrying is not None and rng.random() < 0.9:
                a = 5
            elif fx[0] in (5, 4, 7) and rng.random() < 0.5:
                a = int(rng.choice([3, 5]))
            else:
                a = int(rng.choice([0, 1, 2, 2, 2, 4]))
        x = M.feat(img, env, a)
        obs, _, term, trunc, _ = env.step(a)
        Y.append([int(v) for v in obs["image"][3, 5]] + list(M.carried(env))); X.append(x)
        if term or trunc:
            obs, _ = env.reset(seed=int(rng.integers(1 << 30)))
    return np.array(X), np.array(Y), n_cur


def score(X, Y, seed):
    tr = ~G.uses_test_colour(X)
    r = G.fit_rules(X[tr], Y[tr][:, 2], G.SELF_OF[2], True)
    rng = np.random.default_rng(seed); ok = 0; eps = C.episodes(200, 50_000 + seed)
    for d, keys in eps:
        opens = [k for k, s in zip(keys, G.apply_rules(r, C.query_rows(d, keys), G.SELF_OF[2])) if s == 0]
        ok += int(rng.choice(opens if opens else keys) == d)
    return ok / len(eps)


def run(args):
    seed, n = args; t = time.time()
    Xp, Yp = M.collect("BabyAI-UnlockLocalDist-v0", n, seed)
    Xc, Yc, ncur = collect_curious(n, seed)
    i = M.FEATS.index
    unl = lambda X: int(((X[:, i("action")] == 5) & (X[:, i("front_type")] == 4) & (X[:, i("carry_type")] == 5) & ~G.uses_test_colour(X)).sum())
    return dict(seed=seed, passive=score(Xp, Yp, seed), curious=score(Xc, Yc, seed), n_cur=ncur,
                unlock_tries_passive=unl(Xp), unlock_tries_curious=unl(Xc), secs=time.time() - t)


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]; n = int(sys.argv[2])
    with Pool(len(seeds)) as p:
        rows = p.map(run, [(s, n) for s in seeds])
    for r in rows:
        print(r)
    print(f"budget {n}: right-key rate passive {np.mean([r['passive'] for r in rows]):.3f}  curious {np.mean([r['curious'] for r in rows]):.3f}")
