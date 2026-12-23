"""A hay fork, a dung fork, a hay rake, a birch broom and a curry comb for the
living village.

    blender.exe tools/blender/stable_tools.py [NAME ...] fixtures/life

The tools with a long handle have their origin at its free end and lie along
+Z. The tines of both forks bend towards +X, and the teeth of the rake look to
-X. The curry comb is held at the origin with its teeth to +X.

E: curry combs were found at Wharram, and dung went to the fields in carts
(S. Wrathmell, A History of Wharram Percy, 2012, p. 320). A villager of Wharram
le Street owned "1 leye and 1 iron fork" in 1481 (the same, p. 342). A curry
comb of the later 13th century from Perth is a half round sheet of iron, 143 mm
wide, 54 by 23 mm in section, with serrated edges. Its arms are riveted to the
back, and commonly there were two or three of them (J. Franklin and I. Goodall,
The iron, in Perth High Street Archaeological Excavation, fascicule 2, pp. 129
to 132, cat. no. 56). R: its tang and wooden handle, which are lost, and a fork
for dung of wood with iron on its tines. C: the forked pole of ash, the broom,
the wear, the dirt and every measure that is not named above.
"""
from pathlib import Path
import sys

import numpy as np

import farm_wood as wood
import objects
from farm_wood import CORD, GRIME, HAZEL, IRON, SPLIT, TAU, TWIGS, back, unit
from hewn import ease

# The hay fork.
HAY, CROTCH = 1.70, 1.275  # its length, and where the tines part
SPREAD, LEAN = 0.108, 0.070  # of the points: to each side and towards +X
# The dung fork.
DUNG, BAR = 1.45, 1.065  # its length, and the middle of the crosspiece
TINES, HOOK = (-0.100, 0.0, 0.100), 0.075  # their places, and how far they bend towards +X
# The rake.
RAKE, HEAD = 1.75, 1.722  # its length, and the middle of the head
WIDTH, TEETH, PRONG = 0.60, 13, 0.088  # of the head, how many teeth, and how long they are
HOOP = (0.185, 1.485)  # where the bow goes into the head, to each side, and through the handle
# The broom.
BROOM, BUTT = 1.35, 0.76  # its length, and where the twigs begin
TIES = (0.800, 0.868, 0.935)
# The curry comb.
COMB_Z, COMB_X = 0.152, 0.018  # the middle of the blade and its back
BLADE, ROUND, DEEP = 0.143, 0.027, 0.023  # its width, the radius of its bow and the depth of it
TOOTH = (0.0051, 0.0036)  # from one to the next, and how long they are
GRIP = (-0.060, 0.058)


def rows(a, b, step):
    return np.linspace(a, b, max(2, int(round((b - a) / step)) + 1))


def binding(low, turns, radius, thick, seed, squash=1.0, up=(0, 0, 1), field=CORD, wide=None, tint=1.0):
    """Cord wound round a pole, turn beside turn. radius is a function of
    metres along +Z and squash how much wider it is along Y."""
    rng = np.random.default_rng(seed)
    a = np.linspace(0, TAU * turns, int(14 * turns) + 1)
    wide = wide or 2 * thick
    z = low + a / TAU * wide * 1.02 + rng.normal(0, 0.0003, len(a))
    r = radius(z) + 0.7 * thick
    path = np.stack([-r * np.cos(a), squash * r * np.sin(a), z], axis=1)
    return wood.strip(
        path, unit(path * [1, 1, 0]), wide, 1.7 * thick, field, (0, 0.003 * seed), tint, 1.0, 0.8, around=8
    )


def coat(path, radius, seed, amount, squash=1.0, tint=1.0, around=26):
    """Dirt that has dried on a stick: a second skin which lies partly below
    the first and stands out in lumps."""
    path = np.asarray(path, dtype=float)
    _, side, up = wood.frame(path, (0, 1, 0))
    radius, amount = np.broadcast_to(radius, len(path)), np.broadcast_to(amount, len(path))
    a = np.arange(around) * TAU / around
    lump = (
        objects.noise(seed, max(8, len(path)), around, (4.2, 3.0))[: len(path)]
        + 0.5 * objects.noise(seed + 1, max(8, len(path)), around, (1.5, 1.2))[: len(path)]
    )
    far = radius[:, None] + 0.0021 * lump + amount[:, None]
    rings = (
        path[:, None] + (far * np.cos(a))[..., None] * side[:, None]
        + (squash * far * np.sin(a))[..., None] * up[:, None]
    )
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    uv = wood.on(
        GRIME, back(run + 0.03 * seed, 0.115)[:, None], 0.024 * (1 - 2 * np.abs(2 * np.arange(around + 1) / around - 1))
    )
    return wood.skin(
        rings, uv, 1.0, tint, (True, True), end_uv=np.repeat(wood.on(GRIME, 0.0, 0.0)[None], around + 1, axis=0)
    )


