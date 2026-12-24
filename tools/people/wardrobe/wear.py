"""Marks of a working day in September, placed by how each piece is used.

Positions are local millimetres in the fitted pose, Z up and front towards
-Y, scaled to the height of the first resident. Nothing here looks at panels
or seams, so a mark runs over both, and over the two faces of a turned edge.
Paler rubbing and darker sweat are balanced. Neither piece changes dye.
"""

import numpy as np

from .panels import ramp

# The surface reflection of a clean piece. Soil covers it, so the share that
# is left also tells the shader how much of it to draw between the threads.
CLOTH, LEATHER = 0.028, 0.039
_lattice = None


def field(p, size, seed):
    """Smooth unit noise through space, in features of about `size` mm."""
    global _lattice
    from scipy.ndimage import map_coordinates, spline_filter

    if _lattice is None:
        white = np.random.default_rng(1368).standard_normal((48, 48, 48))
        _lattice = spline_filter(white, order=3, mode="grid-wrap", output=np.float32)
    shift = np.array([17.3, 5.9, 29.1]) * seed
    value = map_coordinates(
        _lattice, (p / size + shift).T, order=3, mode="grid-wrap", prefilter=False
    )
    return value / 0.62


def spot(p, centre, size):
    """A soft patch around a point. Both sides of the body take the same one."""
    q = p.copy()
    if centre[0] != 0.0:
        q[:, 0] = abs(q[:, 0])
    return np.exp(-(((q - centre) / size) ** 2).sum(1))


def _place(v, delta):
    """Body landmarks scale with height, so one map serves both men."""
    p = v[:, :3].astype(float) * 1000.0
    p[:, 2] *= 1500.0 / (1500.0 + delta)
    return p


def _arm(p):
    """One on a hanging sleeve, zero on the body of the garment."""
    x, _, z = p.T
    edge = abs(x) - 190.0 - 0.2 * (1150.0 - z)
    return ramp(edge, -7.0, 7.0) * ramp(z, 1330.0, 1290.0)


def _splash(p, seed, low):
    """Mud merges into a band along the edge, where `low` nears one.

    Above it a few small spots remain, close together in some places.
    """
    crowd = field(p, 74.0, seed + 2)
    band = ramp(low + 0.10 * crowd + 0.07 * field(p, 19.0, seed + 3), 0.55, 1.15)
    spots = field(p, 7.0, seed) + 0.5 * field(p, 3.8, seed + 1) + 0.5 * crowd
    return np.maximum(band, 0.6 * ramp(spots + 1.3 * low, 2.6, 4.2) * ramp(low, 0.0, 0.25))


def _soil(v, dust, clean, mud=0.0):
    """Dust and dried mud are the same soil. Mud covers whatever dust left."""
    cover = 1.0 - (1.0 - np.clip(dust, 0.0, 1.0)) * (1.0 - np.clip(mud, 0.0, 1.0))
    v[:, 7] = clean * (1.0 - np.minimum(cover, 0.92))


def _stain(v, amount, tone):
    v[:, 8:11] *= np.exp(-np.maximum(amount, 0.0)[:, None] * np.asarray(tone))


def _rub(v, amount, pale, polish):
    """Worn fibres lie flat and lose their dye before the rest."""
    amount = np.clip(amount, 0.0, 1.0)[:, None]
    v[:, 8:11] += amount * np.asarray(pale)
    v[:, 3] = np.minimum(v[:, 3] * (1.0 - polish * amount[:, 0]), 1.0)


