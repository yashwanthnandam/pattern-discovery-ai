"""Discovering attachment when stuck. Two separate worms in convoy (A in front, B behind) each steer toward a target beyond a
3-segment gap (grip 0 over it), using steering gaits each learned alone. An 'attach' action exists; it works only when A's tail
and B's head are within 1 segment and roughly aligned (connector angle within +-50 deg). Nobody tells them attaching helps.
Policies:
  never   : never attach
  novelty : attach the first time it becomes possible (untried action -> try it)
  surprise: attach only when stuck (body progress over the last 60 turns < 0.3 segments: the gait's expected progress failed)
            and attaching is possible (an untried action in the situation where its known actions stopped working)
After attaching, the joined body is controlled as in gap2 (turns: rear worm's joints, front worm's joints).
Success = the front worm's centroid passes G1 + 1 within 1500 turns. 8 fresh seeds (300-307)."""
import os, sys
import numpy as np
import linked as Lk
import gap2 as G2
from worm import Worm, STEP

G2.G1 = 9.0                     # gap from 6 to 9 (3 segments)
G0, G1 = 6.0, 9.0


def make_worm(n, base, heading=0.0):
    w = G2.GapWorm(n, seed=0, noise=0, fail=0.2); w.gap = True; w.motor_to_joint = np.arange(n - 2)
    w.base = np.array(base, float); w.heading = heading; w.pts = w._shape_with(w.angles, w.base, w.heading)
    return w


BUMP = bool(int(os.environ.get("BUMP", "1")))


def touches(w, other, r=0.45):
    """any of w's markers (except the end touching the other's opposite end) within r of the other's body segments"""
    P = other.pts
    for q in w.pts:
        for i in range(len(P) - 1):
            a, b = P[i], P[i + 1]; t = np.clip((q - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            if np.linalg.norm(q - (a + t * (b - a))) < r:
                return True
    return False


def steer_choice(pts, target):
    d = target - pts.mean(0); b = np.angle(np.exp(1j * (np.arctan2(d[1], d[0]) - G2.heading(pts))))
    return "straight" if abs(b) < 0.4 else ("left" if b > 0 else "right")


def run(seed, policy, turns=1500):
    gA, rng = G2.learn_gaits(seed); gB, _ = G2.learn_gaits(seed + 50)
    A = make_worm(5, [0.0, 0.0]); B = make_worm(5, [-5.0, 0.0])
    for w in (A, B): w.rng = np.random.default_rng(seed)
    target = np.array([G1 + 30.0, 0.0]); joined = None; hist = []; attached_at = None
    for t in range(turns):
        if joined is None:
            # contact test
            gap_d = np.linalg.norm(A.pts[0] - B.pts[-1])
            conn = (A.heading - (B.heading + B.angles.sum() * STEP)) / STEP
            possible = gap_d < 1.0 and abs(conn) <= 2.4
            hist.append(A.pts.mean(0)[0])
            stuck = len(hist) > 60 and hist[-1] - hist[-61] < 0.3
            want = possible and (policy == "novelty" or (policy == "surprise" and stuck))
            if want:
                J = make_worm(9, B.pts[0], B.heading)
                J.angles[:] = np.concatenate([B.angles, [int(np.clip(np.round(conn), -2, 2))], A.angles])
                J.pts = J._shape_with(J.angles, J.base, J.heading); J.rng = np.random.default_rng(seed)
                joined, attached_at = J, t
                continue
            for w, g, other in ((A, gA, B), (B, gB, A)):
                saved = (w.angles.copy(), w.base.copy(), w.heading, w.pts.copy())
                a = g[steer_choice(w.pts, target)](tuple(w.angles), rng); w.act(*a)
                if BUMP and touches(w, other):                     # crude collision: a move into the other body is blocked
                    w.angles, w.base, w.heading, w.pts = saved
        else:
            who = t % 2; Jn = Lk.A_J if who == 0 else Lk.B_J; g = gB if who == 0 else gA
            name = steer_choice(joined.pts, target)
            a = g[name](tuple(joined.angles[j] for j in Jn), rng); joined.act(Jn[a[0]], a[1])
    front_x = joined.pts[4:].mean(0)[0] if joined is not None else A.pts.mean(0)[0]
    return front_x > G1 + 1, attached_at


if __name__ == "__main__":
    for policy in ("never", "novelty", "surprise"):
        rows = [run(s, policy) for s in range(300, 308)]
        print(f"{policy:>9}: crossed {sum(r[0] for r in rows)}/8; attached at turn {[r[1] for r in rows]}", flush=True)
