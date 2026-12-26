"""How the road is made at each of its nine places. A road of that time was
where people went, not a thing that somebody had built: it has a new width,
ground and number of tracks every hundred metres. docs/history/way.md says
which place is taken from where."""
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import way  # noqa: E402
from weather import noise, smooth  # noqa: E402

A, B = way.A, way.B
GAP, SLIP, SPLASH, WOODS, STREET, BRIDGE, MOOR = (
    way.GAP, way.SLIP, way.SPLASH, way.WOODS, way.STREET, way.BRIDGE, way.MOOR)

# What a row of a track says, by metres along it: how far its floor reaches to
# the left and to the right, how deep it lies, how steep its sides are, how high
# the banks on them are, whether it is dug to an even fall (1) or goes up and
# down with the land (0), its cross fall, and how much of the floor is bare.
COLUMNS = ('left', 'right', 'deep', 'steep_left', 'steep_right', 'bank_left', 'bank_right', 'cut', 'tilt', 'bare')
ROAD = [
    # 1. The hollow way out of the village: chalk to the left, a slumped side to the right.
    (0., 1.5, 1.5, .05, .5, .4, 0., 0., 1., 0., 1.),
    (12., 1.3, 1.2, .5, 1., .55, .3, 0., 1., 0., 1.),
    (A[1]-8., 1.25, 1.15, 1.2, 1.7, .60, .45, .10, 1., -.02, 1.),
    (62., 1.45, 1.3, 1.05, 1.45, .65, .35, .05, 1., .02, 1.),
    (A[2]+6., 1.15, 1.15, 1.30, 1.8, .55, .45, .10, 1., -.02, 1.),
    (126., 1.5, 1.35, .8, 1.2, .5, .2, 0., 1., 0., 1.),
    (A[3]-2., 1.9, 1.9, .25, .6, .45, 0., 0., .9, 0., .9),
    # 2. The open top: no cut, only wheel lines in the turf.
    (A[3]+18., 3., 3., 0., .4, .4, 0., 0., 0., 0., 0.),
    (GAP-26., 3., 3., 0., .4, .4, 0., 0., 0., 0., 0.),
    # 3. Three tracks squeeze to one in the gap of the old bank.
    (GAP-8., 1.7, 1.6, .30, .8, .7, 0., 0., .6, 0., .8),
    (GAP+4., 1.45, 1.4, .60, 1.1, .8, 0., 0., .9, 0., 1.),
    (GAP+34., 1.2, 1.4, .45, .9, .7, 0., 0., .8, 0., 1.),
    # 4. Down over the slips. The hill is to the right, and stones are thrown to the left.
    (SLIP-4., 1.0, 1.1, .45, .7, .9, .1, 0., .9, .03, 1.),
    (SLIP+34., .95, 1.0, .75, .7, 1.2, .25, 0., 1., .05, 1.),
    (SLIP+72., 1.15, 1.05, .55, .6, 1.1, .3, 0., .9, .03, 1.),
    (SLIP+108., 1.3, 1.2, .35, .8, .6, 0., .15, .8, -.03, 1.),
    (SLIP+145., 1.0, 1.1, .65, 1.1, .7, 0., .2, .9, 0., 1.),
    (SLIP+205., 1.05, .95, .95, 1.0, 1.25, .1, .15, 1., 0., 1.),
    (SPLASH-52., 1.1, 1.2, .60, 1.2, .8, .1, 0., .9, .02, 1.),
    # 5. The spring at the foot.
    (SPLASH-24., 1.6, 1.4, .25, .6, .5, 0., 0., .8, 0., 1.),
    (SPLASH-5., 2.6, 2.4, .12, .35, .35, 0., 0., 1., 0., 1.),
    (SPLASH+7., 2.9, 2.6, .12, .35, .35, 0., 0., 1., 0., 1.),
    (SPLASH+26., 2.1, 2.7, .18, .4, .4, 0., 0., .7, 0., .9),
    # 6. Between the lord's park and the field: wide, for everybody walks round the mud.
    (SPLASH+48., 3.2, 3.7, .10, .4, .4, 0., 0., .5, .01, .9),
    (WOODS-34., 2.6, 3.4, .16, .5, .4, 0., 0., .6, -.01, .9),
    (WOODS, 2.1, 2.5, .28, .6, .5, 0., .1, .7, 0., 1.),
    (WOODS+34., 1.9, 2.1, .40, .8, .6, .1, 0., .8, 0., 1.),
    # 7. The street of Stamford Bridge between its verges.
    (STREET-4., 2.9, 3.1, .75, .9, .7, .1, .05, 1., 0., 1.),
    (STREET+26., 3.2, 3.5, 1.25, .95, .75, .15, .1, 1., 0., 1.),
    (STREET+58., 3.6, 3.3, 1.05, .8, .9, .1, .1, 1., 0., 1.),
    (BRIDGE-26., 3.0, 2.8, .40, .7, .7, 0., 0., 1., 0., 1.),
    (BRIDGE-16., 2.3, 2.3, .06, .5, .5, 0., 0., 1., 0., 1.),
    (BRIDGE+18., 2.3, 2.4, .06, .5, .5, 0., 0., 1., 0., 1.),
    # 8. The moor, where nobody keeps to one track.
    (MOOR+6., 2.5, 2.5, 0., .4, .4, 0., 0., 0., 0., .2),
    (B[0]+8., 2.5, 2.5, 0., .4, .4, 0., 0., 0., 0., .2),
    # 9. The old causeway: stones to the left of the middle, a cart track to the right.
    (B[0]+34., 2.2, 3.2, .40, .7, .5, .2, .15, .9, 0., .9),
    (B[1]-6., 1.7, 3.4, .75, .85, .75, .50, .40, 1., 0., 1.),
    (B[1]+18., 1.7, 3.2, .95, 1.05, .60, .35, .30, 1., 0., 1.),
    (B[2]+18., 1.7, 3.3, .85, .80, .70, .55, .45, 1., 0., 1.),
    (B[3]-8., 1.8, 3.2, .60, .8, .6, .35, .25, 1., 0., 1.),
    (B[3]+30., 2.8, 2.8, .15, .5, .5, 0., 0., 1., 0., 1.),
    (B[4], 4.4, 4.4, .06, .5, .5, 0., 0., 1., 0., 1.)]