def shirt(v, delta, arm=None):
    """Flax shows sweat first, then the hands, then the road.

    `arm` is one on a sleeve and zero on the body, when the cut tells.
    """
    p = _place(v, delta)
    x, y, z = p.T
    arm = _arm(p) if arm is None else arm
    cloud, broken, fine = field(p, 46.0, 1), field(p, 17.0, 2), field(p, 6.5, 3)
    sweat = 1.15 * spot(p, (158.0, 6.0, 1318.0), (56.0, 74.0, 92.0))
    sweat += 0.55 * spot(p, (0.0, 160.0, 1330.0), (105.0, 70.0, 150.0))
    sweat += 0.40 * spot(p, (0.0, -150.0, 1335.0), (78.0, 60.0, 110.0))
    neck = np.hypot(x, y - 30.0)
    sweat += 0.95 * ramp(z, 1432.0, 1500.0) * ramp(neck, 135.0, 92.0)
    sweat = np.clip(sweat * (1.0 + 0.35 * cloud) + 0.05 * broken, 0.0, 1.3)
    # Salt is left where a patch dried last, along its edge.
    tide = np.exp(-(((sweat - 0.42) / 0.075) ** 2))
    _stain(v, 0.115 * sweat + 0.045 * tide, (0.62, 1.0, 1.75))
    cuff = arm * ramp(z, 925.0, 862.0)
    hands = 0.55 * spot(p, (112.0, -205.0, 905.0), (78.0, 60.0, 90.0)) * (1.0 - arm)
    grime = 0.30 * cuff**2 * (1.0 + 0.4 * broken) + 0.055 * arm * ramp(z, 1180.0, 960.0)
    grime += 0.10 * hands * ramp(broken + 0.6 * cloud, -0.5, 1.1)
    _stain(v, grime, (0.92, 1.0, 1.12))
    hem = ramp(z, 760.0, 622.0) * (1.0 - arm)
    seat = spot(p, (0.0, 205.0, 805.0), (150.0, 60.0, 75.0))
    dust = 0.10 * hem**1.6 + 0.05 * seat + 0.05 * cuff + 0.03 * hands
    _soil(v, dust * (1.0 + 0.25 * broken + 0.15 * fine), CLOTH)
    # Washing never leaves an even white.
    v[:, 8:11] *= 1.035 + (0.030 * cloud + 0.017 * broken)[:, None] * [0.8, 1.0, 1.3]


def cote(v, delta, arm=None):
    """Wool fades on the shoulders and thins wherever it is leant on."""
    p = _place(v, delta)
    x, y, z = p.T
    arm = _arm(p) if arm is None else arm
    cloud, broken, fine = field(p, 58.0, 4), field(p, 19.0, 5), field(p, 7.0, 6)
    sun = ramp(v[:, 6], 0.1, 0.85) * ramp(z, 1290.0, 1430.0)
    elbow = spot(p, (252.0, 100.0, 1150.0), (60.0, 60.0, 82.0))
    cuff = arm * ramp(z, 935.0, 872.0)
    seat = spot(p, (0.0, 235.0, 800.0), (155.0, 75.0, 95.0))
    belt = np.exp(-(((z - 1008.0) / 24.0) ** 2)) * (1.0 - arm)
    rub = 0.85 * elbow + 0.75 * cuff**1.5 + 0.45 * seat + 0.40 * belt + 0.20 * sun
    rub *= 0.85 + 0.30 * broken
    # Undyed fleece shows through a thin nap.
    _rub(v, rub, (0.0150, 0.0145, 0.0125), 0.14)
    # The loose fibres take some light on its way in and out. Give it back.
    v[:, 8:11] *= 1.133 + (0.053 * cloud + 0.032 * broken)[:, None] * [1.25, 1.0, 0.8]
    v[:, 8:11] *= 1.0 + 0.10 * sun[:, None] * [1.2, 1.0, 0.75]
    _stain(v, 0.16 * cuff**2 + 0.10 * ramp(z, 1410.0, 1455.0), (0.9, 1.0, 1.15))
    hem = ramp(z, 700.0, 530.0)
    knee = spot(p, (95.0, -250.0, 610.0), (75.0, 80.0, 90.0))
    dust = 0.075 * hem**1.5 + 0.040 * knee + 0.045 * seat + 0.020 * elbow
    dust *= 1.0 + 0.25 * cloud + 0.20 * broken + 0.12 * fine
    _soil(v, dust, CLOTH, 0.34 * _splash(p, 15, ramp(z, 640.0, 535.0)))


def hood(v, delta):
    """Wool fades on top. The neck and the hands that push it back leave
    their grease."""
    p = _place(v, delta)
    x, y, z = p.T
    cloud, broken, fine = field(p, 52.0, 20), field(p, 18.0, 21), field(p, 6.5, 22)
    sun = ramp(v[:, 6], 0.1, 0.85)
    neck = ramp(np.hypot(x, y - 12.0), 118.0, 82.0) * ramp(z, 1380.0, 1430.0)
    rub = (0.18 * sun + 0.30 * neck) * (0.85 + 0.30 * broken)
    _rub(v, rub, (0.0150, 0.0145, 0.0125), 0.14)
    # The loose fibres take some light on its way in and out, as in the cote.
    v[:, 8:11] *= 1.133 + (0.053 * cloud + 0.032 * broken)[:, None] * [1.25, 1.0, 0.8]
    v[:, 8:11] *= 1.0 + 0.12 * sun[:, None] * [1.2, 1.0, 0.75]
    _stain(v, 0.20 * neck * (1.0 + 0.4 * broken), (0.9, 1.0, 1.15))
    _soil(v, 0.018 * (1.0 + 0.3 * cloud + 0.2 * broken + 0.12 * fine), CLOTH)


