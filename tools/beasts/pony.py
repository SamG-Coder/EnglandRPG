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

from field import Field, HalfSpace, Loft, Muscle, Cord, Sheet, Slit, Socket, ball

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
        (-0.745, 0.945, 0.815, 0.050, 0.875, 2.0, 2.0),
        (-0.72, 1.00, 0.775, 0.095, 0.880, 2.0, 2.0),
        (-0.68, 1.10, 0.734, 0.128, 0.885, 2.0, 2.0),
        (-0.60, 1.22, 0.692, 0.152, 0.900, 1.9, 2.0),
        (-0.50, 1.272, 0.656, 0.166, 0.910, 1.7, 2.0),
        (-0.40, 1.280, 0.633, 0.184, 0.895, 1.7, 2.0),
        (-0.30, 1.266, 0.612, 0.210, 0.880, 1.8, 2.0),
        (-0.20, 1.240, 0.591, 0.238, 0.868, 2.0, 2.0),
        (-0.10, 1.222, 0.573, 0.261, 0.856, 2.1, 2.0),
        (0.00, 1.217, 0.563, 0.274, 0.850, 2.2, 2.0),
        (0.10, 1.224, 0.571, 0.273, 0.855, 2.2, 2.0),
        (0.18, 1.238, 0.604, 0.258, 0.880, 2.2, 2.0),
        (0.26, 1.260, 0.670, 0.233, 0.935, 2.2, 2.0),
        (0.34, 1.268, 0.768, 0.206, 1.015, 2.2, 2.0),
        (0.42, 1.258, 0.870, 0.185, 1.060, 2.1, 2.0),
        (0.50, 1.228, 0.930, 0.155, 1.060, 2.0, 2.0),
        (0.58, 1.172, 0.970, 0.105, 1.060, 2.0, 2.0),
        (0.63, 1.115, 1.000, 0.055, 1.050, 2.0, 2.0),
    ]
    f.add(Loft([(y, (a + b) / 2, 90, 0, (a - b) / 2, (a - b) / 2, w, w, m - (a + b) / 2, nf, nb)
                for y, a, b, w, m, nf, nb in rows], cap=0.03), 0)


def between(crest, throat):
    c, t = np.array(crest), np.array(throat)
    m, d = (c + t) / 2, c - t
    return m, np.degrees(np.arctan2(d[1], -d[0])), np.linalg.norm(d) / 2


def neck(f):
    rows = [
        ((-0.36, 1.235), (-0.64, 0.74), 0.125, 1.7, 2.2),
        ((-0.52, 1.290), (-0.748, 0.860), 0.148, 1.65, 2.2),
        ((-0.64, 1.338), (-0.808, 0.920), 0.130, 1.6, 2.2),
        ((-0.76, 1.394), (-0.875, 0.988), 0.110, 1.6, 2.2),
        ((-0.87, 1.438), (-0.942, 1.043), 0.100, 1.65, 2.2),
        ((-0.97, 1.465), (-1.00, 1.087), 0.088, 1.8, 2.2),
        ((-1.05, 1.470), (-1.06, 1.13), 0.066, 2.0, 2.2),
    ]
    stations = []
    for crest, throat, wide, nf, nb in rows:
        (y, z), turn, half = between(crest, throat)
        stations.append((y, z, turn, 0, half, half, wide, wide, -0.03, nf, nb))
    f.add(Loft(stations, cap=0.03), 0.06)
    # The great vein runs in a furrow above the windpipe.
    f.cut(Cord([(0.082, -0.994, 1.163), (0.101, -0.885, 1.085), (0.119, -0.780, 1.008), (0.134, -0.735, 0.950)],
               [0.002, 0.008, 0.009, 0.003]), 0.035)


