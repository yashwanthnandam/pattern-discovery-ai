"""Test 3: rebuild. After the worm has learned its gait, we REWIRE its motors (new random wiring, same body).
 (a) naive: keep using the old motor-level gait            -> how far does it get?
 (b) rediscover only the wiring (B.discover on N new babbling actions) and translate the gait, which is stored in BODY terms
     (joint at a given marker), to the new motors          -> recovery cost = N actions
 (c) relearn everything from scratch (2000 babbling actions)."""
import numpy as np
from worm import Worm
import discover_body as B
import gait as Gt


def run(seed, n_rewire):
    rng = np.random.default_rng(700 + seed)
    w = Worm(n=5, seed=seed)
    policy, (links, ends, wiring), _ = Gt.learn_and_plan(w, 2000, rng)
    marker_of_motor = wiring                                   # old motor -> marker whose joint it bends
    # rebuild: new hidden wiring
    w.motor_to_joint = np.random.default_rng(10_000 + seed).permutation(w.n_motors)
    out = {}
    # (a) old gait, old motor numbers
    out["old gait, no re-learning"] = Gt.run_policy(w, policy, 200)
    # (b) rediscover wiring with n_rewire babbles, translate
    obs, acts = B.babble(w, n_rewire, rng)
    _, _, new_wiring = B.discover(obs, acts, w.n)
    motor_for_marker = {mk: m for m, mk in new_wiring.items()}
    translated = lambda o: (lambda m, s: (motor_for_marker.get(marker_of_motor[m], m), s))(*policy(o))
    out[f"rediscover wiring ({n_rewire} actions) + reuse gait"] = Gt.run_policy(w, translated, 200)
    # (c) relearn from scratch
    pol2, _, _ = Gt.learn_and_plan(w, 2000, rng)
    out["relearn from scratch (2000 actions)"] = Gt.run_policy(w, pol2, 200)
    return out


if __name__ == "__main__":
    rows = [run(s, 100) for s in range(10)]
    for k in rows[0]:
        v = [r[k] for r in rows]
        print(f"{k:>48}: distance in 200 actions {np.mean(v):.2f} (per worm {np.round(v, 1).tolist()})")
