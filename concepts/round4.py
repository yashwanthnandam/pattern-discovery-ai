"""Round 4: compression-triggered invention. Compare learners on the same random-play data (8 seeds) + control world."""
import sys
from multiprocessing import Pool
import numpy as np
import concept as C
import why_wrong as W

TEST, DECISIVE, DOOR = W.decisive_test()
KEY_EV, DOOR_EV = W.KEY_EV, W.DOOR_EV


def fit(kind, data, compress):
    C.COMPRESS_TRIGGER = compress
    return C.Learner(kind).fit(data)


def job(seed):
    data = W.random_data(seed)
    out = []
    for name, kind, comp in (("visible", "observable", False), ("old inventor", "inventor", False), ("new inventor", "inventor", True)):
        lr = fit(kind, data, comp)
        ok = lr.evaluate(TEST)
        c = lr.concept
        exact = bool(c and c["inc"] == KEY_EV and c["dec"] == DOOR_EV)
        out.append(dict(seed=seed, learner=name, concept=lr.concept_text(), exact=exact,
                        door=float(ok[DOOR].mean()), decisive=float(ok[DECISIVE].mean())))
    return out


def control(seed):
    """World with no keys or doors: a concept here would be spurious."""
    from curious_concepts import sparse_world
    rng, wr = np.random.default_rng(seed), np.random.default_rng(seed + 10_000)
    probs = (0.84, 0.08, 0.04, 0.02, 0.02, 0.0, 0.0)
    data, g, hk, t, ep = [], C.random_world(wr, size=11, probs=probs), 0, 0, 0
    for _ in range(2000):
        if t == 100:
            g, hk, t, ep = C.random_world(wr, size=11, probs=probs), 0, 0, ep + 1
        a = int(rng.integers(4))
        g2, hk2 = C.step(g, hk, a)
        data.append(dict(g=g, a=a, g2=g2, ep=ep, t=t, has_key=hk))
        g, hk, t = g2, hk2, t + 1
    return dict(seed=seed, concept=fit("inventor", data, True).concept_text())


if __name__ == "__main__":
    print("decisive test steps:", int(DECISIVE.sum()), " door steps:", int(DOOR.sum()))
    with Pool(8) as p:
        rows = [r for rs in p.map(job, range(8)) for r in rs]
        ctrl = p.map(control, range(3))
    for name in ("visible", "old inventor", "new inventor"):
        rs = [r for r in rows if r["learner"] == name]
        print(f"{name:>13}: exact {sum(r['exact'] for r in rs)}/8  door {np.mean([r['door'] for r in rs]):.3f}  "
              f"decisive (door after key used up) {np.mean([r['decisive'] for r in rs]):.3f}")
    print("per seed (old -> new):")
    for s in range(8):
        o, n = [r for r in rows if r["seed"] == s and r["learner"] != "visible"]
        print(f"  seed {s}: {o['concept'][:60]}  ->  {n['concept'][:60]}  | decisive {o['decisive']:.2f} -> {n['decisive']:.2f}")
    print("control world (no keys/doors), new inventor:", [c["concept"] for c in ctrl])
