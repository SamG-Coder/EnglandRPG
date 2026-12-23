"""A sheaf of wheat, the same corn spread to be threshed, the heap that is swept
together and a bundle of threshed straw, for the living village.

    blender.exe tools/blender/threshing.py [NAME ...] fixtures/life

The parts of the spread are fresh, half beaten and threshed, those of the heap
are three sizes. The program shows one of them at a time.

E: sheaves were brought home on carts, corn "would have been threshed a few
bushels at a time through the autumn and winter", and the straw was fodder,
bedding and thatch (S. Wrathmell, A History of Wharram Percy, 2012, pp. 316, 321
and 336). Two to eight sheaves lay on the floor with their heads together and
their butts outwards, and in Yorkshire they were untied first; the grain was
shovelled into a heap with its chaff to wait for the wind (T. M. Allison, The
Flail and its Varieties, Archaeologia Aeliana, 3rd series, 2, read in 1904, of
his own time and the years before it). R: that a floor of 1368 was laid in the
same way, and a band twisted from the corn it holds. C: every number below.
"""
from pathlib import Path
import sys

import numpy as np

import corn
import objects
from corn import STALKS, TAU, ease, unit

# The sheaf: how thick it is from the cut end to the ears.
SHEAF_Z = (-0.52, -0.34, -0.14, -0.03, 0.03, 0.14, 0.32, 0.46, 0.56)
SHEAF_R = (0.190, 0.165, 0.140, 0.130, 0.130, 0.143, 0.181, 0.203, 0.196)
SHEAF_STEMS, SHEAF_EARS, INNER_EARS, FAR_EARS, SHEAF_BUTTS = 420, 92, 92, 310, 80
# The bundle of straw.
STRAW_Z = (-0.50, -0.34, -0.14, -0.03, 0.03, 0.14, 0.32, 0.46, 0.53)
STRAW_R = (0.185, 0.172, 0.156, 0.148, 0.148, 0.157, 0.176, 0.186, 0.176)
STRAW_STEMS = 700
# The spread: half its size along X and Y, and how high it is in each part.
BED = (0.75, 0.675)
BED_HIGH = (0.074, 0.046, 0.022)
LOWER, UPPER = 480, 560  # stalks
# The heaps: how wide and how high.
HEAPS = ((0.35, 0.062), (0.55, 0.100), (0.80, 0.150))


def straight(rng, count, rings, small, large):
    """Sideways wander of a stalk: a slow bow and a little unrest."""
    t = np.linspace(-1, 1, rings)
    bow = rng.normal(0, large, (count, 1)) * (1 - t * t)
    return bow + rng.normal(0, small, (count, rings))


def tone(rng, count, low=0.72, high=1.12):
    """Stalks are bleached, golden or grey."""
    light = rng.uniform(low, high, count)
    warm = rng.normal(0, 0.05, count)
    return np.stack([light * (1 + 0.4 * warm), light, light * (1 - 1.4 * warm)], axis=1)


class Bundle:
    """What is bound: an outline round Z that is not quite round."""

    def __init__(self, rng, heights, radii, twist):
        self.heights, self.radii, self.twist = heights, radii, twist
        self.phase = rng.uniform(0, TAU, 4)

    def radius(self, z, angle):
        r = np.interp(z, self.heights, self.radii)
        far = ease(0.05, 0.4, np.abs(z))
        a, b, c, d = self.phase
        lump = 0.045 * np.cos(2 * angle + a) + far * (
            0.030 * np.cos(3 * angle + b + 2 * z) + 0.022 * np.cos(5 * angle + c - 3 * z)
            + 0.014 * np.cos(9 * angle + d)
        )
        return r * (1 + lump)

    def at(self, z, angle, depth):
        """Points at a share of the outline, which turns a little on its way."""
        angle = angle + self.twist * z
        r = depth * self.radius(z, angle)
        return np.stack([r * np.cos(angle), r * np.sin(angle), np.broadcast_to(z, r.shape)], axis=-1)

    def core(self, low, high, depth, rows, tint, field=corn.MAT, pitch=corn.MAT_PITCH, tiles=14, close=None):
        """The body that shows between the stalks. With close it draws in to
        a point there."""
        around = 2 * tiles
        angle = np.arange(around + 1) * TAU / around
        z = np.linspace(low, high, rows)[:, None] * np.ones(around + 1)
        depth = np.interp(np.linspace(0, 1, rows), *close)[:, None] if close else depth
        p = self.at(z, angle, depth)
        p[:, -1] = p[:, 0]
        out = p * [1, 1, 0]
        n = unit(out) + (np.array([0, 0, 1.0]) * np.linspace(0, 3, rows)[:, None, None] if close else 0)
        size = (field[1] - 1) * pitch
        uv = corn.on_mat(z + 0.3, np.broadcast_to(np.arange(around + 1) * size / 2, z.shape), field, pitch)
        return corn.surface(p, n, uv, tint).reshape(-1, 16), corn.lattice(rows, around + 1).astype("<u4")


