"""Round 3 diagnostic: when the learner picks the wrong concept, is it the data, the search, or the bit-counting?"""
import math
import sys
from multiprocessing import Pool
import numpy as np
import concept as C
from curious_concepts import sparse_world

KEY_EV, DOOR_EV = C.KEY * C.T + C.AGENT, C.DOOR * C.T + C.AGENT


def random_data(seed, n=2000):
    rng, wr = np.random.default_rng(seed), np.random.default_rng(seed + 10_000)
    data, g, hk, t, ep = [], sparse_world(wr), 0, 0, 0
    for _ in range(n):
        if t == 100:
            g, hk, t, ep = sparse_world(wr), 0, 0, ep + 1
        a = int(rng.integers(4))
        g2, hk2 = C.step(g, hk, a)
        data.append(dict(g=g, a=a, g2=g2, ep=ep, t=t, has_key=hk))
        g, hk, t = g2, hk2, t + 1
    return data


def concept_bits(X, Y, event, first, inc, dec, m, n_seen):
    D = X.shape[1]
    h = C.run_hidden(event, first, inc, dec, m)
    Xh = np.concatenate([X, C.hidden_cols(h)], 1)
    laws = C.fit_laws(X, Y)
    new = {}
    for j in laws:
        cand = C.occam(Xh, Y[:, j])
        new[j] = cand if C.dl_bits([cand], len(X), D + C.hw()) < C.dl_bits([laws[j]], len(X), D) else laws[j]
    cost = 2 * math.log2(n_seen + 1) + (math.log2(m) if m is not None else 0.0)
    return C.dl_bits(new.values(), len(X), D + C.hw()) + cost, h, sum(l[1] for l in new.values())


def job(seed):
    data = random_data(seed)
    lr = C.Learner("inventor").fit(data)
    X, Y, event, first = C.featurize(data)
    laws = C.fit_laws(X, Y)
    n_seen = len(set(event.tolist()))
    none_bits = C.dl_bits(laws.values(), len(X), X.shape[1])
    out = dict(seed=seed, chosen=lr.concept_text(), none_bits=none_bits,
               none_errs=sum(l[1] for l in laws.values()))
    true_bits, h_true, true_errs = concept_bits(X, Y, event, first, KEY_EV, DOOR_EV, 2, n_seen)
    out.update(true_bits=true_bits, true_errs=true_errs)
    c = lr.concept
    if c:
        ch_bits, h_ch, ch_errs = concept_bits(X, Y, event, first, c["inc"], c["dec"], c["m"], n_seen)
        door = X[:, C.AHEAD1] == C.DOOR
        out.update(chosen_bits=ch_bits, chosen_errs=ch_errs,
                   discriminating=int((door & ((h_ch > 0) != (h_true > 0))).sum()))
    else:
        out.update(chosen_bits=none_bits, chosen_errs=out["none_errs"], discriminating=None)
    true_has_key = np.array([d["has_key"] for d in data])
    out["h_true_matches_world"] = float((h_true == true_has_key).mean())
    out["key_pickups"] = int((event == KEY_EV).sum())
    out["doors_opened"] = int((event == DOOR_EV).sum())
    # episodes where a key was used and then a later door was faced (the only data that shows "used up")
    used_then_door = 0
    for e in np.unique([d["ep"] for d in data]):
        idx = [i for i, d in enumerate(data) if d["ep"] == e]
        opened = [i for i in idx if event[i] == DOOR_EV]
        if opened and any(X[i, C.AHEAD1] == C.DOOR for i in idx if i > opened[0]):
            used_then_door += 1
    out["used_then_door_episodes"] = used_then_door
    return out


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[1].split(",")] if len(sys.argv) > 1 else [0, 1, 2, 4, 7]
    with Pool(len(seeds)) as p:
        rows = p.map(job, seeds)
    for r in rows:
        print(f"seed {r['seed']}: chosen = {r['chosen']}")
        print(f"   bits: none {r['none_bits']:.1f} ({r['none_errs']} exceptions) | chosen {r['chosen_bits']:.1f} "
              f"({r['chosen_errs']}) | TRUE {r['true_bits']:.1f} ({r['true_errs']})")
        print(f"   discriminating door steps (chosen vs true h differ): {r['discriminating']} | key pickups {r['key_pickups']}, "
              f"doors opened {r['doors_opened']}, episodes with 'door after a key was used up': {r['used_then_door_episodes']}")



def decisive_test(n=20000):
    """Dense held-out episodes plus a mask of 'decisive' steps: facing a door after a key was used up this episode."""
    data = C.collect(np.random.default_rng(4242), n, episode=80)
    X, Y, event, first = C.featurize(data)
    used = np.zeros(len(data), bool)
    for i in range(1, len(data)):
        used[i] = (not first[i]) and (used[i - 1] or event[i - 1] == DOOR_EV)
    door = X[:, C.AHEAD1] == C.DOOR
    return data, used & door, door
