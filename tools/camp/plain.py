"""The land round the village of the camp: a small valley in the high plain north of the
Duero, in the last days of July. The village stands on a tongue of higher ground with the
castle at its western end. Before its upper gate lie the threshing floors, below them a
brook with poplars, and beyond it stubble and fallow rise again to the level of the plain.

x is east and y is north, in metres from the middle of the street, and z is metres
above it. docs/history/camp.md says what is known of such a place."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import stretch  # noqa: E402
import strone  # noqa: E402
import village  # noqa: E402
from glen import flat  # noqa: E402
from quick import blots, noise  # noqa: E402
from scipy import ndimage  # noqa: E402
from weather import smooth  # noqa: E402

# The middle of the street from the lower gate, where it bends in behind the houses, to the
# upper one, where the road goes out between the threshing floors and down to the brook.
STREET = np.array([(-120., -70.), (-72., -57.), (-40., -50.5), (-20., -44.5), (-7., -37.5), (-1.2, -28.), (.3, -18.), (.9, -7.), (.5, 4.), (-.4, 14.),
                   (.8, 24.), (6.2, 32.5), (15., 38.3), (30., 41.9), (44., 45.8), (62., 50.), (86., 56.), (112., 66.), (140., 78.), (190., 90.)])
#: The ground within the wall of the village, and the tongue of high ground with the threshing floors.
VILLAGE = np.array([*village.RING['south and east'], *village.RING['north'], *(tuple(village.courts()[0][k]) for k in (1, 2, 3)), *(tuple(village.courts()[1][k]) for k in (0, 1)),
                    *village.RING['west'][1:]])
TONGUE = np.array([*village.RING['south and east'][:-2], (47., 21.), (70., 25.), (90., 36.), (92., 56.), (80., 76.), (52., 76.), (35., 66.), *village.RING['north'][1:],
                   *(tuple(village.courts()[0][k]) for k in (1, 2, 3)), *(tuple(village.courts()[1][k]) for k in (0, 1)), *village.RING['west'][1:]])
#: The brook: it comes round the tongue from the north and has no water left but in its deepest places.
BROOK = np.array([(-190., 176.), (-120., 150.), (-62., 142.), (-4., 148.), (52., 142.), (104., 124.), (136., 88.), (147., 44.), (141., -4.), (150., -56.), (143., -118.), (160., -190.)])


CASTLE = np.array([tuple(village.courts()[k][j]) for k, j in ((0, 0), (0, 1), (0, 2), (0, 3), (1, 0), (1, 1))])


class Brook(strone.Way):
    """The bed of the brook, as far as one sees it from the floors."""

    def cut(self, x, y, z, look):
        return z


class Country:
    """Metres above the street, before anybody has trodden it."""
    sea = 700.

    def at(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        shape = np.broadcast(x, y).shape
        p = flat(*(v.ravel() for v in np.broadcast_arrays(x, y)))
        r = np.hypot(p[:, 0], p[:, 1])
        # The river has left a wide floor and the high plain in pieces beside it.
        table = smooth((blots(p, 2700., 11)-.60)/.045)*smooth((r-2300.)/900.)
        z = 86.*table+9.*(noise(p, 1500., 12)-.5)*smooth((r-420.)/700.)+.0045*p[:, 0]*smooth((300.-r)/120.)
        return (z+self.valley(p, r)).reshape(shape)

    @staticmethod
    def valley(p, r):
        """The tongue of the village, the ground that falls away round it, and the sides of the
        valley, which are lower towards the evening sun."""
        x, y = p[:, 0], p[:, 1]
        z = np.zeros(len(p))
        on = r < 900.
        x, y, q = x[on], y[on], p[on]
        off = -strone.signed(TONGUE, x, y)
        down = -6.2*smooth((off+2.)/(58.+24.*(blots(q, 90., 61)-.5)))
        evening = smooth(1.-abs(np.arctan2(y-2., .4-x)-.32)/.75)*(x < 0.)
        up = (13.*(1.-.80*evening)+5.*(blots(q, 190., 62)-.5))*smooth((off-112.-50.*(blots(q, 120., 63)-.5))/190.)
        # The castle has the highest place.
        seat = -strone.signed(CASTLE, x, y)
        z[on] = down+up+3.3*smooth((13.-seat)/13.)
        # Between it and the northern houses the ground is hollow, and the evening sun comes in there.
        d = np.hypot(x-.4, y-1.9)
        z[on] -= 2.5*smooth((d-27.)/17.)*smooth((.40-abs(np.arctan2(y-1.9, .4-x)-.32))/.22)*smooth((120.-d)/60.)
        # Further out the land is the high plain again.
        return z+(6.8-z)*smooth((r-420.)/400.)


class Street(strone.Way):
    """The street and the road, as soft as dry dust lies. The sun of a summer evening
    stands three to nine degrees high, so whatever is steeper than a slope of about 0.08
    throws a shadow, and whatever is shorter than four cells of the net throws one with
    the corners of the net. So there are only broad waves here and wide wheel marks, and
    all that is smaller is in the map of the dust (adobe.py)."""

    def cut(self, x, y, z, look):
        if self.level is None:
            return z
        on, off, run = self.near(x, y, self.half+5.)
        if not len(on):
            return z
        p = np.stack([x[on], y[on], 0.*off], 1)
        half = self.half*(1.+.62*(blots(p, 7., self.seed)-.5)+.26*(blots(p, 1.9, self.seed+1)-.5))
        out = abs(off)-half
        end = smooth(np.minimum(run, self.metres[-1]-run)/3.)
        level = np.interp(run, self.metres, self.level)-.10*self.used
        bed = level+.016*(noise(p, 1.1, self.seed+2)-.5)+.030*np.clip(off/half, -1., 1.)**2
        # Far from where anybody walks the net is too wide for wheel marks, and their colour is enough.
        fine = smooth((62.-np.hypot(p[:, 0]-8., p[:, 1]-2.))/14.)
        for side, much in ((0., 1.), (.62*np.sin(run/23.+self.seed), .55)):
            line = off-side-.35*(noise(np.stack([run, 0.*run, 0.*run], 1), 9., self.seed+7)-.5)
            # Each wheel has a line of its own, now deep, now worn away.
            own = p+np.sign(line)[:, None]*[17., 5., 0.]
            line = line+.07*(noise(own, .85, self.seed+12)-.5)
            wide = .215*(.80+.40*noise(own, 1.6, self.seed+14))
            rut = np.exp(-((abs(line)-.73)/wide)**2)
            worn = smooth((.6*noise(own, 3.4, self.seed+8)+.4*noise(own, 1.2, self.seed+15)-.24)/.46)
            bed -= fine*self.wheels*much*worn*(rut-.25*np.exp(-((abs(line)-.73-1.9*wide)/wide)**2))
            look['wet'][on] = np.maximum(look['wet'][on], rut*much*smooth((blots(p, 4.1, self.seed+9)-.38)/.34)*smooth(-out/.5))
        w = smooth(1.-out/np.maximum(2.2+.8*abs(z[on]-level), .5))*end
        z = z.copy()
        z[on] += w*(bed+.55*np.maximum(out, 0.)*np.sign(z[on]-bed)*smooth(abs(z[on]-bed)/.3)-z[on])*smooth((6.-out)/.5)
        # From the bare middle it fades through earth that is trodden now and then into the grass.
        bare = smooth((.95-out+1.0*(noise(p, .85, self.seed+4)-.5)+.75*(noise(p, .27, self.seed+5)-.5)+.4*(noise(p, .10, self.seed+10)-.5))/(1.1+.55*self.half))*self.used
        look['bare'][on] = np.maximum(look['bare'][on], bare*end)
        look['way'][on] = np.minimum(look['way'][on], out)
        look['wet'][on] = np.maximum(look['wet'][on], smooth((blots(p, 3.3, self.seed+6)*.75+noise(p, .8, self.seed+11)*.25-.50)/.38)*bare**2)
        return z


class Plain(stretch.Stretch):
    name, seed = 'camp', 7
    # clay with much sand, pale when it is dry
    soil = np.array([[.500, .390, .268], [.300, .222, .148]])
    grass = np.array([[.285, .222, .105], [.385, .305, .160]])
    wheels, half, stones = .021, 2.15, 0.
    turf, lush, close, broad = 7., .30, .95, (9., 20.)

    def __init__(self):
        self.leg, self.rock, self.steads = Country(), stretch.NoRock(), []
        self.ways = [Street(STREET, self.half, .62, 300+self.seed, self.wheels)]
        # where the walls stand: the middle of each and half of its thickness, for the earth at their feet
        self.feet, self.near_feet = [], None
        self.brook = Brook(BROOK, 1.6, 1., 777)
        # threshing floors: the middle, how wide, and how high each one lies
        self.floors = []
        # how far a place lies from where anybody goes, once that is known
        self.away = None

    def foot(self, x, y, step=.0625, reach=3.):
        """Metres to the next wall, from a map, for the land is asked for it very often."""
        if self.near_feet is None:
            ends = np.array([q for a, b, _ in self.feet for q in (a, b)])
            lo = np.floor(ends.min(0)-reach-1.)
            n = np.ceil((ends.max(0)+reach+1.-lo)/step).astype(int)
            far = np.full(n, 9., 'f4')
            for a, b, wide in self.feet:
                i0, i1 = (np.clip(np.round((q-lo)/step).astype(int), 0, n) for q in (np.minimum(a, b)-reach, np.maximum(a, b)+reach))
                u, v = np.meshgrid(*(lo[k]+np.arange(i0[k], i1[k])*step for k in (0, 1)), indexing='ij')
                d = b-a
                t = np.clip(((u-a[0])*d[0]+(v-a[1])*d[1])/(d@d), 0., 1.)
                box = far[i0[0]:i1[0], i0[1]:i1[1]]
                np.minimum(box, np.hypot(u-a[0]-t*d[0], v-a[1]-t*d[1])-wide, out=box)
            self.near_feet = lo, step, far
        lo, step, far = self.near_feet
        return ndimage.map_coordinates(far, [(x-lo[0])/step, (y-lo[1])/step], order=1, mode='constant', cval=9.)

    def lie(self, x, y, z):
        p = flat(x, y)
        near = smooth((1500.-np.hypot(x, y))/900.)
        return near*(.30*(noise(p, 47., 13)-.5)+.16*(noise(p, 13., 14)-.5)+.045*(blots(p, 4.2, 15)-.5)+.010*(blots(p, 1.4, 16)-.5))

    def inside(self, x, y):
        """How deep in the village a place lies, in metres, and less than nought outside."""
        return strone.signed(VILLAGE, np.asarray(x, float), np.asarray(y, float))

    def shaped(self, x, y, z, look):
        z = np.array(z, float)
        p = flat(x, y)
        deep = self.inside(x, y)
        trodden = smooth((deep+4.+5.*(blots(p, 9., 21)-.5))/7.)
        # Nobody goes up to the castle but by its gate, and dry grass stands on its slope.
        trodden *= 1.-.72*smooth((12.+strone.signed(CASTLE, x, y))/5.)*smooth((.30+blots(p, 5.1, 65)*.9-.35)/.3)
        # In the yards and behind the houses more of it is left.
        if self.away is not None:
            trodden *= 1.-.62*smooth((self.away(x, y)-1.)/1.4)*smooth((.55*blots(p, 3.7, 66)+.45*blots(p, 1.3, 67)-.40)/.16)
        # Under the walls and in corners where nobody walks some dry grass stands.
        idle = smooth((.55*blots(p, 5.2, 22)+.45*blots(p, 1.7, 23)-.60)/.05)
        foot = self.foot(x, y)
        by_wall = np.exp(-(np.maximum(foot-.10, 0.)/.42)**2)
        look['bare'] = np.maximum(look['bare'], trodden*(1.-.80*idle*(.35+.65*by_wall)))
        # What rain has washed off the walls lies at their feet, and feet have hollowed the middle.
        look['foot'] = foot
        out = -strone.signed(TONGUE, x, y)
        far = smooth((out-26.)/16.)*(1.-trodden)
        look['out'] = out
        # Before the gate everybody goes across the common ground between the floors.
        common = smooth((-out-1.)/6.)*(1.-trodden)*smooth((x-34.)/3.)
        look['bare'] = np.maximum(look['bare'], common*(.34+.36*blots(p, 7.3, 26)+.22*(noise(p, 1.1, 27)-.5)))
        look['floor'] = np.zeros(len(x))
        for (a, b), wide, level in self.floors:
            r = np.hypot(x-a, y-b)
            on = np.where(r < wide+7.)[0]
            edge = wide+.5*(noise(p[on], 2.1, 28)-.5)+.24*(noise(p[on], .6, 29)-.5)
            flat_ = smooth((edge+.15-r[on])/.9)
            look['floor'][on] = np.maximum(look['floor'][on], flat_)
            look['bare'][on] = np.maximum(look['bare'][on], flat_)
            # It was dug level, and what was taken off it lies round it.
            z[on] += (level+.03*(noise(p[on], 3.1, 30)-.5)-z[on])*smooth((wide+4.-r[on])/3.6)+.05*np.exp(-((r[on]-edge-.25)/.28)**2)
        near, off, _ = self.brook.near(x, y, 30.)
        look['brook'] = np.zeros(len(x))
        bend = abs(off)+1.6*(noise(p[near], 9., 64)-.5)
        look['brook'][near] = smooth((15.-bend)/11.)
        z[near] -= 1.15*np.exp(-(bend/2.6)**2)+.35*smooth((9.-bend)/8.)
        look['plough'] = far*smooth((noise(self.strips(p), 1., 24)-.40)/.02)
        return z+.075*np.exp(-np.maximum(foot, 0.)/.34)*(.6+.8*noise(p, .8, 25))-.028*trodden*(1.-by_wall)

    @staticmethod
    def strips(p):
        """A number for each strip of the open fields, which lie in bundles."""
        bundle = np.floor(p[:, 0]/260.)+7.*np.floor((p[:, 1]+60.)/210.)
        turn = np.where(bundle.astype(int) % 2 == 0, .35, 1.75)
        across = p[:, 0]*np.cos(turn)+p[:, 1]*np.sin(turn)
        return np.stack([np.floor(across/17.)*7.3+bundle*3.1, bundle*5.7, 0.*across], 1)

    def churned(self, p, look):
        """Heels and hooves have pressed soft hollows into the dust. Single prints are too
        small for the net and lie in its map."""
        return look['bare']*.007*(noise(p, .62, 31)-.5)*(np.hypot(p[:, 0], p[:, 1]) < 90.)

    def cover(self, x, y, look, steep):
        tone, share, rough, kind = super().cover(x, y, look, steep)
        p = flat(x, y)
        slow, mid = blots(p, 6.8, 41), noise(p, 1.3, 42)
        bare = look['bare'][:, None]
        # Dust lies pale where wheels and feet grind it, and darker earth shows where it was swept off.
        dust = smooth((.6*slow+.4*mid-.34)/.30)[:, None]
        soil = (self.soil[0]*dust+np.array([.395, .296, .198])*(1.-dust))*np.exp(.26*(noise(p, .30, 43)-.5)+.18*(noise(p, .10, 44)-.5))[:, None]
        damp = (np.exp(-np.maximum(look.get('foot', 9.+0.*x), 0.)/.20)*.35)[:, None]
        soil = soil*(1.-damp)
        # Fine dust that the wind has blown together lies along the walls and in the wheel marks.
        drift = smooth((.62-abs(look['foot']-.55))/.45)[:, None]*(.45+.55*mid)[:, None]
        soil += (np.array([.600, .485, .345])-soil)*(.62*drift)
        rut = np.clip(look['wet'], 0., 1.)[:, None]
        soil += (np.array([.545, .430, .300])-soil)*(.45*rut)
        # Straw has been carried along on soles, and it is trodden into the dust.
        chaff = (smooth((noise(p, .055, 50)-.70)/.08)*smooth((blots(p, 3.1, 51)-.44)/.12))[:, None]
        soil += (np.array([.590, .470, .245])-soil)*(.55*chaff)
        tone += (soil-tone)*(bare*.92)
        # A threshing floor is clay beaten hard, pale from the chaff of this summer.
        floor = look['floor'][:, None]
        clay = np.array([.560, .455, .300])*np.exp(.16*(slow-.5)+.20*(noise(p, .42, 52)-.5)+.14*(noise(p, .11, 53)-.5))[:, None]
        clay += (np.array([.640, .525, .300])-clay)*(.60*smooth((.55*noise(p, .75, 54)+.45*noise(p, .19, 55)-.46)/.16))[:, None]
        tone += (clay-tone)*(.94*floor)
        # What grass there is between the houses is dead, and no green is left in it.
        share = share*(1.-look['bare'])*(1.-.80*smooth((self.inside(x, y)+3.)/5.))
        tone += (np.array([.43, .345, .205])-tone)*(.55*(1.-look['bare'])*smooth((self.inside(x, y)+3.)/5.))[:, None]
        # Beyond the houses: stubble the colour of straw, ploughed fallow, and grass that is dead until autumn.
        far = smooth((look['out']-24.)/30.)*(1.-look['bare'])
        pick = noise(self.strips(p), 1., 45)
        field = np.where((pick < .42)[:, None], [[.215, .150, .096]], np.where((pick < .72)[:, None], [[.430, .335, .165]], [[.350, .285, .150]]))
        field = field*np.exp(.35*(blots(p, 33., 46)-.5)+.20*(mid-.5))[:, None]
        tone += (field-tone)*far[:, None]
        # Along the brook it is still green, and under the sides of the valley thin grass shows the lime.
        wet = look['brook']*(1.-look['bare'])
        lush = np.array([.112, .126, .046])*np.exp(.7*(mid-.5)+.5*(slow-.5))[:, None]
        tone += (lush-tone)*(.86*wet)[:, None]
        share = np.maximum(share, .8*wet)
        bank = (smooth((look['z']+5.2)/3.5)*smooth((3.5-look['z'])/4.)*smooth((look['out']-8.)/20.)*smooth((blots(p, 24., 56)-.42)/.16)*(1.-wet)*(1.-look['bare']))[:, None]
        tone += (np.array([.470, .415, .320])*np.exp(.3*(mid-.5))[:, None]-tone)*(.45*bank)
        # The sides of the hills are grey with gypsum, and holm oaks stand on them.
        hill = smooth((look['z']-22.)/20.)[:, None]
        slope = np.array([.300, .255, .195])*np.exp(.7*(blots(p, 210., 47)-.5))[:, None]
        oaks = smooth((.6*blots(p, 160., 48)+.4*blots(p, 45., 49)-.55)/.06)[:, None]
        slope += (np.array([.070, .074, .042])-slope)*(.8*oaks)
        tone += (slope-tone)*hill
        # Nothing here is wet. What feet have trodden bare is dust, with a map of its own (adobe.py).
        kind = np.stack([np.where(np.hypot(x, y) < 200., look['bare']-.42, -.5), -.5+0.*x], 1)
        return tone, share, np.maximum(rough, .90), kind


def laid(away=None):
    """The land with everything that stands on it in the plan, before its ways are settled."""
    land = Plain()
    for ring in village.solids().values():
        ring = [np.array(q) for q in ring]
        land.feet += [(p, q, .03) for p, q in zip(ring, ring[1:]+ring[:1])]
    land.away = away
    land.floors = [(at, wide, float(land.height(*at))) for at, wide, _ in village.FLOORS.values()]
    return land


__all__ = ['laid', 'Plain', 'STREET', 'VILLAGE', 'TONGUE', 'BROOK']
