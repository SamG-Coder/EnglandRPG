"""Straw, ears and grain for the living village, and the chart they share.

threshing.py makes sheaves and heaps from them. A stalk is a thin tube, an ear
is built from its husks and a grain has a body of its own, because all of them
are seen in the hand. Everything of straw has the same chart, which the game
keeps only once. All lengths are in metres.

E: bread wheat and rivet wheat grew at Wharram, and rivet wheat has a beard
(S. Wrathmell, A History of Wharram Percy, 2012, p. 320). R: the measures of
stalks, ears and grains are those of wheat in general, from memory. C: the
colours.
"""
import numpy as np

import hewn
import objects

TAU = 2 * np.pi
WIDE, HIGH = 1024, 512  # texels of the chart
RUN = 1.10  # of a stalk along the whole width of the chart
#: Rows of the chart: single stalks one below the other, ears that lie side by
#: side, and stalks that do.
STALKS, EACH, HEADS, MAT = 16, 12, (192, 64), (256, 128)
HEAD_PITCH, MAT_PITCH = 0.0010, 0.00055  # metres across one row of the last two
#: Fields below them: first column and row, size, and how many there are.
BUTTS = (0, 384, 128, 128)
KERNELS = (128, 384, 256, 128)
HUSK = (384, 384, 64, 64, 4, 2)
GRAIN = (640, 384, 64, 32, 2, 2)
END = (640, 448, 32, 32, 4, 1)
LEAF = (768, 384, 256, 16, 1, 8)
BUTT_PITCH, KERNEL_PITCH = 0.00055, 0.00045


