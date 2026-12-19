"""Director #10 step 2-3: CRAWL to the spoon, then reach, grip and lift. Each worm starts backed off by dA, dB along its own axis.
Practice: gaps 5-10 cm, any side combination except (A right, B left). Test (held out): gaps 10-12 cm AND (A right, B left).
A try: crawl c_k rounds (shared crawl skill = pre-screened wave, disclosed), straighten, then yaw / grip / rear as in side_lift.
Arms (E tries each, same format):
  laws: per-worm SPEED law (progress = b*c, fitted), learned distance setpoint and offset setpoint (shared-score laws over bins),
        per-worm reach law, joint lift laws with exhaustive joint choice (shared reward only).
  fixed: random search over (cA, cB, posture A, posture B), best single try.  A_alone: laws arm, B idle.
  scripted: crawl until own foot reaches the grip point (continuous distance sense each round), straighten, probe j1, rear (reference)."""
import os, numpy as np, mujoco
from multiprocessing import Pool
os.environ["FLUSH"] = "0"; os.environ.setdefault("ADH", "10")
import bridge_search as BS, side_lift as SL, side_learn as SN, lift_learn as LL, mj_spoon as S, mj_bridge as B
X = SL.X; POST = SN.POST; E = int(os.environ.get("E", 100)); CTRL = BS.cand(100); CG = list(range(0, 281, 20))
def env(L):
    dy, yaw, m, dA, dB = L
    w = S.make([(5, X - 0.58 - dA, 0.0, B.H + 0.035), (5, X + 0.64 + dB, 0.0, B.H + 0.035, 180)], spm=m, x=X, y=dy, yaw=yaw, sticky=True)
    for _ in range(3): w._run()
    w.z0 = LL.ends(w)[:2]; return w
def dist(w, k): d = SL.endpt(w, k)[0] - SL.foot(w, k)[0]; return float(d if k == 0 else -d)
def layout(rng, held):
    while True:
        dy, yaw, m = SL.layout(rng); lo, hi = (0.10, 0.12) if held else (0.05, 0.10); L = (dy, yaw, m, rng.uniform(lo, hi), rng.uniform(lo, hi))
        w = env(L); s = SN.senses(w)
        if SN.held(s) == held: return L, w
def step(w, k, t):                               # the pre-screened crawl skill WITH its searched steering (heading + lane), mirrored for B
    Am, P_, phi, js, gh, gy, mb = CTRL; p = w.pts(k); ax = p[-1] - p[0]; sg = 1 if k == 0 else -1
    bias = int(np.clip(round(gh * np.arctan2(sg * ax[1], sg * ax[0]) + gy * sg * p[:, 1].mean()), -mb, mb))
    j = js[t % len(js)]; c_ = t // len(js); tgt = int(np.clip(round(Am * np.sin(2 * np.pi * c_ / P_ + j * phi)) + (bias if j % 2 else 0), -2, 2))
    d = int(np.sign(tgt - w.angles[k][j]))
    if d: w.angles[k][j] = int(np.clip(w.angles[k][j] + d, -2, 2))
def crawl(w, c, active):
    for t in range(max(c[k] for k in active)):
        for k in active:
            if t < c[k]: step(w, k, t)
        w._run()
    for k in active: w.angles[k][:] = 0
    w._run(); w._run()
def finish(w, tg, active):
    o0 = [SL.offset(w, k) for k in (0, 1)]
    for k in active: w.angles[k][1], w.angles[k][3] = tg[k][1], tg[k][3]
    w._run(); w._run(); o1 = [SL.offset(w, k) for k in (0, 1)]
    for k in active: w.stick[k][:] = tg[k][4:]
    w._run()
    for st in range(2):
        for k in active:
            for j in (0, 2): w.angles[k][j] = int(np.clip(tg[k][j], -st - 1, st + 1))
        w._run(); w._run()
    return o0, o1, LL.score(w)
def save(w): return (w.d.qpos.copy(), w.d.qvel.copy(), w.d.act.copy() if w.m.na else None, [a.copy() for a in w.angles], [s.copy() for s in w.stick])
def load(w, st):
    w.d.qpos[:], w.d.qvel[:] = st[0], st[1]
    if st[2] is not None: w.d.act[:] = st[2]
    w.angles = [a.copy() for a in st[3]]; w.stick = [s.copy() for s in st[4]]; mujoco.mj_forward(w.m, w.d)
def scripted(L, w, active):
    t = 0; go = {k: True for k in active}
    while any(go.values()) and t < 400:
        for k in active:
            if go[k] and dist(w, k) <= 0.0: go[k] = False
            if go[k]: step(w, k, t)
        w._run(); t += 1
    for k in active: w.angles[k][:] = 0
    w._run(); w._run(); st = save(w); tg = {0: (0,) * 6, 1: (0,) * 6}
    for k in active:
        best = None
        for j1 in range(-2, 3):
            load(w, st); w.angles[k][1] = j1; w._run(); w._run(); d = abs(SL.offset(w, k))
            if best is None or d < best[0]: best = (d, j1)
        tg[k] = (0, best[1], -2, 0, 0, 1)
    load(w, st); return finish(w, tg, active)[2]
