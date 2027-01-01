"""The plan of the village where the archers lie: its houses, lanes, yards and walls,
the church, the castle, both gates and the threshing floors, as lists of places.

x is east and y is north, in metres from the middle of the street. What is taken from
the dig and the survey of Fuenteungrillo, what was turned to fit the street, and what
is ours stands in docs/history/camp.md."""
import sys
from collections import namedtuple
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import ground as city_ground  # noqa: E402
import kit  # noqa: E402

# how far he can walk: west and south, east and north
ROOM = np.array([-32., -52.]), np.array([64., 70.])
PITCH = .25
#: Where the low sun comes between the houses, at the bout and on the way out: x from and to, y from and to.
SUNNY = (-4., 6., -7., 10.), (-4., 37., 25., 48.)
#: The days of the story, 29 and 30 July 1367 of the calendar that people had then, as a day of
#: the sun's year, how far north the village lies, and the hours at which the sun stands low in it.
DAY, NORTH, LOW_SUN = 218, 41.65, (18.45, 18.6, 18.75, 18.9, 5.25, 5.5, 5.75, 6.0)
#: Where the story takes place. The lead reads them from here.
SPOTS = {'adam': (-2.45, -21.6), 'william': (-2.45, -18.3), 'well': (7.1, 16.6), 'clerk': (4.55, -2.9), 'fire': (1.30, -13.3), 'bout': (.4, 1.9),
         'last_house': (-.6, 27.6), 'stephen_from': (22.5, 40.8)}

#: Where people talk with each other, and a wall is looked at from a step away.
TALKS = [(-2.45, -21.6), (-2.45, -18.3), (-3.07, -20.0), (-2.55, -23.65), (-.24, 28.14), (2.3, 28.3), (-3.40, 1.38), (-3.44, 2.22), (4.55, -2.9), (3.05, -19.9), (2.95, -21.9), (3.35, -12.8), (3.40, -10.7)]

#: A house: its front from left to right for somebody who comes out of it, how deep it
#: is, how high its eave, what its walls are coated with, how much of the coat has
#: fallen, the holes of the front: (kind, metres along, how wide, sill, head), how high
#: its walls are of stone, and the holes of its other three walls, each seen from outside.
House = namedtuple('House', 'a b deep eave sort worn holes stone others', defaults=(1.1, ((), (), ())))
door = lambda s, wide=1.02, high=1.92: ('door', s, wide, 0., high)
window = lambda s, wide=.46, sill=1.25, head=1.72: ('window', s, wide, sill, head)
gate = lambda s, wide=2.2, high=2.35: ('gate', s, wide, 0., high)

