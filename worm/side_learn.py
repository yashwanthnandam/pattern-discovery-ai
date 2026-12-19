"""Director #8 step 2: closed-loop lift on a HELD-OUT combination. Each worm senses where its spoon end lies relative to its foot
(world y: L < -2.5 cm < C < 2.5 cm < R). Training layouts never have (A=R, B=L); evaluation uses only that combination.
Arms (200 real tries each, the same target-posture format and execution order as side_lift):
  laws: additive law of the SHARED score = sum over worms of [worm's own sense bin x its posture features], ridge, from 200 random
        babble tries; each worm then picks its own posture to maximise its own term given what it senses.
  fixed: random posture search, best single plan. cell: random posture search per sensed (A, B) cell; unseen cell -> best overall.
  A_alone: the laws arm with only worm A acting."""
import os, numpy as np
from multiprocessing import Pool
import lift_learn as LL, side_lift as SL, law_lift as LW
POST = LW.POST; E = int(os.environ.get("E", 200))
def senses(w): return tuple(int(np.digitize(SL.offset(w, k), [-0.025, 0.025])) for k in (0, 1))
def held(s): return s == (2, 0)
def draw(rng, want_held):
    while True:
        L = SL.layout(rng); w = SL.env(L); s = senses(w)
        if held(s) == want_held: return L, s
def pf(p):
    oh = np.zeros((4, 5)); oh[np.arange(4), np.array(p[:4]) + 2] = 1; g = np.array(p[4:])
    return np.concatenate([oh.ravel(), g, (g[:, None, None] * oh[None]).ravel()])
NF = len(pf((0,) * 6))
V = int(os.environ.get("V", 1))
def feat(s, pos, active):
    if V == 2:                                    # laptop-2 critique: far fewer weights. Shared posture features per worm (no sense split)
        f = [np.ones(1)]                          # plus only sense-bin x yaw-joint one-hots (where to reach depends on what it senses)
        for k in (0, 1):
            pv = pf(pos[k]) if k in active else np.zeros(NF); f.append(pv)
            sy = np.zeros((3, 10))
            if k in active: sy[s[k], :5] = pv[5:10]; sy[s[k], 5:] = pv[15:20]
            f.append(sy.ravel())
        return np.concatenate(f)
    f = [np.ones(1)]
    for k in (0, 1):
        blk = np.zeros((3, NF))
        if k in active: blk[s[k]] = pf(pos[k])
        f.append(blk.ravel())
    return np.concatenate(f)
def exec_off(L, tg):
    w = SL.env(L); o0 = [SL.offset(w, k) for k in (0, 1)]
    for k in (0, 1): w.angles[k][1], w.angles[k][3] = tg[k][1], tg[k][3]
    w._run(); w._run(); o1 = [SL.offset(w, k) for k in (0, 1)]
    for k in (0, 1): w.stick[k][:] = tg[k][4:]
    w._run()
    for step in range(2):
        for k in (0, 1):
            for j in (0, 2): w.angles[k][j] = int(np.clip(tg[k][j], -step - 1, step + 1))
        w._run(); w._run()
    return o0, o1, LL.score(w)
