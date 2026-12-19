"""N heterogeneous worms around the tray (TRN; bodies from tray_gate_n.GEAR: worms 1, 3 inverted rearing, worm 2 at gear 0.7).
Shared reward only: score = min(N rim lifts) - 0.3*spread. Shifts +/-SH. E real tries per arm; 4 evaluation layouts per seed.
Arms: laws (all N practise together), comp (practise ONLY in pairs, all N(N-1)/2 pairs in rotation; tested with all N),
fixed2 (150 random + 50 test drives of top 10, ranked by the same spread objective), swap (comp laws with worms 0 and 1 exchanged),
pool (one shared law for all worms, same part each), nm1 (comp laws, only N-1 worms act).
Planner: coordinate ascent with RST random restarts over each worm's 100 lift parts (PLAN=exh: exhaustive, N=3 only)."""
import os, itertools, numpy as np, mujoco
from multiprocessing import Pool
os.environ.setdefault("TRR", "0.18"); os.environ.setdefault("TRG", "0.15")
import tray_gate as T, tray_gate_n as TN, law_lift as LW
N = T.NW; POST = LW.POST; E = int(os.environ.get("E", 200)); SH = float(os.environ.get("SH", 0.01)); RST = int(os.environ.get("RST", 20))
PARTS = sorted({(p[0], p[2], p[4], p[5]) for p in POST}); Z = (0,) * 6
if os.environ.get("PSUB") == "5":   # low-choice mirror test: only 5 lift parts per worm (625 joint plans)
    PARTS = [(0, -2, 0, 1), (0, 2, 0, 1), (1, -2, 1, 1), (-1, 2, 1, 1), (0, 0, 1, 1)]; POST = [p for p in POST if (p[0], p[2], p[4], p[5]) in PARTS]
def lf(q):
    j0, j2, g0, g1 = q; e0, e2 = np.eye(5)[j0 + 2], np.eye(5)[j2 + 2]; return np.concatenate([[1], e0, e2, [g0, g1], g1 * e2, g0 * e0, g1 * e0, g0 * e2])
F = np.array([lf(q) for q in PARTS]); NF = F.shape[1]
def foot(w, k): return w.d.xpos[w.m.body(f"w{k}f4").id]
def offset(w, k):
    i = w.m.body("tray").id; R = w.d.xmat[i].reshape(3, 3); a = np.radians(w.phis[k]); tgt = w.d.xpos[i] + R @ np.array([T.RG * np.cos(a), T.RG * np.sin(a), 0])
    h = np.radians(w.phis[k] + 180.0); n = np.array([-np.sin(h), np.cos(h), 0]); return float((tgt - foot(w, k)) @ n)
def make(L):
    dx, dy, m = L; w = TN.make(m); i = w.m.body("tray").id; qa = w.m.jnt_qposadr[w.m.body_jntadr[i]]
    w.d.qpos[qa] += dx; w.d.qpos[qa + 1] += dy; mujoco.mj_forward(w.m, w.d)
    for _ in range(3): w._run()
    w.z0 = T.rim(w); return w
def draw(rng): L = (rng.uniform(-SH, SH), rng.uniform(-SH, SH), rng.uniform(0.08, 0.12)); return L, make(L)
def execute(w, tg, active):
    o0 = [offset(w, k) for k in range(N)]
    for k in active: w.angles[k][1], w.angles[k][3] = tg[k][1], tg[k][3]
    w._run(); w._run(); o1 = [offset(w, k) for k in range(N)]
    for k in active: w.stick[k][:] = tg[k][4:]
    w._run()
    for st in range(2):
        for k in active:
            for j in (0, 2): w.angles[k][j] = int(np.clip(tg[k][j], -st - 1, st + 1))
        w._run(); w._run()
    for _ in range(int(os.environ.get("HOLD", 0))): w._run()   # HOLD: extra rounds of holding before scoring (sustained-lift test)
    lift, t = T.score(w); return o0, o1, lift, t
