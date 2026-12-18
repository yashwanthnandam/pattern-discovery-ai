import os; os.environ["CURIOUS"] = "1"
import numpy as np, discover_law as D, linked as Lk
hand, solo = [], []
for seed in range(int(os.environ.get("S0", 200)), int(os.environ.get("S0", 200)) + 8):
    recs = D.babble(seed, int(os.environ.get("B", 5000)))
    hand.append(D.drive(D.policy(recs, [(0, 1, 2), (3,)]), seed, 200, 99))
    solo.append(Lk.run(seed, int(os.environ.get("B", 5000)))["a"])
print(f"hand-written law (own3 + p0), 5000 babble: {np.mean(hand):.2f} {np.round(hand,1).tolist()}")
print(f"solo gaits: {np.mean(solo):.2f} {np.round(solo,1).tolist()}")