def run(a):
    seed, cond = a; rng = np.random.default_rng(seed); active = [0] if cond == "A_alone" else [0, 1]; ev = np.random.default_rng(10_000 + seed)
    if cond == "scripted":
        r = [scripted(*layout(ev, True), [0, 1]) for _ in range(4)]
        return cond, sum(LL.ok(x) for x in r), round(float(np.mean([x[1] for x in r])), 1), round(float(np.mean([x[2] for x in r])), 1)
    rp = lambda: POST[int(rng.integers(len(POST)))]; rc = lambda: CG[int(rng.integers(len(CG)))]
    if cond == "fixed":
        best, bs = None, -1e9
        for e in range(E):
            L, w = layout(rng, False); c = {0: rc(), 1: rc()}; tg = {0: rp(), 1: rp()}; crawl(w, c, active); v = finish(w, tg, active)[2][0]
            if v > bs: best, bs = (c, tg), v
        def act(w): crawl(w, best[0], active); return finish(w, best[1], active)[2]
    else:
        R = []
        for e in range(E):
            L, w = layout(rng, False); d0 = [dist(w, k) for k in (0, 1)]; c = {0: rc(), 1: rc()}; tg = {0: rp(), 1: rp()}
            crawl(w, c, active); d1 = [dist(w, k) for k in (0, 1)]; o0, o1, sc = finish(w, tg, active); R.append((d0, c, d1, o0, o1, tg, sc))
        spd = {k: max(1e-5, sum((r[0][k] - r[2][k]) * r[1][k] for r in R) / max(1, sum(r[1][k] ** 2 for r in R))) for k in active}   # progress = b*c
        law = {}
        for k in active:
            Xr = np.array([np.concatenate([np.eye(5)[r[5][k][1] + 2], np.eye(5)[r[5][k][3] + 2]]) for r in R]); yr = np.array([r[4][k] - r[3][k] for r in R])
            law[k] = np.linalg.solve(Xr.T @ Xr + 1e-3 * np.eye(10), Xr.T @ yr)
        ys = np.array([min(r[6][1], r[6][2]) - 0.3 * abs(r[6][3]) for r in R])
        def setpt(vals, edges):
            cen = (edges[:-1] + edges[1:]) / 2; nb = len(cen); oh = lambda v: np.eye(nb)[int(np.clip(np.digitize(v, edges) - 1, 0, nb - 1))]
            Xs = np.array([np.concatenate([[1]] + [oh(v[k]) for k in (0, 1)]) for v in vals]); ws = np.linalg.solve(Xs.T @ Xs + np.eye(Xs.shape[1]), Xs.T @ ys); cnt = Xs[:, 1:].sum(0)
            out = {}
            for k in (0, 1): wk = ws[1 + k * nb: 1 + (k + 1) * nb].copy(); wk[cnt[k * nb:(k + 1) * nb] < 3] = -1e9; out[k] = float(cen[int(np.argmax(wk))])
            return out
        tdist = setpt([r[2] for r in R], np.arange(-0.04, 0.0601, 0.01)); toff = setpt([r[4] for r in R], np.arange(-0.09, 0.0901, 0.015))
        parts = sorted({(p[0], p[2], p[4], p[5]) for p in POST}); fq = lambda q: SN_lf(q)
        XJ = np.array([np.concatenate([fq((r[5][0][0], r[5][0][2], r[5][0][4], r[5][0][5])), fq((r[5][1][0], r[5][1][2], r[5][1][4], r[5][1][5]))[1:]]) for r in R]); YJ = np.array([r[6][1:] for r in R])
        WJ = np.linalg.solve(XJ.T @ XJ + np.eye(XJ.shape[1]), XJ.T @ YJ); FA = np.array([fq(q) for q in parts]); nA = FA.shape[1]
        P = (FA @ WJ[:nA])[:, None, :] + (FA[:, 1:] @ WJ[nA:])[None, :, :]; VV = np.minimum(P[..., 0], P[..., 1]) - 0.3 * np.abs(P[..., 2])
        if cond == "A_alone": VV = P[..., 0][:, :1]
        ia, ib = np.unravel_index(np.argmax(VV), VV.shape); lift = {0: parts[ia], 1: parts[ib]}
        def act(w):
            c = {k: min(CG, key=lambda cc: abs(dist(w, k) - spd[k] * cc - tdist[k])) for k in active}; crawl(w, c, active); tg = {0: (0,) * 6, 1: (0,) * 6}
            for k in active:
                o = SL.offset(w, k); j1, j3 = min(((a_, b_) for a_ in range(-2, 3) for b_ in range(-2, 3)), key=lambda ab: abs(o + law[k][ab[0] + 2] + law[k][5 + ab[1] + 2] - toff[k]))
                q = lift[k]; tg[k] = (q[0], j1, q[1], j3, q[2], q[3])
            return finish(w, tg, active)[2]
        print(f"seed {seed} {cond}: speed law b = {[round(spd[k] * 100, 3) for k in active]} cm/round; dist setpt {tdist}; lift {lift}", flush=True)
    r = [act(layout(ev, True)[1]) for _ in range(4)]
    return cond, sum(LL.ok(x) for x in r), round(float(np.mean([x[1] for x in r])), 1), round(float(np.mean([x[2] for x in r])), 1)
def SN_lf(q):
    j0, j2, g0, g1 = q; e0, e2 = np.eye(5)[j0 + 2], np.eye(5)[j2 + 2]; return np.concatenate([[1], e0, e2, [g0, g1], g1 * e2, g0 * e0, g1 * e0, g0 * e2])
if __name__ == "__main__":
    conds = os.environ.get("CONDS", "scripted,laws,fixed,A_alone").split(","); S0 = int(os.environ.get("SEED0", 0)); NS = int(os.environ.get("NS", 8))
    with Pool(8) as p: out = p.map(run, [(s, c) for c in conds for s in range(S0, S0 + NS)])
    for c in conds:
        r = [o for o in out if o[0] == c]
        print(f"CRAWL held-out (gap 10-12 cm, A right, B left) {c:8s}: level lifts {sum(o[1] for o in r)}/{4*len(r)}; seeds >=3/4: {sum(o[1] >= 3 for o in r)}/{len(r)}; handle {np.mean([o[2] for o in r]):.1f} bowl {np.mean([o[3] for o in r]):.1f}", flush=True)