HOUSES = {
    # the street itself
    'south west': House((-5.7, -35.6), (-3.6, -27.4), 6.6, 2.62, 'coat', .22, [door(5.2), window(2.2)], 1.20, ((), [door(3.1, .92, 1.80), window(5.6, .34, 1.45, 1.80)], ())),
    'second': House((-3.1, -14.2), (-2.77, -3.95), 6.8, 2.78, 'coat', .34, [door(3.0, 1.06, 1.95), window(6.6, .50, 1.22, 1.74), window(9.2, .34, 1.62, 1.94)], 1.05),
    'limed': House((-3.35, -3.3), (-3.65, 2.6), 7.2, 3.02, 'lime', .12, [door(2.1, 1.12, 2.02), window(4.4, .52, 1.20, 1.80)], .46, ([window(4.9, .40, 1.50, 1.95)], (), ())),
    'fourth': House((-3.9, 13.5), (-3.05, 23.5), 6.4, 2.58, 'coat', .26, [door(2.4, 1.00, 1.90), window(5.4, .44, 1.30, 1.74)], 1.42),
    'last': House((-2.75, 24.1), (3.0, 34.4), 7.0, 3.95, 'coat', .20, [gate(7.7, 2.3, 2.45), door(2.7, 1.10, 2.0), window(2.7, .50, 2.75, 3.32), window(7.4, .50, 2.85, 3.38)], 1.30,
                  ([window(3.4, .42, 2.70, 3.20)], [window(4.0, .36, 1.55, 1.90), door(8.1, .96, 1.86)], ())),
    'corner': House((10.3, 30.6), (5.7, 24.5), 4.5, 2.74, 'lime', .18, [door(4.9, 1.04, 1.94), window(2.0, .46, 1.28, 1.76)], .52, ((), [window(2.6, .36, 1.50, 1.86)], ())),
    'by the well': House((11.6, 20.4), (11.9, 12.4), 6.0, 2.66, 'coat', .24, [door(4.6, 1.04, 1.92), window(2.0, .48, 1.24, 1.74), window(6.7, .36, 1.50, 1.86)], 1.55),
    'fifth': House((4.6, 12.1), (4.55, 1.7), 6.9, 2.86, 'coat', .46, [door(7.4, 1.08, 1.96), window(3.0, .50, 1.22, 1.76)], .78, ((), (), [window(3.2, .36, 1.5, 1.86)])),
    'pay': House((4.35, -7.6), (3.95, -18.1), 6.6, 2.92, 'lime', .28, [door(6.9, 1.10, 1.98), window(3.0, .50, 1.24, 1.78)], .60),
    'south east': House((3.2, -25.9), (1.9, -35.7), 6.2, 2.60, 'coat', .30, [door(3.1, 1.00, 1.90), window(6.6, .46, 1.26, 1.72)], 1.36),
    'end': House((1.5, -36.3), (-8.4, -42.3), 6.4, 2.72, 'lime', .14, [door(8.4, 1.04, 1.94), window(4.0, .50, 1.24, 1.76)], .56),
    # both sides of the back lane, from the west lane down to the lower gate
    'behind the limed': House((-15.85, 3.3), (-15.3, -5.3), 4.75, 2.48, 'coat', .30, [door(2.3, .96, 1.84), window(5.6, .36, 1.42, 1.78)], 1.62),
    'low': House((-14.95, -11.6), (-14.45, -19.3), 4.5, 2.36, 'coat', .42, [door(5.3, .98, 1.82), window(2.1, .34, 1.45, 1.78)], 1.15),
    'at the cross': House((-18.35, -2.7), (-19.15, 5.2), 6.6, 2.70, 'coat', .26, [door(3.4, 1.04, 1.90), window(6.1, .44, 1.30, 1.74)], 1.28, ([window(3.3, .38, 1.5, 1.88)], (), ())),
    'stone house': House((-17.75, -11.7), (-18.3, -3.0), 6.9, 2.84, 'coat', .30, [gate(5.9, 2.0, 2.20), window(2.2, .32, 1.55, 1.92)], 9.),
    'loom': House((-16.15, -25.0), (-17.35, -17.4), 6.4, 2.58, 'lime', .36, [door(4.6, 1.00, 1.90), window(1.9, .52, 1.20, 1.74), window(6.5, .30, 1.60, 1.90)], .66),
    'lower gate': House((-19.5, -41.9), (-14.9, -39.0), 5.6, 2.66, 'coat', .22, [door(3.6, 1.02, 1.90), window(1.5, .36, 1.45, 1.82)], 1.48, ([window(3.0, .34, 1.5, 1.84)], (), ())),
    'under the wall': House((-9.2, -43.1), (-17.4, -47.1), 5.6, 2.54, 'coat', .40, [door(2.4, 1.00, 1.88), gate(6.4, 2.1, 2.22)], 1.24),
    # and up to the north, round the last house
    'cooper': House((-15.95, 21.2), (-16.95, 12.1), 5.1, 2.62, 'coat', .28, [door(6.2, 1.02, 1.90), window(2.7, .46, 1.26, 1.72)], 1.34),
    'north west': House((-19.95, 15.2), (-19.35, 22.4), 6.2, 2.72, 'coat', .36, [door(2.2, 1.00, 1.90), window(5.0, .42, 1.34, 1.76)], .94),
    'bend': House((-15.1, 30.1), (-10.3, 35.9), 6.0, 2.60, 'lime', .30, [door(4.9, 1.02, 1.90), window(2.1, .44, 1.30, 1.74)], .70),
    'way out': House((5.0, 36.7), (13.2, 41.6), 5.6, 2.76, 'coat', .24, [door(2.6, 1.04, 1.92), window(5.0, .48, 1.24, 1.74), window(7.4, .34, 1.55, 1.88)], 1.44, ((), (), [window(3.0, .34, 1.5, 1.84)])),
    'upper gate': House((22.9, 45.0), (31.7, 47.4), 5.4, 2.92, 'coat', .18, [gate(6.6, 2.2, 2.30), door(2.2, 1.06, 1.94), window(4.3, .44, 1.34, 1.78)], 9.),
    # those that are only seen over the others
    'castle row 1': House((-27.6, -14.6), (-28.4, -5.4), 6.2, 2.6, 'coat', .3, [door(4.)], 1.2),
    'castle row 2': House((-27.0, -24.6), (-27.5, -15.6), 5.8, 2.8, 'coat', .4, [door(5.)], 1.3),
    'castle row 3': House((-35.8, 1.4), (-28.2, 3.4), 5.4, 2.5, 'coat', .3, [door(3.)], 1.1),
    'north row 1': House((-30.1, 25.4), (-22.6, 31.4), 5.4, 2.6, 'coat', .3, [door(3.)], 1.1),
    'north row 2': House((-19.6, 38.8), (-11.8, 43.6), 5.8, 2.7, 'lime', .3, [door(5.)], .8),
    'north row 3': House((-9.2, 45.2), (.6, 47.2), 5.6, 2.5, 'coat', .3, [door(4.)], 1.2),
    'north row 4': House((3.6, 48.6), (12.8, 50.2), 5.4, 2.8, 'coat', .3, [door(6.)], 1.4),
    'north row 5': House((15.4, 50.4), (20.9, 51.6), 4.0, 2.4, 'coat', .4, [door(3.)], 9.),
    'east 1': House((20.6, 18.2), (20.9, 9.0), 6.0, 2.7, 'coat', .3, [door(5.)], 1.2),
    'east 2': House((33.6, 7.2), (34.6, 16.6), 6.2, 2.6, 'lime', .3, [door(3.)], .8),
    'east 3': House((17.2, 4.4), (16.3, -5.2), 6.2, 2.8, 'coat', .3, [door(4.)], 1.3),
    'east 4': House((14.6, -10.2), (14.1, -19.0), 5.6, 2.6, 'coat', .3, [door(4.)], 1.1),
    'east 5': House((30.0, -9.6), (31.6, .2), 6.4, 2.5, 'coat', .3, [door(3.)], 1.2),
    'east 6': House((13.2, -23.4), (11.6, -33.4), 6.4, 2.7, 'coat', .3, [door(5.)], 1.5),
    'east 7': House((25.8, -23.2), (28.4, -13.6), 5.8, 2.6, 'lime', .3, [door(4.)], .9),
    'east 8': House((33.4, 26.4), (34.0, 18.8), 4.6, 2.6, 'coat', .3, [door(4.)], 1.2),
    'south 1': House((9.0, -40.8), (.2, -47.0), 5.2, 2.7, 'coat', .3, [door(4.)], 1.2),
    'south 2': House((-3.4, -49.4), (-11.0, -52.2), 3.6, 2.4, 'coat', .3, [door(4.)], 1.2),
}
#: Walls round the yards: from, to, how high, how thick, whether tiles lie on top, a gate
#: (metres along, how wide), and how high it is of stone. Over that it is rammed earth, and
#: a wall that is all of stone has rough slabs on its head.
WALLS = [
    ((-3.5, -27.2), (-3.12, -14.4), 2.25, .52, False, (11.0, 2.3), .95),
    ((-3.81, 7.3), (-3.95, 13.3), 2.35, .50, True, None, 1.15),
    # A lane goes up to the west here. The low sun comes in through it on summer evenings.
    ((-15.5, 10.6), (-3.75, 6.75), 2.15, .50, False, None, 9.),
    ((6.9, 1.6), (6.75, -7.5), 2.40, .50, True, None, 1.05),
    ((3.85, -18.3), (3.3, -25.7), 2.20, .52, False, None, 1.30),
    # the back lane
    ((-15.25, -5.6), (-14.98, -11.3), 2.05, .50, False, (2.9, 1.9), 9.),
    ((-14.4, -19.6), (-10.3, -25.5), 2.00, .50, False, None, 1.10),
    ((-17.40, -17.1), (-17.72, -12.0), 1.95, .50, False, None, 9.),
    # the corners beside the house without a roof
    ((-19.2, 5.3), (-19.9, 6.8), 1.55, .50, False, None, 9.),
    ((-19.95, 13.3), (-19.95, 15.1), 1.70, .50, False, None, 9.),
    # the lane round the north
    ((-9.3, 27.75), (-15.75, 21.55), 2.10, .50, False, (4.6, 1.9), 1.20),
    ((-19.3, 22.7), (-15.45, 29.8), 1.90, .52, False, None, 9.),
    ((-10.0, 36.2), (-4.4, 41.3), 2.15, .50, False, None, 1.05),
    ((-4.3, 41.5), (2.2, 41.6), 2.00, .48, False, (2.3, 1.9), 9.),
    # the way out, and the lane from the well to the church
    ((13.5, 41.8), (22.6, 44.9), 2.25, .50, True, (4.4, 2.3), 1.25),
    ((14.25, 33.1), (10.6, 31.0), 2.20, .50, True, None, 1.10),
    ((13.95, 28.2), (14.31, 32.42), 1.85, .48, False, None, 9.),
    ((17.0, 26.9), (12.85, 20.85), 2.10, .50, False, (3.9, 1.9), 9.),
    # The yard of the church ends at the houses behind it.
    ((39.3, 28.1), (15.1, 22.95), 1.90, .50, False, None, 9.),
    # Behind the church nobody has any business.
    ((19.75, 25.5), (19.15, 23.7), 1.95, .50, False, None, 9.),
    ((33.35, 26.7), (32.95, 28.75), 1.90, .50, False, None, 9.),
    # the corners beside both gates, and behind the house without a roof
    ((31.9, 47.55), (33.9, 48.1), 2.10, .50, False, None, 9.),
    ((-17.6, -47.25), (-19.95, -47.95), 2.00, .50, False, None, 9.),
    ((-21.45, -42.25), (-19.6, -41.95), 2.05, .50, False, None, 9.),
    ((-22.6, -37.6), (-22.3, -32.6), 1.90, .50, False, None, 9.),
    # those that are only seen over the others
    ((-25.9, 5.4), (-28.3, 5.1), 1.8, .5, False, None, 9.),
    ((-28.4, -5.2), (-25.35, -3.5), 1.8, .5, False, None, 9.),
    ((-26.3, 15.9), (-27.3, 25.2), 1.8, .5, False, None, 9.),
    ((18.0, 12.9), (20.6, 13.2), 1.9, .5, False, None, 9.),
    ((11.6, 5.2), (17.1, 4.6), 1.9, .5, False, None, 9.),
    ((11.0, -7.9), (14.5, -9.9), 1.9, .5, False, None, 9.),
    ((10.6, -18.6), (14.0, -19.2), 1.9, .5, False, None, 9.),
    ((9.5, -26.9), (12.6, -26.3), 1.9, .5, False, None, 9.),
    ((11.2, -34.1), (8.3, -36.8), 1.9, .5, False, None, 9.),
    ((27.35, 7.9), (26.95, 9.1), 1.9, .5, False, None, 9.),
    ((20.2, -10.6), (22.6, -11.6), 1.9, .5, False, None, 9.),
    ((23.6, 3.7), (25.2, 1.5), 1.9, .5, False, None, 9.),
    ((-11.3, 51.4), (-10.6, 50.85), 1.8, .5, False, None, 9.),
    ((1.0, 47.5), (3.4, 48.5), 1.8, .5, False, None, 9.),
]
#: Houses whose roofs fell in long ago: the corners against the sun, how thick the walls are,
#: the lowest and the highest of what still stands, and the doors: (wall, metres along, how wide).
RUINS = {
    'west plot': ([(-19.95, 6.9), (-19.95, 13.2), (-29.6, 16.2), (-29.6, 9.9)], .68, .42, 1.15, [(0, 2.3, 1.15)]),
    'oven': ([(-15.45, -31.9), (-16.25, -25.6), (-22.6, -26.4), (-21.8, -32.7)], .66, .75, 2.15, [(0, 3.9, 1.05)]),
}
#: The lanes: how wide, and the line of their middle.
LANES = {
    'west lane': (1.55, [(-3.0, 4.75), (-9.3, 6.75), (-15.0, 8.55), (-18.0, 9.3)]),
    'back lane': (1.15, [(-18.0, 9.3), (-17.45, 2.0), (-16.75, -8.0), (-16.05, -17.0), (-14.3, -24.5), (-13.45, -30.0), (-13.7, -35.0), (-12.7, -40.0)]),
    'north lane': (1.15, [(-18.0, 9.3), (-18.3, 15.0), (-17.35, 22.0), (-13.5, 28.8), (-9.0, 33.6), (-5.6, 38.6), (-2.2, 39.2), (4.2, 35.3)]),
    'church lane': (1.15, [(8.9, 19.9), (10.7, 21.3), (14.6, 26.6), (15.7, 29.6), (15.9, 33.0), (16.3, 36.9)]),
}
#: The church of Santa Maria beside the street: the middle of its west front, which way it
#: looks, how long and how wide the nave is, the chancel the same, and the round of the apse.
CHURCH = dict(at=(19.0, 29.0), along=(np.cos(np.radians(12.)), np.sin(np.radians(12.))), nave=(10.6, 7.4), chancel=(2.9, 6.1), apse=2.75, eaves=5.0, door=6.2)
#: The low wall of the churchyard along the street, open before the door of the church.
CHURCHYARD = [((35.6, 40.55), (25.2, 38.1)), ((22.9, 37.5), (17.7, 35.95)), ((17.35, 35.3), (18.05, 32.9))]
#: The castle at the west end: the middle of the upper court, half its side, how far it is
#: turned, how far the lower court goes on to the south, and how wide the tower in its corner is.
CASTLE = dict(at=(-63., -10.), half=12.5, turn=np.radians(30.), lower=22., thick=2.0, high=8.4, tower=9.6, top=14.5)
#: The wall of the village against the sun, with its outside on the right hand, from the lower
#: gate round to the castle, and the rest from the castle to the gate. Between two lines lies a gate.
RING = {
    'south and east': [(-21.35, -48.1), (-19.9, -53.0), (-10., -57.5), (2., -55.5), (13., -49.), (22., -39.), (29.5, -27.), (33.5, -12.), (37., 4.), (40., 18.), (41., 30.), (37.35, 40.3)],
    'north': [(35.55, 47.1), (34.2, 53.4), (21., 57.2), (4., 57.4), (-12., 53.4), (-28., 44.), (-39., 32.), (-46., 19.), (-50., 8.), (-57.1, 5.0)],
    'west': [(-36.9, -33.2), (-24.6, -38.2), (-23.15, -42.3)],
}
THICK, HIGH = 1.45, 3.7                      # the wall of the village
#: Both gates: the middle of the way, which way one goes out, half the opening, how high the
#: block over it is, half its depth, and whether its leaves stand open.
GATES = {
    'upper': dict(at=(36.88, 43.82), out=(.965, .262), half=1.55, high=6.3, deep=1.50, open=True),
    'lower': dict(at=(-22.25, -45.2), out=(-.955, -.297), half=1.45, high=5.2, deep=1.05, open=False),
}
#: Threshing floors before the upper gate: the middle, how wide, and what lies on them.
FLOORS = {
    'north': ((50.5, 57.8), 8.2, 'spread'),
    'south': ((52.0, 36.6), 7.4, 'heaped'),
    'far': ((74.0, 64.0), 8.0, 'spread'),
    'farther': ((78.0, 43.0), 7.6, 'heaped'),
}
#: Dry walls round them, so high.
BALKS = [((35.9, 50.6), (41.5, 66.4)), ((41.5, 66.4), (61.0, 67.0)), ((61.0, 67.0), (62.4, 53.0)), ((62.4, 47.2), (61.5, 28.6)), ((61.5, 28.6), (40.9, 27.1))]
BALK = .92
#: What shuts the road between them: the middle and which way it stands.
BAR = (62.3, 50.1), (-.12, 1.), 2.75