def crust(rng, middle, size, out, tint=1.0):
    """A clod that has dried on: a flat cap, thickest in its middle. size is
    along Z, across and outwards."""
    out = unit(np.asarray(out, dtype=float))
    side = unit(np.cross(out, [0.3, 1.0, 0.2]))
    up = np.cross(side, out)
    a = np.arange(12) * TAU / 12
    share = np.array([1.12, 1.0, 0.80, 0.52, 0.22])
    high = np.array([-0.35, 0.10, 0.62, 0.92, 1.0])
    ragged = (
        1 + 0.16 * np.cos(2 * a + rng.uniform(0, TAU)) + 0.12 * np.cos(3 * a + rng.uniform(0, TAU))
        + rng.normal(0, 0.06, 12)
    )
    r = share[:, None] * ragged
    rings = (
        np.asarray(middle) + (size[0] * r * np.cos(a))[..., None] * side + (size[1] * r * np.sin(a))[..., None] * up
        + (size[2] * high)[:, None, None] * out + rng.normal(0, 0.05 * size[2], (5, 12, 1)) * out
    )
    turn = np.append(a, TAU)
    at = rng.uniform(-0.06, 0.06), rng.uniform(-0.004, 0.004)
    uv = wood.on(
        GRIME, at[0] + (size[0] * share[:, None]) * np.cos(turn),
        at[1] + np.clip((size[1] * share[:, None]) * np.sin(turn), -0.022, 0.022)
    )
    lid = np.concatenate([wood.on(GRIME, np.full(12, at[0]), np.full(12, at[1])), wood.on(GRIME, at[0], at[1])[None]])
    return wood.skin(rings, uv, 1.0, tint, (False, True), end_uv=lid)


def hay_fork():
    # The stem widens before it parts.
    z = np.concatenate(
        [
            [0, 0.0008, 0.0025, 0.006], rows(0.014, CROTCH - 0.12, 0.028), rows(CROTCH - 0.10, CROTCH - 0.012, 0.011),
            [CROTCH - 0.004, CROTCH + 0.002, CROTCH + 0.005]
        ]
    )
    r = np.interp(
        z, [0, 0.5, CROTCH - 0.10, CROTCH - 0.02, CROTCH - 0.004, CROTCH + 0.005],
        [0.0152, 0.0158, 0.0166, 0.0146, 0.0118, 0.0030]
    )
    wide = 1 + 1.30 * ease(CROTCH - 0.12, CROTCH - 0.01, z)
    path = np.stack(
        [
            0.006 * np.sin(np.pi * z / 1.3) + 0.002 * np.sin(5 * z), 0.007 * np.sin(np.pi * z / 1.3 + 0.2) - 0.0014 * z,
            z
        ], axis=1
    )
    path[:, 1] *= ease(CROTCH + 0.05, CROTCH - 0.25, z)

    def hands(at, _):
        return np.maximum(wood.palms(at, (0.26, 0.17), (0.88, 0.20)), 0.35 * ease(1.25, 1.0, at))

    def tint(at, turn):
        return wood.worn(hands(at, turn), 0.25 * ease(0.05, 0.0, at))[0]

    def rough(at, turn):
        return wood.worn(hands(at, turn))[1]

    parts = wood.pole(path, r, 20, seed=41, start=0.0, squash=wide, rough=rough, tint=tint, edge=0.004,
                      lumps=((0.42, 2.4, 0.09), (0.71, 5.0, 0.11), (1.08, 0.9, 0.10)))  # fmt: skip
    # Between them the wood is hollowed.
    for v, _ in parts:
        v[:, 2] -= 0.034 * (1 - np.minimum(np.abs(v[:, 1]) / 0.028, 1) ** 2) * ease(CROTCH - 0.055, CROTCH, v[:, 2])
    # The tines lean out and come back, and hay has polished them.
    for side, far, long in ((-1, 0.97, 1.0), (1, 1.04, 0.985)):
        t = np.concatenate([np.linspace(0, 0.90, 17), [0.93, 0.955, 0.975, 0.99, 1.0]])
        low = CROTCH - 0.090
        up = low + (HAY - low) * long * t
        y = side * (0.0045 + (SPREAD * far - 0.0045) * (1 - (1 - t) ** 1.9) + 0.0022 * np.sin(7 * t))
        x = LEAN * t**2.1 + 0.0018 * np.sin(6 * t + 2 * side)
        size = np.interp(
            t, [0, 0.10, 0.22, 0.50, 0.82, 0.93, 0.985, 1.0],
            [0.0105, 0.0124, 0.0126, 0.0106, 0.0085, 0.0066, 0.0036, 0.0016]
        )

        def shine(at, _):
            return 0.35 + 0.65 * ease(0.12, 0.27, at)

        parts += wood.pole(
            np.stack([x, y, up], axis=1), size, 14, seed=43 + side, start=0.55 + 0.1 * side, flats=0.03, edge=0,
            rough=lambda at, turn: wood.worn(shine(at, turn))[1],
            tint=lambda at, turn: wood.worn(shine(at, turn))[0] * 0.96, lumps=((0.24, 1.4 + side, 0.12),)
        )
    # A cord below the crotch keeps it from splitting further.
    parts += binding(
        CROTCH - 0.118, 8, lambda z: np.interp(z, [CROTCH - 0.12, CROTCH - 0.07], [0.0168, 0.0162]), 0.0017, 3, 1.13,
        tint=0.86
    )
    return parts