def skull(f):
    turn = np.degrees(np.arctan2(-DEEP[1], DEEP[0]))
    rows = [
        # s, front, back, half width, widest at, squareness of the face and of the jaw
        (-0.03, 0.045, 0.12, 0.036, 0.080, 2.0, 2.2),
        (0.00, 0.012, 0.15, 0.050, 0.080, 2.0, 2.2),
        (0.05, 0.000, 0.185, 0.066, 0.080, 2.3, 2.2),
        (0.10, -0.004, 0.225, 0.082, 0.080, 2.8, 2.1),
        (0.15, -0.005, 0.255, 0.091, 0.078, 2.9, 2.0),
        (0.20, -0.002, 0.255, 0.088, 0.080, 2.8, 2.0),
        (0.25, 0.001, 0.240, 0.077, 0.088, 2.5, 2.1),
        (0.30, 0.003, 0.216, 0.0655, 0.090, 2.3, 2.1),
        (0.35, 0.005, 0.187, 0.056, 0.086, 2.2, 2.1),
        (0.40, 0.006, 0.160, 0.049, 0.075, 2.2, 2.1),
        (0.45, 0.008, 0.140, 0.046, 0.065, 2.2, 2.3),
        (0.49, 0.013, 0.132, 0.046, 0.062, 2.2, 2.4),
        (0.525, 0.028, 0.124, 0.043, 0.068, 2.2, 2.4),
        (0.553, 0.055, 0.108, 0.030, 0.080, 2.2, 2.2),
    ]
    stations = []
    for s, a, b, w, m, nf, nb in rows:
        _, y, z = head(0, s, (a + b) / 2)
        stations.append((y, z, turn, 0, (b - a) / 2, (b - a) / 2, w, w, (a + b) / 2 - m, nf, nb))
    h = f.part((0, -1.47, 0.86), (0.18, -0.82, 1.66))
    places = h.axes
    h.axes = [(a - float(n)) / HEAD + float(n) for a, n in zip(places, NAPE)]
    h.add(Loft(stations, cap=0.02), 0)
    # The flat round cheek over the grinding muscle, and the edge of the jaw to the chin.
    h.add(ball(head(0.050, 0.148, 0.166), (0.112, 0.098, 0.031), SIDE, full=2.5), 0.03)
    h.add(Cord([head(0.051, 0.17, 0.246), head(0.048, 0.24, 0.239), head(0.041, 0.32, 0.209),
                head(0.032, 0.40, 0.167), head(0.021, 0.48, 0.141)], [0.015, 0.0145, 0.0130, 0.0115, 0.012]), 0.03)
    # Below the eye the bone makes a straight ridge that ends all at once.
    h.add(Cord([head(0.071, 0.215, 0.112), head(0.0570, 0.28, 0.106), head(0.0480, 0.335, 0.097)],
               [0.0122, 0.0102, 0.0062]), 0.021)
    # The arch from the eye to the joint of the jaw, and the brow above the eye.
    h.add(Cord([head(0.074, 0.205, 0.106), head(0.078, 0.155, 0.108), head(0.066, 0.095, 0.100)],
               [0.013, 0.013, 0.014]), 0.025)
    h.add(Cord([head(0.052, 0.108, 0.034), head(0.074, 0.150, 0.044), head(0.0815, 0.186, 0.046), head(0.068, 0.224, 0.050)],
               [0.012, 0.0125, 0.0115, 0.009]), 0.032)
    h.cut(ball(head(0.0965, 0.124, 0.074), (0.030, 0.023, 0.011), SIDE), 0.024)
    # The muscle between the ridge and the jaw fills the hollow of the cheek.
    h.add(Muscle(head(0.044, 0.225, 0.178), head(0.026, 0.445, 0.112), 0.040, 0.020, way(1, 0, 0), 2.3), 0.03)
    # The edge of the grinding muscle, where the vessels of the face go over the jaw.
    h.cut(Cord([head(0.0780, 0.264, 0.140), head(0.0745, 0.264, 0.172), head(0.0660, 0.259, 0.207)], [0.0002, 0.0008, 0.0004]), 0.022)
    h.soften(0.004)
    eye(h)
    muzzle(h)
    ear(h)
    # Between the two halves of the jaw the skin sinks in.
    h.cut(Cord([head(0, 0.18, 0.300), head(0, 0.28, 0.262), head(0, 0.38, 0.196), head(0, 0.44, 0.160)],
               [0.026, 0.024, 0.016, 0.008]), 0.03)
    h.axes = places
    h.value *= HEAD
    f.add_part(h, 0.035)


