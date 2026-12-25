"""The ground plan: from Monk Bar down Goodramgate to the Thursday Market.

Metres east and north of the middle of Monk Bar. The lines of the streets
were measured on the present map (OpenStreetMap contributors, ODbL) and
corrected where a street is known to be later than 1368. docs/history/york.md
says what is evidence and what is not."""
import numpy as np

# directions of the city wall and out of the city at the bar
ALONG = np.array([.830, -.558])
OUT = np.array([.558, .830])

WEST = [(-13.2, -13.4), (-16.6, -24.), (-21.5, -38.)]
WEST_2 = [(-23.5, -45.), (-38., -63.5), (-52., -73.5), (-66., -81.), (-73., -84.5)]
WEST_3 = [(-82.5, -95.), (-82.6, -103.), (-83.5, -117.), (-85.5, -131.), (-88.7, -150.), (-91.5, -165.),
          (-94.6, -182.6)]
LADY_ROW = [(-93.5, -183.), (-94.8, -200.), (-97., -215.), (-98.5, -220.5)]
WEST_4 = [(-99.6, -223.1), (-103., -229.), (-108.5, -239.), (-117.5, -252.5), (-126., -266.5)]
EAST = [(2.2, -17.6), (-2.5, -25.), (-12., -41.5)]
EAST_2 = [(-17., -50.), (-28., -64.), (-37., -72.), (-50., -78.7), (-55.5, -82.)]
EAST_3 = [(-58.3, -83.8), (-68., -90.5), (-71.5, -95.), (-73.5, -105.), (-76.5, -118.5), (-80., -134.),
          (-83.5, -150.), (-86.5, -170.), (-88., -190.), (-88.2, -207.), (-90.5, -216.), (-95.5, -229.5),
          (-103., -243.), (-110.5, -252.5), (-120.5, -265.)]
COLLIERGATE = [(-120.5, -265.), (-112.5, -275.5), (-99., -283.), (-88., -294.), (-78., -308.)]
KINGS_COURT = [(-125.5, -274.5), (-118., -284.), (-113.5, -293.), (-111., -303.), (-110., -316.)]
PETERGATE_N = [(-126., -266.5), (-136., -256.), (-148., -243.), (-160., -230.)]
PETERGATE_S = [(-131.5, -270.5), (-143., -257.5), (-156., -243.5), (-168., -230.)]
GIRDLER_N = [(-131.5, -270.5), (-150., -287.), (-170., -304.)]
GIRDLER_S = [(-125.5, -274.5), (-143., -291.), (-163.5, -310.5)]
PATRICK_N = [(-163.5, -310.5), (-152., -321.), (-140., -332.)]
SWINEGATE_N = [(-170., -304.), (-173., -302.), (-190., -286.), (-206., -271.)]
SWINEGATE_S = [(-172.5, -311.5), (-180.3, -302.8)]
SWINEGATE_S2 = [(-182.6, -300.8), (-195., -288.8), (-212., -272.5)]
CRANES_N = [(-182.6, -300.8), (-198., -312.), (-215.5, -326.)]
CRANES_S = [(-180.3, -302.8), (-196.3, -314.6), (-213.6, -328.6)]
MARKET_NE = [(-215.5, -326.), (-224., -316.)]
MARKET_NE2 = [(-213.6, -328.6), (-202.5, -340.)]
MARKET_SE = [(-198.5, -343.), (-212., -358.5), (-235., -377.5)]
MARKET_SW = [(-241., -371.5), (-261.5, -357.)]
MARKET_NW = [(-259., -351.5), (-230., -315.5)]
SILVER_N = [(-195.5, -339.), (-180., -353.), (-168., -363.5)]
SILVER_S = [(-198.5, -343.), (-184., -356.), (-172., -367.)]
FEASE_E = [(-235., -377.5), (-238.5, -390.), (-243., -408.)]
FEASE_W = [(-241., -371.5), (-244.5, -390.), (-249., -408.)]
DAVY_S = [(-261.5, -357.), (-278., -347.5), (-296., -338.5)]
DAVY_N = [(-259., -351.5), (-275., -342.), (-296., -330.)]
FINKLE_W = [(-230., -315.5), (-226.5, -306.), (-225.5, -300.), (-233., -277.)]
FINKLE_E = [(-224., -316.), (-222.7, -303.), (-221.5, -298.), (-228.5, -276.)]
OGLE_N = [(-21.5, -38.), (-38., -25.5), (-58., -10.5)]
OGLE_S = [(-23.5, -45.), (-42., -31.5), (-62., -16.5)]
ALDWARK_N = [(-12., -41.5), (0., -53.5), (16., -68.)]
ALDWARK_S = [(-17., -50.), (-5., -60.), (11., -75.)]
COLLEGE_N = [(-73., -84.5), (-84., -75.), (-103., -59.), (-124., -43.)]