def dung_fork():
    rng = np.random.default_rng(51)
    top = BAR + 0.030
    z = np.concatenate([[0, 0.0008, 0.0025, 0.006], rows(0.014, top - 0.004, 0.026), [top - 0.0015, top]])
    r = np.interp(z, [0, 0.4, 0.9, top], [0.0172, 0.0176, 0.0180, 0.0172])
    path = np.stack(
        [-0.007 * np.sin(np.pi * z / top), 0.005 * np.sin(np.pi * z / top + 0.4) - 0.005 * np.sin(0.4), z], axis=1
    )

    def hands(at, _):
        return wood.palms(at, (0.18, 0.15), (0.72, 0.17))

    def dirt(at, turn):
        return np.clip(
            0.80 * ease(0.78, 1.00, at) + 0.18 * ease(0.40, 0.80, at)
            + 0.10 * np.cos(3 * turn + 30 * at) * ease(0.75, 0.95, at), 0, 0.95
        )

    parts = wood.pole(
        path, r, 20, seed=52, start=0.3, rough=lambda at, turn: wood.worn(hands(at, turn), 0.6 * dirt(at, turn))[1],
        tint=lambda at, turn: wood.worn(hands(at, turn), dirt(at, turn), (0.52, 0.48, 0.42), (0.74, 0.57, 0.38))[0],
        lumps=((0.36, 0.5, 0.08), (0.58, 3.9, 0.09), (0.90, 2.0, 0.08))
    )
    # The crosspiece: a cleft of ash, thickest in its middle.
    y = np.concatenate([[-0.132, -0.1315, -0.129, -0.124], rows(-0.105, 0.105, 0.030), [0.124, 0.129, 0.1315, 0.132]])
    thin = np.interp(np.abs(y), [0, 0.09, 0.124, 0.129, 0.1315, 0.132], [1.0, 0.86, 0.78, 0.72, 0.62, 0.52])
    a = (np.arange(16) + 0.5) * TAU / 16
    square = [np.sign(v) * np.abs(v) ** 0.55 for v in (np.cos(a), np.sin(a))]
    dents = 1 + 0.035 * objects.noise(53, len(y), 16, (2.5, 2))
    rings = np.stack(
        [
            (0.0215 * thin)[:, None] * square[0] * dents, np.broadcast_to(y[:, None], (len(y), 16)),
            BAR + (0.0275 * thin)[:, None] * square[1] * dents
        ], axis=-1
    )
    # Years of dung have made the wood as dark as what sticks to it.
    shade = np.array([0.31, 0.26, 0.195]) * np.ones((len(y), 17, 1)) * (0.9 + 0.2 * rng.random((len(y), 1, 1)))
    shells = wood.skin(rings, wood.on_ash(np.arange(17) / 16, (0.2 + y)[:, None]), 1.0, 1.0)
    shells[0][0][:, 8:11] = shade.reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = [0.36, 0.31, 0.24]
    parts += shells
    # A peg goes through it and the shaft.
    parts += wood.stud([0.0205, 0.0, BAR], [1, 0, 0], 0.0062, 0.0035, SPLIT, tint=0.36)
    parts += wood.stud([-0.0205, 0.0, BAR], [-1, 0, 0], 0.0058, 0.0030, SPLIT, (0, 0.05), tint=0.33)
    for k, at in enumerate(TINES):
        s = np.concatenate([np.linspace(0, 0.93, 18), [0.955, 0.98, 1.0]])
        low = BAR - 0.034
        up = low + (DUNG - low - 0.004 * (k == 0)) * s
        bend = HOOK * s**1.9 + 0.003 * np.sin(3 * s + k)
        path = np.stack([bend, at * (1 + 0.10 * s) + 0.003 * np.sin(4 * s + 2 * k), up], axis=1)
        # Wood as far as the iron, which is folded round it.
        shoe = 9
        round_ = np.interp(s, [0, 0.10, 0.5], [0.0118, 0.0140, 0.0126])
        parts += wood.pole(
            path[: shoe + 2], round_[: shoe + 2], 14, seed=54 + k, start=0.1 + 0.2 * k, edge=0, flats=0.03,
            tint=np.array([0.27, 0.225, 0.165]) * np.ones((shoe + 2, 15, 1)), ends=(True, False)
        )
        size = np.interp(
            s[shoe:], [s[shoe], 0.62, 0.80, 0.93, 0.98, 1.0], [0.0152, 0.0148, 0.0112, 0.0062, 0.0036, 0.0014]
        )
        size[0] *= 1.04
        ahead, over, fore = wood.frame(path[shoe:], (0, 1, 0))
        q = (np.arange(12) + 0.5) * TAU / 12
        c, d = (np.sign(v) * np.abs(v) ** 0.72 for v in (np.cos(q), np.sin(q)))
        dents = 1 + 0.03 * objects.noise(57 + k, len(size), 12, (2, 2))
        rings = (
            path[shoe:, None] + (size[:, None] * c * dents)[..., None] * over[:, None]
            + (size[:, None] * d * dents)[..., None] * fore[:, None]
        )
        run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path[shoe:], axis=0), axis=1)))
        uv = wood.on(
            IRON, back(0.05 * np.arange(13) / 12 * np.ones((len(size), 1)) + 0.03 * k, 0.058), back(run, 0.044)[:, None]
        )
        bright = np.interp(run / run[-1], [0, 0.45, 0.8, 1.0], [0.62, 0.80, 1.25, 1.5])
        parts += wood.skin(
            rings, uv, np.interp(run / run[-1], [0, 0.6, 1], [1.0, 0.9, 0.62])[:, None],
            np.repeat((bright[:, None] * [1.0, 0.92, 0.82])[:, None], 13, axis=1).reshape(len(size), 13, 3)[..., 0],
            (False, True)
        )
        # The seam of the iron and the nail that holds it.
        parts += wood.stud(
            path[shoe + 1] - [size[1], 0, 0], [-1, 0, 0], 0.0042, 0.0022, IRON, (0.02, 0.01 * k), tint=0.8
        )
    # What nobody ever washes off: round the feet of the tines, on the shaft
    # and in the corners of the crosspiece.
    for k, at in enumerate(TINES):
        s = np.linspace(0.12, 0.70, 42)
        low = BAR - 0.034
        path = np.stack(
            [
                HOOK * s**1.9 + 0.003 * np.sin(3 * s + k), at * (1 + 0.10 * s) + 0.003 * np.sin(4 * s + 2 * k),
                low + (DUNG - low) * s
            ], axis=1
        )
        parts += coat(
            path, np.interp(s, [0.10, 0.5, 0.62, 0.70], [0.0140, 0.0148, 0.0148, 0.0135]), 80 + 2 * k,
            np.interp(s, [0.12, 0.2, 0.42, 0.62, 0.70], [0.0024, 0.0014, -0.0004, -0.0030, -0.0060])
        )
    s = rows(BAR - 0.19, BAR - 0.02, 0.0055)
    parts += coat(
        np.stack([-0.007 * np.sin(np.pi * s / top), 0.005 * np.sin(np.pi * s / top + 0.4) - 0.002, s], axis=1), 0.0180,
        87, np.interp(s, [BAR - 0.19, BAR - 0.10, BAR - 0.02], [-0.0050, -0.0016, 0.0008])
    )
    for at, side in ((-0.066, -1), (-0.034, 1), (0.050, 1), (0.072, -1), (-0.05, 1)):
        parts += crust(
            rng, [side * 0.006, at, BAR + 0.0245], (0.017, 0.024, 0.009), [0.2 * side, 0, 1], rng.uniform(0.9, 1.1)
        )
    for k in range(9):
        side = 1 if k % 2 else -1
        parts += crust(
            rng, [side * 0.0195, rng.uniform(-0.115, 0.115), BAR + rng.uniform(-0.012, 0.014)],
            (rng.uniform(0.007, 0.012), rng.uniform(0.010, 0.026), 0.0032), [side, 0, 0.15], rng.uniform(0.85, 1.15)
        )
    # Straws that stick in it.
    for k in range(22):
        start = np.array([rng.normal(0, 0.012) + 0.004, rng.uniform(-0.11, 0.11), BAR + rng.uniform(0.018, 0.075)])
        way = unit(rng.normal(0, 1, 3) * [0.5, 1.3, 0.9] + [0.1, 0, 0.2]) * rng.uniform(0.03, 0.09)
        t = np.linspace(-0.4, 0.6, 4)[:, None]
        path = start + t * way + (t**2) * rng.normal(0, 0.012, 3)
        parts += wood.strip(
            path, [0.3, 0.2, 1.0], 0.0030, 0.0014, SPLIT, (rng.uniform(-0.012, 0.012), rng.uniform(-0.2, 0.2)),
            rng.uniform(0.7, 1.25), around=6
        )
    return parts


