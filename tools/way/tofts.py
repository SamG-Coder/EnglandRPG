"""The holdings of Wharram Percy that the prepared village did not have.

assets/story/residents.json says who lives in each of the thirty-four houses, how much
land goes with it, what beasts they keep and which stand empty. This gives every one of
them its ground: a toft along its lane with the house, a yard, a barn or a byre if there
is land to it, a garden and a fence. The banks of old crofts can still be made out in
the survey, eighteen to twenty metres apart, and the tofts keep to them."""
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

    def __init__(self, name, at, into, wide, deep, house, barn=None, long=False, empty=False, garden=True, kind=None, gate=.5, out=4.5, drinks=None):
        self.name, self.at, self.into = name, np.array(at, float), unit(np.array(into, float))
        self.right = np.array([self.into[1], -self.into[0]])
        self.wide, self.deep, self.house, self.barn, self.long = wide, deep, house, barn, long
        self.empty, self.garden, self.kind, self.gate = empty, garden, kind, gate*wide
        self.out = out                 # so far before it lies the lane
        self.drinks = drinks           # the middle of those who drink there

    def there(self, p):
        p = np.asarray(p, float)
        return self.at+p[..., :1]*self.right+p[..., 1:2]*self.into

    def own(self, x, y):
        d = np.stack([np.asarray(x, float)-self.at[0], np.asarray(y, float)-self.at[1]], -1)
        return d@self.right, d@self.into


W, N, S, E = (-1., 0.), (0., 1.), (0., -1.), (1., 0.)


def by(a, b, wide, deep, *more, **how):
    """A toft to the right of a lane that goes from a to b past its middle."""
    a, b = np.array(a, float), np.array(b, float)
    d = unit(b-a)
    into = np.array([d[1], -d[0]])
    return dict(at=.5*(a+b)+into*2.7+d*.5*wide, into=into, wide=wide, deep=deep), more, how


def toft(name, it):
    where, more, how = it
    return Toft(name, where['at'], where['into'], where['wide'], where['deep'], *more, **how)


# The lane of the East Row climbs along the side of the dale, see assets/life/places.json.
ROW = ((57.8, -4.7), (71.5, 7.2), (85.9, 15.5), (99.9, 24.3), (117.3, 32.7), (131.6, 39.1), (146.7, 46.7), (165.2, 60.2), (175.8, 71.2))


