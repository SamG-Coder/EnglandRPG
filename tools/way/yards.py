"""What the people of Stamford Bridge have done to the ground on which they
live: level floors, paths worn through the verges, a green, gardens, the race
of the mill and the weir that sends the river into it."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import land  # noqa: E402
import way  # noqa: E402
from weather import noise, smooth  # noqa: E402

# How far the weir slants: metres up the river for each one away from the mill.
# So the water is led to the wheel, and the wall of stones is longer than the
# river is wide and has less to bear on each metre.
SLANT, MILL_SIDE = .62, 11.6


class Frame:
    """The place of a house: its middle, the way its front looks, how long and
    deep it is, and the height of its floor. Its own axes are x along the front
    and y away from it, so that the front lies at negative y."""

    def __init__(self, name, at, front, long, deep, z=0., margin=.5, back=1e9):
        f = np.asarray(front, float)
        self.name, self.at, self.front = name, np.asarray(at, float), f/np.hypot(*f)
        self.along = np.array([-self.front[1], self.front[0]])
        self.long, self.deep, self.z, self.margin = long, deep, z, margin
        self.back = back             # the ground is made level only as far as this from the middle

    def own(self, x, y):
        """Points of the land in the axes of the house."""
        dx, dy = np.asarray(x, float)-self.at[0], np.asarray(y, float)-self.at[1]
        return dx*self.along[0]+dy*self.along[1], -(dx*self.front[0]+dy*self.front[1])

    def there(self, p):
        """A point of the house on the land."""
        p = np.asarray(p, float)
        return self.at+p[..., :1]*self.along-p[..., 1:2]*self.front

    def turned(self, d):
        d = np.asarray(d, float)
        return d[..., :1]*self.along-d[..., 1:2]*self.front

    def outside(self, x, y):
        """Metres from the walls, less than nought within them."""
        u, v = self.own(x, y)
        u, v = abs(u)-.5*self.long, abs(v)-.5*self.deep
        return np.hypot(np.maximum(u, 0.), np.maximum(v, 0.))+np.minimum(np.maximum(u, v), 0.)

    def near(self, x, y, far):
        """Which points lie so near that they matter."""
        reach = .5*np.hypot(self.long, self.deep)+far
        return np.where((abs(x-self.at[0]) < reach) & (abs(y-self.at[1]) < reach))[0]


class Path:
    """Where people go to a door. It cuts through the verge at an even fall."""

    def __init__(self, points, half=.55, much=1.):
        self.points, self.half, self.much, self.ends = np.asarray(points, float), half, much, None
        self.run = np.concatenate([[0.], np.cumsum(np.hypot(*np.diff(self.points, axis=0).T))])

    def beside(self, x, y):
        """Metres from the middle of the path, and along it."""
        p = np.stack([x, y], 1)
        far, run = np.full(len(p), 1e9), np.zeros(len(p))
        for a, b, r in zip(self.points[:-1], self.points[1:], self.run):
            d = b-a
            t = np.clip((p-a)@d/(d@d), 0., 1.)
            q = np.hypot(*(p-a-t[:, None]*d).T)
            on = q < far
            far[on], run[on] = q[on], r+t[on]*np.hypot(*d)
        return far, run


class Land(land.Land):
    """The land of the way with the yards of the village on it."""

    def __init__(self, york, frames, paths, spots, pit=None):
        self.frames, self.paths, self.spots, self.pit = [], [], [], None
        # where he can go besides the road: middle, the way of its long side, and
        # half of both. A hedge goes round it.
        self.yards = []
        self.banks = None
        super().__init__(york)
        for f in frames:
            u, v = np.meshgrid(np.linspace(-.5, .5, 9)*f.long, np.linspace(-.5, .5, 7)*f.deep)
            z = super().form(*f.there(np.stack([u.ravel(), v.ravel()], 1)).T)['z']
            f.z = f.z or round(float(np.percentile(z, 75))+.05, 3)
        ends = [super(Land, self).form(*p.points[[0, -1]].T)['z'] for p in paths]
        for p, (a, b) in zip(paths, ends):
            # a path to a house ends at the height of its floor
            to = min(frames, key=lambda f: abs(f.outside(*p.points[-1])))
            p.ends = float(a), to.z-.07 if to.outside(*p.points[-1]) < 1.2 else float(b)
        self.frames, self.paths, self.spots, self.pit = list(frames), list(paths), list(spots), pit

    # the weir

    def slanted(self, far, run):
        """Metres along the river as the weir sees them: on the other side of it
        the wall of stones lies farther up."""
        up = self.bridge-np.asarray(run, float)
        off = SLANT*(MILL_SIDE-np.clip(far, -18., MILL_SIDE))
        w = way.WEIR
        a = [w-15., w-6., w+6., w+44.]
        out = np.where(up < w-6.+off, w-15.+(up-w+15.)*9./(9.+off),
                       np.where(up < w+6.+off, up-off, w+6.+(up-w-6.-off)*38./np.maximum(38.-off, 1.)))
        up = np.where((up > a[0]) & (up < a[3]), out, up)
        return self.bridge-up

    def washed(self, x, y, z, far, run, look, on):
        return super().washed(x, y, z, far, self.slanted(far, run), look, on)

    def stands_at(self, far, run):
        """How high the river stands at a point of it."""
        return self.water(self.slanted(far, run))

    # the yards

    def form(self, x, y):
        look = super().form(x, y)
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        z = look['z']
        look['raw'] = z.copy()
        look['garden'], look['floor'] = np.zeros(len(x)), np.zeros(len(x))
        for it in self.spots:
            it(self, x, y, look)
        for f in self.frames:
            on = f.near(x, y, 2.4)
            if len(on):
                out = f.outside(x[on], y[on])
                w = smooth((f.margin+1.3-out)/1.3)*smooth((f.back-f.own(x[on], y[on])[1])/1.2)
                z[on] += w*(f.z-.06-z[on])
                look['free'][on] = np.minimum(look['free'][on], np.maximum(out, 0.))
                look['works'][on] = np.maximum(look['works'][on], out < .4)
                look['floor'][on] = np.maximum(look['floor'][on], out < .4)
                # rain that drips from the thatch keeps a line of earth bare
                look['bare'][on] = np.maximum(look['bare'][on], .9*smooth((.62-abs(out-.45))/.35)*(out < 1.2))
                look['bare'][on] = np.maximum(look['bare'][on], w*(out < .05))
        for p in self.paths:
            on = np.where((abs(x-p.points[:, 0].mean()) < p.run[-1]+3.) & (abs(y-p.points[:, 1].mean()) < p.run[-1]+3.))[0]
            if not len(on):
                continue
            far, run = p.beside(x[on], y[on])
            near = far < p.half+2.6
            on, far, run = on[near], far[near], run[near]
            if not len(on):
                continue
            q = np.stack([x[on], y[on], 0.*far], 1)
            wild = .5*(noise(q, 1.3, 541)-.5)+.22*(noise(q, .45, 542)-.5)
            t = run/p.run[-1]
            level = p.ends[0]+(p.ends[1]-p.ends[0])*smooth(t)
            # where it leaves the road the ground is the road's
            share = smooth((p.half+1.5+.7*wild-far)/1.35)*np.clip(run/1.2, 0., 1.)
            z[on] += share*(level-.05*smooth((p.half-far)/.4)-z[on])
            trod = p.much*smooth((p.half+.75*wild-far)/.45+.5)
            look['bare'][on] = np.maximum(look['bare'][on], trod)
            look['free'][on] = np.minimum(look['free'][on], np.maximum(far-p.half, 0.))
        if self.pit:
            self.pit(self, x, y, look)
        # Where people live the turf ends as raggedly as beside the road.
        on = np.where((look['bare'] > .02) & (abs(look['far']) < 80.))[0]
        look['turf'][on] = np.minimum(look['turf'][on], self.left(np.stack([x[on], y[on], 0.*on], 1), 1.-.97*look['bare'][on]))
        look['turf'][look['floor'] > .5] = 0.
        return look

    def cover(self, x, y, falls=None, look=None):
        """The beds are dark dug earth that has had dung for years."""
        if look is None:
            look = self.form(x, y)
        tone, share, rough, kind = super().cover(x, y, falls, look)
        dug = look['garden']
        on = np.where(dug > .02)[0]
        q = np.stack([x[on], y[on], 0.*x[on]], 1)
        earth = np.array([.150, .112, .076])*np.exp(.5*(noise(q, .7, 741)-.5)+.6*(noise(q, .16, 742)-.5))[:, None]
        tone[on] += (earth-tone[on])*dug[on, None]
        share[on] *= 1.-dug[on]
        kind[on] = np.where(dug[on] > .45, 2, kind[on])
        return tone, share, rough, kind

    def unrolled(self, x, y, step=(.5, .125), reach=26.):
        """The banks of the river are unrolled from its middle, as those of the
        road are from the road. The two cross, so one does not disturb the other."""
        more = super().unrolled(x, y)
        far, run = self.river.near(x, y)
        on = np.where(abs(far) < 60.)[0]
        if not len(on):
            return more
        if self.banks is None:
            s, out = np.arange(0., self.river.metres[-1], step[0]), np.arange(-reach, reach+.01, step[1])
            p, d = self.river.at(s)
            q = p[:, None]+out[None, :, None]*np.stack([-d[:, 1], d[:, 0]], 1)[:, None]
            z = ndimage.gaussian_filter(self.height(q[..., 0], q[..., 1]), (1.2, .9), mode='nearest')
            # What is steeper than this is a wall, and stones stand before it.
            fall = np.clip(np.diff(z, axis=1)/step[1], -2.2, 2.2)
            long = np.concatenate([0.*s[:, None], np.cumsum(np.sqrt(1.+fall**2)-1., 1)*step[1]], 1)
            self.banks = ndimage.gaussian_filter1d(long-long[:, [len(out)//2]], 3., axis=0, mode='nearest')
        rows = [run[on]/step[0], (np.clip(far[on], -reach, reach)+reach)/step[1]]
        # far from the water it has come to rest
        much = ndimage.map_coordinates(self.banks, rows, order=1, mode='nearest')*smooth((60.-abs(far[on]))/30.)
        d = self.river.at(run[on])[1]
        more[on] += np.stack([-d[:, 1], d[:, 0]], 1)*much[:, None]
        return more

    def near(self, x, y):
        d = super().near(x, y)
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        for f in self.frames:
            on = f.near(x, y, 8.)
            if len(on):
                d[on] = np.minimum(d[on], (3.7 if f.back > 1e8 else 2.6)+np.maximum(f.outside(x[on], y[on]), 0.))
        return d


def patch(at, half, along=(1., 0.), much=.8, wet=0., seed=551):
    """A place where people and beasts have worn the grass away: a yard before a
    door, a stand of beasts, the green on a market day."""
    a = np.asarray(along, float)/np.hypot(*along)
    at = np.asarray(at, float)

    def work(self, x, y, look):
        on = np.where((abs(x-at[0]) < 1.6*max(half)) & (abs(y-at[1]) < 1.6*max(half)))[0]
        if not len(on):
            return
        u, v = (x[on]-at[0])*a[0]+(y[on]-at[1])*a[1], -(x[on]-at[0])*a[1]+(y[on]-at[1])*a[0]
        q = np.stack([x[on], y[on], 0.*u], 1)
        r = np.hypot(u/half[0], v/half[1])+.9*(noise(q, 3.4, seed)-.5)+.5*(noise(q, 1.1, seed+1)-.5)
        w = smooth((1.-r)/.45)
        look['bare'][on] = np.maximum(look['bare'][on], much*w*np.clip(.55+1.1*noise(q, .8, seed+2), 0., 1.))
        look['wet'][on] = np.maximum(look['wet'][on], wet*w)
        look['free'][on] = np.minimum(look['free'][on], 3.*np.clip(r-.6, 0., 1.))
    return work


def cleared(at, half, along):
    """Where something heavy lies on the grass, so that no blade comes through it."""
    a = np.asarray(along, float)/np.hypot(*along)

    def work(self, x, y, look):
        u, v = (x-at[0])*a[0]+(y-at[1])*a[1], -(x-at[0])*a[1]+(y-at[1])*a[0]
        on = (abs(u) < half[0]) & (abs(v) < half[1])
        look['bare'][on], look['works'][on], look['free'][on] = 1., 1., 0.
    return work


def beds(at, half, along, seed, many=4):
    """A garden: beds dug with the spade, and trodden ways between them."""
    a = np.asarray(along, float)/np.hypot(*along)
    at = np.asarray(at, float)

    def work(self, x, y, look):
        on = np.where((abs(x-at[0]) < 1.6*max(half)) & (abs(y-at[1]) < 1.6*max(half)))[0]
        if not len(on):
            return
        u, v = (x[on]-at[0])*a[0]+(y[on]-at[1])*a[1], -(x[on]-at[0])*a[1]+(y[on]-at[1])*a[0]
        w = smooth((half[0]-abs(u))/.3)*smooth((half[1]-abs(v))/.3)
        q = np.stack([x[on], y[on], 0.*u], 1)
        turn = np.cos(2.*np.pi*(v+half[1])/(2.*half[1]/many))
        look['z'][on] += w*(-.10*smooth((turn-.55)/.4)+.05+.06*(noise(q, .28, seed)-.5)+.05*(noise(q, .11, seed+1)-.5))
        look['bare'][on] = np.maximum(look['bare'][on], w)
        look['garden'][on] = np.maximum(look['garden'][on], w*(1.-smooth((turn-.45)/.4)))
        look['free'][on] = np.minimum(look['free'][on], np.maximum(np.maximum(abs(u)-half[0], abs(v)-half[1]), 0.))
    return work

