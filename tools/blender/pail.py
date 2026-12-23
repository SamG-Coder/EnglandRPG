"""A pail of cleft staves with hazel hoops, its iron handle and the water in
it, for the living village.

    blender.exe tools/blender/pail.py fixtures/life

The parts are the pail, the handle and the water. The handle has its own
origin in the middle of its hinge, 0.255 m above the outside of the bottom, and
stands upright. The hinge lies along X.

E: wooden troughs and tubs are among what the houses of Wharram are thought to
have held (S. Wrathmell, A History of Wharram Percy, 2012, p. 336). Buckets of
medieval Perth had cleft staves, nearly all of them oak, with the bottom in a
groove and one to three hoops (A. Curteis, C. Morris and N. Bogdan, The worked
wood, in Perth High Street Archaeological Excavation, fascicule 2, pp. 224 to
238). Iron loops with a plate on each arm held the hooked ends of a handle on a
bucket or a pot (J. Franklin and I. Goodall, The iron, the same, p. 171). R:
hoops of split hazel whose ends lock into each other, and an iron bow. C: all
numbers, that the hoops are four in two pairs, the wear, and that the staves
have the grain of ash.
"""
from pathlib import Path
import sys

import numpy as np

import farm_wood as wood
import objects
from farm_wood import HAZEL, IRON, SPLIT, TAU
from hewn import ease

HIGH, FOOT, TOP, WALL = 0.270, 0.120, 0.145, 0.0125  # the staves, with the radii of the outside
STAVES = 13
BOTTOM = (0.018, 0.031)  # the board stands above the ground, in a groove
HINGE, GRIP, SPAN = 0.255, 0.170, 0.1535  # the axis of the handle, the hand above it, and half its width
WATER = 0.210
HOOPS = (0.036, 0.063, 0.190, 0.217)
HOOP = (0.021, 0.0062)


def radius(z):
    return FOOT + (TOP - FOOT) * z / HIGH


def stave(rng, k):
    """One stave from its foot over the rim and down the inside."""
    wide = TAU / STAVES
    a = k * wide + wide * np.array([-0.5, -0.487, -0.46, -0.25, 0, 0.25, 0.46, 0.487, 0.5])
    # A joint is a small groove, inside and outside.
    sink = np.array([0.0016, 0.0008, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0008, 0.0016])
    # Each is a little longer or shorter and stands in or out by a hair.
    top = HIGH + rng.uniform(-0.0015, 0.0015)
    off = rng.normal(0, 0.0005)
    z = np.array([0.0006, 0.004, 0.05, 0.10, 0.15, 0.20, 0.24, top - 0.0035, top - 0.0010])
    out = radius(z) + off - np.array([0.0022, 0.0002, 0, 0, 0, 0, 0, 0.0002, 0.0014])
    wear = 0.0018 * rng.uniform(0.2, 1.0) * np.exp(-((np.linspace(-1, 1, 9) - rng.uniform(-0.6, 0.6)) ** 2) / 0.25)
    zi = np.array([top - 0.0010, top - 0.0035, 0.22, 0.17, 0.12, 0.07, BOTTOM[1] - 0.004])
    inner = radius(zi) - WALL + off * 0.5 + np.array([0.0014, 0.0002, 0, 0, 0, 0, 0])
    grid = []
    for zz, rr, way in [
        *((h, r, 1) for h, r in zip(z, out, strict=True)), *((h, r, -1) for h, r in zip(zi, inner, strict=True))
    ]:
        r = rr - way * sink
        h = zz - wear * (zz > HIGH - 0.02)
        grid.append(np.stack([r * np.cos(a), r * np.sin(a), np.broadcast_to(h, a.shape)], axis=1))
    grid = np.array(grid)
    # Up the outside and down the inside the grain goes on over the rim.
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(grid[:, 4], axis=0), axis=1)))
    across = 0.128 * (a - a[4]) * rng.choice([-1, 1])
    middle = rng.uniform(0.034, wood.ROUND - 0.034)
    uv = wood.on_ash((middle + across) / wood.ROUND, rng.uniform(0, wood.GRAIN) + (run * rng.choice([-1, 1]))[:, None])
    # Wet at the foot and inside, bleached above, dark in the joints.
    height = np.concatenate([z, zi])[:, None]
    inside = np.concatenate([np.zeros(len(z)), np.ones(len(zi))])[:, None]
    shade = rng.uniform(0.70, 0.98) * np.array([1.0, rng.uniform(0.86, 0.91), rng.uniform(0.70, 0.82)])
    wet = np.maximum(0.55 * ease(0.050, 0.0, height), 0.62 * inside * ease(0.235, 0.205, height))
    dark = 1 - 0.45 * np.array([1, 0.35, 0, 0, 0, 0, 0, 0.35, 1])
    tint = wood.mix(np.ones((*grid.shape[:2], 3)), [0.52, 0.45, 0.38], np.broadcast_to(wet, grid.shape[:2]))
    tint = tint * shade * dark[None, :, None]
    # Hands and ropes have rubbed the rim.
    rough = 1 - 0.28 * ease(0.255, 0.268, height) * np.ones(9) - 0.18 * wet
    v, faces = wood.skin(grid, uv, rough, 1.0, (False, False), closed=False)[0]
    v[:, 8:11] = tint.reshape(-1, 3)
    # From one stave to the next the skin is seen from outside.
    return v, faces[:, ::-1]