def cut_end(rng, bundle, z, depth, tint):
    """The face of the cut ends, on squares that fit the chart."""
    size = (corn.BUTTS[2] - 1) * corn.BUTT_PITCH / 3
    n = int(np.ceil(0.25 / size))
    y = np.arange(-n, n + 1) * size
    x, y = np.meshgrid(y, y)
    angle = np.arctan2(y, x)
    edge = depth * bundle.radius(z, angle + bundle.twist * z)
    # Draw what lies outside back onto the rim, along x only, and drop the rest.
    reach = np.sqrt(np.maximum(edge.max() ** 2 - y * y, 0))
    x = np.clip(x, -reach, reach)
    angle = np.arctan2(y, x)
    far = np.hypot(x, y)
    pull = np.minimum(1, depth * bundle.radius(z, angle) / np.maximum(far, 1e-6))
    p = np.stack([x * pull, y * pull, z + rng.normal(0, 0.004, x.shape)], axis=-1)
    uv = corn.on_square(corn.BUTTS, corn.BUTT_PITCH, x, y)
    v = corn.surface(p, np.broadcast_to([0, 0, -1.0], p.shape), uv, tint).reshape(-1, 16)
    t = corn.lattice(*x.shape)
    a, b, c = (v[t[:, i], :3] for i in range(3))
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    return v, t[area > 1e-7][:, [0, 2, 1]].astype("<u4")


def bound(rng, bundle, stems, low, high, t, depth, radius, tints, ears=0, kink=0.0, unrest=1.0):
    """Stalks that lie on the outside of a bundle, with a point at each share t
    of their way. The first of them carry the ears that are seen, the others
    end sooner and below them."""
    angle = rng.uniform(0, TAU, stems)
    bare = np.arange(stems) >= ears if ears else np.zeros(stems, dtype=bool)
    a = low + rng.normal(0, 0.014, stems)
    b = high + 0.034 * unrest * np.clip(rng.normal(0, 1, stems), -2, 1.7) - bare * rng.uniform(0.0, 0.12, stems)
    t, rings = np.array(t), len(t)
    z = a[:, None] + (b - a)[:, None] * t
    deep = depth[0] + (depth[1] - depth[0]) * rng.random((stems, 1))
    free = ease(0.04, 0.42, np.abs(z))
    deep = (
        deep - 0.09 * bare[:, None] * ease(0.25, 0.42, z)
        + free * straight(rng, stems, rings, 0.010 * unrest, 0.022 * unrest)
        + (~bare)[:, None] * free * np.minimum(0.045 * rng.normal(0, 1, (stems, 1)) ** 2, 0.20) * (z > 0)
    )
    turn = angle[:, None] + free * unrest * (
        straight(rng, stems, rings, 0.012, 0.03) + rng.normal(0, 0.10, (stems, 1)) * z
    )
    p = bundle.at(z, turn, deep)
    if kink:
        bent = rng.random(stems) < kink
        where = rng.uniform(0.18, 0.42, stems) * np.where(rng.random(stems) < 0.5, 1, -1)
        lean = np.maximum(np.abs(z) - np.abs(where)[:, None], 0) * (
            np.sign(z) == np.sign(where)[:, None]
        ) * bent[:, None]
        way = unit(rng.normal(0, 1, (stems, 3)) * [1, 1, 0] + 0.9 * unit(p[:, -1] * [1, 1, 0]))
        p = p + np.minimum(lean * rng.uniform(0.2, 0.65, (stems, 1)), 0.11)[..., None] * way[:, None]
    out = unit(p * [1, 1, 0])
    size = rng.uniform(*radius, stems)[:, None] * np.linspace(1.08, 0.80, rings)
    start = rng.uniform(0.0, 0.05, stems)
    tubes = corn.tubes(p, size, out, rng.integers(STALKS, size=stems), start, sides=3, tint=tints)
    return tubes, p, out, size


