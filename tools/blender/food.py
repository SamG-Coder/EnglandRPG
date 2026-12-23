"""Bread, cheese and a cup of ale, for the living village.

    blender.exe tools/blender/food.py fixtures/life

Bread and cheese are cut into their bites, one surface for each, in the order
in which they are eaten. All of them together are the whole thing, and a bite
that is gone leaves the face of the next ones. The cup is one surface and the
ale in it another. +Y is the top of bread and cheese, +Z leads from the hand to
the end that is eaten first. The cup stands along +Z.

Weights and numbers of bites stand in assets/life/things/food.json. Forms and
colours are reconstructions (R): a flat loaf of unbolted wheat as it comes from
the oven floor, half of a small pressed cheese, a cup turned from ash.
"""
from pathlib import Path
import sys

import numpy as np

import objects

TAU = 2 * np.pi
#: Texels of one chart, of one repeat of a tile in it and of what is left free
#: before that. Two tiles lie side by side, each repeated a little.
SIZE, TILE, GAP = 512, 236, 6
#: Half as wide as what a mouth takes off at once and how deep its round edge
#: is in the middle. It tears off so much more than his lips close over, and
#: his cheeks lie so far behind his lips. All in metres.
MOUTH, DEEP, LIPS, CHEEK = 0.029, 0.020, 0.011, 0.016
#: From where the hand can bring it to his mouth at first and at last, and how
#: much further he turns it then, in degrees towards the thumb. His wrist is
#: nearly straight for all of them.
SIDES, FURTHER = ((30, 80), (5, 35)), 12
#: What lies nearer to the hand than this, to either side and ahead, is the last
#: bite. His fingers hold it by the edge, for he has pushed it out by so much.
HELD, PUSHED = (0.036, 0.018), 0.024