def hose(v, delta):
    """Knees take the ground when a man kneels, shins take the road."""
    p = _place(v, delta)
    x, y, z = p.T
    cloud, broken, fine = field(p, 42.0, 7), field(p, 15.0, 8), field(p, 6.0, 9)
    knee = spot(p, (94.0, -75.0, 487.0), (62.0, 62.0, 66.0))
    seat = spot(p, (0.0, 170.0, 850.0), (150.0, 70.0, 80.0))
    _rub(v, 0.6 * knee * (0.9 + 0.2 * broken) + 0.3 * seat, (0.026, 0.021, 0.015), 0.12)
    _stain(v, 0.13 * knee * ramp(cloud + 0.5 * broken, -0.9, 1.1), (0.9, 1.0, 1.1))
    shin = ramp(z, 420.0, 170.0)
    dust = 0.095 * shin**1.4 + 0.060 * knee + 0.030 * seat
    dust *= 1.0 + 0.25 * cloud + 0.20 * broken + 0.12 * fine
    _soil(v, dust, CLOTH, 0.34 * _splash(p, 18, ramp(z, 330.0, 175.0)))
    v[:, 8:11] *= 1.035 + (0.030 * cloud + 0.022 * broken)[:, None]


def boot(v, waxed):
    """Mud dries along the welt under a film of dust. The toe is scuffed bare."""
    p = v[:, :3].astype(float) * 1000.0
    x, y, z = p.T
    patch, broken, fine = field(p, 17.0, 10), field(p, 6.0, 11), field(p, 2.6, 12)
    welt = ramp(z, 26.0 + 8.0 * patch, 2.0)
    toe = ramp(-y, 128.0, 205.0) * ramp(z, 62.0, 18.0)
    heel = ramp(y, 40.0, 78.0) * ramp(z, 58.0, 12.0)
    scuff = np.clip(0.75 * toe + 0.60 * heel, 0.0, 1.0)
    scuff *= ramp(fine + 0.7 * broken + 0.4 * patch, 0.15, 1.25)
    _rub(v, scuff, (0.050, 0.031, 0.018), -0.16)
    vamp = ramp(z, 95.0, 45.0) * ramp(v[:, 6], 0.1, 0.8)
    dust = 0.10 * welt + 0.045 * vamp + 0.03 * scuff + (0.010 if waxed else 0.020)
    dust *= 1.0 + 0.25 * patch + 0.20 * broken + 0.15 * fine
    # The sole lies some 20 mm below the bare foot that sets the origin.
    crust = ramp(5.0 * patch + 3.2 * broken + 1.2 * fine - 4.0 - z, -4.0, 5.0)
    splash = 0.34 * _splash(p, 21, ramp(z, 96.0, -20.0))
    _soil(v, dust, LEATHER, np.maximum(0.72 * crust, splash))


def girdle(v):
    """A strap is oiled by the hand at the buckle. Little dust reaches the waist."""
    p = v[:, :3].astype(float) * 1000.0
    patch, broken = field(p, 31.0, 14), field(p, 9.0, 13)
    hand = spot(p, (0.0, -195.0, 975.0), (75.0, 60.0, 40.0))
    v[:, 8:11] *= 1.0 - (0.10 * hand + 0.05 * broken)[:, None]
    v[:, 3] *= 1.0 - 0.10 * hand
    _soil(v, 0.020 * (1.0 - 0.7 * hand) * (1.0 + 0.3 * patch + 0.2 * broken), LEATHER)


def purse(v):
    """The hand has oiled the neck. The belly is rubbed by the arm."""
    p = v[:, :3].astype(float) * 1000.0
    patch, broken = field(p, 26.0, 23), field(p, 8.0, 24)
    v[:, 8:11] *= 1.0 + (0.06 * patch + 0.05 * broken)[:, None]
    _soil(v, 0.015 * (1.0 + 0.3 * patch + 0.2 * broken), LEATHER)


def tended(kind, share, clean=CLOTH):
    """The same marks on clothes that a servant brushes, only fainter."""

    def faint(v, *args):
        new = v.copy()
        kind(new, *args)
        v[:, 7] = clean
        v[:, 3:4] += share * (new[:, 3:4] - v[:, 3:4])
        v[:, 7:11] += share * (new[:, 7:11] - v[:, 7:11])

    return faint


def marked(parts, kind, *args):
    """Mark every part of a garment as it is written."""
    for layer, v, t in parts:
        kind(v, *args)
        yield layer, v, t