def band(rng, bundle, thick, high, strands, tint):
    """A twist of straw round the middle, its ends turned round each other and
    tucked under."""
    around, parts = 48, []
    angle = np.linspace(0, TAU * 1.04, around + 1) + rng.uniform(0, TAU)
    r = bundle.radius(np.zeros_like(angle), angle) + 0.45 * thick
    z = np.interp(np.arange(around + 1), [0, 5, around - 5, around], [0.004, 0, 0, 0.010])
    centre = np.stack([r * np.cos(angle), r * np.sin(angle), z], axis=1)
    out = unit(centre * [1, 1, 0])
    turns = 11
    for k in range(strands):
        a = TAU * (k / strands + turns * np.arange(around + 1) / around) + rng.normal(0, 0.10, around + 1)
        away = (np.cos(a) * rng.uniform(0.85, 1.05))[:, None] * out + np.sin(a)[:, None] * np.array([0, 0, 1.0])
        path = centre + 0.5 * away * [thick, thick, high]
        parts.append(
            corn.tubes(
                path[None], np.array([0.0040]), away[None], [rng.integers(STALKS)], rng.uniform(0, 1), sides=3,
                flat=0.9, tint=tone(rng, 1, 0.85, 1.1) * tint, wide=2
            )
        )
    # The knot: both ends twisted together, laid along the band and pushed under.
    rings = 15
    s = np.linspace(0, 1, rings)
    a0 = angle[0] - 0.02
    along = a0 + 0.62 * s
    lift = thick * (1.15 - 1.05 * ease(0.55, 1.0, s)) * ease(-0.25, 0.15, s)
    rr = bundle.radius(np.zeros(rings), along) + 0.30 * thick + lift
    centre = np.stack(
        [rr * np.cos(along), rr * np.sin(along), 0.004 + 0.5 * high * np.sin(np.pi * s) * np.cos(2.2 * s)], axis=1
    )
    outk = unit(centre * [1, 1, 0])
    wide = np.interp(s, [0, 0.15, 0.7, 1], [0.75, 1.0, 0.85, 0.55])
    for k in range(6):
        a = TAU * (k / 6 + 2.4 * s)
        path = (
            centre + (0.52 * thick * wide * np.cos(a))[:, None] * outk
            + (0.42 * high * wide * np.sin(a))[:, None] * np.array([0, 0, 1.0])
        )
        parts.append(
            corn.tubes(
                path[None], np.array([0.0036]), outk[None], [rng.integers(STALKS)], rng.uniform(0, 1), sides=4,
                flat=0.8, tint=tone(rng, 1, 0.85, 1.12) * tint, wide=2
            )
        )
    # Its loose ends stand out beyond the tuck.
    count = 16
    end = centre[-3]
    t = np.linspace(0, 1, 4)
    side = unit(np.cross([0, 0, 1.0], outk[-1]))
    way = unit(side[None] + rng.normal(0, 0.35, (count, 3)) * [1, 1, 1.5] + 0.28 * outk[-1])
    long = rng.uniform(0.045, 0.13, count)
    path = end[None, None] + (long[:, None] * t)[..., None] * way[:, None] + rng.normal(0, 0.006, (count, 1, 3))
    path += (0.35 * long[:, None] * t**2)[..., None] * (0.2 * outk[-1] + rng.normal(0, 0.3, (count, 3)))[:, None]
    parts.append(
        corn.tubes(
            path, rng.uniform(0.0014, 0.0021, count)[:, None], outk[-1], rng.integers(STALKS, size=count), 0.4, sides=4,
            tint=tone(rng, count) * tint
        )
    )
    return parts


def beard_of(rng, count, share, low=0.045, high=0.085):
    return np.where(rng.random(count) < share, rng.uniform(low, high, count), 0.0)


def sheaf():
    rng = np.random.default_rng(2)
    b = Bundle(rng, SHEAF_Z, SHEAF_R, 0.12)
    parts = [b.core(-0.505, 0.400, 0.93, 11, 0.72)]
    # Between the ears one looks down on others in the dark.
    parts.append(b.core(0.385, 0.425, None, 4, 0.42, corn.HEADS, corn.HEAD_PITCH, 16, ([0, 0.5, 1], [0.93, 0.70, 0.0])))
    n = FAR_EARS
    angle, deep = rng.uniform(0, TAU, n), 0.99 * np.sqrt(rng.random(n))
    low = b.at(0.385 + 0.050 * (1 - deep**2) + rng.normal(0, 0.014, n), angle, deep)
    lean = unit(low * [1, 1, 0] + [0, 0, 0.36] + rng.normal(0, 0.05, (n, 3)))
    parts.append(
        corn.far_ears(
            rng, low, lean, unit(low * [1, 1, 0] + rng.normal(0, 0.10, (n, 3))), rng.uniform(0.070, 0.098, n), 0.95
        )
    )
    parts.append(cut_end(rng, b, -0.505, 0.95, 0.85))
    # The outside. The first of them carry the ears that are seen best.
    tints = tone(rng, SHEAF_STEMS)
    stems, p, out, size = bound(
        rng, b, SHEAF_STEMS, -0.518, 0.455, (0, 0.42, 0.62, 1), (0.93, 1.02), (0.0017, 0.0025), tints, SHEAF_EARS
    )
    parts.append(stems)
    n = SHEAF_EARS
    ahead = unit(p[:n, -1] - p[:n, -2])
    droop = unit(ahead + out[:n, -1] * rng.uniform(0.02, 0.50, (n, 1)))
    face = unit(rng.normal(0, 1, (n, 3)) + 0.8 * out[:n, -1])
    curve = out[:n, -1] * rng.uniform(0, 0.020, (n, 1)) + rng.normal(0, 0.005, (n, 3))
    parts += corn.ears(
        rng, p[:n, -1], droop, face, rng.uniform(0.070, 0.098, n), 16, 3, beard_of(rng, n, 0.30), 0.98, curve=curve
    )
    # Ears of the stalks further inside, which fill the end.
    n = INNER_EARS
    angle, deep = rng.uniform(0, TAU, n), 0.94 * rng.random(n) ** 0.42
    z = 0.480 + 0.050 * (1 - deep**2) + rng.normal(0, 0.022, n)
    top = b.at(z, angle, deep)
    lean = unit(np.stack([top[:, 0], top[:, 1], np.full(n, 0.45)], axis=1) + rng.normal(0, 0.09, (n, 3)))
    foot = np.linspace(-0.120, 0, 2)[None, :, None] * lean[:, None] + top[:, None]
    parts.append(
        corn.tubes(
            foot, 0.0016, unit(rng.normal(0, 1, (n, 3)))[:, None], rng.integers(STALKS, size=n), 0.9, sides=3,
            tint=tone(rng, n)
        )
    )
    parts += corn.ears(
        rng, top, lean, unit(rng.normal(0, 1, (n, 3))), rng.uniform(0.068, 0.092, n), 12, 2, beard_of(rng, n, 0.25),
        0.94, rings=2
    )
    # Single stalks stand out of the cut end.
    n = SHEAF_BUTTS
    angle, deep = rng.uniform(0, TAU, n), 0.99 * np.sqrt(rng.random(n))
    foot = b.at(np.full(n, -0.49), angle, deep)
    lean = unit(foot * [0.35, 0.35, 0] + [0, 0, -0.5] + rng.normal(0, 0.03, (n, 3)))
    end = foot + lean * rng.uniform(0.018, 0.046, n)[:, None]
    path = np.stack([foot, end], axis=1)
    r, which = rng.uniform(0.0017, 0.0025, n), rng.integers(STALKS, size=n)
    side = unit(np.cross(lean, rng.normal(0, 1, (n, 3))))
    tints = tone(rng, n, 0.8, 1.12)
    parts.append(corn.tubes(path, r[:, None], side[:, None], which, 0.0, tint=tints))
    parts.append(corn.caps(end, lean, side, 1.0 * r, which))
    # And the ends of the outer ones, cut by the sickle.
    ahead = p[:, 0] - p[:, 1]
    parts.append(corn.caps(p[:, 0], ahead, out[:, 0], size[:, 0], rng.integers(4, size=len(p))))
    parts += band(rng, b, 0.017, 0.024, 7, 1.02)
    parts.append(loose_leaves(rng, b, 34, (-0.40, 0.30), 1.0))
    return parts


