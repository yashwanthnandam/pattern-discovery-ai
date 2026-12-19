"""Step 3 gate (scripted): four heterogeneous worms lift the tray with the right-way plan (tray_gate_n.lift moves), keep the rear,
then each worm runs a crawl wave (random from the carry wave generator) on j0/j1/j3 for ROUNDS rounds. Carried = tray centre moved
>= 6 cm toward +x, all rims >= 2 cm up and tilt < 10 deg at the end. Also reports one-worm-crawling (worm 0 behind, others hold)."""
import os, numpy as np
os.environ.setdefault("TRN", "4"); os.environ.setdefault("TRR", "0.18"); os.environ.setdefault("TRG", "0.15")
from multiprocessing import Pool
import tray_gate as T, tray_gate_n as TN
ROUNDS = int(os.environ.get("ROUNDS", 72))
def wave(rng): return dict(js=[j for j in (0, 1, 3) if rng.random() < 0.6] or [0], A=int(rng.integers(1, 3)), P=int(rng.integers(2, 7)), ph=float(rng.uniform(0, 2 * np.pi)))
def tgt(wv, j, t): return int(np.clip(round(wv["A"] * np.sin(2 * np.pi * t / wv["P"] + wv["ph"] * (1 + j))), -2, 2))
def run(a):
    seed, who = a; rng = np.random.default_rng(seed); wv = [wave(rng) for _ in range(T.NW)]; w = TN.make(0.1)
    for k in range(T.NW): w.stick[k][1] = 1
    w._run()
    for st in range(2):
        for k in range(T.NW): w.angles[k][2] = int((-st - 1) * np.sign(TN.GEAR.get(k, 1.0)))
        w._run(); w._run()
    w._run(); c1 = w.d.xpos[w.m.body("tray").id].copy()
    for t in range(ROUNDS):
        for k in (range(T.NW) if who == "all" else [0, 2] if who == "axis" else [] if who == "hold" else [who]):
            for j in wv[k]["js"]: w.angles[k][j] = tgt(wv[k], j, t)
        w._run()
    l, tl = T.score(w); c2 = w.d.xpos[w.m.body("tray").id]; d = (c2 - c1) * 100
    return bool(d[0] >= 6 and T.ok(l, tl)), round(d[0], 1), round(d[1], 1), round(float(l.min()), 1), round(tl, 1)
if __name__ == "__main__":
    print("worm 0 sits at", T.PH[0], "deg", flush=True)
    with Pool(8) as p:
        for who in os.environ.get("WHO", "all,0").split(","):
            who = int(who) if who.isdigit() else who
            r = p.map(run, [(s, who) for s in range(int(os.environ.get("NC", 96)))])
            print(f"crawling={who}: carried >=6 cm level {sum(x[0] for x in r)}/{len(r)}; still level {sum(x[3] >= 2 and x[4] < 10 for x in r)}; best dx {sorted([x[1] for x in r])[-5:]}; |dy| max {max(abs(x[2]) for x in r)}", flush=True)
