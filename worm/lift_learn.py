"""Goal 2, learned: two worms (A on the handle, B on the bowl, placement disclosed) each run an independent tabular Q-learner
over their OWN posture (4 joint angles + 2 grips): 10 actions (any joint +/-, toggle either grip). Shared reward only: the change
in score = min(handle, bowl) lift in cm - 0.3*|tilt deg|. Nobody is told which joint or grip matters. Layouts vary per episode
(spoon mass 40-60 g, spoon shifted +/-1 cm). Conditions: pair learners; A learning alone (B idle); random search over action
sequences with the same episode budget. OPT>0: optimistic start values (curiosity about untried moves), eps 0.1. Success = both ends >= 2 cm and |tilt| < 10 deg on 4 fresh layouts. ADH=10 (disclosed)."""
import os, sys, numpy as np
from multiprocessing import Pool
os.environ["FLUSH"] = "0"; os.environ.setdefault("ADH", "10"); os.environ.setdefault("KP", "1.5")
import mj_spoon as S, mj_bridge as B
T = int(os.environ.get("T", 6)); OPT = float(os.environ.get("OPT", 0)); E = int(os.environ.get("E", 200)); X = -1.2
def env(rng):
    dx = rng.uniform(-0.01, 0.01); m = rng.uniform(0.04, 0.06)
    w = S.make([(5, X - 0.58, 0.0, B.H + 0.035), (5, X + 0.64, 0.0, B.H + 0.035, 180)], spm=m, x=X + dx, yaw=0.0, sticky=True)
    for _ in range(3): w._run()
    w.z0 = ends(w)[:2]; return w
def ends(w):
    i = w.m.body("spoon").id; R = w.d.xmat[i].reshape(3, 3); c = w.d.xpos[i]
    a = c + R @ np.array([-0.15, 0, 0]); b = c + R @ np.array([0.19, 0, 0]); return a[2], b[2], np.degrees(np.arctan2(b[2] - a[2], np.hypot(*(b - a)[:2])))
def score(w):
    za, zb, t = ends(w); la, lb = (za - w.z0[0]) * 100, (zb - w.z0[1]) * 100; return min(la, lb) - 0.3 * abs(t), la, lb, t
def apply(w, k, a):
    if a < 8: j, s = a // 2, (1 if a % 2 else -1); w.angles[k][j] = int(np.clip(w.angles[k][j] + s, -2, 2))
    else: w.stick[k][a - 8] ^= 1
def st(w, k): return tuple(w.angles[k]) + tuple(w.stick[k])
def episode(rng, Q, active, eps, seq=None):
    w = env(rng); prev = score(w)[0]; traj = []
    for t in range(T):
        acts = {}
        for k in active:
            s = st(w, k)
            if seq is not None: a = seq[t][k]
            else: q = Q[k].get(s, np.full(10, OPT)); a = int(rng.integers(10)) if rng.random() < eps else int(np.argmax(q + 1e-6 * rng.random(10)))
            acts[k] = (s, a); apply(w, k, a)
        w._run(); w._run(); sc = score(w); r = sc[0] - prev; prev = sc[0]
        traj.append((acts, r, {k: st(w, k) for k in active}))
    return traj, score(w)
def ok(sc): return sc[1] >= 2 and sc[2] >= 2 and abs(sc[3]) < 10
def run(a):
    seed, cond = a; rng = np.random.default_rng(seed); active = [0] if cond == "A_alone" else [0, 1]
    if cond == "random":
        best, bs = None, -1e9
        for e in range(E):
            seq = [{k: int(rng.integers(10)) for k in active} for _ in range(T)]; _, sc = episode(rng, None, active, 0, seq)
            if sc[0] > bs: best, bs = seq, sc[0]
        res = [episode(rng, None, active, 0, best)[1] for _ in range(4)]
    else:
        Q = {k: {} for k in active}
        for e in range(E):
            eps = max(0.05, 1 - e / (0.7 * E)) if OPT == 0 else 0.1; traj, _ = episode(rng, Q, active, eps)
            for acts, r, nxt in reversed(traj):
                for k, (s, a) in acts.items():
                    q = Q[k].setdefault(s, np.full(10, OPT)); nq = Q[k].get(nxt[k], np.full(10, OPT))
                    q[a] += 0.5 * (r + 0.9 * nq.max() - q[a])
        res = [episode(rng, Q, active, 0)[1] for _ in range(4)]
    return cond, sum(ok(s) for s in res), round(float(np.mean([s[1] for s in res])), 1), round(float(np.mean([s[2] for s in res])), 1), round(float(np.mean([abs(s[3]) for s in res])), 1)
if __name__ == "__main__":
    conds = os.environ.get("CONDS", "pair,A_alone,random").split(","); NS = int(os.environ.get("NS", 8))
    with Pool(8) as p: out = p.map(run, [(s, c) for c in conds for s in range(int(os.environ.get("SEED0", 0)), int(os.environ.get("SEED0", 0)) + NS)])
    for c in conds:
        r = [o for o in out if o[0] == c]
        print(f"{c:8s}: level lifts {sum(o[1] for o in r)}/{4*len(r)}; seeds with >=3/4: {sum(o[1] >= 3 for o in r)}/{len(r)}; mean handle {np.mean([o[2] for o in r]):.1f} cm, bowl {np.mean([o[3] for o in r]):.1f} cm, |tilt| {np.mean([o[4] for o in r]):.1f}", flush=True)
