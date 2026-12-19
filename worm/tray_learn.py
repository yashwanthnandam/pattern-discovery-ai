"""3-worm tray, learned, on a HELD-OUT shift combination. Each layout shifts the tray up to +/-7 cm in x and y, so each worm's rim point
lies left/right of its foot (in its own frame). Senses per worm: L / C / R (cut at +/-2.5 cm). Practice never has (R, L, C) for worms
(0, 1, 2); evaluation uses only it. Shared reward only: score = min(three rim lifts) - 0.3*tilt.
Arms (E real tries each): laws (per-worm reach law + joint lift laws over all 3 worms, exhaustive joint choice), two (laws arm with
only worms 0, 1 acting), fixed (random posture search, best single try), scripted (probe j1 per worm, grip foot 2, rear; reference)."""
import os, itertools, numpy as np
from multiprocessing import Pool
import tray_gate as T, law_lift as LW, mj_bridge as B
POST = LW.POST; E = int(os.environ.get("E", 200)); SH = float(os.environ.get("SH", 0.07)); NOHELD = os.environ.get("NOHELD") == "1"
def foot(w, k): return w.d.xpos[w.m.body(f"w{k}f4").id]
def target(w, k):
    i = w.m.body("tray").id; R = w.d.xmat[i].reshape(3, 3); a = np.radians(w.phis[k]); return w.d.xpos[i] + R @ np.array([T.RG * np.cos(a), T.RG * np.sin(a), 0])
def offset(w, k):                                  # lateral offset of the rim point from the foot, in the worm's own left direction
    h = np.radians(w.phis[k] + 180.0); n = np.array([-np.sin(h), np.cos(h), 0]); return float((target(w, k) - foot(w, k)) @ n)
def make(L):
    dx, dy, m = L; w = T.make(m)
    if os.environ.get("INV") == "1": w.m.actuator_gear[6 * 1 + 2, 0] = -1   # asymmetry: worm 1's rearing joint mounted inverted (must bend +2 to lift)
    i = w.m.body("tray").id; ja = w.m.body_jntadr[i]; qa = w.m.jnt_qposadr[ja]; w.d.qpos[qa] += dx; w.d.qpos[qa + 1] += dy
    import mujoco; mujoco.mj_forward(w.m, w.d)
    for _ in range(3): w._run()
    w.z0 = T.rim(w); return w
def senses(w): return tuple(int(np.digitize(offset(w, k), [-0.025, 0.025])) for k in range(3))
HELD = (2, 0, 1)
def draw(rng, held):
    while True:
        L = (rng.uniform(-SH, SH), rng.uniform(-SH, SH), rng.uniform(0.06, 0.10)); w = make(L); s = senses(w)
        if NOHELD or (s == HELD) == held: return L, w, s
def execute(w, tg, active):
    o0 = [offset(w, k) for k in range(3)]
    for k in active: w.angles[k][1], w.angles[k][3] = tg[k][1], tg[k][3]
    w._run(); w._run(); o1 = [offset(w, k) for k in range(3)]
    for k in active: w.stick[k][:] = tg[k][4:]
    w._run()
    for st in range(2):
        for k in active:
            for j in (0, 2): w.angles[k][j] = int(np.clip(tg[k][j], -st - 1, st + 1))
        w._run(); w._run()
    lift, t = T.score(w); return o0, o1, lift, t
def sc(lift, t): return float(lift.min() - 0.3 * t)
def sc2(lift, t): return float(lift.min() - 0.3 * (lift.max() - lift.min()))   # laptop-2: rank search by the same spread objective (no zero floor trap)
def lf(q):
    j0, j2, g0, g1 = q; e0, e2 = np.eye(5)[j0 + 2], np.eye(5)[j2 + 2]; return np.concatenate([[1], e0, e2, [g0, g1], g1 * e2, g0 * e0, g1 * e0, g0 * e2])
