"""Oak that was hewn with an axe and has stood in the rain for years, and iron on it.

Stock is one piece of timber on a lattice of lines. Whole cells are taken away
for grooves and holes, so that the skin is always closed. Then its points
move: edges wear round, the axe leaves its cuts and checks open along the
grain. The wood of the chart is that of the yard gates, from holding_wood.py.
Beside it on the same chart lie the end of a beam and forged iron, because one
object is cheapest with one chart. Lengths are in metres.
"""
import numpy as np

import objects
from holding_build_maps import Field
from holding_wood import hardwood

TAU = 2 * np.pi
SIZE = 1024  # texels of the chart, each way
GRAIN, ROW = 1.54, 0.00025  # along the grain it repeats after this, and one row across it
WOOD = 392  # the row in the middle of the wood
END, END_PITCH = (108, 904), 0.0008  # the middle of a cut end, and one texel of it
IRON, IRON_PITCH, IRON_FIELD = (240, 806), 0.0006, (0.384, 0.096)
RUBBED, RUBBED_PITCH = (240, 992), (0.0008, 0.0024)  # wood that skin has made smooth, along and across
WAYS = ("+x", "-x", "+y", "-y", "+z", "-z")


def ease(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    a = np.asarray(a, dtype=float)
    return a + (np.asarray(b, dtype=float) - a) * np.asarray(t, dtype=float)[..., None]


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def lines(*spans):
    """Places on one axis: each span is (from, to, about this far apart)."""
    parts = [np.linspace(a, b, max(1, round((b - a) / step)) + 1) for a, b, step in spans]
    return np.unique(np.round(np.concatenate(parts), 6))


class Timber(Field):
    """Wood without its few long scratches, which would show that the chart repeats."""

    def cuts(self, *_):
        return 0.0


class Stock:
    def __init__(self, x, y, z, gone=()):
        """gone holds the boxes that are cut away, as two corners each. Their
        sides have to lie on lines."""
        axes = [np.asarray(v, dtype=float) for v in (x, y, z)]
        middle = np.stack(np.meshgrid(*(0.5 * (v[1:] + v[:-1]) for v in axes), indexing="ij"), axis=-1)
        solid = np.ones(middle.shape[:3], dtype=bool)
        for low, high in gone:
            solid &= ~((middle > low) & (middle < high)).all(axis=-1)
        full = np.pad(solid, 1)
        faces, ways = [], []
        for way in range(6):
            axis, sign = way // 2, 1 - 2 * (way % 2)
            cell = np.argwhere((full & ~np.roll(full, -sign, axis))[1:-1, 1:-1, 1:-1])
            cell[:, axis] += sign > 0
            a, b = np.eye(3, dtype=int)[[(axis + 1) % 3, (axis + 2) % 3]]
            faces.append(np.stack([cell, cell + a, cell + a + b, cell + b][::sign], axis=1))
            ways.append(np.full(len(cell), way))
        corners = np.concatenate(faces)
        size = [len(v) for v in axes]
        used, quads = np.unique(np.ravel_multi_index(corners.reshape(-1, 3).T, size), return_inverse=True)
        self.quads, self.ways = quads.reshape(-1, 4), np.concatenate(ways)
        at = np.unravel_index(used, size)
        self.points = np.stack([v[i] for v, i in zip(axes, at, strict=True)], axis=1)
        # Where each point lies on the lattice, and later in the uncut wood.
        self.lattice, self.grown = self.points.copy(), self.points.copy()
        ends = np.stack([self.quads, np.roll(self.quads, -1, axis=1)], axis=-1).reshape(-1, 2)
        self.edges, count = np.unique(np.sort(ends, axis=1), axis=0, return_counts=True)
        if (count != 2).any():
            raise ValueError("two parts of the timber meet in one edge only")

    def on(self, way):
        """Which points lie on a side."""
        hit = np.zeros(len(self.points), dtype=bool)
        hit[self.quads[self.ways == WAYS.index(way)]] = True
        return hit

    def normals(self):
        p = self.points[self.quads]
        flat = np.cross(p[:, 2] - p[:, 0], p[:, 3] - p[:, 1])
        total = np.zeros_like(self.points)
        np.add.at(total, self.quads, flat[:, None])
        return total / np.linalg.norm(total, axis=1, keepdims=True)

    def wear(self, rounds, share=1.0):
        """Take sharp edges off. share says how much of it each point gets."""
        a, b = self.edges.T
        count = np.bincount(self.edges.ravel(), minlength=len(self.points))[:, None]
        for _ in range(rounds):
            near = np.zeros_like(self.points)
            np.add.at(near, a, self.points[b])
            np.add.at(near, b, self.points[a])
            out = self.normals()
            low = np.minimum(((near / count - self.points) * out).sum(axis=1), 0)
            self.points += (0.6 * share * low)[:, None] * out

    def shell(self, name, place, rough=1.0, tint=1.0, sides=WAYS):
        """place(points, way) gives the chart for one side. rough and tint
        scale it at every point. Only the sides that are named are in it."""
        wanted = np.isin(self.ways, [WAYS.index(way) for way in sides])
        keys, corner = np.unique((6 * self.quads + self.ways[:, None])[wanted], return_inverse=True)
        node, way = np.divmod(keys, 6)
        quads = corner.reshape(-1, 4)
        vertices = np.zeros((len(keys), 16), dtype="<f4")
        vertices[:, :3], vertices[:, 4:7] = self.points[node], self.normals()[node]
        vertices[:, 3] = np.broadcast_to(rough, len(self.points))[node]
        vertices[:, 7], vertices[:, 14] = 0.04, -1
        vertices[:, 8:11] = np.broadcast_to(tint, (len(self.points), 3))[node]
        for k, side in enumerate(WAYS):
            if (way == k).any():
                vertices[way == k, 12:14] = place(self.grown[node[way == k]], side)
        # The shorter way across a face folds it as the surface does.
        p = vertices[quads, :3]
        long = np.linalg.norm(p[:, 2] - p[:, 0], axis=1) > np.linalg.norm(p[:, 3] - p[:, 1], axis=1)
        quads[long] = np.roll(quads[long], 1, axis=1)
        triangles = quads[:, [0, 1, 2, 0, 2, 3]].reshape(-1, 3).astype("<u4")
        if len(sides) == 6 and objects.volume(vertices, triangles) <= 0:
            raise ValueError(f"{name} is inside out")
        return vertices, triangles


def along(u, v, start=0.0, squeeze=1.0):
    """The chart for a side of the wood: metres along the grain and across it
    from the middle of the side."""
    return np.stack([(u + start) / GRAIN, (WOOD + squeeze * v / ROW) / SIZE], axis=-1)


def across(a, b):
    """The chart for a cut end, in metres from the heart of the tree."""
    return np.stack([(END[0] + a / END_PITCH) / SIZE, (END[1] + b / END_PITCH) / SIZE], axis=-1)


def rubbed(u, v):
    """The chart for the inside of a hole: metres along its rim, and across
    from the middle of the plank."""
    return np.stack([(RUBBED[0] + u / RUBBED_PITCH[0]) / SIZE, (RUBBED[1] + v / RUBBED_PITCH[1]) / SIZE], axis=-1)


def iron_at(u, v):
    """The chart for iron, inside of IRON_FIELD."""
    return np.stack([(IRON[0] + u / IRON_PITCH) / SIZE, (IRON[1] + v / IRON_PITCH) / SIZE], axis=-1)


def silver(tint, hue):
    """Oak that rain and sun have turned grey, with brown deep in the checks.
    It is greyer than the gates of the yard and somewhat lighter."""
    shade = 0.158 * np.clip(tint, 0.10, 2.0) ** 1.45
    warm = np.clip(0.45 - 0.45 * tint, -0.1, 0.4) + 0.8 * hue
    light = shade[..., None] * (1 + warm[..., None] * np.array([0.42, 0.06, -0.55])) * np.array([1.17, 1.0, 0.80])
    light = np.clip(light, 0.004, 1)
    return 255 * (1.055 * light ** (1 / 2.4) - 0.055)


def cut_end(h, w, seed=5):
    """A beam sawn or hewn across: rings about the heart, rays and checks."""
    y, x = ((np.arange(n) + 0.5 - n / 2) * END_PITCH for n in (h, w))
    x, y = np.meshgrid(x, y)
    rng = np.random.default_rng(seed)
    bend = objects.noise(seed, h, w, (40, 40))
    fine = objects.noise(seed + 1, h, w, (0.8, 0.8))
    far = np.hypot(x, 1.08 * y) + 0.0016 * bend
    angle = np.arctan2(y, x)
    years = np.cumsum(rng.uniform(0.0016, 0.0038, 90))
    year = np.interp(far, years, np.arange(90))
    porous = np.exp(-(((year % 1) / 0.22) ** 2))
    ray = np.interp(angle % TAU, np.linspace(0, TAU, 400), rng.normal(size=400))
    split = np.zeros((h, w))
    for turn, length, wide in ((0.7, 0.115, 0.0016), (2.5, 0.090, 0.0011), (4.1, 0.100, 0.0013), (5.4, 0.06, 0.0008)):
        off = (angle - turn - 0.05 * np.sin(far * 90 + turn) + np.pi) % TAU - np.pi
        near = np.exp(-((off * far / (wide * (0.4 + far / 0.08))) ** 2)) * (np.abs(off) < 1)
        split = np.maximum(split, near * (1 - ease(0.6 * length, length, far)))
    axe = objects.noise(seed + 2, h, w, (3, 34))
    tint = 0.92 + 0.10 * bend - 0.34 * porous + 0.07 * ray + 0.08 * fine + 0.05 * axe - 0.85 * split
    height = 0.00012 * axe - 0.00016 * porous - 0.0011 * split + 0.00004 * fine
    rough = 0.88 + 0.03 * fine + 0.05 * split
    return silver(tint, 0.02 * bend + 0.05 * porous), rough, height


def forged(h, w, seed=71):
    """Black from the forge, with twenty years of rust on it."""
    cloud = objects.noise(seed, h, w, (34, 26))
    blow = objects.noise(seed + 1, h, w, (15, 13))
    spot = objects.noise(seed + 2, h, w, (3.4, 2.8))
    fine = objects.noise(seed + 3, h, w, (0.8, 0.8))
    rust = ease(-0.3, 1.5, 0.55 * cloud + 0.55 * spot + 0.10 * fine)
    colour = np.array([66, 59, 54]) * (1 + 0.08 * cloud + 0.07 * fine)[:, :, None]
    colour = mix(colour, np.array([103, 66, 43]) * (1 + 0.12 * fine + 0.10 * spot)[:, :, None], 0.75 * rust)
    rough = 0.62 + 0.20 * rust + 0.04 * fine
    height = 0.00020 * blow + 0.00005 * spot * rust - 0.00010 * np.clip(-spot - 1.2, 0, 1)
    return colour, rough, height, 0.30 * (1 - rust)


def polished(h, w, seed=91):
    """Oak that necks and hands have closed and darkened. The grain runs round."""
    fibre = objects.noise(seed, h, w, (26, 0.9))
    cloud = objects.noise(seed + 1, h, w, (40, 8))
    fine = objects.noise(seed + 2, h, w, (4, 0.7))
    pore = np.clip(objects.noise(seed + 3, h, w, (9, 0.7)) - 1.5, 0, 1)
    tint = 0.80 + 0.10 * fibre + 0.10 * cloud + 0.05 * fine - 0.45 * pore
    return silver(tint, 0.10 + 0.02 * cloud), 0.52 + 0.05 * cloud + 0.10 * pore, 0.00002 * fibre - 0.00006 * pore


def mended(field, *cuts):
    """The split wood that the chart was measured from has a cut across its
    grain, which would show how often the chart repeats. The wood on both sides
    of it grows together here. Each cut goes from a row and column to another,
    and steep is how many rows down the grain runs there with every column."""
    out, wide = field.copy(), 9
    for top, start, bottom, end, steep in cuts:
        row, column = np.mgrid[top - 16 : bottom + 16, : field.shape[1]]
        off = np.round(column - start - (end - start) * (row - top) / (bottom - top)).astype(int)
        beside = np.abs(off) <= wide
        row, column, off = row[beside], column[beside], off[beside]
        left, right = (field[np.round(row - 2 * steep * d).astype(int), column - 2 * d]
                       for d in (off + wide, off - wide))  # fmt: skip
        grown = left + (right - left) * ease(-wide, wide, off)
        near = ease(top - 16, top, row) * ease(bottom + 16, bottom, row)
        out[row, column] += (grown - field[row, column]) * near
    return out


def atlas(first, seed=728):
    """The whole chart. first is the row where the wood is cut out of its tile,
    which decides which knots it has."""
    f = Timber("timber", {"timber": (1664, SIZE, 0.416, GRAIN, seed, 1)})
    cuts = (175, 42, 415, 25, -0.25), (200, 553, 470, 536, 0.45)
    height, tint, hue, rough = (mended(np.roll(field.T, 16 - first, axis=0)[:816], *cuts) for field in hardwood(f))
    pitch = (GRAIN / SIZE, ROW)
    wood = objects.chart(silver(tint, hue), rough, height, pitch)
    end = objects.chart(*cut_end(208, 224), (END_PITCH, END_PITCH))
    colour, rough, height, metal = forged(172, 800)
    iron = objects.chart(colour, rough, height, (IRON_PITCH, IRON_PITCH), metal)
    smooth = objects.chart(*polished(36, 800), RUBBED_PITCH)
    planes = [np.empty((SIZE, SIZE, 4), dtype=np.uint8) for _ in range(3)]
    for plane, a, b, c, d in zip(planes, wood, end, iron, smooth, strict=True):
        plane[:800], plane[-16:] = a[16:], a[:16]
        plane[800:-16, :224], plane[800:972, 224:], plane[972:-16, 224:] = b, c, d
    return coarse(planes)


def coarse(planes, steps=(8, 10, 24)):
    """Fewer shades than a chart could have. On rough wood nobody sees it, and
    the file gets half as large."""
    for plane, step in zip(planes, steps, strict=True):
        part = plane[:, :, :3].astype(int)
        part = 128 + step * np.round((part - 128) / step)
        plane[:, :, :3] = np.where(plane[:, :, :3] == 255, 255, np.clip(part, 0, 255))
    return planes


def packed(vertices, triangles):
    """No more digits than anybody could see: 0.03 mm, and half a degree."""
    digits = np.array([15] * 3 + [6] + [8] * 3 + [10] + [7] * 3 + [10] + [12] * 2 + [10] * 2)
    return np.round(vertices * 2.0**digits) / 2.0**digits, triangles


def rod(name, path, side, wide, thick, at=(0.0, 0.0), around=16, corner=1.0, tint=1.0, dents=0.0, seed=0):
    """Iron forged along a path. side says which way its width goes at each
    point. A corner of 1 makes it round and a small one square. dents is how
    deep the hammer has gone, and at is where on the iron of the chart it lies."""
    path = np.asarray(path, dtype=float)
    count = len(path)
    side = np.broadcast_to(np.asarray(side, dtype=float), path.shape)
    step = np.gradient(path, axis=0)
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    out = np.cross(step, side)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    side = np.cross(out, step)
    q = (np.arange(around) + 0.5) * TAU / around
    a, b = (np.sign(v) * np.abs(v) ** corner for v in (np.cos(q), np.sin(q)))
    wide, thick = (0.5 * np.broadcast_to(v, count)[:, None] for v in (wide, thick))
    blow = 1 - dents * np.clip(objects.noise(seed, count, around, (2.2, 2.6)), -0.5, 2) if dents else 1.0
    rings = path[:, None] + (wide * a * blow)[..., None] * side[:, None] + (thick * b * blow)[..., None] * out[:, None]
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    faces = np.linalg.norm(np.diff(rings, axis=1, append=rings[:, :1]), axis=2)
    round_ = np.append(0, np.cumsum(faces[faces.sum(axis=1).argmax()]))
    if at[0] + run[-1] > IRON_FIELD[0] or at[1] + round_[-1] > IRON_FIELD[1]:
        raise ValueError(f"{name} does not fit on the iron of the chart")
    u, v = np.meshgrid(at[0] + run, at[1] + round_, indexing="ij")
    return objects.shell(name, rings, iron_at(u, v), 1.0, tint)


def turned(name, place, out, profile, around=16, facets=0.0, turn=0.0, at=(0.0, 0.0), tint=1.0, chart=iron_at):
    """Something round that stands out from a face. The profile holds heights
    above the place and radii. facets leaves the blows of the hammer on it."""
    out = np.asarray(out, dtype=float)
    side = np.cross(out, [0.0, 0.0, 1.0] if abs(out[2]) < 0.5 else [1.0, 0.0, 0.0])
    up = np.cross(side, out)
    q = np.arange(around) * TAU / around
    shape = 1 + facets * np.cos(4 * q + turn) + 0.6 * facets * np.cos(3 * q - 2 * turn)
    high, far = np.array(profile, dtype=float).T[:, :, None]
    x, y = far * shape * np.cos(q), far * shape * np.sin(q)
    rings = np.asarray(place) + high[..., None] * out + x[..., None] * side + y[..., None] * up
    loop = np.append(np.arange(around), 0)
    widest = far.max() * (1 + 2 * facets)
    return objects.shell(name, rings, chart(at[0] + x[:, loop] + widest, at[1] + y[:, loop] + widest), 1.0, tint)
