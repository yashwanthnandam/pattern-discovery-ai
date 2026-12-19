"""Gate for N heterogeneous worms around the tray (TRN worms at 360/N spacing). Bodies (Director #11): worms 1 and 3 rearing joint
inverted (gear -1); worm 2 weaker (gear 0.7). Scripted: each active worm grips foot 2 and rears the right way. N vs N-1 lifting."""
import os, numpy as np
os.environ.setdefault("TRN", "4"); os.environ.setdefault("TRR", "0.18"); os.environ.setdefault("TRG", "0.15")
import tray_gate as T
GEAR = {1: -1.0, 2: 0.7, 3: -1.0, 5: -1.0, 7: -1.0}   # N=6: worm 5 also inverted; worm 4 normal. N=8: worm 7 inverted, worm 6 normal
def make(trm):
    w = T.make(trm)
    for k, g in GEAR.items():
        if k < T.NW: w.m.actuator_gear[6 * k + 2, 0] = g
    return w
def lift(active, trm):
    w = make(trm)
    for k in active: w.stick[k][1] = 1
    w._run()
    for st in range(2):
        for k in active: w.angles[k][2] = int((-st - 1) * np.sign(GEAR.get(k, 1.0)))
        w._run(); w._run()
    w._run(); w._run(); return T.score(w)
if __name__ == "__main__":
    for trm in [float(x) for x in os.environ.get('GMASS', '0.08,0.11,0.14').split(',')]:
        for active in (list(range(T.NW)), list(range(T.NW - 1))):
            l, t = lift(active, trm); print(f"N={T.NW} tray {trm*1000:.0f} g, {len(active)} lifting: rims {np.round(l, 1)} tilt {t:.1f} level {T.ok(l, t)}", flush=True)
