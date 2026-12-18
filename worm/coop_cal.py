import sys, numpy as np, coop2 as K
from multiprocessing import Pool
FR = [0.01, 0.03, 0.1, 0.3]
def go(seed):
    w = K.make(seed)
    return seed, [K.trial([w, w], [-0.0001, 0.0001], f, [1, 0], steps=200) for f in FR]
if __name__ == "__main__":
    with Pool(6) as p:
        for seed, r in p.map(go, range(6)):
            print(f"worm {seed}: block pushed alone at friction {FR}: {np.round(r, 2).tolist()}", flush=True)
