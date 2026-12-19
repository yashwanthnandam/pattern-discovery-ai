"""Gate for challenge 1: how far does the log move in 300 rounds (each worm moves once per round) with 1 vs 3 worms pushing,
for several log masses? Worms use pre-screened forward crawl controllers (steering holds each worm's own starting lane)."""
import os, numpy as np
from multiprocessing import Pool
import bridge_search as S
os.environ["FLUSH"] = "0"
import mj_log as M
LANES = {1: [0.0], 3: [-0.17, 0.0, 0.17], 5: [-0.34, -0.17, 0.0, 0.17, 0.34]}
def run(a):
    seed, n, logm, logf = a; Am, P, phi, js, gh, gy, mb = S.cand(seed)
    w = M.make([(5, -1.98, y) for y in LANES[n]], logm=logm, logf=logf, log_x=-1.38); x0 = M.log_x(w); h0 = w.pts(0)[-1, 0]
    for t in range(int(os.environ.get('ROUNDS', 300))):
        for k, y0 in enumerate(LANES[n]):
            p = w.pts(k); ax = p[-1] - p[0]; bias = int(np.clip(round(gh * np.arctan2(ax[1], ax[0]) + gy * (p[:, 1].mean() - y0)), -mb, mb))
            j = js[t % len(js)]; c_ = t // len(js); base = round(Am * np.sin(2 * np.pi * c_ / P + j * phi))
            tgt = int(np.clip(base + (bias if j % 2 else 0), -2, 2)); d = int(np.sign(tgt - w.angles[k][j])); w.act(k, j, d) if d else w._run()
    return round(M.log_x(w) - x0, 3), round(w.pts(0)[-1, 0] - h0, 2)
if __name__ == "__main__":
    with Pool(8) as p:
        sc = p.map(S.fwd, range(300)); good = [s for s, dx, dy in sorted(sc, key=lambda x: -x[1]) if dx > 0.15 and dy < 0.1][:8]
        good = good[:4]
        for logm, logf in [tuple(map(float, x.split(":"))) for x in os.environ.get("LOGS", "0.3:0.3,0.5:0.4").split(",")]:
            for n in (1, 3):
                r = p.map(run, [(s, n, logm, logf) for s in good])
                print(f"NOSLIP log {logm} kg friction {logf}, {n} worm(s): log moved {np.mean([x[0] for x in r]):.3f} m, each {[x[0] for x in r]}; first worm head moved {[x[1] for x in r]}", flush=True)
