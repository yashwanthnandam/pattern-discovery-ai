import numpy as np, os
from multiprocessing import Pool
import mj_bridge as B
def run(seed):
    rng = np.random.default_rng(seed); A, P, phi = int(rng.integers(1, 3)), int(rng.integers(3, 13)), float(rng.uniform(-np.pi, np.pi))
    js = [(0, 1, 2, 3), (0, 2), (1, 3)][seed % 3] if os.environ.get("JS") != "pitch" else (0, 2)
    w = B.World([(5, -0.1, 0), (5, -0.7, 0)], gap=0.3, sticky=True); w.stick[0][:] = 1; w._run(); best = -9
    for t in range(700):
        j = js[t % len(js)]; c = t // len(js); tgt = int(round(A * np.sin(2 * np.pi * c / P + j * phi))); d = int(np.sign(tgt - w.angles[1][j]))
        if d: w.act(1, j, d)
        else: w._run()
        p = w.pts(1); best = max(best, p[:, 0].max())
        if p[:, 2].mean() < B.H - 0.06: return "fell", round(best, 2)
        if p[:, 0].min() > 0.31: return "CROSSED", t
    return "stuck", round(best, 2)
if __name__ == "__main__":
    with Pool(8) as p: r = p.map(run, range(24))
    print("B over bridge, 24 random waves:", [x[0] for x in r].count("CROSSED"), "crossed;", [x[0] for x in r].count("fell"), "fell; furthest head x:", sorted([x[1] for x in r if x[0] != "CROSSED"])[-5:])
