import json
import re
import numpy as np

rows = json.load(open("e3b_results.json"))
VERTS = {"triangle": 3, "square": 4, "pentagon": 5, "hexagon": 6, "octagon": 8}
SMOOTH = {"disk": "rebit"}


def k_of(name):
    m = re.match(r"(classical|polytope)\((?:\d+,)?(\d+)\)", name)
    return int(m.group(2)) if m else None


def ok_choice(w, c):
    return c == SMOOTH[w] if w in SMOOTH else k_of(c) == VERTS[w]


def ok_readout(w, r):
    """Largest 2-D polytope hypothesis, cleaned up: how many real corners did it find?"""
    if w in SMOOTH:
        return r["chosen"] == "rebit" or r["results"]["polytope(3,12)"]["eff_vertices"] >= 8
    return r["results"]["polytope(3,12)"]["eff_vertices"] == VERTS[w]


worlds = ["triangle", "square", "pentagon", "hexagon", "octagon", "disk"]
print(f"{'world':>9} | {'passive: best / 1-SE / readout / error':^40} | {'curious: best / 1-SE / readout / error':^40}")
tot = {s: [[], [], [], []] for s in ("passive", "curious")}
for w in worlds:
    line = f"{w:>9} |"
    for s in ("passive", "curious"):
        rs = [r for r in rows if r["world"] == w and r["strategy"] == s]
        a = np.mean([ok_choice(w, r["chosen"]) for r in rs])
        b = np.mean([ok_choice(w, r["chosen_1se"]) for r in rs])
        c = np.mean([ok_readout(w, r) for r in rs])
        e = np.mean([r["results"][r["chosen"]]["hidden_mae"] for r in rs])
        for lst, v in zip(tot[s], (a, b, c, e)):
            lst.append(v)
        corners = [r["results"]["polytope(3,12)"]["eff_vertices"] for r in rs]
        line += f" {a * 100:>5.0f}% {b * 100:>5.0f}% {c * 100:>5.0f}% {e:.4f} corners{corners} |"
    print(line)
print(f"{'MEAN':>9} |" + "".join(
    f" {np.mean(t[0]) * 100:>5.0f}% {np.mean(t[1]) * 100:>5.0f}% {np.mean(t[2]) * 100:>5.0f}% {np.mean(t[3]):.4f}{'':>17} |"
    for t in tot.values()))