def loose_leaves(rng, b, count, span, tint):
    """Dry blades that hang between the stalks and stand out a little."""
    rings = 5
    t = np.linspace(0, 1, rings)
    angle = rng.uniform(0, TAU, count)[:, None] + rng.normal(0, 0.35, (count, 1)) * t
    start = rng.uniform(*span, count)[:, None]
    start = np.where(np.abs(start) < 0.05, 0.06, start)
    z = start + rng.uniform(0.09, 0.20, (count, 1)) * t * np.where(rng.random((count, 1)) < 0.6, 1, -1) * np.sign(start)
    p = b.at(z, angle, 1.01 + rng.uniform(0.0, 0.16, (count, 1)) * t**1.6)
    p += rng.normal(0, 0.004, p.shape) * t[:, None]
    return corn.blades(
        rng, p, unit(p * [1, 1, 0]), rng.uniform(0.0035, 0.0065, count), rng.uniform(0.75, 1.1, count) * tint
    )


def straw_bundle():
    rng = np.random.default_rng(14)
    b = Bundle(rng, STRAW_Z, STRAW_R, -0.10)
    pale = 1.10
    parts = [b.core(-0.46, 0.47, 0.92, 12, 0.86)]
    parts.append(cut_end(rng, b, -0.46, 0.93, 0.95))
    top = cut_end(rng, b, 0.47, 0.93, 0.90)
    top[0][:, 6] *= -1
    parts.append((top[0], top[1][:, [0, 2, 1]]))
    tints = tone(rng, STRAW_STEMS, 0.80, 1.16) * pale
    stems, p, out, size = bound(
        rng, b, STRAW_STEMS, -0.495, 0.500, (0, 0.24, 0.45, 0.58, 0.80, 1), (0.92, 1.05), (0.0016, 0.0024), tints,
        kink=0.26, unrest=1.9
    )
    parts.append(stems)
    parts.append(corn.caps(p[:, 0], p[:, 0] - p[:, 1], out[:, 0], size[:, 0], rng.integers(4, size=len(p)), 1.1))
    # Stalks of all lengths stand out of both ends.
    for sign in (-1, 1):
        n = 230
        angle, deep = rng.uniform(0, TAU, n), 0.98 * np.sqrt(rng.random(n))
        foot = b.at(np.full(n, sign * 0.45), angle, deep)
        lean = unit(foot * [1.1, 1.1, 0] + [0, 0, sign * 0.5] + rng.normal(0, 0.12, (n, 3)))
        long = rng.uniform(0.03, 0.075, n) * np.where(rng.random(n) < 0.12, 1.5, 1)
        bend = rng.normal(0, 0.016, (n, 3))
        path = np.stack([foot, foot + 0.55 * long[:, None] * lean, foot + long[:, None] * lean + bend], axis=1)
        r, which = rng.uniform(0.0015, 0.0023, n), rng.integers(STALKS, size=n)
        side = unit(np.cross(lean, rng.normal(0, 1, (n, 3))))
        parts.append(corn.tubes(path, r[:, None], side[:, None], which, 0.0, tint=tone(rng, n, 0.8, 1.15) * pale))
        parts.append(corn.caps(path[:, -1], path[:, -1] - path[:, -2], side, r, which, 1.1))
    # A few ears that the flail has emptied.
    n = 12
    angle = rng.uniform(0, TAU, n)
    foot = b.at(rng.uniform(0.34, 0.46, n), angle, rng.uniform(1.0, 1.06, n))
    way = unit(foot * [1, 1, 0] * rng.uniform(0.6, 2.5, (n, 1)) + [0, 0, 0.35] + rng.normal(0, 0.08, (n, 3)))
    parts += corn.ears(
        rng, foot, way, rng.normal(0, 1, (n, 3)), rng.uniform(0.07, 0.09, n), 16, 2, None, 1.05, kept=0.35, open_=0.25
    )
    parts += band(rng, b, 0.018, 0.026, 7, 1.08)
    parts.append(loose_leaves(rng, b, 60, (-0.42, 0.40), 1.08))
    return parts


