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
import os
import sys
from collections import deque
from multiprocessing import Pool
import numpy as np
import concept as C
from curious_concepts import Mind, sparse_world, CHECKPOINTS


def rivals(data, top=5, diverse=False, forced=False, banned=frozenset()):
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
                       for law_err in [min(C.law_errors(Xh[:, list(laws[j][0]) + [c]], Y[:, j])[0] for c in range(D, D + C.hw()))])
            if gain > 0 and (inc, dec) not in banned:
                screened.append((gain, inc, dec, h))
    screened.sort(key=lambda c: c[0], reverse=True)
    if diverse:                                   # at most one rival per triggering event
        seen_inc, uniq = set(), []
        for c in screened:
            if c[1] not in seen_inc:
                seen_inc.add(c[1]); uniq.append(c)
        screened = uniq
    cands = [dict(inc=None, dec=None, laws={j: laws[j] for j in failing},
                  bits=C.dl_bits([laws[j] for j in failing], n, D))]          # "no hidden concept"
    for gain, inc, dec, h in screened[:top]:
        Xh = np.concatenate([X, C.hidden_cols(h)], 1)
        cl = {j: (occam_forced(Xh, Y[:, j], tuple(range(D, D + C.hw()))) if forced else C.occam(Xh, Y[:, j])) for j in failing}
        bits = C.dl_bits(cl.values(), n, D + C.hw()) + 2 * math.log2(len(seen) + 1) + 1
        cands.append(dict(inc=inc, dec=dec, laws=cl, bits=bits))
    for c in cands:
        c["errs"] = sum(l[1] for l in c["laws"].values())
    b0 = min(c["bits"] for c in cands)
    for c in cands:
        c["w"] = 2.0 ** -(c["bits"] - b0)
    z = sum(c["w"] for c in cands)
    for c in cands:
        c["w"] /= z
    return cands


def variant_rivals(data, learner, banned=frozenset(), window=20.0):
    """Rivals that share the learner's trigger event but differ in what resets h (incl. never).
    First entry = the variant equal to the learner's own concept (if it survives)."""
    c = learner.concept
    if not c:
        return []
    X, Y, event, first = C.featurize(data)
    n, D = len(X), X.shape[1]
    seen = sorted(set(event.tolist()))
    outs = [j for j, (S, _, _) in learner.laws.items() if any(k >= D for k in S)] or list(learner.laws)
    cands = []
    for dec in [None] + seen:
        if dec == c["inc"] or (c["inc"], dec) in banned:
            continue
        h = C.run_hidden(event, first, c["inc"], dec, 2)
        Xh = np.concatenate([X, C.hidden_cols(h)], 1)
        cl = {j: occam_forced(Xh, Y[:, j], tuple(range(D, D + C.hw()))) for j in outs}
        bits = C.dl_bits(cl.values(), n, D + C.hw()) + 2 * math.log2(len(seen) + 1) + 1
        cands.append(dict(inc=c["inc"], dec=dec, laws=cl, bits=bits, errs=sum(l[1] for l in cl.values())))
    if not cands:
        return []
    e0 = min(x["errs"] for x in cands)
    b0 = min(x["bits"] for x in cands if x["errs"] == e0)
    cands = [x for x in cands if x["errs"] == e0 and x["bits"] <= b0 + window]
    cands.sort(key=lambda x: (x["dec"] != c["dec"], x["bits"]))
    for x in cands:
        x["w"] = 1.0 / len(cands)
    return cands


def occam_forced(Xh, y, forced, K=3):
    """Like C.occam, but the law must use one of the `forced` columns: a rival hypothesis
    'the hidden variable matters' must actually use the hidden variable."""
    import itertools
    D = Xh.shape[1]
    vis = [c for c in range(D) if c not in forced]
    best = None
    for size in range(K):
        exact = []
        for f in forced:
            for S0 in itertools.combinations(vis, size):
                Sx = tuple(sorted(S0 + (f,)))
                err, table = C.law_errors(Xh[:, Sx], y)
                if best is None or err < best[1]:
                    best = (Sx, err, table)
                if err == 0:
                    exact.append((len(table), Sx, table))
        if exact:
            _, Sx, table = min(exact, key=lambda e: e[0])
            return (Sx, 0, table)
    return best


def rival_step(c, h, event):
    if c["inc"] is None:
        return 0
    if event == c["inc"]:
        return 1
    if c["dec"] is not None and event == c["dec"]:
        return 0
    return h


def predict(c, g, h, a):
    """A rival's predicted outcome (tuple over its laws) for action a, or None if it has no opinion."""
    x = C.encode(g, a)
    xf = np.concatenate([x, C.hidden_cols(np.array([h]))[0]]) if c["inc"] is not None else x
    pred = []
    for j, (S, _, table) in sorted(c["laws"].items()):
        k = int(xf[list(S)] @ (128 ** np.arange(len(S)))) if S else 0
        if k not in table:
            return None
        pred.append(table[k])
    return tuple(pred)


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


