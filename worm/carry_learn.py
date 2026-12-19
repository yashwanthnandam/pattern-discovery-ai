"""Goal 3 learner: two worms carry the spoon to a mark at +x (lift as in carry_spoon, then each worm picks one crawl wave from a
library of NW_ waves). Shared reward only: r = dx (cm, toward +x) if the spoon stays level (both ends >= 2 cm up, tilt < 10 deg) else
min(dx, 0) - 5. Layouts vary: spoon x shift +/-1 cm, mass 0.04-0.06. Success = dx >= 6 cm and level. E tries per arm, 4 eval layouts.
Arms: laws (additive per-worm wave law r ~ a[wave_A] + b[wave_B], ridge; exhaustive argmax; 20 test drives of top 5),
fixed2 (E-50 random pairs, then 50 test drives of top 10 by r), solo (only worm A crawls, B holds; laws over A's waves)."""
import os, numpy as np
os.environ["FLUSH"] = "0"; os.environ.setdefault("ADH", "10"); os.environ.setdefault("KP", "1.5")
from multiprocessing import Pool
import mj_spoon as S, mj_bridge as B, carry_spoon as CS
NWV = int(os.environ.get("NWV", 24)); E = int(os.environ.get("E", 200)); ROUNDS = CS.ROUNDS
LIB = [CS.wave(np.random.default_rng(1000 + i)) for i in range(NWV)]   # fixed wave library, same for both worms
HOLD = dict(js=[], A=0, P=2, ph=0.0)
def episode(L, ia, ib):
    sh, m = L; X = CS.X + sh
    worms = [(5, X - 0.13 - 0.45, 0.0, B.H + 0.035), (5, X + 0.19 + 0.45, 0.0, B.H + 0.035, 180)]
    w = S.make(worms, spm=m, x=X, y=0.0, yaw=0.0, sticky=True)
    for _ in range(3): w._run()
    z0a, z0b, _, c0 = CS.ends(w); w.stick[0][1] = 1; w.stick[1][1] = 1
    for _ in range(3): w._run()
    for step in range(2):
        w.act(0, 2, -1); w.act(1, 2, -1)
        for _ in range(2): w._run()
    _, _, _, c1 = CS.ends(w); wa = LIB[ia] if ia is not None else HOLD; wb = LIB[ib] if ib is not None else HOLD
    for t in range(ROUNDS):
        for k, wv in ((0, wa), (1, wb)):
            for j in wv["js"]: w.angles[k][j] = CS.tgt(wv, j, t)
        w._run()
    za, zb, tl, c2 = CS.ends(w); dx = (c2 - c1)[0] * 100; lev = bool(za - z0a >= 0.02 and zb - z0b >= 0.02 and abs(tl) < 10)
    return (dx if lev else min(dx, 0) - 5), bool(lev and dx >= 6)
def draw(rng): return (rng.uniform(-0.01, 0.01), rng.uniform(0.04, 0.06))
def run(a):
    seed, cond = a; rng = np.random.default_rng(seed); ev = np.random.default_rng(10_000 + seed)
    if cond == "fixed2":
        tried = [((ia, ib), episode(draw(rng), ia, ib)[0]) for ia, ib in rng.integers(NWV, size=(E - 50, 2))]
        cands = [c for c, _ in sorted(tried, key=lambda x: -x[1])[:10]]
        means = [np.mean([episode(draw(rng), *c)[0] for _ in range(5)]) for c in cands]; best = cands[int(np.argmax(means))]
    else:
        solo = cond == "solo"; R = []
        for e in range(E - 20):
            ia = int(rng.integers(NWV)); ib = None if solo else int(rng.integers(NWV)); R.append((ia, ib, episode(draw(rng), ia, ib)[0]))
        X = np.array([np.concatenate([[1], np.eye(NWV)[r[0]], np.zeros(NWV) if solo else np.eye(NWV)[r[1]]]) for r in R]); y = np.array([r[2] for r in R])
        Wt = np.linalg.solve(X.T @ X + np.eye(X.shape[1]), X.T @ y)
        if solo: V = Wt[1:NWV + 1][:, None] + np.zeros((1, 1)); combos = [(i, None) for i in np.argsort(-V[:, 0])[:5]]
        else:
            V = Wt[1:NWV + 1][:, None] + Wt[NWV + 1:][None, :]; order = np.argsort(-V.ravel())[:5]; combos = [tuple(int(v) for v in np.unravel_index(o, V.shape)) for o in order]
        means = [np.mean([episode(draw(rng), *c)[0] for _ in range(4)]) for c in combos]; best = combos[int(np.argmax(means))]
    res = [episode(draw(ev), *best)[1] for _ in range(4)]; return cond, seed, sum(res), best
if __name__ == "__main__":
    conds = os.environ.get("CONDS", "laws,fixed2,solo").split(","); S0 = int(os.environ.get("SEED0", 0)); NS = int(os.environ.get("NS", 8))
    with Pool(8) as p: out = p.map(run, [(s, c) for c in conds for s in range(S0, S0 + NS)])
    for c in conds:
        r = [o for o in out if o[0] == c]
        print(f"CARRY NWV={NWV} E={E} {c:7s}: carried level >=6 cm {sum(o[2] for o in r)}/{4*len(r)}; seeds >=3/4: {sum(o[2] >= 3 for o in r)}/{len(r)}; picks {[o[3] for o in r]}", flush=True)
