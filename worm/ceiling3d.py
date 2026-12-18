"""Is ~12.4 segments/200 moves a physical ceiling for the 3D wheeled worm? Broad random search over two-plane waves:
pitch amplitude Ap, yaw amplitude Ay (0-2 each), period P, phase step phi, and pitch-yaw offset psi. 3000 controllers x 200 moves."""
import numpy as np
from multiprocessing import Pool
from mj3d import Worm3D

def drive(p, n=200):
    Ap, Ay, P, phi, psi = p; w = Worm3D(seed=0, wheels=True, step=float(__import__("os").environ.get("STEP", 0))); c0 = w.pts.mean(0); c = 0; k = 0
    js = [j for j in range(4) if (Ap if j % 2 == 0 else Ay) > 0]
    if not js: return 0.0
    tgt = lambda j, c: int(round((Ap if j % 2 == 0 else Ay) * np.sin(2 * np.pi * c / P + j * phi + (psi if j % 2 else 0))))
    for t in range(n):
        for tries in range(len(js) + 1):
            j = js[k % len(js)]; d = int(np.sign(tgt(j, c) - w.angles[j])); k += 1
            if k % len(js) == 0: c += 1
            if d: break
        w.act(j, d or 1)
    x = w.pts[:, 0]; crossed = bool((x > 0.63).all() or (x < -0.13).all())
    return float(np.linalg.norm((w.pts.mean(0) - c0)[:2]) / 0.1) + (1000 if crossed else 0)

def chunk(i):
    rng = np.random.default_rng(i); out = []
    for _ in range(int(__import__("os").environ.get("PER", 100))):
        p = (int(rng.integers(0, 3)), int(rng.integers(0, 3)), int(rng.integers(3, 16)), float(rng.uniform(-np.pi, np.pi)), float(rng.uniform(-np.pi, np.pi)))
        out.append((drive(p), p))
    return out

if __name__ == "__main__":
    with Pool(8) as pool: res = sorted(sum(pool.map(chunk, range(8)), []), key=lambda x: -x[0])
    print("controllers that CROSSED a step:", sum(s >= 1000 for s, p in res), "of", len(res))
    print("best 5:", [(round(s, 2), p[:3], round(p[3], 2), round(p[4], 2)) for s, p in res[:5]])
    both = [s for s, p in res if p[0] > 0 and p[1] > 0]; pit = [s for s, p in res if p[0] > 0 and p[1] == 0]; yaw = [s for s, p in res if p[1] > 0 and p[0] == 0]
    print(f"best both-planes {max(both):.2f}   best pitch-only {max(pit):.2f}   best yaw-only {max(yaw):.2f}   (n={len(both)},{len(pit)},{len(yaw)})")
