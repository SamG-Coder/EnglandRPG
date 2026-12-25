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
# What lies between: over the top, through the gap in the old bank, down the
# steps of the slipped ground to the spring, and by the park to the river.
MIDDLE = [(400., -160.), (372., -152.), (340., -148.), (312., -153.), (286., -157.), (260., -152.), (236., -140.),
          (212., -129.), (188., -123.), (168., -116.), (148., -108.), (134., -94.), (129., -74.), (129., -54.),
          (123., -33.), (112., -13.), (98., 0.), (84., 1.), (70., -8.), (56., -18.), (40., -25.), (20., -31.),
          (0., -39.), (-22., -46.), (-44., -46.), (-66., -39.), (-86., -31.), (-106., -22.), (-128., -10.), (-152., 2.),
          (-180., 17.), (-208., 31.), (-232., 44.), (-248., 60.), (-256., 82.), (-262., 102.), (-271., 114.),
          (-284., 119.), (-298., 121.), (-314., 123.), (-338., 132.), (-364., 146.), (-390., 161.), (-414., 173.),
          (-433., 178.)]
# The river comes from the north past the old ford, goes under the bridge and
# turns to the west. The survey shows the stream from its round pool as far as
# the road. Its way from there to the river is ours.
RIVER = [(-206., 640.), (-220., 520.), (-244., 420.), (-254., 340.), (-262., 270.), (-274., 200.), (-290., 145.),
         (-298., 121.), (-312., 70.), (-332., 20.), (-372., -36.), (-450., -72.), (-560., -54.), (-680., -98.),
         (-820., -80.), (-1000., -130.)]
STREAM = [(-52.9, -112.1), (-64., -86.), (-76., -58.), (-86., -31.), (-95., -8.), (-108., 14.), (-126., 36.),
          (-150., 60.), (-176., 90.), (-202., 122.), (-232., 152.), (-258., 172.), (-281., 184.)]
VALE = -46.9                     # the flat land on both sides of the river
WATER = -49.2                    # its level at the bridge
WEIR, DAMMED = 150., 1.25        # metres up the river from the bridge, and how much higher it stands above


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
# the gap in the old bank, the first of the slips, the splash, the corner of the
# wood, the head of the street, the bridge and the moor
GAP, SLIP, SPLASH = station((188., -123.)), station((134., -94.)), station((-86., -31.))
WOODS, STREET = station((-180., 17.)), station((-238., 49.))
BRIDGE, MOOR = station((-298., 121.)), station((-330., 129.))

# the wood round the last lane: its middle and how far it reaches from there
WOOD_AT, WOOD_REACH = np.array([176., 176.])+YORK[:2], 86.
# where colliers have cleared the wood: middle, and half its length and width
GLADE = (-196., 47., 13., 10.)
