"""The plan of the way from the village to York: its line, its pieces and how
it lies to the two places that it joins.

Metres east and north, in the way's own frame unless something else is said.
All three places keep true north, so that the sun does not jump when he goes
over from one to the other. docs/history/way.md says what is evidence."""
import numpy as np

# Where the origins of the two places lie here.
VILLAGE = np.array([730., -209., 40.])
YORK = np.array([-716., 4., -46.8])
# The slope and the wood under it are the real ones of Birdsall Brow, two
# kilometres west of the village. This is where the village would lie to them.
SURVEY = np.array([2050., 250.])

# The lane that climbs out of the village, in the village's own metres.
LANE = [(-192., 114.), (-201., 122.), (-212., 124.), (-223., 117.), (-234., 104.), (-246., 86.), (-259., 70.),
        (-272., 55.), (-284., 45.), (-297., 42.), (-310., 44.)]
# The sunk lane before York, in the metres of York, from the city outwards.
WOOD = [(66., 76.), (84., 96.), (101., 116.), (115., 134.), (124., 150.), (131., 167.), (143., 180.), (158., 186.),
        (178., 192.), (200., 200.), (215., 203.), (228., 198.), (240., 188.), (252., 176.), (266., 168.)]
# What lies between. Down the slope it is the line on which the real land falls
# no more than one in five, as a cart needs it.
MIDDLE = [(400., -158.), (372., -146.), (330., -142.), (286., -150.), (246., -156.), (214., -148.),
          (203., -129.), (188., -113.), (166., -111.), (144., -104.), (127., -91.), (124., -74.), (129., -53.),
          (130., -32.), (118., -13.), (105., 3.), (99., 19.), (78., 27.), (57., 31.), (35., 34.), (17., 39.),
          (4., 56.), (-6., 76.), (-18., 94.), (-36., 106.), (-56., 109.), (-84., 120.), (-122., 122.),
          (-158., 128.), (-190., 144.), (-222., 158.), (-256., 160.), (-290., 164.), (-318., 172.), (-350., 176.),
          (-380., 176.), (-410., 180.), (-432., 180.)]
# The river comes from the north, goes under the bridge and turns to the west.
RIVER = [(-262., 640.), (-300., 500.), (-352., 400.), (-346., 310.), (-328., 240.), (-333., 174.), (-344., 110.),
         (-334., 40.), (-368., -30.), (-450., -62.), (-560., -44.), (-680., -88.), (-820., -70.), (-1000., -120.)]
WATER = -50.8                    # its level at the bridge
VALE = -48.6                     # the flat land on both sides


def spline(points, step=1.):
    """A smooth line through points, with corners a step apart."""
    from scipy.interpolate import CubicSpline
    p = np.asarray(points, float)
    s = np.concatenate([[0.], np.cumsum(np.sqrt(np.linalg.norm(np.diff(p, axis=0), axis=1)))])
    fine = CubicSpline(s, p)(np.linspace(0., s[-1], 40*len(p)))
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
    t = np.arange(0., s[-1], step)
    return np.stack([np.interp(t, s, fine[:, i]) for i in (0, 1)], 1)


def line():
    """The whole road from the village's end to the city's, a metre apart."""
    return spline(np.concatenate([np.array(LANE)+VILLAGE[:2], np.array(MIDDLE),
                                  np.array(WOOD)[::-1]+YORK[:2]]))


class Line:
    """A line that tells how far a point lies from it, to the left if that is
    more than nothing, and how many metres along it."""

    def __init__(self, points, step=1.):
        from scipy.spatial import cKDTree
        self.points = np.asarray(points, float)
        self.metres = step*np.arange(len(self.points))
        d = np.gradient(self.points, axis=0)
        self.way = d/np.linalg.norm(d, axis=1)[:, None]
        self.tree = cKDTree(self.points)

    def near(self, x, y):
        p = np.stack([np.ravel(x), np.ravel(y)], 1).astype(float)
        _, i = self.tree.query(p, workers=4)
        away = p-self.points[i]
        d = self.way[i]
        along = (away*d).sum(1)
        # Two corners later the line has turned a little.
        n = len(self.points)-1
        k = np.clip(i+np.sign(along).astype(int), 0, n)
        t = np.clip(abs(along)/max(self.metres[1], 1e-6), 0., 1.)[:, None]
        foot, turn = self.points[i]+t*(self.points[k]-self.points[i]), d+t*(self.way[k]-d)
        away = p-foot
        side = turn[:, 0]*away[:, 1]-turn[:, 1]*away[:, 0]
        far = np.copysign(np.linalg.norm(away, axis=1), side)
        run = self.metres[i]+t[:, 0]*(self.metres[k]-self.metres[i])
        return far.reshape(np.shape(x)), run.reshape(np.shape(x))

    def at(self, s):
        """The place and the direction so many metres along."""
        f = lambda v: np.stack([np.interp(s, self.metres, v[:, i]) for i in (0, 1)], -1)
        return f(self.points), f(self.way)


ROAD = Line(line())
LENGTH = ROAD.metres[-1]


def station(point):
    """Metres along the road where it passes a point."""
    return float(ROAD.near(*np.array(point, float)[:2])[1])


# Where the parts of the road begin and end, in metres from the village's end.
A = [station(np.array(LANE[i])+VILLAGE[:2]) for i in (0, 3, 6, 10)]
B = [station(np.array(WOOD[i])+YORK[:2]) for i in (14, 9, 7, 3, 0)]
BROW, FOOT = station((214., -148.)), station((-18., 94.))
MEADOW, BRIDGE = station((-262., 160.)), station((-333., 174.))


def BROW_LINE(y):
    """How far east the wood on the slope reaches."""
    return np.interp(y, [-420., -300., -200., -150., -110., -60., 0., 60., 200., 330., 450.],
                     [40., 118., 168., 184., 188., 186., 176., 196., 238., 256., 330.])


# the wood round the last lane: its middle and how far it reaches from there
WOOD_AT, WOOD_REACH = np.array([176., 176.])+YORK[:2], 86.
# where colliers have cleared the wood: middle, and half its length and width
GLADE = (-128., 142., 21., 15.)