def sun(day, hour):
    """Which way the sun stands at an hour of the sun, as a direction to it."""
    down, up = np.radians(23.44*np.sin(2.*np.pi*(day-81)/365.25)), np.radians(NORTH)
    turn = np.radians((hour-12.)*15.)
    return np.array([-np.cos(down)*np.sin(turn), np.sin(down)*np.cos(up)-np.cos(down)*np.sin(up)*np.cos(turn), np.sin(up)*np.sin(down)+np.cos(up)*np.cos(down)*np.cos(turn)])


def sides(a, b, deep):
    """Where the four walls of a house begin and end, each seen from outside."""
    a, b = np.array(a, float), np.array(b, float)
    d = kit.unit(b-a)
    inward = np.array([-d[1], d[0]])*deep
    ring = [a, b, b+inward, a+inward]
    return ring, ring[1:]+ring[:1]


def strip(a, b, thick):
    """The ground of a wall whose outer face goes from a to b, outside on the right hand."""
    a, b = np.array(a, float), np.array(b, float)
    d = kit.unit(b-a)
    inward = np.array([-d[1], d[0]])*thick
    return [a, b, b+inward, a+inward]


def struck(p, d, rings, far=.60):
    """Metres from a point along d to the next of these polygons, or none. Within one it is nought."""
    import strone
    if any(strone.signed(np.asarray(ring, float), *(np.array([v]) for v in p))[0] > 0. for ring in rings):
        return 0.
    best = None
    for ring in rings:
        q = np.asarray(ring, float)
        for a, b in zip(q, np.roll(q, -1, 0)):
            e = b-a
            cross = d[0]*e[1]-d[1]*e[0]
            if abs(cross) < 1e-9:
                continue
            w = a-p
            t, s = (w[0]*e[1]-w[1]*e[0])/cross, (w[0]*d[1]-w[1]*d[0])/cross
            if 0. <= t < far and 0. <= s <= 1. and (best is None or t < best):
                best = float(t)
    return best


