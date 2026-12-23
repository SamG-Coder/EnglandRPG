"""The pony of Wharram: his body from bones, muscles and skin, 1.28 m at the withers.

Compared with measurements of living horses:
- lengths of the bones of the limbs and depth of the chest at 1.37 m: Matsuura and
  others 2008, Journal of Equine Science 19, 9 to 18
- girth, chest, rump and cannon of 92 ponies at 1.00 m: Cacic and others 2005,
  Stocarstvo 59, 403 to 416
- length of the body, room under the belly and size of the head: photographs of
  standing Exmoor and Duelmen ponies, looked at in the web and not kept
What lies between those numbers is drawn from general knowledge of a horse's body.
"""
import sys
import time

import numpy as np

from field import Cord, Cup, Field, HalfSpace, Loft, Muscle, Plate, Ridge, Sheet, Slit, Socket, Swell, ball

# The head lies along `ALONG` from the poll to the lips, `DEEP` goes from the face to the jaw.
POLL = np.array([-1.06, 1.475])
SLOPE = np.radians(55)
ALONG = np.array([-np.cos(SLOPE), -np.sin(SLOPE)])
DEEP = np.array([np.sin(SLOPE), -np.cos(SLOPE)])
SIDE = np.stack([[0, *ALONG], [0, *DEEP], [1, 0, 0]])


# Working ponies have big plain heads. The one below is drawn finer and grown about the nape.
HEAD = 1.06
NAPE = np.array([0, -1.00, 1.395])


def grown(p):
    """Where a place on the drawn head comes to lie."""
    return NAPE + (np.asarray(p, float) - NAPE) * HEAD


def head(x, s, d):
    """A place on the head: to his left, down the face, and in from the face."""
    y, z = POLL + ALONG * s + DEEP * d
    return np.array([x, y, z])


def way(x, s, d):
    """A direction on the head."""
    y, z = ALONG * s + DEEP * d
    return np.array([x, y, z])


def upright(rows, cap=0.03):
    """A loft of level sections: z, front, back, outer, inner, squareness, where it is widest."""
    out = []
    for z, front, back, outer, inner, n, widest in rows:
        middle, half = (front + back) / 2, (back - front) / 2
        x, w = (outer + inner) / 2, (outer - inner) / 2
        out.append((middle, z, 0, x, half, half, w, w, half * widest, n, n))
    return Loft(out, cap=cap)


def trunk(f):
    rows = [
        # y, top, bottom, half width, height of the widest place, squareness above and below
        (-0.735, 0.935, 0.835, 0.050, 0.885, 2.0, 2.0),
        (-0.715, 1.00, 0.785, 0.095, 0.885, 2.0, 2.0),
        (-0.68, 1.10, 0.716, 0.128, 0.885, 2.0, 2.0),
        (-0.60, 1.22, 0.664, 0.152, 0.900, 1.9, 2.0),
        (-0.50, 1.262, 0.643, 0.166, 0.910, 1.70, 2.0),
        (-0.40, 1.283, 0.629, 0.184, 0.895, 1.70, 2.0),
        (-0.30, 1.275, 0.611, 0.210, 0.880, 1.75, 2.0),
        (-0.20, 1.254, 0.591, 0.238, 0.868, 1.90, 2.0),
        (-0.10, 1.239, 0.573, 0.261, 0.856, 2.05, 2.0),
        (0.00, 1.232, 0.563, 0.274, 0.850, 2.15, 2.0),
        (0.10, 1.233, 0.571, 0.273, 0.855, 2.15, 2.0),
        (0.18, 1.240, 0.604, 0.258, 0.880, 2.15, 2.0),
        (0.26, 1.250, 0.670, 0.233, 0.935, 2.1, 2.0),
        (0.34, 1.252, 0.768, 0.206, 1.015, 2.1, 2.0),
        (0.42, 1.240, 0.870, 0.185, 1.050, 2.05, 2.0),
        (0.50, 1.212, 0.930, 0.155, 1.050, 2.0, 2.0),
        (0.58, 1.162, 0.970, 0.105, 1.050, 2.0, 2.0),
        (0.63, 1.110, 1.000, 0.055, 1.050, 2.0, 2.0),
    ]
    f.add(Loft([(y, (a + b) / 2, 90, 0, (a - b) / 2, (a - b) / 2, w, w, m - (a + b) / 2, nf, nb)
                for y, a, b, w, m, nf, nb in rows], cap=0.03), 0)


def between(crest, throat):
    c, t = np.array(crest), np.array(throat)
    m, d = (c + t) / 2, c - t
    return m, np.degrees(np.arctan2(d[1], -d[0])), np.linalg.norm(d) / 2


def neck(f):
    rows = [
        ((-0.36, 1.215), (-0.64, 0.74), 0.125, 1.7, 2.2),
        ((-0.52, 1.272), (-0.742, 0.860), 0.146, 1.65, 2.2),
        ((-0.64, 1.338), (-0.808, 0.920), 0.130, 1.6, 2.2),
        ((-0.76, 1.394), (-0.875, 0.988), 0.110, 1.6, 2.2),
        ((-0.87, 1.438), (-0.942, 1.043), 0.095, 1.65, 2.2),
        ((-0.97, 1.465), (-1.00, 1.087), 0.080, 1.8, 2.2),
        ((-1.05, 1.470), (-1.06, 1.13), 0.060, 2.0, 2.2),
    ]
    stations = []
    for crest, throat, wide, nf, nb in rows:
        (y, z), turn, half = between(crest, throat)
        stations.append((y, z, turn, 0, half, half, wide, wide, -0.03, nf, nb))
    f.add(Loft(stations, cap=0.03), 0.06)


def side(s, d):
    """A place on the head in the side view."""
    return head(0, s, d)[1:]


def sections(rows, cap):
    """A loft across the face: s, front, back, half width, where it is widest, squareness of front and back."""
    turn = np.degrees(np.arctan2(-DEEP[1], DEEP[0]))
    stations = []
    for s, a, b, w, m, nf, nb in rows:
        _, y, z = head(0, s, (a + b) / 2)
        stations.append((y, z, turn, 0, (b - a) / 2, (b - a) / 2, w, w, (a + b) / 2 - m, nf, nb))
    return Loft(stations, cap=cap)