# Farther out it is the lane of tools/way/way.py.
ROAD = [(9.9, 14.8), (12.8, 19.2), (20., 29.5), (30., 40.), (48., 58.), (66., 76.), (75.2, 86.), (86.5, 98.9)]
ROAD_HALF = [2.9, 3.0, 4.3, 4.6, 4.6, 4.6, 4.4, 3.9]
START = (31., 41.)
# The low ridge that ice left across the vale, behind which the road comes out of
# the last wood: a point on it, its direction, height, and half its width and length
RIDGE = ((113., 131.), (-.74, .67), 3.4, 26., 330.)
# where the city wall runs on either side of the bar
WALL_NW = [(-104., 97.), (-61., 57.), (-17., 14.6), (-3.8, 2.6)]
WALL_SE = [(3.8, -2.6), (17.5, -11.8), (62., -55.), (108., -101.)]

TRINITY = dict(west=(-129.2, -197.8), along=(.67, .742))
SAMPSON = dict(west=(-184., -345.5), along=(.76, .65))
CHRIST = dict(west=(-109.5, -301.5), along=(.77, .64))
MAURICE = dict(west=(8., 51.), along=(.76, .65))
MINSTER = (-229., -53.)
TRINITY_YARD = [(-104.8, -214.5), (-101., -186.), (-102.2, -180.6), (-121.5, -168.5), (-134., -175.),
                (-139., -190.), (-135.5, -207.), (-118.5, -218.), (-106.5, -220.8)]
TRINITY_WAY = [(-97.6, -220.4), (-98.6, -223.6), (-107., -221.2), (-105.5, -217.6)]
SAMPSON_YARD = [(-169., -314.5), (-202.5, -340.), (-195.5, -339.), (-184., -350.), (-160., -330.),
                (-157., -326.)]


# The market has axes of its own: metres along the south east side of the
# field that stays free, and metres from there to the north west.
FIELD = np.array([-222.4, -357.7])
FIELD_U, FIELD_V = np.array([.669, .743]), np.array([-.743, .669])
FIELD_SIZE = (25.4, 28.)
CROSS = (-236., -349.)
# the pillory, under the hole for the neck, and the block that is brought when
# it is needed. src/viewer/living/doom.rs has them too
PILLORY = (12.5, 19.)
BLOCK = (16.5, 14.75)
# The prison lies behind the last houses, where nobody sees it, until its bridge
# stands: a corner of its floor, and the way that its window looks.
KIDCOTE = (-286., -399.), (.55, -.83)
WELL = (-78.9, -93.2)
STALL = (1.36, .66)              # half of the ground that a stall takes

# houses that one can walk into: the row, its leg, and which houses of that leg
# make room for it
INNS = {('Goodramgate east 3', 3): (0, 2)}


