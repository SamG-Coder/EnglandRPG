"""The chopping block of the village, on which a head can lie too.

    blender.exe tools/blender/block.py fixtures/life/block.bin

A piece of an oak trunk with some of its bark. The origin lies on the ground
in the middle, +Z is up and +Y is the way that the head of a kneeling man
points. The hollow for his throat runs along X and is open at both sides. The
wood goes on for 0.05 m below the ground.

E: the block of 1747 in the Tower of London is of oak and has a hollow on
both sides, one for the head and one for the chest (its sign, on hmdb.org). No
block of the 14th century is known to me. C: this one, which is what a village
would have at hand, and all its measures.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
from aperture_craft import noise
from hewn import TAU, ease, lines, mix
from holding_build_maps import Field
from holding_wood import hardwood

BROAD, HIGH, DEEP = 0.46, 0.285, 0.05
HOLLOW, ACROSS, MIDDLE = 0.020, 0.15, 0.09  # its depth, its width along Y and the y of its middle

R = BROAD / 2
HEART = np.array([0.028, -0.016])  # where the rings begin
TOP = 0.50  # metres of the top on its chart
SIDE = (0.45, 0.56)  # metres up and round on the chart of the side
RIND = (0.482, 0.456)  # metres round and up on the chart of the bark, a third of the way round
BARE = (-2.15, 0.15)  # the bark is gone between these angles, from +X to +Y
# Deep cuts on the flat part: y, where they begin and end along X, slope, depth.
CUTS = ((-0.030, -0.085, 0.070, 0.10, 0.013), (-0.078, -0.060, 0.120, -0.13, 0.017),
        (-0.131, -0.110, 0.035, 0.05, 0.011))  # fmt: skip
CHECK = 0.0335  # x of the crack from the heart to the rim at -Y


def trunk(angle):
    """How far the wood reaches in each direction, as a part of the radius."""
    return 1 + 0.018 * np.sin(2 * angle + 0.6) + 0.012 * np.sin(3 * angle + 2.0) + 0.007 * np.sin(5 * angle + 1.1)


def dip(x, y):
    """How far the top lies below its full height. It is hewn by hand."""
    t = np.clip((y - MIDDLE - 0.004 * noise(x * 14, 0 * x, 7)) / (ACROSS / 2), -1, 1)
    hollow = HOLLOW * (1 - t * t) ** 1.15
    # The adze has gone across the hollow, and an axe over the rest.
    flute = 0.0016 * np.abs(np.sin(29 * x + 2.2 * noise(x * 9, y * 9, 3))) * (hollow > 0.002)
    hewn_ = 0.0030 * np.maximum(noise(x * 13 + y * 6, y * 21 - x * 4, 5), -0.3) + 0.0014 * noise(x * 41, y * 60, 6)
    slope = 0.004 * (y + x) / R
    return hollow + flute + np.maximum(hewn_ + slope + 0.0045, 0)


def bare_part(angle):
    """0 to 1 across the part without bark, and beyond it elsewhere."""
    return ((angle - BARE[0] + np.pi / 2) % TAU - np.pi / 2) / (BARE[1] - BARE[0])


def wood():
    a = R - 0.004
    b = R - 0.012
    s = 0.0018
    y_lines = [(-R, -a, 0.004), (-a, -b, 0.008), (b, a, 0.008), (a, R, 0.004)]
    fixed = sorted([-b, b, *(y + d for y, *_ in CUTS for d in (-s, 0, s))])
    y_lines += [(p, q, 0.0062) for p, q in zip(fixed, fixed[1:])]
    fixed = [-b, CHECK - 0.0016, CHECK, CHECK + 0.0016, b]
    x_lines = [(-R, -a, 0.004), (-a, -b, 0.008), (b, a, 0.008), (a, R, 0.004)]
    x_lines += [(p, q, 0.0078) for p, q in zip(fixed, fixed[1:])]
    z_lines = [(-DEEP, 0, 0.025), (0, HIGH - 0.012, 0.012), (HIGH - 0.012, HIGH - 0.004, 0.008),
               (HIGH - 0.004, HIGH, 0.004)]  # fmt: skip
    stock = hewn.Stock(lines(*x_lines), lines(*y_lines), lines(*z_lines))
    p, first = stock.points, stock.lattice
    flat = first[:, :2]
    top = first[:, 2] > HIGH - 1e-6
    box = np.abs(flat).max(axis=1) / R
    far = np.maximum(np.linalg.norm(flat, axis=1) / R, 1e-9)
    pull = 1 + (box / far - 1) * ease(0.30, 1.0, box)
    p[:, :2] = flat * pull[:, None]
    # Cuts of the axe, each along one line of the lattice.
    deep = np.zeros(len(p))
    for y, x0, x1, slope, depth in CUTS:
        t = (p[:, 0] - x0) / (x1 - x0)
        inside = np.clip(1 - (2 * t - 1) ** 2, 0, 1)
        close = 1 - ease(0.004, 0.024, np.abs(first[:, 1] - y))
        p[:, 1] += slope * (np.clip(p[:, 0], x0, x1) - 0.5 * (x0 + x1)) * close
        line = top & (np.abs(first[:, 1] - y) < 1e-6)
        deep += np.where(line, depth * inside**0.6, 0)
    # The trunk has opened from its heart to the rim.
    line = (np.abs(first[:, 0] - CHECK) < 1e-6) & (p[:, 1] < HEART[1])
    away = (HEART[1] - p[:, 1]) / R
    close = 1 - ease(0.004, 0.02, np.abs(first[:, 0] - CHECK))
    p[:, 0] += 0.006 * np.sin(31 * p[:, 1]) * close * ease(0.0, 0.3, away)
    deep += np.where(line & top, 0.022 * ease(0.0, 0.5, away), 0)
    angle = np.arctan2(p[:, 1], p[:, 0])
    p[:, :2] *= trunk(angle)[:, None]
    side = box > 1 - 1e-6
    split = np.where(line & side, 0.020 * ease(0.02, 0.30, first[:, 2]), 0)
    p[:, 1] += split
    p[:, :2] *= (1 - 0.004 * noise(angle * 9, first[:, 2] * 7, 21) * side)[:, None]
    stock.grown = p.copy()
    p[:, 2] -= ease(0.10, HIGH, first[:, 2]) * dip(p[:, 0], p[:, 1]) + deep
    dark = np.maximum(ease(0, 0.009, deep), ease(0, 0.010, split))
    # The lips of the cuts and of the crack stay where they are.
    beside = np.abs(first[:, 0] - CHECK) < 0.002
    for y, *_ in CUTS:
        beside |= top & (np.abs(first[:, 1] - y) < 0.002)
    stock.wear(4, 1 - 0.9 * beside)

    cloud = noise(p[:, 0] * 16, p[:, 1] * 16 + p[:, 2] * 5, 31)
    tone = np.ones((len(p), 3)) * (1 + 0.14 * cloud)[:, None]
    # Hands, wood chips and rain: grey at the rim, brown and rubbed in the hollow.
    t = np.abs(p[:, 1] - MIDDLE) / (ACROSS / 2)
    tone = mix(tone, tone * [0.90, 0.78, 0.64], 0.8 * top * (1 - ease(0.7, 1.1, t)))
    height = first[:, 2]
    tone = mix(tone, np.array([0.66, 0.76, 0.54]) * (1 + 0.1 * cloud)[:, None],
               0.6 * ease(0.16, 0.02, height + 0.04 * cloud) * ~top)  # fmt: skip
    tone = mix(tone, np.array([1.15, 0.94, 0.72]) * (1 + 0.1 * cloud)[:, None],
               0.7 * ease(0.10, 0.01, height + 0.03 * noise(angle * 23, height * 60, 9)) * ~top)  # fmt: skip
    tone *= (1 - 0.90 * dark)[:, None]
    tone = np.clip(tone, 0.02, 1.95)

    def place(q, way):
        if way[1] == "z":
            return q[:, :2] / TOP + 0.5
        part = bare_part(np.arctan2(q[:, 1], q[:, 0]))
        return np.stack([(q[:, 2] + DEEP) / SIDE[0], part * (BARE[1] - BARE[0]) * R / SIDE[1] + 0.02], axis=1)

    weight = 700 * objects.volume(*stock.shell("Block", place))
    print(f"The block weighs about {weight:.0f} kg")
    return (hewn.packed(*stock.shell("Top", place, 1.0, tone, ("+z", "-z"))),
            hewn.packed(*stock.shell("Side", place, 1.0, tone, ("+x", "-x", "+y", "-y"))))  # fmt: skip


def rind_chart(size=512):
    """The bark of an old oak: rough plates in long rows with narrow furrows
    between them. Also gives how far it stands out as the shape needs it."""
    pitch = (RIND[0] / size, RIND[1] / size)
    rng = np.random.default_rng(431)

    def cells(many, bend, flat):
        """How far each place is from the nearest gap, and a number for each
        plate. The plates are long up the trunk."""
        i, k = np.meshgrid(np.arange(many[0]), np.arange(many[1]))
        x = (i + rng.uniform(0.12, 0.88, i.shape)) / many[0]
        z = (k + 0.5 * (i % 2) + rng.uniform(-0.32, 0.32, i.shape)) / many[1]
        near, who = np.full((2, size, size), 9.0), np.zeros((size, size))
        for n, (cx, cz) in enumerate(zip(x.ravel(), z.ravel(), strict=True)):
            du = ((u + bend[0] - cx + 0.5) % 1 - 0.5) * many[0]
            dv = ((v + bend[1] - cz + 0.5) % 1 - 0.5) * many[1]
            d = np.sqrt(du * du + flat * dv * dv)
            who = np.where(d < near[0], n, who)
            near[1] = np.minimum(near[1], np.maximum(near[0], d))
            near[0] = np.minimum(near[0], d)
        return near[1] - near[0], rng.uniform(-1, 1, i.size)[who.astype(int)]

    u, v = np.meshgrid((np.arange(size) + 0.5) / size, (np.arange(size) + 0.5) / size)
    jag = [0.0030 * objects.noise(72 + n, size, size, (5, 9)) + 0.0016 * objects.noise(82 + n, size, size, (1.8, 3))
           for n in (0, 1)]  # fmt: skip
    bend = (0.011 * objects.noise(71, size, size, (26, 60)) + jag[0],
            0.010 * objects.noise(73, size, size, (22, 30)) + 2 * jag[1])  # fmt: skip
    gap, plate = cells((19, 6), bend, 0.55)
    ridge = ease(0.0, 0.24, gap)
    # Each plate has split again, more finely.
    small, piece = cells((44, 21), (1.5 * bend[0], 1.5 * bend[1]), 0.6)
    crack = np.exp(-((small / 0.10) ** 2)) * ridge
    fibre = objects.noise(74, size, size, (1.1, 5.0))
    scale = objects.noise(75, size, size, (3.2, 7.5))
    grit = objects.noise(76, size, size, (0.8, 0.9))
    height = 0.0085 * ridge + 0.0014 * plate * ridge + (0.0006 * piece + 0.0005 * scale) * ridge
    height += 0.00026 * fibre + 0.00015 * grit - 0.0012 * crack
    height -= height.mean()
    y, x = np.meshgrid(np.fft.fftfreq(size), np.fft.fftfreq(size), indexing="ij")
    coarse = np.fft.ifft2(np.fft.fft2(height) * np.exp(-2 * (np.pi * 4.2) ** 2 * (x * x + y * y))).real
    grey = objects.noise(77, size, size, (20, 34))
    shade = 0.20 + 0.80 * ridge * (1 + 0.16 * plate + 0.13 * piece + 0.14 * scale + 0.10 * grey)
    shade *= (1 + 0.10 * fibre + 0.10 * grit) * (1 - 0.50 * crack)
    light = 0.150 * np.clip(shade, 0.10, 2)[..., None] * np.array([1.12, 1.0, 0.83])
    light = light * (1 + (0.6 - ridge)[..., None] * np.array([0.26, 0.02, -0.24]))
    colour = 255 * (1.055 * light ** (1 / 2.4) - 0.055)
    rough = 0.90 + 0.04 * grit
    return hewn.coarse(objects.chart(colour, np.clip(rough, 0, 1), height - coarse, pitch)), coarse


def rind(coarse):
    """The bark that is left. Its edges are where it has broken away."""
    count = 176
    round_ = np.linspace(BARE[1] - TAU - 0.06, BARE[0] + 0.06, count) * R
    up = lines((-DEEP, 0, 0.05), (0, HIGH, 0.0095))
    middle = [0.5 * (v[1:] + v[:-1]) for v in (round_, up)]
    a, z = np.meshgrid(*middle, indexing="ij")
    edge = np.minimum(a - round_[0], round_[-1] - a)
    left = edge + 0.030 * noise(a * 9 + 3, z * 11, 51) + 0.018 * noise(a * 31, z * 27, 52) - 0.024
    hole = np.hypot((a - round_[60]) / 1.0, (z - 0.29) / 1.6) + 0.02 * noise(a * 25, z * 25, 53)
    gone = (left < 0) | (hole < 0.045) | (z > HIGH - 0.02 + 0.03 * noise(a * 17, 0 * a, 54))
    gone = tidy_cells(gone)
    boxes = [((-9, round_[i], up[k]), (9, round_[i + 1], up[k + 1])) for i, k in np.argwhere(gone)]
    stock = hewn.Stock(np.array([0.0, 1.0]), round_, up, boxes)
    p, first = stock.points, stock.lattice
    out, arc, height = first[:, 0] > 0.5, first[:, 1], first[:, 2]
    u, v = arc / RIND[0], (height + DEEP) / RIND[1]
    i, j = (np.floor(w * 512).astype(int) % 512 for w in (u, v))
    ridge = coarse[j, i]
    # The torn edge does not follow the lattice.
    walls = stock.on("+y") | stock.on("-y") | stock.on("+z") | stock.on("-z")
    torn = np.column_stack([arc, height])
    a, b = stock.edges[walls[stock.edges].all(axis=1) & (out[stock.edges[:, 0]] == out[stock.edges[:, 1]])].T
    count = np.maximum(np.bincount(np.append(a, b), minlength=len(p)), 1)[:, None]
    for _ in range(5):
        near = np.zeros_like(torn)
        np.add.at(near, a, torn[b])
        np.add.at(near, b, torn[a])
        torn = np.where(walls[:, None], 0.5 * torn + 0.5 * near / count, torn)
    arc, height = torn.T
    angle = arc / R + walls * 0.010 * noise(arc * 90, height * 90, 55)
    height = height + walls * (height > 0) * 0.0025 * noise(arc * 90, height * 90, 56)
    thick = np.maximum(0.0135 + ridge - 0.0045 * walls, 0.004)
    x, y = np.cos(angle), np.sin(angle)
    far = R * trunk(angle) + np.where(out, thick, -0.004)
    p[:, 0], p[:, 1] = x * far, y * far
    p[:, 2] = height - ease(0.10, HIGH, height) * dip(x * far, y * far)
    stock.wear(2, 0.8)
    cloud = noise(angle * 5, height * 9, 57)
    tone = np.ones((len(p), 3)) * (1 + 0.12 * cloud + 14 * np.clip(ridge, -0.010, 0.006))[:, None]
    moss = ease(0.0, 0.5, noise(angle * 6, height * 12, 58) + 1.3 * ease(0.25, 0.0, height) - 0.5)
    tone = mix(tone, np.array([0.80, 1.02, 0.42]) * (1 + 0.15 * cloud)[:, None], 0.55 * moss * out)
    tone = mix(tone, np.array([1.25, 1.00, 0.66]) * (1 + 0.1 * cloud)[:, None], 0.6 * ease(0.07, 0.0, height))
    tone = mix(tone, [0.95, 0.62, 0.40], 0.6 * walls)
    tone *= np.where(out, 1.0, 0.5)[:, None]

    def place(q, way):
        side = 0.02 * q[:, 0]
        return np.stack([q[:, 1] / RIND[0] + side * (way[1] == "y"),
                         (q[:, 2] + DEEP) / RIND[1] + side * (way[1] == "z")], axis=1)  # fmt: skip

    return hewn.packed(*stock.shell("Bark", place, 1.0, np.clip(tone, 0.02, 1.95)))


def tidy_cells(gone):
    """No two cells may meet in a corner only."""
    for _ in range(20):
        a, b, c, d = gone[:-1, :-1], gone[1:, :-1], gone[:-1, 1:], gone[1:, 1:]
        cross = (a & d & ~b & ~c) | (~a & ~d & b & c)
        if not cross.any():
            return gone
        for i, k in np.argwhere(cross):
            gone[i : i + 2, k : k + 2] = True
    raise ValueError("the bark does not come apart cleanly")


def top_chart(size=512):
    """A trunk cut across, weathered, with the cuts of many years of chopping."""
    pitch = TOP / size
    at = (np.arange(size) + 0.5) * pitch - TOP / 2
    x, y = np.meshgrid(at, at)
    rng = np.random.default_rng(17)
    bend, fine = objects.noise(61, size, size, (34, 34)), objects.noise(62, size, size, (0.8, 0.8))
    u, v = x - HEART[0], y - HEART[1]
    far = np.hypot(u, 1.06 * v) * (1 + 0.05 * bend)
    angle = np.arctan2(v, u)
    years = np.cumsum(rng.uniform(0.0014, 0.0036, 150))
    year = np.interp(far, years, np.arange(150))
    porous = np.exp(-(((year % 1) / 0.25) ** 2))
    ray = np.interp(angle % TAU, np.linspace(0, TAU, 700), rng.normal(size=700))
    split = np.zeros((size, size))
    for turn in rng.uniform(0, TAU, 11):
        long, wide = rng.uniform(0.05, 0.20), rng.uniform(0.0007, 0.0016)
        off = (angle - turn - 0.022 * np.sin(48 * far + turn) + np.pi) % TAU - np.pi
        near = np.exp(-((off * far / wide) ** 2)) * (np.abs(off) < 1)
        split = np.maximum(split, near * (1 - ease(0.5 * long, long, far)) * ease(0.0, 0.02, far))
    # The edge of an axe leaves a straight line, deep in the middle.
    height, cut, lip = np.zeros((size, size)), np.zeros((size, size)), np.zeros((size, size))
    for _ in range(120):
        cx, cy = rng.normal(0.0, 0.085), rng.normal(-0.085, 0.060)
        turn, long = rng.normal(0.0, 0.22) if rng.random() < 0.85 else rng.uniform(0, np.pi), rng.uniform(0.018, 0.075)
        s = (x - cx) * np.cos(turn) + (y - cy) * np.sin(turn)
        t = -(x - cx) * np.sin(turn) + (y - cy) * np.cos(turn)
        # The hollow was cut later, and nobody chops in it.
        body = np.clip(1 - (s / long) ** 2, 0, 1) ** 0.5 * ease(0.018, 0.006, y)
        wide, deep = rng.uniform(0.0007, 0.0015), rng.uniform(0.35, 1.0)
        groove = np.exp(-((t / wide) ** 2)) * body * deep
        height = np.minimum(height, -0.0016 * groove)
        cut = np.maximum(cut, groove)
        lip = np.maximum(lip, np.exp(-(((t - 1.8 * wide) / wide) ** 2)) * body * deep)
    axe = objects.noise(63, size, size, (16, 5))
    tint = 0.94 + 0.08 * bend - 0.26 * porous + 0.07 * ray + 0.09 * fine + 0.06 * axe
    tint = tint - 0.72 * split - 0.55 * cut + 0.16 * lip
    height = height + 0.00014 * axe - 0.00015 * porous - 0.0012 * split + 0.0003 * lip + 0.00004 * fine
    rough = 0.88 + 0.03 * fine
    return hewn.coarse(objects.chart(hewn.silver(tint, 0.03 * bend + 0.05 * porous), rough, height, (pitch, pitch)))


def side_chart(w=512, h=1024):
    """The wood below the bark. The grain runs up the trunk, along the rows."""
    f = Field("timber", {"timber": (h, 1792, SIDE[1], 1.54, 611, 1)})
    cuts = (400, 121, 505, 131, 0.0), (690, 267, 845, 237, 0.0)
    height, tint, hue, rough = (hewn.mended(field.T[:, 700 : 700 + w], *cuts) for field in hardwood(f))
    pitch = (1.54 / 1792, SIDE[1] / h)
    return hewn.coarse(objects.chart(hewn.silver(tint, hue), rough, height, pitch))


def main():
    top, side = wood()
    chart, coarse = rind_chart()
    objects.write(Path(sys.argv[-1]), [("wood", top_chart(), [top]), ("wood", side_chart(), [side]),
                                       ("bark", chart, [rind(coarse)])])  # fmt: skip
    print(f"The hollow is {HOLLOW:.3f} m deep, its middle at y = {MIDDLE:.3f}, z = {HIGH - HOLLOW:.3f}")


if __name__ == "__main__":
    main()
