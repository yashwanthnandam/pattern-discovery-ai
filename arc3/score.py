"""Official-style ARC-AGI-3 efficiency score (RHAE, from the ARC-AGI-3 methodology): per level min(1.15, human/agent actions)^2,
unsolved levels 0, game score = level-index-weighted mean. Human counts from each game's metadata 'baseline_actions'.
NOTE: this is the PUBLIC preview game set run locally, not the hidden test set."""
import glob, json, sys
import numpy as np

def human(game):
    m = json.load(open(glob.glob(f"../benchmarks/arc3_games/{game}/*/metadata.json")[0]))
    return m["baseline_actions"]

def game_score(r):
    h = human(r["game"]); prev = 0; s = []
    for i in range(len(h)):
        if i < len(r["level_at"]):
            a = r["level_at"][i] - prev; prev = r["level_at"][i]
            s.append(min(1.15, h[i] / max(a, 1)) ** 2)
        else:
            s.append(0.0)
    w = np.arange(1, len(h) + 1)
    return float((np.array(s) * w).sum() / w.sum())

if __name__ == "__main__":
    for f in sys.argv[1:]:
        rs = json.load(open(f)); by = {}
        for r in rs:
            by.setdefault(r["agent"], []).append(r)
        for ag, rr in by.items():
            games = sorted({r["game"] for r in rr})
            lv = [np.mean([r["levels"] for r in rr if r["game"] == g]) for g in games]
            sc = [np.mean([game_score(r) for r in rr if r["game"] == g]) for g in games]
            per = [np.mean([r["levels"] for r in rr if r["seed"] == s]) for s in sorted({r["seed"] for r in rr})]
            print(f"{f}: {ag:>7} levels/game {np.mean(lv):.3f} (95% CI over seeds ±{1.96*np.std(per)/np.sqrt(len(per)):.3f}), "
                  f"games with >=1 level {sum(l > 0 for l in lv)}/{len(games)}, efficiency score {100*np.mean(sc):.2f}%")