# The floor


def swell(seed, x, y, size):
    """A field of soft bumps over the floor, about -1 to 1."""
    rng = np.random.default_rng(seed)
    total = np.zeros(np.broadcast(x, y).shape)
    for _ in range(9):
        a, k, p = rng.uniform(0, TAU), rng.uniform(0.6, 1.7) * TAU / size, rng.uniform(0, TAU)
        total += np.cos(k * (x * np.cos(a) + y * np.sin(a)) + p)
    return total / 3.6


class Bed:
    """How high the corn lies at each place of the floor."""

    def __init__(self, high, rough):
        self.high, self.rough = high, rough

    def top(self, x, y):
        wide = BED[0] - 0.050 + 0.045 * swell(42, y, 0 * y, 0.6)
        reach = BED[1] - 0.045 + 0.030 * swell(41, x, 0 * x, 0.4)
        rim = ease(-0.02, 0.15, wide - np.abs(x)) * ease(-0.01, 0.13, reach - np.abs(y))
        middle = 1 + 0.16 * np.exp(-((y / 0.25) ** 2))
        return self.high * rim**0.6 * middle * (
            0.90 + self.rough * (swell(40, x, y, 0.42) + 0.7 * swell(43, x, 0.15 * y, 0.11))
        )

    def body(self, low, high, tint, field, pitch):
        """The mass below the uppermost stalks between two lines across."""
        size = (field[1] - 1) * pitch / 2
        n = int((BED[0] - 0.03) / size)
        x = np.arange(-n, n + 1) * size
        y = np.linspace(low, high, max(3, int((high - low) / 0.035)))
        yy, xx = np.meshgrid(y, x, indexing="ij")
        z = self.top(xx, yy) - 0.0100
        gy, gx = np.gradient(z, y, x)
        v = corn.surface(
            np.stack([xx, yy, z], axis=-1), np.stack([-gx, -gy, np.ones_like(z)], axis=-1),
            corn.on_mat(yy, xx, field, pitch), tint
        )
        return v.reshape(-1, 16), corn.lattice(len(y), len(x)).astype("<u4")


def laid(seed, bed, count, over, slant, radius, light, t, stray=0.12, deep=(0.0, 0.020), broken=0.0):
    """Stalks in two rows with their heads together, as handfuls were laid
    down beside each other. A seed always gives the same stalks, so that the
    parts are one bed that changes. t are the shares of the way that get a
    point. Gives also their places."""
    rng = np.random.default_rng(seed)
    side = np.where(np.arange(count) % 2, 1.0, -1.0)
    x0 = rng.uniform(-BED[0] + 0.03, BED[0] - 0.03, count)
    # Each handful has its own way and its own place.
    hands = 24
    hand = np.clip(((x0 + rng.normal(0, 0.02, count)) / BED[0] + 1) / 2 * hands, 0, hands - 1).astype(int)
    hand = hand + hands * (side > 0)
    lean = rng.normal(0, 1.1, 2 * hands)[hand]
    back = rng.normal(0, 0.016, 2 * hands)[hand]
    splay = rng.normal(0.4, 0.9, 2 * hands)[hand]
    centre = ((hand % hands) + 0.5) / hands * 2 * BED[0] - BED[0]
    butt = BED[1] - 0.030 + back + 0.018 * swell(41, x0, 0 * x0, 0.4) - rng.gamma(1.3, 0.016, count)
    long = butt + rng.uniform(*over, count)
    way = slant * (
        lean + np.where(rng.random(count) < stray, 3.0, 0.8) * rng.normal(0, 1, count)
    ) + splay * (x0 - centre)
    t = np.array(t)
    rings = len(t)
    y = side[:, None] * (butt[:, None] - long[:, None] * t)
    x = x0[:, None] - way[:, None] * long[:, None] * (t - 0.35) + straight(rng, count, rings, 0.0035, 0.012)
    # The flail breaks them at a knot: the rest points elsewhere.
    snapped, at = rng.random(count) < broken, rng.uniform(0.3, 0.8, count)[:, None]
    rest = np.maximum(t - at, 0) * long[:, None] * snapped[:, None]
    x += rest * rng.normal(0, 0.9, (count, 1))
    y += side[:, None] * rest * rng.uniform(0.0, 0.35, (count, 1))
    # Nobody lets it lie far outside the bed.
    far = np.maximum(np.abs(x) - BED[0] + 0.05, 0)
    x -= np.sign(x) * (far - 0.05 * np.tanh(far / 0.05))
    lift = rng.uniform(*deep, count)[:, None] + np.abs(rng.normal(0, 0.0030, (count, rings)))
    top = bed.top(x, y)
    z = top + lift * np.minimum(1, top / 0.014 + 0.30) + 0.0022
    path = np.stack([x, y, z], axis=-1)
    size = rng.uniform(*radius, count)[:, None] * np.interp(t, [0, 1], [1.08, 0.80])
    which, start = rng.integers(STALKS, size=count), rng.uniform(0, 0.05, count)
    tubes = corn.tubes(path, size, np.array([0, 0, 1.0]), which, start, sides=3, tint=tone(rng, count, *light))
    return tubes, path, size


