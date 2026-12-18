"""Director #5 step 2: worm B LEARNS to cross the 2-worm deck with our method (no hand-written gait, no wave).
Senses: its 4 joint angles (625 postures) + a 'steer' bin = sideways offset (3 bins) x heading (3 bins) relative to the deck line.
Practice: curious babbling (least-tried (posture, steer, move) first) in episodes started at random places along the route, random offset
and heading; an episode ends on a fall (reward -FALLPEN) or after 150 moves. Reward per move = forward progress (m).
Laws (additive, ridge): 'post' = posture x move; 'post+steer' = + steer x move; 'post+steerXyaw' = + steer x yaw-joint-1 angle x move.
Planning: per steer bin, value iteration over postures with exact posture transitions; wariness on rarely tried pairs.
Selection: short test drives from training starts (count toward budget). Evaluation: 8 held-out starts with deck, and without deck."""
import os, numpy as np, mujoco
from collections import Counter
from multiprocessing import Pool
os.environ.update(FLUSH="1", D="0.018", CRACK="0.001")
import mj_bridge as B

A = [(j, s) for j in range(4) for s in (-1, 1)]
P = np.array(np.meshgrid(*[range(-2, 3)] * 4, indexing="ij")).reshape(4, -1).T      # 625 postures, index = (p+2) @ [125,25,5,1]
PW = np.array([125, 25, 5, 1])
NXT = np.zeros((625, 8), int)
for a, (j, s) in enumerate(A):
    Q = P.copy(); Q[:, j] = np.clip(Q[:, j] + s, -2, 2); NXT[:, a] = (Q + 2) @ PW
FALLPEN = float(os.environ.get("FALLPEN", 0.3)); PEN = float(os.environ.get("PEN", 0.002))
BUDGET = int(os.environ.get("BUDGET", 12000)); EP = 150
CENTER = float(os.environ.get("CENTER", 0)); FALLPEN2 = float(os.environ.get("FALLPEN2", 0.02))   # disclosed shaping: penalise moving away from the deck's centre line
Z = B.H - 0.008

def make(deck, x0, dy, hd):
    As = [(5, -0.095, -0.085, Z), (5, -0.095, 0.085, Z)] if deck else []
    w = B.World(As + [(5, x0, dy)], gap=0.3, sticky=True); b = len(As)
    for a_ in range(len(As)):
        for q in range(4): w.m.actuator_gainprm[6 * a_ + q, 0] = 10; w.m.actuator_biasprm[6 * a_ + q, 1] = -10
        w.stick[a_][:] = 1
    qa = w.m.jnt_qposadr[w.m.body_jntadr[w.m.body(f"w{b}s0").id]]; th = np.radians(hd)
    w.d.qpos[qa + 3:qa + 7] = [np.cos(th / 2), 0, 0, np.sin(th / 2)]; mujoco.mj_forward(w.m, w.d); w._run()
    return w, b

V2 = os.environ.get("STEERV") == "2"; NST = 15 if V2 else 9
def steer(p):
    ax = p[-1] - p[0]; h = np.degrees(np.arctan2(ax[1], ax[0])); y = p[:, 1].mean()
    if V2: return int(np.digitize(y, [-0.1, -0.035, 0.035, 0.1])) * 3 + int(np.digitize(h, [-8, 8]))
    return int(np.digitize(y, [-0.04, 0.04])) * 3 + int(np.digitize(h, [-8, 8]))

def fell(p): return p[:, 2].mean() < B.H - 0.06
def crossed(p): return p[:, 0].min() > 0.41

def feats(post, st, a, law):
    f = [post * 8 + a]                                        # 5000
    if law in ("post+steer", "post+steerXyaw"): f.append(5000 + st * 8 + a)        # up to 120
    if law == "post+steerXyaw": f.append(5120 + (st * 5 + (P[post, 1] + 2)) * 8 + a)  # up to 600
    return f

def fit(S, St, Aa, y, law, Sn=None):
    nf = 5720; X = np.zeros((len(y), nf)); r = np.arange(len(y))
    for i in range(len(y)):
        for c in feats(S[i], St[i], Aa[i], law): X[i, c] = 1
    used = X.any(0); Xu = X[:, used]
    coef = np.zeros(nf); coef[used] = np.linalg.solve(Xu.T @ Xu + 1e-3 * np.eye(Xu.shape[1]), Xu.T @ y)
    cnt = np.zeros((625, 8)); np.add.at(cnt, (S, Aa), 1)
    if os.environ.get("PLANV") == "2" and Sn is not None:     # plan jointly over (steer, posture): learned P(steer' | steer, move)
        T = np.full((NST, 8, NST + 1), 0.1); np.add.at(T, (St, Aa, np.where(Sn < 0, NST, Sn)), 1); T /= T.sum(2, keepdims=True)
        R = np.zeros((NST, 625, 8))
        for st in range(NST):
            for a in range(8):
                R[st, :, a] = coef[np.arange(625) * 8 + a]
                if law != "post": R[st, :, a] += coef[5000 + st * 8 + a]
                if law == "post+steerXyaw": R[st, :, a] += coef[5120 + (st * 5 + (P[:, 1] + 2)) * 8 + a]
        R -= PEN / np.sqrt(cnt + 1)[None]
        R -= FALLPEN2 * T[:, :, NST][:, None, :]                  # expected fall cost of a move in this steer state
        V = np.zeros((NST, 625))
        for _ in range(100):
            EV = np.einsum("tan,nsa->tsa", T[:, :, :NST], V[:, NXT])  # E over next steer of V[next steer, next posture]
            V = (R + 0.97 * EV).max(2)
        return (R + 0.97 * EV).argmax(2)
    pol = np.zeros((NST, 625), int); posts = np.arange(625)
    for st in range(NST):
        R = np.zeros((625, 8))
        for a in range(8):
            for k, post in enumerate(posts): pass
            R[:, a] = coef[posts * 8 + a]
            if law != "post": R[:, a] += coef[5000 + st * 8 + a]
            if law == "post+steerXyaw": R[:, a] += coef[5120 + (st * 5 + (P[:, 1] + 2)) * 8 + a]
        R -= PEN / np.sqrt(cnt + 1)
        V = np.zeros(625)
        for _ in range(100):
            V2 = (R + 0.97 * V[NXT]).max(1); V = V2
        pol[st] = (R + 0.97 * V[NXT]).argmax(1)
    return pol

