"""From metres to the sheet. A map of that time gives room to what matters, so the
scale changes from place to place, but smoothly and never folding over. What is
used is a net of points an even step apart, straight between them, and the same
net goes into the file for the game."""
import numpy as np


class Bend:
    """A net over the land: at east0+i*step and north0+j*step it lies at net[j][i]."""

    def __init__(self, east0, north0, step, net):
        self.east0, self.north0, self.step = float(east0), float(north0), float(step)
        self.net = np.asarray(net, float)

    def __call__(self, points):
        p = np.asarray(points, float)
        q = p.reshape(-1, 2)
        high, wide = self.net.shape[:2]
        u = np.clip((q[:, 0]-self.east0)/self.step, 0., wide-1.0001)
        v = np.clip((q[:, 1]-self.north0)/self.step, 0., high-1.0001)
        i, j = u.astype(int), v.astype(int)
        f, g = (u-i)[:, None], (v-j)[:, None]
        n = self.net
        out = (n[j, i]*(1-f)+n[j, i+1]*f)*(1-g)+(n[j+1, i]*(1-f)+n[j+1, i+1]*f)*g
        return out.reshape(p.shape)

    def scale(self, point):
        """Pixels for a metre there."""
        a, b, c = self(np.array([point, (point[0]+4., point[1]), (point[0], point[1]+4.)], float))
        return float(np.sqrt(np.hypot(*(b-a))*np.hypot(*(c-a)))/4.)

    def back(self, pixels, turns=24):
        """The points of the land that lie at some pixels."""
        z = np.asarray(pixels, float)
        q = z.reshape(-1, 2)
        low = np.array([self.east0, self.north0])+.01
        top = low+self.step*(np.array(self.net.shape[1::-1])-1)-.02
        p = np.tile(.5*(low+top), (len(q), 1))
        for _ in range(turns):
            f = self(p)-q
            a = (self(np.clip(p+(1., 0.), low, top))-self(np.clip(p-(1., 0.), low, top)))/2.
            b = (self(np.clip(p+(0., 1.), low, top))-self(np.clip(p-(0., 1.), low, top)))/2.
            det = a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]
            det = np.where(abs(det) < 1e-4, -1e-4, det)
            p = np.clip(p-np.stack([b[:, 1]*f[:, 0]-b[:, 0]*f[:, 1], a[:, 0]*f[:, 1]-a[:, 1]*f[:, 0]], 1)/det[:, None], low, top)
        return p.reshape(z.shape)

    def folds(self):
        """How many cells of the net are turned over. It has to be none."""
        a, b = np.diff(self.net, axis=1)[:-1], np.diff(self.net, axis=0)[:, :-1]
        c, d = np.diff(self.net, axis=1)[1:], np.diff(self.net, axis=0)[:, 1:]
        turn = lambda u, v: u[..., 0]*v[..., 1]-u[..., 1]*v[..., 0]
        return int(sum((turn(u, v) >= 0.).sum() for u, v in ((a, b), (a, d), (c, b), (c, d))))

    def grid(self, shift, low, top, move=(0, 0)):
        """A part of the net in the metres of one place, as the game reads it: rows from
        the south to the north, each from the west to the east. The points are those
        of the net itself, so that the game finds exactly what was drawn. `shift` leads
        from the place to the net and `move` from the drawing to the picture."""
        o = np.array([self.east0, self.north0])
        a = np.maximum(np.floor((np.array(low)+shift-o)/self.step), 0).astype(int)
        b = np.minimum(np.ceil((np.array(top)+shift-o)/self.step), np.array(self.net.shape[1::-1])-1).astype(int)
        part = self.net[a[1]:b[1]+1, a[0]:b[0]+1]+np.array(move)
        return dict(lower=[round(float(v), 3) for v in o+a*self.step-shift], step=[self.step, self.step], count=[int(v) for v in b-a+1],
                    points=[[round(float(v), 2) for v in q] for q in part.reshape(-1, 2)])


def place(grid, points):
    """Where points of a place lie, worked out from its grid alone."""
    n = np.array(grid['points']).reshape(grid['count'][1], grid['count'][0], 2)
    p = (np.asarray(points, float).reshape(-1, 2)-grid['lower'])/grid['step']
    i = np.clip(np.floor(p).astype(int), 0, np.array(grid['count'])-2)
    f, g = (p-i).T[..., None]
    i, j = i.T
    return (n[j, i]*(1-f)+n[j, i+1]*f)*(1-g)+(n[j+1, i]*(1-f)+n[j+1, i+1]*f)*g


def slopes(knots, at):
    """The height of a line whose slope is given at some points, from nothing on."""
    x, s = np.array(sorted(knots)).T
    fine = np.arange(x[0], x[-1]+1., 1.)
    t = np.interp(fine, x, s)
    t = np.convolve(np.pad(t, 60, 'edge'), np.ones(121)/121, 'valid')
    return np.interp(at, fine, np.concatenate([[0.], np.cumsum(.5*(t[1:]+t[:-1]))])), np.interp(at, fine, t)


def shaken(net, seed, much=9., long=9.):
    """The same net with the small faults of somebody who had no survey."""
    from scipy.ndimage import gaussian_filter
    rng = np.random.default_rng(seed)
    for axis in (0, 1):
        n = gaussian_filter(rng.normal(size=net.shape[:2]), long, mode='nearest')
        net[..., axis] += much*n/n.std()
    return net