def ramp(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Grid:
    """Places in a box, and soft unevenness over them that never repeats."""

    def __init__(self, low, high, step, seed):
        self.low, self.step = np.array(low), step
        count = np.ceil((np.array(high) - self.low) / step).astype(int) + 1
        self.axes = [self.low[i] + step * np.arange(count[i]) for i in range(3)]
        self.x, self.y, self.z = np.meshgrid(*self.axes, indexing="ij")
        self.random = np.random.default_rng(seed)

    def noise(self, size, flat=1.0):
        """Waves of about this length, so much shorter upwards."""
        shape = self.x.shape
        far = [np.fft.fftfreq(n) for n in shape[:2]] + [np.fft.rfftfreq(shape[2])]
        fx, fy, fz = np.meshgrid(*far, indexing="ij")
        soft = size / self.step / 2.5
        keep = np.exp(-2 * soft**2 * (fx**2 + (fy * flat) ** 2 + fz**2))
        white = np.fft.rfftn(self.random.normal(size=shape))
        value = np.fft.irfftn(white * keep, shape)
        return value / value.std()

    def distance(self, value):
        """A field that is nothing on the surface, turned into metres from it."""
        slope = np.sqrt(sum(d**2 for d in np.gradient(value, self.step)))
        return value / np.maximum(slope, 1e-3)

    def hollow(self, field, holes):
        """Take balls (x, y, z, radius) out of the space where a field is above nothing."""
        for *at, radius in holes:
            low, high = ([int(np.clip((at[i] - self.low[i] + side * 1.6 * radius) / self.step, 0,
                                      len(self.axes[i]) - 1)) for i in range(3)] for side in (-1, 1))  # fmt: skip
            box = tuple(slice(a, b + 2) for a, b in zip(low, high, strict=True))
            far = np.sqrt((self.x[box] - at[0]) ** 2 + (self.y[box] - at[1]) ** 2
                          + (self.z[box] - at[2]) ** 2)  # fmt: skip
            field[box] = np.minimum(field[box], far - radius)


def read(grid, field, places):
    """A field at places between the points of its grid."""
    at = (places - grid.low) / grid.step
    first = np.clip(np.floor(at).astype(int), 0, np.array(field.shape) - 2)
    t = at - first
    total = 0.0
    for corner in np.ndindex(2, 2, 2):
        share = np.prod(np.where(corner, t, 1 - t), axis=1)
        total = total + share * field[tuple((first + corner).T)]
    return total


def outwards(grid, field, places):
    slope = np.stack([read(grid, d, places) for d in np.gradient(field, grid.step)], axis=1)
    return slope / np.maximum(np.linalg.norm(slope, axis=1, keepdims=True), 1e-9)


def spread(inside, over):
    """Everything inside and its nearest neighbours, but nothing that is not in over."""
    wide = inside.copy()
    for axis in range(3):
        a, b = np.moveaxis(wide, axis, 0), np.moveaxis(inside, axis, 0)
        a[1:] |= b[:-1]
        a[:-1] |= b[1:]
    return wide & over


def crumbs(grid, label):
    """What a bite parts from the hand, or leaves hanging on a thread, goes with it."""
    at_hand = (np.abs(grid.x) < 0.02) & (grid.z > 0.005) & (grid.z < 0.02) & (np.abs(grid.y) < 0.008)
    everywhere = np.ones(label.shape, dtype=bool)
    # What is loose before the first bite is not there at all.
    for k in range(-1, label.max()):
        rest = label > k
        firm = rest & ~spread((label >= 0) & ~rest, everywhere)
        reach, count = at_hand & firm, 0
        while reach.sum() > count:
            count = reach.sum()
            reach = spread(reach, firm)
        for _ in range(3):
            reach = spread(reach, rest)
        label[rest & ~reach] = k


def cut(grid, solid, bites):
    """The skin of every bite.

    solid is below nothing inside the whole thing, and each of the bites inside
    of what that bite takes away. What none of them takes is the last one. The
    face between two of them belongs to the later one. For each bite this
    returns places, normals, the number of the bite that uncovers them or -1
    for the outside, and faces of four corners.
    """
    last = len(bites)
    label = np.where(solid < 0, last, -1)
    for k in reversed(range(last)):
        label[(solid < 0) & (bites[k] < 0)] = k
    crumbs(grid, label)
    fields = np.stack([*bites, solid])
    shape = np.array(label.shape)
    total, count = np.zeros((*(shape - 1), 3)), np.zeros(shape - 1)
    found = []
    for axis in range(3):
        near = tuple(slice(0, -1) if i == axis else slice(None) for i in range(3))
        far = tuple(slice(1, None) if i == axis else slice(None) for i in range(3))
        a, b = label[near], label[far]
        at = np.argwhere(a != b)
        at = at[np.all((at >= 1) & (at < shape - 2), axis=1)]
        ahead = at + np.eye(3, dtype=int)[axis]
        la, lb = label[tuple(at.T)], label[tuple(ahead.T)]
        air = (la < 0) | (lb < 0)
        # The outside is the last field, the border of a bite its own.
        which = np.where(air, last, np.minimum(la, lb))
        va, vb = fields[(which, *at.T)], fields[(which, *ahead.T)]
        t = np.clip(va / np.where(va == vb, 1, va - vb), 0, 1)
        place = grid.low + grid.step * (at + t[:, None] * np.eye(3)[axis])
        others = [i for i in range(3) if i != axis]
        ring = []
        for du, dv in ((1, 1), (0, 1), (0, 0), (1, 0)):
            cell = at.copy()
            cell[:, others[0]] -= du
            cell[:, others[1]] -= dv
            np.add.at(total, tuple(cell.T), place)
            np.add.at(count, tuple(cell.T), 1)
            ring.append(np.ravel_multi_index(tuple(cell.T), shape - 1))
        # The corners run round +axis, but for y, where the others change places.
        ring = np.stack(ring if axis != 1 else ring[::-1], axis=1)
        found.append((ring, la, lb, np.where(air, -1, np.minimum(la, lb))))
    places = (total / np.maximum(count, 1)[..., None]).reshape(-1, 3)
    skins = []
    for k in range(last + 1):
        rings, by = [], []
        for ring, la, lb, cause in found:
            for own, other, way in ((la, lb, 1), (lb, la, -1)):
                mine = (own == k) & (other < k)
                rings.append(ring[mine][:, ::way])
                by.append(cause[mine])
        rings, by = np.vstack(rings), np.concatenate(by)
        key, index = np.unique(rings * (last + 2) + (by + 1)[:, None], return_inverse=True)
        cell, cause = key // (last + 2), key % (last + 2) - 1
        at = places[cell]
        normal = outwards(grid, solid, at)
        for m in range(last):
            these = cause == m
            if these.any():
                normal[these] = -outwards(grid, bites[m], at[these])
        faces = index.reshape(-1, 4)
        skins.append((at, upright(at, normal, faces), cause, faces))
    return skins


def upright(at, normal, faces):
    """Where a thin edge has a normal that looks into the thing, the faces say which way is out."""
    a, b, c, d = (at[faces[:, i]] for i in range(4))
    flat = np.cross(c - a, d - b)
    out = np.zeros_like(at)
    for i in range(4):
        np.add.at(out, faces[:, i], flat)
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-12)
    along = np.sum(out * normal, axis=1, keepdims=True)
    normal = normal + out * np.maximum(0.35 - along, 0)
    return normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)


