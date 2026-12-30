"""The ground of the whole city: its hills, its two rivers, the bank and the
ditch of its walls, and two maps of what is open to the feet. One of them is
fine and has the quarter that plan.py draws, the other has all the rest."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.interpolate import RBFInterpolator

import backs
import growth
import close
import country
import ground as land
import plan
import swims
import town
import way
from weather import smooth

# The map of the hills reaches far beyond the walls, where they end.
FAR = np.array([-1500., -1700.]), np.array([1100., 900.])
COARSE = 4.
BEDS = np.array([-1510, -1710]), np.array([620, 340])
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
        for name, much in (('Castle Green', 1.5), ('Staith by the Foss', .5), ('King Staith', .1), ('Minster Yard', .22)):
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
        bed, level = np.minimum(ouse, foss), np.where(ouse < foss, level, other)
        for line, half, big in town.FURTHER:
            more = self.channel(line, half, x, y, town.OUSE_WATER if big else town.POOL_WATER if line[0][1] > -500 else town.FOSS_WATER)
            level = np.where(more < bed, self.pent, level)
            bed = np.minimum(bed, more)
        self.bed, self.water = bed.astype('f4'), level.astype('f4')

    def deep(self, x, y):
        """The bed of the nearest river, and high above the land elsewhere."""
        return self.beds(self.bed, x, y)

    def beds(self, grid, x, y):
        at = [np.ravel(q)-lo-.5 for q, lo in zip((x, y), BEDS[0])]
        return ndimage.map_coordinates(grid, at, order=1, mode='nearest').reshape(np.shape(x))

    def ragged(self, x, y):
        """How far the bank of a river comes into the water at a point, for no
        river has cut its banks along a ruler. Where people have built on them
        they stay as they are."""
        if not hasattr(self, 'built'):
            self.built = ndimage.distance_transform_edt(~self.coarse(town.walk()+[town.band(line, 3.) for line in town.QUAYS.values()]))*COARSE
        p = np.stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)], 1)
        out = 5.2*smooth((land.noise(p, 41., 76)-.42)/.34)+1.5*(land.noise(p, 11., 77)-.2)
        far = np.minimum(self.there(self.built, *p.T[:2]), swims.by(*p.T[:2]))
        return (np.maximum(out, 0.)*smooth((far-13.)/16.)).reshape(np.shape(x))

    def channel(self, line, half, x, y, level=None):
        """How deep a river has cut there. Beyond its banks this is higher than
        the land."""
        far, run = land.beside([line], x, y, 130.)
        off = far-np.interp(run, along(line), half)
        near = abs(off) < 12.
        off[near] += np.minimum(self.ragged(x[near], y[near]), .34*np.interp(run[near], along(line), half))
        if level is None:
            level = town.OUSE_WATER
            if line is town.FOSS:
                level = np.where(run < town.DAM, town.POOL_WATER, town.FOSS_WATER)
        self.pent = level
        return np.where(far < 125., level+np.where(off < 0., np.maximum(.5*off, -2.9), 1.7*off), 300.)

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
            # Without a barbican the bank comes down to the gate as it does inside.
            beyond = np.where(out < 17.6, np.clip((across-3.5)/.4, 0., 1.), smooth((across-3.6)/2.2)) if bar else np.where(
                across > 5.2, np.clip((across-5.2)/5.5, .2, 1.), 0.)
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
        z += self.look('dip', x, y)+close.mounds(x, y)-close.hollow(x, y)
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

    # What lies behind the houses, a backs.Plan, as soon as they stand.
    plan = None

    def wild(self, x, y):
        if self.plan is None:
            return super().wild(x, y)
        p = np.stack([x, y, 0.*x], 1)
        # Bare ground runs out into the grass by and by.
        much = .62*land.noise(p, 7., 463)+.25*land.noise(p, 2.1, 464)+.13*land.noise(p, .6, 467)
        return np.where(self.use == 0, .25+.75*smooth((much-.36)/.17), np.isin(self.use, backs.GREEN))

    def meadow(self, x, y):
        """How much of the ground is meadow by a river and no field."""
        p = np.stack([x, y, 0.*x], 1)
        far = (self.deep(x, y)-self.beds(self.water, x, y))/1.7-34.-40.*land.noise(p, 60., 464)
        return 1.-smooth((far+9.*(land.noise(p, 9., 471)-.5)+4.*(land.noise(p, 2.4, 472)-.5)+4.)/17.)

    def crops(self, x, y):
        """Meadows by the rivers, open fields elsewhere."""
        # The coarse sheet outside cannot hold the strips. They fade before it.
        inner = np.minimum(np.minimum(x-self.lower[0], self.upper[0]-x), np.minimum(y-self.lower[1], self.upper[1]-y))
        fields = country.tone(np.asarray(x)+way.YORK[0], np.asarray(y)+way.YORK[1], smooth((inner-8.)/110.), 4.)
        p = np.stack([x, y, 0.*x], 1)
        wet = self.meadow(x, y)
        lush = np.array([.092, .114, .042])*np.exp(.5*(land.noise(p, 21., 465)-.5)+.25*(land.noise(p, 5., 466)-.5))[:, None]
        fields = fields+(lush-fields)*wet[:, None]
        # Beasts graze the slopes of the ditch, and the fields begin beyond.
        _, side = self.wall_side(x, y)
        rough = land.GRASS+(land.SPENT-land.GRASS)*np.clip(.38+.9*(land.noise(p, 5.2, 41)-.5)+.8*(land.noise(p, .8, 42)-.5), 0., 1.)[:, None]
        begin = np.where(self.outer(x, y), 1., smooth((side-46.-16.*(land.noise(p, 23., 469)-.5))/9.))
        return rough+(fields-rough)*begin[:, None]

    def lap(self, x, y):
        """Metres from the track that goes round the city outside of its ditch."""
        _, side = self.wall_side(x, y)
        p = np.stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)], 1)
        return abs(side-31.5-5.*(land.noise(p, 38., 470).reshape(np.shape(x))-.5))

    def road(self, x, y):
        """Metres from the middle of a road into the country."""
        return land.beside(town.ROADS, x, y, 14.)[0]

    def tilled(self, p, tone, cover):
        """The ground of the plots: trodden yards, dug beds, paths and grass."""
        use = self.use
        some, fine = backs.loose(p, 6.5, 461), backs.loose(p, 1.9, 462)
        soil = land.DRY+(land.DAMP-land.DRY)*np.clip(.30+.9*(some-.5)+.5*(fine-.5), 0., 1.)[:, None]
        # Neighbours mow and water at different times.
        own = backs.dice(self.plan.parcels(p), 465)
        grass = land.GRASS+(land.SPENT-land.GRASS)*np.clip(.55*own+.7*(some-.45)+.4*(fine-.5), 0., 1.)[:, None]
        grass = grass*np.exp(.30*(own*7. % 1.-.5))[:, None]
        weeds = {backs.YARD: .8*smooth((.55*some+.45*fine-.60)/.08), backs.BED: .30*smooth((fine-.55)/.12),
                 backs.PATH: .25*smooth((fine-.60)/.10), backs.COURT: .75*smooth((.7*some+.3*fine-.52)/.10),
                 backs.CHIPS: .22*smooth((fine-.62)/.10)}
        dug = np.array([.126, .094, .064])*np.exp(.5*(fine-.5))[:, None]
        chips = soil+(np.array([.36, .335, .28])-soil)*(.25+.60*smooth((.6*some+.4*fine-.36)/.24))[:, None]
        for kind in range(1, len(backs.NAMES)):
            on = use == kind
            if not on.any():
                continue
            much = weeds[kind][on] if kind in weeds else 1.-.5*smooth((.4*some[on]+.6*fine[on]-.66)/.08)
            bare = {backs.BED: dug[on], backs.PATH: soil[on]*1.12, backs.COURT: soil[on]*1.06, backs.CHIPS: chips[on]}.get(kind, soil[on])
            tone[on] = bare+(grass[on]-bare)*much[:, None]
            cover[on] = much
        return tone, cover

    def colour(self, x, y):
        p = np.stack([x, y, 0.*x], 1)
        if self.plan is not None:
            self.use = self.plan.at(x, y)
        tone, cover = super().colour(x, y)
        if self.plan is not None:
            tone, cover = self.tilled(p, tone.copy(), np.array(cover))
            loose = 1.6*(land.noise(p, 6., 467)-.5)
            on = np.maximum(self.worn(p, 1.-smooth((self.road(x, y)+loose-2.1)/1.5)), .8*(1.-smooth((self.lap(x, y)+loose-.9)/1.3)))
            on = on*(self.away(x, y) > .3)*(self.use == 0)*(self.over(x, y) > 1.5)
            tone, cover = self.edged(p, tone, cover, on)
            dirt = land.DRY*np.exp(.4*(land.noise(p, 4., 468)-.5))[:, None]
            tone, cover = tone+(dirt-tone)*on[:, None], cover*(1.-.94*on)
        # Nothing grows below the water, and little on the foreshore.
        wet = smooth((1.1+.7*(land.noise(np.stack([x, y, 0.*x], 1), 2.3, 75)-.5)-self.over(x, y))/.9)
        return tone*(1.-wet[:, None])+land.DAMP*wet[:, None], cover*(1.-wet)

    def outset(self, x, y):
        """The first stretch of the roads outside of the bars, which he sees from
        the last house: it has cells small enough for two wheel tracks."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        first = np.min([np.hypot(x-a, y-b) for (a, b), *_ in town.ROADS], 0)
        return np.where(first < 190., np.where(self.road(x, y) < 4.6, first, 1e3), 1e3)

    def worn(self, p, plain):
        """How bare a road is: the wheels keep two tracks open, and between them
        and beside them grass comes back in patches, as on the lanes of the
        village. Farther out, where nobody comes, it is plain."""
        x, y = p[:, 0], p[:, 1]
        near = 1.-smooth((self.outset(x, y)-140.)/24.)
        at = np.flatnonzero(near > 0.)
        q = p[at]
        d = self.road(q[:, 0], q[:, 1])+.7*(land.noise(q, 9., 475)-.5)
        some, fine = land.noise(q, 3.2, 476), land.noise(q, 1.2, 477)
        patch = smooth((.6*some+.4*fine-.36)/.24)
        track = 1.-smooth((abs(d-.85)-.24-.34*fine)/.36)
        beside = (1.-smooth((d-1.30-1.1*some)/.7))*np.where(d < .85, .15+.80*patch, .30+.70*patch)
        out = plain.copy()
        out[at] += (np.maximum(track, beside)-out[at])*near[at]
        return out

    def edged(self, p, tone, cover, trodden):
        """Turf on both sides of the roads and of the track round the city, where
        no plough comes, and in all turf the patches that growth.py plants."""
        x, y = p[:, 0], p[:, 1]
        out = self.use == 0
        loose = 2.2*(land.noise(p, 8., 474)-.5)
        green = np.maximum(1.-smooth((self.road(x, y)+loose-6.6)/2.4), .9*(1.-smooth((self.lap(x, y)+loose-3.6)/2.)))
        green = green*out*(self.over(x, y) > 1.5)
        some, fine = backs.loose(p, 6.5, 461), backs.loose(p, 1.9, 462)
        grass = land.GRASS+(land.SPENT-land.GRASS)*np.clip(.25+.9*(some-.5)+.5*(fine-.5), 0., 1.)[:, None]
        tone, cover = tone+(grass-tone)*(.9*green)[:, None], np.maximum(cover, (.80+.20*smooth((.6*some+.4*fine-.32)/.2))*green)
        turf = np.isin(self.use, backs.GREEN)*1.+.6*(self.use == backs.COURT)
        at = np.flatnonzero(out)
        f = country.furlongs(x[at]+way.YORK[0], y[at]+way.YORK[1])
        turf[at] = np.maximum.reduce([1.*(country.lies(f)[0] == 4), self.meadow(x[at], y[at]), 1.*(self.wall_side(x[at], y[at])[1] < 44.), green[at]])
        return growth.tinted(tone, x, y, turf*smooth((cover-.45)/.3)*(1.-trodden)), cover

    def over(self, x, y):
        """Metres above the water of a river that has cut the land here."""
        bed = self.deep(x, y)
        return np.where(bed < 6., bed-self.beds(self.water, x, y), 40.)

    def finer(self, x, y):
        """Where a sheet with cells of 1.6 m lies on that of 4 m."""
        out = (self.away(x, y) < 8.6) | (abs(self.wall_side(x, y)[1]) < 24.) | (self.deep(x, y) < 6.)
        if self.plan is not None:
            out |= self.plan.fine(x, y) | (self.road(x, y) < 6.5) | (self.lap(x, y) < 3.4)
        return out

    def drawn(self, x, y):
        """The height of the ground as one sees it: each of its sheets lies a
        little below the finer one."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        near = self.away(x, y)
        deep = np.where((near < 2.9) | (self.outset(x, y) < 160.), .012, np.where(self.finer(x, y), .045, .08))
        (a, b), (c, d) = town.LOWER, town.UPPER
        out = (x < a) | (x > c) | (y < b) | (y > d)
        if out.any():
            a, b, c, d = self.BEFORE
            road = self.road(x, y)
            fine = (x > a) & (x < b) & (y > c) & (y < d) & (road < 8.6)
            deep = np.where(out, np.where(fine, .012, np.where((road < 11.) | (self.deep(x, y) < 6.), self.sunk(x, y), self.OUTER)), deep)
        return self.height(x, y)-deep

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
        rough = self.finer
        kerb = lambda x, y: np.min([beside(line, x, y) for line in town.QUAYS.values()], 0)
        ends = lambda x, y: np.min([np.hypot(x-a, y-b) for line in town.QUAYS.values() for a, b in line], 0)
        # Where a slip is cut into a bank no coarser sheet may lie, for it would
        # come through the finer one.
        slip = swims.by
        return [(a, c, b, d, .125, lambda x, y: old(x, y) < .95, 0.),
                (e, g, f, h, .5, lambda x, y: (old(x, y) >= .45) & ((near(x, y) < 2.9) | (self.outset(x, y) < 160.) | (slip(x, y) < 3.4) | (kerb(x, y) < 4.8)) & (kerb(x, y) > 1.1), .012),
                *((round(min(a[0], b[0]))-5., round(max(a[0], b[0]))+5., round(min(a[1], b[1]))-5., round(max(a[1], b[1]))+5., .125,
                   lambda x, y: (kerb(x, y) < 2.3) | (ends(x, y) < 4.4), .006) for a, b in town.QUAYS.values()),
                (-110., 112., -126., 122., .5, lambda x, y: (near(x, y) >= .9) & ((wall(x, y) < 27.) | (near(x, y) < 9.)), .03),
                (e, g, f, h, 1.6, lambda x, y: (near(x, y) >= .4) & rough(x, y) & (kerb(x, y) > 3.) & (slip(x, y) > .2) &
                 ~((x > -108.) & (x < 110.) & (y > -124.) & (y < 120.) & ((wall(x, y) < 25.) | (near(x, y) < 7.))), .045),
                (e, g, f, h, 4., lambda x, y: ~((near(x, y) < .3) | (wall(x, y) < 20.) | (self.deep(x, y) < 0.) | (slip(x, y) < -1.6)), .08),
                (-1504., 1096., -1696., 904., 4., lambda x, y: ((x < e+4.) | (x > g-4.) | (y < f+4.) | (y > h-4.)) & (
                    (self.road(x, y) < 11.) | (self.deep(x, y) < 6.)), self.sunk),
                (*self.BEFORE, .5, lambda x, y: self.road(x, y) < 9., .012),
                (-1504., 1096., -1696., 904., 16., lambda x, y: ((x < e+8.) | (x > g-8.) | (y < f+8.) | (y > h-8.)) & (self.deep(x, y) > 0.), self.OUTER)]

    # Walmgate Bar stands thirty metres from the edge of the map: the stretch of
    # its road beyond, from where to where in x and in y.
    BEFORE = 535., 607., -920., -840.
    # so much deeper than the land lies the coarse sheet outside. Its cells of
    # sixteen metres would come through the finer one by seven centimetres.
    OUTER = .14

    def sunk(self, x, y):
        """The same for the finer one along the roads: its rim goes down to the
        coarse one, else one would see steps all along them."""
        return .06+(self.OUTER-.06)*smooth((self.road(x, y)-5.)/3.)*(self.deep(x, y) > 9.)

    def horizon(self, mesh):
        """From the edge of the last sheet, which is a square, to the horizon."""
        a, r = np.meshgrid(np.linspace(0., 2.*np.pi, 385), [1284., 1330., 1480., 1800., 2500., 3600., 5200.], indexing='ij')
        round_ = smooth((r-1330.)/1500.)
        r = r*(round_+(1.-round_)/np.maximum(abs(np.cos(a)), abs(np.sin(a))))
        x, y = -204.+r*np.cos(a), -396.+r*np.sin(a)
        z = self.fields(x.ravel(), y.ravel()).reshape(x.shape)-self.OUTER-.30
        z = z+(-2.4+9.*smooth((r-1500.)/3000.)-z)*round_
        n, m = x.shape
        i, j = (q.ravel() for q in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
        q = i*m+j
        f = np.concatenate([np.stack([q, q+1, q+m+1], 1), np.stack([q, q+m+1, q+m], 1)])
        # seen from above
        f = f[:, ::-1] if np.cross(np.array([*(np.array([x[0, 1]-x[0, 0], y[0, 1]-y[0, 0]])), 0.]),
                                   np.array([x[1, 1]-x[0, 0], y[1, 1]-y[0, 0], 0.]))[2] < 0. else f
        mesh.add(np.stack([x, y, z], -1).reshape(-1, 3), np.broadcast_to([0., 0., 1.], (n*m, 3)), np.stack([x, y], -1).reshape(-1, 2),
                 self.crops(x.ravel(), y.ravel()), 'ground', f, 1., 1.)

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

    def barriers(self, taken, rooms=(), limit=131072, less=None):
        g = self.wide
        x, y = (lo+(np.arange(n)+.5)*g.step for lo, n in zip(g.lower, g.open.shape))
        inner = self.within(x[:, None], y[None], 0.)
        # Open water has boxes of its own.
        inner = inner | self.water_at(x, y)
        houses = self.entered(x, y) & ~inner
        both = [self.fine.barriers(taken, rooms, limit), g.barriers(taken, rooms, limit, inner | houses), self.indoors(taken, rooms, houses)]
        return np.concatenate(both)

    # the doors that people go through, as doors.py hangs them, and the halls behind them
    hung, homes, NEAR, PARTS, TILE = (), (), 1.45, 2, 32

    def entered(self, x, y):
        """The cells of the wide map in the houses and before their doors. A doorway or a
        passage that lies askew is narrower than somebody's shoulders on squares of a
        quarter of a metre."""
        on = np.zeros((len(x), len(y)), bool)
        for h in self.homes:
            q = np.array(h.shapes([(0., 0., h.plan.wide, h.plan.deep)])[0])
            mid, along, back = q.mean(0), q[1]-q[0], q[3]-q[0]
            i, j = (slice(*np.searchsorted(v, [a-.2, b+.2])) for v, a, b in zip((x, y), q.min(0), q.max(0)))
            u, v = x[i, None]-mid[0], y[None, j]-mid[1]
            inside = [abs(u*d[0]+v*d[1]) < .5*(d@d)+.2*np.hypot(*d) for d in (along, back)]
            on[i, j] |= inside[0] & inside[1]
        for q in self.hung:
            if q['barred']:
                continue
            mid = np.array(q['at'][:2])+.5*q['wide']*np.array([np.cos(q['yaw']), np.sin(q['yaw'])])
            i, j = (slice(*np.searchsorted(v, [m-self.NEAR, m+self.NEAR])) for v, m in zip((x, y), mid))
            on[i, j] |= np.hypot(x[i, None]-mid[0], y[None, j]-mid[1]) < self.NEAR
        return on

    def indoors(self, taken, rooms, cells):
        """What is solid within some cells of the wide map, on squares of half their size."""
        g, size = self.wide, self.TILE
        side, step = size*self.PARTS, g.step/self.PARTS
        found = np.argwhere(cells)
        if not len(found):
            return np.zeros((0, 4))
        lists = []
        for polygons in (rooms, taken):
            books = {}
            for k, q in enumerate(polygons):
                q = (np.asarray(q, float)-g.lower)/(g.step*size)
                (a, b), (c, d) = np.floor(q.min(0)).astype(int), np.floor(q.max(0)).astype(int)
                for i in range(a, c+1):
                    for j in range(b, d+1):
                        books.setdefault((i, j), []).append(polygons[k])
            lists.append(books)
        out = []
        for i, j in sorted(set(map(tuple, (found//size).tolist()))):
            here = slice(i*size, (i+1)*size), slice(j*size, (j+1)*size)
            lower = np.asarray(g.lower, float)+np.array([i, j])*size*g.step
            some, free = (np.zeros((size, size), 'u1') for _ in range(2))
            for own, whole in ((some, cells), (free, g.open)):
                part = whole[here]
                own[:part.shape[0], :part.shape[1]] = part
            some, free = (np.kron(q, np.ones((self.PARTS, self.PARTS), 'u1')) for q in (some, free))
            image = Image.fromarray(free.T.copy())
            for value, books in zip((1, 0), lists):
                image = land.drawn(books.get((i, j), ()), value, image, lower, lower+side*step, step)
            shut = (np.asarray(image).T == 0) & (some > 0)
            out.append(land.boxes(shut)*step+np.tile(lower, 2))
        out = np.concatenate(out)
        print('barriers in the houses', len(out))
        return out
