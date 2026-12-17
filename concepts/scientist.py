"""Hypothesis-driven curiosity: go where rival explanations disagree.

Same sparse world and learner as curious_concepts.py. The scientist:
  1. keeps the best few candidate hidden concepts alive (from the inventor's search),
     weighted by how well each explains the evidence (2^-description length),
  2. in imagination, tracks what EACH rival believes about the hidden variable,
  3. heads for the action whose outcome the rivals disagree about (a decisive test).
     Experiments every rival agrees on are boring, however puzzling ("no noisy TV").
Before any puzzle exists, and 30% of the time anyway, it moves randomly.
"""
import json
import math
import sys
from collections import deque
from multiprocessing import Pool
import numpy as np
import concept as C
from curious_concepts import Mind, sparse_world, CHECKPOINTS


def rivals(data, top=5):
    """Candidate hidden concepts with their laws for the failing outputs, and weights."""
    X, Y, event, first = C.featurize(data)
    laws = C.fit_laws(X, Y)
    failing = [j for j, (S, err, _) in laws.items() if err > 0]
    if not failing:
        return []
    n, D = len(X), X.shape[1]
    seen = sorted(set(event.tolist()))
    screened = []
    for inc in seen:
        for dec in [None] + seen:
            if dec == inc:
                continue
            h = C.run_hidden(event, first, inc, dec, 2)
            Xh = np.concatenate([X, C.hidden_cols(h)], 1)
            gain = sum(laws[j][1] - law_err for j in failing
                       for law_err in [min(C.law_errors(Xh[:, list(laws[j][0]) + [c]], Y[:, j])[0] for c in (D, D + 1))])
            if gain > 0:
                screened.append((gain, inc, dec, h))
    screened.sort(key=lambda c: c[0], reverse=True)
    cands = [dict(inc=None, dec=None, laws={j: laws[j] for j in failing},
                  bits=C.dl_bits([laws[j] for j in failing], n, D))]          # "no hidden concept"
    for gain, inc, dec, h in screened[:top]:
        Xh = np.concatenate([X, C.hidden_cols(h)], 1)
        cl = {j: C.occam(Xh, Y[:, j]) for j in failing}
        bits = C.dl_bits(cl.values(), n, D + 2) + 2 * math.log2(len(seen) + 1) + 1
        cands.append(dict(inc=inc, dec=dec, laws=cl, bits=bits))
    b0 = min(c["bits"] for c in cands)
    for c in cands:
        c["w"] = 2.0 ** -(c["bits"] - b0)
    z = sum(c["w"] for c in cands)
    for c in cands:
        c["w"] /= z
    return cands


def rival_step(c, h, event):
    if c["inc"] is None:
        return 0
    if event == c["inc"]:
        return 1
    if c["dec"] is not None and event == c["dec"]:
        return 0
    return h


def disagreement(cands, g, hs, a):
    """Probability mass on the minority prediction(s) for this action: 0 = all agree."""
    x = C.encode(g, a)
    votes = {}
    for c, h in zip(cands, hs):
        xf = np.concatenate([x, C.hidden_cols(np.array([h]))[0]]) if c["inc"] is not None else x
        pred = []
        for j, (S, _, table) in sorted(c["laws"].items()):
            k = int(xf[list(S)] @ (128 ** np.arange(len(S)))) if S else 0
            pred.append(table.get(k, -1))
        if -1 in pred:                      # this rival has no opinion here
            continue
        votes[tuple(pred)] = votes.get(tuple(pred), 0.0) + c["w"]
    if len(votes) < 2:
        return 0.0
    return 1.0 - max(votes.values()) / sum(votes.values())


def plan_test(mind, cands, g, hs, rng, max_nodes=600, threshold=0.1):
    """Search imagination for the nearest action the rivals disagree about."""
    queue, seen, nodes = deque([(g, tuple(hs), [])]), {(g.tobytes(), tuple(hs))}, 0
    while queue and nodes < max_nodes:
        s, hv, path = queue.popleft()
        nodes += 1
        for a in rng.permutation(4):
            if disagreement(cands, s, hv, int(a)) > threshold:
                return path + [int(a)]
        for a in rng.permutation(4):
            nxt = mind.imagine(s, 0, int(a))
            if nxt is None:
                continue
            s2 = nxt[0]
            x = C.encode(s, int(a))
            ev = x[C.AHEAD1] * C.T + np.rot90(C.window(s2, C.find_agent(s)), int(a)).ravel()[C.AHEAD1]
            hv2 = tuple(rival_step(c, h, ev) for c, h in zip(cands, hv))
            key = (s2.tobytes(), hv2)
            if key not in seen:
                seen.add(key)
                queue.append((s2, hv2, path + [int(a)]))
    return None