def skull(f):
    rows = [
        # s, front, back, half width, widest at, squareness of the face and of the jaw
        (-0.03, 0.045, 0.12, 0.034, 0.080, 2.0, 2.2),
        (0.00, 0.012, 0.15, 0.048, 0.080, 2.0, 2.2),
        (0.05, 0.000, 0.185, 0.062, 0.080, 2.3, 2.2),
        (0.10, -0.004, 0.225, 0.077, 0.078, 2.8, 2.2),
        (0.15, -0.005, 0.255, 0.086, 0.076, 3.0, 2.2),
        (0.20, -0.002, 0.255, 0.082, 0.080, 2.9, 2.2),
        (0.25, 0.001, 0.240, 0.070, 0.090, 2.6, 2.2),
        (0.30, 0.003, 0.216, 0.0600, 0.092, 2.4, 2.2),
        (0.35, 0.005, 0.187, 0.0520, 0.086, 2.3, 2.2),
        (0.40, 0.007, 0.160, 0.0460, 0.072, 2.3, 2.2),
        (0.44, 0.009, 0.142, 0.0430, 0.066, 2.1, 2.3),
        (0.47, 0.012, 0.125, 0.0400, 0.066, 1.9, 2.3),
        (0.49, 0.022, 0.110, 0.0320, 0.066, 1.9, 2.2),
    ]
    h = f.part((0, -1.47, 0.86), (0.18, -0.82, 1.66))
    places = h.axes
    h.axes = [(a - float(n)) / HEAD + float(n) for a, n in zip(places, NAPE)]
    h.add(sections(rows, 0.02), 0)
    # The upper lip is square and hangs a little over the lower one, which ends in a small chin.
    h.add(sections([
        (0.400, 0.007, 0.100, 0.0440, 0.060, 2.3, 2.3), (0.440, 0.009, 0.111, 0.0430, 0.066, 2.0, 2.5), (0.480, 0.014, 0.115, 0.0425, 0.074, 1.8, 2.8),
        (0.510, 0.024, 0.116, 0.0415, 0.080, 2.0, 3.0), (0.535, 0.038, 0.115, 0.0385, 0.084, 2.5, 3.0), (0.552, 0.052, 0.112, 0.0335, 0.084, 2.7, 2.8),
        (0.562, 0.065, 0.106, 0.0260, 0.086, 2.5, 2.4),
    ], 0.010), 0.002)  # fmt: skip
    h.add(sections([
        (0.380, 0.100, 0.166, 0.0330, 0.130, 2.2, 2.2), (0.430, 0.104, 0.150, 0.0330, 0.126, 2.2, 2.2), (0.460, 0.106, 0.1455, 0.0335, 0.126, 2.3, 2.3),
        (0.490, 0.107, 0.1480, 0.0330, 0.128, 2.4, 2.4), (0.515, 0.108, 0.1485, 0.0300, 0.130, 2.4, 2.4), (0.533, 0.110, 0.1430, 0.0255, 0.129, 2.4, 2.4),
        (0.546, 0.113, 0.1320, 0.0190, 0.124, 2.2, 2.2),
    ], 0.009), 0.006)  # fmt: skip
    # The flat round cheek over the grinding muscle, and the edge of the jaw to the chin.
    h.add(ball(head(0.050, 0.152, 0.166), (0.108, 0.098, 0.031), SIDE, full=2.8), 0.024)
    h.add(Cord([head(0.052, 0.17, 0.244), head(0.049, 0.24, 0.236), head(0.041, 0.32, 0.205),
                head(0.032, 0.40, 0.164), head(0.022, 0.46, 0.146)], [0.0145, 0.0135, 0.0120, 0.0105, 0.010]), 0.024)
    # The arch from the eye to the joint of the jaw, and the brow above the eye.
    h.add(Cord([head(0.074, 0.205, 0.106), head(0.078, 0.155, 0.108), head(0.067, 0.095, 0.104)],
               [0.011, 0.011, 0.012]), 0.022)
    h.add(Cord([head(0.050, 0.112, 0.030), head(0.071, 0.148, 0.040), head(0.0785, 0.182, 0.043), head(0.066, 0.222, 0.048)],
               [0.011, 0.0125, 0.0120, 0.008]), 0.030)
    # The muscle between the ridge and the jaw fills the hollow of the cheek.
    h.add(Muscle(head(0.040, 0.235, 0.172), head(0.024, 0.445, 0.112), 0.038, 0.019, way(1, 0, 0), 2.3), 0.028)
    socket(h)
    h.soften(0.0030)
    bones(h)
    muzzle(h)
    eye(h)
    ear(h)
    # Between the two halves of the jaw the skin sinks in.
    h.cut(Cord([head(0, 0.18, 0.300), head(0, 0.28, 0.262), head(0, 0.38, 0.196), head(0, 0.43, 0.164)],
               [0.026, 0.024, 0.016, 0.006]), 0.026)
    h.axes = places
    h.value *= HEAD
    f.add_part(h, 0.016)
    # A furrow parts the round edge of the jaw from the neck, up to the root of the ear.
    line = [grown(head(0, s, d))[1:] for s, d in ((0.020, 0.100), (0.050, 0.146), (0.082, 0.200), (0.122, 0.248), (0.172, 0.276), (0.225, 0.284))]
    f.press(Ridge(line, [-0.0005, -0.0055, -0.0085, -0.0095, -0.0080, -0.0010], [0.013, 0.017, 0.019, 0.019, 0.017, 0.014], inner=0.020))