def yards():
    """The walls of the yards, each drawn out at its ends until it meets the house or the wall
    beside it, so that no light comes in between."""
    fixed = [sides(h.a, h.b, h.deep)[0] for h in HOUSES.values()]+[ring for ring, *_ in RUINS.values()]
    fixed += [strip(a, b, THICK) for line in RING.values() for a, b in zip(line[:-1], line[1:])]+[piers(name)[2] for name in GATES]
    out = []
    for k, (a, b, high, thick, tiled, gate_, stones) in enumerate(WALLS):
        rings = fixed+[strip(*row[:2], row[3]) for j, row in enumerate(WALLS) if j != k]
        ends, more = [np.array(a, float), np.array(b, float)], []
        d = kit.unit(ends[1]-ends[0])
        inward = np.array([-d[1], d[0]])*thick
        for p, way in ((ends[0], -d), (ends[1], d)):
            hits = [struck(p+inward*share+way*.001, way, rings) for share in (.04, .96)]
            hits = [t for t in hits if t is not None]
            more.append(min(max(hits), min(hits)+.16)+.04 if hits else 0.)
        out.append((tuple(ends[0]-d*more[0]), tuple(ends[1]+d*more[1]), high, thick, tiled, (gate_[0]+more[0], gate_[1]) if gate_ else None, stones))
    return out