# The older way straight down the slips, given up and grown over, the path of
# those on foot that cuts the bend, the way to the ford, and the one to the pits.
OLD = ([(133., -89.), (124., -78.), (110., -66.), (97., -51.), (87., -36.), (76., -24.), (64., -17.), (55., -17.)],
       [(0., .7, .7, .3, .8, .8, 0., 0., .9, 0., .1), (12., .9, .8, 1.3, .95, .8, .2, .1, 1., 0., .1),
        (45., .8, 1.0, 1.85, 1.1, .9, .2, .3, 1., 0., .15), (74., 1., .8, 1.5, .8, 1.1, .2, .1, 1., 0., .1),
        (96., .9, .9, .5, .7, .7, 0., 0., .9, 0., .1), (110., .9, .9, .1, .5, .5, 0., 0., .8, 0., .2)])
FOOT = ([(124., -36.), (113., -31.), (102., -23.), (92., -16.5), (83., -13.5), (75., -13.5), (67.5, -15.5), (60., -16.8)],
        [(0., .3, .3, .06, .6, .6, 0., 0., .8, 0., 1.), (30., .35, .3, .22, .9, .7, 0., 0., .9, 0., 1.),
         (66., .3, .3, .08, .6, .6, 0., 0., .7, 0., 1.)])
FORD = ([(-255., 78.), (-259., 100.), (-259., 128.), (-254., 160.), (-247., 196.), (-243., 226.), (-245., 244.), (-256., 251.)],
        [(0., 2., 2., .5, .7, .7, 0., 0., 1., 0., .9), (24., 1.6, 1.8, .55, .7, .6, 0., 0., .9, 0., .8),
         (90., 1.4, 1.5, .25, .5, .5, 0., 0., .7, 0., .7), (150., 1.7, 1.7, .5, .6, .6, 0., 0., .9, 0., .9),
         (182., 2.6, 2.6, .3, .4, .4, 0., 0., 1., 0., 1.)])
