"""The one road from York to the gate in the dyke of Castle Urquhart: 630 km of
country in four and a half. Everything here is measured in the metres of the
castle, so that two scenes that show the same spot get the same land, the same
trees and the same tufts for it. north_scene.py cuts the scenes out of it.

The road is one line. Six kinds of country lie along it, each on the survey of a
real place, and one goes over into the next where the road goes from one scene
into another. There a bank with trees on it shuts the view, for what stands on
the horizon changes with the scene."""
import copy
import sys
import threading
from functools import cached_property, lru_cache
from pathlib import Path
from typing import NamedTuple

import numpy as np
from scipy.interpolate import PchipInterpolator, RegularGridInterpolator
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import farmland  # noqa: E402
import glen  # noqa: E402
import heights  # noqa: E402
import kit  # noqa: E402
import legs  # noqa: E402
import stretch  # noqa: E402
import strone  # noqa: E402
from glen import flat  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

# The way the road runs, in degrees to the right of north, after so many metres:
# out of the end of Bootham to the north west, round two bends between hedges, with
# the land from bend to bend, and at last down the hill over Loch Ness to where the
# road of the castle begins.
TURNS = np.array([(0., -50.), (40., -78.), (80., -84.), (130., -48.), (170., -14.), (210., 4.), (265., 2.), (325., -14.),
                  *zip(np.arange(445., 3930., 120.), [8., 26., 10., -14., -28., -10., 14., 30., 12., -16., -26., 4., 32., 10., -16., -28., -10., 16.,
                                                      32., 14., -14., -26., 2., 34., 46., 28., 52., 80., 50., 92.])])
LONG = 4045.
# So far from York hedges stand on both sides of the road, and nobody leaves it.
HEDGES = 300.
# how far their banks are from its middle
HEDGE = 6.4
# the pieces in their order, and the metres at which one goes over into the next.
# The first lies between the hedges before York, the last in the wood before the dyke.
NAMES = ('vale', 'wear', 'tweed', 'tay', 'mounth', 'ness')
LOCKS = np.array([130., 790., 1450., 2110., 2770., 3350., 4155.])
# half as long is the stretch in which the country changes
CHANGE = 75.
# So near to the road the land is that of the road, so far from it that of the scene.
NEAR, FAR = 150., 330.
# Seen from its scene the road is there for so many metres beyond the lock, and the
# hills of the scene have closed over it after so many.
SHUT, OVER = 170., 500.


class Stop(NamedTuple):
    """A house where one can sleep: its name, after how many metres of the road it
    stands, how far to the right of it, what kind it is, how long and deep, a seed,
    how far it is turned out of the line of the road, in degrees, and what its people live by."""
    name: str
    s: float
    off: float
    kind: str
    long: float
    deep: float
    seed: int
    turn: float
    work: str


STOPS = (Stop('cross', 1172., 19., 'cross', 12.4, 5.7, 21, 9., 'ponies'), Stop('ferry', 1728., -17., 'ferry', 10.6, 5.5, 22, -12., 'boatman'),
         Stop('carter', 2436., 21., 'croft', 13.4, 5.7, 23, 14., 'ponies'), Stop('hut', 3046., -15., 'croft', 8.6, 4.9, 24, -10., 'herds'))


def line():
    """Points of the road every half metre, from York to the gate of the castle."""
    last = strone.Way(*strone.WAYS[0]).points
    way = np.degrees(np.arctan2(*(last[4]-last[0])))
    s = np.arange(0., LONG+.1, .5)
    a = np.radians(PchipInterpolator([*TURNS[:, 0], LONG], [*TURNS[:, 1], way])(s))
    p = np.cumsum(np.stack([np.sin(a), np.cos(a)], 1)*.5, 0)
    return np.concatenate([(p-p[-1]+last[0])[:-1], last])


@lru_cache(1)
def beyond():
    """How far along the road a spot beside it lies, on a net of eight metres. Within a
    bend the nearest point of the road jumps from one side of it to the other. This is
    the mean of all points that are nearly as near, so the land has no step there."""
    p = line()
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    p, s = p[::12], s[::12]
    x, y = (np.arange(p[:, k].min()-520., p[:, k].max()+528., 8.) for k in (0, 1))
    out = np.empty((len(x), len(y)))
    for i, a in enumerate(x):
        d = np.sqrt((a-p[:, 0])**2+(y[:, None]-p[:, 1])**2)
        w = np.exp((d.min(1, keepdims=True)-d)/30.)
        out[i] = (w@s)/w.sum(1)
    return RegularGridInterpolator((x, y), out, bounds_error=False, fill_value=None), (x[0], y[0]), (x[-1], y[-1])


