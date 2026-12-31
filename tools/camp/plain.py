"""The land round the street of the camp: the plain south of the Duero in the last
days of July, seen by nobody in England. Trodden dust between the houses, stubble
and fallow behind them, and flat-topped hills far off.

x is east and y is north, in metres from the middle of the street, and z is metres
above it. docs/history/camp.md says what is known of such a place."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import stretch  # noqa: E402
import strone  # noqa: E402
from glen import flat  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

# The middle of the street from the west, where it bends in behind a wall, to the
# north-east, where the road goes out.
STREET = np.array([(-120., -70.), (-72., -57.), (-40., -50.), (-20., -44.5), (-7., -37.5), (-1.2, -28.), (.3, -18.), (.9, -7.), (.5, 4.), (-.4, 14.),
                   (.8, 24.), (6.2, 32.5), (15., 38.5), (30., 43.), (60., 50.), (110., 66.), (190., 84.)])
# How far the earth is trodden bare: the village without its yards.
VILLAGE = np.array([(-22., -58.), (24., -52.), (30., -10.), (26., 30.), (40., 60.), (-10., 54.), (-26., 24.), (-24., -20.)])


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
        z = 86.*table+9.*(noise(p, 1500., 12)-.5)*smooth((r-120.)/700.)+.0045*p[:, 0]
        return z.reshape(shape)


class Plain(stretch.Stretch):
    name, seed = 'camp', 7
    # clay with much sand, pale when it is dry
    soil = np.array([[.500, .390, .268], [.300, .222, .148]])
    grass = np.array([[.285, .222, .105], [.385, .305, .160]])
    wheels, half, stones = .055, 2.15, 0.
    turf, lush, close, broad = 7., .30, .95, (9., 20.)

    def __init__(self):
        self.leg, self.rock, self.steads = Country(), stretch.NoRock(), []
        self.ways = [strone.Way(STREET, self.half, .62, 300+self.seed, self.wheels)]
        # where the walls stand: the middle of each and half of its thickness, for the earth at their feet
        self.feet = []

    def lie(self, x, y, z):
        p = flat(x, y)
        near = smooth((1500.-np.hypot(x, y))/900.)
        return near*(.30*(noise(p, 47., 13)-.5)+.16*(noise(p, 13., 14)-.5)+.085*(blots(p, 3.4, 15)-.5)+.040*(blots(p, 1.1, 16)-.5)+.018*(blots(p, .38, 17)-.5))

    def inside(self, x, y):
        """How deep in the village a place lies, in metres, and less than nought outside."""
        return strone.signed(VILLAGE, np.asarray(x, float), np.asarray(y, float))

    def shaped(self, x, y, z, look):
        p = flat(x, y)
        deep = self.inside(x, y)
        trodden = smooth((deep+4.+5.*(blots(p, 9., 21)-.5))/7.)
        # Under the walls and in corners where nobody walks some dry grass stands.
        idle = smooth((.55*blots(p, 5.2, 22)+.45*blots(p, 1.7, 23)-.60)/.05)
        foot = np.full(len(x), 9.)
        for a, b, wide in self.feet:
            d = b-a
            t = np.clip(((x-a[0])*d[0]+(y-a[1])*d[1])/(d@d), 0., 1.)
            foot = np.minimum(foot, np.hypot(x-a[0]-t*d[0], y-a[1]-t*d[1])-wide)
        by_wall = np.exp(-(np.maximum(foot-.10, 0.)/.42)**2)
        look['bare'] = np.maximum(look['bare'], trodden*(1.-.80*idle*(.35+.65*by_wall)))
        # What rain has washed off the walls lies at their feet, and feet have hollowed the middle.
        look['foot'] = foot
        far = smooth((np.hypot(x, y)-46.)/30.)*(1.-trodden)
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
        """Heels and hooves have pressed small hollows into dust that was mud once."""
        out = np.zeros(len(p))
        on = np.where((look['bare'] > .35) & (np.hypot(p[:, 0], p[:, 1]) < 90.))[0]
        if len(on):
            q = p[on]
            # In the middle feet have ground it smooth, and beside that single prints are left.
            calm = .45+.55*smooth((blots(q, 2.6, 34)-.42)/.2)
            print_ = smooth((blots(q, .23, 32)-.66)/.09)
            out[on] = look['bare'][on]*(.010*(blots(q, .19, 31)-.5)-.013*calm*print_+.009*(noise(q, .09, 33)-.5))
        return out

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
        # What grass there is between the houses is dead, and no green is left in it.
        share = share*(1.-look['bare'])*(1.-.80*smooth((self.inside(x, y)+3.)/5.))
        tone += (np.array([.43, .345, .205])-tone)*(.55*(1.-look['bare'])*smooth((self.inside(x, y)+3.)/5.))[:, None]
        # Beyond the houses: stubble the colour of straw, ploughed fallow, and grass that is dead until autumn.
        far = smooth((np.hypot(x, y)-60.)/50.)*(1.-look['bare'])
        pick = noise(self.strips(p), 1., 45)
        field = np.where((pick < .42)[:, None], [[.215, .150, .096]], np.where((pick < .72)[:, None], [[.430, .335, .165]], [[.350, .285, .150]]))
        field = field*np.exp(.35*(blots(p, 33., 46)-.5)+.20*(mid-.5))[:, None]
        tone += (field-tone)*far[:, None]
        # The sides of the hills are grey with gypsum, and holm oaks stand on them.
        hill = smooth((look['z']-12.)/20.)[:, None]
        slope = np.array([.300, .255, .195])*np.exp(.7*(blots(p, 210., 47)-.5))[:, None]
        oaks = smooth((.6*blots(p, 160., 48)+.4*blots(p, 45., 49)-.55)/.06)[:, None]
        slope += (np.array([.070, .074, .042])-slope)*(.8*oaks)
        tone += (slope-tone)*hill
        # Nothing here is wet. What feet have trodden bare is dust, with a map of its own (adobe.py).
        kind = np.stack([np.where(np.hypot(x, y) < 200., look['bare']-.42, -.5), -.5+0.*x], 1)
        return tone, share, np.maximum(rough, .90), kind


__all__ = ['Plain', 'STREET', 'VILLAGE']