def rings():
    """The wall of the village, whose ends reach into the gates and the castle."""
    out = {}
    for name, line in RING.items():
        q = [np.array(p, float) for p in line]
        q[0], q[-1] = q[0]-kit.unit(q[1]-q[0])*.45, q[-1]+kit.unit(q[-1]-q[-2])*.45
        out[name] = [tuple(p) for p in q]
    return out


def courts():
    """The corners of both courts of the castle and of its tower, against the sun."""
    c = CASTLE
    at, h = np.array(c['at']), c['half']
    u = np.array([np.cos(c['turn']), np.sin(c['turn'])])
    v = np.array([-u[1], u[0]])
    upper = [at+u*h-v*h, at+u*h+v*h, at-u*h+v*h, at-u*h-v*h]
    low = c['lower']
    lower = [upper[3]-v*low, upper[0]-v*low, upper[0], upper[3]]
    t = c['tower']
    tower = [upper[0], upper[0]+v*t, upper[0]+v*t-u*t, upper[0]-u*t]
    return upper, lower, tower


def church():
    """The corners of the nave and of the chancel, and the middle of the apse."""
    c = CHURCH
    at, u = np.array(c['at']), np.array(c['along'])
    v = np.array([-u[1], u[0]])
    (long, wide), (more, less) = c['nave'], c['chancel']
    box = lambda s0, s1, w: [at+u*s0-v*.5*w, at+u*s1-v*.5*w, at+u*s1+v*.5*w, at+u*s0+v*.5*w]
    return box(0., long, wide), box(long, long+more, less), at+u*(long+more)