class Road(strone.Way):
    """The road with a width, wheel lines and use of its own in each country."""

    def __init__(self, points, kinds):
        self.points, self.kinds = points, kinds
        self.metres = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1))])
        self.tree = cKDTree(points)
        self.half, self.used, self.seed, self.level, self.wheels, self.burns = max(k.half for k in kinds), 1., 211, None, 1., ()
        self.rivers = []
        self.last = threading.local()

    def settle(self, height):
        if self.level is not None:
            return
        super().settle(height)
        # up to the ends of a bridge
        for q in self.rivers:
            far = np.maximum(abs(self.metres-q.s)-q.span, 0.)
            self.level = np.maximum(self.level, float(q.level[len(q.level)//2])+q.lift+.08-.010*far-.085*np.maximum(far-24., 0.))
        # the same road once more for each country, as wide and as worn as it is there
        self.takes = [copy.copy(self) for _ in self.kinds]
        for take, kind in zip(self.takes, self.kinds):
            take.half, take.wheels = kind.half, kind.wheels

    def cut(self, x, y, z, look):
        if self.level is None:
            return z
        d, s = self.at(x, y)
        near = d < self.half+6.
        # Under a bridge the river keeps its bed.
        for q in self.rivers:
            near &= abs(s-q.s) > q.span-.45
        near = np.where(near)[0]
        if not len(near):
            return z
        x, y, s = x[near], y[near], s[near]
        w, z = shares(s), z.copy()
        own = {name: v[near] for name, v in look.items()}
        high, sums = np.zeros(len(near)), {name: np.zeros(len(near)) for name in own}
        for k, take in enumerate(self.takes):
            on = np.where(w[:, k] > 0.)[0]
            if not len(on):
                continue
            some = {name: v[on] for name, v in own.items()}
            high[on] += w[on, k]*strone.Way.cut(take, x[on], y[on], z[near[on]], some)
            for name in sums:
                sums[name][on] += w[on, k]*some[name]
        z[near] = high
        for name, v in sums.items():
            look[name][near] = v
        return z

    def at(self, x, y):
        """How far beside the road a point lies, and how far along it. What asks
        does so many times for the same points."""
        last = getattr(self.last, 'asked', None)
        if last is None or len(last[0]) != len(x) or not (np.array_equal(last[0], x) and np.array_equal(last[1], y)):
            far, k = self.tree.query(np.stack([x, y], 1))
            last = self.last.asked = x.copy(), y.copy(), far, self.metres[k]
        return last[2], last[3]


def shares(s):
    """How much of the land at so many metres is of each country."""
    edge = np.clip((np.asarray(s, float)[:, None]-LOCKS[None, 1:-1])/CHANGE, -1., 1.)
    up = np.concatenate([np.ones((len(edge), 1)), smooth(.5+.5*edge), np.zeros((len(edge), 1))], 1)
    return np.maximum(up[:, :-1]-up[:, 1:], 0.)


class River(farmland.Burn):
    """A water that crosses the road: where, how it runs, half its width, and how
    deep it is on the ford."""
    reach = 60.

    def __init__(self, road, s, turn, half, deep, seed, over='', span=0., lift=0., long=330.):
        self.boat, self.over, self.span, self.lift = over == 'boat', over if span else '', span, lift
        k = int(np.searchsorted(road.metres, s))
        d = kit.unit(road.points[k+2]-road.points[k-2])
        a = np.arctan2(d[1], d[0])+np.radians(turn)
        t = np.arange(-long, long+1., 30.)
        bend = 26.*np.sin(t/71.+seed)*smooth((abs(t)-25.)/90.)
        across, on = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        super().__init__(road.points[k]+t[:, None]*across+bend[:, None]*on, half, .5, seed)
        self.s, self.ford = s, deep
        # the road on both sides of it
        self.shore = road.points[max(k-int(2*half)-70, 0):k+int(2*half)+71:4]

    def settle(self, height):
        """It is level, but for a hand on a hundred metres, and lies below both
        ends of the ford."""
        if self.level is not None:
            return
        mid = int(np.argmin(np.hypot(*(self.at-self.at[len(self.at)//2]).T)))
        # Nothing beside its ford lies deeper than the water.
        low = min(float(np.median(height(*self.at[mid-30:mid+31].T)))-.55, float(height(*self.shore.T).min())-.15)
        self.level = low-.0010*(np.arange(len(self.at))-mid)

    def out(self, x, y):
        """Metres from its edge, less than nought in the water, up to 40."""
        far = np.full(len(x), 40.)
        on, off, _ = self.near(x, y, self.half+40.)
        far[on] = abs(off)-self.half*(1.+.35*(blots(np.stack([x[on], y[on], 0.*off], 1), 14., self.seed)-.5))
        return far

    def cut(self, x, y, z, look):
        if self.level is None:
            return z
        on, off, k = self.near(x, y, self.half+self.reach)
        if not len(on):
            return z
        p = np.stack([x[on], y[on], 0.*off], 1)
        out = abs(off)-self.half*(1.+.35*(blots(p, 14., self.seed)-.5))
        level = self.level[k]
        bed = level-self.ford*smooth(-out/2.4)+.07*(noise(p, .9, self.seed+1)-.5)
        # a beach of stones, then the bank, and a flat beside it that floods have made
        bank = level+.16*np.maximum(out, 0.)+.9*smooth((out-3.)/4.)
        w = 1.-smooth((out-10.)/(self.reach-14.))
        z = z.copy()
        flat_ = np.where(out < 0., bed, np.minimum(bank, np.maximum(z[on], level+.10*out)))
        z[on] += w*(flat_-z[on])
        look['stream'][on] = np.maximum(look['stream'][on], smooth((1.6-out)/1.2))
        look['wet'][on] = np.maximum(look['wet'][on], smooth((4.-out)/3.))
        return z


class Country(stretch.Stretch):
    """One of the six. zero is the middle of its road. The survey is laid so that
    this spot of it, metres east and north of its own zero, comes to lie there, and
    is turned so far to the left that its valley runs with the road."""
    survey, spot, turned = 'border', (0., 0.), 0.

    def __init__(self, k):
        self.k, self.leg = k, legs.Leg(self.survey)
        self.rock, self.steads, self.ways, self.damp = stretch.NoRock(), [], [], None
        self.up = 0.

    def set_on(self, road):
        self.road_ = road
        s = .5*(LOCKS[self.k]+LOCKS[self.k+1])
        self.zero = road.points[int(np.searchsorted(road.metres, s))]

    def away(self, x, y):
        return self.road_.at(np.ravel(x), np.ravel(y))[0]

    def lie(self, x, y, z):
        p = flat(x, y)
        return 1.6*(noise(p, 62., 11)-.5)+.9*(noise(p, 21., 12)-.5)+.30*(noise(p, 6., 13)-.5)+.15*(blots(p, 1.8, 14)-.5)+.07*(blots(p, .7, 15)-.5)

    def lying(self, x, y):
        x, y = np.asarray(x, float)-self.zero[0], np.asarray(y, float)-self.zero[1]
        c, s = np.cos(self.turned), np.sin(self.turned)
        return self.leg.at(self.spot[0]+x*c+y*s, self.spot[1]+y*c-x*s)+self.up

    def base(self, x, y):
        z = self.lying(x, y)
        return z+self.lie(x, y, z)


class Vale(Country):
    """The king's forest on flat clay, and at its end the open fields of the vale."""
    name, survey = 'vale', 'galtres'
    soil, grass = stretch.Galtres.soil, stretch.Galtres.grass
    wheels, half, lush = .13, 2.1, .60
    churned = stretch.Galtres.churned

    def shaped(self, x, y, z, look):
        on, off, run = self.road_.near(x, y, 9.)
        p = np.stack([x[on], y[on], 0.*off], 1)
        there = smooth((run-HEDGES-10.)/40.)*smooth((600.-run)/40.)
        cut = there*np.exp(-((off-4.1-.5*(noise(p, 7., 91)-.5))/.75)**2)
        z = z.copy()
        z[on] += -.62*cut+.24*there*np.exp(-((off-5.6)/.8)**2)
        # Before York the lane lies between two banks, a hedge on each.
        lane = smooth((HEDGES+15.-run)/30.)
        bump = .22*(noise(p, 1.9, 92)-.5)+.5*(noise(p, 6.5, 93)-.5)
        z[on] += lane*.95*np.exp(-((abs(off)-HEDGE-bump)/.85)**2)
        look['wet'][on] = np.maximum(look['wet'][on], cut)
        look['bare'][on] = np.maximum(look['bare'][on], .6*cut)
        return z

    def wooded(self, x, y, z):
        p = flat(x, y)
        far, s = self.road_.at(np.ravel(x), np.ravel(y))
        much = .55*blots(p, 47., 51)+.45*blots(p, 19., 52)
        return smooth((much-.36)/.16)*smooth((far-7.)/8.)*smooth((s-HEDGES-20.)/50.)*smooth((610.-s)/50.)


class Wear(Country):
    """The long hill before Durham: grazing, old ridges, thorns, and oak in the denes."""
    name = survey = 'wear'
    turned = .5
    soil = np.array([[.205, .155, .108], [.098, .074, .054]])
    grass = np.array([[.092, .110, .028], [.166, .144, .054]])
    wheels, half, lush, turf = .10, 2.0, .55, 22.

    def shaped(self, x, y, z, look):
        p = flat(x, y)
        far = smooth((self.away(x, y)-9.)/4.)*smooth((330.-self.away(x, y))/60.)
        turn = 2.*np.pi*(x*.52+y*.85+2.4*np.sin(x/51.))/8.1
        return z+far*smooth((blots(p, 105., 192)-.46)/.1)*.18*np.cos(turn)

    def wooded(self, x, y, z):
        p = flat(x, y)
        return smooth((.6*blots(p, 74., 151)+.4*blots(p, 23., 152)-.60)/.08)*smooth((self.away(x, y)-14.)/14.)

    def bracken(self, x, y, z):
        p = flat(x, y)
        return smooth((.6*blots(p, 33., 155)+.4*blots(p, 10., 156)-.66)/.06)*smooth((self.away(x, y)-12.)/8.)


class Tweed(Country):
    """The coast before Berwick, the river, and the fields beyond it that lie waste."""
    name = survey = 'tweed'
    turned = -.09
    soil, grass, turf = stretch.Border.soil, stretch.Border.grass, 28.
    wheels, half = .085, 1.9

    def shaped(self, x, y, z, look):
        p, d = flat(x, y), self.away(x, y)
        far = smooth((420.-d)/90.)*smooth((d-9.)/4.)
        turn = 2.*np.pi*(x*.93+y*.37+1.8*np.sin(y/44.))/7.4
        return z+far*smooth((blots(p, 90., 92)-.38)/.1)*.17*np.cos(turn)

    def bracken(self, x, y, z):
        p = flat(x, y)
        return smooth((.6*blots(p, 36., 55)+.4*blots(p, 11., 56)-.62)/.06)*smooth((self.away(x, y)-16.)/8.)


class Tay(Country):
    """Where the hills begin: a broad river, then oak and birch on their feet."""
    name = survey = 'tay'
    turned = -.23
    soil = np.array([[.190, .150, .112], [.086, .068, .050]])
    grass = np.array([[.088, .104, .028], [.150, .126, .044]])
    wheels, half, lush = .06, 1.5, .56

    def wooded(self, x, y, z):
        p = flat(x, y)
        d, s = self.road_.at(np.ravel(x), np.ravel(y))
        much = .55*blots(p, 58., 251)+.45*blots(p, 21., 252)
        return smooth((much-.62+.26*smooth((s-2385.)/160.))/.14)*smooth((d-6.)/9.)

    def bracken(self, x, y, z):
        p = flat(x, y)
        return smooth((.6*blots(p, 31., 255)+.4*blots(p, 9., 256)-.50)/.08)*smooth((self.away(x, y)-3.)/5.)*smooth((self.road_.at(np.ravel(x), np.ravel(y))[1]-2365.)/120.)


class Mounth(Country):
    """The pass: hummocks of gravel, black peat, heather and yellow grass."""
    name, survey, spot, turned = 'mounth', 'drumochter', (-350., -350.), .37
    soil, grass = stretch.Drumochter.soil, stretch.Drumochter.grass
    wheels, half, stones = 0., .80, 1.
    heath, ling = stretch.Drumochter.heath, stretch.Drumochter.ling

    def lie(self, x, y, z):
        p, d = flat(x, y), self.away(x, y)
        knolls = np.maximum(blots(p, 27., 93)*.62+blots(p, 13., 94)*.38-.46, 0.)*21.
        return super().lie(x, y, z)+smooth((700.-d)/400.)*smooth((d-3.5)/9.)*knolls

    def shaped(self, x, y, z, look):
        p, d = flat(x, y), self.away(x, y)
        run = 1.-abs(2.*(.6*noise(p*[1., .45, 0.], 7.5, 97)+.4*blots(p, 5.2, 98))-1.)
        hag = smooth((run-.90+.05*(noise(p, 1.1, 105)-.5))/.035)*smooth((blots(p, 31., 106)-.42)/.1)*smooth((600.-d)/300.)*smooth((d-2.3)/1.7)
        z = z-.52*hag*(.6+.8*noise(p, 1.4, 99))+hag*(.12*(noise(p, .55, 107)-.5)+.05*(noise(p, .2, 108)-.5))
        look['peat'], look['bare'] = hag, np.maximum(look['bare'], .9*hag)
        look['wet'] = np.maximum(look['wet'], hag*smooth((blots(p, 5., 100)-.55)/.1))
        look['rock'] = smooth((blots(p, 19., 104)*.6+blots(p, 5., 105)*.4-.70)/.05)*(1.-hag)*smooth((d-2.3)/1.7)
        return z


class Ness(Country):
    """The hill over Loch Ness and the wood at its foot: the land of the castle itself."""
    name, wheels, half, stones, up = 'ness', 0., 1.25, 0., 0.

    def __init__(self, k):
        self.k, self.zero = k, np.zeros(2)
        self.glen = it = glen.Glen()
        self.lush = it.lush
        for line_ in [*it.burns, *it.ways]:
            line_.settle(it.height)

    def set_on(self, road):
        self.road_ = road

    def lying(self, x, y):
        return self.glen.lying(x, y)

    def base(self, x, y):
        return self.glen.base(x, y)

    def shaped(self, x, y, z, look):
        it = self.glen
        z = farmland.tilled(x, y, it.levelled(x, y, it.rock.shape(x, y, z, look), look), look)
        for q in it.burns:
            z = q.cut(x, y, z, look)
        # all its ways but the one that this road is
        for q in it.ways[1:]:
            z = q.cut(x, y, z, look)
        return z

    def cover(self, x, y, look, steep):
        return self.glen.cover(x, y, look, steep)

    def wooded(self, x, y, z):
        return self.glen.wooded(x, y, z)

    def bracken(self, x, y, z):
        return self.glen.bracken(x, y, z)

    def ling(self, x, y, z):
        return self.glen.ling(x, y, z)


class North(stretch.Stretch):
    """All of it. scene says whose far country is seen, by its number, or none for
    the land of the road alone."""
    close, broad, turf = .72, (17., 30.), 18.
    bed = -1e9

    def __init__(self, scene=None):
        self.scene = scene
        self.kinds = [make(k) for k, make in enumerate((Vale, Wear, Tweed, Tay, Mounth, Ness))]
        self.rock, self.steads = stretch.NoRock(), []
        road = Road(line(), self.kinds)
        for kind in self.kinds:
            kind.set_on(road)
        # Each country is lifted so that the road goes from one into the next on a level.
        for a, b, s in list(zip(self.kinds[:-1], self.kinds[1:], LOCKS[1:-1]))[::-1]:
            at = road.points[int(np.searchsorted(road.metres, s))][:, None]
            a.up = float(b.lying(*at)[0]-a.lying(*at)[0])+a.up
        self.ways = [road]
        self.burns = [River(road, *row) for row in RIVERS]
        road.rivers = [q for q in self.burns if q.over]
        # Everything beside the road lies the same in all scenes.
        self.scene = None
        for q in self.burns:
            q.settle(self.plain)
        self.steads = [self.home_of(stop) for stop in STOPS]
        # from the road to each door, and on to where the horses stand
        for stop, (at, d, _, long, deep, seed) in zip(STOPS, self.steads):
            side = np.array([-d[1], d[0]])
            there = lambda u, v, at=at, d=d, side=side: at+u*d+v*side
            step = there((-.13 if stop.kind == 'croft' else -.17)*long, -.5*deep-.7)
            out = self.beside_road(stop.s-4., .8*np.sign(stop.off))
            self.ways.append(strone.Way([out, .5*(out+step)+.9*d, step], .85, 1., 500+seed))
            self.ways.append(strone.Way([step+.6*d, there(.18*long, -.5*deep-1.7), there(.5*long+1.6, -.5*deep-1.5), there(.5*long+3.6, -.5*deep+1.9)], .8, .8, 520+seed))
        for way in self.ways:
            way.settle(self.height)
        self.scene = scene

    def beside_road(self, s, off):
        """A point so far to the right of the road after so many metres."""
        road = self.ways[0]
        k = int(np.searchsorted(road.metres, s))
        d = kit.unit(road.points[k+4]-road.points[k-4])
        return road.points[k]+off*np.array([d[1], -d[0]])

    def home_of(self, stop):
        """How a house lies: its middle, the way it runs with its front to the road at
        negative y, the height of its floor, its length and depth, and a seed."""
        at = self.beside_road(stop.s, stop.off)
        k = int(np.searchsorted(self.ways[0].metres, stop.s))
        d = kit.unit(self.ways[0].points[k+4]-self.ways[0].points[k-4])*-np.sign(stop.off)
        c, s = np.cos(np.radians(stop.turn)), np.sin(np.radians(stop.turn))
        d = np.array([d[0]*c-d[1]*s, d[0]*s+d[1]*c])
        u, v = (q.ravel() for q in np.meshgrid(np.linspace(-.5, .5, 7)*stop.long, np.linspace(-.5, .5, 5)*stop.deep))
        z = self.plain(at[0]+u*d[0]-v*d[1], at[1]+u*d[1]+v*d[0])
        return at, d, float(np.percentile(z, 48)), stop.long, stop.deep, stop.seed

    def road(self):
        return self.ways[0]

    def spanned(self, x, y, room):
        """Whether a bridge is so near."""
        d, s = self.ways[0].at(x, y)
        return (d < room) & np.any([abs(s-q.s) < q.span+2. for q in self.ways[0].rivers], 0)

    def built(self, x, y):
        """How far the next house is, and how far the next path to one, up to 60 metres."""
        out, path = np.full(len(x), 60.), np.full(len(x), 60.)
        for at, d, _, long, deep, _ in self.steads:
            u, v = (x-at[0])*d[0]+(y-at[1])*d[1], (y-at[1])*d[0]-(x-at[0])*d[1]
            out = np.minimum(out, np.maximum(abs(u)-.5*long, abs(v)-.5*deep))
        for way in self.ways[1:]:
            on, off, _ = way.near(x, y, 60.)
            path[on] = np.minimum(path[on], abs(off)-way.half)
        return out, path

    def beside(self, x, y, most=60.):
        """How far the trodden earth of the road is, up to so many metres."""
        d, s = self.ways[0].at(x, y)
        return np.minimum(d-shares(s)@np.array([kind.half for kind in self.kinds]), most)

    @cached_property
    def locks(self):
        road = self.ways[0]
        return np.array([road.points[min(int(np.searchsorted(road.metres, s)), len(road.points)-1)] for s in LOCKS])

    @cached_property
    def own(self):
        """The road through the part of this scene, a point every twenty metres."""
        road = self.ways[0]
        s = np.arange(LOCKS[self.scene], LOCKS[self.scene+1]+1., 20.)
        return np.stack([np.interp(s, road.metres, road.points[:, k]) for k in (0, 1)], 1)

    def gone(self, x, y):
        """One far from the part of this scene: nobody sees the road there, and the hills
        close over it."""
        far = np.zeros(len(x))
        if self.scene is not None:
            for k in range(0, len(x), 100000):
                a, b = x[k:k+100000, None], y[k:k+100000, None]
                far[k:k+100000] = np.sqrt(((a-self.own[:, 0])**2+(b-self.own[:, 1])**2).min(1))
        return smooth((far-SHUT)/(OVER-SHUT))

    def mixed(self, x, y):
        """How much each country has of a point: near the road by the metres along
        it, far from it that of the scene."""
        d, s = self.ways[0].at(x, y)
        net, low, high = beyond()
        aside = net(np.clip(np.stack([x, y], 1), low, high)) if len(d) else s
        # On the road itself and at both its ends it is the metre there.
        s = s+(aside-s)*smooth((d-40.)/60.)*smooth(s/60.)*smooth((LOCKS[-1]-s)/200.)
        w = shares(s)
        if self.scene is not None:
            far = np.maximum(smooth((d-NEAR)/(FAR-NEAR)), self.gone(x, y))[:, None]
            w = w*(1.-far)
            w[:, self.scene] += far[:, 0]
        return d, s, w

    def each(self, w, make, *args):
        """The sum over the countries of what make gives for each of them."""
        if not len(w):
            # what one point would get, without the point
            got = self.each(shares(np.zeros(1)), make, *(np.zeros((1, *a.shape[1:])) for a in args))
            return [g[:0] for g in got] if isinstance(got, list) else got[:0]
        out = None
        for k, kind in enumerate(self.kinds):
            on = np.where(w[:, k] > 0.)[0]
            if not len(on):
                continue
            got = make(kind, *(a[on] for a in args))
            got = got if isinstance(got, tuple) else (got, )
            if out is None:
                out = [np.zeros((len(w), *g.shape[1:])) for g in got]
            for o, g in zip(out, got):
                o[on] += (w[on, k].reshape(-1, *[1]*(g.ndim-1)))*g
        return out if len(out) > 1 else out[0]

    def screens(self, x, y):
        """The bank round each lock, with a gap for the road."""
        road, z = self.ways[0], np.zeros(len(x))
        for k, at in enumerate(self.locks[1:-1]):
            r = np.hypot(x-at[0], y-at[1])
            on = np.where(r < 210.)[0]
            if len(on):
                d, _ = road.at(x[on], y[on])
                p = flat(x[on], y[on])
                high = 7.5+5.*(blots(p, 41., 401+k)-.5)
                z[on] += high*np.exp(-((r[on]-105.-22.*(blots(p, 60., 411+k)-.5))/34.)**2)*smooth((d-7.)/24.)
        return z

    def plain(self, x, y):
        """The land without its waters and its road."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        d, s, w = self.mixed(x, y)
        return self.each(w, lambda kind, a, b, *at: self.eased(kind, kind.base(a, b), *at), x, y, d, s, self.gone(x, y))+self.screens(x, y)

    @cached_property
    def middle(self):
        """How high the land lies under the road, every eight metres."""
        road = self.ways[0]
        s = np.arange(0., road.metres[-1], 8.)
        x, y = (np.interp(s, road.metres, road.points[:, k]) for k in (0, 1))
        z = self.each(shares(s), lambda kind, a, b: kind.base(a, b), x, y)
        near = np.exp(-(np.arange(-20, 21)*8./60.)**2)
        return s, np.convolve(np.pad(z, 20, mode='edge'), near/near.sum(), 'valid')

    def eased(self, kind, z, d, s, gone):
        """Heights so far from the road that they rise from it as a hillside, and never
        as a wall: beyond its own part it goes through the hills of the survey."""
        e = np.maximum(d-NEAR, 0.)
        most = 30.+.30*e+.00035*e*e
        if kind.k == 5:
            # The shore of the loch is as steep as it is, and the same at the castle.
            most = most+2000.*smooth((s-LOCKS[5]+70.)/70.)
        most = most+2000.*gone*gone
        level = np.interp(s, *self.middle)
        return level+(z-level)/(1.+((z-level)/most)**6)**(1./6.)

    def form(self, x, y):
        x, y = (np.asarray(v, float).ravel() for v in np.broadcast_arrays(x, y))
        keys = ('bare', 'rock', 'wet', 'court', 'plough', 'stream', 'peat', 'snow')
        look = {k: np.zeros(len(x)) for k in keys}
        look['way'] = np.full(len(x), 99.)
        d, s, w = self.mixed(x, y)
        up, gone = self.screens(x, y), self.gone(x, y)

        def made(kind, a, b, c, *at):
            own = {k: np.zeros(len(a)) for k in keys}
            own['way'] = np.full(len(a), 99.)
            z = kind.shaped(a, b, self.eased(kind, kind.base(a, b), *at)+c, own)
            return (z, own['way'], *(own[k] for k in keys))
        z, look['way'], *rest = self.each(w, made, x, y, up, d, s, gone)
        look.update(zip(keys, rest))
        keep = 1.-smooth(2.*gone)
        for q in self.burns:
            if self.scene is None or LOCKS[self.scene]-200. < q.s < LOCKS[self.scene+1]+200.:
                was = {k: look[k].copy() for k in ('stream', 'wet')}
                z = z+(q.cut(x, y, z, look)-z)*keep
                for k, v in was.items():
                    look[k] = v+(look[k]-v)*keep
        # Nothing grows on the stones of a river.
        look['bare'] = np.maximum(look['bare'], look['stream'])
        z = np.where(gone < .5, glen.Glen.levelled(self, x, y, z.copy(), look), z)
        # Where the hills have closed over the road there is none.
        there = gone < .5
        if there.all():
            for way in self.ways:
                z = way.cut(x, y, z, look)
        elif there.any():
            part, own = {k: v[there] for k, v in look.items()}, z[there]
            for way in self.ways:
                own = way.cut(x[there], y[there], own, part)
            z = z.copy()
            z[there] += (own-z[there])*smooth((.5-gone[there])/.2)
            for k, v in part.items():
                look[k][there] = v
        z = z+self.each(w, lambda kind, p, bare, way, wet: kind.churned(p, dict(bare=bare, way=way, wet=wet)), flat(x, y), look['bare'], look['way'], look['wet'])
        if self.damp is not None:
            look['wet'] = np.maximum(look['wet'], self.damp.at(x, y))
        if self.scene is not None:
            r = np.hypot(*(np.stack([x, y])-self.kinds[self.scene].zero[:, None]))
            z = np.where(r > 2500., z-heights.drop(r), z)
        look['z'] = z
        return look

    def lying(self, x, y):
        shape, x, y = np.shape(x), np.ravel(np.asarray(x, float)), np.ravel(np.asarray(y, float))
        _, _, w = self.mixed(x, y)
        return self.each(w, lambda kind, a, b: kind.lying(a, b), x, y).reshape(shape)

    def cover(self, x, y, look, steep):
        _, _, w = self.mixed(x, y)
        names = list(look)
        tone, share, rough, kind = self.each(w, lambda one, a, b, c, *v: one.cover(a, b, dict(zip(names, v)), c), x, y, steep, *(look[k] for k in names))
        # the stones of the rivers, brown with slime where they are always wet
        p = flat(x, y)
        bed = np.clip(look['stream'], 0., 1.)
        stones = np.array([.176, .152, .124])*np.exp(.55*(noise(p, .9, 84)-.5)+.5*(noise(p, .27, 85)-.5))[:, None]
        tone = tone+(stones-tone)*(.9*bed)[:, None]
        kind = np.stack([np.maximum(kind[:, 0], bed-.55), kind[:, 1]], 1)
        return tone, share*(1.-bed), rough, kind

    def _sum(self, name, x, y, z):
        shape, x, y = np.shape(x), np.ravel(np.asarray(x, float)), np.ravel(np.asarray(y, float))
        z = np.broadcast_to(np.ravel(z), x.shape)
        _, _, w = self.mixed(x, y)
        return self.each(w, lambda kind, a, b, c: getattr(kind, name)(a, b, c), x, y, z).reshape(shape)

    def wooded(self, x, y, z):
        out = self._sum('wooded', x, y, z)
        # trees on the banks that shut the view
        a, b = np.ravel(np.asarray(x, float)), np.ravel(np.asarray(y, float))
        for at in self.locks[1:-1]:
            r = np.hypot(a-at[0], b-at[1])
            on = np.where((r < 190.) & (r > 30.))[0]
            if len(on):
                d, _ = self.ways[0].at(a[on], b[on])
                out[on] = np.maximum(out[on], smooth((r[on]-34.)/24.)*smooth((190.-r[on])/40.)*smooth((d-5.)/7.))
        return out

    def bracken(self, x, y, z):
        return self._sum('bracken', x, y, z)

    def ling(self, x, y, z):
        return self._sum('ling', x, y, z)

    def share_of(self, name, x, y):
        """How much of a point one country has, for what grows only there."""
        return self.mixed(np.asarray(x, float), np.asarray(y, float))[2][:, NAMES.index(name)]


# where a water crosses the road: metres, degrees to it, half its width, depth on
# the ford, seed. The Swale, the Wear, the Tweed, the Tay and the Spey.
# Then what goes over it: a bridge of stone or of oak, half as long, and how high its
# ends lie over the water; or a boat for carts.
RIVERS = ((640., 78., 5.5, .35, 1), (985., 97., 8., .40, 2, 'stone', 16., 2.0), (1825., 84., 17., .50, 3, 'boat'), (2295., 101., 19., .50, 4, 'oak', 24.8, 1.9),
          (3165., 80., 10., .45, 5))