def run(a):
    seed, cond = a
    if cond == "scripted": pass
    rng = np.random.default_rng(seed); active = [0] if cond == "A_alone" else [0, 1]
    rp = lambda: POST[int(rng.integers(len(POST)))]
    if cond == "scripted": pol = None
    elif cond in ("reach3", "reach4"):                        # all learned laws, per worm: REACH law (yaw -> own offset) + LIFT law (own j0, j2, grips -> own end's lift)
        D, Lf, SCJ = {0: [], 1: []}, {0: [], 1: []}, []
        def lf(p): j0, j2, g0, g1 = p[0], p[2], p[4], p[5]; e0, e2 = np.eye(5)[j0 + 2], np.eye(5)[j2 + 2]; return np.concatenate([[1], e0, e2, [g0, g1], g1 * e2, g0 * e0, g1 * e0, g0 * e2])
        for e in range(E):
            L, s = draw(rng, False); tg = {0: rp(), 1: rp()}; o0, o1, sc = exec_off(L, tg)
            for k in (0, 1): D[k].append((o0[k], tg[k][1], tg[k][3], o1[k])); Lf[k].append((lf(tg[k]), sc[1 + k]))
            SCJ.append(sc[1:])
        law, lw = {}, {}
        for k in (0, 1):
            X = np.array([np.concatenate([np.eye(5)[j1 + 2], np.eye(5)[j3 + 2]]) for _, j1, j3, _ in D[k]]); y = np.array([o1 - o0 for o0, _, _, o1 in D[k]])
            law[k] = np.linalg.solve(X.T @ X + 1e-3 * np.eye(10), X.T @ y)
            X = np.array([f for f, _ in Lf[k]]); y = np.array([v for _, v in Lf[k]]); lw[k] = np.linalg.solve(X.T @ X + np.eye(X.shape[1]), X.T @ y)
        parts = sorted({(p[0], p[2], p[4], p[5]) for p in POST})
        if cond == "reach4":                      # SHARED reward: laws of (handle, bowl, tilt) from BOTH worms' lift features; choose jointly to max predicted min - 0.3|tilt|
            XJ = np.array([np.concatenate([LfA, LfB[1:]]) for (LfA, _), (LfB, _) in zip(Lf[0], Lf[1])]); YJ = np.array(SCJ)
            WJ = np.linalg.solve(XJ.T @ XJ + np.eye(XJ.shape[1]), XJ.T @ YJ)
            fq = lambda q: lf((q[0], 0, q[1], 0, q[2], q[3]))
            def val(qa, qb): la, lb, t = np.concatenate([fq(qa), fq(qb)[1:]]) @ WJ; return min(la, lb) - 0.3 * abs(t)
            if os.environ.get("JOINT") == "exh":     # laptop-2 fix: exhaustive joint argmax over all part pairs (coordinate ascent stalls on the min plateau)
                FA = np.array([fq(q) for q in parts]); FB = FA[:, 1:]; nA = FA.shape[1]
                P = (FA @ WJ[:nA])[:, None, :] + (FB @ WJ[nA:])[None, :, :]
                VV = np.minimum(P[..., 0], P[..., 1]) - 0.3 * np.abs(P[..., 2]); ia, ib = np.unravel_index(np.argmax(VV), VV.shape); qa, qb = parts[ia], parts[ib]
            else:
                qa, qb = parts[0], parts[0]
                for _ in range(4): qa = max(parts, key=lambda q: val(q, qb)); qb = max(parts, key=lambda q: val(qa, q))
            lift = {0: qa, 1: qb}
        else: lift = {k: max(parts, key=lambda q: lf((q[0], 0, q[1], 0, q[2], q[3])) @ lw[k]) for k in (0, 1)}
        target = {0: 0.0, 1: 0.0}
        if os.environ.get("SETPT") == "1":        # Director #10: learn WHERE to put the foot. Shared score ~ per-worm one-hots of post-yaw offset (1.5 cm bins)
            edges = np.arange(-0.09, 0.0901, 0.015); cen = (edges[:-1] + edges[1:]) / 2; nb = len(cen)
            def ob(o): v = np.zeros(nb); v[int(np.clip(np.digitize(o, edges) - 1, 0, nb - 1))] = 1; return v
            XS = np.array([np.concatenate([[1], ob(d0[3]), ob(d1[3])]) for d0, d1 in zip(D[0], D[1])]); ys = np.array([min(a[0], a[1]) - 0.3 * abs(a[2]) for a in SCJ])
            ws = np.linalg.solve(XS.T @ XS + np.eye(XS.shape[1]), XS.T @ ys); cnt = XS[:, 1:].sum(0)
            for k in (0, 1):
                wk = ws[1 + k * nb: 1 + (k + 1) * nb].copy(); wk[cnt[k * nb:(k + 1) * nb] < 3] = -1e9; target[k] = float(cen[int(np.argmax(wk))])
        def pol(s, o0):
            tg = {}
            for k in (0, 1):
                j1, j3 = min(((a, b) for a in range(-2, 3) for b in range(-2, 3)), key=lambda ab: abs(o0[k] + law[k][ab[0] + 2] + law[k][5 + ab[1] + 2] - target[k]))
                q = lift[k]; tg[k] = (q[0], j1, q[1], j3, q[2], q[3])
            return tg
    elif cond == "reach2":                        # staged curriculum, 200 tries: N1 babble -> reach law; N2 random lift parts aimed by the law; rest test drives
        N1, N2 = int(os.environ.get("N1", 60)), int(os.environ.get("N2", 100)); D = {0: [], 1: []}
        for e in range(N1):
            L, s = draw(rng, False); tg = {0: rp(), 1: rp()}; o0, o1, sc = exec_off(L, tg)
            for k in (0, 1): D[k].append((o0[k], tg[k][1], tg[k][3], o1[k]))
        law = {}
        for k in (0, 1):
            X = np.array([np.concatenate([np.eye(5)[j1 + 2], np.eye(5)[j3 + 2]]) for _, j1, j3, _ in D[k]]); y = np.array([o1 - o0 for o0, _, _, o1 in D[k]])
            law[k] = np.linalg.solve(X.T @ X + 1e-3 * np.eye(10), X.T @ y)
        def pol(s, o0, lift_):
            tg = {}
            for k in (0, 1):
                j1, j3 = min(((a, b) for a in range(-2, 3) for b in range(-2, 3)), key=lambda ab: abs(o0[k] + law[k][ab[0] + 2] + law[k][5 + ab[1] + 2]))
                p = lift_[k]; tg[k] = (p[0], j1, p[2], j3, p[4], p[5])
            return tg
        def trial(c):
            L, s = draw(rng, False); w0 = SL.env(L); o0 = [SL.offset(w0, k) for k in (0, 1)]; sc = SL.execute(L, pol(s, o0, c), active)
            return sc[0] if os.environ.get("SEL") != "sum" else (sc[1] + sc[2]) / 2 - 0.3 * abs(sc[3])   # SEL=sum: laptop-2 zero-score-trap fix
        tried = []
        for e in range(N2):
            c = {0: rp(), 1: rp()}; tried.append((trial(c), c))
        cands = [c for _, c in sorted(tried, key=lambda x: -x[0])[:8]]; per = max(1, (E - N1 - N2) // len(cands))
        means = [np.mean([trial(c) for _ in range(per)]) for c in cands]; lift = cands[int(np.argmax(means))]
        pol_ = pol; pol = lambda s, o0: pol_(s, o0, lift)
    elif cond == "reach":                         # per-worm REACH LAW + best lift part from aligned practice; continuous own-offset sensing
        D, best = {0: [], 1: []}, (None, -1e9); LTD = int(os.environ.get("LTD", 0)); aligned = []
        for e in range(E - LTD):
            L, s = draw(rng, False); tg = {0: rp(), 1: rp()}; o0, o1, sc = exec_off(L, tg)
            for k in (0, 1): D[k].append((o0[k], tg[k][1], tg[k][3], o1[k]))
            if max(abs(o1[0]), abs(o1[1])) < 0.025: aligned.append((sc[0], tg))
            if max(abs(o1[0]), abs(o1[1])) < 0.025 and sc[0] > best[1]: best = (tg, sc[0])
        law = {}
        for k in (0, 1):
            X = np.array([np.concatenate([np.eye(5)[j1 + 2], np.eye(5)[j3 + 2]]) for _, j1, j3, _ in D[k]]); y = np.array([o1 - o0 for o0, _, _, o1 in D[k]])
            law[k] = np.linalg.solve(X.T @ X + 1e-3 * np.eye(10), X.T @ y)
        lift = best[0] if best[0] is not None and os.environ.get("LIFTFIX") != "1" else {0: (0, 0, -2, 0, 0, 1), 1: (0, 0, -2, 0, 0, 1)}   # LIFTFIX=1: diagnostic, hand-set lift part
        def pol(s, o0, lift_=None):
            lift_ = lift_ or lift
            tg = {}
            for k in (0, 1):
                j1, j3 = min(((a, b) for a in range(-2, 3) for b in range(-2, 3)), key=lambda ab: abs(o0[k] + law[k][ab[0] + 2] + law[k][5 + ab[1] + 2]))
                p = lift_[k]; tg[k] = (p[0], j1, p[2], j3, p[4], p[5])
            return tg
        if LTD and aligned:                       # test drives: top-10 aligned lift parts, each tried LTD//10 times with reach-law aiming
            cands = [tg for _, tg in sorted(aligned, key=lambda x: -x[0])[:10]]; per = max(1, LTD // len(cands)); means = []
            for c in cands:
                v = []
                for _ in range(per):
                    L, s = draw(rng, False); w0 = SL.env(L); o0 = [SL.offset(w0, k) for k in (0, 1)]; v.append(SL.execute(L, pol(s, o0, c), active)[0])
                means.append(np.mean(v))
            lift = cands[int(np.argmax(means))]
    elif cond in ("laws", "A_alone"):
        X, Y = [], []
        for e in range(E):
            L, s = draw(rng, False); tg = {0: rp(), 1: rp()}; sc = SL.execute(L, tg, active); X.append(feat(s, tg, active)); Y.append(sc[0])
        X, Y = np.array(X), np.array(Y); W = np.linalg.solve(X.T @ X + np.eye(X.shape[1]), X.T @ Y)
        def pol(s):
            tg = {0: (0,) * 6, 1: (0,) * 6}
            for k in active:
                base = {0: (0,) * 6, 1: (0,) * 6}
                tg[k] = max(POST, key=lambda p: feat(s, {**base, k: p}, [k]) @ W)
            return tg
    elif True:
        best = {}
        for e in range(E):
            L, s = draw(rng, False); c = {0: rp(), 1: rp()}; v = SL.execute(L, c, active)[0]; key = s if cond == "cell" else None
            if key not in best or v > best[key][1]: best[key] = (c, v)
            if cond == "cell" and (None not in best or v > best[None][1]): best[None] = (c, v)
        if cond == "cell" and V == 2:             # laptop-2 critique: back off per worm to the best plan among cells sharing that worm's sense
            def pol(s):
                tg = {}
                for k in (0, 1):
                    cands = [v for key, v in best.items() if key is not None and key[k] == s[k]]
                    tg[k] = (max(cands, key=lambda v: v[1]) if cands else best[None])[0][k]
                return tg
        else: pol = lambda s: best.get(s if cond == "cell" else None, best[None])[0]
    if cond == "scripted":                        # reference: side-aware probing plan (not learned), shows the held-out cell is solvable
        ev = np.random.default_rng(10_000 + seed); r = [SL.scripted((draw(ev, True)[0], [0, 1])) for _ in range(4)]
        return cond, sum(x[0] for x in r), round(float(np.mean([x[1] for x in r])), 1), round(float(np.mean([x[2] for x in r])), 1)
    globals()['LAST_POL'] = pol
    ev = np.random.default_rng(10_000 + seed); res = []
    for _ in range(4):
        L, s = draw(ev, True)
        if cond in ("reach", "reach2", "reach3", "reach4"): w0 = SL.env(L); o0 = [SL.offset(w0, k) for k in (0, 1)]; res.append(SL.execute(L, pol(s, o0), active))
        else: res.append(SL.execute(L, pol(s), active))
    if cond in ("reach3", "reach4"): print("seed", seed, "setpoints", {k: round(v, 3) for k, v in target.items()}) if os.environ.get("SETPT") == "1" else None
    if cond in ("reach3", "reach4"): print("seed", seed, "lift parts (j0, j2, g0, g1):", lift, flush=True)
    return cond, sum(LL.ok(r) for r in res), round(float(np.mean([r[1] for r in res])), 1), round(float(np.mean([r[2] for r in res])), 1)
if __name__ == "__main__":
    conds = os.environ.get("CONDS", "laws,fixed,cell,A_alone,scripted").split(","); S0 = int(os.environ.get("SEED0", 0)); NS = int(os.environ.get("NS", 8))
    with Pool(8) as p: out = p.map(run, [(s, c) for c in conds for s in range(S0, S0 + NS)])
    for c in conds:
        r = [o for o in out if o[0] == c]
        print(f"SETPT{os.environ.get('SETPT', 0)} JOINT{os.environ.get('JOINT', 'coord')} SEL{os.environ.get('SEL', 'min')} V{V} LTD{os.environ.get('LTD', 0)} LIFTFIX{os.environ.get('LIFTFIX', 0)} held-out (A right, B left) {c:8s}: level lifts {sum(o[1] for o in r)}/{4*len(r)}; seeds >=3/4: {sum(o[1] >= 3 for o in r)}/{len(r)}; handle {np.mean([o[2] for o in r]):.1f} bowl {np.mean([o[3] for o in r]):.1f}", flush=True)