def rake():
    rng = np.random.default_rng(65)
    z = np.concatenate(
        [[0, 0.0008, 0.0025, 0.006], rows(0.014, RAKE - 0.012, 0.030), [RAKE - 0.006, RAKE - 0.002, RAKE]]
    )
    r = np.interp(z, [0, 0.5, 1.45, HEAD - 0.03, RAKE], [0.0145, 0.0148, 0.0142, 0.0122, 0.0116])
    path = np.stack(
        [0.005 * np.sin(np.pi * z / RAKE), -0.008 * np.sin(np.pi * z / RAKE) + 0.002 * np.sin(4 * np.pi * z / RAKE), z],
        axis=1
    )

    def hands(at, _):
        return np.maximum(wood.palms(at, (0.24, 0.16), (0.92, 0.22)), 0.30 * ease(1.35, 1.0, at))

    parts = wood.pole(
        path, r, 18, seed=66, start=0.25, edge=0.004, rough=lambda at, turn: wood.worn(hands(at, turn))[1],
        tint=lambda at, turn: wood.worn(hands(at, turn), 0.2 * ease(0.05, 0.0, at))[0],
        lumps=((0.44, 1.2, 0.10), (0.77, 4.4, 0.09), (1.21, 2.8, 0.11))
    )
    # The head, a cleft of ash with its edges taken off.
    half = 0.5 * WIDTH
    y = np.concatenate(
        [
            [-half, 0.0006 - half, 0.003 - half, 0.008 - half], rows(0.025 - half, half - 0.025, 0.025),
            [half - 0.008, half - 0.003, half - 0.0006, half]
        ]
    )
    thin = np.interp(
        np.abs(y), [0, 0.6 * half, half - 0.008, half - 0.003, half - 0.0006, half], [1.0, 0.94, 0.86, 0.82, 0.74, 0.66]
    )
    a = (np.arange(16) + 0.5) * TAU / 16
    c, d = (np.sign(v) * np.abs(v) ** 0.62 for v in (np.cos(a), np.sin(a)))
    dents = 1 + 0.025 * objects.noise(67, len(y), 16, (2.5, 2))
    bow = 0.0035 * np.cos(np.pi * y / WIDTH)
    rings = np.stack(
        [
            bow[:, None] + (0.0150 * thin)[:, None] * c * dents, np.broadcast_to(y[:, None], (len(y), 16)),
            HEAD + (0.0185 * thin)[:, None] * d * dents
        ], axis=-1
    )
    shells = wood.skin(rings, wood.on_ash(np.arange(17) / 16, (0.4 + y)[:, None]), 0.95, 1.0)
    for v, _ in shells:
        v[:, 8:11] = [0.66, 0.60, 0.51]
    parts += shells
    # Teeth of cleft ash, driven through it. Hay has polished them.
    for k, at in enumerate(np.linspace(0.022 - half, half - 0.022, TEETH)):
        long = PRONG * rng.uniform(0.94, 1.03) * (0.62 if k == 9 else 1)
        t = np.array([0, 0.03, 0.10, 0.22, 0.40, 0.60, 0.78, 0.90, 0.97, 1.0])
        lean, turn = rng.normal(0, 0.030), rng.normal(0, 0.030)
        out = 0.022 - (long + 0.037) * t
        peg = np.stack([out, at + turn * (out - 0.02), HEAD - 0.05 * (0.02 - out) + lean * (out - 0.02)], axis=1)
        size = np.interp(t, [0, 0.03, 0.4, 0.78, 0.97, 1.0], [0.0046, 0.0054, 0.0058, 0.0050, 0.0036, 0.0022])
        if k == 9:
            size[-2:] = 0.0046, 0.0040
        shine = np.interp(t, [0, 0.35, 0.5, 1.0], [0.0, 0.0, 0.6, 1.0])
        tint, rough = wood.worn(shine, 0.0, (0.62, 0.56, 0.47), (0.95, 0.80, 0.60))
        parts += wood.pole(
            peg, size, 9, up=(0, 0, 1), seed=100 + k, flats=0.05, start=0.05 * k, edge=0,
            rough=np.repeat(rough[:, None], 10, axis=1), tint=np.repeat(tint[:, None], 10, axis=1)
        )
    # A bow of hazel holds the head square to the handle.
    q = np.linspace(-0.5 * np.pi, 0.5 * np.pi, 27)
    hoop = np.stack(
        [0.0040 * np.cos(3 * q), HOOP[0] * np.sin(q), HEAD - 0.004 + (HOOP[1] - HEAD) * np.cos(q) ** 0.8], axis=1
    )
    parts += wood.pole(
        hoop, 0.0054 + 0.0005 * np.sin(4 * q), 10, up=(1, 0, 0), seed=68, edge=0, skin_of=wood.on_bark, tint=1.2,
        lumps=((0.18, 1.0, 0.18), (0.47, 3.0, 0.16))
    )
    return parts


