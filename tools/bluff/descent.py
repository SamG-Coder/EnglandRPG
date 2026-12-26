"""The way from the edge of the spur down to the river. People have trodden it
to and fro across the slope, as steep as one still walks with ease, and dug it a
little into the hill. It is found on the slope itself, so it fits whatever the
slope is."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
from weather import smooth  # noqa: E402

GRADE = .37                     # how much it falls on each metre of its length
WIDE = (-9.5, 10.)              # it turns when it has come so far to either side
# Through the widest gap between the trunks of the photograph it goes straight down.
GAP = np.array([(-1.42, 6.2), (-1.50, 7.4), (-1.52, 8.8), (-1.32, 10.2), (-1.12, 11.2), (-.55, 12.5), (.35, 13.3)])
HALF, BANK = .52, 1.15          # half its width, and how far its cut goes up and down the hill


def find(height, level):
    """Steps along the slope, a hand at a time: across it, and so much down that
    it falls as steeply as it should."""
    step, side, legs = .1, 1., []
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(GAP, axis=0), axis=1))]
    leg = list(np.stack([np.interp(np.arange(0., s[-1], step), s, GAP[:, k]) for k in (0, 1)], 1))
    at = leg[-1].copy()
    slope = lambda p: np.array([(height(p[0]+a, p[1]+b)-height(p[0]-a, p[1]-b))/2.4 for a, b in ((1.2, 0.), (0., 1.2))])
    for _ in range(4000):
        g = slope(at)
        steep = np.hypot(*g)
        down = -g/max(steep, 1.e-6)
        ahead = np.array([-down[1], down[0]])*-side
        falls = min(1., GRADE/max(steep, 1.e-6))
        if height(*at) < level+.9:
            falls = 1.
        way = down*falls+ahead*np.sqrt(1.-falls*falls)
        at = at+step*way
        leg.append(at.copy())
        if height(*at) < level+.05:
            break
        if (at[0] > WIDE[1] and side > 0.) or (at[0] < WIDE[0] and side < 0.):
            side = -side
            legs.append(np.array(leg))
            leg = [at.copy()]
    legs.append(np.array(leg))
    return legs


def line(height, level):
    """Its middle in points half a metre apart, with rounded bends: east, north,
    up, and the leg to which each belongs."""
    from scipy.ndimage import gaussian_filter1d
    legs = find(height, level)
    p = np.concatenate([legs[0]]+[q[1:] for q in legs[1:]])
    which = np.concatenate([np.full(len(q)-(k > 0), k) for k, q in enumerate(legs)])
    p = gaussian_filter1d(p, 8., axis=0, mode='nearest')
    z = height(p[:, 0], p[:, 1])
    # Even, and never up again.
    z = gaussian_filter1d(np.minimum.accumulate(gaussian_filter1d(z, 25., mode='nearest')), 12., mode='nearest')
    # Where it leaves the edge it lies as the ground does.
    s = np.arange(len(z))*.1
    own = height(p[:, 0], p[:, 1])
    z = own+(z-own)*smooth(s/3.)*smooth((s[-1]-s)/2.5)
    k = np.unique(np.r_[np.arange(0, len(p), 5), len(p)-1])
    return np.column_stack([p, z])[k], which[k]


class Way:
    def __init__(self, height, level):
        self.points, which = line(height, level)
        self.legs = [self.points[max(0, a-1):b+1] for a, b in ((np.flatnonzero(which == k)[0], np.flatnonzero(which == k)[-1]+1) for k in range(which[-1]+1))]
        self.box = self.points[:, :2].min(0)-2., self.points[:, :2].max(0)+2.

    def lies(self, x, y):
        """How much of each place belongs to it, how high it lies there, and how
        far away its middle is."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        share, high, far = np.zeros(x.shape), np.zeros(x.shape), np.full(x.shape, 9.)
        on = (x > self.box[0][0]) & (x < self.box[1][0]) & (y > self.box[0][1]) & (y < self.box[1][1])
        if not on.any():
            return share, high, far
        p = np.stack([x[on], y[on]], 1)
        left, total, lifted, near = np.ones(len(p)), np.zeros(len(p)), np.zeros(len(p)), np.full(len(p), 9.)
        for leg in self.legs:
            lo, hi = leg[:, :2].min(0)-1.8, leg[:, :2].max(0)+1.8
            k = np.flatnonzero(((p > lo) & (p < hi)).all(1))
            if not len(k):
                continue
            q = p[k]
            best, z = np.full(len(k), 81.), np.zeros(len(k))
            for a, b in zip(leg[:-1], leg[1:]):
                d = (b-a)[:2]
                t = np.clip((q-a[:2])@d/max(d@d, 1e-9), 0., 1.)
                r = ((q-a[:2]-t[:, None]*d)**2).sum(1)
                less = r < best
                best[less], z[less] = r[less], a[2]+t[less]*(b[2]-a[2])
            r = np.sqrt(best)
            w = smooth((HALF+BANK-r)/BANK)
            left[k] *= 1.-w
            total[k] += w*w
            lifted[k] += w*w*z
            near[k] = np.minimum(near[k], r)
        share[on], far[on] = 1.-left, near
        high[on] = lifted/np.maximum(total, 1.e-9)
        return share, high, far


def steps():
    """Points for whoever goes down along it, as the game's test wants them."""
    import spur
    return ' '.join(f'{x:.2f},{y:.2f}' for x, y, _ in spur.WAY.points[::4])


if __name__ == '__main__':
    print(steps())
