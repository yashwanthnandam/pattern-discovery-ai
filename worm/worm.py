"""A simulated worm that does not know its own body.
Body: chain of N markers (segment length 1), N-1 joints with discrete angles in {-2..2} x 25 degrees.
Motors are wired to joints in a SCRAMBLED order; marker identities (colours) are shuffled, so the agent knows neither which
marker is the head nor which motor bends which joint, nor that it is a chain.
Locomotion: anisotropic friction (sliding sideways costs much more than sliding along the body, like a snake on scales);
the body translates by the weighted-least-squares solution of the friction balance. Observation: marker positions (+ noise).
Actions: (motor k, +1 or -1)."""
import numpy as np, os
AVG = int(os.environ.get('AVG', 1))   # frames averaged per observation (camera ~30 fps vs ~2 servo moves/s)

STEP = np.deg2rad(25)


class Worm:
    def __init__(self, n=5, seed=0, noise=0.02, ratio=10.0, fail=0.0):
        self.n, self.rng, self.noise, self.ratio, self.fail = n, np.random.default_rng(seed), noise, ratio, fail
        self.motor_to_joint = self.rng.permutation(n - 2)          # hidden wiring (n-2 bendable interior joints)
        self.colour_of_marker = self.rng.permutation(n)            # hidden: which colour sits at which chain position
        self.angles = np.zeros(n - 2, int)
        self.n_motors = n - 2
        self.base, self.heading = np.zeros(2), 0.0
        self.pts = self.shape()

    def shape(self):
        p = [self.base.copy()]; h = self.heading
        for i in range(self.n - 1):
            if i > 0:
                h += self.angles[i - 1] * STEP
            p.append(p[-1] + np.array([np.cos(h), np.sin(h)]))
        if self.n - 1 > 0:
            pass
        return np.array(p)

    def _shape_with(self, angles, base, heading):
        p = [base.copy()]; h = heading
        for i in range(self.n - 1):
            if i > 0:
                h += angles[i - 1] * STEP
            p.append(p[-1] + np.array([np.cos(h), np.sin(h)]))
        return np.array(p)

    def act(self, motor, sign):
        j = self.motor_to_joint[motor]
        new = self.angles.copy()
        if self.rng.random() >= self.fail:                       # servo error: sometimes the command does nothing
            new[j] = np.clip(new[j] + sign, -2, 2)
        old_pts = self._shape_with(self.angles, self.base, self.heading)
        new_pts = self._shape_with(new, self.base, self.heading)
        d = new_pts - old_pts                                        # motion if the body did not slide
        # tangent per point
        t = np.gradient(new_pts, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        nrm = np.stack([-t[:, 1], t[:, 0]], 1)
        # find translation v and rotation w (about the centroid) minimising friction-weighted sliding:
        # point velocity u_k = d_k + v + w * perp(p_k - c);  cost = sum c_t (t.u)^2 + c_n (n.u)^2
        c = new_pts.mean(0); rows, rhs, wts = [], [], []
        for k in range(self.n):
            r = new_pts[k] - c; perp = np.array([-r[1], r[0]])
            for dirv, wgt in ((t[k], 1.0 * self.grip(new_pts[k])), (nrm[k], self.ratio * self.grip(new_pts[k]))):
                rows.append([dirv[0], dirv[1], dirv @ perp]); rhs.append(-(dirv @ d[k])); wts.append(np.sqrt(wgt))
        Aw = np.array(rows) * np.array(wts)[:, None]; bw = np.array(rhs) * np.array(wts)
        vx, vy, om = np.linalg.lstsq(Aw, bw, rcond=None)[0]
        # apply: shape change, then rigid rotation by om about the centroid, then translation
        self.angles = new
        moved = new_pts - c
        R = np.array([[np.cos(om), -np.sin(om)], [np.sin(om), np.cos(om)]])
        moved = moved @ R.T + c + np.array([vx, vy])
        self.base, self.heading = moved[0], self.heading + om
        self.pts = self._shape_with(self.angles, self.base, self.heading)
        return self.observe()

    def grip(self, p):
        """ground support at point p (1 = normal floor); overridden to model a gap"""
        return 1.0

    def observe(self):
        """marker positions indexed by COLOUR (the agent's only view)."""
        obs = np.zeros((self.n, 2))
        for chain_pos, colour in enumerate(self.colour_of_marker):
            obs[colour] = self.pts[chain_pos] + self.rng.normal(0, self.noise, (AVG, 2)).mean(0)   # AVG camera frames averaged
        return obs