def dress(skin, repeats, look):
    """Vertices and triangles of one bite.

    The map lies flat on whichever side a face looks to. repeats are the metres
    in one tile, outside and inside. look returns tint and roughness of places.
    """
    at, normal, cause, faces = skin
    side = np.abs(normal[faces].sum(axis=1)).argmax(axis=1)
    inner = (cause[faces[:, 0]] >= 0).astype(int)
    size = np.array(repeats)[inner]
    plane = np.array([[2, 1], [0, 2], [0, 1]])[side]
    flat = np.take_along_axis(at[faces], plane[:, None, :].repeat(4, axis=1), axis=2)
    flat = flat / size[:, None, None]
    # A tile repeats only a little to the right, so every face begins in the first.
    begin = np.floor(flat[:, :, 0].min(axis=1)).astype(int)
    corner = np.stack([faces, *(np.repeat(v[:, None], 4, axis=1) for v in (side, begin))], axis=2)
    unique, index = np.unique(corner.reshape(-1, 3), axis=0, return_inverse=True)
    uv = np.empty((len(unique), 2))
    uv[index.ravel()] = np.dstack([
        (SIZE / 2 * inner[:, None] + GAP + TILE * (flat[:, :, 0] - begin[:, None])) / SIZE,
        flat[:, :, 1],
    ]).reshape(-1, 2)  # fmt: skip
    index = index.reshape(-1, 4)
    own = unique[:, 0]
    p = at[own]
    tint, rough = look(p, normal[own], cause[own] >= 0)
    vertices = np.zeros((len(p), 16), dtype="<f4")
    vertices[:, :3] = np.round(p * 2**14) / 2**14
    vertices[:, 3] = np.round(rough * 16) / 16
    vertices[:, 4:7] = np.round(normal[own] * 64) / 64
    vertices[:, 7] = 0.04
    vertices[:, 8:11] = np.round(tint * 32) / 32
    vertices[:, 12:14] = np.round(uv * 1024) / 1024
    vertices[:, 14] = -1
    corners = p[index]
    short = (np.linalg.norm(corners[:, 0] - corners[:, 2], axis=1)
             < np.linalg.norm(corners[:, 1] - corners[:, 3], axis=1))  # fmt: skip
    split = np.where(short[:, None], [[0, 1, 2, 0, 2, 3]], [[0, 1, 3, 1, 2, 3]])
    triangles = np.take_along_axis(index, split, axis=1).reshape(-1, 3)
    return vertices, triangles.astype("<u4")