def bones(h):
    """What lies close below the skin of the face: ridges, hollows, the edges of muscles, veins."""
    one = lambda *rows, **more: h.press(Ridge([side(*r[:2]) for r in rows], [r[2] for r in rows], [r[3] for r in rows], **more))
    # The crest below the eye ends all at once.
    one((0.222, 0.112, 0.0025, 0.011), (0.250, 0.113, 0.0062, 0.0085), (0.290, 0.108, 0.0072, 0.0075), (0.322, 0.101, 0.0058, 0.0075),
        (0.340, 0.097, 0.0005, 0.008), full=1.5, inner=0.03)
    h.press(Swell(side(0.285, 0.062), (0.075, 0.021), -0.0050, np.degrees(np.arctan2(-0.82, 0.57)), inner=0.026))
    # The nose is a flat ridge of bone with two edges.
    one((0.225, 0.012, 0.0020, 0.012), (0.300, 0.013, 0.0034, 0.009), (0.380, 0.014, 0.0030, 0.008), (0.440, 0.018, 0.0015, 0.008), inner=0.020)
    one((0.330, 0.050, -0.0010, 0.014), (0.390, 0.040, -0.0030, 0.012), (0.440, 0.034, -0.0030, 0.010), inner=0.020)
    # The front edge of the grinding muscle, and the notch where the vessels go over the jaw.
    one((0.232, 0.118, 0, 0.012), (0.246, 0.140, 0.0030, 0.012), (0.256, 0.170, 0.0055, 0.011), (0.256, 0.200, 0.0050, 0.011), (0.248, 0.236, 0, 0.012),
        side=1, reach=0.045, inner=0.026)
    one((0.268, 0.150, -0.0010, 0.009), (0.274, 0.190, -0.0030, 0.010), (0.272, 0.222, -0.0045, 0.009), inner=0.026)
    # Its round rear edge stands clear of the neck.
    one((0.045, 0.104, 0, 0.012), (0.062, 0.145, 0.0035, 0.013), (0.090, 0.194, 0.0055, 0.013), (0.128, 0.230, 0.0045, 0.013), (0.180, 0.248, 0, 0.013),
        side=1, reach=0.050, inner=0.026)
    # The pit above the eye, and the hollow in front of the joint of the jaw.
    h.press(Swell(side(0.120, 0.066), (0.027, 0.020), -0.0070, -55, inner=0.04))
    # The muscles of the forehead meet between the ears.
    h.press(Swell(head(0.034, 0.075, 0.006), (0.055, 0.030, 0.022), 0.0040, SIDE))
    h.press(Swell(head(0, 0.060, 0.000), (0.050, 0.030, 0.010), -0.0030, SIDE))
    # Vein and artery come over the jaw, climb along the muscle and branch below the crest.
    vein = [(0.272, 0.214, 0.0005, 0.0046), (0.267, 0.170, 0.0008, 0.0044), (0.275, 0.137, 0.0011, 0.0042), (0.300, 0.123, 0.0011, 0.0040)]
    one(*vein, inner=0.026)
    one(vein[-1], (0.330, 0.113, 0.0008, 0.0040), (0.350, 0.086, 0.0011, 0.0038), (0.366, 0.058, 0.0002, 0.0040), inner=0.026)
    one(vein[-1], (0.340, 0.125, 0.0006, 0.0040), (0.385, 0.113, 0.0008, 0.0038), (0.425, 0.092, 0.0001, 0.0038), inner=0.024)
    one((0.350, 0.086, 0.0007, 0.0036), (0.392, 0.068, 0.0008, 0.0036), (0.430, 0.058, 0.0001, 0.0036), inner=0.024)


EYE = head(0.0735, 0.193, 0.072)
EYE_RADIUS = 0.0212
GAZE = way(0.94, 0.10, -0.25)
GAZE = GAZE / np.linalg.norm(GAZE)
# The slit falls towards the front, where its corner is drawn out to the nose. It goes in behind
# the front of the eyeball, so that the lids lie on the ball without a gap.
LIDS = Slit(EYE, EYE_RADIUS - 0.004, GAZE, (0, -0.970, -0.242), 53, 68, [
    # share of the way from the rear corner to the front one, upper and lower edge in degrees
    (0.00, -6, -6), (0.06, 13, -13), (0.14, 24, -20), (0.26, 32, -27), (0.42, 36, -30), (0.56, 35, -29),
    (0.70, 28, -25), (0.82, 14, -21), (0.92, -3, -17), (1.00, -14, -14.5),
])  # fmt: skip


# The furrow from the front corner towards the nose, in the side view, and how high above the
# middle the fold of the upper lid runs, in degrees by the way along the slit.
TEAR = LIDS.at(64, -13, 0.0245)[1:] - np.array([(0, 0), (0.006, 0.0030), (0.012, 0.0085), (0.017, 0.0150)])
FOLD = [(-62, 10), (-46, 32), (-12, 54), (22, 55), (45, 42), (64, 12)]


def folds(h, rows, **more):
    """Ridges over the eyeball: the two angles as seen from its middle, how far from it, how high, how wide."""
    h.press(Ridge([LIDS.at(a, u, r) for a, u, r, _, _ in rows], [r[3] for r in rows], [r[4] for r in rows], **more))


def socket(h):
    """The lids as one skin over the ball, and the bony brow above them."""
    at = LIDS.at
    turn = np.stack([LIDS.a, LIDS.u, LIDS.g])
    # The front corner lies deeper than the ball, and the cheek below it as well.
    h.press(Swell(at(64, -16, 0.026), (0.015, 0.012, 0.014), -0.0055, turn))
    h.press(Swell(at(10, -66, 0.028), (0.022, 0.011, 0.013), -0.0030, turn))
    h.add(ball(EYE, (0.0249, 0.0250, 0.0243), turn), 0.010)
    folds(h, [(-64, 40, 0.031, 0.0005, 0.010), (-36, 76, 0.034, 0.0035, 0.012), (0, 92, 0.037, 0.0045, 0.013), (40, 82, 0.035, 0.0035, 0.012),
              (68, 52, 0.031, 0.0005, 0.010)])
    # The skin of the upper lid lies close on the ball, up to a fold below the brow. The lower lid is a thin edge.
    for _ in range(3):
        h.press(Plate(h, LIDS, [(0, 0.0243, 1), (8, 0.0246, 1), (16, 0.0252, 1), (22, 0.0261, 0.9), (28, 0.0280, 0.35), (34, 0.030, 0)], [(-60, -38), (66, 50)]))
        h.press(Plate(h, LIDS, [(0, 0.0236, 1), (7, 0.0239, 1), (14, 0.0247, 0.9), (20, 0.0258, 0.5), (27, 0.028, 0)], [(-60, -38), (66, 50)], lid=1))


