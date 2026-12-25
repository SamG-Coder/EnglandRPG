"""The ground of the whole city: its hills, its two rivers, the bank and the
ditch of its walls, and two maps of what is open to the feet. One of them is
fine and has the quarter that plan.py draws, the other has all the rest."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.interpolate import RBFInterpolator

import ground as land
import plan
import swims
import town
from weather import smooth

# The map of the hills reaches far beyond the walls, where they end.
FAR = np.array([-1500., -1700.]), np.array([1100., 900.])
COARSE = 4.
BEDS = np.array([-1300, -1290]), np.array([620, 300])
# The mounds of the two castles: the middle, half the width of the top and of
# the foot, and the height.
MOUNDS = ((-93., -771.), 14.4, 29.5, 9.6), ((-325., -980.), 6., 26., 9.)


def _ends():
    """Where a line of the walls ends and no other goes on, and the way on."""
    lines = [np.asarray(q, float) for q in (plan.WALL_NW+plan.WALL_SE, *town.WALLS.values())]
    ends = [(q[i], q[i]-q[j]) for q in lines for i, j in ((0, 1), (-1, -2))]
    alone = [k for k, (p, _) in enumerate(ends) if all(np.hypot(*(p-q)) > 34. for n, (q, _) in enumerate(ends) if n != k)]
    return [(ends[k][0], ends[k][1]/np.hypot(*ends[k][1])) for k in alone]


ENDS = _ends()
QUAYS = [np.array(town.PLACES[name], float) for name in town.QUAYS]


def beside(line, x, y):
    """Metres from the line between two points."""
    a, b = np.array(line, float)
    t = np.clip(((x-a[0])*(b[0]-a[0])+(y-a[1])*(b[1]-a[1]))/((b-a)@(b-a)), 0., 1.)
    return np.hypot(x-a[0]-t*(b[0]-a[0]), y-a[1]-t*(b[1]-a[1]))


def _held(a, b, wide=.45):
    """The ground reaches under the stones of the wall there."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b-a)/np.hypot(*(b-a))
    out = np.array([d[1], -d[0]])*wide
    return np.array([a-out, b-out, b+out, a+out])


HELD = [_held(*line) for line in town.QUAYS.values()]
REACH = 62.                      # metres from a wall within which its line is measured
GATES = [((0., 0.), tuple(plan.OUT), True)]+[(at, way, True) for at, way in town.BARS.values()]+[
    (at, way, False) for at, way in town.POSTERNS.values()]


class Part(land.Ground):
    """One map of the open ground."""

    def __init__(self, whole, lower, upper, step):
        self.whole, self.rng = whole, whole.rng
        self.lower, self.upper, self.step = np.asarray(lower, float), np.asarray(upper, float), step
        self.tread(town.walk())

    def middles(self):
        return plan.streets()+town.middles()

    def tracks(self):
        return plan.tracks()+town.tracks()

    def wall_side(self, x, y):
        return self.whole.wall_side(x, y)

    def soiled(self, x, y):
        """The great streets were paved. In the lanes more earth lay on the
        stones, and at the edge of the city there were none."""
        more, best = np.zeros(len(x)), np.full(len(x), 1e3)
        for kind, much in (('main', 0.), ('street', .06), ('lane', .24), ('edge', 1.3)):
            for wide in sorted({row[2] for row in town.STREETS if row[1] == kind}):
                far, _ = land.beside([row[3] for row in town.STREETS if row[1] == kind and row[2] == wide], x, y, .5*wide+1.)
                near = np.maximum(far-.5*wide, 0.)
                new = (near < best) & (near < 1.)
                best[new], more[new] = near[new], much
        for name, much in (('Castle Green', 1.5), ('Staith by the Foss', .5), ('King Staith', .1)):
            more[inside(town.PLACES[name], x, y)] = much
        return more


def inside(polygon, x, y):
    """Which points lie within a polygon."""
    q = np.asarray(polygon, float)
    odd = np.zeros(np.shape(x), bool)
    for (ax, ay), (bx, by) in zip(q, np.roll(q, -1, 0)):
        cut = (ay > y) != (by > y)
        if ay != by:
            odd ^= cut & (x < (bx-ax)*(y-ay)/(by-ay)+ax)
    return odd


