"""Goal 2 gate (scripted, no learning): spoon lying along x on the platform. Worm A's sticky last segment rests on the handle end,
worm B (facing the other way) rests its sticky last segment on the bowl (placement disclosed). Each grips, then bends one pitch joint step by step.
Reports spoon handle-end and bowl heights above rest and tilt. Pass: 1 worm tilts > 20 deg; 2 worms lift >= 2 cm within 10 deg."""
import os, sys, numpy as np
os.environ["FLUSH"] = "0"
import mj_spoon as S, mj_bridge as B
X = -1.2
def run(who, sign, kp, spm):
    os.environ["KP"] = str(kp)
    worms = [(5, X - 0.13 - 0.45, 0.0, B.H + 0.035), (5, X + 0.19 + 0.45, 0.0, B.H + 0.035, 180)]
    w = S.make(worms, spm=spm, x=X, y=0.0, yaw=0.0, sticky=True)
    g_h = w.m.geom("handle").id; g_b = w.m.geom("bowl").id
    def ends():
        R = w.d.xmat[w.m.body("spoon").id].reshape(3, 3); c = w.d.xpos[w.m.body("spoon").id]
        a = c + R @ np.array([-0.15, 0, 0]); b = c + R @ np.array([0.19, 0, 0]); return a[2], b[2], np.degrees(np.arctan2(b[2] - a[2], np.hypot(*(b - a)[:2])))
    for _ in range(3): w._run()
    z0a, z0b, _ = ends()
    if "A" in who: w.stick[0][1] = 1
    if "B" in who: w.stick[1][1] = 1
    for _ in range(3): w._run()
    for step in range(2):                         # A bends joint 2 (pitch, lifts its last two segments); B bends joint 0 (pitch)
        if "A" in who: w.act(0, 2, sign)
        if "B" in who: w.act(1, 2, sign * int(os.environ.get("BS", 1)))
        for _ in range(2): w._run()
    za, zb, tilt = ends()
    return round((za - z0a) * 100, 1), round((zb - z0b) * 100, 1), round(tilt, 1)
for kp in (1.5, 5):
    for sign in (1, -1):
        for who in ("A", "B", "AB"):
            r = run(who, sign, kp, float(os.environ.get("SPM", 0.05))); print(f"kp {kp} sign {sign:+d} {who:2s}: handle +{r[0]} cm, bowl +{r[1]} cm, tilt {r[2]} deg", flush=True)