def piers(name):
    """The two blocks of a gate beside its way, each four corners, and the whole of it."""
    g = GATES[name]
    at, out = np.array(g['at']), kit.unit(np.array(g['out']))
    d = np.array([-out[1], out[0]])
    deep, half = g['deep'], g['half']
    block = lambda s0, s1: [at+d*s0+out*deep, at+d*s1+out*deep, at+d*s1-out*deep, at+d*s0-out*deep]
    return block(-half-1.9, -half), block(half, half+1.9), block(-half-1.9, half+1.9)


def balks():
    return [strip(a, b, .62) for a, b in BALKS]


def solids():
    """The ground of everything that stands there and was built, as polygons."""
    out = {}
    for name, h in HOUSES.items():
        out[f'house {name}'] = sides(h.a, h.b, h.deep)[0]
    for k, (a, b, _, thick, *_) in enumerate(yards()):
        out[f'wall {k}'] = strip(a, b, thick)
    for name, (ring, thick, _, _, doors) in RUINS.items():
        for k, (a, b) in enumerate(zip(ring, ring[1:]+ring[:1])):
            a, b = np.array(a), np.array(b)
            d = kit.unit(b-a)
            long, s = float(np.hypot(*(b-a))), 0.
            for _, at, wide in sorted(q for q in doors if q[0] == k):
                out[f'ruin {name} {k} {s:.0f}'] = strip(a+d*s, a+d*(at-.5*wide), thick)
                s = at+.5*wide
            out[f'ruin {name} {k} {s:.0f}'] = strip(a+d*s, a+d*long, thick)
    for name, line in rings().items():
        for k, (a, b) in enumerate(zip(line[:-1], line[1:])):
            out[f'village wall {name} {k}'] = strip(a, b, THICK)
    for name, g in GATES.items():
        one, two, whole = piers(name)
        if g['open']:
            out[f'gate {name} left'], out[f'gate {name} right'] = one, two
        else:
            out[f'gate {name}'] = whole
    upper, lower, tower = courts()
    for name, ring in (('upper court', upper), ('lower court', lower), ('tower', tower)):
        out[name] = ring
    nave, chancel, apse = church()
    out['nave'], out['chancel'] = nave, chancel
    out['apse'] = [tuple(apse+CHURCH['apse']*np.array([np.cos(a), np.sin(a)])) for a in np.arange(20)*np.pi/10]
    for k, (a, b) in enumerate(CHURCHYARD):
        out[f'churchyard {k}'] = strip(a, b, .55)
    (x, y), way, half = BAR
    out['bar'] = city_ground.rectangle((x, y), way, (half, .15))
    for k, ring in enumerate(balks()):
        out[f'balk {k}'] = ring
    return {k: [tuple(map(float, q)) for q in ring] for k, ring in out.items()}