def along(line):
    line = np.asarray(line, float)
    return np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])


class Earth(land.Ground):
    lower, upper = town.LOWER, town.UPPER
    RIM, HEM = .33, .6

    def __init__(self, rng):
        self.rng, self.heads, self.swims = rng, {}, ()
        self.lie()
        self.hills()
        self.fine = Part(self, land.LOWER, land.UPPER, land.STEP)
        self.wide = Part(self, town.LOWER, town.UPPER, .25)
        self.parts = self.fine, self.wide
        # The churchyard of Holy Trinity is on the finer one.
        self.yard = self.fine.yard

    # the shape of the land

    def coarse(self, polygons):
        """A map of polygons with four metres to a cell."""
        size = tuple(int(q) for q in (FAR[1]-FAR[0])/COARSE)
        image = Image.new('1', size)
        pen = ImageDraw.Draw(image)
        for q in polygons:
            pen.polygon([tuple((np.asarray(p, float)-FAR[0])/COARSE-.5) for p in q], fill=1)
        return np.asarray(image).T

    def there(self, grid, x, y, order=1):
        at = [(np.ravel(q)-lo)/COARSE-.5 for q, lo in zip((x, y), FAR[0])]
        return ndimage.map_coordinates(grid, at, order=order, mode='nearest', prefilter=False).reshape(np.shape(x))

    def hills(self):
        size = ((FAR[1]-FAR[0])/COARSE).astype(int)
        x, y = np.meshgrid(*(lo+(np.arange(n)+.5)*COARSE for lo, n in zip(FAR[0], size)), indexing='ij')
        known = np.array(plan.LEVELS+town.LEVELS, float)
        high = RBFInterpolator(known[:, :2]/100., known[:, 2], smoothing=.004, kernel='thin_plate_spline', neighbors=60)
        new = np.clip(high(np.stack([x.ravel(), y.ravel()], 1)/100.).reshape(x.shape), -7.5, 4.2)
        old = self.fields(x.ravel(), y.ravel()).reshape(x.shape)
        # Nothing moves where the first quarter stands, nor along the road.
        road = np.array(plan.ROAD)
        ahead = road[-1]+(road[-1]-road[-2])/np.linalg.norm(road[-1]-road[-2])*np.array([[0.], [320.]])
        still = ndimage.distance_transform_edt(~self.coarse(plan.free()))*COARSE
        way = ndimage.distance_transform_edt(~self.coarse([town.band(ahead, 45.)]))*COARSE
        out = np.maximum(np.maximum(town.LOWER[0]-x, x-town.UPPER[0]), np.maximum(town.LOWER[1]-y, y-town.UPPER[1]))
        share = smooth((still-12.)/45.)*smooth((way-20.)/70.)*(1.-smooth(out/260.))
        rise = ndimage.gaussian_filter(share*(new-old), 1.)
        self.rise = ndimage.spline_filter(np.where(np.minimum(still, way) < 12., 0., rise), 3)
        self.kept = smooth((np.minimum(still, way)-6.)/10.)
        # which side of the walls a point lies on that is far from them
        shut = self.coarse([town.outline()])
        self.far = (ndimage.distance_transform_edt(~shut)-ndimage.distance_transform_edt(shut))*COARSE
        # the beds of the rivers, with a metre to a cell
        x, y = np.meshgrid(*(np.arange(lo, hi)+.5 for lo, hi in zip(*BEDS)), indexing='ij')
        ouse, level = self.channel(town.OUSE, town.OUSE_HALF, x, y), np.full(x.shape, town.OUSE_WATER, 'f4')
        foss, other = self.channel(town.FOSS, town.FOSS_HALF, x, y), self.pent
        self.bed, self.water = np.minimum(ouse, foss).astype('f4'), np.where(ouse < foss, level, other).astype('f4')

    def deep(self, x, y):
        """The bed of the nearest river, and high above the land elsewhere."""
        return self.beds(self.bed, x, y)

    def beds(self, grid, x, y):
        at = [np.ravel(q)-lo-.5 for q, lo in zip((x, y), BEDS[0])]
        return ndimage.map_coordinates(grid, at, order=1, mode='nearest').reshape(np.shape(x))

    def channel(self, line, half, x, y):
        """How deep a river has cut there. Beyond its banks this is higher than
        the land."""
        far, run = land.beside([line], x, y, 130.)
        off = far-np.interp(run, along(line), half)
        level = town.OUSE_WATER
        if line is town.FOSS:
            level = self.pent = np.where(run < town.DAM, town.POOL_WATER, town.FOSS_WATER)
        return np.where(far < 125., level+np.where(off < 0., np.maximum(.5*off, -2.9), 1.7*off), 50.)

    def fields(self, x, y):
        z = super().fields(x, y)
        if not hasattr(self, 'kept'):
            return z
        z = z+self.there(self.rise, x, y, 3)*self.there(self.kept, x, y)
        for (a, b), top, foot, high in MOUNDS:
            z = z+high*smooth((foot-np.hypot(np.asarray(x)-a, np.asarray(y)-b))/(foot-top))
        return z

    def wall_side(self, x, y):
        """Metres along the walls, and out of the city from them."""
        shape = np.shape(x)
        p = np.stack([np.ravel(x), np.ravel(y)], 1).astype(float)
        far = self.there(self.far, *p.T)
        # The line round the city also crosses its rivers, where no wall is.
        side = np.where(far < 0., -1., 1.)*np.maximum(abs(far), REACH)
        run, best = np.zeros(len(p)), np.full(len(p), REACH)
        few = np.flatnonzero(abs(far) < REACH+2.*COARSE)
        order = few[np.argsort(p[few, 0], kind='stable')]
        row = p[order, 0]
        s = 0.
        for line in [plan.WALL_NW+plan.WALL_SE]+list(town.WALLS.values()):
            line = np.asarray(line, float)
            if s == 0.:
                s = -along(line)[3]-.5*np.linalg.norm(line[4]-line[3])
            for a, b in zip(line[:-1], line[1:]):
                long = np.linalg.norm(b-a)
                d = (b-a)/long
                lo, hi = np.searchsorted(row, [min(a[0], b[0])-REACH, max(a[0], b[0])+REACH])
                ids = order[lo:hi]
                t = np.clip((p[ids]-a)@d, 0., long)
                off = p[ids]-a-t[:, None]*d
                gap = np.hypot(*off.T)
                new = gap < best[ids]
                ids, gap, t, off = ids[new], gap[new], t[new], off[new]
                best[ids], run[ids] = gap, s+t
                # At a corner the line alone does not say which side it is.
                hand = np.sign(off@np.array([-d[1], d[0]]))
                clear = (gap > 6.) & ((t <= 0.) | (t >= long))
                side[ids] = gap*np.where(clear, np.where(far[ids] < 0., -1., 1.), np.where(hand == 0., 1., hand))
                s += long
            s += 400.
        return run.reshape(shape), side.reshape(shape)

    def _head(self, name, at):
        """How high the land is where a slip begins."""
        if name not in self.heads:
            self.heads[name] = float(self.fields(*np.array([at], float).T)[0])
        return self.heads[name]

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        shape = x.shape
        x, y = x.ravel(), y.ravel()
        z = self.fields(x, y)
        _, side = self.wall_side(x, y)
        bank = np.interp(side, land.BANK[:, 0], land.BANK[:, 1])
        some = np.flatnonzero(bank)
        share = np.ones(len(some))
        inner = side[some] < 0.
        for at, way, bar in GATES:
            way = np.array(way)/np.hypot(*way)
            q = np.stack([x[some], y[some]], 1)-at
            across, out = abs(q@np.array([way[1], -way[0]])), q@way
            near = (across < 40.) & (abs(out) < 32.)
            within = np.where(across > 5.2+.55*np.maximum(-out-4.5, 0.), np.clip((across-5.2)/5.5, .2, 1.), 0.)
            beyond = np.where(out < 17.6, np.clip((across-3.5)/.4, 0., 1.), smooth((across-3.6)/2.2)) if bar else smooth(
                (across-3.4)/1.6)
            share[near] *= np.where(inner, within, beyond)[near]
        # Where a wall ends its bank and its ditch run out.
        for at, way in ENDS:
            q = np.stack([x[some], y[some]], 1)-at
            over = q@way
            mine = (over > 0.) & (abs(np.hypot(*q.T)-abs(side[some])) < 1e-3)
            share[mine] *= 1.-smooth(over[mine]/9.)
        z[some] += bank[some]*share
        # The staiths have walls that hold the bank.
        kept = np.any([inside(q, x, y) for q in QUAYS+HELD], 0)
        bed = self.deep(x, y)
        for q in QUAYS:
            # Where the wall ends, earth slopes down from the staith on all sides.
            gap = np.min([beside(line, x, y) for line in zip(q[1:], np.roll(q, -1, 0)[1:])], 0)
            bed = np.maximum(bed, z-.9*gap)
        z = np.where(kept, z, np.minimum(z, bed))
        z = swims.cut(self._head, x, y, z)
        z += self.look('dip', x, y)
        return z.reshape(shape)

    # what the two maps say

    def within(self, x, y, less=.5):
        """Where the finer map is asked."""
        return (np.asarray(x) > land.LOWER[0]+less) & (np.asarray(x) < land.UPPER[0]-less) & (
            np.asarray(y) > land.LOWER[1]+less) & (np.asarray(y) < land.UPPER[1]-less)

    def _both(self, ask, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        on = self.within(x, y)
        out = np.array(ask(self.wide, x, y))
        if on.any():
            out[on] = ask(self.fine, x[on], y[on])
        return out

    def look(self, name, x, y):
        if name == 'dip':
            # Beyond its rim the map would say what it says there.
            on = (np.asarray(x) > self.lower[0]) & (np.asarray(x) < self.upper[0]) & (np.asarray(y) > self.lower[1]) & (
                np.asarray(y) < self.upper[1])
            return np.where(on, self._both(lambda g, x, y: g.look(name, x, y), x, y), 0.)
        return self._both(lambda g, x, y: g.look(name, x, y), x, y)

    def at(self, name, x, y):
        return self._both(lambda g, x, y: g.at(name, x, y), x, y)

    def away(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        out = np.array(self.wide.away(x, y))
        on = self.within(x, y) & (out < 4.)
        if on.any():
            out[on] = self.fine.away(x[on], y[on])
        return out

    def under(self, x, y):
        inside = (x > self.lower[0]) & (x < self.upper[0]) & (y > self.lower[1]) & (y < self.upper[1])
        return self.at('yard', x, y) & inside, self.at('street', x, y) & inside, self.look('rim', x, y)

    def walled(self, x, y):
        """On the walls of the staiths, though not beyond their ends."""
        out = np.zeros(np.shape(x), bool)
        for a, b in town.QUAYS.values():
            a, b = np.array(a, float), np.array(b, float)
            long = np.hypot(*(b-a))
            d = (b-a)/long
            t, off = (x-a[0])*d[0]+(y-a[1])*d[1], (x-a[0])*d[1]-(y-a[1])*d[0]
            out |= (t > 0.) & (t < long) & (off > -.2) & (off < 1.)
        return out

    def outer(self, x, y):
        return (x < self.lower[0]) | (x > self.upper[0]) | (y < self.lower[1]) | (y > self.upper[1])

    def grown(self, p, cover, near):
        """On the banks of the rivers grass comes and goes without an edge."""
        x, y = p[:, 0], p[:, 1]
        deep = self.deep(x, y)
        some = np.flatnonzero(deep < 12.)
        on = 1.-smooth((deep[some]-self.fields(x[some], y[some])-.3)/2.6)
        some, on = some[on > 0.], on[on > 0.]
        if len(some):
            q = p[some]
            much = land.noise(q, 7.5, 71)*.5+land.noise(q, 1.9, 72)*.3+land.noise(q, .6, 73)*.2
            grass = .97*smooth((much-.33)/.2)*smooth((near[some]-.2-.8*land.noise(q, 1.1, 74))/1.1)
            cover = cover.copy()
            cover[some] = cover[some]*(1.-on)+grass*on
        return cover

    def colour(self, x, y):
        tone, cover = super().colour(x, y)
        # Nothing grows below the water, and little on the foreshore.
        wet = smooth((1.1+.7*(land.noise(np.stack([x, y, 0.*x], 1), 2.3, 75)-.5)-self.over(x, y))/.9)
        return tone*(1.-wet[:, None])+land.DAMP*wet[:, None], cover*(1.-wet)

    def over(self, x, y):
        """Metres above the water of a river that has cut the land here."""
        bed = self.deep(x, y)
        return np.where(bed < 6., bed-self.beds(self.water, x, y), 40.)

    def levels(self):
        old = lambda x, y: np.where(self.within(x, y), self.first.away(x, y), 1e3)
        near = lambda x, y: self.away(x, y)
        wall = lambda x, y: abs(self.wall_side(x, y)[1])
        by = lambda x, y: abs(x+2.) < 108.
        (a, b), (c, d) = land.LOWER, land.UPPER
        (e, f), (g, h) = town.LOWER, town.UPPER
        shore = lambda x, y: self.deep(x, y) < 6.
        # A sheet begins so far inside of the finer one that no cell of it
        # leaves a gap: half the diagonals of both cells.
        rough = lambda x, y: (near(x, y) < 8.6) | (wall(x, y) < 24.) | shore(x, y)
        kerb = lambda x, y: np.min([beside(line, x, y) for line in town.QUAYS.values()], 0)
        ends = lambda x, y: np.min([np.hypot(x-a, y-b) for line in town.QUAYS.values() for a, b in line], 0)
        # Where a slip is cut into a bank no coarser sheet may lie, for it would
        # come through the finer one.
        slip = swims.by
        return [(a, c, b, d, .125, lambda x, y: old(x, y) < .95, 0.),
                (e, g, f, h, .5, lambda x, y: (old(x, y) >= .45) & ((near(x, y) < 3.6) | (slip(x, y) < 3.4)) & (kerb(x, y) > 1.1), .012),
                *((round(min(a[0], b[0]))-5., round(max(a[0], b[0]))+5., round(min(a[1], b[1]))-5., round(max(a[1], b[1]))+5., .125,
                   lambda x, y: (kerb(x, y) < 2.3) | (ends(x, y) < 4.4), .006) for a, b in town.QUAYS.values()),
                (-110., 112., -126., 122., .5, lambda x, y: (near(x, y) >= .9) & ((wall(x, y) < 27.) | (near(x, y) < 9.)), .03),
                (e, g, f, h, 1.6, lambda x, y: (near(x, y) >= .4) & rough(x, y) & (kerb(x, y) > 3.) & (slip(x, y) > .2) &
                 ~((x > -108.) & (x < 110.) & (y > -124.) & (y < 120.) & ((wall(x, y) < 25.) | (near(x, y) < 7.))), .045),
                (e, g, f, h, 4., lambda x, y: ~((near(x, y) < .3) | (wall(x, y) < 20.) | (self.deep(x, y) < 0.) | (slip(x, y) < -1.6)), .08),
                (-1504., 1096., -1696., 904., 16., lambda x, y: (x < e+8.) | (x > g-8.) | (y < f+8.) | (y > h-8.), .3)]

    @property
    def first(self):
        """The map of the quarter that was built first, by itself."""
        if not hasattr(self, '_first'):
            it = land.Ground.__new__(land.Ground)
            it.open = np.asarray(land.drawn(plan.free())).T > 0
            it.near = ndimage.distance_transform_edt(~it.open)*land.STEP
            self._first = it
        return self._first

    def water_at(self, x, y):
        """Which of these rows and columns lie in water where he can swim."""
        out = np.zeros((len(x), len(y)), bool)
        for a, b, _ in self.swims:
            i, j = (np.searchsorted(v, [q-.5*swims.CELL, q+.5*swims.CELL]) for v, q in ((x, a), (y, b)))
            out[i[0]:i[1], j[0]:j[1]] = True
        return out

    def barriers(self, taken, rooms=(), limit=65536, less=None):
        g = self.wide
        x, y = (lo+(np.arange(n)+.5)*g.step for lo, n in zip(g.lower, g.open.shape))
        inner = self.within(x[:, None], y[None], 0.)
        # Open water has boxes of its own.
        inner = inner | self.water_at(x, y)
        both = [self.fine.barriers(taken, rooms, limit), g.barriers(taken, rooms, limit, inner)]
        return np.concatenate(both)