def scatter(rng, bed, count, wide, lift=0.001):
    """Places on the bed, thicker in its middle."""
    x = np.clip(rng.normal(0, 0.42, count), -0.73, 0.73) * rng.uniform(0.8, 1.0, count)
    y = np.clip(rng.normal(0, wide, count), -0.66, 0.66)
    return np.stack([x, y, bed.top(x, y) + lift], axis=1)


def chaff(rng, at, long=(0.006, 0.011), tint=1.0):
    """Husks that lie as they fell."""
    n = len(at)
    a, tip = rng.uniform(0, TAU, n), rng.normal(0, 0.28, n)
    way = np.stack([np.cos(a), np.sin(a), tip], axis=1) * rng.uniform(*long, n)[:, None]
    out = unit(rng.normal(0, 0.45, (n, 3)) + [0, 0, 1.0])
    at = at + [0, 0, 0.0008] + np.abs(way) * [0, 0, 0.5]
    return corn.scales(
        at, at + way, out, rng.uniform(0.0014, 0.0026, n), corn.HUSK, 4 + rng.integers(4, size=n),
        rng.uniform(0.85, 1.22, n) * tint
    )


def bits(rng, at, long, tint=1.0):
    """Broken pieces of straw."""
    n = len(at)
    a = rng.uniform(0, TAU, n)
    way = np.stack([np.cos(a), np.sin(a), rng.normal(0, 0.06, n)], axis=1) * (0.5 * rng.uniform(*long, n))[:, None]
    path = np.stack([at - way, at + rng.normal(0, 0.002, (n, 3)) * [1, 1, 0], at + way], axis=1) + [0, 0, 0.0022]
    return corn.tubes(
        path, rng.uniform(0.0013, 0.0021, n)[:, None], np.array([0, 0, 1.0]), rng.integers(STALKS, size=n),
        rng.uniform(0, 1, n), sides=3, flat=rng.uniform(0.45, 1.0, n), tint=tone(rng, n, 0.85, 1.2) * tint
    )


def lying_ears(rng, path, places, husks, beard, bed, **how):
    """An ear at the end of each of these stalks."""
    n = len(path)
    ahead = path[:, -1] - path[:, -2]
    long = rng.uniform(0.070, 0.098, n)
    tip = path[:, -1] + unit(ahead) * long[:, None]
    ahead[:, 2] = np.linalg.norm(ahead, axis=1) * np.clip(
        (bed.top(tip[:, 0], tip[:, 1]) + 0.004 - path[:, -1, 2]) / long, -0.45, 0.25
    )
    face = unit(rng.normal(0, 0.6, (n, 3)) + [0, 0, 1.0])
    foot = path[:, -1] + np.array([0, 0, 1.0]) * rng.uniform(0.003, 0.011, (n, 1))
    curve = rng.normal(0, 0.012, (n, 3)) * [1, 1, 0.15]
    return corn.ears(
        rng, foot, ahead, face, long, places, husks, beard_of(rng, n, beard) if beard else None, 1.0, curve=curve,
        rings=2, **how
    )


def butts(rng, path, size):
    return corn.caps(
        path[:, 0], path[:, 0] - path[:, 1], np.broadcast_to([0, 0, 1.0], (len(path), 3)), size[:, 0],
        rng.integers(4, size=len(path))
    )


def floor_leaves(rng, bed, count, tint=1.0):
    rings = 4
    t = np.linspace(0, 1, rings)
    a = np.pi / 2 * np.where(rng.random(count) < 0.5, 1, -1) + rng.normal(0, 0.6, count)
    long = rng.uniform(0.07, 0.18, count)
    x = rng.uniform(-0.66, 0.66, count)[:, None] + np.cos(a)[:, None] * long[:, None] * t
    y = rng.uniform(-0.50, 0.50, count)[:, None] + np.sin(a)[:, None] * long[:, None] * t
    p = np.stack(
        [x, y, bed.top(x, y) + 0.004 + rng.uniform(0.004, 0.022, (count, 1)) * np.sin(np.pi * (0.2 + 0.8 * t))], axis=-1
    )
    return corn.blades(
        rng, p, np.array([0, 0, 1.0]), rng.uniform(0.0035, 0.006, count), rng.uniform(0.75, 1.1, count) * tint
    )