def board(z, up, rng):
    """The bottom: two boards beside each other in the groove."""
    r = radius(z) - WALL + 0.003
    parts = []
    for side in (-1, 1):
        x = np.linspace(-1, 1, 15)
        edge = np.sqrt(1 - np.clip(x, -0.9999, 0.9999) ** 2)
        rings = np.stack(
            [
                np.stack([r * x, np.full(15, side * 0.0006), np.full(15, z)], axis=1),
                np.stack([r * x, side * r * edge * 0.5, np.full(15, z)], axis=1),
                np.stack([r * x, side * r * edge, np.full(15, z)], axis=1)
            ]
        )
        if (side > 0) == up:
            rings = rings[::-1]
        uv = wood.on_ash(0.5 + (rings[..., 1] - side * 0.5 * r) * 0.75 / wood.ROUND, rings[..., 0] + 0.3 * side)
        parts += wood.skin(
            rings, uv, 1.05, np.array([0.42, 0.33, 0.24]) * rng.uniform(0.9, 1.1), (False, False), closed=False
        )
    return parts


def hoop(rng, z, k):
    """A hazel rod, split in two and bent round with its bark outside. Its
    ends are notched and hold each other."""
    start = rng.uniform(0, TAU)
    lap = 0.42
    n = 60
    a = start + np.linspace(0, TAU + lap, n)
    t = np.linspace(0, 1, n) * (TAU + lap)
    above = np.maximum(ease(TAU - 0.10, TAU + 0.06, t), 0)
    far = radius(z) + 0.5 * HOOP[1] + 0.0002 + 0.0052 * above + 0.0004 * rng.normal(0, 1, n).cumsum() / np.sqrt(n)
    high = z + 0.0016 * np.sin(2 * a + k) + 0.0030 * np.sin(a - start) * (0.5 if k % 2 else -0.4)
    path = np.stack([far * np.cos(a), far * np.sin(a), high], axis=1)
    out = np.stack([np.cos(a), np.sin(a), np.full(n, 0.09 * -1)], axis=1)
    wide = HOOP[0] * rng.uniform(0.9, 1.06) * np.interp(
        t, [0, 0.10, TAU + lap - 0.16, TAU + lap], [0.45, 1.0, 1.0, 0.40]
    )
    # A notch on each end, in the other edge.
    notch = np.exp(-(((t - 0.18) / 0.035) ** 2)) + np.exp(-(((t - TAU - 0.22) / 0.035) ** 2))
    wide = wide * (1 - 0.34 * notch)
    around = 10
    ahead, side, out = wood.frame(path, out)
    q = np.array([-1.0, -0.86, -0.5, 0, 0.5, 0.86, 1.0, 0.7, 0, -0.7])
    rise = np.array([-0.40, 0.05, 0.42, 0.52, 0.42, 0.05, -0.40, -0.5, -0.5, -0.5])
    rings = (
        path[:, None] + (0.5 * wide[:, None] * q)[..., None] * side[:, None]
        + (HOOP[1] * rise)[None, :, None] * out[:, None]
    )
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    # The bark is on the round side and the split side is bare wood.
    back = wood.along(HAZEL, run, 0.09 * k)
    v = np.zeros((n, around + 1, 2))
    q_, seven = np.append(q, q[0]), np.arange(around + 1)
    v[:] = wood.on(HAZEL, 0.0130 * q_, back[:, None])
    shells = wood.skin(rings, v, 1.0, np.array([1.0, 1.0, 1.0]) * rng.uniform(0.85, 1.15), (True, True))
    p = shells[0][0].reshape(n, around + 1, 16)
    p[:, (seven >= 7) & (seven <= 9), 12:14] = wood.on(SPLIT, 0.0130 * q_[7:10], back[:, None])
    return shells