# from the ford along the other bank to the moor
OVER = ([(-269., 252.), (-283., 250.), (-294., 240.), (-303., 220.), (-311., 194.), (-319., 166.),
         (-328., 142.), (-336., 131.5)],
        [(0., 2.4, 2.4, .2, .4, .4, 0., 0., 1., 0., .9), (16., 1.8, 1.8, .3, .5, .5, 0., 0., .8, 0., .8),
         (60., 1.2, 1.3, .12, .5, .5, 0., 0., .5, 0., .6), (150., 1.5, 1.5, .08, .4, .4, 0., 0., .5, 0., .8)])
PITS = ([(-190., 21.5), (-191., 31.), (-194., 41.)],
        [(0., .9, .9, .05, .4, .4, 0., 0., .3, 0., .9), (20., 1.2, 1.2, .05, .4, .4, 0., 0., .2, 0., .9)])


class Track:
    """A line with what the rows say about it."""

    def __init__(self, points, rows, seed, even=4., wild=1.):
        self.line = points if isinstance(points, way.Line) else way.Line(way.spline(points, 1.))
        self.rows, self.seed, self.even, self.wild = np.array(rows, float), seed, even, wild
        self.level = None

    def at(self, s):
        return {name: np.interp(s, self.rows[:, 0], self.rows[:, k+1]) for k, name in enumerate(COLUMNS)}


@lru_cache(None)
def _table(size, seed):
    s = np.arange(-60., 1700., .1)
    return s, noise(s[:, None]*[1., 0., 0.], size, seed)-.5


def wave(s, size, seed):
    """Something that changes along a line, about nought."""
    return np.interp(s, *_table(size, seed))


# how far on both sides of the ford the road is an even ramp, up to the first rut
RAMP = 5.


def dice(i, j, salt):
    """A number from zero to one that belongs to a square."""
    h = (np.asarray(i, 'i8')*374761393+np.asarray(j, 'i8')*668265263+salt*1274126177) & 0xffffffff
    h = ((h ^ (h >> 13))*1274126177) & 0xffffffff
    h = ((h ^ (h >> 16))*2246822519) & 0xffffffff
    return ((h ^ (h >> 13)) & 0xffffff)/16777216.


class Strand:
    """Wheel lines or a path beside the middle of the road: metres along it,
    metres to the left, and how much they are used. A gauge of nought is a path.
    No rut comes near the water of the ford: there everybody goes where he likes.
    lapse is how much of it is left to the grass, roam how far it leaves its line."""

    def __init__(self, rows, gauge=.72, wide=.19, deep=.10, stray=.5, seed=0, lapse=0., roam=0.):
        self.rows, self.gauge, self.wide, self.deep = np.array(rows, float), gauge, wide, deep
        self.stray, self.seed, self.lapse, self.roam = stray, seed, lapse, roam

    def off(self, s):
        r = self.rows
        off = np.interp(s, r[:, 0], r[:, 1])+self.stray*(wave(s, 13., self.seed)+.4*wave(s, 4., self.seed+1))
        if self.roam:
            # so that two of them run together in places and part again
            off = off+self.roam*wave(s, 31., self.seed+2)*np.clip(np.interp(s, r[:, 0], r[:, 2], 0., 0.)/.6, 0., 1.)
        return off

    def used(self, s):
        r = self.rows
        return np.interp(s, r[:, 0], r[:, 2], 0., 0.)

    def cut(self, s):
        """How much of its depth it has."""
        return self.used(s)*smooth((abs(s-SPLASH)-RAMP)/4.5)


def fan(start, end, offset, share, **how):
    """A track of the moor that leaves the others and comes back to them."""
    t = np.linspace(0., 1., 13)
    lean = np.sin(np.pi*t)**.8
    return Strand([(start+(end-start)*k, offset*w, share*min(1., .35+1.2*w)) for k, w in zip(t, lean)], **how)