def drive(pol, deck, x0, dy, hd, n=900):
    w, b = make(deck, x0, dy, hd); p0 = w.pts(b)[:, 0].mean()
    for t in range(n):
        p = w.pts(b); a = pol[steer(p), (w.angles[b] + 2) @ PW]; j, s = A[a]; w.act(b, j, s)
        p = w.pts(b)
        if fell(p): return 0, float(p[:, 0].mean() - p0), t + 1, f"fell head x {p[-1, 0]:.2f} y {p[:, 1].mean():.2f}"
        if crossed(p): return 1, float(p[:, 0].mean() - p0), t + 1, "crossed"
    p = w.pts(b); return 0, float(p[:, 0].mean() - p0), n, f"timeout head x {p[-1, 0]:.2f} y {p[:, 1].mean():.2f}"

HELD = [(-0.75, 0.035, 6), (-0.75, -0.035, -6), (-0.72, 0.0, 9), (-0.78, 0.0, -9), (-0.75, 0.02, -4), (-0.75, -0.02, 4), (-0.7, 0.045, 0), (-0.8, -0.045, 0)]

def run(seed):
    rng = np.random.default_rng(seed); tried = Counter(); S, St, Aa, y, Sn = [], [], [], [], []; used = 0
    TDS = [(0.01, 2), (-0.01, -2)] if os.environ.get("TDV") != "2" else [(0.03, 6), (-0.03, -6), (0.0, 0)]
    TDL = 600 if os.environ.get("TDV") != "2" else 900
    n_babble = BUDGET - 3 * len(TDS) * TDL
    while used < n_babble:
        WD = float(os.environ.get("WIDE", 1)); x0 = rng.uniform(-0.95, 0.1); w, b = make(True, x0, rng.uniform(-0.05, 0.05) * WD, rng.uniform(-12, 12) * WD)
        for t in range(EP):
            p0 = w.pts(b); st = steer(p0); post = int((w.angles[b] + 2) @ PW)
            c = [tried[(post, st, a)] for a in range(8)]; best = [a for a in range(8) if c[a] == min(c)]
            a = best[rng.integers(len(best))]; tried[(post, st, a)] += 1
            j, s = A[a]; w.act(b, j, s); p1 = w.pts(b); used += 1
            f = fell(p1); r = float(p1[:, 0].mean() - p0[:, 0].mean()) - (FALLPEN if f else 0) - CENTER * (abs(p1[:, 1].mean()) - abs(p0[:, 1].mean()))
            S.append(post); St.append(st); Aa.append(a); y.append(r); Sn.append(steer(p1) if not f else -1)
            if f or crossed(p1) or used >= n_babble: break
    S, St, Aa, y, Sn = map(np.array, (S, St, Aa, y, Sn)); out = {}
    trial = {}
    for law in ("post", "post+steer", "post+steerXyaw"):
        pol = fit(S, St, Aa, y, law, Sn); out[law] = pol
        trial[law] = sum(10 * drv[0] + drv[1] for drv in (drive(pol, True, -0.75, d_, h_, TDL) for d_, h_ in TDS))   # training starts; crossing counts
    law = max(trial, key=trial.get); pol = out[law]
    ev = [drive(pol, True, *h) for h in HELD]; ev0 = [drive(pol, False, *h) for h in HELD]
    evr = [drive(pol, True, -0.75, d_, h_) for d_, h_ in ((0.03, 5), (-0.03, -5), (0.03, -5), (-0.03, 5))]
    print(seed, 'replication starts crossed', sum(e[0] for e in evr), '/4', flush=True)
    if os.environ.get("SAVEPOL"):
        import pickle; pickle.dump(out, open(f"{os.environ['SAVEPOL']}_{seed}.pkl", "wb"))
    print(seed, "why:", [e[3] for e in ev], flush=True)
    return seed, law, sum(e[0] for e in ev), [round(e[1], 2) for e in ev], sum(e[0] for e in ev0), {k: round(v, 2) for k, v in trial.items()}

if __name__ == "__main__":
    s0 = int(os.environ.get("S0", 900)); n = int(os.environ.get("N", 4))
    with Pool(min(8, n)) as p: res = p.map(run, range(s0, s0 + n))
    for r in res: print(f"seed {r[0]} law {r[1]:15s} crossed with deck {r[2]}/8 (progress {r[3]})  without deck {r[4]}/8  test-drive {r[5]}", flush=True)
