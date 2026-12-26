"""The camera of a photograph of a winter wood on a spur above a river, and what
was read off that photograph: where trunks stand, how they lean, how thick they
are, where the ground ends and how the far ridge runs.

Metres, x to the right, y into the picture, z up. The eye is over nought. The
photograph is a reference and lies outside Git; only these numbers come from it."""
import numpy as np

WIDE, HIGH = 2000, 1500
FOCAL = 760.                    # pixels: the very wide lens of a telephone, 13 mm
HORIZON = 672.                  # the row in which level ground without an end would end
EYE = 1.65
PITCH = float(np.arctan((.5*HIGH-HORIZON)/FOCAL))
FOV = float(np.degrees(2.*np.arctan(.5*WIDE/FOCAL)))
LEVEL = -29.                    # the river, below the ground under the eye


def rays(x, y):
    """Directions through points of the picture, one metre deep along y."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    a, b = x-.5*WIDE, .5*HIGH-y
    c, s = np.cos(PITCH), np.sin(PITCH)
    deep = FOCAL*c+b*s
    return np.stack([a/deep, np.ones_like(deep), (b*c-FOCAL*s)/deep], -1)


def seen(p):
    """Where points of the scene are in the picture."""
    p = np.asarray(p, float)-[0., 0., EYE]
    c, s = np.cos(PITCH), np.sin(PITCH)
    deep, up = p[..., 1]*c-p[..., 2]*s, p[..., 1]*s+p[..., 2]*c
    return np.stack([.5*WIDE+FOCAL*p[..., 0]/deep, .5*HIGH-FOCAL*up/deep], -1)


def at_depth(x, y, depth):
    return rays(x, y)*np.asarray(depth, float)[..., None]+[0., 0., EYE]


def lie(x, y):
    """The crown of the spur before its edge: it falls a little forwards."""
    f = np.maximum(np.asarray(y, float)-.5, 0.)
    return -.040*f*f/(f+1.2)+.010*np.minimum(np.asarray(y, float)-.5, 0.)*-1.


def ground(x, y):
    """Where the lines of sight meet the crown."""
    r = rays(x, y)
    d = np.full(np.shape(r)[:-1], 5.)
    for _ in range(60):
        d = (lie(r[..., 0]*d, d)-EYE)/r[..., 2]
    p = r*d[..., None]
    p[..., 2] = lie(p[..., 0], p[..., 1])
    return p


SUN = rays(841., 300.)
SUN = SUN/np.linalg.norm(SUN)

# where the ground ends in the picture, from left to right
EDGE = [(0, 985), (120, 975), (250, 965), (400, 945), (530, 925), (650, 912), (790, 893), (900, 882), (1000, 878), (1150, 875),
        (1300, 878), (1400, 903), (1500, 932), (1650, 960), (1800, 1000), (1870, 1030), (2000, 1075)]
# the top of the far ridge, and of the low land beyond it on the right
RIDGE = [(-400, 655), (0, 651), (200, 648), (400, 640), (640, 632), (880, 620), (1100, 613), (1250, 610), (1400, 605), (1600, 600),
         (1660, 606), (1720, 622), (1800, 632), (2000, 638), (2400, 640)]


class Stem:
    """A trunk or a limb: its middle and its width along the picture, from the
    foot upwards, and how high the whole tree is."""

    def __init__(self, name, kind, line, high=0., start=.25, depth=None, limbs=(), seed=1, broken=False, relief=0.):
        self.name, self.kind, self.line = name, kind, np.array(line, float)
        self.high, self.start, self.depth, self.limbs, self.seed = high, start, depth, limbs, seed
        self.broken, self.relief = broken, relief

    def axis(self):
        """Points in the scene and half the thickness at each. It stands in one
        plane across the view, as deep as its foot."""
        x, y, w = self.line.T
        depth = ground(x[0], y[0])[1] if self.depth is None else self.depth
        p = at_depth(x, y, np.full(len(x), depth))
        thin = .5*w*depth/FOCAL/np.sqrt(1.+((x-.5*WIDE)/FOCAL)**2)
        return p, thin


def limb(line):
    return np.array(line, float)


STEMS = [
    Stem('left', 'Chestnut Oak', [(318, 1082, 128), (318, 1000, 128), (322, 800, 127), (319, 500, 124), (313, 250, 122), (311, 0, 121)],
         19., .40, seed=108102, relief=.0125, limbs=[
             limb([(300, 128, 17), (240, 122, 14), (190, 104, 12), (128, 96, 11), (60, 93, 10), (-40, 90, 7)]),
             limb([(330, 90, 14), (385, 62, 12), (430, 22, 11), (470, -30, 8)]),
             limb([(340, 105, 15), (400, 118, 13), (470, 143, 11), (530, 178, 10), (585, 235, 8), (640, 282, 7), (735, 350, 5)]),
             limb([(345, 365, 11), (385, 352, 9), (425, 350, 8), (470, 372, 6), (520, 402, 5)]),
             limb([(345, 480, 10), (385, 465, 9), (405, 425, 8), (430, 385, 7), (452, 320, 6), (470, 270, 4)])]),
    Stem('right', 'Northern Red Oak', [(1546, 1046, 92), (1549, 950, 82), (1558, 750, 80), (1571, 500, 78), (1583, 300, 77), (1600, 130, 74), (1622, 0, 66)],
         17., .44, seed=2984, relief=.0075, limbs=[
             limb([(1540, 128, 24), (1500, 121, 20), (1440, 119, 18), (1395, 121, 16), (1350, 135, 14), (1300, 165, 12), (1262, 195, 10), (1240, 250, 7)]),
             limb([(1555, 400, 20), (1520, 385, 16), (1470, 380, 14), (1430, 393, 12), (1390, 412, 10), (1368, 435, 6)]),
             limb([(1600, 260, 16), (1650, 285, 14), (1700, 318, 13), (1742, 328, 11), (1790, 345, 9), (1850, 380, 6)]),
             limb([(1595, 645, 9), (1650, 630, 8), (1720, 605, 7), (1800, 582, 6), (1880, 550, 5), (1960, 530, 4)])]),
    Stem('behind', 'Northern Red Oak', [(1566, 925, 42), (1563, 700, 41), (1555, 450, 39), (1545, 250, 37), (1538, 100, 36), (1536, 0, 34)],
         15., .42, 4.6, seed=771),
    Stem('middle', 'Black Oak', [(1003, 884, 56), (1005, 800, 46), (1012, 600, 41), (1019, 400, 37), (1026, 200, 33), (1030, 0, 29)],
         17., .46, seed=108757, relief=.005, limbs=[
             limb([(1026, 215, 9), (985, 207, 8), (952, 195, 7), (930, 150, 5), (905, 120, 4)]),
             limb([(1035, 262, 13), (1060, 225, 11), (1085, 195, 9), (1110, 160, 7), (1140, 110, 5)]),
             limb([(1040, 262, 8), (1070, 290, 7), (1110, 302, 5), (1140, 330, 4)])]),
    Stem('twin', 'Black Oak', [(992, 876, 34), (992, 720, 27), (990, 560, 23), (980, 500, 20), (965, 430, 16), (945, 360, 13), (922, 312, 9)],
         11.5, .60, 10.3, seed=5521, relief=.004),
    Stem('stub', 'Black Oak', [(996, 520, 14), (998, 440, 13), (1000, 380, 11), (993, 322, 9)], 2.0, .5, 6.9, seed=91, broken=True),
    Stem('sun', 'White Oak', [(787, 895, 38), (787, 800, 30), (784, 600, 26), (782, 400, 22), (785, 290, 20), (795, 210, 18), (812, 150, 14), (850, 20, 10)],
         25., .50, 14., seed=81535, relief=.009, limbs=[
             limb([(782, 392, 11), (755, 368, 9), (715, 338, 8), (668, 300, 7), (600, 262, 5), (540, 235, 3)]),
             limb([(788, 232, 11), (765, 205, 9), (735, 170, 8), (705, 135, 7), (690, 100, 5), (660, 60, 4)]),
             limb([(800, 210, 10), (838, 200, 9), (880, 203, 8), (930, 208, 6), (985, 206, 4)]),
             limb([(790, 170, 9), (770, 130, 8), (748, 90, 6), (735, 30, 5)])]),
    Stem('fork', 'White Oak', [(854, 888, 27), (852, 780, 23), (850, 700, 19), (846, 600, 17), (843, 540, 14), (825, 470, 10), (800, 400, 7)],
         14.5, .5, 12., seed=4410, relief=.005, limbs=[
             limb([(838, 760, 11), (815, 745, 9), (800, 722, 8), (780, 700, 6)]),
             limb([(846, 590, 9), (825, 570, 8), (805, 560, 7), (785, 520, 5)]),
             limb([(846, 560, 11), (870, 535, 9), (912, 512, 8), (955, 490, 5)]),
             limb([(850, 668, 8), (880, 658, 7), (900, 635, 6), (912, 600, 4)])]),
    Stem('sway', 'American Beech', [(529, 926, 25), (524, 850, 22), (510, 700, 19), (497, 580, 18), (486, 400, 16), (482, 250, 15), (489, 120, 14), (500, 0, 11)],
         11.5, .42, seed=6120, relief=.002, limbs=[
             limb([(492, 140, 11), (515, 105, 10), (555, 80, 9), (610, 95, 7), (660, 112, 5)]),
             limb([(515, 108, 9), (550, 55, 8), (600, 25, 7), (660, 0, 5)])]),
    Stem('snag', 'American Beech', [(650, 916, 21), (644, 800, 18), (632, 620, 16), (627, 500, 15), (612, 440, 12), (594, 396, 6)],
         3.6, .5, seed=17, broken=True, relief=.003),
    Stem('mate', 'American Beech', [(683, 908, 16), (676, 800, 14), (662, 600, 12), (650, 470, 10), (640, 350, 9), (628, 300, 7), (598, 240, 5)],
         8., .45, seed=2213),
    Stem('farthest', 'Chestnut Oak', [(1873, 1032, 46), (1880, 930, 40), (1903, 700, 36), (1935, 450, 34), (1960, 250, 31), (1985, 50, 28)],
         14., .42, seed=66, relief=.006, limbs=[
             limb([(1935, 535, 12), (1965, 520, 10), (2010, 500, 8), (2060, 470, 6)])]),
    Stem('second', 'Chestnut Oak', [(1856, 1010, 46), (1855, 900, 42), (1858, 600, 34), (1870, 350, 29), (1883, 170, 27), (1892, 0, 24)],
         15., .42, 3.75, seed=4711, relief=.005, limbs=[
             limb([(1872, 105, 11), (1845, 92, 10), (1810, 84, 9), (1780, 60, 7), (1740, 10, 5)])]),
    Stem('leaning', 'Northern Red Oak', [(1806, 985, 38), (1806, 850, 33), (1795, 700, 28), (1810, 640, 27), (1808, 575, 26), (1775, 470, 24), (1757, 330, 22),
                                         (1738, 190, 19), (1690, 110, 15), (1655, 30, 12)],
         11., .5, 4.1, seed=909, relief=.004, limbs=[
             limb([(1790, 690, 17), (1755, 640, 14), (1715, 580, 13), (1680, 560, 11), (1650, 560, 8)]),
             limb([(1815, 590, 15), (1822, 520, 13), (1805, 440, 11), (1800, 370, 9), (1770, 340, 6)]),
             limb([(1750, 210, 10), (1742, 140, 9), (1728, 85, 7)])]),
    Stem('low', 'American Beech', [(1599, 948, 25), (1600, 850, 22), (1598, 700, 19), (1590, 560, 14)], 7., .5, 4.9, seed=31),
    Stem('pale', 'American Beech', [(1467, 1000, 17), (1464, 880, 15), (1470, 780, 14), (1478, 640, 13), (1484, 560, 11), (1470, 420, 7)],
         6., .3, seed=57),
    Stem('thin', 'American Beech', [(1394, 902, 16), (1384, 740, 14), (1392, 650, 12), (1402, 520, 11), (1404, 400, 9), (1392, 260, 7), (1375, 220, 4)],
         7., .6, seed=61),
    Stem('bow', 'Red Maple', [(1284, 874, 16), (1276, 770, 14), (1262, 690, 13), (1240, 590, 12), (1220, 500, 9), (1200, 430, 8), (1172, 350, 5)],
         8., .55, 7.4, seed=87),
    Stem('post', 'Red Maple', [(1216, 872, 12), (1213, 700, 10), (1212, 520, 8), (1195, 440, 6)], 7., .5, 7.6, seed=88),
    Stem('stump', 'Chestnut Oak', [(1337, 890, 16), (1342, 830, 14), (1350, 776, 5)], 1.2, .5, seed=12, broken=True),
    Stem('torn', 'Chestnut Oak', [(1068, 874, 17), (1067, 800, 16), (1062, 712, 14)], 1.9, .5, 7.3, seed=14, broken=True),
    Stem('slim', 'Red Maple', [(1091, 872, 12), (1090, 760, 10), (1096, 640, 9), (1108, 560, 6)], 6.5, .4, 7.5, seed=90),
    Stem('hook', 'Red Maple', [(945, 878, 10), (936, 800, 9), (925, 745, 8), (900, 700, 6)], 3.6, .7, 7.2, seed=93),
    Stem('rim', 'Red Maple', [(8, 982, 24), (3, 880, 21), (-10, 760, 18)], 9., .4, seed=95, relief=.003),
    Stem('red', 'Red Maple', [(404, 944, 20), (412, 800, 17), (425, 700, 15), (437, 560, 11), (470, 470, 8)], 8., .4, 5.6, seed=96),
    Stem('red two', 'Red Maple', [(432, 940, 16), (436, 800, 13), (446, 640, 11), (452, 560, 8)], 7., .4, 5.9, seed=97),
    Stem('west', 'Red Maple', [(141, 974, 13), (128, 820, 11), (117, 700, 9), (130, 610, 6)], 6.4, .4, 5.4, seed=98),
    Stem('west two', 'Red Maple', [(204, 966, 11), (201, 780, 9), (196, 650, 7)], 6., .35, 5.8, seed=99),
    Stem('west three', 'Red Maple', [(240, 962, 10), (228, 800, 8), (212, 680, 6)], 5.6, .35, 5.6, seed=101),
]
