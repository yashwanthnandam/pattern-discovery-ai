"""Director #8 step 1: varied-side spoon lift gate. Each layout shifts the spoon sideways (+/-7 cm) and turns it (+/-20 deg), so each
worm's spoon end lies left or right of its sticky foot. Worms reach with yaw joints (j1, j3) before gripping and rearing (j0, j2).
Execution order for any target posture: yaw joints, then grips, then a 2-step pitch ramp. Evaluation layouts come from their own rng.
Gate: scripted side-aware plan (each worm picks its j1 by probing) >= 7/8; best fixed plan (random posture search, 400 tries) <= 6/16;
A alone 0."""
import os, numpy as np
from multiprocessing import Pool
import lift_learn as LL, mj_spoon as S, mj_bridge as B, law_lift as LW
X = LL.X; POST = LW.POST; DY = float(os.environ.get("DY", 0.07))
def layout(rng): return rng.uniform(-DY, DY), rng.uniform(-20, 20), rng.uniform(0.04, 0.06)
def env(L):
    dy, yaw, m = L; w = S.make([(5, X - 0.58, 0.0, B.H + 0.035), (5, X + 0.64, 0.0, B.H + 0.035, 180)], spm=m, x=X, y=dy, yaw=yaw, sticky=True)
    for _ in range(3): w._run()
    w.z0 = LL.ends(w)[:2]; return w
def foot(w, k): return w.d.xpos[w.m.body(f"w{k}f4").id]
def endpt(w, k):
    i = w.m.body("spoon").id; R = w.d.xmat[i].reshape(3, 3); return w.d.xpos[i] + R @ np.array([-0.13 if k == 0 else 0.19, 0, 0])
def offset(w, k): return float((endpt(w, k) - foot(w, k))[1])
def execute(L, tg, active):
    w = env(L)
    for k in active: w.angles[k][1], w.angles[k][3] = tg[k][1], tg[k][3]
    w._run(); w._run()
    for k in active: w.stick[k][:] = tg[k][4:]
    w._run()
    for step in range(2):
        for k in active:
            for j in (0, 2): w.angles[k][j] = int(np.clip(tg[k][j], -step - 1, step + 1))
        w._run(); w._run()
    return LL.score(w)
def scripted(a):
    L, active = a; tg = {0: (0,) * 6, 1: (0,) * 6}
    for k in active:
        best = None
        for j1 in range(-2, 3):
            w = env(L); w.angles[k][1] = j1; w._run(); w._run(); d = abs(offset(w, k))
            if best is None or d < best[0]: best = (d, j1)
        tg[k] = (0, best[1], -2, 0, 0, 1)
    sc = execute(L, tg, active); return LL.ok(sc), round(sc[1], 1), round(sc[2], 1), round(sc[3], 1)
def fixed(seed):
    rng = np.random.default_rng(seed); best, bs = None, -1e9
    for e in range(int(os.environ.get("NT", 400))):
        c = {0: POST[int(rng.integers(len(POST)))], 1: POST[int(rng.integers(len(POST)))]}; v = execute(layout(rng), c, [0, 1])[0]
        if v > bs: best, bs = c, v
    ev = np.random.default_rng(10_000 + seed); return sum(LL.ok(execute(layout(ev), best, [0, 1])) for _ in range(16))
if __name__ == "__main__":
    ev = np.random.default_rng(999); Ls = [layout(ev) for _ in range(8)]
    with Pool(8) as p:
        two = p.map(scripted, [(L, [0, 1]) for L in Ls]); one = p.map(scripted, [(L, [0]) for L in Ls])
        print("layouts (dy, yaw):", [(round(L[0], 3), round(L[1])) for L in Ls])
        print(f"scripted side-aware, two worms: {sum(r[0] for r in two)}/8  {[r[1:] for r in two]}", flush=True)
        print(f"scripted side-aware, A alone:   {sum(r[0] for r in one)}/8", flush=True)
        fx = p.map(fixed, range(int(os.environ.get("NS", 4))))
        print(f"best fixed plan (random posture search): {fx} out of 16 each", flush=True)