def eye(h):
    """The slit between the lids, and the folds of their skin."""
    folds(h, [(*at, 0.0262, deep, 0.0022) for at, deep in zip(FOLD, (-0.0002, -0.0009, -0.0014, -0.0014, -0.0010, -0.0002))], full=1.5)
    folds(h, [(-48, 62, 0.0290, -0.0001, 0.0026), (-14, 80, 0.0310, -0.0008, 0.0030), (24, 78, 0.0310, -0.0008, 0.0030), (56, 56, 0.0290, -0.0001, 0.0026)])
    # Below the lower lid lie two soft bags.
    folds(h, [(-58, -34, 0.0268, -0.0001, 0.0036), (-26, -57, 0.0264, -0.0008, 0.0038), (14, -60, 0.0264, -0.0011, 0.0038), (48, -50, 0.0264, -0.0009, 0.0034),
              (68, -36, 0.0264, -0.0002, 0.0030)])
    folds(h, [(-40, -66, 0.029, -0.0001, 0.0034), (-8, -84, 0.031, -0.0008, 0.0038), (34, -80, 0.031, -0.0009, 0.0038), (62, -60, 0.029, -0.0002, 0.0034)])
    h.cut(LIDS, 0.0013)
    # From the front corner a furrow goes on towards the nose, with a fold on either side.
    h.press(Ridge(TEAR, [-0.0034, -0.0034, -0.0024, -0.0004], [0.0021, 0.0020, 0.0021, 0.0024], full=1.6, inner=0.03))
    for off, deep in ((0.0052, -0.0010), (-0.0056, -0.0008)):
        beside = TEAR[:3] + off * np.array([-0.55, 0.835]) * np.array([[0.6], [1.0], [0.8]])
        h.press(Ridge(beside, [deep, deep, 0.2 * deep], [0.0014, 0.0014, 0.0018], full=1.6, inner=0.03))


def muzzle(h):
    one = lambda *rows, **more: h.press(Ridge([head(*r[:3]) for r in rows], [r[3] for r in rows], [r[4] for r in rows], **more))
    # The nostrils stand out to the sides. The skin between them is flat, with a furrow to the lip.
    h.add(ball(head(0.0300, 0.500, 0.0700), (0.040, 0.029, 0.0215), SIDE, full=2.3), 0.020)
    nostril(h)
    one((0, 0.478, 0.012, -0.0003, 0.008), (0, 0.505, 0.021, -0.0016, 0.008), (0, 0.540, 0.042, -0.0024, 0.006), (0, 0.560, 0.066, -0.0020, 0.005), full=1.8)
    one((0.012, 0.505, 0.018, -0.0002, 0.006), (0.021, 0.527, 0.038, -0.0020, 0.0055), (0.031, 0.540, 0.060, -0.0022, 0.0055), (0.040, 0.536, 0.084, -0.0008, 0.006))
    # The line of the mouth, ending in a soft corner.
    line = [side(*p) for p in ((0.452, 0.1090), (0.480, 0.1125), (0.512, 0.1135), (0.540, 0.1125), (0.580, 0.1085))]
    h.cut(Sheet(line, 0.0010, 0.07), 0.0028)
    one((0.046, 0.438, 0.0900, 0.0004, 0.006), (0.046, 0.441, 0.1080, 0.0018, 0.0060), (0.041, 0.444, 0.1240, 0.0010, 0.006))


def nostril(h):
    """A comma on the slanting side of the nose: its front wing is a round fold, behind it stands a thin rim."""
    h.add(Cord([head(*r) for r in ((0.0195, 0.4560, 0.0270), (0.0240, 0.4760, 0.0305), (0.0285, 0.4960, 0.0365), (0.0290, 0.5120, 0.0440), (0.0270, 0.5250, 0.0540))],
               [0.0040, 0.0075, 0.0095, 0.0092, 0.0060]), 0.014)
    h.cut(Cord([head(0.0345, 0.4770, 0.0430), head(0.0405, 0.4910, 0.0520), head(0.0425, 0.5070, 0.0590), head(0.0380, 0.5240, 0.0610)],
               [0.0026, 0.0060, 0.0070, 0.0042]), 0.0135)
    # The hole goes up into the nose.
    h.cut(Cord([head(0.0385, 0.5020, 0.0590), head(0.0345, 0.4860, 0.0560), head(0.0285, 0.4640, 0.0560), head(0.0210, 0.4250, 0.0600)],
               [0.0072, 0.0085, 0.0085, 0.006]), 0.005)
    rim = [(0.0330, 0.4690, 0.0410), (0.0440, 0.4770, 0.0550), (0.0505, 0.4920, 0.0680), (0.0510, 0.5080, 0.0740), (0.0455, 0.5235, 0.0735), (0.0360, 0.5330, 0.0665)]
    h.add(Cord([head(*r) for r in rim], [0.0014, 0.0026, 0.0032, 0.0032, 0.0028, 0.0014]), 0.008)


EAR = head(0.050, 0.028, 0.046)
EAR_WAY = np.array([0.24, -0.16, 0.95]) / np.linalg.norm([0.24, -0.16, 0.95])
EAR_OPEN = np.array([0.62, -0.78, 0.0])
EAR_LONG = 0.118


def ear(h):
    root, tip = EAR - EAR_WAY * 0.022, EAR + EAR_WAY * EAR_LONG
    open_way = EAR_OPEN - EAR_WAY * (EAR_OPEN @ EAR_WAY)
    open_way /= np.linalg.norm(open_way)
    # The way across the opening that leads to the middle of the head.
    inward = 1 if np.cross(open_way, EAR_WAY)[0] < 0 else -1
    one = h.part(np.minimum(root, tip) - 0.05, np.maximum(root, tip) + 0.05)
    one.add(Cup(root, tip, open_way, [
        # share of the way, moved aside, half the width, depth, where it opens
        (0.00, 0.000, 0.0190, 0.0190, 1.60), (0.14, 0.000, 0.0215, 0.0215, 1.20), (0.26, -0.001 * inward, 0.0236, 0.0235, 0.60), (0.40, -0.003 * inward, 0.0250, 0.0235, 0.32),
        (0.55, -0.003 * inward, 0.0242, 0.0210, 0.18), (0.70, -0.001 * inward, 0.0205, 0.0165, 0.12), (0.83, 0.0035 * inward, 0.0142, 0.0110, 0.12),
        (0.93, 0.0085 * inward, 0.0072, 0.0062, 0.15), (1.00, 0.0125 * inward, 0.0020, 0.0026, 0.25),
    ], 0.0026), 0)  # fmt: skip
    h.add_part(one, 0.010)
    # The muscles that turn it swell round its root.
    h.add(ball(EAR - EAR_WAY * 0.020 + [0, 0.004, 0], (0.024, 0.032, 0.028)), 0.034)


