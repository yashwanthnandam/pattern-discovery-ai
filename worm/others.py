"""Test 4: self, another agent, or an object? A scene with 11 unlabelled coloured markers: worm A (the learner, 5 markers),
worm B (5 markers) and one passive block. A babbles; B is either INDEPENDENT (its own random babbling) or RESPONSIVE
(it repeats A's previous motor command one step later). Colours are shuffled; nothing is labelled.
Laws A looks for, per marker:
  moves at all?                                              (no -> object)
  does its bending depend on MY action NOW?  (contingency at lag 0, mutual information)  -> part of ME
  does it depend on my action ONE STEP AGO?  (lag 1)         -> another agent that RESPONDS to me
  moving markers that are not mine are grouped into bodies by invariant distances (links) -> 'another worm with a body like mine'
Scored against the hidden truth over 20 random scenes per condition."""
import numpy as np
from worm import Worm
import discover_body as B


def mi(a, b):
    """mutual information between two discrete sequences (bits)."""
    a, b = np.asarray(a), np.asarray(b); out = 0.0
    for x in np.unique(a):
        for y in np.unique(b):
            pxy = np.mean((a == x) & (b == y))
            if pxy > 0:
                out += pxy * np.log2(pxy / (np.mean(a == x) * np.mean(b == y)))
    return out


def scene(seed, responsive, T=400):
    rng = np.random.default_rng(seed)
    A, Bw = Worm(5, seed=seed), Worm(5, seed=seed + 1000)
    Bw.base = np.array([0.0, 4.0]); Bw.pts = Bw._shape_with(Bw.angles, Bw.base, Bw.heading)
    block = np.array([6.0, -3.0])
    perm = rng.permutation(11)                                # hidden colour assignment
    def frame():
        allp = np.concatenate([A.observe(), Bw.observe(), block[None] + rng.normal(0, 0.02, 2)[None]])
        out = np.zeros_like(allp); out[perm] = allp; return out
    obs, my_acts = [frame()], []; prev = None
    for t in range(T):
        m, s = int(rng.integers(A.n_motors)), int(rng.choice([-1, 1]))
        A.act(m, s)
        if responsive and prev is not None:
            Bw.act(prev[0], prev[1])
        else:
            Bw.act(int(rng.integers(Bw.n_motors)), int(rng.choice([-1, 1])))
        prev = (m, s); my_acts.append(m * 2 + (s > 0)); obs.append(frame())
    truth = np.empty(11, object); truth[perm[:5]] = "me"; truth[perm[5:10]] = "other"; truth[perm[10]] = "object"
    return np.array(obs), np.array(my_acts), truth


def classify(obs, acts):
    T = len(acts)
    # per-marker local motion signature: discretised direction of displacement relative to the scene centroid
    disp = obs[1:] - obs[:-1]
    moving = np.linalg.norm(disp, axis=2).mean(0) > 0.05
    lab = np.array(["object"] * obs.shape[1], dtype=object)
    sig = np.round(np.arctan2(disp[..., 1], disp[..., 0]) / (np.pi / 4)).astype(int) * (np.linalg.norm(disp, axis=2) > 0.05)
    mi0 = np.array([mi(acts, sig[:, i]) for i in range(obs.shape[1])])
    mi1 = np.array([mi(acts[:-1], sig[1:, i]) for i in range(obs.shape[1])])
    # chance level of MI with this many samples: shuffle baseline
    rng = np.random.default_rng(0)
    null = np.percentile([mi(rng.permutation(acts), sig[:, i]) for i in range(obs.shape[1]) for _ in range(5)], 99)
    for i in range(obs.shape[1]):
        if not moving[i]:
            continue
        if mi0[i] > null:
            lab[i] = "me"
        elif mi1[i] > null:
            lab[i] = "responsive other"
        else:
            lab[i] = "independent other"
    # bodies among non-self moving markers: invariant distances
    others = [i for i in range(obs.shape[1]) if lab[i] in ("responsive other", "independent other")]
    D = np.linalg.norm(obs[:, others, None] - obs[:, None, others], axis=3).std(0)
    links = sum(D[a, b] < 0.05 for a in range(len(others)) for b in range(a + 1, len(others)))
    return lab, links


if __name__ == "__main__":
    for responsive in (False, True):
        exact = 0; per = []; chain_ok = 0
        for seed in range(20):
            obs, acts, truth = scene(seed, responsive)
            lab, links = classify(obs, acts)
            want = np.array([("responsive other" if responsive else "independent other") if t == "other" else t for t in truth], dtype=object)
            per.append(np.mean(lab == want)); exact += bool((lab == want).all()); chain_ok += links == 4
        print(f"other worm {'RESPONSIVE' if responsive else 'INDEPENDENT'}: markers labelled right {np.mean(per):.3f}; "
              f"scenes fully right {exact}/20; the other's body found as a 4-link chain {chain_ok}/20")
