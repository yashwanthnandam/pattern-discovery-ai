"""Goal 3 carry gate (scripted, no learning): two worms lift the spoon level (lift_gate setup, ADH=10, placement disclosed), then keep
their rearing joint j2 held while each runs a crawl wave on its other joints (j0 pitch, j1/j3 yaw). Search NC random wave pairs.
Carried = spoon centre moved >= 6 cm in x while both ends >= 2 cm up and tilt < 10 deg at the end. One worm can't lift it level (lift gate)."""
import os, numpy as np
os.environ["FLUSH"] = "0"; os.environ.setdefault("ADH", "10"); os.environ.setdefault("KP", "1.5")
from multiprocessing import Pool
import mj_spoon as S, mj_bridge as B
X = -1.2; SIGN = int(os.environ.get("SIGN", 1)); ROUNDS = int(os.environ.get("ROUNDS", 72))   # 72 after the library survey (36 rounds: 0/576 pairs reach 6 cm)
def world():
    worms = [(5, X - 0.13 - 0.45, 0.0, B.H + 0.035), (5, X + 0.19 + 0.45, 0.0, B.H + 0.035, 180)]
    return S.make(worms, spm=float(os.environ.get("SPM", 0.05)), x=X, y=0.0, yaw=0.0, sticky=True)
def ends(w):
    R = w.d.xmat[w.m.body("spoon").id].reshape(3, 3); c = w.d.xpos[w.m.body("spoon").id].copy()
    a = c + R @ np.array([-0.15, 0, 0]); b = c + R @ np.array([0.19, 0, 0]); return a[2], b[2], np.degrees(np.arctan2(b[2] - a[2], np.hypot(*(b - a)[:2]))), c
def wave(rng): return dict(js=[j for j in (0, 1, 3) if rng.random() < 0.6] or [0], A=int(rng.integers(1, 3)), P=int(rng.integers(2, 7)), ph=float(rng.uniform(0, 2 * np.pi)))
def tgt(wv, j, t): return int(np.clip(round(wv["A"] * np.sin(2 * np.pi * t / wv["P"] + wv["ph"] * (1 + j))), -2, 2))
def run(seed, lift=True):
    rng = np.random.default_rng(seed); wa, wb = wave(rng), wave(rng); w = world()
    for _ in range(3): w._run()
    z0a, z0b, _, c0 = ends(w)
    w.stick[0][1] = 1; w.stick[1][1] = 1
    for _ in range(3): w._run()
    for step in range(2):
        w.act(0, 2, SIGN); w.act(1, 2, SIGN)
        for _ in range(2): w._run()
    za, zb, tl, c1 = ends(w); lifted = (za - z0a > 0.02 and zb - z0b > 0.02 and abs(tl) < 10)
    for t in range(ROUNDS):
        for k, wv in ((0, wa), (1, wb)):
            for j in wv["js"]: w.angles[k][j] = tgt(wv, j, t)
        w._run()
    za, zb, tl, c2 = ends(w); dx = (c2 - c1)[0]
    ok = bool(abs(dx) >= 0.06 and za - z0a >= 0.02 and zb - z0b >= 0.02 and abs(tl) < 10)
    return seed, lifted, ok, round(dx * 100, 1), round((za - z0a) * 100, 1), round((zb - z0b) * 100, 1), round(tl, 1), wa, wb
if __name__ == "__main__":
    with Pool(8) as p: R = p.map(run, range(int(os.environ.get("NC", 64))))
    print("lifted level before crawling:", sum(r[1] for r in R), "/", len(R)); print("carried >= 6 cm level:", sum(r[2] for r in R), "/", len(R))
    for r in sorted(R, key=lambda r: -abs(r[3]) * (r[4] > 2) * (r[5] > 2))[:6]: print(r)