def shoulder(f):
    f.add(upright([
        (1.22, -0.490, -0.350, 0.075, 0.00, 2.2, 0.0),
        (1.13, -0.545, -0.300, 0.140, 0.00, 2.2, 0.0),
        (1.04, -0.592, -0.275, 0.176, 0.00, 2.3, 0.0),
        (0.96, -0.632, -0.272, 0.198, 0.01, 2.4, 0.0),
        (0.88, -0.664, -0.285, 0.211, 0.02, 2.5, -0.1),
        (0.81, -0.652, -0.308, 0.211, 0.04, 2.5, -0.1),
        (0.75, -0.616, -0.338, 0.202, 0.06, 2.4, -0.1),
        (0.69, -0.570, -0.366, 0.189, 0.08, 2.3, 0.0),
        (0.63, -0.520, -0.400, 0.169, 0.10, 2.3, 0.0),
    ]), 0.040)
    # Two flat muscles of the breast with a furrow between them.
    f.add(Muscle((0.052, -0.712, 0.930), (0.104, -0.622, 0.735), 0.052, 0.034, (0.45, -1, 0), 2.3), 0.050)


def fore(f):
    leg = f.part((0.0, -0.68, -0.01), (0.28, -0.28, 0.86))
    rows = [
        # z, front, back, x, outer, inner, squareness
        (0.79, -0.532, -0.376, 0.140, 0.038, 0.038, 2.2, 2.2),
        (0.69, -0.553, -0.368, 0.138, 0.056, 0.055, 2.2, 2.2),
        (0.62, -0.534, -0.376, 0.132, 0.053, 0.051, 2.2, 2.2),
        (0.55, -0.516, -0.389, 0.126, 0.047, 0.045, 2.2, 2.2),
        (0.48, -0.501, -0.402, 0.119, 0.0405, 0.039, 2.2, 2.2),
        (0.425, -0.492, -0.409, 0.114, 0.0368, 0.0362, 2.5, 2.3),
        (0.390, -0.4925, -0.405, 0.112, 0.0395, 0.0395, 2.9, 2.3),
        (0.355, -0.4925, -0.403, 0.111, 0.0412, 0.0412, 3.1, 2.3),
        (0.325, -0.486, -0.405, 0.110, 0.0385, 0.0385, 2.8, 2.3),
        (0.302, -0.477, -0.408, 0.109, 0.0290, 0.0290, 2.4, 2.3),
        (0.287, -0.467, -0.414, 0.108, 0.0170, 0.0170, 2.3, 2.2),
        (0.274, -0.458, -0.424, 0.107, 0.0070, 0.0070, 2.2, 2.2),
    ]
    leg.add(Loft([(-0.44, z, 0, x, -0.44 - a, b + 0.44, o, i, 0.0, nf, nb)
                  for z, a, b, x, o, i, nf, nb in rows], cap=0.015), 0)
    leg.add(Muscle((0.168, -0.555, 0.760), (0.122, -0.488, 0.430), 0.032, 0.026, (0.75, -0.65, 0), 2.6), 0.03)
    leg.add(Muscle((0.176, -0.420, 0.740), (0.132, -0.415, 0.430), 0.028, 0.020, (0.9, 0.45, 0), 2.6), 0.03)
    # The small bone that stands out behind the knee.
    leg.add(ball((0.117, -0.4035, 0.389), (0.0135, 0.0135, 0.026)), 0.032)
    cannon(leg, 0.107, -0.4505, -0.4115, (0.335, 0.295, 0.250, 0.205, 0.165))
    fetlock(leg, 0.107, -0.445, 0.150, 60, *FORE)
    f.add_part(leg, 0.035)


def cannon(f, x, bone, tendon, levels, big=1.0):
    """The bone in front, the cord of the tendons behind, and the skin sunk in between them."""
    size = (1.50, 1.24, 1.05, 1.0, 1.12)
    f.add(Loft([(bone, z, 0, x, 0.0180 * big * (1 + (k - 1) * 0.6), 0.0190, 0.0212 * big * k, 0.0212 * big * k, 0.002, 2.2, 2.1)
                for z, k in zip(levels, size)], cap=0.01), 0.016)
    f.add(Loft([(tendon, z, 0, x, 0.0125, 0.0118 * (1 + (k - 1) * 0.4), 0.0142 * k, 0.0142 * k, 0, 2.2, 2.2)
                for z, k in zip(levels, size)], cap=0.01), 0.010)
    middle = bone * 0.36 + tendon * 0.64
    f.add(Loft([(middle, z, 0, x, 0.012, 0.012, 0.0098 * k, 0.0098 * k, 0, 2.2, 2.2) for z, k in zip(levels, size)], cap=0.01), 0.008)


def fetlock(f, x, y, z, slope, toe, heel, wide, horn):
    """The joint, the sesamoids behind it and the pastern widening to the coronet."""
    f.add(ball((x, y - 0.001, z), (0.0325, 0.0335, 0.036), full=2.3), 0.022)
    f.add(ball((x, y + 0.027, z - 0.003), (0.0245, 0.0185, 0.027)), 0.018)
    a = np.array([-np.cos(np.radians(slope)), -np.sin(np.radians(slope))])
    front, rear = crown(toe, heel, horn)
    middle, d = (front + rear) / 2, front - rear
    half, turn = np.linalg.norm(d) / 2, np.degrees(np.arctan2(d[1], -d[0]))
    top = np.array([y, z])
    rows = [(*top, 90 - slope, x, 0.029, 0.031, 0.029, 0.029, 0, 2.2, 2.2),
            (*(top + a * 0.043), 90 - slope, x, 0.0262, 0.0275, 0.0290, 0.0290, 0, 2.2, 2.2),
            (*(middle - a * 0.020), turn + 4, x, half * 0.85, half * 0.93, wide * 0.77, wide * 0.77, 0, 2.2, 2.4),
            (*(middle - a * 0.004), turn, x, half + 0.0010, half + 0.0030, wide * 0.900, wide * 0.900, 0, 2.05, 2.6),
            (*(middle + a * 0.016), turn, x, half * 0.85, half * 0.85, wide * 0.74, wide * 0.74, 0, 2.1, 2.5)]
    f.add(Loft(rows, cap=0.01), 0.02)