# Hedges in the fields outside, each from point to point: metres along the road
# from ROAD[2] on, and metres to the east of it
HEDGES = [[(4., 27.), (34., 25.), (78., 28.)], [(31., 13.), (30., 25.)], [(56., 13.), (57., 26.)],
          [(40., 26.), (44., 62.), (41., 105.)], [(-6., 60.), (43., 63.), (96., 58.)],
          [(33., -26.), (58., -24.), (84., -29.)], [(60., -12.), (59., -25.)],
          [(84., -29.), (88., -64.), (83., -110.)], [(44., -72.), (87., -68.), (128., -74.)],
          [(96., -52.), (94., -7.)], [(95., 7.), (97., 58.)], [(152., -110.), (146., 5.), (155., 120.)],
          [(214., -90.), (206., 10.), (220., 130.)]]


def field(u, v):
    return tuple(FIELD+u*FIELD_U+v*FIELD_V)


# goods, place in the market, and the side from which people buy
STALLS = [
    # a double row between the field and the houses of the south west
    ('bread', -8., 2., 'u'), ('cheese', -8., 5.2, 'u'), ('eggs', -8., 8.4, 'u'), ('fruit', -8., 14.6, 'u'),
    ('roots', -8., 17.8, 'u'), ('bread', -8., 22., 'u'), ('cheese', -8., 25.2, 'u'), ('roots', -8., 28.4, 'u'),
    ('eggs', -11.2, 2., '-u'), ('fruit', -11.2, 5.2, '-u'), ('roots', -11.2, 8.4, '-u'), ('ale', -11.2, 14.6, '-u'),
    ('pots', -11.2, 17.8, '-u'), ('baskets', -11.2, 22., '-u'), ('pots', -11.2, 25.2, '-u'),
    ('meat', -17.2, 5.2, 'u'), ('meat', -17.2, 8.4, 'u'), ('meat', -17.2, 11.6, 'u'), ('eggs', -17.2, 17.8, 'u'),
    ('baskets', -17.2, 21., 'u'), ('candles', -17.2, 24.2, 'u'),
    # before the houses of the south east
    ('cloth', 3., -2.9, 'v'), ('cloth', 6.4, -2.9, 'v'), ('candles', 9.8, -2.9, 'v'), ('fruit', 15., -2.9, 'v'),
    ('bread', 18.4, -2.9, 'v'), ('ale', 21.8, -2.9, 'v'),
    # before those of the north west
    ('pots', 1., 30.1, '-v'), ('cloth', 4.4, 30.3, '-v'), ('roots', 7.8, 30.5, '-v'), ('cheese', 13., 30.8, '-v'),
    ('baskets', 16.4, 31., '-v')]
# carts that stand there: place, direction of their shafts
CARTS = [((-20.6, 9.5), (.12, 1.)), ((-20.9, 19.5), (-.1, -1.)), ((-5.2, -3.1), (1., .1)), ((23.6, 31.2), (-1., -.05))]
PEN = ((-12.4, -2.5), (2., 1.25))


def resample(line, step):
    line = np.asarray(line, float)
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))])
    t = np.linspace(0., s[-1], max(2, int(round(s[-1]/step))+1))
    return np.stack([np.interp(t, s, line[:, i]) for i in (0, 1)], 1)