def layers(rng, bed, slant, light, deep, broken):
    """The stalks of all three parts: those below, and those above that carry
    the ears which are seen."""
    low = laid(
        31, bed, LOWER, (-0.05, 0.32), slant, (0.0018, 0.0025), (light[0], light[1] * 0.92), (0, 0.5, 1),
        deep=(-0.004, 0.3 * deep), broken=broken
    )
    high = laid(
        32, bed, UPPER, (-0.21, 0.10), slant, (0.0017, 0.0025), light, (0, 0.36, 0.70, 1), deep=(0.15 * deep, deep),
        broken=1.4 * broken
    )
    return [low[0], high[0], butts(rng, high[1], high[2])], high[1]


def fresh():
    rng = np.random.default_rng(33)
    bed = Bed(BED_HIGH[0], 0.17)
    parts, path = layers(rng, bed, 0.055, (0.70, 1.12), 0.022, 0.0)
    parts += [
        bed.body(-0.60, -0.29, 0.62, corn.MAT, corn.MAT_PITCH), bed.body(0.29, 0.60, 0.62, corn.MAT, corn.MAT_PITCH),
        bed.body(-0.31, 0.31, 0.72, corn.HEADS, corn.HEAD_PITCH)
    ]
    parts += lying_ears(rng, path[:190], 16, 3, 0.22, bed)
    parts += lying_ears(rng, path[190:420], 13, 2, 0.10, bed)
    parts.append(floor_leaves(rng, bed, 60))
    return parts


def beaten():
    rng = np.random.default_rng(34)
    bed = Bed(BED_HIGH[1], 0.20)
    parts, path = layers(rng, bed, 0.080, (0.74, 1.14), 0.017, 0.28)
    parts += [
        bed.body(-0.60, -0.29, 0.66, corn.MAT, corn.MAT_PITCH), bed.body(0.29, 0.60, 0.66, corn.MAT, corn.MAT_PITCH),
        bed.body(-0.31, 0.31, 0.76, corn.HEADS, corn.HEAD_PITCH)
    ]
    parts += lying_ears(rng, path[:150], 16, 3, None, bed, kept=0.66, open_=0.12)
    parts += lying_ears(rng, path[150:320], 14, 2, None, bed, kept=0.40, open_=0.20)
    parts.append(bits(rng, scatter(rng, bed, 200, 0.30, 0.004), (0.02, 0.12)))
    parts.append(chaff(rng, scatter(rng, bed, 720, 0.26, 0.005)))
    parts.append(fallen(rng, scatter(rng, bed, 620, 0.24, 0.0045)))
    parts.append(floor_leaves(rng, bed, 60, 0.95))
    return parts


def fallen(rng, at):
    n = len(at)
    return corn.grains(
        rng, at, rng.normal(0, 0.3, (n, 3)) + [0, 0, 1.0], rng.uniform(0, TAU, n), 1.06, rng.uniform(0.9, 1.12, n), 0.5
    )


def threshed():
    rng = np.random.default_rng(35)
    bed, grain = Bed(BED_HIGH[2], 0.24), Bed(0.010, 0.25)
    parts, path = layers(rng, bed, 0.105, (0.80, 1.20), 0.024, 0.42)
    parts += [
        bed.body(-0.60, -0.36, 0.72, corn.MAT, corn.MAT_PITCH), bed.body(0.36, 0.60, 0.72, corn.MAT, corn.MAT_PITCH),
        grained(grain, 0.68, 0.43)
    ]
    parts += lying_ears(rng, path[:240], 15, 2, None, bed, kept=0.20, open_=0.34)
    parts.append(bits(rng, scatter(rng, bed, 260, 0.32, 0.004), (0.02, 0.14)))
    parts.append(chaff(rng, scatter(rng, bed, 800, 0.28, 0.003)))
    parts.append(fallen(rng, scatter(rng, grain, 1300, 0.24, 0.0012)))
    parts.append(floor_leaves(rng, bed, 60, 1.0))
    return parts


def tiles(half_x, half_y, inside, field, pitch, split):
    """A grid whose lines lie on the seams of a mirrored tile. inside gives how
    far it reaches along x at each y."""
    sx, sy = (field[2] - 1) * pitch / split[0], (field[3] - 1) * pitch / split[1]
    x = np.arange(-int(np.ceil(half_x / sx)), int(np.ceil(half_x / sx)) + 1) * sx
    y = np.arange(-int(np.ceil(half_y / sy)), int(np.ceil(half_y / sy)) + 1) * sy
    xx, yy = np.meshgrid(x, y)
    reach = inside(yy)
    return np.clip(xx, -reach, reach), yy


def drop_empty(v, t):
    a, b, c = (v[t[:, i], :3].astype(float) for i in range(3))
    return v, t[np.linalg.norm(np.cross(b - a, c - a), axis=1) > 1e-8].astype("<u4")


def grained(bed, half_x, half_y):
    """A thin layer of grain and dust on the floor."""
    x, y = tiles(
        half_x, half_y, lambda y: half_x * np.sqrt(np.maximum(1 - (y / half_y) ** 4, 0)), corn.KERNELS,
        corn.KERNEL_PITCH, (2, 1)
    )
    z = bed.top(x, y) * ease(1.02, 0.80, np.maximum(np.abs(x) / half_x, np.abs(y) / half_y)) - 0.0006
    v = corn.surface(
        np.stack([x, y, z], axis=-1), np.broadcast_to([0, 0, 1.0], (*x.shape, 3)),
        corn.on_square(corn.KERNELS, corn.KERNEL_PITCH, x, y), 0.92
    )
    return drop_empty(v.reshape(-1, 16), corn.lattice(*x.shape))