EYE = head(0.0735, 0.193, 0.072)
EYE_RADIUS = 0.0212
GAZE = way(0.93, 0.16, -0.26)
GAZE = GAZE / np.linalg.norm(GAZE)
# The slit falls towards the front by about eighteen degrees. It goes in behind the front
# of the eyeball, so that the lids lie on the ball without a gap.
LIDS = Slit(EYE, EYE_RADIUS - 0.004, GAZE, (0, -0.951, -0.309), 56, 63, 34, 26)


def eye(h):
    """Both lids as one skin over the ball, with the slit cut between them."""
    turn = np.stack([LIDS.a, LIDS.u, LIDS.g])
    # Around the ball the bone stands back, so that the lids lie on the ball alone.
    h.cut(Socket(EYE, 0.0243, GAZE, 70), 0.018)
    h.add(ball(EYE, (0.0251, 0.0250, 0.0246), turn), 0.012)
    at = lambda across, high, r: EYE + r * (np.cos(np.radians(high)) * (np.cos(np.radians(across)) * LIDS.g
                                            + np.sin(np.radians(across)) * LIDS.a) + np.sin(np.radians(high)) * LIDS.u)
    # A fold above the upper lid and a fainter one below the lower.
    h.cut(Cord([at(-66, 14, 0.0262), at(-46, 40, 0.0258), at(-10, 55, 0.0256), at(28, 53, 0.0256), at(58, 34, 0.0262)],
               [0.0002, 0.0010, 0.0014, 0.0012, 0.0002]), 0.006)
    h.cut(Cord([at(-56, -22, 0.0262), at(-20, -46, 0.0258), at(24, -46, 0.0258), at(58, -30, 0.0262)],
               [0.0001, 0.0004, 0.0004, 0.0001]), 0.007)
    h.cut(LIDS, 0.0022)


def muzzle(h):
    h.add(ball(head(0.028, 0.498, 0.050), (0.040, 0.032, 0.026), SIDE, full=2.2), 0.018)
    h.add(ball(head(0, 0.530, 0.086), (0.027, 0.027, 0.036), SIDE, full=2.3), 0.015)
    h.add(ball(head(0, 0.500, 0.137), (0.028, 0.016, 0.029), SIDE), 0.016)
    # The nostril: a comma with a thick wing outside and a thin one towards the nose.
    wing = [head(0.0360, 0.462, 0.0470), head(0.0500, 0.478, 0.0590), head(0.0560, 0.501, 0.0665),
            head(0.0480, 0.525, 0.0660), head(0.0340, 0.536, 0.0560)]
    h.add(Cord(wing, [0.005, 0.0070, 0.0080, 0.0080, 0.006]), 0.008)
    nose = [head(0.0360, 0.462, 0.0470), head(0.0290, 0.478, 0.0310), head(0.0240, 0.503, 0.0300),
            head(0.0260, 0.526, 0.0430), head(0.0340, 0.536, 0.0560)]
    h.add(Cord(nose, [0.005, 0.0055, 0.0055, 0.0055, 0.006]), 0.008)
    slit = [head(0.0440, 0.472, 0.0460), head(0.0460, 0.488, 0.0455), head(0.0450, 0.507, 0.0480), head(0.0410, 0.523, 0.0530)]
    h.cut(Cord(slit, [0.005, 0.0100, 0.0125, 0.0090]), 0.005)
    h.cut(Cord([head(0.0400, 0.500, 0.0490), head(0.030, 0.470, 0.0560), head(0.022, 0.425, 0.0620)], [0.0125, 0.0105, 0.007]), 0.005)
    # The line of the mouth, ending in a soft corner.
    line = [head(0, *p)[1:] for p in ((0.450, 0.1125), (0.480, 0.1155), (0.515, 0.1135), (0.540, 0.1100), (0.580, 0.1030))]
    h.cut(Sheet(line, 0.0012, 0.07), 0.0055)
    h.cut(ball(head(0.0405, 0.450, 0.1125), (0.006, 0.0030, 0.0055), SIDE), 0.007)


