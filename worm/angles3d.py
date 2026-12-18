"""Can the 3D worm read its own posture from tracked markers (no joint sensors)? For each joint, the bend between the segment
directions before and after it: vertical component -> up-down bend, horizontal-perpendicular component -> sideways bend; magnitude
-> 0/25/50 deg bins. The learner is not told which joint is pitch or yaw: each joint gets BOTH components, and the dominant one
(by variance over babbling) is picked automatically. Gate: agreement with the true discrete angles under 2 mm marker noise."""
import numpy as np
from mj3d import Worm3D

def bends(P):
    v = np.diff(P, axis=0); v /= np.linalg.norm(v, axis=1, keepdims=True); out = []
    for i in range(len(v) - 1):
        a, b = v[i], v[i + 1]; up = np.array([0, 0, 1.0]); side = np.cross(up, a); side /= np.linalg.norm(side) + 1e-9
        out.append((float(np.degrees(np.arcsin(np.clip(b @ up - a @ up, -1, 1)))), float(np.degrees(np.arcsin(np.clip(b @ side, -1, 1))))))
    return np.array(out)                     # (joints, 2): vertical, sideways

if __name__ == "__main__":
    rng = np.random.default_rng(0); w = Worm3D(wheels=True); B = []; T = []
    for t in range(600):
        w.act(int(rng.integers(4)), int(rng.choice([-1, 1])))
        B.append(bends(w.pts + rng.normal(0, 0.002, w.pts.shape))); T.append(w.angles.copy())
    B = np.array(B); T = np.array(T)
    comp = B.var(0).argmax(1)                # per joint: which component varies most (discovered, not told)
    print("discovered joint types (0=up-down, 1=sideways):", comp.tolist(), " truth: [0, 1, 0, 1]")
    for j in range(4):
        x = B[:, j, comp[j]]; r = np.corrcoef(x, T[:, j])[0, 1]
        sgn = np.sign(r); est = np.clip(np.round(sgn * x / 25), -2, 2)
        print(f"joint {j}: corr {abs(r):.3f}   discrete agreement {np.mean(est == T[:, j]):.3f}")
