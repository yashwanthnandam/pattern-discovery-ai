"""Use the learned laws to DECIDE: in BabyAI-UnlockLocalDist levels whose locked door has a colour never seen in
training (yellow/grey), pick which of the visible keys to fetch. Each learner is queried: 'carrying key colour k,
facing the locked door of colour d, I toggle: does the door open?'. Choose a key predicted to open it (random among
ties / none). Success = the chosen key matches the door. Navigation is not tested (same for all learners)."""
import sys
from multiprocessing import Pool
import numpy as np
import torch
import gymnasium as gym
import minigrid  # noqa
from minigrid.core.constants import COLOR_TO_IDX
import collect as M
import generalize as G

F = M.FEATS


def query_rows(d, keys):
    rows = []
    for k in keys:
        x = [0] * len(F)
        x[F.index("front_type")], x[F.index("front_colour")], x[F.index("front_state")] = 4, d, 2
        for c in ("front2", "left", "right"):
            x[F.index(c + "_type")] = 2                         # walls around the door
            x[F.index(c + "_colour")] = 5
        x[F.index("carry_type")], x[F.index("carry_colour")], x[F.index("action")] = 5, k, 5
        rows.append(x)
    return np.array(rows)


def episodes(n, seed):
    env = gym.make("BabyAI-UnlockLocalDist-v0"); rng = np.random.default_rng(seed); out = []
    while len(out) < n:
        env.reset(seed=int(rng.integers(1 << 30)))
        g = env.unwrapped.grid
        objs = [o for o in g.grid if o is not None]
        door = [o for o in objs if o.type == "door" and o.is_locked]
        keys = sorted({COLOR_TO_IDX[o.color] for o in objs if o.type == "key"})
        if door and COLOR_TO_IDX[door[0].color] in G.TEST_COLOURS and len(keys) >= 2:
            out.append((COLOR_TO_IDX[door[0].color], keys))
    return out


def run(seed):
    X, Y = M.collect("BabyAI-UnlockLocalDist-v0", int(__import__("os").environ.get("NSTEPS", 20000)), seed)
    tr = ~G.uses_test_colour(X); Xtr, ytr = X[tr], Y[tr][:, 2]
    models = {}
    r1 = G.fit_rules(Xtr, ytr, G.SELF_OF[2], True); models["rules+relations"] = lambda Q: G.apply_rules(r1, Q, G.SELF_OF[2])
    r2 = G.fit_rules(Xtr, ytr, G.SELF_OF[2], False); models["rules"] = lambda Q: G.apply_rules(r2, Q, G.SELF_OF[2])
    t = G.fit_tree(Xtr, ytr); models["tree"] = lambda Q: np.array([G.apply_tree(t, q) for q in Q])
    net = G.fit_mlp(Xtr, Y[tr], seed)
    def mlp(Q):
        with torch.no_grad():
            return net(torch.tensor(G.onehot(Q), dtype=torch.float32)).view(len(Q), -1, 16).argmax(2).numpy()[:, 2]
    models["mlp"] = mlp
    rng = np.random.default_rng(seed); eps = episodes(200, 50_000 + seed); res = {}
    for name, f in list(models.items()) + [("random key", None)]:
        ok = 0
        for d, keys in eps:
            if f is None:
                pick = rng.choice(keys)
            else:
                opens = [k for k, s in zip(keys, f(query_rows(d, keys))) if s == 0]
                pick = rng.choice(opens if opens else keys)
            ok += int(pick == d)
        res[name] = ok / len(eps)
    res["avg keys"] = float(np.mean([len(k) for _, k in eps]))
    return res


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")]
    with Pool(len(seeds)) as p:
        rows = p.map(run, seeds)
    print(f"levels with an unseen-colour locked door; avg keys visible {np.mean([r['avg keys'] for r in rows]):.1f}")
    for k in ("rules+relations", "rules", "tree", "mlp", "random key"):
        print(f"{k:>16}: picks the right key {np.mean([r[k] for r in rows]):.3f}   per seed {[round(r[k],2) for r in rows]}")