EAR = head(0.050, 0.028, 0.046)
EAR_WAY = np.array([0.24, -0.16, 0.95]) / np.linalg.norm([0.24, -0.16, 0.95])
EAR_OPEN = np.array([0.62, -0.78, 0.0])


def ear(h):
    tip = EAR + EAR_WAY * 0.128
    root = EAR - EAR_WAY * 0.022
    open_way = EAR_OPEN - EAR_WAY * (EAR_OPEN @ EAR_WAY)
    open_way /= np.linalg.norm(open_way)
    one = h.part(np.minimum(root, tip) - 0.05, np.maximum(root, tip) + 0.05)
    one.add(Muscle(root, tip, 0.0285, 0.0235, open_way, full=2.1, bend=-0.004, sway=-0.006, lean=-0.18), 0)
    one.cut(Muscle(root + EAR_WAY * 0.034 + open_way * 0.0125, tip - EAR_WAY * 0.004 + open_way * 0.009,
                   0.0235, 0.0195, open_way, full=2.1, sway=-0.006, lean=-0.18), 0.004)
    h.add_part(one, 0.012)
    h.add(ball(EAR - EAR_WAY * 0.012, (0.028, 0.030, 0.026)), 0.02)


def shoulder(f):
    f.add(upright([
        (1.22, -0.490, -0.350, 0.075, 0.00, 2.2, 0.0),
        (1.13, -0.545, -0.300, 0.142, 0.00, 2.2, 0.0),
        (1.04, -0.592, -0.275, 0.180, 0.00, 2.3, 0.0),
        (0.96, -0.632, -0.272, 0.203, 0.01, 2.4, 0.0),
        (0.88, -0.666, -0.285, 0.216, 0.02, 2.5, -0.1),
        (0.81, -0.657, -0.308, 0.216, 0.04, 2.5, -0.1),
        (0.75, -0.624, -0.338, 0.206, 0.06, 2.4, -0.1),
        (0.69, -0.576, -0.366, 0.192, 0.08, 2.3, 0.0),
        (0.63, -0.520, -0.400, 0.170, 0.10, 2.3, 0.0),
    ]), 0.040)
    # Two swellings of the breast with a furrow between them.
    f.add(Muscle((0.055, -0.727, 0.935), (0.110, -0.645, 0.748), 0.055, 0.047, (0.45, -1, 0), 2.3), 0.045)
    f.cut(Cord([(0, -0.806, 0.95), (0, -0.764, 0.87), (0, -0.740, 0.80), (0, -0.704, 0.745), (0, -0.640, 0.700)],
               [0.004, 0.010, 0.012, 0.010, 0.005]), 0.030)
    # A groove in front of the shoulder blade, and one behind the muscles that end at the elbow.
    f.cut(Cord([(0.128, -0.560, 1.190), (0.172, -0.632, 1.050), (0.202, -0.690, 0.930)], [0.002, 0.0062, 0.002]), 0.055)
    f.cut(Cord([(0.226, -0.258, 1.020), (0.246, -0.274, 0.900), (0.238, -0.312, 0.790), (0.206, -0.348, 0.705)],
               [0.002, 0.007, 0.012, 0.007]), 0.04)
    # The ridge along the blade.
    f.add(Muscle((0.128, -0.462, 1.150), (0.196, -0.600, 0.950), 0.020, 0.015, (1, 0, 0.3), 2.2), 0.07)
    f.add(ball((0.153, -0.620, 0.862), (0.036, 0.044, 0.075)), 0.07)
    f.cut(Cord([(0.215, -0.500, 0.960), (0.232, -0.470, 0.860), (0.226, -0.440, 0.780)], [0.005, 0.014, 0.008]), 0.035)


