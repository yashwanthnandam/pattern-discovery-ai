"""Self / other agent / responsive agent / object, in MuJoCo with camera noise (0.05 segment per frame, 10 frames averaged).
Two worms + a heavy block (dry friction), 11 shuffled unlabelled markers. Worm A babbles; B babbles independently or repeats
A's previous command (responsive). Same classifier as others.py (contingency at lag 0 / lag 1, shuffled-null threshold)."""
import numpy as np
from multiprocessing import Pool
import coop as C, others as O
from mjworm import MjWorm

def scene(args):
    seed, responsive = args
    rng = np.random.default_rng(seed)
    A, B = MjWorm(seed=seed), MjWorm(seed=seed + 1000)
    acts, prev = [], [None]
    def polA(o):
        a = (int(rng.integers(3)), int(rng.choice([-1, 1]))); acts.append(a[0] * 2 + (a[1] > 0)); pa = prev[0]; prev[0] = a
        polA.last_prev = pa; return a
    def polB(o):
        if responsive and polA.last_prev is not None:
            return polA.last_prev
        return int(rng.integers(3)), int(rng.choice([-1, 1]))
    polA.last_prev = None
    sc = C.Scene([(A, polA, 0), (B, polB, 0)], [-0.3, 0.3], 10.0, [1, 1])
    perm = rng.permutation(11)
    def frame():
        p = np.concatenate([sc.pts(0), sc.pts(1), sc.d.xpos[sc.blk][None, :2]])
        p = p + rng.normal(0, 0.005, (10,) + p.shape).mean(0)
        out = np.zeros_like(p); out[perm] = p / C.L; return out
    obs = [frame()]
    for _ in range(400):
        sc.step(); obs.append(frame())
    truth = np.empty(11, object); truth[perm[:5]] = "me"; truth[perm[5:10]] = "other"; truth[perm[10]] = "object"
    lab, links = O.classify(np.array(obs), np.array(acts))
    want = np.array([("responsive other" if responsive else "independent other") if t == "other" else t for t in truth], dtype=object)
    return responsive, float(np.mean(lab == want)), bool((lab == want).all()), links == 4, [str(x) for x in lab[np.argsort(perm)]]

if __name__ == "__main__":
    with Pool(8) as p:
        out = p.map(scene, [(s, r) for r in (False, True) for s in range(10)])
    for r in (False, True):
        rows = [o for o in out if o[0] == r]
        print(f"MuJoCo, other worm {'RESPONSIVE' if r else 'INDEPENDENT'}: markers right {np.mean([o[1] for o in rows]):.3f}; "
              f"scenes fully right {sum(o[2] for o in rows)}/10; other's body as 4-link chain {sum(o[3] for o in rows)}/10")
        print("   example labels (A x5, B x5, block):", rows[0][4])