def run(a):
    seed, cond = a; rng = np.random.default_rng(seed); ev = np.random.default_rng(10_000 + seed); active = [0, 1] if cond == "two" else [0, 1, 2]
    rp = lambda: POST[int(rng.integers(len(POST)))]; Z = (0,) * 6
    if cond == "scripted":
        res = []
        for _ in range(4):
            L, w, s = draw(ev, True); tg = {}
            for k in range(3):
                best = None
                for j1 in range(-2, 3):
                    w2 = make(L); w2.angles[k][1] = j1; w2._run(); w2._run(); d = abs(offset(w2, k))
                    if best is None or d < best[0]: best = (d, j1)
                tg[k] = (0, best[1], -2, 0, 0, 1)
            res.append(execute(make(L), tg, active)[2:])
    elif cond == "fixed2":                         # stronger search baseline: 150 random tries, then 50 test drives of the top 10 by mean
        tried = []
        for e in range(E - 50):
            L, w, s = draw(rng, False); c = {k: rp() for k in range(3)}; o0, o1, lift, t = execute(w, c, active); tried.append((sc2(lift, t), c))
        cands = [c for _, c in sorted(tried, key=lambda x: -x[0])[:10]]
        means = [np.mean([sc2(*execute(draw(rng, False)[1], c, active)[2:]) for _ in range(5)]) for c in cands]; best = cands[int(np.argmax(means))]
        res = [execute(draw(ev, True)[1], best, active)[2:] for _ in range(4)]
    elif cond == "fixed":
        best, bs = None, -1e9
        for e in range(E):
            L, w, s = draw(rng, False); c = {k: rp() for k in range(3)}; o0, o1, lift, t = execute(w, c, active)
            if sc(lift, t) > bs: best, bs = c, sc(lift, t)
        res = [execute(draw(ev, True)[1], best, active)[2:] for _ in range(4)]
    else:
        R = []; PAIRS = [(0, 1), (1, 2), (0, 2)]; act_tr = {}
        for e in range(E):
            tr = list(PAIRS[e % 3]) if cond == "comp" else active   # comp: practice ONLY in 2-worm sessions; tested with all three
            L, w, s = draw(rng, False); tg = {k: (rp() if k in tr else Z) for k in range(3)}; R.append((tg,) + execute(w, tg, tr)); act_tr[len(R) - 1] = tr
        law = {}
        for k in active:
            Rk = [r for i, r in enumerate(R) if k in act_tr[i]]
            X = np.array([np.concatenate([np.eye(5)[r[0][k][1] + 2], np.eye(5)[r[0][k][3] + 2]]) for r in Rk]); y = np.array([r[2][k] - r[1][k] for r in Rk])
            law[k] = np.linalg.solve(X.T @ X + 1e-3 * np.eye(10), X.T @ y)
        if cond == "scramble":                     # laptop-2 control: permute each try's rim readings, breaking which-worm-lifts-which-rim
            R = [(r[0], r[1], r[2], r[3][rng.permutation(3)], r[4]) for r in R]
        qf = lambda p: lf((p[0], p[2], p[4], p[5]))
        XJ = np.array([np.concatenate([qf(r[0][0])] + [qf(r[0][k])[1:] for k in (1, 2)]) for r in R]); YJ = np.array([np.concatenate([r[3], [r[4]]]) for r in R])
        WJ = np.linalg.solve(XJ.T @ XJ + np.eye(XJ.shape[1]), XJ.T @ YJ)
        parts = sorted({(p[0], p[2], p[4], p[5]) for p in POST}); F = np.array([lf(q) for q in parts]); nf = F.shape[1]
        PA, PB, PC = F @ WJ[:nf], F[:, 1:] @ WJ[nf:2 * nf - 1], F[:, 1:] @ WJ[2 * nf - 1:]
        if cond == "two": PC = lf((0, 0, 0, 0))[None, 1:] @ WJ[2 * nf - 1:]   # laptop-2 fix: worm 2 idles at Z, whose features include the angle-0 one-hots
        P = PA[:, None, None, :] + PB[None, :, None, :] + PC[None, None, :, :]
        if os.environ.get("CTRLID") == "pool":    # identity control: ONE shared lift law for all worms (features summed), same part for every worm
            XP = np.array([np.concatenate([[1], sum(qf(r[0][k])[1:] for k in range(3))]) for r in R]); WP = np.linalg.solve(XP.T @ XP + np.eye(XP.shape[1]), XP.T @ YJ)
            PP = np.array([np.concatenate([[1], 3 * lf(q)[1:]]) @ WP for q in parts]); VP = PP[:, :3].min(-1) - 0.3 * (PP[:, :3].max(-1) - PP[:, :3].min(-1))
            P = np.zeros((len(parts),) * 3 + (4,)) - 1e3; iq = int(np.argmax(VP)); P[iq, iq, iq] = 0
        VV = (P[..., :3].min(-1) - 0.3 * (P[..., :3].max(-1) - P[..., :3].min(-1))) if os.environ.get('OBJ') == 'spread' else (P[..., :3].min(-1) - 0.3 * np.abs(P[..., 3])); ia, ib, ic = np.unravel_index(np.argmax(VV), VV.shape); lift_p = {0: parts[ia], 1: parts[ib], 2: parts[ic]}
        if os.environ.get("CTRLID") == "swap":    # identity control: worms 0 and 1 exchange their learned lift parts and reach laws
            lift_p[0], lift_p[1] = lift_p[1], lift_p[0]; law[0], law[1] = law[1], law[0]
        res = []
        for _ in range(4):
            L, w, s = draw(ev, True); tg = {}
            for k in range(3):
                if k not in active: tg[k] = Z; continue
                o = offset(w, k); j1, j3 = min(((a_, b_) for a_ in range(-2, 3) for b_ in range(-2, 3)), key=lambda ab: abs(o + law[k][ab[0] + 2] + law[k][5 + ab[1] + 2]))
                q = lift_p[k]; tg[k] = (q[0], j1, q[1], j3, q[2], q[3])
            res.append(execute(w, tg, active)[2:])
    return cond, sum(T.ok(l, t) for l, t in res), round(float(np.mean([l.min() for l, t in res])), 1), round(float(np.mean([t for l, t in res])), 1)
if __name__ == "__main__":
    conds = os.environ.get("CONDS", "laws,two,fixed,scripted").split(","); S0 = int(os.environ.get("SEED0", 0)); NS = int(os.environ.get("NS", 8))
    with Pool(8) as p: out = p.map(run, [(s, c) for c in conds for s in range(S0, S0 + NS)])
    for c in conds:
        r = [o for o in out if o[0] == c]
        print(f"CTRLID{os.environ.get('CTRLID', '-')} INV{os.environ.get('INV', 0)} OBJ{os.environ.get('OBJ', 'tilt')} TRAY {'no-holdout SH=' + str(SH) if NOHELD else 'held-out (R, L, C)'} {c:8s}: level lifts {sum(o[1] for o in r)}/{4*len(r)}; seeds >=3/4: {sum(o[1] >= 3 for o in r)}/{len(r)}; lowest rim {np.mean([o[2] for o in r]):.1f} cm, tilt {np.mean([o[3] for o in r]):.1f}", flush=True)