def fore(f):
    leg = f.part((0.0, -0.68, -0.01), (0.28, -0.28, 0.86))
    rows = [
        # z, front, back, x, outer, inner, squareness
        (0.79, -0.532, -0.376, 0.140, 0.038, 0.038, 2.2, 2.2),
        (0.69, -0.553, -0.368, 0.138, 0.056, 0.055, 2.2, 2.2),
        (0.62, -0.534, -0.376, 0.132, 0.053, 0.051, 2.2, 2.2),
        (0.55, -0.516, -0.389, 0.126, 0.047, 0.045, 2.2, 2.2),
        (0.48, -0.502, -0.400, 0.119, 0.0405, 0.039, 2.2, 2.2),
        (0.42, -0.492, -0.406, 0.114, 0.0360, 0.0355, 2.35, 2.3),
        (0.385, -0.492, -0.402, 0.112, 0.0375, 0.0375, 2.6, 2.3),
        (0.355, -0.492, -0.401, 0.111, 0.0390, 0.0390, 2.8, 2.3),
        (0.325, -0.486, -0.403, 0.110, 0.0365, 0.0365, 2.6, 2.3),
        (0.302, -0.477, -0.406, 0.109, 0.0285, 0.0285, 2.4, 2.3),
        (0.287, -0.467, -0.414, 0.108, 0.0170, 0.0170, 2.3, 2.2),
        (0.274, -0.458, -0.424, 0.107, 0.0070, 0.0070, 2.2, 2.2),
    ]
    leg.add(Loft([(-0.44, z, 0, x, -0.44 - a, b + 0.44, o, i, 0.0, nf, nb)
                  for z, a, b, x, o, i, nf, nb in rows], cap=0.015), 0)
    leg.add(Muscle((0.168, -0.555, 0.760), (0.122, -0.488, 0.430), 0.032, 0.026, (0.75, -0.65, 0), 2.6), 0.03)
    leg.add(Muscle((0.176, -0.420, 0.740), (0.132, -0.415, 0.430), 0.028, 0.020, (0.9, 0.45, 0), 2.6), 0.03)
    # The small bone that stands out behind the knee.
    leg.add(ball((0.116, -0.404, 0.386), (0.014, 0.014, 0.030)), 0.03)
    cannon(leg, 0.107, -0.4505, -0.4115, (0.335, 0.295, 0.250, 0.205, 0.165))
    fetlock(leg, 0.107, -0.445, 0.150, 60, -0.597, -0.480, 0.058, 52)
    f.add_part(leg, 0.035)


def cannon(f, x, bone, tendon, levels, big=1.0):
    """The bone with its ligament in front, the cord of the tendons behind, a furrow between them."""
    size = (1.50, 1.24, 1.05, 1.0, 1.12)
    f.add(Loft([(bone, z, 0, x, 0.0178 * big * (1 + (k - 1) * 0.6), 0.0235, 0.0208 * big * k, 0.0208 * big * k, 0.003, 2.2, 2.0)
                for z, k in zip(levels, size)], cap=0.01), 0.018)
    f.add(Loft([(tendon, z, 0, x, 0.0125, 0.0118 * (1 + (k - 1) * 0.4), 0.0146 * k, 0.0146 * k, 0, 2.2, 2.2)
                for z, k in zip(levels, size)], cap=0.01), 0.014)
    middle = bone * 0.40 + tendon * 0.60
    f.add(Loft([(middle, z, 0, x, 0.014, 0.014, 0.0130, 0.0130, 0, 2.2, 2.2) for z in levels], cap=0.01), 0.012)