def east(s, wide, *more, **how):
    """A toft of the East Row, so many metres along that lane, below it."""
    p = np.array(ROW)
    run = np.r_[0., np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
    a, b = (np.array([np.interp(q, run, p[:, k]) for k in (0, 1)]) for q in (s-.5*wide, s+.5*wide))
    return by(a, b, wide, 16.5, *more, long=True, **how)


# Which toft has which house is made up. The sizes go by the land: three oxgangs have a
# barn, two a byre or a barn, a cottage has neither.
TOFTS = (
    Toft('west-1', (-39.5, -81.), N, 19., 31., 'Old', 'Byre', kind='plain', out=9.),
    Toft('west-2', (-4.5, -50.5), W, 16., 38., 'Broad', 'Barn', kind='rich'),
    Toft('west-3', (-4., -33.8), W, 14., 34., 'Low', kind='ale', garden=False, drinks=(7.75, 11.2)),
    Toft('west-7', (-1.6, 42.), W, 17.5, 38., 'Long', 'Barn', kind='rich'),
    Toft('west-8', (1., 83.5), W, 15., 34., 'Squat', kind='bare'),
    Toft('west-9', (1., 99.), W, 18., 34., 'Grey', 'Byre', kind='plain'),
    Toft('west-10', (1., 117.5), W, 18., 34., 'Clay', 'Byre', kind='poor'),
    Toft('west-11', (1., 136.), W, 17., 32., 'Shared', 'Byre', kind='spinner'),
    Toft('north-1', (27.5, 65.8), N, 18.5, 24., 'Limed', long=True, kind='plain'),
    Toft('north-2', (47., 66.), N, 18.5, 23., 'Old', long=True, kind='plain'),
    Toft('north-3', (66.5, 69.4), N, 20., 25., 'Tall', long=True, kind='rich'),
    Toft('north-4', (87.5, 70.6), N, 18., 23., 'Narrow', long=True, kind='ale'),
    Toft('north-5', (111.4, 74.2), (-.22, .98), 15.5, 20., 'Small', long=True, empty=True, garden=False),
    Toft('north-6', (128.4, 79.2), (-.22, .98), 13., 20., 'Small', long=True, kind='bare', garden=False),
    toft('east-2', east(9., 19., 'Clay', kind='plain')),
    toft('east-3', east(38., 19., 'Broad', kind='rich')),
    toft('east-4', east(57.4, 18.5, 'Squat', kind='bare', garden=False)),
    toft('east-5', east(76.4, 19., 'Grey', kind='rich')),
    toft('east-6', east(95.2, 18., 'Low', empty=True, garden=False)),
    toft('east-7', east(113.8, 18.5, 'Old', kind='spinner')),
    toft('east-8', east(131.5, 16., 'Small', kind='poor', garden=False)),
    Toft('south-1', (-10.5, -103.), E, 18., 17., 'Narrow', long=True, kind='poor', garden=False),
    Toft('church-1', (-51.5, -178.5), E, 16.5, 24., 'Limed', kind='plain', out=6.),
    Toft('church-2', (-46., -161.), E, 15., 22., 'Small', kind='poor', out=6.),
    # Where the older manor had stood in the south nobody has lived for a hundred years.
    Toft('Old manor 1', (-115., -92.), N, 19., 37., 'Broad', empty=True, garden=False),
    Toft('Old manor 2', (-96., -92.), N, 18., 35., 'Low', empty=True, garden=False),
    Toft('Old manor 3', (-120.5, -117.), S, 18.5, 36., 'Old', empty=True, garden=False),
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
    of the fence and of what stands there, near the lane or, for a barn, behind. None if
    there is no room."""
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
            cost = np.ptp(z)+(.035 if lengthwise else .012)*(v if near is None else abs(v-near))+.02*abs(min(u, toft.wide-size[0]-u)-1.8)+.02*rng.random()
            if best is None or cost < best[0]:
                best = cost, f, float(np.quantile(z, .62))
    if best is None:
        return None
    f = best[1]
    f.z = best[2]+SILL+.02
    return f


class Holding:
    """A toft with what stands in it, and how its ground has changed."""

    def __init__(self, toft, height, trees, rng):
        self.toft, self.rng = toft, rng
        # In a narrow place between trees a smaller house has to do.
        self.house = next(f for f in (placed(toft, name, height, trees, rng) for name in (toft.house, 'Low', 'Small')) if f)
        self.frames = [self.house]
        if toft.barn:
            near = self.house_ends()+5.
            self.frames += [f for f in (placed(toft, name, height, trees, rng, [self.house], near=near) for name in (toft.barn, 'Byre')) if f][:1]
        self.gate = np.array([float(np.clip(self.before()[0], 2.2, toft.wide-2.2)), 0.])
        self.back = np.array([1.5 if self.before()[0] < .5*toft.wide else toft.wide-1.5, toft.deep])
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
        lane = np.array([self.gate[0], -t.out])
        lines = [[lane, self.gate, yard, np.array(t.own(*self.house.doors()[0][0]))]]
        for f in self.frames[1:]:
            q, out = f.doors()[0]
            lines.append([yard, np.array(t.own(*(q+1.6*out))), np.array(t.own(*q))])
        if self.bed is not None:
            a, b, c, d = self.bed
            lines.append([yard, np.array([np.clip(yard[0], a, c), b-.4])])
        if not t.empty:
            # Behind the house one goes on into the croft.
            lines.append([yard]+self.round_behind()+[self.back, self.back+[0., 9.]])
        lines = [bent(np.array(line, float).reshape(-1, 2), self.rng) for line in lines]
        if t.drinks is not None:
            # Where the neighbours stand every evening the grass is gone.
            a = np.linspace(0., 2.*np.pi, 25)[:, None]
            lines += [np.array(t.drinks)+r*np.hstack([np.cos(a), np.sin(a)]) for r in (.7, 1.8)]
            lines.append(np.array([t.drinks, yard], float))
        return lines

    def round_behind(self):
        """Points between the yard and the gap at the back that keep clear of what is built."""
        out = []
        for v in np.arange(self.before()[1]+3., self.toft.deep-1., 3.):
            u = np.linspace(1., self.toft.wide-1., 25)
            q = self.toft.there(np.stack([u, 0.*u+v], 1))
            far = np.min([f.outside(*q.T) for f in self.frames], 0)
            free = far > 1.2
            if free.any():
                last = out[-1][0] if out else self.before()[0]
                cost = abs(u-self.back[0])*.35+abs(u-last)*.65+np.where(free, 0., 99.)
                out.append(np.array([u[cost.argmin()], v]))
        return out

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

    def mud(self, x, y):
        """Where the ground stays wet: before the doors, where beasts go in and out, and round
        the dung."""
        t = self.toft
        if t.empty:
            return np.zeros(np.shape(x))
        p = np.stack([np.asarray(x, float), np.asarray(y, float), 0.*np.asarray(x, float)], 1)
        wild = noise(p, 1.1, 304)-.5+.5*(noise(p, .35, 305)-.5)
        out = np.zeros(len(p))
        for n, f in enumerate(self.frames):
            for q, _ in f.doors():
                far = np.hypot(p[:, 0]-q[0], p[:, 1]-q[1])
                out = np.maximum(out, (.72 if n == 0 else 1.)*smooth(((1.2 if n == 0 else 2.3)+1.9*wild-far)/.8))
        return out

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
            yard = np.maximum(np.maximum(-u-.6, u-f.long-.6), np.maximum(v, -v-(6.4 if f is self.house else 4.6)))
            worn = np.maximum(worn, lived*smooth((1.0-yard+2.6*wild+1.2*fine)/1.4)*np.clip(.80+.9*fine, 0., 1.))
            worn = np.maximum(worn, .95*lived*smooth((.70-abs(d-.35)+.4*fine)/.3))
        u, v = t.own(x, y)
        far = self.beside(u, v)
        path = smooth((.62+.95*wild+.7*fine-far)/.50)*lived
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
        z += .33*np.exp(-(rim/.74)**2)*smooth((far-.8)/.9)
        return z, np.clip(worn, 0., 1.), dug
