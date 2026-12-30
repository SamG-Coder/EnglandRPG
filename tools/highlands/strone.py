"""The plan of Strone, the point on Loch Ness where Castle Urquhart stands.

Metres east and north of the middle of the gate passage (national grid NH 53050
28608), and up from the loch as it stood before the canal raised it. The lines of
the walls are those that W. D. Simpson measured in 1928, laid on the present map
(OpenStreetMap contributors, ODbL). Heights come from his guide, from the survey
and from photographs. docs/history/highlands.md says what is evidence and what
is not."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.interpolate import CubicSpline, LinearNDInterpolator

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/'city'), str(HERE.parent/'way')]
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

# Whether it is winter: bare trees, brown bracken and snow on the hills. Early
# autumn otherwise.
WINTER = '--winter' in sys.argv
LOWERED = 2.0                    # so much lower the loch stood before the canal
GATE = 13.0                      # the paving of the gate passage
DECK = 11.2                      # the boards of the drawbridge
FLOOR = 14.0                     # of the hall, on the level of the court

# The outer faces of the walls, against the sun, so that the outside is on the right.
WEST = [(-7.9, -4.0), (-16.6, -15.6), (-25.5, -27.5)]
MOTTE = [(-24.7, -45.8), (-19.9, -29.5), (-23.4, -28.1), (-25.5, -27.5), (-28.0, -28.7), (-28.3, -31.3), (-38.0, -31.8), (-39.8, -40.8),
         (-46.1, -63.8), (-42.6, -67.0), (-41.1, -68.2), (-35.6, -71.6), (-32.0, -66.8), (-29.8, -63.4), (-27.7, -59.0), (-26.5, -55.0), (-25.5, -48.7)]
SOUTH = [(-42.6, -67.0), (-45.3, -73.1), (-41.5, -78.0), (-31.5, -78.5), (-19.9, -72.8), (-8.0, -74.1), (-2.8, -69.7)]
LODGING = [(-2.8, -69.7), (2.4, -74.1), (4.2, -71.4), (15.5, -58.7), (15.0, -48.0), (8.9, -47.6)]
WATER = [(8.9, -47.6), (3.7, -31.7), (5.8, -26.0)]
KITCHEN = [(5.8, -26.0), (14.6, -25.4), (38.9, -22.0)]
LOCH = [(41.7, -20.4), (53.2, -4.4), (52.4, 3.3), (51.4, 10.8), (49.1, 25.3), (48.6, 26.9), (49.7, 30.8)]
TOWER = [(41.5, 30.1), (49.7, 30.8), (52.4, 36.6), (50.4, 44.0), (38.5, 40.7), (39.5, 37.3)]
NORTH = [(38.8, 39.5), (28.9, 36.8), (19.8, 31.6), (9.7, 18.8), (6.4, 11.6)]
OUTLINE = WEST+MOTTE[4:9]+SOUTH+LODGING[1:]+WATER[1:]+KITCHEN[1:]+LOCH+TOWER[2:5]+NORTH+[(1.5, 8.8), (-2.7, 7.8), (-3.5, 5.3), (-7.1, 1.2), (-8.7, -1.1)]
CHAPEL = [(12.7, 4.2), (18.5, 0.4), (25.1, 10.3), (19.3, 14.2)]
KNOLL = [(11.3, 3.9), (13.4, 7.5), (18.8, 15.5), (21.4, 14.5), (26.9, 10.5), (18.9, -1.2)]

# The shore as it is today, two metres above the loch of that time.
SHORE = [(-76.0, -120.0), (-54.4, -107.2), (-42.6, -100.7), (-26.9, -96.6), (-19.7, -92.0), (-9.9, -85.0), (1.3, -83.2), (7.4, -75.2),
         (14.8, -68.7), (21.8, -61.7), (26.5, -52.2), (27.5, -47.0), (36.6, -42.4), (39.4, -39.1), (35.4, -36.5), (39.4, -31.5),
         (49.0, -22.4), (52.0, -15.1), (58.4, -11.2), (58.9, -5.3), (61.7, 3.5), (63.3, 13.9), (65.2, 21.0), (67.5, 24.6), (66.5,
         29.9), (64.4, 35.8), (68.0, 41.9), (63.1, 47.0), (62.8, 52.0), (55.7, 53.7), (45.3, 56.7), (36.7, 57.7), (20.5, 56.4),
         (13.1, 57.0), (5.2, 62.0), (-5.8, 72.0), (-15.8, 82.0), (-27.0, 95.0)]
# The bottom of the great ditch from one shore to the other, and its height.
DITCH = [(5., 53., 2.4), (-3., 42., 3.9), (-11., 29., 4.7), (-21.6, 13.4, 5.2), (-31., 0., 6.6), (-38.6, -14., 9.2), (-46., -31., 11.4), (-52.4, -50., 11.8),
         (-54., -64., 11.2), (-52., -78., 8.6), (-47., -90., 4.6), (-42., -99., 2.2)]
# where its outer edge lies, and its inner one: point and height above the loch
LIP = [(-10., 60., 5.0), (-20.5, 41.4, 8.4), (-28., 31., 10.0), (-34.9, 22.9, 11.1), (-37.2, 17.5, 11.4), (-43.0, 4.1, 13.0), (-50.7, -7.0, 14.8), (-58.6, -25., 16.8),
       (-65., -45., 17.6), (-67., -65., 16.4), (-64., -82., 12.6), (-60., -98., 7.4)]
INNER = [(-40.5, -79.4, 14.0), (-44.4, -73.1, 17.6), (-47.0, -62.8, 23.6), (-45.8, -50.4, 24.4), (-41.6, -40.6, 24.6), (-39.2, -31.0, 23.8), (-32.2, -23.5, 20.4),
         (-25.5, -11.1, 15.6), (-20.5, -0.9, 13.2), (-16.3, 7.5, 11.9), (-8.4, 9.8, 11.7), (-1.1, 18.1, 10.9), (9.1, 30.5, 10.6), (15.3, 35.9, 10.5), (21.6, 39.2, 10.4),
         (29.6, 42.0, 10.4), (36.1, 43.4, 10.4), (47.5, 47.0, 9.6)]
# The causeway: from the land to the bridge and from the bridge to the gate, half the
# width of its road, and the height at each point.
ROAD_IN = np.array([(-36.2, 20.0, 11.25), (-23.25, 13.85, DECK), (-18.6, 12.0, DECK), (-11.2, 8.2, 12.1), (-4.6, 3.6, GATE), (-3.05, 2.25, GATE)])
ROAD_HALF, BRIDGE = 1.6, (14.33, 19.34)       # and from where to where the bridge goes, in metres along it
# Heights inside and round the walls: the motte, the two courts, the knoll of the
# chapel, the rock under the tower and the way down to the landing.
SPOTS = [
    (-41., -58., 27.6), (-38., -45., 28.0), (-35.4, -36., 27.4), (-31., -50., 26.4), (-28., -38., 25.8), (-35., -64., 26.6), (-30.6, -58., 25.8), (-24.6, -31.4, 25.2),
    (-37.6, -67.4, 26.2), (-43., -62.8, 26.8), (-26.4, -47.4, 24.6),
    (-21.6, -36., 22.4), (-23.2, -44., 21.8), (-22.6, -47.8, 21.4), (-24.4, -56., 21.6), (-28., -65.6, 21.8), (-34.6, -73.2, 18.4),
    (-13., -35., 15.8), (-14., -48., 15.4), (-17., -60., 15.2), (-24., -69., 15.6), (-32., -74.6, 15.8), (-41., -74., 16.6), (-41.6, -70., 18.),
    (-20., -26., 20.0), (-15., -17., 16.2), (-10., -10., 14.2), (-10., -22., 14.6), (-3., -14., 13.4), (-4., -28., 12.8), (.5, -26., 11.9), (0., -20., 12.8),
    (-5., -42., 13.6), (4., -45., 12.9), (2., -55., 12.9), (-8., -66., 14.0), (6., -58., 12.7), (10., -56., 12.6), (1., -68., 12.6), (13., -52., 12.6), (-14., -71.5, 14.4),
    (3.4, -29., 10.9), (4.6, -28., 10.5), (7.6, -29.4, 9.4), (11., -31., 7.9), (18., -35., 5.3), (24., -38., 3.7), (31., -40., 2.6),
    (-3., 2.2, GATE), (3.5, -2.6, GATE), (0., 0., GATE), (8., -6., 13.1), (14., -9., 13.4), (20., -6., 13.6), (28., -4., 13.8), (35., 0., 14.0), (33., 5., 14.0), (33., 15., 14.0),
    (34.4, 26., 14.0), (36., 32., 14.0), (30., 30., 14.2), (26., 32., 14.2), (20., 24., 14.6), (13., 17., 14.2), (8., 8., 13.4), (31., -8., 13.8), (18., -11., 13.4), (6., -16., 13.0),
    (10., -20., 12.6), (40., -14., 13.4), (47.4, -7., 13.4), (49.8, 1., 13.4), (49., 12., 13.4), (47., 21., 13.6), (42., 27.4, 13.8), (45., 28., 13.4), (44., 36., 14.0), (47., 40., 13.8), (41., 38., 13.8)]
# the foot of the walls outside, and the edge from which the rock falls to the water
FOOT = [
    (-9.2, -1.4, 12.0), (-10., -5.5, 13.0), (-18., -14.8, 15.2), (-26.6, -26.4, 20.6), (-29.4, -28.6, 22.6), (-39.2, -30.6, 24.2), (-41., -40.6, 25.0), (-47.6, -63.6, 24.4),
    (-46.8, -73.2, 17.2), (-42.2, -79.6, 14.4), (-31.2, -80.2, 13.4), (-20., -74.6, 12.9), (-8.2, -75.8, 12.6), (-3.6, -72., 12.2), (2.8, -76., 10.8), (5.6, -72.6, 10.6),
    (17., -59., 10.4), (16.4, -46.8, 10.2), (10.2, -46., 10.2), (5.4, -32., 10.0), (7., -27.4, 9.8), (15., -27., 9.6), (28., -25.2, 9.4), (39., -23.8, 9.1), (43.2, -24.2, 8.8),
    (48.4, -16.8, 9.0), (55.6, -5.4, 9.1), (56., 0., 9.2), (54.8, 5.4, 9.4), (54.8, 9., 9.5), (52., 20., 9.7), (50.6, 26., 9.6), (51.6, 30.4, 9.6), (54.2, 36.6, 9.5), (52.2, 45.6, 9.6),
    (38., 42.2, 10.6), (28.2, 38.4, 11.0), (18.4, 32.8, 10.9), (8., 19.6, 11.0), (4.4, 13., 11.6), (-1.6, 10.2, 11.8), (-4.4, 8.6, 11.8)]


class Rock:
    """The point between the two shores: rock, ditch and mounds, as one map."""
    LOWER, UPPER, STEP = np.array([-96., -130.]), np.array([80., 100.]), .5
    # How high the bare rock stands, once crags.py has made it, and the earth on it.
    FINE, high, soil, lies, held = .25, None, None, None, None

    def __init__(self):
        x, y = self.nodes()
        deep = [(a+7.*(a-4.)/np.hypot(a-4., b+14.), b+7.*(b+14.)/np.hypot(a-4., b+14.), -1.5) for a, b in dense(SHORE, 6.)]
        self.known = np.array([*[(a, b, LOWERED) for a, b in dense(SHORE, 3.)], *deep, *dense(DITCH, 3.), *dense(LIP, 3.), *dense(INNER, 3.), *SPOTS,
                               *dense(FOOT, 3., True), *((a, b, 17.) for a, b in dense(KNOLL, 1.5, True)), (18., 6., 17.05), (21., 10., 17.05)])
        # A narrow floor to the ditch, for it was cut and cleared by men.
        d = dense(DITCH, 3.)
        t = np.gradient(d[:, :2], axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        side = np.stack([-t[:, 1], t[:, 0]], 1)
        self.known = np.concatenate([self.known, *(np.column_stack([d[:, :2]+k*side, d[:, 2]+.1]) for k in (-1.6, 1.6))])
        z = LinearNDInterpolator(self.known[:, :2], self.known[:, 2])(x, y)
        self.on = np.isfinite(z)
        # Where nothing is known of it the land of the survey goes on.
        far = ndimage.distance_transform_edt(self.on)*self.STEP
        self.share = ndimage.gaussian_filter(smooth(far/9.), 1.5/self.STEP).astype('f4')
        near = ndimage.distance_transform_edt(~self.on, return_indices=True)[1]
        z = z[tuple(near)]
        self.z = ndimage.gaussian_filter(z, .8/self.STEP).astype('f4')
        gx, gy = np.gradient(self.z, self.STEP)
        self.steep = ndimage.gaussian_filter(np.hypot(gx, gy), 1./self.STEP).astype('f4')
        self.inside = signed(OUTLINE, x, y).astype('f4')

    def nodes(self):
        n = ((self.UPPER-self.LOWER)/self.STEP).astype(int)
        return np.meshgrid(*(lo+(np.arange(k)+.5)*self.STEP for lo, k in zip(self.LOWER, n)), indexing='ij')

    def at(self, name, x, y, order=1):
        step = self.FINE if name in ('high', 'soil', 'lies', 'held') else self.STEP
        q = [(v-lo)/step-.5 for v, lo in zip((x, y), self.LOWER)]
        return ndimage.map_coordinates(getattr(self, name), q, order=order, mode='nearest')

    def court(self, x, y):
        """Metres within the walls, less than nought outside them."""
        out = np.full(np.shape(x), -1e4)
        on = (x > self.LOWER[0]) & (x < self.UPPER[0]) & (y > self.LOWER[1]) & (y < self.UPPER[1])
        out[on] = self.at('inside', x[on], y[on])
        return out

    def shape(self, x, y, z, look):
        on = np.where((x > self.LOWER[0]+1.) & (x < self.UPPER[0]-1.) & (y > self.LOWER[1]+1.) & (y < self.UPPER[1]-1.))[0]
        if not len(on):
            return z
        a, b = x[on], y[on]
        w, own, steep, within = (self.at(k, a, b) for k in ('share', 'z', 'steep', 'inside'))
        p = np.stack([a, b, 0.*a], 1)
        # Where it is steep the rock of crags.py stands out of it, and what lies
        # between is earth in clefts and on ledges.
        crag = smooth((steep-.62+.5*(blots(p, 6., 31)-.5))/.45)*smooth((-within-.2)/1.4)
        rough = crag*(.50*(noise(p, 3.1, 33)-.5)+.24*(noise(p, 1.05, 34)-.5)+.08*(noise(p, .4, 35)-.5))
        court = smooth((within-.1)/1.2)
        go = np.full(len(a), 99.)
        for way in COURT_WAYS:
            go = np.minimum(go, abs(way.near(a, b)[1]))
        # even where people walk
        rough += court*(.10*(noise(p, 5., 36)-.5)+(.05*(noise(p, 1.3, 37)-.5)+.02*(noise(p, .4, 38)-.5))*(.25+.75*smooth((go-1.)/1.)))
        # waves have made the shore even
        dry = .16+.84*smooth((own-.7)/1.6)
        rough += (1.-court)*(1.-crag)*(.35*(noise(p, 5.5, 39)-.5)+.10*(noise(p, 1.4, 40)-.5))*dry
        z = z.copy()
        z[on] += w*(own+rough-z[on])
        if self.soil is not None:
            held, soil, lies = (self.at(k, a, b) for k in ('held', 'soil', 'lies'))
            z[on] += held*(soil+.05*(noise(p, .5, 46)-.5)*lies-z[on])
            crag = np.maximum(crag*(1.-held), held*(1.-.65*lies))
            # No grass grows on its faces, and what lies in the clefts is dark earth.
            look['bare'][on] = np.maximum(look['bare'][on], held*(1.-lies))
        # Off the cliffs the bed falls away at once, as it does today. The survey is
        # too coarse for it and makes a shelf there. The bay in the north keeps its slope.
        off = -signed(SHORE+[(-200., 95.), (-200., -120.)], a, b)
        fall = np.where(off < 7., LOWERED-.5*off, LOWERED-3.5-.44*(off-7.))+.10*(noise(p, 1.4, 47)-.5)
        steeper = smooth((58.-b)/12.)*smooth((a+66.)/20.)*smooth(off/1.5)
        z[on] += steeper*(np.minimum(z[on], fall)-z[on])
        indoors = np.zeros(len(a), bool)
        for at, level in APRONS:
            z[on] += smooth(1.32-np.hypot(a-at[0], b-at[1])/2.6)*(level-.03-z[on])*(within > .3)
        for ring, level in ROOMS:
            within = signed(ring, a, b)
            cut = within > .45
            z[on[cut]] = np.minimum(z[on[cut]], level-.22)
            look['way'][on[within > -.05]] = 0.
            indoors[within > -.05] = True
        look['rock'][on] = np.maximum(look['rock'][on], w*crag)
        look['court'][on] = np.maximum(look['court'][on], w*court)
        # The grass is gone where people go, and has held on elsewhere.
        trod = .27+.46*np.exp(-(go/3.4)**2)
        worn = court*smooth((trod+.9*(blots(p, 3.8, 41)-.5)+.5*(blots(p, 1.1, 42)-.5)+.25*(noise(p, .4, 43)-.5)-.42)/.2)
        # On the motte and at the foot of the walls more grass has held on.
        worn *= 1.-.75*smooth((own-16.)/3.)
        worn[indoors] = 1.
        for at, way, long, deep in SHEDS:
            u, v = (a-at[0])*way[0]+(b-at[1])*way[1], (b-at[1])*way[0]-(a-at[0])*way[1]
            worn = np.maximum(worn, smooth(1.3-np.maximum(abs(u)-long, abs(v)-deep)/.8+.8*(noise(p, .7, 45)-.5)))
        look['bare'][on] = np.maximum(look['bare'][on], w*worn)
        # The causeway is of stone, and its sides stand as walls, see castle.py.
        run, off, level = causeway(a, b)
        long = CAUSEWAY.metres[-1]
        level = level+.035*(noise(p, 1.2, 44)-.5)-.05*smooth(1.-abs(off)/ROAD_HALF)
        on_it = (run > .02) & (run < long-.02) & (abs(off) < ROAD_HALF+.42) & ((run < BRIDGE[0]) | (run > BRIDGE[1]))
        z[on[on_it]] = level[on_it]
        look['bare'][on[on_it]], look['rock'][on[on_it]], look['way'][on[on_it]] = 1., 0., 0.
        return z


def dense(line, step, closed=False):
    """Points along a line of straight pieces, not farther apart than step."""
    p = np.asarray(line, float)
    p = np.concatenate([p, p[:1]]) if closed else p
    out = []
    for a, b in zip(p[:-1], p[1:]):
        n = max(1, int(np.ceil(np.linalg.norm((b-a)[:2])/step)))
        out.append(a+(b-a)*np.arange(n)[:, None]/n)
    return np.concatenate([*out, [] if closed else p[-1:]]) if not closed else np.concatenate(out)


class Line:
    """A line of straight pieces: metres along it and beside it."""

    def __init__(self, points):
        self.points = np.asarray(points, float)
        self.metres = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(self.points[:, :2], axis=0), axis=1))])

    def near(self, x, y):
        best, run, off = np.full(np.shape(x), 1e9), np.zeros(np.shape(x)), np.zeros(np.shape(x))
        for a, b, m in zip(self.points[:-1, :2], self.points[1:, :2], self.metres):
            long = np.linalg.norm(b-a)
            d = (b-a)/long
            t = np.clip((x-a[0])*d[0]+(y-a[1])*d[1], 0., long)
            far = np.hypot(x-a[0]-t*d[0], y-a[1]-t*d[1])
            new = far < best
            best[new], run[new] = far[new], m+t[new]
            off[new] = np.where((y[new]-a[1])*d[0]-(x[new]-a[0])*d[1] > 0., 1., -1.)*far[new]
        return run, off


CAUSEWAY = Line(ROAD_IN)


def causeway(x, y):
    """Metres along the causeway, to its left, and the height of its road."""
    run, off = CAUSEWAY.near(x, y)
    return run, off, np.interp(run, CAUSEWAY.metres, ROAD_IN[:, 2])


def signed(ring, x, y):
    """Metres from the edge of a polygon, more than nought within it."""
    q = np.asarray(ring, float)
    best, odd = np.full(np.shape(x), 1e9), np.zeros(np.shape(x), bool)
    for a, b in zip(q, np.roll(q, -1, 0)):
        d = b-a
        t = np.clip(((x-a[0])*d[0]+(y-a[1])*d[1])/(d@d), 0., 1.)
        best = np.minimum(best, np.hypot(x-a[0]-t*d[0], y-a[1]-t*d[1]))
        if d[1]:
            odd ^= ((a[1] > y) != (b[1] > y)) & (x < d[0]*(y-a[1])/d[1]+a[0])
    return np.where(odd, best, -best)


# The floors within the walls: a room of its own each, and how high it lies. The
# earth is taken away under them.
ROOMS = [([(41.7, -20.4), (53.3, -4.3), (44.9, 2.6), (32.1, -13.4)], FLOOR), ([(14.4, -25.4), (30.6, -23.2), (29.0, -11.6), (12.7, -13.8)], FLOOR-.4),
         ([(4.44, -1.46), (8.16, 3.75), (1.81, 8.29), (-1.91, 3.09)], GATE), (CHAPEL, 17.05), ([(1.7, -70.9), (13.7, -57.8), (9.3, -53.4), (-2.6, -67.0)], 12.75)]

# Before the doors of these the earth is brought up to the floor: a point, and
# how high it lies.
APRONS = [((21.47, -12.62), FLOOR-.4), ((35.78, -8.80), FLOOR), ((14.01, 6.19), 17.05), ((3.24, -60.32), 12.75)]

# The houses of the tenants on the terrace outside the ditch: middle, length, depth
# and a seed. The last is the long house of timber and turf that was dug there.
HOMES = [((-121., 136.), 11.4, 5.5, 1), ((-146., 112.), 9.6, 5.2, 2), ((-172., 126.), 12.2, 5.6, 3), ((-196., 88.), 8.2, 4.8, 4), ((-111., 60.), 10.6, 5.4, 5),
         ((-151., 28.), 12.6, 5.7, 6), ((-133., -22.), 19.0, 6.8, 7)]
# The small house in the upper court: its middle, the way it runs, the height of
# its floor, length, depth and a seed.
# The sheds in the upper court, whose floor is trodden bare: middle, way, half length and half depth.
SHEDS = [((2.9, -40.6), (.311, -.950), 2.6, 2.2), ((-14.0, -69.7), (-.994, .108), 4.9, 2.4)]
HUT = (-12.6, -58.4), (.12, .99), 14.45, 9.8, 5.5, 8
# The summer huts by the upper burn, where the cattle are until the nights get
# cold: middle, length, depth and a seed. Nobody sleeps there in winter.
HUTS = [((-418., 188.), 5.6, 3.6, 11), ((-405., 203.), 5.0, 3.4, 12), ((-421., 209.), 6.2, 3.7, 13)]
# Who lives in them, by their numbers, and which ones one can enter: the boatman
# by the bay, Ewen near the road to the gate, the herdsman up the slope, and
# Adam within the walls. The smith has the long house.
WHO = {0: 'boatman', 4: 'ewen', 5: 'herds', 6: 'smith', 2: 'ponies'}
ENTER = 'boatman', 'ewen', 'herds', 'adam'

# The fields: middle, half their length and width, which way the ridges run, a seed.
FIELDS = [((-80., 141.), (15., 10.), (1., -.28), 311), ((-92., 206.), (19., 11.5), (1., -.22), 321), ((-152., 214.), (15., 9.5), (1., -.12), 331), ((-184., 160.), (15., 9.), (.97, .05), 341)]
# The burns: points down to the loch, half their width, how deep they have cut themselves, a seed.
BURNS = [([(-476., 140.), (-457., 184.), (-445., 218.), (-436., 252.), (-432., 288.), (-423., 323.), (-419., 359.), (-424., 394.), (-423., 430.), (-419., 466.), (-415., 500.), (-409., 516.), (-402., 532.)], 1.0, .72, 351),
         ([(-292., 226.), (-262., 219.), (-240., 215.), (-213., 209.), (-186., 200.), (-159., 192.), (-132., 185.), (-105., 178.), (-79., 169.5), (-65., 167.), (-52., 164.)], .72, .56, 361)]
# The dyke round the land of the castle, from the loch in the south to that in the
# north, and where the road goes through it.
MARCH = [(-119., -221.), (-150., -216.), (-196., -220.), (-250., -214.), (-306., -219.), (-362., -213.), (-414., -218.), (-452., -209.), (-467., -176.), (-463., -120.), (-470., -58.), (-464., 8.), (-469., 72.),
         (-463., 138.), (-468., 204.), (-464., 266.), (-468., 326.), (-466., 384.6), (-469., 436.), (-463., 478.), (-452., 503.), (-440., 517.)]
MARCH_GATE = (-466., 384.8)

# The ways: points, half their width, how much they are used, and a seed. The
# first is the road from the south, where the way from York ends, to the gate, the second goes to the bay where the
# boats lie, the third through the water gate, the others to the houses and up
# to the shielings.
WAYS = [
    ([(-760., 322.), (-704., 338.), (-650., 350.), (-594., 356.), (-538., 370.), (-480., 384.), (-412., 390.), (-360., 384.), (-310., 376.), (-256., 366.), (-210., 348.), (-172., 322.), (-148., 288.), (-134., 250.), (-126., 212.),
      (-120., 176.), (-110., 142.), (-96., 110.), (-78., 78.), (-58., 48.), (-46., 31.), (-36.2, 20.)], 1.25, 1., 211),
    ([(-49., 36.), (-38., 54.), (-29., 68.), (-26., 82.), (-21., 94.), (-15., 101.)], .8, .8, 212),
    ([(0., -17.), (-2.8, -22.), (-4.0, -25.6), (-.4, -27.1), (3.0, -28.4), (5.2, -29.2), (8.4, -30.2), (13., -32.), (20., -36.), (29., -39.4), (36., -40.)], .9, .9, 213),
    ([(-110., 142.), (-132., 130.), (-156., 120.), (-182., 96.), (-200., 66.)], .7, .7, 214),
    ([(-78., 78.), (-100., 74.), (-122., 62.), (-138., 38.), (-141., 6.), (-148., -10.), (-160., -36.), (-156., -72.)], .7, .7, 215),
    ([(-398., 389.6), (-405., 362.), (-411., 326.), (-419., 290.), (-421., 252.), (-416., 222.), (-412., 196.), (-420., 176.)], .6, .6, 219),
    ([(-3., 2.2), (3.5, -2.6), (9., -6.), (18., -8.), (27., -3.), (32., 6.), (33.6, 16.), (34.6, 27.)], 1.5, .9, 216),
    ([(9., -6.), (2., -14.), (-5., -25.), (-9., -38.), (-6., -52.), (2., -60.)], 1.0, .8, 217),
    ([(-9., -38.), (-15., -44.), (-20.6, -47.), (-26., -47.6), (-32., -44.)], .8, .7, 218)]


COURT_WAYS = [Line(points) for points, *_ in WAYS[-3:]]


class Way:
    """A way that feet and hooves have trodden into the land."""

    def __init__(self, points, half, used, seed, wheels=0.):
        p = np.asarray(points, float)
        s = np.concatenate([[0.], np.cumsum(np.sqrt(np.linalg.norm(np.diff(p, axis=0), axis=1)))])
        fine = CubicSpline(s, p)(np.linspace(0., s[-1], 40*len(p)))
        s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(fine, axis=0), axis=1))])
        self.metres = np.arange(0., s[-1], .5)
        self.points = np.stack([np.interp(self.metres, s, fine[:, k]) for k in (0, 1)], 1)
        from scipy.spatial import cKDTree
        self.tree = cKDTree(self.points)
        self.half, self.used, self.seed, self.level, self.wheels = half, used, seed, None, wheels
        self.burns = ()                 # what flows across it

    def near(self, x, y, reach):
        """Which points lie near it, how far to its left, and how far along."""
        far, k = self.tree.query(np.stack([x, y], 1), distance_upper_bound=reach)
        on = np.where(np.isfinite(far))[0]
        k = k[on]
        t = np.gradient(self.points, axis=0)
        t = t[k]/np.linalg.norm(t[k], axis=1, keepdims=True)
        d = np.stack([x[on], y[on]], 1)-self.points[k]
        run = np.clip(self.metres[k]+(d*t).sum(1), 0., self.metres[-1])
        return on, d[:, 1]*t[:, 0]-d[:, 0]*t[:, 1], run

    def settle(self, height):
        """It follows the land, less its smaller bumps, and lies a little in it."""
        z = height(*self.points.T)
        self.level = ndimage.gaussian_filter1d(z, 5., mode='nearest')
        # To a burn it goes down gently, through the water and up again.
        for burn in self.burns:
            far, k = burn.tree.query(self.points)
            ford = burn.level[k]-.15+.10*self.used+.15*np.maximum(far-1.1*burn.half, 0.)
            self.level = np.where(far < 9., np.minimum(self.level, ford), self.level)
            # and on neither side of it lower than the water
            bank = burn.level[k]-.15+.10*self.used+.22*smooth((far-.8*burn.half)/.45)-.16*np.maximum(far-2.4, 0.)
            self.level = np.where(far < 9., np.maximum(self.level, bank), self.level)
        self.level = ndimage.gaussian_filter1d(self.level, .8, mode='nearest')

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
        court = look['court'][on]
        level = np.interp(run, self.metres, self.level)-.10*self.used
        bed = level+.05*(noise(p, .8, self.seed+2)-.5)+.03*(noise(p, .28, self.seed+3)-.5)+.035*np.clip(off/half, -1., 1.)**2
        if self.wheels:
            # two pairs of ruts, now one of them deeper and now the other
            for side, much in ((0., 1.), (.62*np.sin(run/23.+self.seed), .55)):
                line = off-side-.35*(noise(np.stack([run, 0.*run, 0.*run], 1), 9., self.seed+7)-.5)
                # Each wheel has a line of its own, now deep, now worn away, and its edges break.
                own = p+np.sign(line)[:, None]*[17., 5., 0.]
                line = line+.07*(noise(own, .85, self.seed+12)-.5)+.045*(noise(own, .30, self.seed+13)-.5)
                wide = .135*(.70+.80*noise(own, 1.6, self.seed+14))
                rut = np.exp(-(abs(abs(line)-.73)/wide)**2.6)
                deep = self.wheels*much*1.45*smooth((.6*noise(own, 3.4, self.seed+8)+.4*noise(own, 1.2, self.seed+15)-.24)/.46)
                bed -= deep*rut-.55*deep*np.exp(-((abs(line)-.73-wide-.13)/.11)**2)*smooth((noise(own, .62, self.seed+16)-.42)/.22)
                look['wet'][on] = np.maximum(look['wet'][on], rut*much*smooth((blots(p, 4.1, self.seed+9)-.38)/.34)*smooth(-out/.5))
        w = smooth(1.-out/np.maximum(2.2+.8*abs(z[on]-level), .5))*end*(1.-court)
        ford = look['stream'][on] if 'stream' in look else 0.
        z = z.copy()
        z[on] += w*(bed+.55*np.maximum(out, 0.)*np.sign(z[on]-bed)*smooth(abs(z[on]-bed)/.3)-z[on])*smooth((6.-out)/.5)
        # From the bare middle it fades through earth that is trodden now and then into the grass.
        worn = (1.-ford)*smooth((.95-out+1.0*(noise(p, .85, self.seed+4)-.5)+.75*(noise(p, .27, self.seed+5)-.5)+.4*(noise(p, .10, self.seed+10)-.5))/(1.1+.55*self.half))*self.used
        look['bare'][on] = np.maximum(look['bare'][on], worn*np.maximum(end, court))
        look['way'][on] = np.minimum(look['way'][on], out)
        # Water stands in it where it is trodden deepest.
        look['wet'][on] = np.maximum(look['wet'][on], smooth((blots(p, 3.3, self.seed+6)*.75+noise(p, .8, self.seed+11)*.25-.50)/.38)*worn**2)
        return z


def wooded(x, y, z):
    """The woods: oak and birch on the lower slopes, pine and birch above them, and
    none on the wet moor, in the fields and round the castle."""
    p = np.stack([x, y, 0.*x], 1)
    r = np.hypot(np.asarray(x)+40., np.asarray(y)-52.)
    much = .62*blots(p, 330., 51)+.38*blots(p, 95., 52)
    low = smooth((330.-z)/160.)*smooth((z-2.5)/3.)
    out = smooth((much-.40-.22*smooth((z-120.)/200.))/.10)*low
    # What lies round the castle was grazed and cut for its fires.
    return out*smooth((r-170.-60.*(blots(p, 60., 53)-.5))/60.)


def bracken(x, y, z):
    p = np.stack([x, y, 0.*x], 1)
    much = .6*blots(p, 46., 55)+.4*blots(p, 13., 56)
    return smooth((much-.47)/.08)*smooth((z-9.)/8.)*smooth((260.-z)/60.)