def obj(S): r = S[..., :N]; return r.min(-1) - 0.3 * (r.max(-1) - r.min(-1))
def plan(C, rng):
    if os.environ.get("PLAN") == "exh" and N == 3:
        S = C[0][:, None, None, :] + C[1][None, :, None, :] + C[2][None, None, :, :]; return list(np.unravel_index(np.argmax(obj(S)), S.shape[:3]))
    best, bv, cands = None, -1e9, {}
    for r in range(RST):
        idx = [int(np.argmax(C[k][:, :N].mean(-1))) for k in range(N)] if r == 0 else list(rng.integers(len(PARTS), size=N))   # restart 0: per-worm greedy (each worm maximises its own block's mean rim)
        for sweep in range(10):
            ch = False
            for k in range(N):
                rest = sum(C[j][idx[j]] for j in range(N) if j != k); v = obj(rest[None, :] + C[k]); nk = int(np.argmax(v))
                if nk != idx[k]: idx[k] = nk; ch = True
            if not ch: break
        v = obj(sum(C[j][idx[j]] for j in range(N)))
        cands.setdefault(tuple(idx), v)
        if v > bv: best, bv = list(idx), v
    plan.cands = [list(c) for c, _ in sorted(cands.items(), key=lambda x: -x[1])]
    return best