def eyes():
    """A strap of iron on each side whose upper end is bent round the handle."""
    parts = []
    for side in (-1, 1):
        base = radius(0.225) + 0.0016
        z = np.array([0.166, 0.172, 0.180, 0.195, 0.210, 0.225, 0.238])
        x = radius(z) + 0.0018 + np.where(z < 0.232, 0.0, 0.0008) + np.interp(
            z, [0.166, 0.176, 0.182, 0.226, 0.236], [0.0, 0.0002, 0.0066, 0.0066, 0.0010]
        )
        # The eye stands out over the hoops and goes round the hinge.
        q = np.linspace(-2.2, 2.35, 13)
        ex, ez = SPAN - 0.0005 + 0.0072 * np.cos(q) * -1, HINGE + 0.0072 * np.sin(q)
        path = np.concatenate([np.stack([x, z], axis=1), np.stack([ex, ez], axis=1)])
        # Between the strap and the eye the iron runs on without a corner.
        path[len(z) - 1] = [0.5 * (path[len(z) - 2, 0] + ex[0]), 0.5 * (path[len(z) - 2, 1] + ez[0])]
        full = np.stack([side * path[:, 0], np.zeros(len(path)), path[:, 1]], axis=1)
        step = np.gradient(full, axis=0)
        out = np.stack([side * step[:, 2], np.zeros(len(path)), -side * step[:, 0]], axis=1)
        wide = np.interp(
            np.arange(len(path)), [0, 1, 2, 6, 8, len(path) - 1], [0.010, 0.017, 0.019, 0.016, 0.011, 0.010]
        )
        parts += wood.strip(full, out, wide, 0.0032, IRON, (0.02 * side, 0.0), corner=0.4, around=10)
        parts += wood.stud(
            [side * (radius(0.1735) + 0.0034), 0, 0.1735], [side, 0, 0.09], 0.0046, 0.0024, IRON, (0.03 * side, 0.03)
        )
        parts += wood.stud(
            [side * (base + 0.0084), 0, 0.203], [side, 0, 0.09], 0.0046, 0.0024, IRON, (0.03 * side, -0.03)
        )
    return parts


def pail():
    rng = np.random.default_rng(13)
    parts = [stave(rng, k) for k in range(STAVES)]
    parts += board(BOTTOM[1], True, rng) + board(BOTTOM[0], False, rng)
    for k, z in enumerate(HOOPS):
        parts += hoop(rng, z, k)
    return parts + eyes()