def fetlock(f, x, y, z, slope, toe, heel, wide, horn):
    """The joint, the sesamoids behind it and the pastern widening to the coronet."""
    f.add(ball((x, y, z), (0.0310, 0.0325, 0.040), full=2.3), 0.03)
    f.add(ball((x, y + 0.026, z - 0.004), (0.0225, 0.0185, 0.031)), 0.025)
    a = np.array([-np.cos(np.radians(slope)), -np.sin(np.radians(slope))])
    front, rear = crown(toe, heel, horn)
    middle, d = (front + rear) / 2, front - rear
    half, turn = np.linalg.norm(d) / 2, np.degrees(np.arctan2(d[1], -d[0]))
    top = np.array([y, z])
    rows = [(*top, 90 - slope, x, 0.030, 0.034, 0.030, 0.030, 0, 2.2, 2.2),
            (*(top + a * 0.040), 90 - slope, x, 0.0280, 0.0300, 0.0300, 0.0300, 0, 2.2, 2.2),
            (*(middle - a * 0.020), turn + 4, x, half * 0.85, half * 0.93, wide * 0.77, wide * 0.77, 0, 2.2, 2.4),
            (*(middle - a * 0.004), turn, x, half + 0.0010, half + 0.0030, wide * 0.900, wide * 0.900, 0, 2.05, 2.6),
            (*(middle + a * 0.016), turn, x, half * 0.85, half * 0.85, wide * 0.74, wide * 0.74, 0, 2.1, 2.5)]
    f.add(Loft(rows, cap=0.01), 0.02)


def crown(toe, heel, slope):
    """Front and rear end of the coronet in the side view."""
    return np.array([toe + 0.076 / np.tan(np.radians(slope)), 0.076]), np.array([heel + 0.020, 0.036])


SHOE = 0.007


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
        (1.19, 0.200, 0.550, 0.160, 0.00, 2.3, 0.0),
        (1.09, 0.232, 0.638, 0.216, 0.00, 2.4, 0.1),
        (1.00, 0.245, 0.657, 0.235, 0.00, 2.5, 0.0),
        (0.92, 0.252, 0.655, 0.238, 0.01, 2.5, 0.0),
        (0.84, 0.260, 0.638, 0.233, 0.00, 2.5, 0.0),
        (0.77, 0.275, 0.612, 0.221, 0.015, 2.4, 0.0),
        (0.70, 0.305, 0.587, 0.202, 0.045, 2.3, 0.0),
        (0.64, 0.360, 0.568, 0.182, 0.072, 2.2, 0.0),
        (0.58, 0.430, 0.545, 0.155, 0.10, 2.2, 0.0),
    ]), 0.045)
    f.add(ball((0.148, 0.270, 1.130), (0.050, 0.085, 0.056)), 0.07)
    # Furrows between the great muscles of the thigh, along the croup, and the hollow of the flank.
    f.cut(Cord([(0.150, 0.640, 1.090), (0.205, 0.615, 0.970), (0.222, 0.580, 0.850), (0.200, 0.545, 0.720)],
               [0.005, 0.016, 0.015, 0.006]), 0.028)
    f.cut(Cord([(0.212, 0.350, 1.075), (0.241, 0.395, 0.960), (0.238, 0.372, 0.850)], [0.001, 0.0045, 0.001]), 0.065)
    f.cut(Cord([(0, 0.190, 1.262), (0, 0.330, 1.288), (0, 0.460, 1.268), (0, 0.560, 1.208)], [0.002, 0.014, 0.014, 0.004]), 0.04)
    f.add(ball((0.179, 0.318, 0.775), (0.032, 0.052, 0.078)), 0.06)
    f.add(Muscle((0.182, 0.335, 0.850), (0.158, 0.105, 0.680), 0.046, 0.024, (1, 0, -0.35), 2.2), 0.09)
    f.cut(ball((0.306, 0.172, 1.045), (0.058, 0.075, 0.110)), 0.08)


