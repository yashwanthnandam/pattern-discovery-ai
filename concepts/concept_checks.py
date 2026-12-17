"""Two checks on concept invention.

1. Fair modern baseline: a GRU (recurrent neural net with memory) sees the same sequence of
   egocentric windows and predicts the next values of the 3 active cells (it is given the
   locality prior for free: all other cells are copied). How much data does it need?
2. Transfer: learners trained in 7x7 worlds with 40-step episodes are tested in 15x15
   worlds with 300-step episodes and few keys (keys are carried for a long time).
"""
import json
import sys
import numpy as np
import torch
from concept import (collect, featurize, Learner, random_world, find_agent, DIRS, DOOR, KEY,
                     ACTIVE, T, W, step)

torch.set_num_threads(4)


def episodes(data):
    """Split featurized data into per-episode sequences."""
    X, Y, _, first = featurize(data)
    starts = list(np.flatnonzero(first)) + [len(X)]
    return [(X[a:b], Y[a:b]) for a, b in zip(starts[:-1], starts[1:]) if b > a]


class GRUModel(torch.nn.Module):
    def __init__(self, h=64):
        super().__init__()
        self.emb = torch.nn.Embedding(T, 4)
        self.rnn = torch.nn.GRU(W * W * 4 + 3 * T, h, batch_first=True)
        self.out = torch.nn.Linear(h + W * W * 4, len(ACTIVE) * T)

    def forward(self, X, Yprev):
        # X: (B, L, 25) current windows; Yprev: outcomes of the previous step (teacher forcing,
        # the agent always observes what happened) for the 3 active cells
        e = self.emb(X).flatten(2)
        prev = torch.nn.functional.one_hot(Yprev, T).flatten(2).float()
        hseq, _ = self.rnn(torch.cat([e, prev], -1))
        return self.out(torch.cat([hseq, e], -1)).view(*X.shape[:2], len(ACTIVE), T)


def to_batch(eps):
    L = max(len(x) for x, _ in eps)
    Xb = np.zeros((len(eps), L, W * W), np.int64)
    Yb = np.zeros((len(eps), L, len(ACTIVE)), np.int64)
    Pb = np.zeros((len(eps), L, len(ACTIVE)), np.int64)
    M = np.zeros((len(eps), L), bool)
    for i, (x, y) in enumerate(eps):
        n = len(x)
        Xb[i, :n], Yb[i, :n], M[i, :n] = x, y[:, ACTIVE], True
        Pb[i, 1:n] = y[:-1, ACTIVE]
    return [torch.tensor(a) for a in (Xb, Yb, Pb, M)]


def train_gru(train_eps, seed, steps=1500):
    torch.manual_seed(seed)
    m = GRUModel()
    opt = torch.optim.Adam(m.parameters(), lr=3e-3)
    Xb, Yb, Pb, M = to_batch(train_eps)
    g = torch.Generator().manual_seed(seed)
    for _ in range(steps):
        idx = torch.randint(len(Xb), (min(32, len(Xb)),), generator=g)
        logits = m(Xb[idx], Pb[idx])
        loss = (torch.nn.functional.cross_entropy(logits.permute(0, 3, 1, 2), Yb[idx], reduction="none")
                .sum(-1) * M[idx]).sum() / M[idx].sum()
        opt.zero_grad()
        loss.backward()
        opt.step()
    return m


@torch.no_grad()
def gru_correct(m, test_eps):
    Xb, Yb, Pb, M = to_batch(test_eps)
    pred = m(Xb, Pb).argmax(-1)
    ok = (pred == Yb).all(-1)
    return np.concatenate([ok[i, :len(x)].numpy() for i, (x, _) in enumerate(test_eps)])


def masks(data, long_steps):
    door = np.array([d["g"][tuple(np.add(find_agent(d["g"]), DIRS[d["a"]]))] == DOOR for d in data])
    carrying = np.array([d["has_key"] == 1 for d in data])
    delay, last = [], None
    for d in data:
        if d["t"] == 0:
            last = None
        delay.append(None if last is None else d["t"] - last)
        if d["g"][tuple(np.add(find_agent(d["g"]), DIRS[d["a"]]))] == KEY:
            last = d["t"]
    long_ = np.array([door[i] and carrying[i] and delay[i] is not None and delay[i] > long_steps
                      for i in range(len(data))])
    return door, long_


def big_world(rng):
    return random_world(rng, size=15, probs=(0.60, 0.12, 0.10, 0.04, 0.04, 0.02, 0.08))


def collect_big(rng, n, episode=300):
    import concept
    orig = concept.random_world
    concept.random_world = lambda r: big_world(r)
    try:
        return collect(rng, n, episode=episode)
    finally:
        concept.random_world = orig


def main():
    budgets = [int(x) for x in sys.argv[1].split(",")] if len(sys.argv) > 1 else [1000, 2000, 10000, 50000]
    seeds = range(int(sys.argv[2]) if len(sys.argv) > 2 else 3)
    tests = {"same-size worlds": (collect(np.random.default_rng(999), 6000, episode=80), 10),
             "15x15 worlds, 300-step episodes": (collect_big(np.random.default_rng(998), 9000), 50)}
    rows = []
    for N in budgets:
        for s in seeds:
            train = collect(np.random.default_rng(s), N)
            learners = {}
            if N <= 2000:
                learners["inventor"] = Learner("inventor").fit(train)
            gru = train_gru(episodes(train), s)
            for tname, (test, long_steps) in tests.items():
                door, long_ = masks(test, long_steps)
                res = {"GRU": gru_correct(gru, episodes(test))}
                for k, lr in learners.items():
                    res[k] = lr.evaluate(test)
                for k, ok in res.items():
                    row = dict(N=N, seed=s, learner=k, test=tname, all=float(ok.mean()),
                               door=float(ok[door].mean()), door_long=float(ok[long_].mean()),
                               n_long=int(long_.sum()))
                    rows.append(row)
                    print(json.dumps(row), flush=True)
    json.dump(rows, open("concept_checks.json", "w"), indent=1)
    for tname, (_, long_steps) in tests.items():
        print(f"\n{tname}  (long = key picked up more than {long_steps} steps before the door)")
        print(f"{'N':>7} {'learner':>9} {'all':>7} {'door':>7} {'door long':>10}")
        for N in budgets:
            for k in ("inventor", "GRU"):
                rs = [r for r in rows if r["N"] == N and r["learner"] == k and r["test"] == tname]
                if rs:
                    print(f"{N:>7} {k:>9} {np.mean([r['all'] for r in rs]):>7.3f} "
                          f"{np.mean([r['door'] for r in rs]):>7.3f} {np.mean([r['door_long'] for r in rs]):>10.3f}")


if __name__ == "__main__":
    main()