M0, M1 = MOOR-14., B[0]+30.
STRANDS = [
    # the wheels of the road itself
    Strand([(0., 0., 1.), (A[3]+6., 0., 1.), (240., .3, 1.), (GAP, 0., 1.), (SPLASH-8., 0., 1.), (SPLASH+30., .2, 1.),
            (WOODS, 0., 1.), (STREET, 0., .7), (BRIDGE-22., 0., .5), (BRIDGE-17., 0., 0.)], deep=.115, seed=301),
    # 2. More of them over the top
    Strand([(A[3]+6., 0., 0.), (A[3]+20., 1.2, .7), (222., 3.4, .9), (270., 4.6, .8), (318., 3.0, .9), (350., 1.2, .8),
            (GAP-14., .2, 0.)], deep=.085, seed=303, lapse=.46, roam=1.5),
    Strand([(186., -.4, 0.), (204., -2.4, .8), (238., -4.4, .8), (276., -5.6, .9), (306., -4.8, .8), (338., -2.2, .7),
            (GAP-22., -.3, 0.)], deep=.09, seed=305, lapse=.42, roam=1.6),
    Strand([(196., 4.2, 0.), (214., 6.8, .4), (262., 8.2, .35), (300., 7.2, .4), (330., 4.4, .3), (344., 3., 0.)],
           wide=.24, deep=.07, seed=307, lapse=.54, roam=2.2),
    Strand([(176., -2.6, 0.), (196., -6.2, .35), (232., -7.8, .4), (262., -7.0, .3), (276., -6., 0.)], wide=.24, deep=.07, seed=309, lapse=.52, roam=2.),
    # 4. What the rain has cut between the wheels
    Strand([(GAP+20., .1, 0.), (SLIP, .1, .6), (SLIP+30., -.2, 1.), (SLIP+70., .3, .7), (SLIP+100., 0., .2),
            (SLIP+150., .2, .8), (SLIP+215., -.1, 1.), (SPLASH-40., .2, .5), (SPLASH-26., 0., 0.)], 0., .17, .10, .7, 311),
    # 1. Those on foot go along the top of the lower side
    Strand([(12., -2.8, 0.), (22., -4.0, .7), (A[1], -4.5, .9), (62., -4.2, .9), (A[2]+6., -4.8, .9), (126., -4.2, .8),
            (146., -2.6, 0.)], 0., .27, .05, .6, 313),
    # 5. The dry way round on the upper side, and a second pair through the water
    Strand([(SPLASH-40., .8, 0.), (SPLASH-24., 4.2, .6), (SPLASH-6., 7.6, .7), (SPLASH+10., 7.4, .7), (SPLASH+28., 3.8, .6),
            (SPLASH+44., 1.6, 0.)], deep=.06, seed=315),
    Strand([(SPLASH-26., .4, 0.), (SPLASH-14., 1.7, .8), (SPLASH+14., 1.9, .9), (SPLASH+34., 2.4, .7), (WOODS-24., 2.3, .6),
            (WOODS-6., .6, 0.)], deep=.10, seed=317),
    # 6. The third pair, by the field
    Strand([(SPLASH+30., -.4, 0.), (SPLASH+44., -2.2, .6), (WOODS-40., -2.7, .7), (WOODS-10., -1.4, .4), (WOODS+4., -.3, 0.)],
           deep=.08, seed=319),
    # 8. The moor
    fan(M0, M1, .8, 1., deep=.10, stray=1.6, seed=321),
    fan(M0+4., M1-12., 6.4, .7, deep=.08, stray=2.2, seed=323, lapse=.50),
    fan(M0+8., M1-4., -5.6, .8, deep=.08, stray=2., seed=325, lapse=.47),
    fan(M0+2., M1-24., 11.5, .8, gauge=0., wide=.32, deep=.08, stray=2.6, seed=327, lapse=.44),
    fan(M0+14., M1-8., 16.5, .55, gauge=0., wide=.28, deep=.07, stray=3., seed=329, lapse=.53),
    fan(M0+6., M1-18., -10.8, .8, gauge=0., wide=.30, deep=.08, stray=2.6, seed=331, lapse=.48),
    fan(M0+18., M1-2., -15.4, .6, gauge=0., wide=.28, deep=.07, stray=3., seed=333, lapse=.55),
    fan(M0+30., M1-34., -20.5, .5, gauge=0., wide=.26, deep=.06, stray=3., seed=335, lapse=.56),
    # 9. Carts go beside the stones
    Strand([(M1-6., 0., 0.), (B[0]+44., -1.6, .9), (B[1], -2.0, 1.), (B[2]+20., -1.9, 1.), (B[3], -1.7, 1.), (B[3]+22., 0., 1.),
            (B[4], 0., .8)], deep=.11, seed=337)]

# 9. The old stones: from where to where, how far to the left, half their width,
# and how high their back stands above the earth.
STONES = (B[0]+30., B[3]+24., .55, 1.35, .12)
# The ditch at the foot of the left bank: metres to the left, width and depth.
DITCH = (B[0]+40., B[3]-6., 2.55, .42, .55)


