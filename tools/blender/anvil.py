"""The anvil of a village smith on its block.

    blender.exe tools/blender/anvil.py fixtures/life/anvil.bin

The origin lies on the ground in the middle of the block. The smith stands on
the side of -X and his helper on that of +X. The short beak points to -Y. The
scale and the dust round the foot of the block are in forge_litter.py, because
they follow the ground.

R: a block of iron without a heel. The long London pattern is much later, as
far as I remember. C: its measures, the block of elm and the band round it. Not
seen: the Holkham Bible Picture Book of about 1320 to 1330 is said to show a
smith's wife who forges nails at an anvil beside her hearth (British Library,
Add. MS 47682, f. 31r), and an anvil is said to be among the finds from Burton
Dassett Southend in Warwickshire.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
import smithy
from block import side_chart
from hewn import TAU, ease, lines, mix
from smithy import lumps, rough_lumps, smooth, unit

FACE = 0.715  # how high the smith strikes
WIDE, FRONT, BACK = 0.115, -0.075, 0.135  # the face along X, and from here to there along Y
BEAK = -0.135  # y of its point
BLOCK, HIGH, DEEP = 0.42, 0.50, 0.05  # its breadth, its height and how far it goes into the ground
BAND = (0.415, 0.457)  # the iron round it
IRON = 7850.0

PITCH = 0.0003  # metres of a texel of the face
SIDE = 0.00045  # and of one of the black sides
TOP = 0.50  # metres of the top of the block on its chart


def iron_chart(size=1024):
    """The face in the upper half and the black sides in the lower one."""
    h, w = 512, size
    y, x = (np.arange(h)[:, None] + 0.5 - h / 2) * PITCH, (np.arange(w)[None] + 0.5 - w / 2) * PITCH
    # y runs across the anvil here and x along it, from its beak.
    rng = np.random.default_rng(715)
    cloud, spot = objects.noise(716, h, w, (90, 60)), objects.noise(717, h, w, (7, 6))
    worn = np.exp(-(((x - 0.0) / 0.075) ** 4) - ((y / 0.044) ** 4))
    colour, rough, height, metal = smithy.scale(h, w, (PITCH, PITCH), 718, np.full((h, w), 1.0), 0.016)
    grey = np.clip(0.55 - 0.55 * worn + 0.10 * cloud + 0.05 * spot, 0, 0.8)
    colour = mix(colour, np.array([118, 114, 109]) * (1 + 0.05 * spot)[:, :, None], grey)
    rough, height = rough + 0.16 * grey, 0.22 * height
    dent = np.zeros((h, w))
    for _ in range(330):
        # Blows that missed, corners of tools and cuts of the chisel.
        cx, cy = rng.normal(0, 0.055), rng.normal(0, 0.026)
        a = rng.uniform(0, np.pi)
        u, v = (x - cx) * np.cos(a) + (y - cy) * np.sin(a), (y - cy) * np.cos(a) - (x - cx) * np.sin(a)
        long = rng.uniform(0.0010, 0.0060) if rng.random() < 0.6 else rng.uniform(0.006, 0.019)
        broad = rng.uniform(0.0004, 0.0016) if long < 0.006 else rng.uniform(0.00035, 0.0007)
        dent = np.maximum(dent, rng.uniform(0.25, 1.0) * np.exp(-((u / long) ** 4) - (v / broad) ** 2))
    colour = mix(colour, np.array([88, 84, 80]), 0.55 * dent)
    height, rough = height - 0.00022 * dent, rough + 0.14 * dent
    face = objects.chart(colour, np.clip(rough, 0.15, 1), height, (PITCH, PITCH), metal)
    colour, rough, height, metal = smithy.scale(h, w, (SIDE, SIDE), 730, 0.0, 0.020)
    side = objects.chart(colour, rough, height, (SIDE, SIDE), metal)
    return smithy.plainer(smithy.merged(size, size, (0, 0, face), (h, 0, side)), (8, 14, 24), 28)


def on_face(along, across):
    return np.stack([0.5 + (along - 0.5 * (FRONT + BACK)) / (PITCH * 1024), 0.25 + across / (PITCH * 1024)], axis=-1)


def on_side(u, v):
    return np.stack([u / (SIDE * 1024), (516 + 504 * smithy.fold(v / (504 * SIDE))) / 1024], axis=-1)


def shapes(z):
    """Half the breadth, half the length, the middle along Y and how square
    the iron is at a height."""
    line = np.array([(0.488, 0.086, 0.112, 0.030, 0.55), (0.512, 0.085, 0.111, 0.030, 0.55),
                     (0.524, 0.078, 0.104, 0.030, 0.60), (0.545, 0.060, 0.089, 0.030, 0.70),
                     (0.575, 0.0485, 0.082, 0.030, 0.72), (0.605, 0.0465, 0.083, 0.030, 0.68),
                     (0.632, 0.0505, 0.091, 0.030, 0.50), (0.652, 0.0565, 0.1010, 0.030, 0.30),
                     (0.670, 0.0575, 0.1045, 0.030, 0.18),
                     (FACE, 0.5 * WIDE, 0.5 * (BACK - FRONT), 0.5 * (BACK + FRONT), 0.14)])  # fmt: skip
    return (smooth(z, line[:, 0], line[:, k]) for k in (1, 2, 3, 4))


def body():
    """One forged lump. Its lines are denser at the edges of the face."""
    x = np.concatenate([[-1, -0.965, -0.90], np.linspace(-0.76, 0.76, 11), [0.90, 0.965, 1]])
    y = np.concatenate([[-1, -0.98, -0.945], np.linspace(-0.86, 0.86, 19), [0.945, 0.98, 1]])
    z = [lines((0.488, 0.524, 0.009), (0.524, 0.67, 0.0085), (0.67, FACE - 0.007, 0.009)), [FACE - 0.0025, FACE]]
    stock = hewn.Stock(x, y, np.concatenate(z))
    p, first = stock.points, stock.lattice.copy()
    a, b, c, square = shapes(first[:, 2])
    u, v = first[:, 0], first[:, 1]
    n = 2 / np.clip(square, 0.05, 1.0)
    reach = np.maximum(np.abs(u), np.abs(v))
    far = (np.abs(u) ** n + np.abs(v) ** n) ** (1 / n)
    pull = np.where(far > 1e-9, reach / np.maximum(far, 1e-9), 1)
    p[:, 0], p[:, 1] = a * u * pull, c + b * v * pull
    out = stock.normals()
    side = np.abs(out[:, 2]) < 0.9
    lump = 0.0016 * rough_lumps(p, 0.045, 1) + 0.0007 * rough_lumps(p, 0.017, 2)
    p += (lump * side * ease(FACE, FACE - 0.02, first[:, 2]))[:, None] * out
    # Years of blows: the middle is hollow, the edges are round and chipped.
    top = first[:, 2] > FACE - 1e-6
    hollow = 0.0021 * np.exp(-((p[:, 0] / 0.040) ** 2) - (((p[:, 1] - 0.03) / 0.062) ** 2))
    p[:, 2] -= top * (hollow + 0.0003 * lumps(p, 0.03, 3))
    edge = ease(0.90, 1.0, np.abs(u)) + ease(0.95, 1.0, np.abs(v))
    chip = np.clip(rough_lumps(p, 0.022, 4) - 0.38, 0, 1) * ease(FACE - 0.012, FACE, first[:, 2]) * np.minimum(edge, 1)
    p[:, 2] -= 0.007 * chip
    p[:, 0] -= 0.006 * chip * np.sign(u)
    stock.grown = p.copy()
    stock.wear(3, np.where(first[:, 2] > FACE - 0.02, 1.0, 0.5))

    def place(q, way):
        if way == "+z":
            return on_face(q[:, 1], q[:, 0])
        if way[1] == "z":
            return on_side(q[:, 0], q[:, 1])
        return on_side((q[:, 1] if way[1] == "x" else q[:, 0]) + 0.13 * WAY[way], q[:, 2] - 0.48)

    low = ease(0.56, 0.50, first[:, 2])
    tone = np.ones((len(p), 3)) * (1 - 0.25 * low)[:, None]
    return stock.shell("Anvil", place, 0.85 + 0.15 * low, tone)


WAY = {"+x": 0, "-x": 1, "+y": 2, "-y": 3}


def beak():
    """Short and blunt. Its upper side goes on from the face."""
    around = 40
    t = np.concatenate([[-0.35, 0.0], np.linspace(0.06, 0.94, 17), [0.975, 0.993, 1.0]])
    y = FRONT + (BEAK - FRONT) * t
    s = np.clip(t, 0, 1)
    half = 0.0475 * (1 - s**1.45) ** 0.62 + 0.0008
    top = FACE - 0.0015 - 0.010 * s**2.0
    low = 0.650 + 0.040 * s**0.85
    high = 0.5 * (top - low) * (1 - s**3.2) ** 0.45 + 0.0008
    middle = top - high * 1.0
    q = (np.arange(around) + 0.5) * TAU / around
    square = (0.36 + 0.55 * ease(0.0, 0.8, s))[:, None]
    a, b = (np.sign(v) * np.abs(v)[None] ** square for v in (np.cos(q), np.sin(q)))
    ring = np.stack(np.broadcast_arrays(half[:, None] * a, y[:, None], middle[:, None] + high[:, None] * b), axis=-1)
    ring += (0.0007 * rough_lumps(ring, 0.03, 5))[..., None] * np.stack([a, 0 * a, b], axis=-1)
    round_ = np.append(0, np.cumsum(np.linalg.norm(np.diff(ring, axis=1, append=ring[:, :1]), axis=2).max(axis=0)))
    uv = on_side(*np.meshgrid(-y + 0.1, round_, indexing="ij"))
    # Its back is bright where hooks and shoes are bent.
    tone = 1 + 0.9 * (ease(0.55, 1.0, b) * ease(-0.05, 0.30, s)[:, None])[..., None] * np.ones(3)
    rough = 1 - 0.35 * ease(0.55, 1.0, b) * ease(-0.05, 0.30, s)[:, None]
    return objects.shell("Beak", ring, uv, rough, tone)


def trunk(angle, z):
    """How far the block reaches. It is not quite round and wider at its foot."""
    r = 1 + 0.020 * np.sin(2 * angle + 0.4) + 0.012 * np.sin(3 * angle + 1.7) + 0.006 * np.sin(5 * angle + 0.3)
    return 0.5 * BLOCK * r * (1 + 0.030 * (0.25 - z))


def block():
    """Elm without its bark, that has cracked and been held by iron since."""
    around = 132
    q = np.arange(around) * TAU / around
    z = np.concatenate([[-DEEP], np.linspace(-0.02, HIGH - 0.012, 40), [HIGH - 0.004, HIGH - 0.0008]])
    cracks = [(0.7, 0.30, 0.008), (2.05, 0.50, 0.012), (3.6, 0.24, 0.007), (4.75, 0.38, 0.010), (5.7, 0.20, 0.005)]
    rings, dark = [], []
    for h in z:
        far = trunk(q, h) - 0.010 * ease(HIGH - 0.012, HIGH, h) ** 2
        line = np.zeros(around)
        for at, long, deep in cracks:
            off = (q - at - 0.05 * np.sin(17 * h + at) + np.pi) % TAU - np.pi
            open_ = np.exp(-((off / 0.030) ** 2)) * ease(HIGH - long, HIGH - 0.4 * long, h)
            line = np.maximum(line, deep / 0.012 * open_)
        p = np.column_stack([far * np.cos(q), far * np.sin(q), np.full(around, h)])
        far = far + 0.0028 * rough_lumps(p * [1, 1, 0.25], 0.045, 6) - 0.012 * line
        rings.append(np.column_stack([far * np.cos(q), far * np.sin(q), np.full(around, h)]))
        dark.append(line)
    # The end of the trunk is a skin of its own, and this one closes below it.
    rings.append(rings[-1] * [0.8, 0.8, 1] - [0, 0, 0.03])
    dark.append(dark[-1])
    z = np.append(z, HIGH + 0.03)
    loop = np.append(q, TAU)
    # Its chart goes round twice.
    uv = [np.column_stack([np.full(around + 1, (h + DEEP) / 0.45), 2 * loop / TAU]) for h in z]
    rings, dark = np.array(rings), np.array(dark)
    return objects.shell("Block", rings, np.array(uv), 1.0, side_tone(rings, dark))


def side_tone(p, dark):
    n, m = rough_lumps(p, 0.10, 7), rough_lumps(p * [1, 1, 0.3], 0.03, 8)
    tone = np.array([0.80, 0.72, 0.60]) * (1 + 0.16 * n + 0.08 * m)[..., None]
    # Black below the rim from dust and hands, brown and damp at the foot.
    tone = mix(tone, np.array([0.30, 0.27, 0.24]), 0.65 * ease(0.30, 0.50, p[..., 2] + 0.06 * n))
    damp = np.array([0.42, 0.33, 0.24]) * (1 + 0.1 * m)[..., None]
    tone = mix(tone, damp, 0.80 * ease(0.12, 0.01, p[..., 2] + 0.05 * n))
    return np.clip(tone * (1 - 0.88 * np.clip(dark, 0, 1))[..., None], 0.02, 1.95)


def top():
    """The end of the trunk, black with trodden scale round the iron."""
    rows, around = 26, 132
    q = np.linspace(0, TAU, around + 1)
    t = np.linspace(0.02, 1, rows)[:, None]
    far = trunk(q, HIGH) - 0.0098
    x, y = t * far * np.cos(q), t * far * np.sin(q)
    p = np.stack([x, y, 0 * x], axis=-1)
    axe = 0.0022 * rough_lumps(p * [1, 2.2, 1], 0.05, 9)
    p[..., 2] = HIGH - 0.0006 + axe * ease(1.0, 0.9, t) - 0.0030 * ease(0.93, 1.0, t)
    uv = np.stack([0.5 + x / TOP, 0.5 + y / TOP], axis=-1)
    near = np.maximum(np.abs(x) / 0.086, np.abs(y - 0.03) / 0.112)
    n = rough_lumps(p, 0.05, 10)
    clean = np.array([0.62, 0.55, 0.46]) * (1 + 0.15 * n)[..., None]
    tone = mix(clean, [0.20, 0.185, 0.17], 0.85 * ease(1.75, 1.0, near + 0.25 * n))
    return smithy.sheet(p, uv, 1.0, tone)


def end_chart(size=512):
    """Elm cut across, without the chopping of the block for heads."""
    pitch = TOP / size
    y, x = (np.mgrid[0:size, 0:size] + 0.5) * pitch - TOP / 2
    rng = np.random.default_rng(18)
    bend, fine = objects.noise(761, size, size, (34, 34)), objects.noise(762, size, size, (0.8, 0.8))
    u, v = x - 0.022, y + 0.017
    far, angle = np.hypot(u, 1.05 * v) * (1 + 0.05 * bend), np.arctan2(v, u)
    years = np.cumsum(rng.uniform(0.0018, 0.0046, 120))
    year = np.interp(far, years, np.arange(120))
    porous = np.exp(-(((year % 1) / 0.25) ** 2))
    ray = np.interp(angle % TAU, np.linspace(0, TAU, 700), rng.normal(size=700))
    split = np.zeros((size, size))
    for turn in np.append(rng.uniform(0, TAU, 9), [0.7, 2.05, 3.6, 4.75, 5.7]):
        long, wide = rng.uniform(0.08, 0.24), rng.uniform(0.0008, 0.0020)
        off = (angle - turn - 0.022 * np.sin(48 * far + turn) + np.pi) % TAU - np.pi
        near = np.exp(-((off * far / wide) ** 2)) * (np.abs(off) < 1)
        split = np.maximum(split, near * (1 - ease(0.6 * long, long, far)) * ease(0.0, 0.02, far))
    axe = objects.noise(763, size, size, (22, 6))
    tint = 0.94 + 0.08 * bend - 0.26 * porous + 0.07 * ray + 0.09 * fine + 0.10 * axe - 0.72 * split
    height = 0.00022 * axe - 0.00015 * porous - 0.0012 * split + 0.00004 * fine
    colour = hewn.silver(tint, 0.06 + 0.03 * bend + 0.05 * porous)
    return hewn.coarse(objects.chart(colour, 0.88 + 0.03 * fine, height, (pitch, pitch)))


def band():
    """Iron that was put on hot, with a lap where its ends are welded, and a
    few spikes that hold the anvil and the band."""
    around = 150
    q = np.arange(around) * TAU / around
    low, high = BAND
    line = [(low, -0.004), (low, 0.0036), (low + 0.0012, 0.0050),
            (high - 0.0012, 0.0050), (high, 0.0036), (high, -0.004)]  # fmt: skip
    rings = []
    for h, out in line:
        far = trunk(q, h) + out + 0.0022 * np.exp(-((((q - 2.6 + np.pi) % TAU - np.pi) / 0.11) ** 4)) * (out > 0)
        wave = 0.0010 * np.sin(7 * q + 1) + 0.0006 * np.sin(17 * q)
        rings.append(np.column_stack([far * np.cos(q), far * np.sin(q), h + wave]))
    rings = np.array(rings)
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(rings, axis=0), axis=2).mean(axis=1)))
    uv = np.stack(np.meshgrid(far, np.linspace(0, TAU, around + 1) * 0.214, indexing="ij"), axis=-1)
    uv = on_side(uv[..., 1], uv[..., 0] + 0.05)
    # A ring has a hole in the middle, so it is closed as a tube.
    return smithy.sheet(np.concatenate([rings, rings[:, :1]], axis=1), uv, 1.0, np.array([1.0, 0.92, 0.84]))


def skirt(turn, z):
    """Where the side of the iron lies in that direction at these heights."""
    a, b, c, square = shapes(z)
    u, v, n = np.cos(turn), np.sin(turn), 2 / square
    far = (np.abs(u) ** n + np.abs(v) ** n) ** (1 / n)
    return np.column_stack([a * u / far, c + b * v / far, z])


def spikes():
    """Driven into the block beside the foot of the anvil and hammered down on
    it, so that they hold it."""
    rng = np.random.default_rng(19)
    out = []
    for turn in (0.62, 2.45, 3.72, 5.62):
        z = np.array([0.512, 0.519, 0.526, 0.533, 0.540, 0.5455]) + rng.uniform(-0.0015, 0.0015)
        iron = skirt(turn, z)
        slope = unit(np.gradient(iron, axis=0))
        away = unit(iron[0] * [1, 1, 0] - [0, 0.5 * (BACK + FRONT), 0])
        off = unit(away - slope * (slope @ away)[:, None])
        broad = np.array([0.0105, 0.0105, 0.0105, 0.0110, 0.0120, 0.0135, 0.0145, 0.0130])
        thick = np.array([0.0095, 0.0095, 0.0095, 0.0085, 0.0075, 0.0060, 0.0048, 0.0036])
        foot = iron[0] + 0.0055 * away
        shaft = foot * [1, 1, 0] + np.array([[0, 0, 0.485], [0, 0, 0.503]])
        path = np.vstack([shaft, iron + 0.42 * thick[2:, None] * off])
        k, more = np.arange(len(path)), np.linspace(0, len(path) - 1, 22)
        path = np.column_stack([smooth(more, k, path[:, i]) for i in range(3)])
        path += np.cross(away, [0, 0, 1.0]) * (0.006 * rng.normal() * ease(2, 7, more))[:, None]
        broad, thick = np.interp(more, k, broad), np.interp(more, k, thick)
        out.append(smithy.bar("Spike", path, np.cross(away, [0, 0, 1.0]), broad, thick,
                              lambda u, v: on_side(u + 0.2, v + 0.02), 12, 0.4, 0.03, 7))  # fmt: skip
    return out


def main():
    iron, horn = body(), beak()
    size, _ = smithy.heart([iron, horn])
    black = [hewn.packed(*it) for it in (iron, horn, band(), *spikes())]
    side, end = smithy.thrifty(*block()), smithy.thrifty(*top())
    parts = [("metal", iron_chart(), black), ("wood", side_chart(), [side]), ("wood", end_chart(), [end])]
    objects.write(Path(sys.argv[-1]), parts)
    print(f"The face lies at z = {FACE:.3f} and is {WIDE:.3f} by {BACK - FRONT:.3f} m")
    print(f"The iron weighs about {IRON * size:.0f} kg")


if __name__ == "__main__":
    main()