def crown(toe, heel, slope):
    """Front and rear end of the coronet in the side view."""
    return np.array([toe + 0.076 / np.tan(np.radians(slope)), 0.076]), np.array([heel + 0.020, 0.036])


SHOE = 0.007
# Toe, heel, half width and slope of the front of a fore and a hind hoof.
FORE = (-0.597, -0.480, 0.058, 52)
HIND = (0.482, 0.595, 0.054, 54)


def hoof(f, x, toe, heel, wide, slope):
    """The horn: a leaning cone on its shoe, cut slanting at the coronet, hollow below."""
    lean = 1 / np.tan(np.radians(slope))
    rows = []
    for z, w in ((SHOE, 0.99), (0.02, 0.97), (0.05, 0.91), (0.08, 0.83), (0.11, 0.74)):
        front, rear = toe + z * lean, heel + z * 0.62
        half = (rear - front) / 2
        rows.append(((front + rear) / 2, z, 0, x, half, half, wide * w, wide * w, -0.008, 2.05, 2.6))
    h = f.part((x - 0.08, toe - 0.03, -0.012), (x + 0.08, heel + 0.10, 0.13))
    h.add(Loft(rows, cap=0.003), 0)
    front, rear = crown(toe, heel, slope)
    along = rear - front
    n = np.array([0, -along[1], along[0]]) / np.linalg.norm(along)
    low, high = [float(a[0]) for a in h.axes], [float(a[-1]) for a in h.axes]
    h.cut(HalfSpace(-n, float(-n[1:] @ front), low, high), 0.006)
    # Bits have broken out of the edge above the iron.
    for turn, size in ((-62, 0.0050), (-18, 0.0042), (33, 0.0058), (71, 0.0044), (118, 0.0052)):
        c, s = np.sin(np.radians(turn)), np.cos(np.radians(turn))
        h.cut(ball((x + c * wide * 1.02, (toe + heel) / 2 - s * (heel - toe) * 0.51, SHOE), (0.0040, size * 1.7, size * 0.8),
                   np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])), 0.002)
    # The sole is hollow. The frog lies in it like a wedge, with a cleft on either side.
    middle = (toe + heel) / 2
    h.cut(ball((x, middle, -0.004), (wide * 0.74, 0.044, 0.021), full=2.6), 0.004)
    h.add(Muscle((x, heel + 0.012, 0.012), (x, middle - 0.018, 0.014), 0.017, 0.010, (0, 0, 1), 2.4, lean=-0.55), 0.004)
    # The soft bulbs of the heel sit behind the horn.
    for side in (-0.017, 0.017):
        f.add(ball((x + side, heel + 0.008, 0.032), (0.018, 0.017, 0.019)), 0.014)
    f.add_part(h, 0.003)


def quarter(f):
    f.add(upright([
        (1.175, 0.210, 0.550, 0.150, 0.00, 2.3, 0.0),
        (1.09, 0.232, 0.632, 0.208, 0.00, 2.4, 0.1),
        (1.00, 0.245, 0.655, 0.230, 0.00, 2.5, 0.0),
        (0.92, 0.252, 0.657, 0.236, 0.01, 2.5, 0.0),
        (0.84, 0.260, 0.645, 0.233, 0.00, 2.5, 0.0),
        (0.77, 0.275, 0.622, 0.221, 0.015, 2.4, 0.0),
        (0.70, 0.305, 0.598, 0.202, 0.045, 2.3, 0.0),
        (0.64, 0.365, 0.581, 0.182, 0.072, 2.2, 0.0),
        (0.585, 0.440, 0.574, 0.158, 0.092, 2.1, 0.0),
        (0.540, 0.505, 0.578, 0.138, 0.104, 2.0, 0.0),
    ]), 0.045)
    f.add(ball((0.140, 0.262, 1.112), (0.046, 0.075, 0.048)), 0.08)
    # The fold of skin from the stifle to the belly.
    f.add(Muscle((0.182, 0.335, 0.850), (0.158, 0.105, 0.680), 0.046, 0.022, (1, 0, -0.35), 2.2), 0.09)


def hind(f):
    leg = f.part((0.0, 0.26, -0.01), (0.26, 0.78, 0.82))
    rows = [
        # y, z, turn, x, front, back, outer, inner, squareness
        (0.405, 0.760, -30, 0.150, 0.080, 0.130, 0.058, 0.058, 2.2, 2.2),
        (0.448, 0.685, -38, 0.145, 0.072, 0.112, 0.055, 0.055, 2.2, 2.2),
        (0.497, 0.622, -40, 0.137, 0.060, 0.086, 0.049, 0.048, 2.2, 2.2),
        (0.545, 0.565, -38, 0.128, 0.047, 0.060, 0.039, 0.039, 2.2, 2.2),
        (0.583, 0.515, -30, 0.121, 0.043, 0.050, 0.0345, 0.0345, 2.4, 2.2),
        (0.608, 0.460, -15, 0.114, 0.046, 0.048, 0.0370, 0.0360, 2.8, 2.4),
        (0.617, 0.410, -4, 0.112, 0.046, 0.046, 0.0355, 0.0345, 2.8, 2.4),
        (0.620, 0.365, 0, 0.111, 0.0430, 0.0380, 0.0310, 0.0310, 2.5, 2.4),
        (0.622, 0.342, 0, 0.109, 0.0385, 0.0295, 0.0215, 0.0215, 2.3, 2.2),
        (0.622, 0.322, 0, 0.108, 0.0290, 0.0190, 0.0085, 0.0085, 2.2, 2.2),
    ]
    leg.add(Loft([(y, z, turn, x, a, b, o, i, 0, nf, nb) for y, z, turn, x, a, b, o, i, nf, nb in rows], cap=0.015), 0)
    leg.add(Muscle((0.170, 0.390, 0.735), (0.130, 0.535, 0.545), 0.036, 0.026, (0.8, -0.45, -0.35), 2.4), 0.040)
    # The calf fills the hollow below the buttock, and the great tendon grows out of it down to the point of the hock.
    leg.add(Muscle((0.130, 0.522, 0.870), (0.121, 0.596, 0.560), 0.043, 0.050, (1, 0, 0), 2.0), 0.055)
    leg.add(Cord([(0.128, 0.553, 0.715), (0.125, 0.582, 0.655), (0.121, 0.612, 0.600), (0.116, 0.647, 0.553), (0.115, 0.6655, 0.518), (0.115, 0.664, 0.490), (0.114, 0.655, 0.445)],
                 [0.004, 0.0080, 0.0095, 0.0100, 0.0150, 0.0145, 0.0110]), 0.016)
    # The skin between the tendon and the shin sinks in from both sides, but holds.
    leg.add(Muscle((0.122, 0.590, 0.650), (0.115, 0.640, 0.495), 0.028, 0.0095, (1, 0, 0), 2.6), 0.008)
    for side in (0.163, 0.078):
        leg.cut(Cord([(side + (side - 0.118) * 0.62, 0.590, 0.655), (side + (0.118 - side) * 0.32, 0.612, 0.580), (side + (0.115 - side) * 0.46, 0.628, 0.540), (side + (0.115 - side) * 0.36, 0.632, 0.515)],
                     [0.004, 0.0100, 0.0105, 0.004]), 0.020)
    # The knobs of the joint.
    leg.add(ball((0.131, 0.592, 0.468), (0.017, 0.025, 0.030)), 0.022)
    leg.add(ball((0.096, 0.588, 0.462), (0.017, 0.027, 0.032)), 0.022)
    cannon(leg, 0.108, 0.600, 0.6445, (0.375, 0.330, 0.280, 0.220, 0.168), 1.03)
    fetlock(leg, 0.107, 0.622, 0.152, 63, *HIND)
    f.add_part(leg, 0.04)