def broken(s):
    """Where the stones of the causeway have gone, from none to all."""
    a, b = STONES[:2]
    gone = smooth((wave(s, 11., 341)-.10)/.08)
    return np.maximum(gone, 1.-smooth((s-a)/7.)*smooth((b-s)/7.))


def scars():
    """Where wheels and hooves have scraped the turf off the sides of the
    cutting: metres along the road, side, metres from its edge, half the length and
    half the width. They are small and far from each other."""
    rng = np.random.default_rng(1370)
    out, s = [], 15.
    while s < SPLASH-36.:
        out.append((s, rng.choice([-1., 1.]), rng.uniform(.16, .40), .15+.6*rng.random()**1.7, rng.uniform(.13, .28)))
        s += rng.uniform(9., 17.)
    return np.array(out)


def puddles():
    """Where water stands after rain: metres along the road, metres to the left,
    half its length and width, and how deep."""
    rng = np.random.default_rng(1369)
    out = []
    # On the clay and on the moor it stands in the ruts, in the ditch of the
    # last lane it always does.
    for a, b, gap, strands in ((SPLASH+30., STREET-6., 4.5, (0, 9, 10)), (M0+22., M1-14., 6.5, (11, 12, 13))):
        s = a
        while s < b:
            k = STRANDS[strands[int(rng.integers(len(strands)))]]
            if k.used(s) > .3:
                side = k.gauge*(1. if rng.random() < .5 else -1.)
                out.append((s, float(k.off(s))+side, rng.uniform(.6, 1.9), rng.uniform(.20, .46), rng.uniform(.04, .09)))
            s += gap*rng.uniform(.5, 1.5)
    s = DITCH[0]+4.
    while s < DITCH[1]-4.:
        out.append((s, DITCH[2]+.35*float(wave(s, 7., 351)), rng.uniform(1.4, 2.4), rng.uniform(.26, .40), .13))
        s += rng.uniform(4.2, 7.)
    return np.array(out)


# Older than the road, or beside it.
# The bank and ditch along the edge of the slope, from the south. The ditch is
# on the side of the plain.
BANK = [(62., -330.), (101., -274.), (146., -198.), (188., -123.), (211., -78.), (222., -30.), (214., 30.), (222., 90.), (246., 180.)]
BARROW = (290., -138.5, 8.6, 1.35)          # where, how far it reaches, how high
# Where, how far, how deep. A dew pond is no deeper than a man's hip in truth;
# these two are deep enough to swim (C).
POND = (352., -169.5, 7.6, 1.95)
SPRING = (-52.9, -112.1, 5.2, .95)
POOL = (-388., 141., 9., 1.95)               # on the moor
# How the shore of each goes in and out: for one, two and three bays round it, how
# much of its reach, and in which direction.
BAYS = (((.10, 2.3), (.17, .5), (.08, 1.2)), ((.12, .4), (.20, 2.0), (.10, 2.6)), ((0., 0.), (.06, .8), (0., 0.)))


def shore(k, x, y):
    """How far a pond reaches in the direction of a point beside its middle, as a
    share of its reach. Beasts come down to it on one side."""
    turn = np.arctan2(y, x)
    return 1.+sum(much*np.cos((n+1)*(turn-at)) for n, (much, at) in enumerate(BAYS[k]))


# Level places for the houses of the street: middle, width along the street,
# depth, and the direction that the front looks.
HOMES = [(-229.5, 58.5, 11., 7., (-.55, -.83)), (-240.5, 34.5, 10., 6.5, (.35, .94)), (-238., 80., 12., 6.5, (-.95, -.30)),
         (-240., 101., 12., 6.5, (-.97, -.22)), (-271.5, 86., 11., 6.5, (.97, .24)), (-265.5, 63., 9., 6., (.88, .48)),
         (-243., 126., 11., 6.5, (-1., 0.))]
# The ash that lies across the old way: metres along it and to its left, and how
# far its trunk is turned out of its direction.
FALLEN = (44., 2.6, -1.25)
# The gap in the left hedge by which carts go into the field, shut with two
# hurdles: metres along the road and to the left of it, half its width.
INTO_FIELD = (149., 4.3, 1.85)
