"""Record 3D wheeled worms (flat ground) for the visual page: up-down only (inchworm), sideways only, and random moves."""
import os, json
os.environ["PEN"] = "0.005"
import numpy as np
import mj3d_factored as F, step3d as T
from mj3d import Worm3D
out = {}
for name in ("pitch only", "yaw only"):
    S, Aa, y = T.babble(700, 5000, T.SCHED[name]); pol = F.fit(S, Aa, y, "planes")
    w = Worm3D(seed=1700, wheels=True); fr = [w.pts.round(4).tolist()]
    for t in range(200): w.act(*F.A[pol[F.ix(w.angles)]]); fr.append(w.pts.round(4).tolist())
    out[name] = fr
rng = np.random.default_rng(3); w = Worm3D(seed=1700, wheels=True); fr = [w.pts.round(4).tolist()]
for t in range(200): w.act(*F.A[rng.integers(8)]); fr.append(w.pts.round(4).tolist())
out["random"] = fr
for k, v in out.items():
    a, b = np.array(v[0]), np.array(v[-1]); print(k, round(float(np.linalg.norm((b.mean(0) - a.mean(0))[:2]) / 0.1), 2), "max z", round(float(np.array(v)[:, :, 2].max()), 3))
json.dump(out, open("/private/tmp/claude-501/s/434937024989/scratchpad/viz3d.json", "w"))
