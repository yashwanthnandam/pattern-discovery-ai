"""Goal 2b gate: drag a spoon. Spoon lies across the path (yaw 90: handle along y) on the platform. Worms face -x (yaw 180),
their sticky first segment resting on the handle (placement disclosed), and crawl forward (-x) with the grip on, pulling the spoon.
1 worm (lane y=-0.10) vs 2 worms (lanes -0.10, +0.10). Same pre-screened straight crawl waves (no steering). ROUNDS rounds.
Reports how far the spoon's centre moved in -x. ADH=10 as for the lift."""
import os, numpy as np
from multiprocessing import Pool
os.environ["FLUSH"] = "0"; os.environ.setdefault("ADH", "10")
import bridge_search as BS, mj_spoon as S, mj_bridge as B
X = -1.2; LANES = {1: [-0.10], 2: [-0.10, 0.10]}
def run(a):
    seed, n, spm, spf = a; Am, P, phi, js, gh, gy, mb = BS.cand(seed)
    w = S.make([(5, X + 0.05, y, B.H + 0.035, 180) for y in LANES[n]], spm=spm, spf=spf, x=X, y=0.04, yaw=90.0, sticky=True)
    for k in range(n): w.stick[k][0] = 1
    w._run(); x0 = S.spoon(w)[0]
    for t in range(int(os.environ.get("ROUNDS", 150))):
        for k in range(n):
            j = js[t % len(js)]; c_ = t // len(js); tgt = int(np.clip(round(Am * np.sin(2 * np.pi * c_ / P + j * phi)), -2, 2))
            d = int(np.sign(tgt - w.angles[k][j])); w.act(k, j, d) if d else w._run()
    return round(float(x0 - S.spoon(w)[0]) * 100, 1)
if __name__ == "__main__":
    with Pool(8) as p:
        sc = p.map(BS.fwd, range(120)); good = [s for s, dx, dy in sorted(sc, key=lambda x: -x[1]) if dx > 0.15 and dy < 0.1][:4]
        print("controllers", good, flush=True)
        for spm, spf in [(0.05, 0.3), (0.15, 0.6), (0.3, 0.8)]:
            for n in (1, 2):
                r = p.map(run, [(s, n, spm, spf) for s in good])
                print(f"spoon {spm*1000:.0f} g friction {spf}, {n} worm(s): dragged {np.mean(r):.1f} cm (each {r})", flush=True)
