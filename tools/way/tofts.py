"""The holdings of Wharram Percy round the houses that the prepared village has.

About thirty houses were lived in at the time (docs/history/place.md). The banks of
the old crofts can still be made out in the survey, eighteen to twenty metres apart,
and the tofts here keep to them. A toft has its house with the end to the lane, or
its long side in the east, a yard, a garden, a barn or a byre if it has land, and a
fence round it. Three of them have stood empty since the plague."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import cot  # noqa: E402
from kit import unit  # noqa: E402
from weather import noise, smooth  # noqa: E402

ABOVE = .014                     # the new ground lies so far over the old turf
CELL = .25
ROUND = 2.3                      # so far from its walls the ground has been cut or filled for a house
SILL = .10                       # and lies so much lower than the floor within


class Toft:
    """A piece of land by a lane. at is its left corner as one looks in from there,
    into the way one looks, wide along the lane, deep away from it. Its own axes are
    u to the right along the lane and v into it."""

    def __init__(self, name, at, into, wide, deep, house, barn=None, long=False, empty=False, garden=True, kind=None, gate=.5):
        self.name, self.at, self.into = name, np.array(at, float), unit(np.array(into, float))
        self.right = np.array([self.into[1], -self.into[0]])
        self.wide, self.deep, self.house, self.barn, self.long = wide, deep, house, barn, long
        self.empty, self.garden, self.kind, self.gate = empty, garden, kind, gate*wide

    def there(self, p):
        p = np.asarray(p, float)
        return self.at+p[..., :1]*self.right+p[..., 1:2]*self.into

    def own(self, x, y):
        d = np.stack([np.asarray(x, float)-self.at[0], np.asarray(y, float)-self.at[1]], -1)
        return d@self.right, d@self.into


W, N, S, E = (-1., 0.), (0., 1.), (0., -1.), (1., 0.)
TOFTS = (
    # West Row, north of the houses that stand
    Toft('West 7', (-1.6, 42.), W, 17.5, 38., 'Long', 'Barn', kind='plain'),
    # along the hollow way that climbs from the lane to the fields, where the older manor stood
    Toft('South 1', (-115., -92.), N, 19., 37., 'Broad', 'Byre', kind='rich'),
    Toft('South 2', (-96., -92.), N, 18., 35., 'Low', kind='spinner'),
    Toft('South 3', (-78., -90.), N, 18., 32., 'Old', None, kind='poor'),
    Toft('South 4', (-101., -117.), S, 19., 34., 'Small', kind='poor'),
    Toft('South 5', (-120.5, -117.), S, 18.5, 36., 'Low', None, empty=True, garden=False),
    # North Row, on the road to Malton
    Toft('North 1', (-172., 97.), N, 19., 36., 'Old', 'Barn', kind='plain'),
    Toft('North 2', (-153., 96.), N, 18.5, 36., 'Small', kind='spinner'),
    Toft('North 3', (-134., 95.), N, 19., 36., 'Long', 'Byre', kind='ale'),
    Toft('North 4', (-115., 94.), N, 17., 34., 'Broad', empty=True, garden=False),
    # and across from it
    Toft('Lane 1', (-40., 77.), S, 17., 30., 'Low', kind='plain'),
    # East Row, side-on
    Toft('East 1', (54., 59.), (.25, -1.), 20., 18., 'Small', long=True, kind='spinner', garden=True),
    Toft('East 2', (31., 69.), N, 20., 24., 'Old', None, long=True, kind='plain'),
    Toft('East 3', (55., 70.), N, 19., 22., 'Small', long=True, empty=True, garden=False),
)


class Frame:
    """A house on its ground: the left end of its front, the way the front runs and the
    level of its floor."""

    def __init__(self, name, at, along, z):
        spec = (cot.KINDS | cot.BARNS)[name]
        self.name, self.spec = name, spec
        self.long, self.deep = spec.bounds[2]-spec.bounds[0], spec.bounds[3]-spec.bounds[1]
        self.at, self.along, self.z = np.array(at, float), unit(np.array(along, float)), z
        self.back = np.array([-self.along[1], self.along[0]])

    def there(self, p):
        p = np.asarray(p, float)
        return self.at+p[..., :1]*self.along+p[..., 1:2]*self.back

    def own(self, x, y):
        d = np.stack([np.asarray(x, float)-self.at[0], np.asarray(y, float)-self.at[1]], -1)
        return d@self.along, d@self.back

    def outside(self, x, y):
        """Metres from its walls, less than nothing within them."""
        u, v = self.own(x, y)
        u, v = abs(u-.5*self.long)-.5*self.long, abs(v-.5*self.deep)-.5*self.deep
        return np.hypot(np.maximum(u, 0.), np.maximum(v, 0.))+np.minimum(np.maximum(u, v), 0.)

    def corners(self, more=0.):
        return [self.there(np.array(p)) for p in ((-more, -more), (self.long+more, -more), (self.long+more, self.deep+more), (-more, self.deep+more))]

    def doors(self):
        """The middle of each door on the ground before it, and the way out."""
        out = []
        for side, y, way in (('S', 0., -1.), ('N', self.deep, 1.)):
            for how, a, b, _, _ in self.spec.holes.get(side, ()):
                if how in ('door', 'pair', 'outer'):
                    out.append((self.there(np.array([.5*(a+b)+.5*self.long, y+way*.9])), way*self.back))
        return out


def bent(line, rng):
    """The same way as people walk it: round at its corners and never quite straight."""
    run = np.r_[0., np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    s = np.linspace(0., run[-1], max(5, int(run[-1]/.8)))
    p = np.stack([np.interp(s, run, line[:, k]) for k in (0, 1)], 1)
    for _ in range(9):
        p[1:-1] = .5*p[1:-1]+.25*(p[2:]+p[:-2])
    d = unit(np.gradient(p, axis=0))
    sway = .34*np.sin(s/2.9+rng.uniform(0., 6.28))+.18*np.sin(s/1.3+rng.uniform(0., 6.28))
    return p+np.stack([-d[:, 1], d[:, 0]], 1)*(sway*np.clip(np.minimum(s, s[-1]-s)/1.5, 0., 1.))[:, None]


def placed(toft, name, height, trees, rng, others=(), near=None):
    """Where in its toft a house stands: where the ground is most level, clear of trees,
    of the fence and of what stands there, near the lane or, for a barn, behind."""
    spec = (cot.KINDS | cot.BARNS)[name]
    long, deep = spec.bounds[2]-spec.bounds[0], spec.bounds[3]-spec.bounds[1]
    best = None
    lengthwise = toft.long and name in cot.KINDS
    size = (long, deep) if lengthwise else (deep, long)
    for u in np.arange(1.6, toft.wide-size[0]-1.4, .7):
        for v in np.arange(2.2, toft.deep-size[1]-1.6, .7):
            # The front looks to the yard: to the wider side of the toft, or to the lane.
            if lengthwise:
                corner, along = (u, v), toft.right
            elif u+.5*size[0] > .5*toft.wide:
                corner, along = (u, v+size[1]), -toft.into
            else:
                corner, along = (u+size[0], v), toft.into
            f = Frame(name, toft.there(np.array(corner)), along, 0.)
            a, b = np.meshgrid(np.linspace(-.8, long+.8, 7), np.linspace(-.8, deep+.8, 5))
            q = f.there(np.stack([a.ravel(), b.ravel()], 1))
            z = height(*q.T)
            if len(trees) and f.outside(*trees.T).min() < 1.7:
                continue
            if any(o.outside(*q.T).min() < (2.6 if near is None else 3.4) for o in others):
                continue
            # A free yard before its front.
            cost = np.ptp(z)+.012*(v if near is None else abs(v-near))+.02*abs(min(u, toft.wide-size[0]-u)-1.8)+.02*rng.random()
            if best is None or cost < best[0]:
                best = cost, f, float(np.quantile(z, .62))
    if best is None:
        raise ValueError(f'no room for {name} in {toft.name}')
    f = best[1]
    f.z = best[2]+SILL+.02
    return f


class Holding:
    """A toft with what stands in it, and how its ground has changed."""

    def __init__(self, toft, height, trees, rng):
        self.toft, self.rng = toft, rng
        self.house = placed(toft, toft.house, height, trees, rng)
        self.frames = [self.house]
        if toft.barn:
            self.frames.append(placed(toft, toft.barn, height, trees, rng, [self.house], near=self.house_ends()+5.))
        self.gate = np.array([float(np.clip(self.before()[0], 2.2, toft.wide-2.2)), 0.])
        self.bed = self.beds() if toft.garden and not toft.empty else None
        self.lines = self.ways()

    def house_ends(self):
        return max(self.toft.own(*np.array(self.house.corners()).T)[1])

    def before(self):
        """A point of the yard before the door of the house, in the axes of the toft."""
        at, out = self.house.doors()[0]
        return np.array([float(v) for v in self.toft.own(*(at+2.2*out))])

    def free(self, u0, v0, u1, v1, more=1.3):
        """Whether nothing is built on a piece of the toft."""
        a, b = np.meshgrid(np.linspace(u0, u1, 6), np.linspace(v0, v1, 6))
        q = self.toft.there(np.stack([a.ravel(), b.ravel()], 1))
        return all(f.outside(*q.T).min() > more for f in self.frames)

    def beds(self):
        """The garden: as large a piece at the back as there is, up to twelve by ten."""
        t = self.toft
        for wide, deep in ((11., 8.), (9., 7.), (8., 6.), (6.5, 5.), (5., 4.)):
            for v in np.arange(t.deep-deep-1.4, 6., -1.):
                for u in (1.4, t.wide-wide-1.4, .5*(t.wide-wide)):
                    if u >= 1.2 and self.free(u, v, u+wide, v+deep):
                        return np.array([u, v, u+wide, v+deep])
        return None

    def ways(self):
        """Where people go: from the lane to each door, and to the garden."""
        t, yard = self.toft, self.before()
        lane = np.array([self.gate[0], -4.5])
        lines = [[lane, self.gate, yard, np.array(t.own(*self.house.doors()[0][0]))]]
        for f in self.frames[1:]:
            q, out = f.doors()[0]
            lines.append([yard, np.array(t.own(*(q+1.6*out))), np.array(t.own(*q))])
        if self.bed is not None:
            a, b, c, d = self.bed
            lines.append([yard, np.array([np.clip(yard[0], a, c), b-.4])])
        return [bent(np.array(line, float).reshape(-1, 2), self.rng) for line in lines]

    def beside(self, u, v):
        """Metres from the nearest way."""
        best = np.full(len(u), 1e3)
        p = np.stack([u, v], 1)
        for line in self.lines:
            for a, b in zip(line[:-1], line[1:]):
                d = b-a
                t = np.clip((p-a)@d/max(d@d, 1e-9), 0., 1.)
                best = np.minimum(best, np.hypot(*(p-a-t[:, None]*d).T))
        return best

    def ground(self, x, y, old):
        """What has been made of the ground at points whose old heights are given: the
        new height, how much of the turf is gone, and how much of it is dug."""
        t = self.toft
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x, y, 0.*x], 1)
        wild, fine = noise(p, 1.7, 301)-.5, noise(p, .45, 302)-.5
        z, worn = np.array(old, float), np.zeros(len(x))
        lived = .45 if t.empty else 1.
        for f in self.frames:
            d = f.outside(x, y)
            level = 1.-smooth((d-.55)/(ROUND-.55))
            z += (f.z-SILL+.03*fine-z)*level
            u, v = f.own(x, y)
            # Where they work before the front the ground is bare.
            yard = np.maximum(np.maximum(-u-.2, u-f.long-.2), np.maximum(v, -v-(5.2 if f is self.house else 4.)))
            worn = np.maximum(worn, lived*smooth((.9-yard+2.2*wild+1.2*fine)/1.4)*np.clip(.62+.9*fine, 0., 1.))
            worn = np.maximum(worn, .9*lived*smooth((.55-abs(d-.35)+.3*fine)/.3))
        u, v = t.own(x, y)
        far = self.beside(u, v)
        path = smooth((.52+.95*wild+.7*fine-far)/.50)*lived
        worn = np.maximum(worn, path*np.clip(.75+.6*fine, 0., 1.))
        z -= .045*path*smooth((ROUND-self.house.outside(x, y))/1.) if len(self.frames) else 0.
        dug = np.zeros(len(x))
        if self.bed is not None:
            a, b, c, d = self.bed
            inside = np.minimum(np.minimum(u-a, c-u), np.minimum(v-b, d-v))+.25*wild+.18*fine
            dug = smooth(inside/.3)
            turn = np.cos(2.*np.pi*(v-b)/1.55)
            z += dug*(.055+.045*turn+.06*(noise(p, .24, 303)-.5))
            worn = np.maximum(worn, dug)
        # The old bank round the toft, lower where one goes in.
        rim = np.minimum(np.minimum(abs(u), abs(u-t.wide)), np.minimum(abs(v), abs(v-t.deep)))
        rim = np.where((u > -1.4) & (u < t.wide+1.4) & (v > -1.4) & (v < t.deep+1.4), rim, 9.)
        z += .20*np.exp(-(rim/.55)**2)*smooth((far-.7)/.8)
        return z, np.clip(worn, 0., 1.), dug