def reach(more=(), step=.25, rim=30.):
    """How far each place lies from where somebody can come, as a map: its corner, its
    step and the metres. He comes as far as he finds a way a man wide from the street."""
    lo, hi = ROOM[0]-rim, ROOM[1]+rim
    n = np.round((hi-lo)/step).astype(int)
    shut = np.asarray(city_ground.drawn([*solids().values(), *more], 1, None, lo, lo+n*step, step)).T > 0
    x, y = (lo[k]+(np.arange(n[k])+.5)*step for k in (0, 1))
    shut |= (x < ROOM[0][0]+.5)[:, None] | (x > ROOM[1][0]-.5)[:, None] | (y < ROOM[0][1]+.5)[None] | (y > ROOM[1][1]-.5)[None]
    free = ndimage.distance_transform_edt(~shut)*step > .36
    name, _ = ndimage.label(free)
    i, j = ((np.array([.4, -16.])-lo)/step).astype(int)
    return lo, step, free, ndimage.distance_transform_edt(name != name[i, j])*step


class Sight:
    """Which faces of walls somebody can look at who goes wherever one can go, from how near,
    and from what height up: most of them stand behind others. ground gives the height of
    the earth."""
    STEP, EYE = .25, 2.5

    def __init__(self, ground):
        lo, hi = np.array([-92., -66.]), np.array([86., 78.])
        n = ((hi-lo)/self.STEP).astype(int)
        x, y = np.meshgrid(*(lo[k]+(np.arange(n[k])+.5)*self.STEP for k in (0, 1)), indexing='ij')
        self.lo, self.ground = lo, ground(x, y)
        self.high = self.ground.copy()
        import strone
        for name, h in HOUSES.items():
            ring, _ = sides(h.a, h.b, h.deep)
            inside = strone.signed(np.array(ring), x, y)
            on = inside > .08
            base = min(float(ground(*q)) for q in ring)
            d = kit.unit(np.array(h.b, float)-h.a)
            into = (x-h.a[0])*-d[1]+(y-h.a[1])*d[0]
            self.high[on] = base+h.eave+.42*np.minimum(into, h.deep-into)[on]
        for k, (a, b, high, thick, *_) in enumerate(WALLS):
            self.stands(x, y, ground, strip(a, b, thick), high)
        for line in RING.values():
            for a, b in zip(line[:-1], line[1:]):
                self.stands(x, y, ground, strip(a, b, THICK), HIGH-.4)
        for ring, high in zip(courts(), (CASTLE['high'], CASTLE['high']-1.9, CASTLE['top'])):
            self.stands(x, y, ground, ring, high)
        nave, chancel, _ = church()
        self.stands(x, y, ground, nave, CHURCH['eaves'])
        self.stands(x, y, ground, chancel, CHURCH['eaves']-.75)
        for a, b in BALKS:
            self.stands(x, y, ground, strip(a, b, .62), BALK-.15)
        # where he may stand: every third place or so
        low, step, _, far = reach()
        i, j = np.where(far[::5, ::5] == 0.)
        self.eyes = low+(np.stack([i, j], 1)*5+.5)*step
        self.level = ground(*self.eyes.T)+self.EYE

    def stands(self, x, y, ground, ring, high, more=.06):
        import strone
        ring = np.array(ring, float)
        on = strone.signed(ring, x, y) > more
        self.high[on] = np.maximum(self.high[on], float(np.mean(ground(*ring.T)))+high)

    def lit(self, x, y, z, to, far=90.):
        """Whether the sun in this direction reaches these places."""
        t = np.arange(.4, far, .24)
        i, j = (np.clip(((v[:, None]+to[k]*t-self.lo[k])/self.STEP).astype(int), 0, self.high.shape[k]-1) for k, v in enumerate((x, y)))
        return (self.high[i, j] < z[:, None]+to[2]*t).all(1)

    def behind(self, p, z):
        """Whether another wall stands so close there that nobody looks in between."""
        i, j = ((p-self.lo)/self.STEP).astype(int)
        return self.high[i, j] > z

    def of(self, p, out, z):
        """From how near one sees a point before a face that looks to out, at a height, or none."""
        d = self.eyes-p
        far = np.hypot(*d.T)
        on = np.where((d@out > .15) & (far < 95.))[0]
        if not len(on):
            return 99.
        on = on[np.argsort(far[on])]
        d, far, top = d[on], far[on], self.level[on]
        t = np.linspace(.01, 1., 150)[None]
        q = p+d[:, None]*t[..., None]
        i, j = (np.clip(((q[..., k]-self.lo[k])/self.STEP).astype(int), 0, self.high.shape[k]-1) for k in (0, 1))
        free = (self.high[i, j] < z+(top[:, None]-z)*t+.12) | (t*far[:, None] < .45)
        seen = free.all(1)
        return float(far[seen][0]) if seen.any() else 99.


