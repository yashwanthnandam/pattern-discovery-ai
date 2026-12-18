"""Does the same learner (discover_body + gait planner) work on the MuJoCo worm?"""
import time, numpy as np
from mjworm import MjWorm
import discover_body as B, gait as Gt

def run_policy(w, choose, steps):
    o = w.observe(); start = w.pts.mean(0)
    for _ in range(steps):
        m, s = choose(o); o = w.act(m, s)
    return float(np.linalg.norm(w.pts.mean(0) - start) / 0.1)

t0 = time.time(); body_ok = 0; res = {"learned": [], "random": [], "wave": []}
for seed in range(6):
    rng = np.random.default_rng(seed)
    w = MjWorm(seed=seed)
    obs, acts = B.babble(w, 150, rng)
    L, E, W = B.discover(obs, acts, w.n)
    tL = {tuple(sorted((w.colour_of_marker[p], w.colour_of_marker[p + 1]))) for p in range(w.n - 1)}
    tW = {m: int(w.colour_of_marker[j + 1]) for m, j in enumerate(w.motor_to_joint)}
    body_ok += (L == tL and W == tW)
    w = MjWorm(seed=seed); pol, _, _ = Gt.learn_and_plan(w, 1500, rng)
    res["learned"].append(run_policy(w, pol, 200))
    w = MjWorm(seed=seed); res["random"].append(run_policy(w, lambda o: (int(rng.integers(3)), int(rng.choice([-1, 1]))), 200))
    w = MjWorm(seed=seed); inv = {j: m for m, j in enumerate(w.motor_to_joint)}; tick = [0]
    def wave(o):
        tick[0] += 1; j = tick[0] % 3; tg = int(np.round(2 * np.sin((tick[0] // 3) * 0.8 - j * 1.6)))
        return inv[j], int(np.sign(tg - w.angles[j]) or 1)
    res["wave"].append(run_policy(w, wave, 200))
    print(f"seed {seed}: body right {L == tL and W == tW}  learned {res['learned'][-1]:.1f}  random {res['random'][-1]:.1f}  wave {res['wave'][-1]:.1f}  ({time.time()-t0:.0f}s)", flush=True)
print(f"MuJoCo worm: body plan right {body_ok}/6 (150 actions); distance/200 actions: learned {np.mean(res['learned']):.2f}, hand wave {np.mean(res['wave']):.2f}, random {np.mean(res['random']):.2f}")
