"""Folded cloth and bundles, for things that have no model of their own.

    blender.exe tools/blender/bundles.py -- FITTED fixtures/life

FITTED is the folder of a fitted man. The weave is the one of his clothes,
which tools/people/wardrobe/textile.py makes, at half its fineness. The dye of
a folded garment stands in assets/life/objects.json.
"""
from pathlib import Path
import sys

import numpy as np

import objects

TAU = 2 * np.pi
#: Metres of cloth in one repeat of each weave, as in shaders/fabric.glsl.
LINEN, WOOL = 0.07658, 0.0896
SACKING = np.array([0.42, 0.30, 0.185])
CORD = np.array([0.30, 0.205, 0.115])


def weave(path):
    """The three planes of a fitted cloth, each texel the mean of four."""
    raw = np.fromfile(path, dtype=np.uint8)
    w, h = np.frombuffer(raw[:8].tobytes(), dtype="<u4")
    planes = raw[8:].reshape(3, h, w, 4).astype(float)
    small = planes.reshape(3, h // 2, 2, w // 2, 2, 4).mean(axis=(2, 4))
    small[1, :, :, :3] -= 127.5
    small[1, :, :, :3] *= 127.5 / np.linalg.norm(small[1, :, :, :3], axis=2, keepdims=True)
    small[1, :, :, :3] += 127.5
    # Fine steps are lost on nobody and make the file a third smaller.
    small[0] = np.round(small[0] / 3) * 3
    small[2] = np.round(small[2] / 5) * 5
    return [np.clip(np.round(p), 0, 255).astype(np.uint8) for p in small]


def waves(rng, p, length, size, count=7):
    """Soft unevenness over a surface, about so long and so high."""
    total = 0
    for _ in range(count):
        way = rng.uniform(0, TAU)
        k = TAU / (length * rng.uniform(0.7, 1.6))
        along = p[..., 0] * np.cos(way) + p[..., 1] * np.sin(way)
        total = total + np.sin(k * along + rng.uniform(0, TAU))
    return size * total / np.sqrt(count)


def fold(rng, size, thick, base, repeat):
    """One layer of a folded garment: round at its folds, uneven on top."""
    around = 128
    a = np.arange(around) * TAU / around
    c, s = np.cos(a), np.sin(a)
    # A rectangle with round corners, never quite straight.
    edge = (np.abs(c) ** 7 + np.abs(s) ** 7) ** (-1 / 7)
    loose = sum(rng.normal() * np.cos(n * a + rng.uniform(0, TAU)) for n in (2, 3, 4, 5, 7))
    half = np.array(size) / 2 * rng.uniform(0.97, 1.02, 2)
    rim = np.stack([c * edge * half[0], s * edge * half[1]], axis=1)
    rim *= 1 + 0.004 * loose[:, None]
    bend = np.linspace(-np.pi / 2, np.pi / 2, 9)
    inset = thick / 2 * (1 - np.cos(bend)) / half.min()
    scale = np.concatenate([[0.3, 0.8], 1 - inset, [0.93, 0.86, 0.77, 0.66, 0.54, 0.41, 0.27, 0.12]])
    level = np.concatenate([[0, 0], thick / 2 * (1 + np.sin(bend)), np.full(8, thick)])
    turn = np.radians(rng.normal(0, 1.1))
    shift = rng.normal(0, 0.0035, 2)
    flat = scale[:, None, None] * rim
    way = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
    place = flat @ way.T + shift
    calm = np.clip((1 - scale) / 0.3, 0, 1)
    uneven = waves(rng, place, 0.11, 0.0017) + waves(rng, place, 0.045, 0.0004)
    droop = -0.0022 * np.clip(scale, 0, 1) ** 6
    z = base + level[:, None] + (level / thick)[:, None] * (uneven * (0.35 + 0.65 * calm[:, None])
                                                          + droop[:, None])  # fmt: skip
    rings = np.dstack([place, z])
    # The cloth runs on over the edge, so its map does too.
    length = np.linalg.norm(rim, axis=1)
    path = np.append(0, np.cumsum(np.hypot(np.diff(scale)[:, None] * length,
                                           np.diff(z, axis=0)).mean(axis=1)))  # fmt: skip
    path = path[-1] - path + scale[-1] * length.mean()
    ray = rim / length[:, None]
    uv = path[:, None, None] * ray / repeat + rng.uniform(0, 1, 2)
    uv = np.concatenate([uv, uv[:, :1]], axis=1)
    worn = 1 + 0.10 * np.exp(-(((scale - 0.985) / 0.02) ** 2))[:, None] * (level > thick / 3)[:, None]
    worn = worn * (1 + waves(rng, place, 0.09, 0.02))
    return objects.shell("Fold", rings, uv, 1.0, np.repeat(worn[:, :, None], 3, axis=2))


def folded(seed, size, thick, layers, repeat):
    rng = np.random.default_rng(seed)
    return [fold(rng, size, thick, i * thick * 0.93, repeat) for i in range(layers)]


def tube(path, radius, repeat, tint):
    """A cord along these points. Its ends are shut."""
    path = np.asarray(path)
    ahead = np.gradient(path, axis=0)
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    side = np.cross(ahead, [0.31, 0.22, 0.93])
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    up = np.cross(ahead, side)
    around = 10
    a = np.arange(around) * TAU / around
    ring = np.cos(a)[None, :, None] * side[:, None] + np.sin(a)[None, :, None] * up[:, None]
    # Two strands laid round each other.
    step = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    lay = 1 + 0.14 * np.abs(np.cos(a[None] + step[:, None] / radius * 0.55))
    rings = path[:, None] + radius * lay[:, :, None] * ring
    uv = np.empty((len(path), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, TAU * radius / repeat, around + 1)
    uv[:, :, 1] = step[:, None] / repeat
    return objects.shell("Cord", rings, uv, 1.0, np.broadcast_to(tint, (len(path), around, 3)))


def lash(centre, radii, height, turns, radius, ends):
    """Cord wound round something along +Z. ends are the ways of its two ends."""
    a = np.linspace(0, turns * TAU, int(turns * 40))
    p = np.stack([radii[0] * np.cos(a), radii[1] * np.sin(a),
                  height * (a / a[-1] - 0.5)], axis=1) + centre  # fmt: skip
    tail = np.linspace(0, 1, 14)[1:, None]
    start, end = np.asarray(ends)
    start = p[0] + tail[::-1] * start[0] + tail[::-1] ** 2 * start[1]
    end = p[-1] + tail * end[0] + tail**2 * end[1]
    return tube(np.vstack([start, p, end]), radius, LINEN, CORD)


def bundle():
    """A cloth gathered round something and tied. Its four corners stand up."""
    rng = np.random.default_rng(1368)
    around = 192
    a = np.arange(around) * TAU / around
    # Radius and height from the ground to the neck, then out and back.
    profile = np.array([
        (0.030, 0.000), (0.070, 0.001), (0.096, 0.007), (0.113, 0.021), (0.122, 0.040),
        (0.124, 0.058), (0.119, 0.077), (0.106, 0.095), (0.087, 0.111), (0.066, 0.123),
        (0.046, 0.132), (0.031, 0.139), (0.0215, 0.145), (0.0185, 0.150), (0.0195, 0.155),
        (0.027, 0.162), (0.040, 0.171), (0.055, 0.181), (0.066, 0.190), (0.0655, 0.1915),
        (0.052, 0.183), (0.036, 0.172), (0.022, 0.163), (0.008, 0.158),
    ])  # fmt: skip
    fine = np.linspace(0, len(profile) - 1, 92)
    r, z = (np.interp(fine, np.arange(len(profile)), profile[:, i]) for i in range(2))
    for _ in range(2):
        r[1:-1] = 0.25 * r[:-2] + 0.5 * r[1:-1] + 0.25 * r[2:]
        z[1:-1] = 0.25 * z[:-2] + 0.5 * z[1:-1] + 0.25 * z[2:]
    row = np.arange(len(r))
    over = np.interp(row, [0, 62, 74, 91], [0, 0.02, 1, 1])
    # Pleats run together towards the neck.
    pleat = sum(size * np.cos(n * a + phase + 0.5 * np.sin(2 * a + phase)) for n, size, phase in
                ((7, 0.5, 0.4), (11, 0.7, 2.1), (17, 0.55, 4.0), (23, 0.3, 1.2)))  # fmt: skip
    tight = np.clip((z - 0.025) / 0.10, 0, 1) ** 1.5
    lump = 1 + 0.035 * np.cos(2 * a + 0.7) + 0.022 * np.cos(3 * a + 2.0) + 0.012 * np.cos(5 * a)
    shape = r[:, None] * (1 + (lump - 1) * (1 - over[:, None])) * (1 + 0.075 * tight[:, None] * pleat)
    corner = np.clip(np.cos(2 * (a + 0.3)), 0, 1) ** 2 + 0.35 * np.clip(-np.cos(2 * (a + 0.3)), 0, 1)
    flare = np.clip((row - 64) / 12, 0, 1) * np.clip((r - 0.0195) / 0.046, 0, 1)
    shape = shape * (1 + 0.45 * flare[:, None] * (corner - 0.45))
    rise = z[:, None] + 0.022 * flare[:, None] * (corner - 0.3) + 0.004 * flare[:, None] * pleat
    rings = np.stack([shape * np.cos(a), shape * np.sin(a), rise], axis=2)
    soft = waves(rng, rings[:, :, :2], 0.07, 0.0011)
    rings[:, :, 2] += soft * np.clip(z / 0.02, 0, 1)[:, None] * (1 - over)[:, None]
    path = np.append(0, np.cumsum(np.hypot(np.diff(r), np.diff(z)))) + r[0]
    uv = np.empty((len(r), around + 1, 2))
    ring = np.append(a, TAU)
    # The square cloth lies under the thing and is drawn up on all sides.
    uv[:, :, 0] = path[:, None] * np.cos(ring) / LINEN
    uv[:, :, 1] = path[:, None] * np.sin(ring) / LINEN
    depth = 1 - 0.22 * tight[:, None] * np.clip(-pleat, 0, 1.2)
    dirt = 1 - 0.20 * np.exp(-z / 0.012)[:, None]
    tint = (depth * dirt)[:, :, None] * SACKING
    body = objects.shell("Bundle", rings, uv, 1.0, tint)
    hang = [[[0.010, -0.026, 0], [0.012, 0, -0.016]], [[0.012, 0.030, 0.004], [0.012, 0.004, -0.020]]]
    return [body, lash([0, 0, 0.150], (0.0205, 0.0205), 0.0065, 2.2, 0.0019, hang)]


def roll():
    """A long thing, such as a sword, wound into a strip of cloth."""
    rng = np.random.default_rng(1369)
    around, rows, length = 96, 260, 0.90
    a = np.arange(around) * TAU / around
    t = np.linspace(0, 1, rows)
    z = (t - 0.18) * length
    # A cross behind the grip makes it broad there, and the point is narrow.
    broad = 0.030 + 0.038 * np.exp(-(((z - 0.02) / 0.035) ** 2)) - 0.010 * t
    flat = 0.022 + 0.005 * np.exp(-(((z - 0.02) / 0.05) ** 2)) - 0.006 * t
    shut = np.sqrt(np.clip(1 - (np.clip(np.abs(t - 0.5) - 0.482, 0, 1) / 0.0185) ** 2, 0.02, 1))
    ties = np.array([-0.075, 0.13, 0.42, 0.63])
    pinch = 1 - 0.16 * sum(np.exp(-(((z - at) / 0.011) ** 2)) for at in ties)
    # Each turn of the strip lies over the one before.
    wind = (a / TAU + z[:, None] / 0.115) % 1.0
    lap = 0.0030 * wind - 0.0030 * np.clip((wind - 0.94) / 0.06, 0, 1)
    uneven = waves(rng, np.dstack(np.broadcast_arrays(a * 0.03, z[:, None])), 0.05, 0.0009)
    x = ((broad * pinch * shut)[:, None] + lap + uneven) * np.cos(a)
    y = ((flat * pinch * shut)[:, None] + lap + uneven) * np.sin(a)
    rings = np.dstack([x, y, np.broadcast_to(z[:, None], x.shape)])
    uv = np.empty((rows, around + 1, 2))
    girth = 0.19
    ring = np.linspace(0, 1, around + 1)
    # The threads follow the strip, which runs round at a slant.
    uv[:, :, 0] = (ring * girth * 0.86 + z[:, None] * 0.5) / LINEN
    uv[:, :, 1] = (z[:, None] * 0.86 - ring * girth * 0.5) / LINEN
    shade = 1 - 0.30 * np.exp(-((wind - 0.985) / 0.02) ** 2) - 0.10 * np.exp(-((wind - 0.03) / 0.04) ** 2)
    tint = shade[:, :, None] * SACKING
    cords = []
    # The ends run along it, so that it can lie flat on either side.
    along = [[[0.002, 0.003, -0.026], [0.003, 0.002, -0.004]], [[0.002, -0.002, 0.030], [0.004, -0.003, 0.004]]]
    for at in ties:
        i = np.argmin(np.abs(z - at))
        radii = ((broad * pinch)[i] + 0.0032, (flat * pinch)[i] + 0.0032)
        cords.append(lash([0, 0, at], radii, 0.006, 2, 0.0017, along))
    return [objects.shell("Roll", rings, uv, 1.0, tint), *cords]


if __name__ == "__main__":
    fitted, dest = map(Path, sys.argv[-2:])
    linen, wool = (weave(fitted / f"{name}.maps") for name in ("short-linen", "blue-twill"))
    shirt = folded(3, (0.30, 0.23), 0.0085, 4, LINEN)
    cote = folded(5, (0.35, 0.26), 0.0150, 4, WOOL)
    objects.write(dest / "folded-linen.bin", [("linen", linen, shirt)])
    objects.write(dest / "folded-wool.bin", [("wool", wool, cote)])
    objects.write(dest / "bundle.bin", [("linen", linen, bundle())])
    objects.write(dest / "long-bundle.bin", [("linen", linen, roll())])