def heap(wide, high, seed):
    rng = np.random.default_rng(seed)
    turn = rng.uniform(0, TAU, 3)

    def rim(angle):
        return 0.5 * wide * (
            0.93 + 0.045 * np.cos(2 * angle + turn[0]) + 0.03 * np.cos(3 * angle + turn[1])
            + 0.02 * np.cos(5 * angle + turn[2])
        )

    def top(x, y):
        r = np.hypot(x, y) / rim(np.arctan2(y, x))
        slope = 1 - np.sqrt(np.minimum(r, 1.2) ** 2 + 0.10**2) + 0.10
        slip = 0.05 * swell(seed, x, y, 0.45 * wide) * np.clip(r, 0, 1) * (1 - np.clip(r, 0, 1)) * 4
        foot = np.maximum(slope, 0.10 * ease(1.12, 0.9, r))
        return high * np.maximum(foot * (1 + slip), 0) - 0.0012 * ease(0.95, 1.1, r)

    half = 0.53 * wide
    x, y = tiles(half, half, lambda y: np.sqrt(np.maximum(half**2 - y * y, 0)), corn.KERNELS, corn.KERNEL_PITCH, (4, 2))
    e = 0.004
    n = np.stack(
        [(top(x - e, y) - top(x + e, y)) / (2 * e), (top(x, y - e) - top(x, y + e)) / (2 * e), np.ones_like(x)], axis=-1
    )
    v = corn.surface(
        np.stack([x, y, top(x, y)], axis=-1), n, corn.on_square(corn.KERNELS, corn.KERNEL_PITCH, x, y), 0.96
    )
    parts = [drop_empty(v.reshape(-1, 16), corn.lattice(*x.shape))]

    def place(count, spread, power=0.5):
        r, a = spread * rng.random(count) ** power, rng.uniform(0, TAU, count)
        x, y = r * rim(a) * np.cos(a), r * rim(a) * np.sin(a)
        n = np.stack(
            [(top(x - e, y) - top(x + e, y)) / (2 * e), (top(x, y - e) - top(x, y + e)) / (2 * e), np.ones_like(x)],
            axis=-1
        )
        return np.stack([x, y, np.maximum(top(x, y), 0)], axis=1), n

    # They are sunk among those of the chart. On top of a smooth picture each
    # of them would throw a shadow of its own, and seen against the sun the
    # heap would be full of dark specks.
    share = (wide / 0.80) ** 1.6
    for many, sink, plain in ((int(4300 * share), 0.0019, True), (int(900 * share) + 150, 0.0010, False)):
        at, up = place(many, 1.0)
        at[:, 2] -= sink * rng.uniform(0.6, 1.1, many)
        parts.append(
            corn.grains(rng, at, up + rng.normal(0, 0.30, (many, 3)), rng.uniform(0, TAU, many), 1.05, 1.04, 0.7, plain)
        )
    # Its rim is not a line: grains lie across it, and loose ones round it.
    many = int(1700 * wide / 0.80)
    a = rng.uniform(0, TAU, many)
    r = rim(a) * np.where(rng.random(many) < 0.72, rng.normal(1.0, 0.012, many), 0.98 + rng.exponential(0.075, many))
    r = np.minimum(r, 0.66 * wide)
    at = np.stack([r * np.cos(a), r * np.sin(a), rng.uniform(0.0, 0.0010, many)], axis=1)
    parts.append(
        corn.grains(
            rng, at, rng.normal(0, 0.25, (many, 3)) + [0, 0, 1.0], rng.uniform(0, TAU, many), 1.0, 1.0, 0.7, True
        )
    )
    some = int(520 * wide / 0.8)
    at, up = place(some, 1.10)
    parts.append(chaff(rng, at + [0, 0, 0.001]))
    at, up = place(some // 7, 1.08)
    parts.append(bits(rng, at + [0, 0, 0.001], (0.012, 0.05)))
    return parts


def make(folder, name, parts, chart):
    """One surface for each part, all with the same chart."""
    surfaces = []
    for shells in parts:
        print(f"{name}: {corn.count(shells)} triangles")
        surfaces.append(("straw", chart if not surfaces else None, [corn.packed(*shell) for shell in shells]))
    objects.write(folder / f"{name}.bin", surfaces)


MODELS = {
    "sheaf": lambda: [sheaf()],
    "spread": lambda: [fresh(), beaten(), threshed()],
    "corn-heap": lambda: [heap(wide, high, 50 + i) for i, (wide, high) in enumerate(HEAPS)],
    "straw-bundle": lambda: [straw_bundle()],
}


def main():
    folder = Path(sys.argv[-1])
    chart = corn.atlas()
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        make(folder, name, MODELS[name](), chart)


if __name__ == "__main__":
    main()
