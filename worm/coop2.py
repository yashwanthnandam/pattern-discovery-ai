"""Cooperative pushing with learned steering. Each worm learned its body, gaits and steering ALONE (from scratch, hidden wiring).
Placed behind a dry-friction block, each steers toward a goal point beyond the block (so it pushes the block on the way).
Calibrate: the block friction at which one worm cannot move it but two can."""
import sys, numpy as np
import coop as C, steer as S
from mjworm import MjWorm

GOAL = np.array([8.0, 0.0])     # body lengths, beyond the block (block starts at 0,0)


def make(seed):
    plan, pose, (tail, head) = S.learn(MjWorm(seed=seed), 1500, np.random.default_rng(seed))
    gaits = {"straight": plan(0.0), "left": plan(1.0), "right": plan(-1.0)}
    w = MjWorm(seed=seed)
    head_pos = int(np.where(w.colour_of_marker == head)[0][0])
    return w, gaits, pose, head_pos


def steer_to(gaits, pose, target):
    def pol(o):
        c, h = pose(o); d = target - c
        b = np.angle(np.exp(1j * (np.arctan2(d[1], d[0]) - h)))
        return gaits["straight" if abs(b) < 0.4 else ("left" if b > 0 else "right")](o)
    return pol


def push(gaits, pose, side):
    """aim at the block (seen), from the side opposite the goal; lateral offset keeps two pushers apart."""
    def pol(o, blk):
        c, h = pose(o); u = (GOAL - blk) / np.linalg.norm(GOAL - blk); n = np.array([-u[1], u[0]])
        target = blk + side * 0.5 * n if (c - blk) @ u < -0.5 else blk - 2.5 * u + side * 0.5 * n   # get behind, then push
        d = target - c; b = np.angle(np.exp(1j * (np.arctan2(d[1], d[0]) - h)))
        return gaits["straight" if abs(b) < 0.4 else ("left" if b > 0 else "right")](o)
    pol.sees_block = True
    return pol


def trial(worms, ys, fric, active, steps=300):
    ents = [(w, push(g, p, np.sign(y)), hp) for (w, g, p, hp), y in zip(worms, ys)]
    sc = C.Scene(ents, ys, fric, active)
    for _ in range(steps):
        sc.step()
    return float(sc.d.xpos[sc.blk][0] / C.L)          # block progress toward the goal, body lengths


if __name__ == "__main__":
    seeds = [int(s) for s in sys.argv[2].split(",")] if len(sys.argv) > 2 else [0, 1]
    worms = [make(s) for s in seeds]
    ys = [-0.06, 0.06]
    for fric in [float(f) for f in sys.argv[1].split(",")]:
        a = trial(worms, ys, fric, [1, 0]); b = trial(worms, ys, fric, [0, 1]); both = trial(worms, ys, fric, [1, 1])
        print(f"friction {fric}: block pushed toward goal: A alone {a:.2f}, B alone {b:.2f}, both {both:.2f} (body lengths)", flush=True)