def ease(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    a = np.asarray(a, dtype=float)
    return a + (np.asarray(b, dtype=float) - a) * np.asarray(t, dtype=float)[..., None]


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


# The chart

#: Straw of one field is never of one colour: bleached, golden, green in the
#: middle, brown where it lay on the ground.
TONES = np.array([(203, 168, 101), (194, 153, 84), (212, 181, 119), (182, 143, 83), (188, 164, 104), (199, 158, 91),
                  (170, 129, 73), (207, 174, 108)], dtype=float)  # fmt: skip
#: Where nothing lies on a tile one looks between the stalks. Never black: the
#: renderer divides by the colour.
DEEP = (84, 63, 36)


def stalks(rng):
    """Whole stalks from the cut end to the ear, half way round each."""
    h, w = EACH, WIDE
    along = (np.arange(w) + 0.5) / w * RUN
    across = (np.arange(h) + 0.5) / h
    parts = []
    for k in range(STALKS):
        fine = objects.noise(100 + k, h, w, (9, 0.7))
        streak = objects.noise(130 + k, h, w, (90, 0.9))
        cloud = objects.noise(160 + k, h, w, (70, 6))
        spot = np.clip(objects.noise(190 + k, h, w, (2.2, 1.0)) - 1.9, 0, 1)
        colour = TONES[k % len(TONES)] * rng.uniform(0.95, 1.06) * (
            1 + 0.09 * streak + 0.045 * fine + 0.06 * cloud
        )[..., None]
        # Four knots, close together near the ground. Above each of them the
        # foot of a leaf is wrapped round the stalk.
        knots = np.cumsum(rng.uniform((0.035, 0.07, 0.11, 0.16), (0.07, 0.12, 0.17, 0.25)))
        knot = np.exp(-(((along[:, None] - knots) / 0.0021) ** 2)).sum(axis=1)
        wrap = np.zeros(w)
        for a, b in zip(knots, np.append(knots[1:], RUN), strict=True):
            end = a + (b - a) * rng.uniform(0.35, 0.95)
            wrap = np.maximum(wrap, ease(a, a + 0.004, along) * ease(end + 0.006, end - 0.012, along))
        wrap = wrap * (0.88 + 0.12 * (np.abs(across[:, None] - 0.22) > 0.05))
        rib = np.cos(TAU * 3.5 * across)[:, None]
        colour = mix(colour, np.array([190, 170, 130]) * (1 + 0.05 * rib + 0.05 * fine)[..., None], 0.62 * wrap)
        colour = mix(colour, np.array([118, 84, 48]) * (1 + 0.1 * fine)[..., None], 0.85 * knot[None] * np.ones((h, 1)))
        colour = mix(colour, [96, 84, 66], 0.55 * spot)
        rough = 0.56 + 0.20 * wrap + 0.05 * fine + 0.12 * spot
        height = 0.000022 * streak + 0.00003 * rib * wrap + 0.00022 * knot[None] + 0.00005 * wrap
        parts.append(objects.chart(colour, rough, height, (RUN / w, 0.0055 / h)))
    return [np.concatenate(planes) for planes in zip(*parts, strict=True)]


def lay(rng, h, w, count, draw):
    """Things painted over one another on a tile that repeats. draw says for
    each what it covers: rows, columns, height and value."""
    top, value = np.full((h, w), -1.0), np.ones((h, w, 4)) * [*DEEP, 1]
    for _ in range(count):
        row, column, high, what = draw(rng)
        row, column = row % h, column % w
        over = high > top[row, column]
        top[row[over], column[over]] = high[over]
        value[row[over], column[over]] = np.broadcast_to(what, (*high.shape, 4))[over]
    return top, value


def mat(rng):
    """Many stalks pressed together, which lie inside a sheaf or below others."""
    h, w = MAT[1], WIDE
    pitch = (RUN / w, MAT_PITCH)

    def draw(rng):
        long = int(rng.uniform(260, 1000))
        c = np.arange(long)
        middle = (
            rng.uniform(0, h) + rng.normal(0, 0.055) * (c - long / 2) + rng.uniform(-5, 5) * np.sin(np.pi * c / long)
        )
        radius = rng.uniform(2.6, 4.3)
        row = np.floor(middle)[None] + np.arange(-5, 6)[:, None]
        d = (row - middle[None]) / radius
        body = np.sqrt(np.clip(1 - d * d, 0, 1))
        high = np.where(np.abs(d) < 1, rng.uniform(0, 0.0050) + radius * pitch[1] * body, -2)
        tone = TONES[rng.integers(len(TONES))] * rng.uniform(0.86, 1.12)
        value = np.concatenate([np.broadcast_to(tone, (*high.shape, 3)), body[..., None]], axis=-1)
        column = np.broadcast_to(c[None] + int(rng.uniform(0, w)), high.shape)
        return row.astype(int), column, high, value

    top, value = lay(rng, h, w, 210, draw)
    streak, fine = objects.noise(220, h, w, (50, 0.8)), objects.noise(221, h, w, (5, 0.8))
    deep = ease(0.0005, 0.0050, top)
    colour = value[..., :3] * (1 + 0.08 * streak + 0.05 * fine)[..., None]
    colour *= ((0.58 + 0.42 * deep) * (0.72 + 0.28 * value[..., 3]))[..., None]
    return objects.chart(colour, 0.66 + 0.05 * fine + 0.1 * (1 - deep), np.maximum(top, 0), pitch)


def heads(rng):
    """Ears side by side, for what is seen between the ears of a sheaf."""
    h, w = HEADS[1], WIDE
    pitch = (RUN / w, HEAD_PITCH)

    def draw(rng):
        long, wide = int(rng.uniform(66, 90)), rng.uniform(5.2, 6.8)
        s = (np.arange(long) + 0.5) / long
        row = np.arange(-8, 9)[:, None]
        slant = rng.normal(0, 0.10) * (np.arange(long) - long / 2)
        d = (row - slant[None]) / (wide * (0.55 + 0.45 * np.sin(np.pi * np.clip(s * 0.92 + 0.08, 0, 1)) ** 0.6))[None]
        scale = (s[None] * 10 + 0.5 * (d > 0) - 0.55 * np.abs(d)) % 1
        body = np.sqrt(np.clip(1 - d * d, 0, 1))
        high = np.where(np.abs(d) < 1, rng.uniform(0, 0.006) + 0.0055 * body + 0.0012 * scale, -2)
        tone = TONES[rng.integers(len(TONES))] * rng.uniform(0.80, 1.0) * np.array([1.0, 0.97, 0.88])
        light = (0.62 + 0.45 * scale) * (0.75 + 0.25 * body)
        value = np.concatenate([tone * light[..., None], body[..., None]], axis=-1)
        rows = row + int(rng.uniform(0, h))
        return np.broadcast_to(rows, high.shape), np.arange(long)[None] + int(rng.uniform(0, w)) + 0 * row, high, value

    top, value = lay(rng, h, w, 560, draw)
    fine = objects.noise(231, h, w, (2, 0.8))
    deep = ease(0.0, 0.009, top)
    colour = value[..., :3] * ((0.55 + 0.45 * deep) * (1 + 0.06 * fine))[..., None]
    return objects.chart(colour, 0.70 + 0.04 * fine, np.maximum(top, 0), pitch)


def discs(rng):
    """The cut end of a sheaf: hollow stalks, some of them crushed."""
    h, w = BUTTS[3], BUTTS[2]

    def draw(rng):
        r, oval, turn = rng.uniform(3.0, 4.6), rng.uniform(0.6, 1), rng.uniform(0, np.pi)
        y, x = np.mgrid[-6:7, -6:7].astype(float)
        a, b = x * np.cos(turn) + y * np.sin(turn), (y * np.cos(turn) - x * np.sin(turn)) / oval
        far = np.hypot(a, b) / r
        wall = ease(0.42, 0.68, far)
        high = np.where(far < 1.05, rng.uniform(0, 0.010) + 0.0016 * wall, -2)
        tone = TONES[rng.integers(len(TONES))] * rng.uniform(0.85, 1.12)
        value = np.concatenate([tone * (0.46 + 0.70 * wall)[..., None], wall[..., None]], axis=-1)
        return (y + int(rng.uniform(0, h))).astype(int), (x + int(rng.uniform(0, w))).astype(int), high, value

    top, value = lay(rng, h, w, 900, draw)
    deep = ease(0.0, 0.010, top)
    colour = value[..., :3] * (0.62 + 0.46 * deep)[..., None]
    return objects.chart(colour, np.full((h, w), 0.82), np.maximum(top, 0) * 0.3, (BUTT_PITCH, BUTT_PITCH))


def kernel_tone(rng):
    return np.array([(192, 152, 98), (180, 137, 84), (204, 168, 115), (170, 126, 78)], dtype=float)[rng.integers(4)]


def kernels(rng):
    """Grain that lies close together."""
    h, w = KERNELS[3], KERNELS[2]

    def draw(rng):
        long, wide, turn = rng.uniform(6.2, 7.8), rng.uniform(3.0, 3.8), rng.uniform(0, np.pi)
        y, x = np.mgrid[-8:9, -8:9].astype(float)
        a, b = (x * np.cos(turn) + y * np.sin(turn)) / long, (y * np.cos(turn) - x * np.sin(turn)) / wide
        far = np.sqrt(a * a + b * b)
        body = np.sqrt(np.clip(1 - far**2.4, 0, 1))
        crease = np.exp(-((b / 0.13) ** 2)) * (np.abs(a) < 0.8) * (rng.random() < 0.4)
        high = np.where(far < 1, rng.uniform(0, 0.0032) + 0.0015 * body - 0.0004 * crease, -2)
        tone = kernel_tone(rng) * rng.uniform(0.88, 1.12)
        light = (0.62 + 0.38 * body) * (1 - 0.40 * crease)
        value = np.concatenate([tone * light[..., None], body[..., None]], axis=-1)
        return (y + int(rng.uniform(0, h))).astype(int), (x + int(rng.uniform(0, w))).astype(int), high, value

    top, value = lay(rng, h, w, 3600, draw)
    fine = objects.noise(241, h, w, (0.8, 0.8))
    deep = ease(0.0, 0.0042, top)
    colour = value[..., :3] * ((0.48 + 0.52 * deep) * (1 + 0.04 * fine))[..., None]
    return objects.chart(colour, 0.60 + 0.03 * fine, np.maximum(top, 0), (KERNEL_PITCH, KERNEL_PITCH))


HUSKS = np.array([(196, 153, 84), (205, 167, 100), (184, 140, 76), (200, 163, 104)], dtype=float)


def one_husk(u, v, middle, half, foot, tone, fine, cloud):
    """A scale with nerves and a dry rim: where it is, its colour and height."""
    p = np.clip((u - foot) / (1 - foot), 0, 1)
    wide = half * np.interp(p, [0, 0.10, 0.28, 0.48, 0.68, 0.86, 1], [0.42, 0.68, 0.94, 1.0, 0.80, 0.44, 0.06])
    q = (v - middle) / wide
    nerve = (0.5 + 0.5 * np.cos(TAU * 3.0 * q)) ** 2
    colour = tone * (1 + 0.13 * nerve + 0.04 * fine + 0.05 * cloud - 0.16 * q**2)[..., None]
    colour = mix(colour, [220, 197, 146], 0.55 * ease(0.70, 0.98, np.abs(q)) * ease(0.15, 0.4, p))
    colour = mix(colour, [142, 104, 54], 0.60 * ease(0.34, 0.02, p) * np.ones_like(q))
    colour = mix(colour, [136, 96, 50], 0.45 * ease(0.86, 1.0, p) * np.ones_like(q))
    height = 0.00010 * nerve + 0.00035 * np.sqrt(np.clip(1 - q * q, 0, 1)) + 0.00001 * fine
    return (np.abs(q) < 1) & (u >= foot), colour, height


def husks(rng):
    """The scales of an ear from their foot to the tip. In the first row lie
    whole spikelets, a floret between two outer husks. Below are single ones."""
    _, _, w, h, columns, rows = HUSK
    u, v = np.meshgrid((np.arange(w) + 0.5) / w, 2 * (np.arange(h) + 0.5) / h - 1)
    grid = []
    for j in range(rows):
        line = []
        for i in range(columns):
            fine = objects.noise(300 + 8 * j + i, h, w, (3, 1.0))
            cloud = objects.noise(330 + 8 * j + i, h, w, (14, 9))
            tone = HUSKS[(i + j) % 4] * rng.uniform(0.95, 1.06)
            colour, height = np.ones((h, w, 3)) * [116, 84, 44], np.zeros((h, w))
            layers = [(0.0, 1.06, 0.0)] if j else [(0.0, 0.50, 0.10), (-0.62, 0.44, 0.0), (0.62, 0.44, 0.0)]
            for k, (middle, half, foot) in enumerate(layers):
                there, c, z = one_husk(u, v, middle, half, foot, tone * (1 - 0.05 * (k == 0 and not j)), fine, cloud)
                # The rim of what lies above throws a small shadow.
                if k:
                    near = np.abs(v - middle) < half + 0.12
                    colour[near] *= 0.86
                colour[there], height[there] = c[there], z[there] + 0.0002 * (k > 0)
            line.append(objects.chart(colour, 0.62 + 0.04 * fine, height, (0.0115 / w, 0.0085 / h)))
        grid.append([np.concatenate(planes, axis=1) for planes in zip(*line, strict=True)])
    return [np.concatenate(planes) for planes in zip(*grid, strict=True)]


def berries(rng):
    """One grain, seen from its back and from the side with the crease."""
    _, _, w, h, columns, rows = GRAIN
    u, v = (np.arange(w) + 0.5) / w, 2 * (np.arange(h)[:, None] + 0.5) / h - 1
    grid = []
    for j in range(rows):
        line = []
        for i in range(columns):
            fine = objects.noise(360 + 4 * j + i, h, w, (5, 1.2))
            cloud = objects.noise(380 + 4 * j + i, h, w, (13, 8))
            crease = np.exp(-((v / 0.12) ** 2)) * ease(0.05, 0.2, u) * ease(0.97, 0.85, u) * j
            colour = kernel_tone(rng) * (1.05 + 0.04 * fine + 0.06 * cloud)[..., None]
            colour = mix(colour, [116, 80, 46], 0.65 * crease)
            colour = mix(colour, [152, 108, 62], 0.5 * ease(0.20, 0.04, u) * np.ones((h, 1)))
            colour = mix(colour, [220, 192, 148], 0.5 * ease(0.90, 1.0, u) * np.ones((h, 1)))
            height = 0.00001 * fine - 0.0005 * crease
            line.append(objects.chart(colour, 0.50 + 0.04 * fine, height, (0.0065 / w, 0.0052 / h)))
        grid.append([np.concatenate(planes, axis=1) for planes in zip(*line, strict=True)])
    return [np.concatenate(planes) for planes in zip(*grid, strict=True)]


def ends(rng):
    """A single cut stalk from the front."""
    _, _, w, h, columns, _ = END
    y, x = (np.mgrid[0:h, 0:w] + 0.5) / 16 - 1
    line = []
    for i in range(columns):
        squeeze = (1.0, 0.8, 1.0, 0.55)[i]
        inner = np.hypot(x / (0.68 * squeeze), y / 0.68)
        wall = ease(0.80, 1.05, inner)
        fine = objects.noise(400 + i, h, w, (1.2, 1.2))
        tone = np.array([(218, 192, 140), (204, 172, 116), (196, 160, 102), (208, 184, 134)], dtype=float)[i]
        colour = mix(np.array([74, 54, 32]) * np.ones((h, w, 1)), tone * (1 + 0.06 * fine)[..., None], wall)
        line.append(objects.chart(colour, 0.80 + 0.04 * fine, 0.0009 * wall, (0.0042 / w, 0.0042 / h)))
    planes = [np.concatenate(planes, axis=1) for planes in zip(*line, strict=True)]
    # The free rows below repeat them.
    return [np.concatenate([plane, plane]) for plane in planes]


def leaves(rng):
    """Dry blades from the stalk to the tip."""
    _, _, w, h, _, rows = LEAF
    v = 2 * (np.arange(h)[:, None] + 0.5) / h - 1
    parts = []
    for k in range(rows):
        fine = objects.noise(420 + k, h, w, (30, 0.8))
        cloud = objects.noise(440 + k, h, w, (20, 5))
        spot = np.clip(objects.noise(460 + k, h, w, (3, 1.5)) - 1.5, 0, 1)
        tone = np.array([(186, 166, 124), (172, 148, 104), (196, 176, 134), (158, 138, 98)], dtype=float)[k % 4]
        vein = np.cos(TAU * 3 * v)
        colour = tone * (1 + 0.07 * fine + 0.10 * cloud + 0.05 * vein)[..., None]
        colour = mix(
            colour, [118, 88, 52], 0.6 * np.clip(0.7 * spot + 0.35 * ease(0.7, 1, np.abs(v)) * (cloud > 0.3), 0, 1)
        )
        height = 0.00004 * vein + 0.00002 * fine + 0.00018 * np.exp(-((v / 0.12) ** 2))
        parts.append(objects.chart(colour, 0.78 + 0.04 * fine, height, (0.0010, 0.00075)))
    return [np.concatenate(planes) for planes in zip(*parts, strict=True)]


def atlas():
    rng = np.random.default_rng(1368)
    planes = [np.full((HIGH, WIDE, 4), 255, dtype=np.uint8) for _ in range(3)]
    fields = [((0, 0), stalks(rng)), ((0, HEADS[0]), heads(rng)), ((0, MAT[0]), mat(rng)), (BUTTS[:2], discs(rng)),
              (KERNELS[:2], kernels(rng)), (HUSK[:2], husks(rng)), (GRAIN[:2], berries(rng)), (END[:2], ends(rng)),
              (LEAF[:2], leaves(rng))]  # fmt: skip
    for (x, y), field in fields:
        for plane, part in zip(planes, field, strict=True):
            plane[y : y + part.shape[0], x : x + part.shape[1]] = part
    return hewn.coarse(planes, (10, 14, 32))


def on(field, which, u, v):
    """The chart for one of the small fields, u and v from 0 to 1 inside it."""
    x, y, w, h = field[:4]
    columns, rows = field[4:] if len(field) > 4 else (1, 1)
    which = np.asarray(which) % (columns * rows)
    left, top = x + w * (which % columns), y + h * (which // columns)
    return np.stack(np.broadcast_arrays((left + 0.5 + u * (w - 1)) / WIDE, (top + 0.5 + v * (h - 1)) / HIGH), axis=-1)


def to_and_fro(x, size):
    """A tile that is mirrored each time it ends has no seam. In tiles, 0 to 1."""
    t = (np.asarray(x) / size) % 2
    return np.where(t > 1, 2 - t, t)


def on_mat(along, across, rows=MAT, pitch=MAT_PITCH):
    v = to_and_fro(across, (rows[1] - 1) * pitch)
    return np.stack([along / RUN, (rows[0] + 0.5 + v * (rows[1] - 1)) / HIGH], axis=-1)


def on_square(field, pitch, x, y):
    return on(field, 0, to_and_fro(x, (field[2] - 1) * pitch), to_and_fro(y, (field[3] - 1) * pitch))


# Shapes


def surface(p, n, uv, tint=1.0, rough=1.0):
    """Corners of a surface. The last axis of p, n and uv holds the numbers."""
    v = np.zeros((*np.shape(p)[:-1], 16), dtype="<f4")
    v[..., :3], v[..., 4:7], v[..., 12:14] = p, unit(np.asarray(n, dtype=float)), uv
    v[..., 3], v[..., 7], v[..., 8:11], v[..., 14] = rough, 0.04, tint, -1
    return v


def many(vertices, triangles):
    """The same triangles in every one of these."""
    count, each = vertices.shape[0], vertices.shape[1]
    faces = (np.arange(count)[:, None, None] * each + triangles[None]).reshape(-1, 3)
    return vertices.reshape(-1, 16), faces.astype("<u4")


def lattice(rows, columns, closed=False):
    """Triangles between rows of points. They look to the side from which the
    columns run to the right and the rows upwards."""
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(columns if closed else columns - 1), indexing="ij")
    k = (j + 1) % columns
    a, b, c, d = i * columns + j, i * columns + k, (i + 1) * columns + k, (i + 1) * columns + j
    return np.stack([a, b, c, a, c, d], axis=-1).reshape(-1, 3)


def tubes(path, radius, up, which, start=0.0, sides=4, flat=1.0, tint=1.0, rough=1.0, wide=1):
    """Stalks along paths (count, rings, 3). With three sides only the half
    that looks up is there, for a stalk that lies on others. which is the stalk
    of the chart and start the place on it, in metres. wide of them lie side by
    side on it."""
    count, rings, _ = path.shape
    ahead = unit(np.gradient(path, axis=1))
    up = np.broadcast_to(up, path.shape)
    side = unit(np.cross(ahead, up))
    up = np.cross(side, ahead)
    open_ = sides == 3
    angle = np.array([0, np.pi / 2, np.pi]) if open_ else np.arange(sides) * TAU / sides
    a, b = np.cos(angle), np.sin(angle)
    flat = np.broadcast_to(flat, (count,))[:, None, None, None]
    radius = np.broadcast_to(radius, (count, rings))[..., None, None]
    n = a[:, None] * side[:, :, None] * flat + b[:, None] * up[:, :, None]
    p = path[:, :, None] + radius * (a[:, None] * side[:, :, None] + flat * b[:, None] * up[:, :, None])
    run = np.concatenate(
        [np.zeros((count, 1)), np.cumsum(np.linalg.norm(np.diff(path, axis=1), axis=2), axis=1)], axis=1
    )
    u = (np.broadcast_to(start, (count,))[:, None] + run) / RUN
    v = np.arange(3) / 2 if open_ else to_and_fro(np.arange(sides) / sides, 0.5)
    row = (np.asarray(which) % (STALKS - wide + 1))[:, None, None] * EACH + 0.5 + v * (wide * EACH - 1)
    uv = np.stack(np.broadcast_arrays(u[..., None], row / HIGH), axis=-1)
    tint = np.asarray(tint, dtype=float)
    tint = tint.reshape(count, 1, 1, -1) if tint.ndim else tint
    rough = np.asarray(rough, dtype=float)
    rough = rough.reshape(count, 1, 1) if rough.ndim else rough
    shape = (count, rings * len(angle), 16)
    return many(surface(p, n, uv, tint, rough).reshape(shape), lattice(rings, len(angle), not open_)[:, [0, 2, 1]])


def caps(at, out, side, radius, which, tint=1.0):
    """The cut ends of stalks."""
    out, side = unit(out), unit(side - (side * unit(out)).sum(axis=-1, keepdims=True) * unit(out))
    up = np.cross(out, side)
    angle = (np.arange(4) + 0.5) * TAU / 4
    a, b = np.cos(angle), np.sin(angle)
    p = at[:, None] + np.asarray(radius)[:, None, None] * (a[:, None] * side[:, None] + b[:, None] * up[:, None])
    uv = on(END, np.asarray(which)[:, None], 0.5 + 0.47 * a, 0.5 + 0.47 * b)
    tint = np.broadcast_to(np.asarray(tint, dtype=float).reshape(-1, 1, 1), (len(at), 4, 1))
    return many(surface(p, np.broadcast_to(out[:, None], p.shape), uv, tint), np.array([[0, 1, 2], [0, 2, 3]]))


def scales(foot, tip, out, wide, field, which, tint=1.0, rough=1.0, belly=0.45, keel=0.35):
    """Husks, chaff: a kite with a keel from foot to tip."""
    way = tip - foot
    ahead = unit(way)
    side = unit(np.cross(ahead, out))
    out = np.cross(side, ahead)
    wide = np.broadcast_to(wide, foot.shape[:-1])[..., None]
    middle = foot + belly * way - keel * wide * out
    p = np.stack([foot, middle + wide * side, tip, middle - wide * side], axis=-2)
    n = np.stack([out - 0.45 * ahead, 0.62 * out + side, out + 0.35 * ahead, 0.62 * out - side], axis=-2)
    u, v = np.array([0, belly, 1, belly]), np.array([0.5, 1, 0.5, 0])
    uv = on(field, np.asarray(which)[..., None], u, v)
    tint = np.asarray(tint, dtype=float)
    tint = np.broadcast_to(tint[..., None, None] if tint.ndim else tint, (*p.shape[:-1], 1))
    rough = np.broadcast_to(np.asarray(rough, dtype=float), foot.shape[:-1])[..., None]
    v = surface(p, n, uv, tint, rough)
    return many(v.reshape(-1, 4, 16), np.array([[0, 1, 2], [0, 2, 3]]))


def crowns(foot, ahead, out, long, wide, three, which, tint=1.0):
    """Spikelets: a hollow shell round the axis of the ear that ends in three
    tips or in two."""
    ahead = unit(ahead)
    side = unit(np.cross(ahead, out))
    out = np.cross(side, ahead)
    if three:
        form = [
            (0, 0, 0), (0.44, -1, 0), (0.46, -0.44, 0.74), (0.46, 0.44, 0.74), (0.44, 1, 0), (0.93, -0.86, 0.10),
            (1.0, 0, 0.62), (0.93, 0.86, 0.10)
        ]
        look = [
            (-0.7, 0, 1), (0, -1, 0.15), (0, -0.40, 1), (0, 0.40, 1), (0, 1, 0.15), (0.5, -0.8, 0.4), (0.6, 0, 1),
            (0.5, 0.8, 0.4)
        ]
        place = [
            (0, 0.5), (0.44, 0.03), (0.46, 0.32), (0.46, 0.68), (0.44, 0.97), (0.96, 0.17), (1.0, 0.5), (0.96, 0.83)
        ]
        faces = [(0, 1, 2), (0, 2, 3), (0, 3, 4), (1, 5, 2), (2, 6, 3), (3, 7, 4)]
    else:
        form = [(0, 0, 0), (0.46, -1, 0), (0.48, 0, 0.78), (0.46, 1, 0), (0.95, -0.70, 0.20), (0.95, 0.70, 0.20)]
        look = [(-0.7, 0, 1), (0, -1, 0.2), (0, 0, 1), (0, 1, 0.2), (0.5, -0.7, 0.6), (0.5, 0.7, 0.6)]
        place = [(0, 0.5), (0.44, 0.03), (0.46, 0.5), (0.44, 0.97), (0.96, 0.17), (0.96, 0.83)]
        faces = [(0, 1, 2), (0, 2, 3), (1, 4, 2), (2, 5, 3)]
    form, look, place = (np.array(v, dtype=float) for v in (form, look, place))
    axes = np.stack([ahead, side, out], axis=1)
    size = np.stack([long, wide, wide], axis=1)
    p = foot[:, None] + np.einsum("kj,cj,cjx->ckx", form, size, axes)
    n = np.einsum("kj,cjx->ckx", look, axes)
    uv = on(HUSK, (np.asarray(which) % 4)[:, None], *place.T)
    tint = np.broadcast_to(np.asarray(tint, dtype=float).reshape(-1, 1, 1), (len(foot), len(form), 1))
    return many(surface(p, n, uv, tint), np.array(faces))


def bristles(foot, tip, out, wide):
    """The beard of an ear: two narrow faces that meet in an edge."""
    ahead = unit(tip - foot)
    side = unit(np.cross(ahead, out))
    out = np.cross(side, ahead)
    p = np.stack([foot - wide * side, foot + 0.8 * wide * out, foot + wide * side, tip], axis=-2)
    n = np.stack([out - side, out, out + side, out], axis=-2)
    uv = np.broadcast_to(
        np.stack([np.array([0.60, 0.60, 0.60, 0.70]), (np.array([2, 6, 10, 6]) + 0.5) / HIGH], axis=-1),
        (*p.shape[:-1], 2)
    )
    v = surface(p, n, uv, 0.95)
    return many(v.reshape(-1, 4, 16), np.array([[0, 1, 3], [1, 2, 3]]))


def ears(rng, foot, ahead, face, long, places, husks=3, beard=None, tint=1.0, kept=1.0, open_=0.0, curve=0.0, rings=3):
    """Ears of wheat. face is the way from which one sees both rows, places the
    number of spikelets and husks how many tips each has, 2 or 3. beard is the
    length of it for every ear, kept the share of husks that are left, open_ how
    far they stand out, and curve how far the tip lies beside the way ahead."""
    count = len(foot)
    ahead = unit(ahead)
    across = unit(np.cross(ahead, face))  # the two rows lie on both sides
    face = np.cross(across, ahead)
    t = (np.arange(places) + 0.3) / places
    row = np.where(np.arange(places) % 2, 1.0, -1.0)
    long = np.broadcast_to(long, (count,))
    bend = np.broadcast_to(curve, (count, 3))[:, None]
    middle = foot[:, None] + ahead[:, None] * (t * long[:, None])[..., None] + bend * (t**2)[None, :, None]
    local = unit(ahead[:, None] + bend * 2 * t[None, :, None] / long[:, None, None])
    size = np.interp(t, [0, 0.12, 0.35, 0.75, 1], [0.70, 0.92, 1.0, 0.90, 0.66]) * long[:, None] / 0.082
    outward = across[:, None] * row[None, :, None]
    lean = 0.22 + open_ + rng.normal(0, 0.045, (count, places))
    way = local * np.cos(lean)[..., None] + outward * np.sin(lean)[..., None] + rng.normal(0, 0.05, (count, places, 3))
    base = tint * rng.uniform(0.84, 1.10, (count, 1)) if np.ndim(tint) == 0 else np.asarray(tint)[:, None]
    there = rng.random(size.shape) < kept
    size, way = size[there], way[there]
    at, out = (middle + 0.0006 * outward)[there], np.broadcast_to(outward, (count, places, 3))[there]
    n = len(at)
    reach = 0.0130 * size * rng.uniform(0.92, 1.10, n)
    shade = np.broadcast_to(base, (count, places))[there] * rng.uniform(0.90, 1.08, n)
    parts = [
        crowns(
            at, way, out, reach, 0.0040 * size * rng.uniform(0.92, 1.08, n), husks == 3, rng.integers(4, size=n), shade
        )
    ]
    if beard is not None:
        long_ = np.broadcast_to(np.asarray(beard)[:, None], (count, places))[there]
        has = long_ > 0
        tip = at + unit(way) * (0.95 * reach)[:, None]
        far = unit(way) + 0.10 * rng.normal(0, 1, (n, 3)) + 0.12 * out
        far = unit(far) * (long_ * rng.uniform(0.75, 1.1, n))[:, None]
        if has.any():
            parts.append(bristles(tip[has], (tip + far)[has], out[has], 0.00034))
    # The stalk goes on through the ear and shows where husks are missing.
    t = np.linspace(0, 0.97, rings)
    path = foot[:, None] + ahead[:, None] * (t * long[:, None])[..., None] + bend * (t**2)[None, :, None]
    thick = 0.0011 if kept > 0.9 else 0.0009
    parts.append(tubes(path, thick, face[:, None], rng.integers(STALKS, size=count), 0.6, sides=3, tint=0.9))
    return parts


def far_ears(rng, foot, ahead, out, long, tint=1.0, wide=0.0052):
    """Ears in the shadow of others: a narrow leaf with a keel, which carries
    the picture of many. wide is half its width."""
    count = len(foot)
    ahead = unit(ahead)
    side = unit(np.cross(ahead, out))
    out = np.cross(side, ahead)
    form = np.array(
        [
            (0, 0, 0), (0.28, -1, 0), (0.30, 0, 0.9), (0.28, 1, 0), (0.70, -0.92, 0), (0.72, 0, 0.9), (0.70, 0.92, 0),
            (1, 0, 0.2)
        ]
    )
    look = np.array(
        [(-0.5, 0, 1), (0, -1, 0.5), (0, 0, 1), (0, 1, 0.5), (0, -1, 0.5), (0, 0, 1), (0, 1, 0.5), (0.6, 0, 1)]
    )
    size = np.stack([long, np.full(count, wide), np.full(count, wide)], axis=1)
    axes = np.stack([ahead, side, out], axis=1)
    p = foot[:, None] + np.einsum("kj,cj,cjx->ckx", form, size, axes)
    n = np.einsum("kj,cjx->ckx", look, axes)
    across = rng.uniform(0, 0.12, count)[:, None] + 0.0080 * form[:, 1]
    uv = on_mat(rng.uniform(0, 1, count)[:, None] + long[:, None] * form[:, 0], across, HEADS, HEAD_PITCH)
    shade = np.broadcast_to((tint * rng.uniform(0.80, 1.10, count))[:, None, None], (count, 8, 1))
    faces = np.array([[0, 1, 2], [0, 2, 3], [1, 4, 2], [4, 5, 2], [2, 5, 3], [5, 6, 3], [4, 7, 5], [5, 7, 6]])
    return many(surface(p, n, uv, shade), faces)


def grains(rng, at, up, turn, size=1.0, tint=1.0, soft=0.0, plain=False):
    """Grains that lie on something, without the side below. soft turns their
    sides to the light, for those that lie among others. Of a plain one no more
    than the back stands out."""
    count = len(at)
    up = unit(up)
    ahead = np.stack([np.cos(turn), np.sin(turn), np.zeros(count)], axis=1)
    side = unit(np.cross(up, ahead))
    ahead = np.cross(side, up)
    form = np.array(
        [
            (-1, 0, 0), (-0.48, -0.88, 0.05), (0.42, -0.94, 0.05), (1, 0, 0), (0.42, 0.94, 0.05), (-0.48, 0.88, 0.05),
            (-0.42, 0, 0.98), (0.40, 0, 1.0)
        ]
    )
    look = np.array(
        [
            (-1, 0, 0.35), (-0.5, -0.9, 0.35), (0.4, -0.95, 0.35), (1, 0, 0.35), (0.4, 0.95, 0.35), (-0.5, 0.9, 0.35),
            (-0.35, 0, 1), (0.35, 0, 1)
        ]
    )
    faces = np.array([[0, 1, 6], [1, 2, 7], [1, 7, 6], [2, 3, 7], [3, 4, 7], [4, 5, 6], [4, 6, 7], [5, 0, 6]])
    if plain:
        form = np.array([(-1, 0, 0), (0, -0.92, 0), (1, 0, 0), (0, 0.92, 0), (0, 0, 1.0)])
        look = np.array([(-1, 0, 0.5), (0, -1, 0.5), (1, 0, 0.5), (0, 1, 0.5), (0, 0, 1)])
        faces = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    look = look + [0, 0, soft]
    size = np.broadcast_to(size, (count,))[:, None] * np.stack(
        [rng.uniform(0.0029, 0.0035, count), rng.uniform(0.0015, 0.0018, count), rng.uniform(0.0014, 0.0019, count)],
        axis=1
    )
    axes = np.stack([ahead, side, up], axis=1)
    p = at[:, None] + np.einsum("kj,cj,cjx->ckx", form, size, axes)
    n = np.einsum("kj,cjx->ckx", look, axes)
    uv = on(GRAIN, rng.integers(4, size=count)[:, None], 0.5 + 0.48 * form[:, 0], 0.5 + 0.48 * form[:, 1])
    tint = np.broadcast_to(np.asarray(tint, dtype=float).reshape(-1, 1, 1), (count, len(form), 1))
    return many(surface(p, n, uv, tint), faces)


def blades(rng, path, out, wide, tint=1.0):
    """Dry leaves along paths, folded a little along their middle."""
    count, rings, _ = path.shape
    ahead = unit(np.gradient(path, axis=1))
    out = np.broadcast_to(out, path.shape)
    side = unit(np.cross(ahead, out))
    out = np.cross(side, ahead)
    t = np.linspace(0, 1, rings)
    half = np.broadcast_to(wide, (count,))[:, None] * np.interp(t, [0, 0.2, 0.6, 1], [0.6, 1, 0.8, 0.08])
    curl = rng.normal(0, 0.9, (count, 1)) + rng.normal(0, 0.8, (count, 1)) * t
    side, out = (np.cos(curl)[..., None] * side + np.sin(curl)[..., None] * out,
                 np.cos(curl)[..., None] * out - np.sin(curl)[..., None] * side)  # fmt: skip
    fold = 0.45 * half
    p = np.stack(
        [
            path - half[..., None] * side + fold[..., None] * out, path,
            path + half[..., None] * side + fold[..., None] * out
        ], axis=2
    )
    n = np.stack([out + 0.5 * side, out, out - 0.5 * side], axis=2)
    uv = on(LEAF, rng.integers(8, size=count)[:, None, None], t[:, None], np.array([0.0, 0.5, 1.0]))
    tint = np.broadcast_to(np.asarray(tint, dtype=float).reshape(-1, 1, 1, 1), (count, rings, 3, 1))
    return many(surface(p, n, uv, tint).reshape(count, 3 * rings, 16), lattice(rings, 3))


def packed(vertices, triangles):
    """No more digits than anybody could see: 0.1 mm, and two degrees."""
    digits = np.array([13] * 3 + [5] + [5] * 3 + [10] + [5] * 3 + [10] + [11, 10] + [10] * 2)
    return np.round(vertices * 2.0**digits) / 2.0**digits, triangles


def count(parts):
    return sum(len(faces) for _, faces in parts)