#: Trees in the yards and by the well, each (kind, x, y, size, turn).
TREES = [('field-elm', 9.1, 20.0, 1.00, .4), ('field-elm', 10.6, -2.6, .72, 2.6), ('field-elm', 24.9, 23.3, .86, 1.7), ('almond', -7.6, -20.6, 1.10, 2.2), ('almond', -8.2, 10.4, 1.05, .6),
         ('vine', -4.9, 9.2, 1.25, 1.6), ('almond', 12.5, 30.35, .80, .9), ('almond', 9.8, -22.6, 1.0, 3.3), ('almond', -12.6, -8.4, .82, 4.4), ('stone-pine', 27.0, 21.8, .92, 0.), ('almond', -10.7, 24.4, .80, 5.1),
         ('almond', -22.0, 26.4, 1.0, 1.2), ('holm-oak', 24.3, 53.8, .62, 1.9), ('almond', 17.4, 47.3, 1.0, 2.8), ('almond', 32.2, 1.9, 1.05, .2), ('holm-oak', 25.4, -28.4, .85, 4.1), ('vine', -21.6, -13.6, 1.2, .4),
         ('almond', 24.2, 6.1, .9, 3.9), ('holm-oak-old', 15.6, -39.9, .8, .8)]
#: Short ways that are laid with flat stones: how wide, and the line of their middle.
PAVED = {'upper gate': (1.50, [(31.6, 42.5), (36.5, 43.72), (40.2, 44.75)]), 'lower gate': (1.35, [(-24.8, -46.0), (-22.2, -45.2), (-18.4, -43.9)]), 'church door': (1.05, [(23.8, 38.6), (24.3, 36.6), (24.55, 34.7)])}

__all__ = ['Sight', 'HOUSES', 'WALLS', 'RUINS', 'LANES', 'CHURCH', 'CASTLE', 'RING', 'GATES', 'FLOORS', 'BALKS', 'SPOTS', 'ROOM', 'SUNNY']