def twig_tubes(rng, path, radius, tint):
    """Thin twigs with three sides. path is (count, rings, 3)."""
    count, rings, _ = path.shape
    ahead = unit(np.gradient(path, axis=1))
    side = unit(np.cross(ahead, rng.normal(0, 1, (count, 1, 3))))
    up = np.cross(side, ahead)
    a = np.arange(3) * TAU / 3
    out = np.cos(a)[:, None] * side[:, :, None] + np.sin(a)[:, None] * up[:, :, None]
    v = np.zeros((count, rings, 3, 16))
    v[..., :3], v[..., 4:7] = path[:, :, None] + radius[..., None, None] * out, out
    run = np.concatenate(
        [np.zeros((count, 1)), np.cumsum(np.linalg.norm(np.diff(path, axis=1), axis=2), axis=1)], axis=1
    )
    x, y, _, h, _, b = TWIGS
    v[..., 12] = ((x + 12 * rng.integers(10, size=count))[:, None, None] + np.array([1.5, 6.0, 10.5])) / wood.WIDE
    v[..., 13] = (
        y + 2 + (rng.uniform(0, 1, count) * (h - 4 - run[:, -1] / b))[:, None, None] + (run / b)[..., None]
    ) / wood.HIGH
    v[..., 3], v[..., 7], v[..., 8:11], v[..., 14] = 1.0, 0.04, tint[:, None, None, None], -1
    i, j = np.meshgrid(np.arange(rings - 1), np.arange(3), indexing="ij")
    k = (j + 1) % 3
    quad = np.stack(
        [i * 3 + j, (i + 1) * 3 + k, i * 3 + k, i * 3 + j, (i + 1) * 3 + j, (i + 1) * 3 + k], axis=-1
    ).reshape(-1, 3)
    faces = (np.arange(count)[:, None, None] * 3 * rings + quad).reshape(-1, 3)
    return v.reshape(-1, 16), faces.astype("<u4")