def hind(f):
    leg = f.part((0.0, 0.26, -0.01), (0.26, 0.74, 0.82))
    rows = [
        # y, z, turn, x, front, back, outer, inner, squareness
        (0.405, 0.760, -30, 0.150, 0.080, 0.130, 0.058, 0.058, 2.2, 2.2),
        (0.438, 0.685, -36, 0.145, 0.072, 0.115, 0.055, 0.055, 2.2, 2.2),
        (0.478, 0.622, -38, 0.137, 0.060, 0.090, 0.049, 0.048, 2.2, 2.2),
        (0.518, 0.565, -36, 0.128, 0.048, 0.072, 0.040, 0.040, 2.2, 2.2),
        (0.550, 0.515, -28, 0.121, 0.045, 0.066, 0.036, 0.036, 2.4, 2.2),
        (0.570, 0.460, -14, 0.114, 0.047, 0.058, 0.038, 0.037, 2.8, 2.4),
        (0.576, 0.410, -4, 0.112, 0.047, 0.050, 0.036, 0.035, 2.8, 2.4),
        (0.576, 0.365, 0, 0.111, 0.0440, 0.0400, 0.0310, 0.0310, 2.5, 2.4),
        (0.576, 0.342, 0, 0.109, 0.0390, 0.0300, 0.0215, 0.0215, 2.3, 2.2),
        (0.576, 0.322, 0, 0.108, 0.0290, 0.0190, 0.0085, 0.0085, 2.2, 2.2),
    ]
    leg.add(Loft([(y, z, turn, x, a, b, o, i, 0, nf, nb) for y, z, turn, x, a, b, o, i, nf, nb in rows], cap=0.015), 0)
    leg.add(Muscle((0.170, 0.385, 0.735), (0.130, 0.500, 0.545), 0.036, 0.026, (0.8, -0.45, -0.35), 2.4), 0.045)
    leg.add(Cord([(0.122, 0.560, 0.610), (0.117, 0.604, 0.555), (0.115, 0.619, 0.515), (0.115, 0.612, 0.460)],
                 [0.012, 0.0125, 0.0155, 0.012]), 0.02)
    # The skin sinks in between the great tendon and the shin.
    for side in (0.163, 0.078):
        leg.cut(Cord([(side, 0.560, 0.605), (side + (0.115 - side) * 0.14, 0.583, 0.555), (side + (0.115 - side) * 0.2, 0.590, 0.520)],
                     [0.002, 0.012, 0.005]), 0.025)
    leg.add(ball((0.129, 0.560, 0.462), (0.018, 0.028, 0.034)), 0.03)
    leg.add(ball((0.097, 0.556, 0.458), (0.018, 0.030, 0.035)), 0.03)
    cannon(leg, 0.108, 0.553, 0.5975, (0.375, 0.330, 0.280, 0.220, 0.168), 1.03)
    fetlock(leg, 0.107, 0.575, 0.152, 63, 0.435, 0.548, 0.054, 54)
    f.add_part(leg, 0.04)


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
    y = lines(-1.42, 0.76, step, [(-1.42, -0.96, fine), (-0.62, -0.38, leg), (0.42, 0.66, leg), lid[1]])
    z = lines(-0.012, 1.62, step, [(-0.02, 0.10, fine), (0.10, 0.56, leg), (0.94, 1.60, fine), lid[2]])
    f = Field(x, y, z)
    for part in (trunk, neck, shoulder, quarter):
        part(f)
    f.soften(0.010)
    for part in (tail, fore, hind):
        part(f)
    f.soften(0.0045)
    skull(f)
    hoof(f, 0.107, -0.597, -0.480, 0.058, 52)
    hoof(f, 0.107, 0.435, 0.548, 0.054, 54)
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