def across(line):
    """The direction to the left of a line at each of its points."""
    d = np.gradient(np.asarray(line, float), axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    return np.stack([-d[:, 1], d[:, 0]], 1)


def middle(one, other, step=5.):
    """The line half way between two sides of a street."""
    a, b = resample(one, step), resample(other, .5)
    near = b[np.linalg.norm(a[:, None]-b[None], axis=2).argmin(1)]
    mid = .5*(a+near)
    for _ in range(2):
        mid[1:-1] = .25*mid[:-2]+.5*mid[1:-1]+.25*mid[2:]
    return mid


def streets():
    """The middle of every street, where its gutter runs."""
    return [middle(EAST+EAST_2+EAST_3, WEST[1:]+WEST_2+WEST_3+LADY_ROW+WEST_4),
            middle(GIRDLER_N, GIRDLER_S), middle(CRANES_N, CRANES_S), middle(PETERGATE_N, PETERGATE_S),
            middle(COLLIERGATE, KINGS_COURT), middle(SWINEGATE_N, SWINEGATE_S+SWINEGATE_S2),
            middle(SILVER_N, SILVER_S), middle(FEASE_E, FEASE_W), middle(DAVY_N, DAVY_S),
            middle(FINKLE_W, FINKLE_E), middle(OGLE_N, OGLE_S), middle(ALDWARK_N, ALDWARK_S)]


def tracks():
    """Where carts go, each a line between the two wheels."""
    road = resample(ROAD, 3.)
    side = across(road)
    way = [bar(0., y) for y in (17.4, 13., 8., 3., -2., -6., -10.)]
    main = streets()
    return [np.concatenate([(road+side*s*np.linspace(.35, 1.15, len(road))[:, None])[:0:-1], way, main[0][1:]])
            for s in (-1., 1.)]+main[1:]+[
        np.array([field(*q) for q in line]) for line in (
            ((30., 14.3), (24., 13.8), (12., 13.), (0., 12.5), (-6., 11.4), (-14.2, 10.), (-14.3, -1.), (-20., -1.5)),
            ((29., -7.), (24.6, -1.), (22., 8.), (21., 20.), (24., 30.), (28., 33.)),
            ((24., 13.), (16., 3.), (6., -.2), (-4., -5.), (-14., -4.6), (-24., -1.)))]


# where people and beasts go up the banks, in the bar's own axes
PATHS = [[(-5., 21.), (-9.5, 17.5), (-12.5, 9.), (-11., 3.), (-7., 2.2), (-4.7, 2.4)], [(-11., 3.), (-30., 2.2), (-60., 2.3)],
         [(4.7, 2.4), (30., 2.2), (75., 2.2)], [(5., 21.), (10., 14.5), (15., 4.), (14., 2.2)],
         [(-7.6, -13.2), (-10.5, -9.), (-12., -4.), (-10., -1.4), (-5., -1.2)], [(-12., -4.), (-30., -1.6)],
         [(8.6, -14.6), (11.5, -9.), (11., -3.), (5., -1.2)], [(11., -3.), (40., -1.6)]]


def road_sides():
    line = np.array(ROAD)
    d = np.gradient(line, axis=0)
    d /= np.linalg.norm(d, axis=1)[:, None]
    side = np.stack([d[:, 1], -d[:, 0]], 1)*np.array(ROAD_HALF)[:, None]
    return line+side, line-side


def bar(x, y):
    """From the bar's own axes to the map."""
    return tuple(np.array([x, y])@np.array([ALONG, OUT]))


def free():
    """Polygons that a man can walk in, before anything stands there."""
    east, west = road_sides()
    inner = [bar(-1.9, -4.6), bar(1.9, -4.6), bar(1.9, 4.6), bar(-1.9, 4.6)]
    return [
        list(map(tuple, east))+list(map(tuple, west[::-1])),
        inner,
        [bar(-2.35, 4.3), bar(2.35, 4.3), bar(2.35, 16.3), bar(-2.35, 16.3)],
        [bar(-1.72, 16.), bar(1.72, 16.), bar(1.72, 18.4), bar(-1.72, 18.4)],
        [bar(-4.4, -4.5), bar(4.4, -4.5), bar(6.6, -9.), EAST[0], *EAST[1:], *EAST_2, *EAST_3,
         *WEST_4[::-1], *LADY_ROW[::-1], *WEST_3[::-1], *WEST_2[::-1], *WEST[::-1], bar(-6.2, -9.)],
        [OGLE_N[0], OGLE_N[1], OGLE_S[1], OGLE_S[0]],
        [ALDWARK_N[0], ALDWARK_N[1], ALDWARK_S[1], ALDWARK_S[0]],
        [PETERGATE_N[0], PETERGATE_N[2], PETERGATE_S[2], PETERGATE_S[0], GIRDLER_S[0], EAST_3[-1]],
        [EAST_3[-1], COLLIERGATE[1], COLLIERGATE[2], (-101.6, -287.4), (-108., -284.6),
         (-111.2, -291.5), KINGS_COURT[2], KINGS_COURT[1], KINGS_COURT[0]],
        [GIRDLER_N[0], GIRDLER_N[1], GIRDLER_N[2], SWINEGATE_N[2], SWINEGATE_S2[1], SWINEGATE_S2[0],
         CRANES_S[0], SWINEGATE_S[0], (-169., -314.5), (-157., -326.), PATRICK_N[1], GIRDLER_S[2],
         GIRDLER_S[1], GIRDLER_S[0]],
        [*CRANES_N, *CRANES_S[::-1]],
        [MARKET_NE[0], MARKET_NE[1], MARKET_NW[1], MARKET_NW[0], MARKET_SW[1], MARKET_SW[0],
         MARKET_SE[2], MARKET_SE[1], MARKET_SE[0], SILVER_N[0], MARKET_NE2[1], MARKET_NE2[0]],
        [SILVER_N[0], SILVER_N[1], SILVER_S[1], SILVER_S[0]],
        [FEASE_W[0], FEASE_W[1], FEASE_E[1], FEASE_E[0]],
        [DAVY_N[0], DAVY_N[1], DAVY_S[1], DAVY_S[0]],
        [FINKLE_W[0], FINKLE_W[1], FINKLE_W[2], (-228.8, -289.), (-224.7, -288.), FINKLE_E[2],
         FINKLE_E[1], FINKLE_E[0]],
        TRINITY_WAY, TRINITY_YARD]


# name, line, side of the street when walking along it, metres left free at
# either end for the house on the corner, and what the houses are like
ROWS = [
    ('Goodramgate west 1', WEST, 'L', (0., 0.), {}),
    ('Goodramgate west 2', WEST_2, 'L', (0., 0.), {}),
    ('Goodramgate west 3', WEST_3, 'L', (0., 0.), {}),
    ('Goodramgate west 4', WEST_4, 'L', (0., 0.), {}),
    ('Goodramgate east 1', EAST, 'R', (0., 0.), {}),
    ('Goodramgate east 2', EAST_2, 'R', (0., 0.), {}),
    ('Goodramgate east 3', EAST_3, 'R', (0., 0.), {}),
    ('Colliergate', COLLIERGATE, 'R', (6.6, 0.), dict(three=.2)),
    ('Kings Court', KINGS_COURT, 'L', (6.6, 0.), dict(three=.2)),
    ('Petergate north', PETERGATE_N, 'L', (6.6, 0.), dict(three=.45)),
    ('Petergate south', PETERGATE_S, 'R', (0., 0.), dict(three=.45)),
    ('Girdlergate north', GIRDLER_N, 'L', (6.6, 0.), {}),
    ('Girdlergate south', GIRDLER_S, 'R', (0., 0.), {}),
    ('Patrick Pool', PATRICK_N, 'R', (6.6, 0.), dict(three=0.)),
    ('Swinegate north', SWINEGATE_N, 'L', (6.6, 0.), dict(three=0.)),
    ('Swinegate south 1', SWINEGATE_S, 'R', (0., 0.), dict(three=0.)),
    ('Swinegate south 2', SWINEGATE_S2, 'R', (0., 0.), dict(three=0.)),
    ('Cranes north', CRANES_N, 'L', (6.4, 6.4), dict(three=0., jetty=.3, trade=False)),
    ('Cranes south', CRANES_S, 'R', (6.4, 6.4), dict(three=0., jetty=.3, trade=False)),
    ('Market north east 1', MARKET_NE, 'L', (0., 0.), dict(three=.4)),
    ('Market north east 2', MARKET_NE2, 'R', (0., 0.), dict(three=.4)),
    ('Market south east', MARKET_SE, 'R', (0., 0.), dict(three=.35)),
    ('Market south west', MARKET_SW, 'R', (0., 0.), dict(three=.5)),
    ('Market north west', MARKET_NW, 'R', (0., 0.), dict(three=.4)),
    ('Silver Street north', SILVER_N, 'R', (0., 0.), dict(three=0.)),
    ('Silver Street south', SILVER_S, 'L', (6.6, 0.), dict(three=0.)),
    ('Feasegate east', FEASE_E, 'R', (6.6, 0.), {}),
    ('Feasegate west', FEASE_W, 'L', (6.6, 0.), {}),
    ('Davygate south', DAVY_S, 'R', (6.6, 0.), {}),
    ('Davygate north', DAVY_N, 'L', (6.6, 0.), {}),
    ('Finkle Street west', FINKLE_W, 'R', (6.6, 0.), dict(three=0.)),
    ('Finkle Street east', FINKLE_E, 'L', (6.6, 0.), dict(three=0.)),
    ('Ogleforth north', OGLE_N, 'L', (6.6, 0.), dict(three=0., trade=False)),
    ('Ogleforth south', OGLE_S, 'R', (6.6, 0.), dict(three=0., trade=False)),
    ('Aldwark north', ALDWARK_N, 'R', (6.6, 0.), dict(three=0., trade=False)),
    ('Aldwark south', ALDWARK_S, 'L', (6.6, 0.), dict(three=0., trade=False)),
    ('College Street', COLLEGE_N, 'L', (6.6, 0.), dict(three=0., trade=False)),
    ('Monkgate east', [(29.5, 31.5), (55., 57.), (69., 71.)], 'L', (0., 0.), dict(three=0., trade=False)),
    ('Monkgate west', [(38., 54.5), (60., 76.5)], 'R', (0., 0.), dict(three=0., trade=False)),
]

# What a street is called whose rows have another name. Of the lanes without
# one here we know no name that is old enough.
CALLED = {'Market': 'Thursday Market', 'Kings Court': "King's Court", 'Cranes': None, 'College Street': None}


def named():
    """The names of the streets, with the line of the houses on each side."""
    out = []
    for row, line, *_ in ROWS:
        words = [w for w in row.split() if w not in ('north', 'south', 'east', 'west') and not w.isdigit()]
        name = CALLED.get(' '.join(words), ' '.join(words))
        if name:
            out.append(dict(name=name, line=[[float(q) for q in p] for p in line]))
    return out


# what closes the side streets: middle, direction across the street, width
CLOSED = [((-40., -28.5), (-4., -6.), 7.2), ((-2.5, -56.7), (-5., -6.5), 8.2),
          ((-152., -243.2), (-8., -.5), 8.), ((-100.3, -285.2), (-2.6, -4.4), 5.2),
          ((-112.3, -292.2), (2.3, 1.5), 2.8), ((-154.5, -323.5), (-5., -5.), 7.1),
          ((-192.5, -287.4), (-5., -2.8), 5.8), ((-182., -354.5), (-4., -3.), 5.),
          ((-241.5, -390.), (-6., 0.), 6.), ((-276.5, -344.8), (-3., -5.5), 6.3),
          ((-226.7, -288.5), (-4.1, -1.), 4.4)]

# height of the ground in metres above the paving of the bar
LEVELS = [(66, 76, -.9), (30, 40, -.6), (10, 15, -.15), (0, 0, 0.), (-17, -42, .25), (-60, -83, .7),
          (-80, -95, .9), (-83, -130, 1.15), (-90, -180, 1.4), (-98, -222, 1.55), (-125, -268, 1.8),
          (-150, -290, 1.5), (-170, -307, 1.2), (-198, -314, .9), (-230, -345, .55), (-290, -338, .6),
          (-240, -400, .2), (-152, -53, 1.9), (-310, -53, 2.1), (-20, -150, .6), (60, -60, -.2),
          (-100, 20, 1.), (-200, -150, 2.), (100, 100, -1.2), (-300, -450, -.5), (0, -400, -1.5),
          (-400, -300, 0.), (100, -300, -1.5), (-400, 100, 1.5), (-200, 200, 0.), (200, 0, -1.)]