def refit_points(total):
    pts, n = [], 50
    while n <= total:
        pts.append(n)
        n += 50 if n < 500 else 200
    return set(pts) | set(CHECKPOINTS)


def run(args):
    policy, seed = args
    rng = np.random.default_rng(seed)
    test = C.collect(np.random.default_rng(999), 6000, episode=80)
    door_mask = np.array([d["g"][tuple(np.add(C.find_agent(d["g"]), C.DIRS[d["a"]]))] == C.DOOR for d in test])
    carry_mask = door_mask & np.array([d["has_key"] == 1 for d in test])
    data, g, hk, t, ep = [], sparse_world(rng), 0, 0, 0
    mind, cands, hs, plan, rows, evidence, tests_run = None, [], [], [], [], 0, 0
    refits = refit_points(CHECKPOINTS[-1])
    for n in range(1, CHECKPOINTS[-1] + 1):
        if t == 100:
            g, hk, t, ep, plan = sparse_world(rng), 0, 0, ep + 1, []
            hs = [0] * len(cands)
        a = None
        if policy == "scientist" and cands and len(cands) > 1 and rng.random() > 0.3:
            if not plan:
                plan = plan_test(mind, cands, g, hs, rng) or []
                tests_run += bool(plan)
            if plan:
                a = plan.pop(0)
        if a is None:
            a = int(rng.integers(4))
        g2, hk2 = C.step(g, hk, a)
        tgt = g[tuple(np.add(C.find_agent(g), C.DIRS[a]))]
        evidence += int(tgt == C.DOOR and hk == 1)
        data.append(dict(g=g, a=a, g2=g2, ep=ep, t=t, has_key=hk))
        x = C.encode(g, a)
        ev = x[C.AHEAD1] * C.T + np.rot90(C.window(g2, C.find_agent(g)), a).ravel()[C.AHEAD1]
        hs = [rival_step(c, h, ev) for c, h in zip(cands, hs)]
        g, hk, t = g2, hk2, t + 1
        if n in refits:
            lr = C.Learner("inventor").fit(data)
            mind = Mind(lr, data)
            if policy == "scientist":
                cands = rivals(data)
                if cands and max(c["w"] for c in cands) > 0.95:
                    cands = []                  # question settled: stop experimenting
                hs = [0] * len(cands)           # replay this episode for every rival
                for d in data[len(data) - t:]:
                    xx = C.encode(d["g"], d["a"])
                    e2 = xx[C.AHEAD1] * C.T + np.rot90(C.window(d["g2"], C.find_agent(d["g"])), d["a"]).ravel()[C.AHEAD1]
                    hs = [rival_step(c, h, e2) for c, h in zip(cands, hs)]
            plan = []
        if n in CHECKPOINTS:
            ok = mind.lr.evaluate(test)
            c = mind.concept
            right = bool(c and c["inc"] == C.KEY * C.T + C.AGENT and c["dec"] == C.DOOR * C.T + C.AGENT)
            rows.append(dict(policy=policy, seed=seed, n=n, concept_right=right, concept=mind.lr.concept_text(),
                             door=float(ok[door_mask].mean()), door_carrying=float(ok[carry_mask].mean()),
                             evidence=evidence, tests=tests_run))
            print(json.dumps(rows[-1]), flush=True)
    return rows


def main():
    seeds = range(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
    jobs = [(p, s) for s in seeds for p in ("random", "scientist")]
    with Pool(min(7, len(jobs))) as pool:
        rows = [r for rs in pool.map(run, jobs) for r in rs]
    json.dump(rows, open("scientist_results.json", "w"), indent=1)
    print(f"\n{'moves':>6} {'agent':>10} {'concept right':>14} {'door acc':>9} {'door, carrying':>15} {'evidence*':>10}")
    for n in CHECKPOINTS:
        for p in ("random", "scientist"):
            rs = [r for r in rows if r["n"] == n and r["policy"] == p]
            print(f"{n:>6} {p:>10} {sum(r['concept_right'] for r in rs):>11}/{len(rs)} "
                  f"{np.mean([r['door'] for r in rs]):>9.3f} {np.mean([r['door_carrying'] for r in rs]):>15.3f} "
                  f"{np.mean([r['evidence'] for r in rs]):>10.1f}")
    print("* evidence = door attempts while actually carrying a key (the decisive experiment)")


if __name__ == "__main__":
    main()