def plan_test(mind, cands, g, hs, rng, max_nodes=600, threshold=0.1, imagine_rival=None):
    if max_nodes is None:
        max_nodes = 600
    """Search imagination for the nearest action the rivals disagree about."""
    queue, seen, nodes = deque([(g, tuple(hs), [])]), {(g.tobytes(), tuple(hs))}, 0
    while queue and nodes < max_nodes:
        s, hv, path = queue.popleft()
        nodes += 1
        for a in rng.permutation(4):
            if disagreement(cands, s, hv, int(a)) > threshold:
                return path + [int(a)]
        for a in rng.permutation(4):
            nxt = mind.imagine(s, 0 if imagine_rival is None else hv[imagine_rival], int(a))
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


def plan_door(mind, g, rng, max_nodes=3000, target=None):
    """Control: shortest imagined path to facing an object of type `target` (default DOOR).
    No hypotheses involved."""
    target = C.DOOR if target is None else target
    queue, seen, nodes = deque([(g, [])]), {g.tobytes()}, 0
    while queue and nodes < max_nodes:
        s, path = queue.popleft()
        nodes += 1
        for a in rng.permutation(4):
            if C.encode(s, int(a))[C.AHEAD1] == target:
                return path + [int(a)]
        for a in rng.permutation(4):
            nxt = mind.imagine(s, 0, int(a))
            if nxt is not None and nxt[0].tobytes() not in seen:
                seen.add(nxt[0].tobytes())
                queue.append((nxt[0], path + [int(a)]))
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
    world_rng = np.random.default_rng(seed + 10_000)   # same worlds for every arm
    import why_wrong as W
    test, decisive_mask, door_mask = W.decisive_test()
    carry_mask = door_mask & np.array([d["has_key"] >= C.NEED for d in test])
    data, g, hk, t, ep = [], sparse_world(world_rng), 0, 0, 0
    mind, cands, hs, plan, rows, evidence, tests_run = None, [], [], [], [], 0, 0
    plan_fail, stale, prev_w = 0, 0, None
    sci = policy in ("scientist", "scientist2", "scientist3", "scientist4")
    cooldown = 0
    banned, final_preds = set(), None
    ends = dict(A_decisive=0, B_undecisive=0, C_refit=0, D_episode=0, E_used_up=0)
    used_up = False
    refits = refit_points(CHECKPOINTS[-1])
    for n in range(1, CHECKPOINTS[-1] + 1):
        if t == 100:
            if plan:
                ends["D_episode"] += 1
            g, hk, t, ep, plan = sparse_world(world_rng), 0, 0, ep + 1, []
            used_up = False
            hs = [0] * len(cands)
        a = None
        cooldown -= 1
        if policy in ("doorseek", "typeseek") and mind is not None and cooldown <= 0 and rng.random() > 0.3:
            if not plan:
                target = C.DOOR
                if policy == "typeseek":          # no built-in knowledge: any object type present
                    present = [o for o in (C.BOX, C.GEM, C.HOLE, C.KEY, C.DOOR) if (g == o).any()]
                    target = int(rng.choice(present)) if present else None
                plan = (plan_door(mind, g, rng, target=target) if target is not None else None) or []
                tests_run += bool(plan)
                plan_fail += not plan
                cooldown = 20
            if plan:
                a = plan.pop(0)
                if not plan:
                    tgt0 = g[tuple(np.add(C.find_agent(g), C.DIRS[a]))]
                    ends["A_decisive" if (tgt0 == C.DOOR and hk >= C.NEED) else "B_undecisive"] += 1
                    ends["E_used_up"] += int(tgt0 == C.DOOR and used_up)
        if sci and cands and len(cands) > 1 and rng.random() > 0.3 and cooldown <= 0:
            if not plan:
                plan = plan_test(mind, cands, g, hs, rng,
                                 max_nodes=3000 if policy != "scientist" else None,
                                 threshold=1e-6 if policy in ("scientist3", "scientist4") else 0.1,
                                 imagine_rival=0 if policy == "scientist4" else None) or []
                tests_run += bool(plan)
                plan_fail += not plan
                if not plan and policy in ("scientist3", "scientist4"):
                    cooldown = 20                 # no test reachable here: wander a while
            if plan:
                a = plan.pop(0)
                if not plan and policy in ("scientist3", "scientist4") and not os.environ.get("NO_REFUTE"):
                    final_preds = [((c["inc"], c["dec"]), sorted(c["laws"]), predict(c, g, h, a))
                                   for c, h in zip(cands, hs)]
                    if os.environ.get("AUDIT"):        # replay each rival's h over this episode from scratch
                        audit_ctx = []
                        for c, h in zip(cands, hs):
                            hr = 0
                            for d in data[len(data) - t:]:
                                xx = C.encode(d["g"], d["a"])
                                e2 = xx[C.AHEAD1] * C.T + np.rot90(C.window(d["g2"], C.find_agent(d["g"])), d["a"]).ravel()[C.AHEAD1]
                                hr = rival_step(c, hr, e2)
                            audit_ctx.append((h, hr))
                if not plan:                     # test finished: was it the decisive one?
                    tgt0 = g[tuple(np.add(C.find_agent(g), C.DIRS[a]))]
                    ends["A_decisive" if (tgt0 == C.DOOR and hk >= C.NEED) else "B_undecisive"] += 1
                    ends["E_used_up"] += int(tgt0 == C.DOOR and used_up)
                    ends.setdefault("targets", {})
                    key = f"{C.NAMES[tgt0]}|key={hk}|rivals=" + "/".join(
                        (C.describe_event(c['inc']).split('->')[0] if c['inc'] is not None else 'none') for c in cands)
                    ends["targets"][key] = ends["targets"].get(key, 0) + 1
        if a is None:
            a = int(rng.integers(4))
        g2, hk2 = C.step(g, hk, a)
        if final_preds is not None:              # a test's outcome refutes rivals that got it wrong
            outw = np.rot90(C.window(g2, C.find_agent(g)), a).ravel()
            # A rival is refuted only if it got the outcome wrong while some other rival got it right:
            # then the miss is due to its hidden-variable story. If every rival is wrong, the miss is
            # ordinary ignorance of visible physics (thin law tables), which refutes nobody.
            someone_right = any(p is not None and tuple(int(outw[j]) for j in js) == p for _, js, p in final_preds)
            for i_r, (rid, js, p) in enumerate(final_preds):
                if someone_right and p is not None and tuple(int(outw[j]) for j in js) != p and rid != (None, None):
                    banned.add(rid)
                    if os.environ.get("AUDIT"):
                        ends.setdefault("audit", []).append(dict(
                            n=n, rival=[C.describe_event(rid[0]), C.describe_event(rid[1])],
                            true_banned=bool(rid == (C.KEY * C.T + C.AGENT, C.DOOR * C.T + C.AGENT)),
                            pred=list(p), observed=[int(outw[j]) for j in js],
                            h_used=int(audit_ctx[i_r][0]), h_replay=int(audit_ctx[i_r][1]), true_has_key=int(hk)))
            final_preds = None
            # drop refuted rivals right away, not at the next refit
            keep = [i for i, c in enumerate(cands) if (c["inc"], c["dec"]) not in banned]
            if len(keep) < len(cands):
                cands, hs = [cands[i] for i in keep], [hs[i] for i in keep]
                if len(cands) < 2:
                    cands, hs = [], []
                else:
                    z = sum(c["w"] for c in cands) or 1.0
                    for c in cands:
                        c["w"] = c["w"] / z if z else 1.0 / len(cands)
                plan = []
        tgt = g[tuple(np.add(C.find_agent(g), C.DIRS[a]))]
        evidence += int(tgt == C.DOOR and hk >= C.NEED)
        data.append(dict(g=g, a=a, g2=g2, ep=ep, t=t, has_key=hk))
        x = C.encode(g, a)
        ev = x[C.AHEAD1] * C.T + np.rot90(C.window(g2, C.find_agent(g)), a).ravel()[C.AHEAD1]
        hs = [rival_step(c, h, ev) for c, h in zip(cands, hs)]
        used_up = used_up or bool(tgt == C.DOOR and hk >= 1)   # a key has been used up this episode
        g, hk, t = g2, hk2, t + 1
        if n in refits:
            lr = C.Learner("inventor").fit(data)
            mind = Mind(lr, data)
            if policy == "scientist":
                cands = rivals(data)
                if cands and max(c["w"] for c in cands) > 0.95:
                    cands = []                  # question settled: stop experimenting
            elif policy == "scientist4":
                cands = variant_rivals(data, lr, frozenset(banned))
                if len(cands) < 2:
                    cands = []
            elif policy == "scientist3":
                # bold curiosity: test while the question is not decisively settled,
                # i.e. while some rival is within 20 bits (1e6 : 1 odds) of the leader
                # Curiosity weighs rivals by EVIDENCE only (exceptions, log2 n bits each),
                # not by the simplicity prior: a rare anomaly is worth checking even if the
                # simpler story still wins on belief. Settled = the belief leader is also the
                # evidence leader and wins by >= 20 bits.
                cands = rivals(data, diverse=True, forced=True, banned=frozenset(banned))
                if len(cands) > 1:
                    bpe = math.log2(len(data))
                    belief = min(cands, key=lambda c: c["bits"])
                    evid = min(cands, key=lambda c: (c["errs"], c["bits"]))
                    gap = sorted(c["bits"] for c in cands)[1] - belief["bits"]
                    if belief is evid and gap >= 20:
                        cands = []
                    else:
                        e0 = min(c["errs"] for c in cands)
                        for c in cands:
                            c["w"] = 2.0 ** -((c["errs"] - e0) * bpe)
                        z = sum(c["w"] for c in cands)
                        for c in cands:
                            c["w"] /= z
                else:
                    cands = []
            elif policy == "scientist2":
                # keep testing until tests stop teaching: 3 refits in a row with the same leader
                # and no weight moving by more than 0.05
                cands = rivals(data, diverse=True)
                if cands:
                    w = {c["inc"]: c["w"] for c in cands}
                    lead = max(w, key=w.get)
                    if prev_w is not None and lead == prev_w[0] and all(
                            abs(w.get(k, 0) - prev_w[1].get(k, 0)) <= 0.05 for k in set(w) | set(prev_w[1])):
                        stale += 1
                    else:
                        stale = 0
                    prev_w = (lead, w)
                    if stale >= 3:
                        cands = []
            if policy == "scientist2" or (sci and not os.environ.get("OLD_REPLAY")):
                hs = [0] * len(cands)           # replay this episode for every rival
                for d in data[len(data) - t:]:
                    xx = C.encode(d["g"], d["a"])
                    e2 = xx[C.AHEAD1] * C.T + np.rot90(C.window(d["g2"], C.find_agent(d["g"])), d["a"]).ravel()[C.AHEAD1]
                    hs = [rival_step(c, h, e2) for c, h in zip(cands, hs)]
            if plan:
                ends["C_refit"] += 1
            plan = []
        if n in CHECKPOINTS:
            ok = mind.lr.evaluate(test)
            c = mind.concept
            right = bool(c and c["inc"] == C.KEY * C.T + C.AGENT and c["dec"] == C.DOOR * C.T + C.AGENT)
            rows.append(dict(policy=policy, seed=seed, n=n, concept_right=right, concept=mind.lr.concept_text(),
                             door=float(ok[door_mask].mean()), door_carrying=float(ok[carry_mask].mean()),
                             decisive=float(ok[decisive_mask].mean()),
                             evidence=evidence, tests=tests_run, plan_fail=plan_fail, refuted=len(banned), **ends))
            print(json.dumps(rows[-1]), flush=True)
    return rows