def surface(f):
    """What shows through the skin of the body: edges of muscles, furrows, bones, ribs and veins."""

    def line(*rows, **more):
        f.press(Ridge([r[:-2] for r in rows], [r[-2] for r in rows], [r[-1] for r in rows], **more))

    # Neck: the furrow of the great vein, the muscle from the head to the arm above it, the crest.
    line((-0.985, 1.150, -0.002, 0.016), (-0.895, 1.080, -0.0085, 0.017), (-0.800, 1.005, -0.0095, 0.018), (-0.728, 0.930, -0.003, 0.018), inner=0.03)
    line((-0.945, 1.315, -0.001, 0.018), (-0.860, 1.240, -0.0045, 0.018), (-0.760, 1.145, -0.0050, 0.020), (-0.665, 1.050, -0.001, 0.022), inner=0.04)
    line((-0.930, 1.405, -0.001, 0.020), (-0.800, 1.350, -0.0035, 0.024), (-0.660, 1.285, -0.0040, 0.026), (-0.540, 1.225, -0.001, 0.026), inner=0.03)
    f.press(Swell((-0.945, 1.350), (0.040, 0.026), 0.0070, 40, inner=0.04))
    f.press(Swell((-0.640, 1.140), (0.045, 0.075), -0.0085, 0, inner=0.05))
    # Withers: a ridge of bone with a hollow on either side.
    line((0, -0.50, 1.268, 0.0005, 0.026), (0, -0.42, 1.284, 0.0050, 0.026), (0, -0.33, 1.282, 0.0050, 0.026), (0, -0.20, 1.254, 0.0005, 0.026))
    f.press(Swell((0.090, -0.320, 1.200), (0.045, 0.100, 0.045), -0.0055))
    # Shoulder: the edges and the spine of the blade.
    line((-0.500, 1.215, 0.0005, 0.026), (-0.570, 1.095, 0.0048, 0.026), (-0.632, 0.985, 0.0060, 0.024), (-0.668, 0.880, 0.0015, 0.022),
         side=1, reach=0.070, inner=0.05)
    line((-0.420, 1.175, 0.0003, 0.022), (-0.500, 1.065, 0.0038, 0.021), (-0.576, 0.950, 0.0020, 0.024), inner=0.06)
    # The three headed muscle behind it, down to the elbow.
    line((-0.310, 1.120, 0, 0.034), (-0.292, 0.990, 0.0050, 0.034), (-0.312, 0.865, 0.0085, 0.031), (-0.362, 0.755, 0.0045, 0.024),
         side=-1, reach=0.090, inner=0.08)
    f.press(Swell((-0.425, 0.905), (0.090, 0.070), 0.0070, 65, inner=0.10))
    line((-0.385, 1.075, -0.0002, 0.018), (-0.432, 0.975, -0.0030, 0.019), (-0.470, 0.885, -0.0026, 0.021), (-0.482, 0.800, -0.0003, 0.020), inner=0.10)
    line((-0.625, 0.850, -0.001, 0.018), (-0.555, 0.812, -0.0045, 0.020), (-0.470, 0.768, -0.0050, 0.020), (-0.420, 0.722, -0.0005, 0.018), inner=0.12)
    f.press(Swell((0.165, -0.650, 0.862), (0.045, 0.040, 0.046), 0.0120))
    f.press(Swell((-0.378, 0.748), (0.026, 0.034), 0.0075, 0, inner=0.10))
    f.press(Swell((-0.290, 0.745), (0.050, 0.055), -0.0090, 0, inner=0.08))
    # Breast: the furrow in the middle, and the one towards the arm.
    line((0, -0.775, 0.955, -0.003, 0.018), (0, -0.735, 0.870, -0.0150, 0.018), (0, -0.705, 0.790, -0.0170, 0.018), (0, -0.655, 0.705, -0.008, 0.020))
    f.press(Swell((0.062, -0.722, 0.825), (0.036, 0.040, 0.075), 0.0060))
    line((0.120, -0.690, 0.915, -0.001, 0.016), (0.128, -0.670, 0.830, -0.0070, 0.016), (0.118, -0.625, 0.750, -0.0060, 0.016), (0.100, -0.590, 0.690, -0.001, 0.016))
    # Forearm: the belly of the muscle that lifts the foot, and the grooves beside it.
    line((-0.530, 0.735, 0.001, 0.022), (-0.517, 0.640, 0.0045, 0.020), (-0.490, 0.510, 0.0015, 0.016), inner=0.10)
    line((-0.475, 0.715, -0.001, 0.009), (-0.463, 0.610, -0.0045, 0.009), (-0.452, 0.480, -0.0025, 0.008), (-0.452, 0.425, 0, 0.008), inner=0.115)
    line((-0.424, 0.690, -0.001, 0.008), (-0.424, 0.590, -0.0035, 0.008), (-0.427, 0.460, -0.0015, 0.008), inner=0.115)
    # Knee: two rows of small bones under the skin.
    line((-0.500, 0.374, -0.0010, 0.007), (-0.465, 0.374, -0.0008, 0.007), (-0.435, 0.372, 0, 0.007))
    line((-0.500, 0.340, -0.0007, 0.007), (-0.465, 0.341, -0.0006, 0.007), (-0.435, 0.341, 0, 0.007))
    line((-0.432, 0.415, -0.001, 0.008), (-0.428, 0.380, -0.0035, 0.008), (-0.427, 0.335, -0.0030, 0.007), (-0.4270, 0.285, -0.0030, 0.006), (-0.4275, 0.215, -0.0030, 0.006),
         (-0.429, 0.180, -0.0005, 0.006))
    # Ribs, the vein along the belly, the hollow of the flank and the edge below it.
    for k in range(7):
        y = -0.165 + 0.047 * k
        high = 0.0007 + 0.0004 * np.sin(1.7 * k + 0.6)
        line((y - 0.030, 1.080 - 0.004 * k, 0, 0.013), (y - 0.004, 0.980, high, 0.012), (y + 0.018, 0.860, high, 0.012), (y + 0.020, 0.760, 0, 0.013), inner=0.10)
    line((-0.330, 0.728, 0.0002, 0.0070), (-0.250, 0.698, 0.0012, 0.0070), (-0.170, 0.697, 0.0014, 0.0068), (-0.090, 0.684, 0.0012, 0.0066), (0.020, 0.692, 0, 0.0066), inner=0.10)
    f.press(Swell((0.150, 1.065), (0.075, 0.042), -0.0100, 65, inner=0.10))
    line((0.200, 1.030, 0, 0.022), (0.160, 0.890, 0.0030, 0.024), (0.095, 0.760, 0, 0.026), inner=0.12)
    f.press(Swell((0.150, 0.236, 1.122), (0.040, 0.034, 0.030), 0.0085))
    # Quarters: the front edge of the thigh, the grooves behind it, the point of the buttock.
    line((0.225, 1.105, 0, 0.022), (0.232, 1.000, 0.0060, 0.022), (0.262, 0.880, 0.0070, 0.022), (0.300, 0.790, 0.0020, 0.022), side=1, reach=0.080, inner=0.10)
    line((0.540, 1.135, -0.001, 0.016), (0.583, 1.010, -0.0085, 0.016), (0.590, 0.880, -0.0095, 0.016), (0.563, 0.760, -0.0060, 0.016), (0.530, 0.665, -0.001, 0.016), inner=0.09)
    line((0.440, 1.040, -0.0005, 0.016), (0.472, 0.910, -0.0040, 0.016), (0.450, 0.780, -0.0035, 0.016), (0.430, 0.690, -0.0005, 0.016), inner=0.12)
    f.press(Swell((0.090, 0.645, 1.040), (0.034, 0.030, 0.036), 0.0080))
    f.press(Swell((0.360, 0.900), (0.070, 0.095), 0.0045, 0, inner=0.12))
    f.press(Swell((0.330, 0.785), (0.030, 0.036), 0.0070, 0, inner=0.11))
    line((0.330, 0.770, 0.002, 0.013), (0.352, 0.712, 0.0050, 0.012), (0.392, 0.640, 0.0010, 0.012), inner=0.10)
    line((0, 0.330, 1.256, -0.002, 0.018), (0, 0.430, 1.240, -0.0050, 0.018), (0, 0.530, 1.198, -0.0040, 0.018), (0, 0.590, 1.150, -0.001, 0.016))
    # Gaskin: the long muscle in front and the groove behind it.
    line((0.440, 0.720, -0.001, 0.010), (0.500, 0.640, -0.0045, 0.010), (0.555, 0.565, -0.0025, 0.009), (0.578, 0.525, 0, 0.008), inner=0.125)
    line((0.612, 0.440, -0.001, 0.008), (0.622, 0.400, -0.0030, 0.008), (0.6245, 0.330, -0.0032, 0.0065), (0.6245, 0.230, -0.0032, 0.0062), (0.623, 0.185, -0.0005, 0.0062))