def broom():
    rng = np.random.default_rng(61)
    z = np.concatenate([[0, 0.0008, 0.0025, 0.006], rows(0.014, 0.98, 0.030)])
    r = np.interp(z, [0, 0.4, 0.98], [0.0128, 0.0132, 0.0142])

    def middle(z):
        return np.stack(
            [0.010 * np.sin(2.6 * z) - 0.004 * np.sin(6 * z), 0.007 * np.sin(3.1 * z + 0.4) - 0.007 * np.sin(0.4), z],
            axis=-1
        )

    def hands(at, _):
        return np.maximum(wood.palms(at, (0.20, 0.14), (0.56, 0.15)), 0.3 * ease(0.8, 0.6, at))

    parts = wood.pole(
        middle(z), r, 16, seed=62, start=0.1, edge=0.003, skin_of=wood.on_bark,
        lumps=((0.33, 1.0, 0.16), (0.49, 4.0, 0.14), (0.68, 2.3, 0.15)),
        rough=lambda at, turn: wood.worn(hands(at, turn))[1], tint=lambda at, turn: 1.15 + 0.45 * hands(at, turn)
    )
    # Twigs from their cut ends to the tips, held together by three ties.
    count, rings = 330, 6
    t = np.array([0, 0.10, 0.24, 0.46, 0.74, 1.0])
    angle, deep = rng.uniform(0, TAU, count), 0.36 + 0.64 * np.sqrt(rng.random(count))
    long = (BROOM - BUTT) * np.where(
        rng.random(count) < 0.75, rng.uniform(0.80, 1.0, count), rng.uniform(0.58, 0.85, count)
    )
    up = BUTT + rng.normal(0, 0.010, count)[:, None] + long[:, None] * t
    size = np.interp(up, [BUTT, TIES[0], TIES[2], 1.05, 1.18, BROOM], [0.039, 0.0355, 0.037, 0.055, 0.080, 0.098])
    turn = angle[:, None] + 0.25 * (up - BUTT) + rng.normal(0, 0.16, (count, 1)) * t**1.5
    out = size * deep[:, None] * (1 + rng.normal(0, 0.10, (count, 1)) * t)
    path = middle(np.minimum(up, 0.95)) * [1, 1, 0] + np.stack(
        [out * np.cos(turn), 0.82 * out * np.sin(turn), up], axis=-1
    )
    # Sweeping has bent the tips to one side.
    path[..., 0] += (0.075 * ease(1.02, BROOM, up) ** 1.5) * (1 + rng.normal(0, 0.25, (count, 1)))
    path += rng.normal(0, 1, path.shape) * (0.0045 * t[:, None] ** 0.7)
    thick = rng.uniform(0.0016, 0.0025, count)[:, None] * np.interp(t, [0, 0.4, 1], [1.1, 0.85, 0.30])
    parts.append(twig_tubes(rng, path, thick, rng.uniform(0.75, 1.35, count)))
    # Side twigs leave them in the upper half.
    count2 = 960
    of, at = rng.integers(count, size=count2), rng.uniform(0.30, 0.92, count2)
    here = np.interp(at, t, np.arange(rings))
    low = np.minimum(here.astype(int), rings - 2)
    share = here - low
    foot = path[of, low] * (1 - share[:, None]) + path[of, low + 1] * share[:, None]
    ahead = unit(path[of, low + 1] - path[of, low])
    way = unit(ahead + 0.38 * rng.normal(0, 1, (count2, 3)) * [1, 1, 0.3])
    reach = rng.uniform(0.06, 0.17, count2) * (1.15 - 0.6 * at)
    s = np.array([0, 0.5, 1.0])
    side_path = (
        foot[:, None] + (reach[:, None] * s)[..., None] * way[:, None]
        + (0.10 * reach[:, None] * s**2)[..., None] * (rng.normal(0, 1, (count2, 3)) + [0, 0, 1.2])[:, None]
    )
    side_path[..., 2] -= np.maximum(side_path[:, -1:, 2] - BROOM, 0) * s
    parts.append(
        twig_tubes(
            rng, side_path, rng.uniform(0.0008, 0.0012, count2)[:, None] * np.array([1.0, 0.75, 0.35]),
            rng.uniform(0.75, 1.4, count2)
        )
    )
    # Between them it is dark.
    core = np.array([BUTT + 0.004, BUTT + 0.02, TIES[0], TIES[2], 1.02, 1.10, 1.16])
    far = np.array([0.026, 0.031, 0.030, 0.031, 0.034, 0.030, 0.006])
    q = np.arange(14) * TAU / 14
    rings_ = middle(np.minimum(core, 0.95))[:, None] * [1, 1, 0] + np.stack(
        [far[:, None] * np.cos(q), 0.82 * far[:, None] * np.sin(q), np.broadcast_to(core[:, None], (7, 14))], axis=-1
    )
    uv = np.stack(
        np.broadcast_arrays(
            (TWIGS[0] + 2 + 0.96 * TWIGS[2] * np.abs(2 * np.arange(15) / 14 - 1)) / wood.WIDE,
            (TWIGS[1] + 20 + (core - BUTT)[:, None] / TWIGS[5]) / wood.HIGH
        ), axis=-1
    )
    lid = np.stack([np.full(15, (TWIGS[0] + 30) / wood.WIDE), np.linspace(40, 60, 15) / wood.HIGH], axis=-1)
    parts += wood.skin(rings_, uv, 1.0, 0.42, (True, True), end_uv=lid)
    # Split hazel, twice round and tucked under itself.
    for k, at in enumerate(TIES):
        half = np.interp(at, [TIES[0], TIES[2]], [0.0365, 0.0378])
        a = np.linspace(0, TAU * 2.15, 44) + 1.7 * k
        lift = 0.0010 + 0.0016 * (a - a[0]) / TAU
        ring = middle(np.full(len(a), at)) * [1, 1, 0] + np.stack(
            [
                (half + lift) * np.cos(a), 0.82 * (half + lift) * np.sin(a) + 0.0006,
                at + np.interp(a - a[0], [0, TAU, 2.15 * TAU], [-0.0035, 0.0010, 0.0045])
            ], axis=1
        )
        parts += wood.strip(
            ring, unit(np.stack([np.cos(a), np.sin(a), 0 * a], axis=1)), 0.0072, 0.0026, HAZEL if k % 2 else SPLIT,
            (0, 0.03 * k), 0.85, around=8
        )
    return parts