def main():
    seed0 = int(os.environ.get("SEED0", 0))
    seeds = range(seed0, seed0 + (int(sys.argv[1]) if len(sys.argv) > 1 else 3))
    arms = tuple(sys.argv[2].split(",")) if len(sys.argv) > 2 else ("random", "scientist", "scientist2")
    jobs = [(p, s) for s in seeds for p in arms]
    with Pool(min(int(sys.argv[3]) if len(sys.argv) > 3 else 10, len(jobs))) as pool:
        rows = [r for rs in pool.map(run, jobs) for r in rs]
    json.dump(rows, open(sys.argv[4] if len(sys.argv) > 4 else "scientist2_results.json", "w"), indent=1)
    print(f"\n{'moves':>6} {'agent':>10} {'concept right':>14} {'door acc':>9} {'door, carrying':>15} {'evidence*':>10} {'tests':>6} {'no-plan':>8} {'decisive':>9}")
    for n in CHECKPOINTS:
        for p in arms:
            rs = [r for r in rows if r["n"] == n and r["policy"] == p]
            print(f"{n:>6} {p:>10} {sum(r['concept_right'] for r in rs):>11}/{len(rs)} "
                  f"{np.mean([r['door'] for r in rs]):>9.3f} {np.mean([r['door_carrying'] for r in rs]):>15.3f} "
                  f"{np.mean([r['evidence'] for r in rs]):>10.1f} {np.mean([r['tests'] for r in rs]):>6.1f} "
                  f"{np.mean([r['plan_fail'] for r in rs]):>8.1f} {np.mean([r['decisive'] for r in rs]):>9.3f}")
    print("Per seed at 1000 / 2000 moves (concept right):")
    for s in seeds:
        print(f"  seed {s}: " + "  ".join(
            p + "=" + "".join("Y" if r["concept_right"] else "." for r in rows if r["policy"] == p and r["seed"] == s and r["n"] >= 1000)
            for p in arms))
    print("* evidence = door attempts while actually carrying a key (the decisive experiment)")


if __name__ == "__main__":
    main()