def handle():
    """A bow of iron about its hinge, flat where it lies in the hand."""
    q = np.linspace(-1, 1, 41)
    # From the hook on one side over the hand to the other.
    angle = 0.5 * np.pi * (1 - q)
    x = SPAN * np.sign(np.cos(angle)) * np.abs(np.cos(angle)) ** 0.86
    z = GRIP * np.sin(angle) ** 0.80
    path = np.stack([x, 0.0012 * np.sin(5 * q), z], axis=1)
    path[:, 2] -= 0.006 * np.exp(-((path[:, 0] / 0.045) ** 4))  # the weight has bent it a little
    path[:, 2] += 0.006
    # Each end goes through its eye from outside and is bent up as a hook.
    hooks = []
    for side in (-1, 1):
        t = np.linspace(0, 1, 7)
        hooks.append(
            np.stack(
                [
                    side * (SPAN + 0.0004 - 0.013 * np.sin(np.pi * 0.5 * t) + 0.002 * t), 0.0 * t,
                    -0.0055 * np.sin(np.pi * t) + 0.012 * t**2
                ], axis=1
            )
        )
    path = np.concatenate([hooks[0][:0:-1], path[1:-1], hooks[1][1:]])
    n = len(path)
    s = np.abs(np.linspace(-1, 1, n))
    grip = np.exp(-((path[:, 0] / 0.048) ** 6)) * (path[:, 2] > 0.10)
    wide = np.interp(s, [0, 0.75, 0.93, 1], [0.0092, 0.0084, 0.0070, 0.0040]) + 0.0068 * grip
    thick = np.interp(s, [0, 0.75, 0.93, 1], [0.0088, 0.0084, 0.0068, 0.0036]) - 0.0012 * grip
    out = np.stack([path[:, 0], np.zeros(n), path[:, 2] - 0.02], axis=1)
    ahead, side, out = wood.frame(path, out)
    around = 10
    a = np.arange(around) * TAU / around
    dent = 1 + 0.030 * objects.noise(77, n, around, (2.0, 2.0))
    rings = (
        path[:, None] + (0.5 * wide[:, None] * np.cos(a) * dent)[..., None] * side[:, None]
        + (0.5 * thick[:, None] * np.sin(a) * dent)[..., None] * out[:, None]
    )
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    back = wood.along(IRON, run)
    shine = wood.mix(
        np.ones((n, around + 1, 3)), [1.9, 1.85, 1.8], 0.8 * np.broadcast_to(grip[:, None], (n, around + 1))
    )
    rough = 1 - 0.38 * grip[:, None] * np.ones(around + 1)
    shells = wood.skin(
        rings, wood.on(IRON, 0.05 * np.linspace(-1, 1, around + 1), back[:, None]), rough, 1.0, (True, True),
        end_uv=wood.on(IRON, 0.001 * np.arange(around + 1), 0.0)
    )
    shells[0][0][:, 8:11] = shine.reshape(-1, 3)
    return shells


def water():
    """Still water. It creeps up the wood by a hair. Seen from above it only
    shows the sky and the dark of the pail."""
    around = 48
    a = np.arange(around) * TAU / around
    edge = radius(WATER) - WALL + 0.0012
    r = edge * np.array([1.0, 0.975, 0.93, 0.70, 0.35, 0.02])
    z = WATER + np.array([0.0016, 0.0004, 0.0, 0.0, 0.0, 0.0])
    rings = np.stack(
        [np.stack([rr * np.cos(a), rr * np.sin(a), np.full(around, zz)], axis=1) for rr, zz in zip(r, z, strict=True)]
    )
    uv = np.stack(
        np.broadcast_arrays((np.linspace(0.1, 0.9, around + 1))[None], np.linspace(0.1, 0.9, len(r))[:, None]), axis=-1
    )
    shells = wood.skin(rings, uv, 1.0, 1.0, (False, True))
    lid = shells[1][0]
    lid[:, 12:14] = 0.5
    for v, _ in shells:
        v[:, 7] = 0.02
    return shells


def dark_water(n=16):
    """Clear water over brown wood is nearly black, and its face is smooth."""
    return objects.chart(np.ones((n, n, 3)) * [30, 26, 19], np.full((n, n), 0.035), np.zeros((n, n)), (0.01, 0.01))


def main():
    parts = [pail(), handle(), water()]
    for name, shells in zip(("pail", "handle", "water"), parts, strict=True):
        print(f"{name}: {wood.count(shells)} triangles")
    objects.write(
        Path(sys.argv[-1]) / "pail.bin",
        [
            ("wood", wood.atlas(), wood.packed(parts[0])), ("metal", None, wood.packed(parts[1])),
            ("other", dark_water(), wood.packed(parts[2]))
        ]
    )


if __name__ == "__main__":
    main()