def run(a):
    seed, cond = a; rng = np.random.default_rng(seed); ev = np.random.default_rng(10_000 + seed); rp = lambda: POST[int(rng.integers(len(POST)))]
    allw = list(range(N)); sc2 = lambda l: float(l.min() - 0.3 * (l.max() - l.min()))
    if cond == "fixed2":
        tried = []
        for e in range(E - 50):
            L, w = draw(rng); c = {k: rp() for k in allw}; tried.append((sc2(execute(w, c, allw)[2]), c))
        cands = [c for _, c in sorted(tried, key=lambda x: -x[0])[:10]]
        means = [np.mean([sc2(execute(draw(rng)[1], c, allw)[2]) for _ in range(5)]) for c in cands]; best = cands[int(np.argmax(means))]
        res = [execute(draw(ev)[1], best, allw)[2:] for _ in range(4)]
    elif cond == "hill":                          # Director #14: structured search. 50 random plans, then single-worm mutations kept only if the real score improves
        cur, cs = None, -1e9
        for e in range(50):
            c = {k: rp() for k in allw}; v = sc2(execute(draw(rng)[1], c, allw)[2])
            if v > cs: cur, cs = c, v
        for e in range(E - 50):
            c = dict(cur); k = int(rng.integers(N)); c[k] = rp(); v = sc2(execute(draw(rng)[1], c, allw)[2])
            if v > cs: cur, cs = c, v
        res = [execute(draw(ev)[1], cur, allw)[2:] for _ in range(4)]
    else:
        CS = os.environ.get('CURR', '2'); SIZES = [int(c) for c in (CS.split(',') if ',' in CS else CS)]   # CURR=23 -> sizes 2,3; CURR=2,3,4 -> sizes 2..4 (never the full group)
        PAIRS = [g for n_ in SIZES for g in itertools.combinations(allw, n_)]; R = []
        NB = E - 20 if os.environ.get('TD') == '1' else E
        for e in range(NB):
            tr = allw if cond == "laws" else list(PAIRS[e % len(PAIRS)])
            L, w = draw(rng); tg = {k: (rp() if k in tr else Z) for k in allw}; R.append((tr, tg) + execute(w, tg, tr))
        law = {}
        for k in allw:
            Rk = [r for r in R if k in r[0]]
            X = np.array([np.concatenate([np.eye(5)[r[1][k][1] + 2], np.eye(5)[r[1][k][3] + 2]]) for r in Rk]); y = np.array([r[3][k] - r[2][k] for r in Rk])
            law[k] = np.linalg.solve(X.T @ X + 1e-3 * np.eye(10), X.T @ y)
        qf = lambda p: lf((p[0], p[2], p[4], p[5])); YJ = np.array([np.concatenate([r[4], [r[5]]]) for r in R])
        if cond == "pool":
            XP = np.array([np.concatenate([[1], sum(qf(r[1][k])[1:] for k in allw)]) for r in R]); WP = np.linalg.solve(XP.T @ XP + np.eye(XP.shape[1]), XP.T @ YJ)
            PP = np.array([np.concatenate([[1], N * lf(q)[1:]]) @ WP for q in PARTS]); idx = [int(np.argmax(obj(PP)))] * N
        else:
            XJ = np.array([np.concatenate([qf(r[1][0])] + [qf(r[1][k])[1:] for k in allw[1:]]) for r in R])
            WJ = np.linalg.solve(XJ.T @ XJ + np.eye(XJ.shape[1]), XJ.T @ YJ)
            C = [F @ WJ[:NF]] + [F[:, 1:] @ WJ[NF + (k - 1) * (NF - 1): NF + k * (NF - 1)] for k in allw[1:]]
            if os.environ.get("LOCAL") == "1":   # laptop-2 hypothesis: rim k modelled only from worm k's own features (sessions where k acted); no cross-worm terms
                C = []
                for k in allw:
                    Rk = [r for r in R if k in r[0]]; Xk = np.array([qf(r[1][k]) for r in Rk]); yk = np.array([r[4][k] for r in Rk])
                    wk = np.linalg.solve(Xk.T @ Xk + np.eye(NF), Xk.T @ yk); Ck = np.zeros((len(PARTS), N + 1)); Ck[:, k] = F @ wk; C.append(Ck)
            idx = plan(C, rng)
        lift_p = {k: PARTS[idx[k]] for k in allw}
        if os.environ.get("DBG"): print("DBG", cond, seed, [PARTS[i] for i in idx], "pred", np.round(sum(C[j][idx[j]] for j in allw), 1) if cond != "pool" else "", flush=True)
        if cond == "swap": lift_p[0], lift_p[1] = lift_p[1], lift_p[0]; law[0], law[1] = law[1], law[0]
        act = allw[:-1] if cond == "nm1" else allw
        def aimed(w, lp):
            tg = {}
            for k in allw:
                if k not in act: tg[k] = Z; continue
                o = offset(w, k); j1, j3 = min(((a_, b_) for a_ in range(-2, 3) for b_ in range(-2, 3)), key=lambda ab: abs(o + law[k][ab[0] + 2] + law[k][5 + ab[1] + 2]))
                if os.environ.get('NOAIM') == '1': j1, j3 = 0, 0   # control: no closed-loop aiming
                q = lp[k]; tg[k] = (q[0], j1, q[1], j3, q[2], q[3])
            return execute(w, tg, act)[2:]
        if os.environ.get('TD') == '1' and cond in ("comp", "laws"):   # laptop-2 fix: 20 real test drives of the planner's top 5 distinct plans (training layouts, inside budget)
            top = plan.cands[:5]; sc2b = lambda lt: float(lt[0].min() - 0.3 * (lt[0].max() - lt[0].min()))
            means = [np.mean([sc2b(aimed(draw(rng)[1], {k: PARTS[c[k]] for k in allw})) for _ in range(4)]) for c in top]
            lift_p = {k: PARTS[top[int(np.argmax(means))][k]] for k in allw}
        if os.environ.get("SAVE"):
            import pickle; pickle.dump({"lift_p": lift_p, "law": law}, open(f"{os.environ['SAVE']}/plan_{cond}_{seed}.pkl", "wb"))
        res = [aimed(draw(ev)[1], lift_p) for _ in range(4)]
    return cond, sum(T.ok(l, t) for l, t in res), round(float(np.mean([l.min() for l, t in res])), 1), round(float(np.mean([t for l, t in res])), 1)
if __name__ == "__main__":
    conds = os.environ.get("CONDS", "comp,laws,fixed2,swap,pool,nm1").split(","); S0 = int(os.environ.get("SEED0", 0)); NS = int(os.environ.get("NS", 8))
    with Pool(8) as p: out = p.map(run, [(s, c) for c in conds for s in range(S0, S0 + NS)])
    for c in conds:
        r = [o for o in out if o[0] == c]
        print(f"PSUB{os.environ.get('PSUB', 'all')} CURR{os.environ.get('CURR', 2)} LOCAL{os.environ.get('LOCAL', 0)} TD{os.environ.get('TD', 0)} N={N} PLAN={os.environ.get('PLAN', 'coord')} E={E} {c:7s}: level lifts {sum(o[1] for o in r)}/{4*len(r)}; seeds >=3/4: {sum(o[1] >= 3 for o in r)}/{len(r)}; lowest rim {np.mean([o[2] for o in r]):.1f} cm, tilt {np.mean([o[3] for o in r]):.1f}", flush=True)