def tiles(outer, inner):
    """One chart from two tiles, each (colour, roughness, height, metres)."""
    column = (np.arange(SIZE // 2) - GAP) % TILE
    halves = []
    for colour, rough, height, size in (outer, inner):
        planes = objects.chart(colour, rough, height, (size / TILE, size / SIZE))
        halves.append([plane[:, column] for plane in planes])
    planes = [np.hstack(pair) for pair in zip(*halves, strict=True)]
    # Fine steps are lost on nobody and make the file smaller.
    for plane, step in zip(planes, (3, 4, 8), strict=True):
        plane[:, :, :3] = np.clip(np.round(plane[:, :, :3] / step) * step, 0, 255)
    return planes


def grain(seed, size, flat=1.0):
    """Noise on a tile. A texel is less high than wide."""
    return objects.noise(seed, SIZE, TILE, (size, size * flat * SIZE / TILE))


def scatter(seed, count, sizes, flat=1.0):
    """Specks on a tile, one in the middle of each and nothing outside."""
    random = np.random.default_rng(seed)
    field = np.zeros((SIZE, TILE))
    for _ in range(count):
        at = random.uniform(0, 1, 2) * (SIZE, TILE)
        size = random.uniform(*sizes)
        turn = random.uniform(0, np.pi)
        wide, high = (int(np.ceil(size * n / TILE)) + 1 for n in (TILE, SIZE))
        v, u = np.mgrid[-high : high + 1, -wide : wide + 1].astype(float)
        v *= TILE / SIZE
        a, b = u * np.cos(turn) + v * np.sin(turn), v * np.cos(turn) - u * np.sin(turn)
        speck = np.clip(1.3 * (1 - np.sqrt(a**2 + (b / flat) ** 2) / size), 0, 1)
        rows = (np.arange(-high, high + 1) + int(at[0])) % SIZE
        columns = (np.arange(-wide, wide + 1) + int(at[1])) % TILE
        box = np.ix_(rows, columns)
        field[box] = np.maximum(field[box], speck)
    return field


def plan(inside, count, hand):
    """The bites of something flat, always where most of it is before the hand.

    inside says of places (x, z) whether they belong to it. Returns for each
    bite but the last the middle between the ends of its round edge, and the
    way from the hand to it.
    """
    step = 0.0012
    x, z = np.meshgrid(np.arange(-0.13, 0.13, step), np.arange(-0.01, 0.24, step), indexing="ij")
    whole = np.column_stack([x[inside(x, z)], z[inside(x, z)]])
    held = (np.abs(whole[:, 0]) < HELD[0]) & (whole[:, 1] < HELD[1])
    left, kept = whole[~held], whole[held]
    found, sizes = [], []
    for k in range(count - 1):
        share = len(left) // (count - 1 - k)
        turn = [a + (b - a) * k / (count - 2) for a, b in zip(*SIDES, strict=True)]
        best = -9.0
        for side in np.radians(np.linspace(*turn, 10)):
            way = np.array([np.sin(side), np.cos(side)])
            along, aside = left @ way, left @ (way[1], -way[0])
            for middle in np.arange(aside.min() + 0.012, aside.max() - 0.012, 0.004):
                far = np.abs(aside - middle)
                edge = DEEP * np.sqrt(np.maximum(1 - (far / MOUTH) ** 2, 0))
                # How deep each place lies in front of the round edge of a bite.
                front = np.sort((along + edge)[far < MOUTH])[::-1]
                if not len(front):
                    continue
                # He does not bite where he holds it.
                off = np.abs(kept @ (way[1], -way[0]) - middle)
                reach = kept @ way + DEEP * np.sqrt(np.maximum(1 - (off / MOUTH) ** 2, 0))
                deep = max(front[min(share, len(front) - 1)], reach[off < MOUTH].max(initial=-1.0))
                good = deep - hand @ way - 0.05 * max(1 - (front > deep).sum() / share, 0)
                # And his cheeks have to pass what lies beside it.
                beside = along[(far >= MOUTH) & (far < 0.075)].max(initial=-1.0)
                good -= 4 * max(beside - (deep - DEEP + LIPS + CHEEK), 0)
                if good > best:
                    best, taken = good, (far < MOUTH) & (along + edge > deep)
                    bite = (middle * np.array([way[1], -way[0]]) + deep * way, way)
        found.append(bite)
        sizes.append(taken.sum())
        left = left[~taken]
    print("bites of", np.round(np.array([*sizes, len(left) + len(kept)]) * step**2 * 1e4, 1), "cm2")
    return found


def bitten(grid, bites, top, tear, teeth):
    """What each bite takes away, torn in the middle and cut by teeth at both crusts.

    top is the height of the upper side over the middle of each bite.
    """
    fields = []
    for (at, way), high in zip(bites, top, strict=True):
        x, z = grid.x - at[0], grid.z - at[1]
        along, aside = x * way[0] + z * way[1], x * way[1] - z * way[0]
        # The edge is half an ellipse. Before it he takes everything.
        near, wide = np.minimum(along, 0) / DEEP, aside / MOUTH
        out = np.hypot(near, wide)
        far = out * (out - 1) / np.maximum(np.hypot(near / DEEP, wide / MOUTH), 1e-6)
        round_ = np.arctan2(wide, -near) * 0.5 * (MOUTH + DEEP)
        upper = np.clip(grid.y / high, -1, 1)
        # Front teeth are 8 mm wide above and 5 mm below.
        mark = np.where(upper > 0, np.cos(TAU * round_ / 0.0082), np.cos(TAU * round_ / 0.0054))
        edge = teeth * mark * np.abs(upper) ** 1.5 - 0.0022 * (1 - upper**2)
        rough = tear * (grid.noise(0.011) + 0.45 * grid.noise(0.0045))
        fields.append(far - edge - rough - 0.12 * np.maximum(along, 0))
    return fields


def in_bites(pieces, planes):
    """The first of them brings the chart of all."""
    return [("other", None if i else planes, [piece]) for i, piece in enumerate(pieces)]


def meet(bites, height, fingers):
    """Where his lips are when they close on each bite, from which side he comes
    and how far he has pushed it out of his hand by then.

    fingers is how far from the hand they reach over it at first.
    """
    print("    // x, y and z in millimetres, degrees, and the share of the way out")
    out = 0.0
    for at, way in bites:
        x, z = at - (DEEP - LIPS) * way
        if abs(x) < HELD[0] + 0.012:
            out = max(out, min((fingers + 0.014 - z) / PUSHED, 1))
        side = np.degrees(np.arctan2(way[0], way[1])) + FURTHER
        print(f"    [{1000 * x:.0f}., {1000 * height(x, z):.0f}., {1000 * z:.0f}., {side:.0f}., {out:.2f}],")


def weigh(grid, solid, density):
    inside = np.clip(0.5 - solid / grid.step, 0, 1).sum() * grid.step**3
    print(f"{inside * 1e6:.0f} cm3, {inside * density:.3f} kg")


# Bread

#: Half as wide as it is long, in metres, and its height above and below the rim.
ROUND, ABOVE, BELOW = 0.090, 0.038, 0.021
LOAF = 620


def loaf_edge(x, z):
    """How far out a place lies, one at the rim. No loaf is quite round."""
    turn = np.arctan2(x, z - ROUND)
    rim = 1 + 0.018 * np.cos(2 * turn + 0.6) + 0.014 * np.cos(3 * turn + 2) + 0.008 * np.cos(5 * turn)
    return np.hypot(x, z - ROUND) / (ROUND * rim)


def loaf_height(x, z):
    q = np.minimum(loaf_edge(x, z), 1)
    return 0.5 * (ABOVE * (1 - q**2.4) ** 0.5 - BELOW * (1 - q**4) ** (1 / 3))


def burst(grid):
    """Metres to the nearest crack in the upper crust, and how wide it is there."""
    lines = [
        [(-0.078, 0.082), (-0.052, 0.071), (-0.028, 0.078), (-0.004, 0.090), (0.020, 0.088),
         (0.045, 0.101), (0.074, 0.112)],
        [(-0.004, 0.090), (-0.012, 0.113), (-0.006, 0.136), (-0.017, 0.160), (-0.015, 0.177)],
        [(0.020, 0.088), (0.030, 0.066), (0.026, 0.043), (0.038, 0.022)],
        [(-0.052, 0.071), (-0.056, 0.049), (-0.046, 0.030)],
        [(0.045, 0.101), (0.050, 0.124), (0.044, 0.148)],
    ]  # fmt: skip
    wide = [0.0058, 0.0046, 0.0042, 0.0028, 0.0030]
    x = grid.x[:, 0, :] + 0.0022 * np.sin(grid.z[:, 0, :] * 610) + 0.0012 * np.sin(grid.z[:, 0, :] * 1490 + 1)
    z = grid.z[:, 0, :] + 0.0022 * np.sin(grid.x[:, 0, :] * 550 + 2) + 0.0012 * np.sin(grid.x[:, 0, :] * 1610)
    best = np.full(x.shape, 9.0)
    for line, half in zip(lines, wide, strict=True):
        line = np.array(line)
        length = len(line) - 1
        for i in range(length):
            a, d = line[i], line[i + 1] - line[i]
            t = np.clip(((x - a[0]) * d[0] + (z - a[1]) * d[1]) / (d @ d), 0, 1)
            far = np.hypot(x - a[0] - t * d[0], z - a[1] - t * d[1])
            # Every crack runs out at its ends.
            along = (i + t) / length
            best = np.minimum(best, far / (half * (0.25 + 0.75 * np.sin(np.pi * (0.12 + 0.8 * along)))))
    return best[:, None, :]


def loaf(dest):
    grid = Grid((-0.108, -0.028, -0.010), (0.108, 0.046, 0.202), 0.0020, 1368)
    q = loaf_edge(grid.x, grid.z)
    up = grid.y > 0
    form = np.where(up, q**2.4 + (np.abs(grid.y) / ABOVE) ** 2, q**4 + (np.abs(grid.y) / BELOW) ** 3)
    solid = grid.distance(form - 1)
    crack = burst(grid)
    high = ramp(0.004, 0.016, grid.y)
    rugged = grid.noise(0.004)
    deep = 0.0062 * (1 - ramp(0.45, 1.05, crack + 0.13 * rugged)) * high
    lip = 0.0011 * np.exp(-(((crack - 1.35) / 0.4) ** 2)) * high
    solid += deep * (1 + 0.16 * rugged) - lip + 0.0009 * grid.noise(0.030) + 0.00032 * grid.noise(0.007)
    weigh(grid, solid, LOAF)
    bites = plan(lambda x, z: loaf_edge(x, z) < 1, 18, np.array([0.0, 0.010]))
    top = [2 * loaf_height(*at) + 0.012 for at, _ in bites]
    fields = bitten(grid, bites, top, 0.0011, 0.0005)
    # Holes of all sizes, a few of them large. None of them breaks the crust.
    random = np.random.default_rng(77)
    holes = np.column_stack([random.uniform(-0.1, 0.1, 9000), random.uniform(-0.022, 0.036, 9000),
                             random.uniform(0, 0.19, 9000), 0.0011 + 0.0011 * random.exponential(size=9000)])  # fmt: skip
    holes[:, 3] = np.minimum(holes[:, 3], 0.0058)
    holes = holes[read(grid, solid, holes[:, :3]) < -holes[:, 3] - 0.004]
    for field in fields:
        grid.hollow(field, holes[np.abs(read(grid, field, holes[:, :3])) < 0.75 * holes[:, 3]])
    dark = grid.noise(0.045)
    meal = grid.noise(0.009)

    def look(p, normal, inner):
        far, side = read(grid, np.broadcast_to(crack, solid.shape), p), read(grid, dark, p)
        dust = read(grid, meal, p)
        over = ramp(0.0, 0.014, p[:, 1])
        # The top took most of the heat, the rim less, and the torn cracks least.
        baked = 0.72 * over * ramp(-0.2, 0.9, normal[:, 1]) + 0.13 * side
        torn = (1 - ramp(0.55, 1.15, far)) * over
        rim = np.exp(-(((far - 1.35) / 0.3) ** 2)) * over
        baked = np.clip(baked - 0.75 * torn + 0.35 * rim, 0, 1)[:, None]
        crust = np.array([1.10, 1.06, 0.98]) * (1 - baked) + np.array([0.60, 0.47, 0.36]) * baked
        flour = np.clip(0.55 * torn + 0.30 * ramp(0.4, 1.6, dust) + 0.10 * ramp(-0.5, 1, dust), 0, 0.75)
        flour = (flour * (0.35 + 0.65 * ramp(0, 0.8, normal[:, 1])))[:, None]
        crust = crust * (1 - flour) + np.array([1.72, 1.85, 1.98]) * flour
        # The oven floor leaves some ash.
        under = ramp(0.2, 0.9, -normal[:, 1])[:, None]
        crust = crust * (1 - under * (0.24 + 0.10 * side[:, None]))
        # Under the crust the crumb is darker and closer.
        near = np.exp(read(grid, solid, p) / 0.0022)[:, None]
        crumb = 1.03 - 0.34 * near * np.array([0.7, 1.0, 1.2]) + 0.03 * side[:, None]
        return np.where(inner[:, None], crumb, np.clip(crust, 0, 2)), np.where(inner, 1.0, 0.94 + 0.06 * torn)

    size = (0.040, 0.036)
    skins = cut(grid, solid, fields)
    pieces = [dress(skin, size, look) for skin in skins]
    planes = tiles((*crust_tile(size[0]), size[0]), (*crumb_tile(size[1]), size[1]))
    objects.write(dest / "loaf.bin", in_bites(pieces, planes))
    meet(bites, loaf_height, 0.039)


def crust_tile(size):
    fine, soft, cells = grain(1, 0.8), grain(2, 9), grain(3, 3.4)
    # Coarse bran, and a skin that has wrinkled while it dried.
    bran = scatter(4, 330, (1.4, 4.6), 0.5)
    crease = np.exp(-((cells / 0.15) ** 2)) * ramp(-0.5, 0.9, soft)
    tone = 1 + 0.055 * soft + 0.05 * fine - 0.13 * crease
    colour = np.array([168, 118, 70]) * tone[:, :, None]
    colour = colour + bran[:, :, None] * (np.array([104, 62, 34]) - colour) * 0.72
    height = 0.00005 * soft + 0.000014 * fine - 0.00006 * crease + 0.00004 * bran
    return colour, 0.80 + 0.03 * fine - 0.05 * bran + 0.04 * crease, height


def crumb_tile(size):
    fine, soft = grain(5, 0.9), grain(6, 12)
    # Small holes between walls, some of them run into each other.
    holes = np.maximum(scatter(7, 1500, (0.9, 3.0), 0.8), scatter(8, 210, (3, 7.5), 0.75))
    holes = np.maximum(holes, scatter(10, 22, (7, 13), 0.7)) ** 0.6
    bran = scatter(9, 260, (1.0, 3.8), 0.45)
    tone = 1.04 + 0.035 * soft + 0.045 * fine - 0.27 * holes
    colour = np.array([186, 150, 106]) * tone[:, :, None]
    colour = colour + bran[:, :, None] * (np.array([112, 70, 40]) - colour) * 0.75
    height = -0.00034 * holes + 0.000020 * fine + 0.00003 * bran
    return colour, 0.90 + 0.02 * fine - 0.12 * holes, height


# Cheese

#: The whole cheese is a disc of this radius and height. He has one half of it.
WHEEL, HIGH = 0.0830, 0.040
CHEESE = 1040


def half(x, z):
    """Metres outside of the broken face and of the rind, as seen from above."""
    return z - WHEEL, np.hypot(x, WHEEL - z) - WHEEL


def cheese(dest):
    grid = Grid((-0.094, -0.026, -0.008), (0.094, 0.026, 0.100), 0.0016, 1369)
    side, rind = half(grid.x, grid.z)
    # It was broken along a cut that ran out, so the face is not straight.
    broken = 0.0022 * grid.noise(0.026) + 0.0008 * grid.noise(0.006, 0.6)
    side = side + broken
    flat = np.abs(grid.y + 0.0006 * grid.noise(0.05)) - HIGH / 2
    soft = 0.0035
    parts = [np.maximum(v + soft, 0) for v in (rind + 0.0007 * grid.noise(0.018), flat)]
    round_ = np.hypot(*parts) - soft + np.minimum(np.maximum(rind, flat) + soft, 0)
    solid = np.maximum(round_, side)
    # Curd that was pressed together leaves small flat gaps.
    random = np.random.default_rng(5)
    gaps = np.column_stack([random.uniform(-0.09, 0.09, 1500), random.uniform(-0.017, 0.017, 1500),
                            random.uniform(0.07, 0.10, 1500), random.uniform(0.0010, 0.0024, 1500)])  # fmt: skip
    gaps = gaps[(np.abs(read(grid, side, gaps[:, :3])) < 0.7 * gaps[:, 3])
                & (read(grid, round_, gaps[:, :3]) < -0.005)]  # fmt: skip
    outside = -solid
    grid.hollow(outside, gaps)
    solid = -outside
    weigh(grid, solid, CHEESE)

    def inside(x, z):
        side, rind = half(x, z)
        return np.maximum(side, rind) < 0

    bites = plan(inside, 8, np.array([0.0, 0.006]))
    fields = bitten(grid, bites, [HIGH / 2] * len(bites), 0.0006, 0.0009)
    for field in fields:
        near = random.uniform(-1, 1, (2500, 4)) * (0.09, 0.017, 0.045, 0) + (0, 0, 0.045, 0)
        near[:, 3] = random.uniform(0.0009, 0.0021, 2500)
        near = near[(np.abs(read(grid, field, near[:, :3])) < 0.6 * near[:, 3])
                    & (read(grid, solid, near[:, :3]) < -0.004)]  # fmt: skip
        grid.hollow(field, near)
    cloud, spot = grid.noise(0.028), grid.noise(0.006)

    def look(p, normal, inner):
        round_side, broad = read(grid, cloud, p), read(grid, spot, p)
        face = read(grid, side, p) > read(grid, round_, p) - 0.0006
        deep = np.clip(-read(grid, np.maximum(rind, flat), p) / 0.006, 0, 1)[:, None]
        # Ivory inside, and straw where it has dried towards the rind.
        paste = np.array([0.86, 0.78, 0.60]) * (1 - deep) + np.array([1.02, 1.02, 1.0]) * deep
        paste = paste * (1 + 0.025 * round_side[:, None])
        bloom = ramp(0.2, 1.5, round_side + 0.6 * broad)[:, None]
        skin = np.array([0.66, 0.58, 0.48]) * (1 + 0.10 * round_side[:, None] + 0.05 * broad[:, None])
        skin = skin * (1 - 0.55 * bloom) + np.array([0.80, 0.82, 0.86]) * 0.55 * bloom
        cut_face = (inner | face)[:, None]
        return np.clip(np.where(cut_face, paste, skin), 0, 2), np.where(cut_face[:, 0], 0.86, 1.0)

    size = (0.044, 0.040)
    pieces = [dress(skin, size, look) for skin in cut(grid, solid, fields)]
    planes = tiles((*rind_tile(size[0]), size[0]), (*paste_tile(size[1]), size[1]))
    objects.write(dest / "cheese.bin", in_bites(pieces, planes))
    meet(bites, lambda x, z: 0.0, 0.041)


def rind_tile(size):
    v, u = np.mgrid[0:SIZE, 0:TILE]
    # The cloth of the press has left its threads.
    weave = np.sin(TAU * 40 * u / TILE) * np.sin(TAU * 40 * v / SIZE)
    fine, soft = grain(11, 0.8), grain(12, 10)
    worn = ramp(-1.2, 0.8, soft)
    tone = 1 + 0.05 * soft + 0.035 * fine + 0.03 * weave * worn
    colour = np.array([174, 151, 121]) * tone[:, :, None]
    height = 0.000030 * weave * worn + 0.00004 * soft + 0.000012 * fine
    return colour, 0.74 + 0.04 * fine + 0.03 * soft, height


def paste_tile(size):
    fine, crumbs, soft = grain(13, 0.8), grain(14, 4.0), grain(15, 16)
    pits = scatter(16, 110, (1.0, 4.0), 0.5)
    tone = 1 + 0.018 * soft + 0.014 * crumbs + 0.012 * fine - 0.10 * pits
    colour = np.array([234, 221, 190]) * tone[:, :, None]
    height = 0.000055 * crumbs + 0.000012 * fine - 0.00022 * pits
    return colour, 0.62 + 0.03 * fine + 0.03 * crumbs, height


# Ale

#: Outside of the cup from the foot to the rim: radius and height over the middle
#: of the hand that holds it.
WALL = [(0.0290, -0.0440), (0.0322, -0.0436), (0.0330, -0.0418), (0.0328, -0.0385), (0.0335, -0.0350),
        (0.0372, -0.0270), (0.0402, -0.0150), (0.0420, 0.0000), (0.0432, 0.0200), (0.0446, 0.0400),
        (0.0461, 0.0560)]  # fmt: skip
THICK = 0.0042
#: Its ale when it is full, over the middle of the hand.
FULL = 0.046


def smooth(points, count):
    """A soft line through these points, evenly divided."""
    points = np.array(points, dtype=float)
    for _ in range(3):
        points = chaikin(points)
    path = np.append(0, np.cumsum(np.hypot(*np.diff(points, axis=0).T)))
    even = np.linspace(0, path[-1], count)
    return np.column_stack([np.interp(even, path, points[:, i]) for i in range(2)])


def chaikin(points):
    a, b = 0.75 * points[:-1] + 0.25 * points[1:], 0.25 * points[:-1] + 0.75 * points[1:]
    return np.vstack([points[:1], np.stack([a, b], axis=1).reshape(-1, 2)[1:-1], points[-1:]])


def cup(dest):
    outer = smooth(WALL, 70)
    rim = np.linspace(0, np.pi, 11)[1:-1]
    top = outer[-1]
    turned = np.column_stack([top[0] - THICK / 2 * (1 - np.cos(rim)), top[1] + 0.0018 * np.sin(rim)])
    down = outer[::-1][: int(0.90 * len(outer))].copy()
    down[:, 0] -= THICK
    # Inside it is round at the bottom.
    floor = -0.0360
    round_ = ramp(floor, floor + 0.016, down[:, 1])
    down[:, 0] *= np.sqrt(np.clip(round_, 0.02, 1))
    down = down[down[:, 1] > floor]
    ends = [np.array([[0.004, -0.0425], [0.020, -0.0428]]), np.array([[0.014, floor], [0.004, floor]])]
    line = np.vstack([ends[0], outer, turned, down, ends[1]])
    around = 168
    a = np.arange(around) * TAU / around
    r, z = line.T
    # Wood is never dry in the same way on all sides.
    oval = 1 + 0.006 * np.cos(2 * a + 0.4)
    # The hook of the turner has left low rings.
    path = np.append(0, np.cumsum(np.hypot(np.diff(r), np.diff(z))))
    ring = 0.00003 * np.sin(TAU * path / 0.0027 + 0.8 * np.sin(path * 260))
    radius = (r + ring * (r > 0.022))[:, None] * oval
    rings = np.dstack([radius * np.cos(a), radius * np.sin(a), np.broadcast_to(z[:, None], radius.shape)])
    v = path / path[-1]
    uv = np.empty((len(r), around + 1, 2))
    uv[:, :, 0], uv[:, :, 1] = np.arange(around + 1) / around, v[:, None]
    body = objects.shell("Cup", rings, uv)
    planes = ash(line, path, 1024, 512)
    inner = np.interp(FULL, down[::-1, 1], down[::-1, 0]) + 0.0012
    fall = [np.interp(h, down[::-1, 1], down[::-1, 0]) for h in np.linspace(floor, FULL, 200)]
    full = np.pi * np.trapezoid(np.square(fall), dx=(FULL - floor) / 199)
    wood = objects.volume(*body) * 680
    print(f"{full * 1e6:.0f} ml of ale, {wood:.3f} kg of ash, {wood + full * 1005:.3f} kg")
    # The height that is left after each of four draughts.
    level = np.cumsum(np.square(fall)) / np.sum(np.square(fall))
    print("levels", [round(float(np.interp(k / 4, level, np.linspace(floor, FULL, 200))), 4) for k in range(5)])
    objects.write(dest / "ale-cup.bin", [("wood", planes, [body]), ("other", ale(256), [face(inner)])])


def ash(line, path, w, h):
    """Rings of a young ash. The cup was turned along the stem, beside its middle."""
    v = np.interp((np.arange(h) + 0.5) / h * path[-1], path, np.arange(len(path)))
    r, z = (np.interp(v, np.arange(len(path)), line[:, i])[:, None] for i in range(2))
    a = (np.arange(w) + 0.5) * TAU / w
    x, y = r * np.cos(a), r * np.sin(a)
    # It grew a little crooked and thinner towards the top.
    bend = 0.0016 * np.sin(z * 42 + 1) + 0.0007 * np.sin(z * 110 + 2)
    far = np.hypot(x + 0.058 + bend, y - 0.011 + 0.6 * bend) / 0.0029 + 14 * z
    year = far + 0.30 * np.sin(far * 0.9)
    late = (year % 1) ** 2.2
    pores = np.clip(1 - np.abs((year % 1) - 0.15) / 0.18, 0, 1)
    # The large vessels of spring are cut lengthwise.
    fibre = objects.noise(21, h, w, (0.8, 11))
    dots = np.clip(objects.noise(22, h, w, (0.75, 6)) - 0.35, 0, 1.4)
    soft = objects.noise(23, h, w, (40, 60))
    inside = ramp(0.52, 0.56, (np.arange(h) + 0.5) / h)[:, None]
    tone = 1 - 0.16 * late + 0.035 * fibre + 0.05 * soft - 0.30 * pores * dots
    colour = np.array([186, 148, 100]) * tone[:, :, None]
    # Years of ale and of hands have darkened it.
    colour = colour * (1 - inside[:, :, None] * np.array([0.26, 0.34, 0.42]))
    rough = 0.52 + 0.05 * fibre + 0.16 * pores * dots + 0.05 * soft - 0.08 * inside
    height = 0.000010 * fibre - 0.00005 * pores * dots
    planes = objects.chart(colour, rough, height, (TAU * 0.040 / w, path[-1] / h))
    for plane, step in zip(planes, (3, 3, 6), strict=True):
        plane[:, :, :3] = np.clip(np.round(plane[:, :, :3] / step) * step, 0, 255)
    return planes


def face(radius):
    """The surface of the ale, flat and a little higher where it wets the wood."""
    around, rows = 96, 9
    a = np.arange(around + 1) * TAU / around
    t = np.linspace(0, 1, rows) ** 0.6
    r = radius * t[:, None]
    rise = 0.0009 * np.exp(-(radius - r) / 0.0016)
    slope = rise / 0.0016
    vertices = np.zeros((rows, around + 1, 16), dtype="<f4")
    vertices[:, :, 0], vertices[:, :, 1], vertices[:, :, 2] = r * np.cos(a), r * np.sin(a), FULL + rise
    normal = np.dstack([-slope * np.cos(a), -slope * np.sin(a), np.ones((rows, around + 1))])
    vertices[:, :, 4:7] = normal / np.linalg.norm(normal, axis=2, keepdims=True)
    vertices[:, :, 3], vertices[:, :, 7], vertices[:, :, 8:11], vertices[:, :, 14] = 1, 0.03, 1, -1
    vertices[:, :, 12] = 0.5 + 0.49 * t[:, None] * np.cos(a)
    vertices[:, :, 13] = 0.5 + 0.49 * t[:, None] * np.sin(a)
    i, j = np.meshgrid(np.arange(rows - 1), np.arange(around), indexing="ij")
    k = i * (around + 1) + j
    n = k + around + 1
    faces = np.stack([k, n, n + 1, k, n + 1, k + 1], axis=-1).reshape(-1, 3)
    return vertices.reshape(-1, 16), faces.astype("<u4")


def ale(size):
    """Cloudy ale with what is left of its foam."""
    v, u = (np.mgrid[0:size, 0:size] + 0.5) / size - 0.5
    far = np.hypot(u, v) / 0.49
    soft, fine = objects.noise(31, size, size, (9, 9)), objects.noise(32, size, size, (2.0, 2.0))
    foam = ramp(0.80, 0.99, far + 0.05 * soft + 0.03 * fine)
    foam = np.maximum(foam, 0.75 * ramp(1.5, 2.3, soft + 0.35 * fine))
    colour = np.array([122, 78, 32]) * (1 + 0.04 * soft)[:, :, None]
    colour = colour + foam[:, :, None] * (np.array([214, 196, 158]) - colour) * 0.85
    height = 0.00016 * foam * (1 + 0.5 * fine)
    return objects.chart(colour, 0.07 + 0.45 * foam, height, (0.088 / size, 0.088 / size))


if __name__ == "__main__":
    folder = Path(sys.argv[-1])
    loaf(folder)
    cheese(folder)
    cup(folder)