def curry_comb():
    # The blade, half round, with teeth on both of its long edges.
    count = int(round(BLADE / TOOTH[0]))
    y = np.linspace(-0.5 * BLADE, 0.5 * BLADE, 2 * count + 1)
    long = np.where(np.arange(len(y)) % 2, TOOTH[1], 0.0)
    reach = np.arccos(1 - DEEP / ROUND)
    a = np.linspace(-reach, reach, 13)
    middle = COMB_X + ROUND
    dent = 0.0007 * objects.noise(72, len(y), 13, (5, 3))
    parts = []

    def arc(radius, side):
        p = np.stack(
            [
                middle - radius * np.cos(a) + 0 * y[:, None], np.broadcast_to(y[:, None], (len(y), 13)),
                COMB_Z + radius * np.sin(a) + 0 * y[:, None]
            ], axis=-1
        )
        p[..., 0] += dent
        # A tooth goes on in the way of the sheet.
        for end, turn in ((0, -reach), (-1, reach)):
            way = np.array([np.sin(np.abs(turn)), 0, np.cos(turn) * np.sign(turn)])
            p[:, end] = (
                np.array([middle, 0, COMB_Z]) + (radius - 0.0006 * side) * np.array([-np.cos(turn), 0, np.sin(turn)])
                + y[:, None] * [0, 1, 0] + long[:, None] * way
            )
            p[:, end, 0] += dent[:, end]
        return p if side > 0 else p[:, ::-1]

    uv = wood.on(IRON, back(y + 0.5 * BLADE, 0.060)[:, None], ROUND * a)
    rough = np.ones((len(y), 13)) * np.interp(np.abs(a), [0, 0.7 * reach, reach], [1.0, 0.92, 0.62])
    bright = np.ones((len(y), 13)) * np.interp(np.abs(a), [0, 0.8 * reach, reach], [0.72, 0.85, 1.5])
    outer = wood.skin(arc(ROUND, 1), uv, rough, 1.0, (False, False), False)
    inner = wood.skin(arc(ROUND - 0.0018, -1), uv[:, ::-1], rough, 1.0, (False, False), False)
    for shells, dark in ((outer, 1.0), (inner, 0.80)):
        shells[0][0][:, 8:11] = (dark * bright.ravel())[:, None] * [1.0, 0.95, 0.88]
    parts += outer + inner
    # Its short ends.
    for end, order in ((0, 1), (-1, -1)):
        two = np.stack([arc(ROUND, 1)[end], arc(ROUND - 0.0018, 1)[end]])[::order]
        parts += wood.skin(two, np.stack([uv[end], uv[end]]), 1.0, 0.9, (False, False), False)
    # Three arms lie flat on its back and run together towards the hand.
    neck = GRIP[1] + 0.026
    for k, far in enumerate((-0.050, 0.0, 0.050)):
        s = np.linspace(0, 1, 12)
        up = np.interp(s, [0, 0.72, 1], [neck, COMB_Z - 0.006, COMB_Z + 0.013])
        across = far * ease(0.02, 0.80, s) ** 0.8
        away = np.interp(
            up, [neck, COMB_Z - 0.020, COMB_Z, COMB_Z + 0.013], [0.0, COMB_X - 0.0060, COMB_X - 0.0022, COMB_X - 0.0024]
        )
        wide = np.interp(s, [0, 0.25, 0.70, 0.82, 0.93, 1], [0.0085, 0.0095, 0.0110, 0.0165, 0.0165, 0.0080])
        parts += wood.strip(
            np.stack([away, across, up], axis=1), [-1, 0, 0.15], wide, 0.0034, IRON, (0.03 * (k - 1), 0.01 * k), 0.85,
            around=10
        )
        parts += wood.stud([COMB_X - 0.0038, far, COMB_Z], [-1, 0, 0], 0.0046, 0.0026, IRON, (0.01 * k, 0.02), 14, 0.95)
        parts += wood.stud([COMB_X + 0.0016, far, COMB_Z], [1, 0, 0], 0.0036, 0.0020, IRON, (0.01 * k, -0.02), 14, 0.8)
    # The tang goes into the handle through a collar.
    s = np.array([GRIP[1] - 0.004, GRIP[1] + 0.010, neck - 0.004, neck + 0.006])
    parts += wood.strip(
        np.stack([0 * s, 0 * s, s], axis=1), [1, 0, 0], [0.0095, 0.0100, 0.0150, 0.0170],
        [0.0075, 0.0072, 0.0056, 0.0036], IRON, (0, 0.02), 0.85
    )
    turn = np.arange(20) * TAU / 20
    high = GRIP[1] + np.array([-0.0125, -0.0120, -0.0110, -0.0010, 0.0006, 0.0010])
    wide = np.array([0.0118, 0.0126, 0.0129, 0.0121, 0.0116, 0.0060])
    ring = np.stack(
        [wide[:, None] * np.cos(turn), 1.08 * wide[:, None] * np.sin(turn), np.broadcast_to(high[:, None], (6, 20))],
        axis=-1
    )
    run = np.append(0, np.cumsum(np.hypot(np.diff(high), np.diff(wide))))
    parts += wood.skin(
        ring, wood.on(IRON, 0.036 * np.linspace(-1, 1, 21), (run - 0.5 * run[-1])[:, None]), 0.95, 0.9, (False, False)
    )
    # A handle of ash that a hand has made dark and smooth.
    z = np.concatenate(
        [
            GRIP[0] + np.array([0, 0.0008, 0.003, 0.007]), rows(GRIP[0] + 0.014, GRIP[1] - 0.012, 0.009),
            [GRIP[1] - 0.004, GRIP[1]]
        ]
    )
    r = np.interp(
        z, [GRIP[0], GRIP[0] + 0.012, -0.012, 0.030, GRIP[1] - 0.012, GRIP[1]],
        [0.0138, 0.0150, 0.0141, 0.0132, 0.0116, 0.0108]
    )
    parts += wood.pole(
        np.stack([0 * z, 0 * z, z], axis=1), r, 18, seed=73, start=0.6, squash=1.10, edge=0.004,
        rough=lambda at, turn: wood.worn(0.9 + 0 * at)[1],
        tint=lambda at, turn: wood.worn(0.9 + 0 * at, 0.0, held=(0.60, 0.44, 0.28))[0]
    )
    return parts


MODELS = {"hay-fork": hay_fork, "dung-fork": dung_fork, "rake": rake, "broom": broom, "curry-comb": curry_comb}


def main():
    folder = Path(sys.argv[-1])
    chart = wood.atlas()
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        shells = MODELS[name]()
        print(f"{name}: {wood.count(shells)} triangles")
        objects.write(folder / f"{name}.bin", [("wood", chart, wood.packed(shells))])


if __name__ == "__main__":
    main()
