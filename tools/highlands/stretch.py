"""The land of a leg of the journey north: some hundred metres of road that are
seen from a cart, on the real lie of the country round them. Each has a soil,
a growth and a season of its own. docs/history/highland-road.md says what a
traveller saw where.

The road goes north, and at both of its ends it goes due north, for there one
leg goes over into the next."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import glen  # noqa: E402
import heights  # noqa: E402
import legs  # noqa: E402
import strone  # noqa: E402
from glen import flat  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

START, END = -76., 78.                  # from where to where the cart goes, in metres north
ALONG = np.array([-150., -120., -96., -76., -52., -28., -4., 20., 44., 62., 78., 100., 124., 160.])


class NoRock:
    @staticmethod
    def court(x, y):
        return np.full(np.shape(x), -1e4)


class Stretch(glen.Glen):
    """What all of them have. The kinds below say what is different."""
    name, seed = '', 0
    bends = np.zeros(len(ALONG))
    # dry and damp soil, fresh and spent grass, what stands on the moor
    soil = np.array([[.215, .165, .115], [.105, .080, .058]])
    grass = np.array([[.086, .102, .025], [.146, .124, .042]])
    wheels, half = .085, 1.75
    stones = 0.
    wet = False
    lens = 2.
    # how close the grass stands, against the land round the castle
    close, broad = .72, (17., 30.)
    # and how far from the road blade stands by blade
    turf = 15.
    lush = .50
    bed = -1e9
    # the earth beside standing water, once that is known
    damp = None

    def __init__(self):
        self.leg = legs.Leg(self.name)
        self.rock, self.steads = NoRock(), []
        road = np.stack([self.bends, ALONG], 1)
        self.ways = [strone.Way(road, self.half, 1., 300+self.seed, self.wheels)]

    def road(self):
        return self.ways[0]

    @staticmethod
    def dry(x, y):
        return np.ones(np.shape(x), bool)

    def wooded(self, x, y, z):
        return np.zeros(np.shape(x))

    def bracken(self, x, y, z):
        return np.zeros(np.shape(x))

    def heath(self, p, z):
        """How much of the ground heather and moor grass have."""
        return np.zeros(len(p))

    def ling(self, x, y, z):
        """Where heather closes over the ground. Yellow grass has the rest."""
        return np.zeros(np.shape(x))

    def lie(self, x, y, z):
        """What the survey does not see of this country."""
        p = flat(x, y)
        near = smooth((1500.-np.hypot(x, y))/900.)
        return near*(1.6*(noise(p, 62., 11)-.5)+.9*(noise(p, 21., 12)-.5)+.30*(noise(p, 6., 13)-.5)+.15*(blots(p, 1.8, 14)-.5)+.07*(blots(p, .7, 15)-.5))

    def lying(self, x, y):
        return self.leg.at(x, y)

    def base(self, x, y):
        z = self.leg.at(x, y)
        return z+self.lie(x, y, z)

    def form(self, x, y):
        x, y = (np.asarray(v, float).ravel() for v in np.broadcast_arrays(x, y))
        look = {k: np.zeros(len(x)) for k in ('bare', 'rock', 'wet', 'court', 'plough', 'stream', 'peat', 'snow')}
        look['way'] = np.full(len(x), 99.)
        z = self.shaped(x, y, self.base(x, y), look)
        for way in self.ways:
            z = way.cut(x, y, z, look)
        z = z+self.churned(flat(x, y), look)
        if self.damp is not None:
            look['wet'] = np.maximum(look['wet'], self.damp.at(x, y))
        r = np.hypot(x, y)
        look['z'] = np.where(r > 2500., z-heights.drop(r), z)
        return look

    def shaped(self, x, y, z, look):
        """What men and water have made of it."""
        return z

    def churned(self, p, look):
        """What hooves have done to the road itself."""
        return np.zeros(len(p))

    def cover(self, x, y, look, steep):
        z = look['z']
        p = np.stack([x, y, z], 1)
        slow, mid, fine = blots(p, 5.6, 83), noise(p, .9, 84), noise(p, .27, 85)
        p[:, 2] = 0.
        broad = blots(p, 38., 86)
        damp = np.clip(.42+.8*(slow-.5)+.5*(mid-.5)+.9*look['wet'], 0., 1.)[:, None]
        soil = (self.soil[0]*(1.-damp)+self.soil[1]*damp)*np.exp(.35*(fine-.5))[:, None]
        soil += (np.array([.044, .033, .027])*np.exp(.5*(mid-.5))[:, None]-soil)*look['peat'][:, None]
        spent = np.clip(.45+.9*(slow-.5)+.6*(mid-.5)+.9*(broad-.5), 0., 1.)[:, None]
        grass = self.grass[0]*(1.-spent)+self.grass[1]*spent
        fern = self.bracken(x, y, z)[:, None]
        grass += (np.array([.150, .078, .034])*np.exp(.6*(mid-.5))[:, None]-grass)*(.8*fern)
        heath = self.heath(p, z)[:, None]
        ling = self.ling(x, y, z)[:, None]
        brown = np.array([.056, .046, .031])*ling+np.array([.148, .118, .054])*(1.-ling)
        grass += (brown*np.exp(.7*(slow-.5))[:, None]-grass)*heath
        wood = self.wooded(x, y, z)[:, None]
        # fallen leaves under the trees
        leaves = np.array([.120, .080, .046])*np.exp(.8*(mid-.5)+.6*(fine-.5))[:, None]
        under = (wood*smooth((slow*.6+.5*mid+.3*wood[:, 0]-.42)/.2)[:, None])[:, 0]*(1.-look['bare'])
        # moss and shade between them
        grass += (np.array([.070, .076, .026])-grass)*(.6*wood)
        grass += (leaves-grass)*(.85*under)[:, None]
        share = (1.-look['bare'])*(1.-.92*look['peat'])*(1.-.9*look['rock'])
        share *= 1.-.62*under
        tone = soil*(1.-share[:, None])+grass*share[:, None]
        grey = np.array([.200, .185, .168])*np.exp(.8*(noise(p, 2.3, 88)-.5)+.6*(mid-.5))[:, None]
        tone += (grey-tone)*look['rock'][:, None]
        snow = look['snow'][:, None]
        tone += (np.array([.78, .80, .83])-tone)*snow
        wet = np.clip(look['wet'], 0., 1.)*(1.-share)
        return tone*(1.-.35*wet)[:, None], share*(1.-snow[:, 0]), (.8+.2*share)*(1.-.45*wet), np.stack([look['rock']-.55, np.minimum(under-.42, .5-look['bare'])], 1)


class Galtres(Stretch):
    """The king's forest north of York: flat clay, old oaks with grass between
    them, holly and thorn, ditches full of water, and a road that is mostly mud."""
    name, seed = 'galtres', 1
    bends = np.array([0., 0., 0., 0., 1.6, 4.8, 6.6, 5.4, 2.2, .4, 0., 0., 0., 0.])
    soil = np.array([[.146, .114, .082], [.066, .051, .037]])
    wheels, half = .13, 2.1
    lush = .60

    def shaped(self, x, y, z, look):
        # a ditch on the left, that somebody dug to dry the road
        on, off, run = self.ways[0].near(x, y, 9.)
        p = np.stack([x[on], y[on], 0.*off], 1)
        cut = np.exp(-((off-4.1-.5*(noise(p, 7., 91)-.5))/.75)**2)
        z = z.copy()
        z[on] += -.62*cut+.24*np.exp(-((off-5.6)/.8)**2)
        look['wet'][on] = np.maximum(look['wet'][on], cut)
        look['bare'][on] = np.maximum(look['bare'][on], .6*cut)
        return z

    def churned(self, p, look):
        # Clay keeps each print, a hand wide and four fingers deep, and throws up
        # a clod beside it. Most of them are where it stays wet longest.
        out = np.zeros(len(p))
        on = np.where((look['way'] < .4) & (look['bare'] > .2))[0]
        if len(on):
            q = p[on]
            much = look['bare'][on]*(.35+.65*smooth((.6*blots(q, 2.7, 131)+.4*look['wet'][on]-.34)/.2))
            print_ = smooth((blots(q, .21, 132)-.60)/.10)
            out[on] = much*(.030*(blots(q, .15, 133)-.5)-.034*print_+.016*smooth((blots(q, .26, 134)-.60)/.12)*(1.-print_))
        return out

    def wooded(self, x, y, z):
        p = flat(x, y)
        far = abs(np.asarray(x)-3.)
        much = .55*blots(p, 47., 51)+.45*blots(p, 19., 52)
        return smooth((much-.36)/.16)*smooth((far-7.)/8.)


class Border(Stretch):
    """The coast before Berwick: open grass over the sea, thin and yellow with the
    wind, with ridges of old ploughland that nobody has touched since the war."""
    name, seed = 'border', 2
    bends = np.array([0., 0., 0., 0., -1.2, -4.0, -6.2, -6.0, -3.0, -.8, 0., 0., 0., 0.])
    soil = np.array([[.235, .175, .120], [.115, .084, .060]])
    grass = np.array([[.098, .108, .032], [.190, .160, .066]])
    turf = 28.
    wheels, half = .085, 1.9

    @property
    def bed(self):
        return -self.leg.sea-.6

    def shaped(self, x, y, z, look):
        p = flat(x, y)
        far = smooth((420.-np.hypot(x, y))/90.)*smooth((abs(x+3.)-9.)/4.)
        turn = 2.*np.pi*(x*.93+y*.37+1.8*np.sin(y/44.))/7.4
        # Nobody has ploughed here for a lifetime: only the ridges are left, under grass.
        return z+far*smooth((blots(p, 90., 92)-.38)/.1)*.17*np.cos(turn)

    def bracken(self, x, y, z):
        p = flat(x, y)
        return smooth((.6*blots(p, 36., 55)+.4*blots(p, 11., 56)-.62)/.06)*smooth((abs(x)-16.)/8.)


class Drumochter(Stretch):
    """The pass, 460 m up: hummocks of gravel that the ice has left, black peat
    between them, heather and yellow grass, and the first snow on the north
    sides. There is not a tree and not a house."""
    name, seed = 'drumochter', 3
    bends = np.array([0., 0., 0., 0., -1.8, -4.6, -4.2, .6, 3.2, 1.0, 0., 0., 0., 0.])
    soil = np.array([[.150, .124, .096], [.066, .055, .045]])
    grass = np.array([[.120, .104, .044], [.178, .136, .066]])
    wheels, half, stones = 0., .80, 1.

    def lie(self, x, y, z):
        p = flat(x, y)
        near = smooth((1300.-np.hypot(x, y))/600.)
        valley = smooth((70.-z)/60.)*smooth((abs(x+1.)-3.5)/9.)
        knolls = np.maximum(blots(p, 27., 93)*.62+blots(p, 13., 94)*.38-.46, 0.)*21.
        return super().lie(x, y, z)+near*valley*knolls

    def heath(self, p, z):
        return .92*smooth((blots(p, 8., 95)*.5+blots(p, 2.4, 96)*.5-.16)/.2)

    def ling(self, x, y, z):
        q = flat(x, y)
        return smooth((.50*blots(q, 9., 1762)+.32*blots(q, 3.4, 1763)+.18*blots(q, 27., 1764)-.42)/.07)

    def gullies(self, x, y):
        """What the burns have cut into the sides of the pass, straight down as
        water runs: the large ones and the small ones."""
        r = np.hypot(x, y)
        big, small = np.zeros(len(x)), np.zeros(len(x))
        on = np.where((r > 130.) & (r < 6000.))[0]
        if not len(on):
            return big, small
        x, y, e = x[on], y[on], 90.
        gx, gy = (self.leg.at(x+e, y)-self.leg.at(x-e, y))/(2.*e), (self.leg.at(x, y+e)-self.leg.at(x, y-e))/(2.*e)
        fall = np.hypot(gx, gy)
        a, b = gx/np.maximum(fall, 1e-6), gy/np.maximum(fall, 1e-6)
        p = flat(x, y)
        s = np.stack([y*a-x*b+34.*(noise(p, 190., 116)-.5), .15*(x*a+y*b), 0.*x], 1)
        ridge = lambda size, seed: 1.-abs(2.*noise(s, size, seed)-1.)
        w = smooth((r[on]-130.)/160.)
        big[on] = w*smooth((ridge(150., 117)-.84)/.13)*smooth((fall-.12)/.12)
        small[on] = w*smooth((ridge(58., 118)-.84)/.13)*smooth((fall-.16)/.12)
        return big, small

    def cover(self, x, y, look, steep):
        tone, share, rough, kind = super().cover(x, y, look, steep)
        # From afar one sees fields of heather, grass and scree, and green beside the burns.
        p = flat(x, y)
        far = smooth((np.hypot(x, y)-110.)/170.)[:, None]
        mid, fine, grain = blots(p, 74., 119), blots(p, 27., 120), blots(p, 9., 121)
        ling = smooth((.45*mid+.35*fine+.20*grain-.44)/.08)[:, None]
        hill = np.array([.072, .050, .040])*ling+np.array([.158, .124, .058])*(1.-ling)
        green = smooth((blots(p, 120., 122)*.6+.4*fine-.60)/.06)[:, None]
        hill += (np.array([.104, .108, .042])-hill)*(.7*green)
        burn = look['burn'][:, None]
        hill += (np.array([.066, .074, .030])-hill)*(.75*burn)
        scree = (smooth((.5*blots(p, 52., 123)+.5*blots(p, 14., 124)-.60)/.05)*smooth((steep-.28)/.2))[:, None]
        hill += (np.array([.150, .138, .122])-hill)*(.75*scree)
        hill = hill*np.exp(.45*(fine-.5)+.40*(grain-.5)+.30*(noise(p, 3.7, 125)-.5))[:, None]
        hill += (np.array([.78, .80, .83])-hill)*look['snow'][:, None]
        return tone+(hill-tone)*far, share, rough, kind

    def shaped(self, x, y, z, look):
        p = flat(x, y)
        near = smooth((1100.-np.hypot(x, y))/400.)
        burns, small = self.gullies(x, y)
        z = z-5.5*burns-1.9*small
        look['burn'] = np.maximum(burns, .7*small)
        # Beside the path the land is even for more than a metre, for ponies walk there in pairs.
        on, side, _ = self.ways[0].near(x, y, 7.)
        far = np.full(len(x), 7.)
        far[on] = abs(side)
        off = smooth((far-2.3)/1.7)
        # Water has cut runnels into the peat and left banks between them.
        run = 1.-abs(2.*(.6*noise(p*[1., .45, 0.], 7.5, 97)+.4*blots(p, 5.2, 98))-1.)
        hag = smooth((run-.90+.05*(noise(p, 1.1, 105)-.5))/.035)*smooth((blots(p, 31., 106)-.42)/.1)*smooth((45.-z)/40.)*near*off
        z = z-.52*hag*(.6+.8*noise(p, 1.4, 99))+hag*(.12*(noise(p, .55, 107)-.5)+.05*(noise(p, .2, 108)-.5))
        look['peat'], look['bare'] = hag, np.maximum(look['bare'], .9*hag)
        look['wet'] = np.maximum(look['wet'], hag*smooth((blots(p, 5., 100)-.55)/.1))
        # The first snow lies on the tops, where the wind has left it, and none by the path.
        drift = .55*blots(p, 24., 101)+.30*blots(p, 6.5, 102)+.15*blots(p, 1.5, 103)
        # Far away only the large fields of it are seen, in the lee of the ridges.
        r = np.hypot(x, y)
        broad = .52*blots(p, 310., 109)+.30*blots(p, 120., 110)+.18*blots(p*[1., 2.4, 0.], 46., 111)
        drift += (broad-drift)*smooth((r-160.)/260.)
        look['snow'] = smooth((drift-.76+.34*smooth((z-60.)/260.))/.035)*np.where(np.hypot(x, y) < 5200., 1., .6)*smooth((z-190.)/110.)
        look['rock'] = smooth((blots(p, 19., 104)*.6+blots(p, 5., 105)*.4-.70)/.05)*(1.-hag)*off
        return z+.05*look['snow']


KINDS = {it.name: it for it in (Galtres, Border, Drumochter)}