def tail(f):
    f.add(Cord([(0, 0.550, 1.150), (0, 0.622, 1.108), (0, 0.655, 1.030), (0, 0.668, 0.930), (0, 0.670, 0.835)],
               [0.030, 0.028, 0.023, 0.017, 0.009]), 0.025)


def lines(low, high, coarse, dense):
    """Grid lines, as close as `dense` says inside its ranges and slowly wider away from them."""
    at, out = low, []
    while at < high + coarse:
        out.append(at)
        at += min([coarse] + [h + 0.12 * max(a - at, at - b, 0) for a, b, h in dense])
    return np.array(out, np.float32)


def body(step=0.006, fine=None):
    """The left half of him. The head and the hooves get the fine grid, the legs one between."""
    fine = fine or step
    leg = min(step, 2 * fine)
    eye = grown(EYE)
    lid = [(c - 0.031, c + 0.031, 0.55 * fine) for c in eye]
    x = lines(0.0, 0.33, step, [(0, 0.15, fine), lid[0]])
    y = lines(-1.42, 0.76, step, [(-1.42, -0.96, fine), (-0.62, -0.38, leg), (0.47, 0.71, leg), lid[1]])
    z = lines(-0.012, 1.62, step, [(-0.02, 0.10, fine), (0.10, 0.56, leg), (0.94, 1.60, fine), lid[2]])
    f = Field(x, y, z)
    for part in (trunk, neck, shoulder, quarter):
        part(f)
    f.soften(0.010)
    for part in (tail, fore, hind):
        part(f)
    f.soften(0.0042)
    surface(f)
    f.soften(0.0025)
    skull(f)
    hoof(f, 0.107, *FORE)
    hoof(f, 0.107, *HIND)
    f.eyes = [(grown(EYE), EYE_RADIUS * HEAD)]
    return f


if __name__ == "__main__":
    import look

    start = time.time()
    step, *fine = [float(v) for v in sys.argv[2].split(",")]
    f = body(step, fine[0] if fine else None)
    print("field", list(f.value.shape), round(time.time() - start, 1), "s")
    look.views(f, sys.argv[3].split(","), sys.argv[1])
    print("all", round(time.time() - start, 1), "s")
