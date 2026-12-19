"""Director #9 sanity check: free crawl on the open platform, 4 pre-screened controllers x 150 moves, CAP off vs on.
Reports speed and the |F|/N percentiles (along, sideways) seen while uncapped."""
import os, numpy as np
from multiprocessing import Pool
os.environ["FLUSH"] = "0"
import bridge_search as BS, mj_bridge as B
def crawl(a):
    seed, cap = a; os.environ["CAP"] = cap; c = BS.cand(seed)
    w = B.World([(5, -2.0, 0)], gap=0.3, sticky=True); w.caplog = []; p0 = w.pts(0)[:, 0].mean()
    for t in range(150):
        j = c[3][t % len(c[3])]; c_ = t // len(c[3]); tgt = int(np.clip(round(c[0] * np.sin(2 * np.pi * c_ / c[1] + j * c[2])), -2, 2))
        d = int(np.sign(tgt - w.angles[0][j])); w.act(0, j, d) if d else w._run()
    return w.pts(0)[:, 0].mean() - p0, w.caplog
if __name__ == "__main__":
    good = [100, 102, 67, 64]
    with Pool(8) as p:
        off = p.map(crawl, [(s, "0") for s in good])
        os.environ["MUT"] = os.environ["MUL"] = "1e9"; raw = p.map(crawl, [(s, "1") for s in good])
        L = np.array([x for r in raw for x in r[1]]); print("uncapped |F|/N percentiles along 50/95/99:", np.percentile(L[:, 0], [50, 95, 99]).round(2), "sideways:", np.percentile(L[:, 1], [50, 95, 99]).round(2))
        print("speed CAP=0:", [round(r[0], 2) for r in off], " CAP=1 (no clip, ground-only grip):", [round(r[0], 2) for r in raw], flush=True)
    for mut, mul in (("0.3", "1.0"), ("1.0", "2.0")):
        os.environ["MUT"], os.environ["MUL"] = mut, mul
        with Pool(4) as p: r = p.map(crawl, [(s, "1") for s in good])
        print(f"CAP=1 MUT {mut} MUL {mul}: speed", [round(x[0], 2) for x in r], flush=True)
