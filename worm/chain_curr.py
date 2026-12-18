"""Curriculum for a 3-worm chain (toy physics), the user's suggestion: (1) worms 0 and 1 learn as a pair while worm 2 is a
passive tail; (2) worm 2 joins and learns (curious babbling) while 0 and 1 run their learned policies. Versus all three learning
at once from scratch. Equal total babble budget (3 x per_worm). Law chosen per stage by 3 test drives among own / rhythm / p0."""
import os, sys
import numpy as np
from collections import Counter
import chain as C

LAWS = ("own", "pairlaw", "p0")

def pick(recs, N, seed, turns, movers, combine=None):
    best = None
    for law in LAWS:
        os.environ["MOVERS"] = str(movers); pol = C.fit_policy(recs, N, law)
        full = combine(pol) if combine else pol
        sc = np.mean([C.drive(full, N, seed, turns, 7 + r) for r in range(3)])
        if best is None or sc > best[0]: best = (sc, full, law)
    os.environ["MOVERS"] = "3"
    return best

def curriculum(seed, per_worm):
    N = 3
    os.environ["MOVERS"] = "2"; r1 = C.babble(N, seed, 2 * per_worm)
    _, p01, law1 = pick(r1, N, seed, 80, 2)
    os.environ["MOVERS"] = "3"
    rng = np.random.default_rng(seed + 1); w = C.chain(N, seed); r2 = []; tried = Counter()
    for t in range(3 * per_worm):                      # worm 2 gets per_worm own moves; 0,1 run policies
        k = t % 3; s = tuple(w.angles)
        if k < 2: a = p01(s, k)
        else:
            so = tuple(s[j] for j in C.own_joints(2)); c = [tried[(so, x)] for x in C.ACTS]
            bb = [x for x, v in zip(C.ACTS, c) if v == min(c)]; a = bb[rng.integers(len(bb))]; tried[(so, a)] += 1
        p0 = w.pts.copy(); w.act(C.own_joints(k)[a[0]], a[1])
        r2.append((k, np.array(s), C.ACTS.index(a), C.axis_disp(p0, w.pts)))
    _, full, law2 = pick(r2, N, seed, 120, 3, combine=lambda p2: (lambda s, k: p01(s, k) if k < 2 else p2(s, k)))
    if os.environ.get("REFRESH") == "1":                # stage 3: everyone refits on all experience, law re-chosen jointly
        allr = r1 + r2
        _, full, law2 = pick(allr, N, seed, 120, 3)
        law1 = "refreshed"
    return C.drive(full, N, seed, 300), law1, law2

def scratch(seed, per_worm):
    os.environ["MOVERS"] = "3"; r = C.babble(3, seed, 3 * per_worm)
    sc, pol, law = pick(r, 3, seed, 120, 3)
    return C.drive(pol, 3, seed, 300), law

if __name__ == "__main__":
    pw = int(sys.argv[1]) if len(sys.argv) > 1 else 5000
    cur, scr = [], []
    for seed in range(200, 208):
        c = curriculum(seed, pw); s = scratch(seed, pw); cur.append(c[0]); scr.append(s[0])
        print(f"seed {seed}: curriculum {c[0]:.2f} (laws {c[1]},{c[2]})   all-at-once {s[0]:.2f} ({s[1]})", flush=True)
    print(f"curriculum {np.mean(cur):.2f}  vs  all-at-once {np.mean(scr):.2f}   curriculum wins {sum(a > b for a, b in zip(cur, scr))}/8")
