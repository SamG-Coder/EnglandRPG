"""An armful of hay, and a wisp of straw to rub a horse down, for the living
village.

    blender.exe tools/blender/hay.py [NAME ...] fixtures/life

The armful lies along X and has its origin in its middle. The wisp is held in
the middle of its binding and lies along Z.

E: hay and straw were what the beasts of Wharram got in winter (S. Wrathmell, A
History of Wharram Percy, 2012, p. 316). R: a horse was rubbed with a handful of
twisted straw. C: how the wisp is folded and bound, the colours and all
measures.
"""
from pathlib import Path
import sys

import numpy as np

import corn
import objects
from corn import STALKS, TAU, ease, unit

ARMFUL = (0.355, 0.215, 0.195)  # half its size along X, Y and Z, without what sticks out
BUNCHES, STEMS, BLADES, FINE = 190, 1060, 300, 360
#: Hay is cut green and dries grey green, straw coloured and brown.
GREEN = np.array(
    [
        (0.66, 0.78, 0.44), (0.82, 0.90, 0.56), (0.56, 0.68, 0.38), (0.94, 0.92, 0.66), (0.70, 0.64, 0.42),
        (0.78, 0.84, 0.52)
    ]
)
# The wisp: half its length, how far its two legs lie apart, and how thick.
WISP, APART, LEG = 0.104, 0.0195, 0.0185


def green(rng, count, low=0.62, high=1.10):
    return GREEN[rng.integers(len(GREEN), size=count)] * rng.uniform(low, high, (count, 1))


class Armful:
    """A few wads of hay which hang together, and along whose skin it lies."""

    def __init__(self, rng):
        self.wave = np.concatenate([rng.normal(0, 1, (6, 3)) * 2.6, rng.normal(0, 1, (8, 3)) * 6.5])
        self.phase = rng.uniform(0, TAU, 14)
        self.high = np.repeat([0.085, 0.040], [6, 8])

    def skin(self, way, far):
        """The point in this direction, at a share of the way to the skin."""
        way = unit(way)
        lump = np.cos(way @ self.wave.T + self.phase) @ self.high
        reach = 1 / np.linalg.norm(way / ARMFUL, axis=-1)
        return way * (reach * far * (1 + lump))[..., None]

    def lay(self, rng, count, long, deep, stray, rings):
        """Paths that follow the skin for a while and leave it at their ends."""
        t = np.linspace(-0.5, 0.5, rings)
        start = unit(rng.normal(0, 1, (count, 3))) * ARMFUL
        # Mostly along the arms, but never in order.
        way = np.stack(
            [np.sign(rng.normal(0, 1, count)), rng.normal(0, 0.62, count), rng.normal(0, 0.62, count)], axis=1
        )
        out = unit(start / np.square(ARMFUL))
        way = unit(way - (way * out).sum(axis=1, keepdims=True) * out)
        bow = rng.normal(0, 0.22, (count, 1)) * np.cross(out, way)
        long = rng.uniform(*long, count)[:, None, None]
        p = start[:, None] + way[:, None] * long * t[:, None] + bow[:, None] * long * (t**2)[:, None] * 4 * 0.5
        far = rng.uniform(*deep, count)[:, None]
        loose = rng.exponential(stray, (count, 2)) * (rng.random((count, 2)) < 0.8)
        far = (
            far + loose[:, :1] * np.maximum(-t * 2 - 0.15, 0) ** 1.6 + loose[:, 1:] * np.maximum(t * 2 - 0.15, 0) ** 1.6
        )
        return self.skin(p, np.minimum(far, 1.24 + 0.1 * rng.random((count, 1)))) + rng.normal(0, 0.0022, p.shape)


def hay_armful():
    rng = np.random.default_rng(81)
    egg = Armful(rng)
    # What lies inside, in the dark.
    around, high = 28, 17
    a, b = np.arange(around + 1) * TAU / around, np.linspace(0, np.pi, high)[:, None]
    way = np.stack([-np.cos(b) * np.ones(around + 1), np.sin(b) * np.cos(a), np.sin(b) * np.sin(a)], axis=-1)
    p = egg.skin(way * ARMFUL, 0.87) + rng.normal(0, 0.006, way.shape)
    p[:, -1] = p[:, 0]
    uv = corn.on_mat(
        p[..., 0] + 0.5, np.broadcast_to(np.arange(around + 1) * (corn.MAT[1] - 1) * corn.MAT_PITCH, p.shape[:2])
    )
    v = corn.surface(p, p / np.square(ARMFUL), uv, np.array([0.25, 0.28, 0.16]))
    parts = [(v.reshape(-1, 16), corn.lattice(high, around + 1).astype("<u4"))]
    # Over it many stems lie side by side, a few together to a face.
    path = egg.lay(rng, BUNCHES, (0.20, 0.42), (0.88, 0.93), 0.02, 4)
    parts.append(
        corn.tubes(
            path, 0.0065, unit(path), rng.integers(STALKS, size=BUNCHES), rng.uniform(0, 0.6, BUNCHES), sides=3,
            flat=0.5, tint=green(rng, BUNCHES, 0.50, 0.85), wide=7
        )
    )
    # Stems, thinner than straw, and dry blades between them.
    path = egg.lay(rng, STEMS, (0.22, 0.52), (0.84, 1.03), 0.07, 4)
    size = rng.uniform(0.0008, 0.0014, STEMS)[:, None] * np.linspace(1.15, 0.70, 4)
    parts.append(
        corn.tubes(
            path, size, unit(path), rng.integers(STALKS, size=STEMS), rng.uniform(0, 0.6, STEMS), sides=3,
            tint=green(rng, STEMS)
        )
    )
    path = egg.lay(rng, BLADES, (0.12, 0.34), (0.86, 1.05), 0.09, 5)
    parts.append(corn.blades(rng, path, unit(path), rng.uniform(0.0008, 0.0019, BLADES), 1.0))
    parts[-1][0][:, 8:11] = np.repeat(green(rng, BLADES, 0.70, 1.10), 15, axis=0)
    path = egg.lay(rng, FINE, (0.10, 0.26), (0.94, 1.08), 0.15, 3)
    size = rng.uniform(0.0005, 0.0009, FINE)[:, None] * np.array([1.0, 0.9, 0.5])
    parts.append(
        corn.tubes(
            path, size, unit(path), rng.integers(STALKS, size=FINE), rng.uniform(0, 0.8, FINE), sides=3,
            tint=green(rng, FINE, 0.8, 1.25)
        )
    )
    # The heads of some grasses.
    n = 70
    path = egg.lay(rng, n, (0.18, 0.34), (1.00, 1.06), 0.10, 3)
    ahead = path[:, -1] - path[:, -2]
    parts.append(corn.tubes(path, 0.0006, unit(path), rng.integers(STALKS, size=n), 0.7, sides=3, tint=green(rng, n)))
    heads = corn.far_ears(rng, path[:, -1], ahead, unit(path[:, -1]), rng.uniform(0.035, 0.070, n), 1.0, 0.0026)
    heads[0].reshape(n, 8, 16)[..., 8:11] = (green(rng, n, 1.2, 1.7) * [1.05, 0.95, 0.95])[:, None]
    parts.append(heads)
    return parts


def rope(s):
    """The middle of the bent twist, from one cut end over the bow to the
    other. s goes from -1 to 1."""
    # Two legs that lie round each other, joined by half a circle.
    bow = 0.30
    side = np.sign(s)
    up = np.where(
        np.abs(s) > bow, WISP - APART - LEG * 0.6 - (np.abs(s) - bow) / (1 - bow) * (2 * WISP - APART - LEG * 0.6),
        WISP - APART - LEG * 0.6 + APART * np.cos(np.clip(s / bow, -1, 1) * np.pi / 2)
    )
    y = np.where(np.abs(s) > bow, side * APART, APART * np.sin(np.clip(s / bow, -1, 1) * np.pi / 2))
    turn = 0.9 * (up / WISP)
    y = y * (1 + 0.16 * ease(0.03, 0.10, -up))
    return np.stack([-y * np.sin(turn), y * np.cos(turn), up], axis=-1)


def wisp():
    rng = np.random.default_rng(91)
    # Strands that run round the middle of the rope.
    rings, parts = 46, []
    s = np.linspace(-1, 1, rings)
    middle = rope(s)
    ahead = unit(np.gradient(middle, axis=0))
    out = np.array([1.0, 0.0, 0.0]) * np.ones((rings, 1))
    side = unit(np.cross(ahead, out))
    out = np.cross(side, ahead)
    thick = LEG * np.interp(np.abs(s), [0, 0.35, 0.62, 0.85, 1], [0.98, 1.02, 0.90, 1.05, 1.18])
    # The body behind them.
    a = np.arange(11) * TAU / 10
    p = middle[:, None] + (0.80 * thick)[:, None, None] * (
        np.cos(a)[:, None] * side[:, None] + np.sin(a)[:, None] * out[:, None]
    )
    n = np.cos(a)[:, None] * side[:, None] + np.sin(a)[:, None] * out[:, None]
    uv = corn.on_mat(
        np.linspace(0, 0.45, rings)[:, None] * np.ones(11), np.broadcast_to(np.arange(11) * 0.0115, (rings, 11))
    )
    parts.append((corn.surface(p, n, uv, 0.55).reshape(-1, 16), corn.lattice(rings, 11)[:, [0, 2, 1]].astype("<u4")))
    count = 64
    start, deep = rng.uniform(0, TAU, count)[:, None], rng.uniform(0.84, 1.10, count)[:, None]
    turn = start + (3.4 + rng.normal(0, 0.25, (count, 1))) * np.pi * s / 1.0 + 0.10 * np.cos(9 * s + start)
    deep = deep + 0.05 * np.cos(7 * s + 3 * start) + 0.16 * rng.exponential(1.0, (count, 1)) * np.maximum(
        np.abs(s) - 0.90, 0
    ) / 0.10
    way = np.cos(turn)[..., None] * side + np.sin(turn)[..., None] * out
    path = middle + (deep * thick)[..., None] * way
    # Not every stalk reaches from end to end.
    path[..., 2] -= 0.022 * rng.random((count, 1)) * np.maximum(np.abs(s) - 0.94, 0) / 0.06
    parts.append(
        corn.tubes(
            path, rng.uniform(0.0017, 0.0026, count)[:, None], way, rng.integers(STALKS, size=count),
            rng.uniform(0, 0.5, count), sides=3, flat=rng.uniform(0.55, 0.95, count), tint=tone(rng, count)
        )
    )
    for end in (0, -1):
        parts.append(
            corn.caps(
                path[:, end], path[:, end] - path[:, 1 if end == 0 else -2], way[:, end], np.full(count, 0.0021),
                rng.integers(4, size=count)
            )
        )
    # Broken ends stand out, most of them where it bends.
    n = 230
    at = np.where(rng.random(n) < 0.45, rng.normal(0, 0.16, n), rng.uniform(-1, 1, n)).clip(-0.98, 0.98)
    a = rng.uniform(0, TAU, n)
    i = np.interp(at, s, np.arange(rings)).astype(int)
    way = np.cos(a)[:, None] * side[i] + np.sin(a)[:, None] * out[i]
    foot = middle[i] + (0.92 * thick[i])[:, None] * way
    lean = unit(ahead[i] * rng.choice([-1, 1], n)[:, None] + 0.55 * way + rng.normal(0, 0.30, (n, 3)))
    long = (0.006 + rng.exponential(0.007, n).clip(0, 0.022))[:, None]
    bend = np.stack(
        [foot - 0.35 * long * lean, foot + 0.35 * long * lean, foot + long * lean + 0.25 * long * way], axis=1
    )
    parts.append(
        corn.tubes(
            bend, rng.uniform(0.0011, 0.0020, n)[:, None], way[:, None], rng.integers(STALKS, size=n),
            rng.uniform(0, 1, n), sides=4, flat=0.6, tint=tone(rng, n, 0.85, 1.25)
        )
    )
    # A strand goes five times round both legs and its end is pushed under.
    turns, rings = 5.2, 90
    a = np.linspace(0, TAU * turns, rings)
    high = -0.022 + 0.040 * a / a[-1] + 0.0010 * np.sin(3 * a)
    for k in range(5):
        lift = 0.0016 * np.cos(TAU * k / 5 + 2.1 * a)
        ring = np.stack(
            [
                (LEG * 1.06 + 0.0028 + lift) * np.cos(a), (APART + LEG * 0.90 + 0.0024 + lift) * np.sin(a),
                high + 0.0026 * np.sin(TAU * k / 5 + 2.1 * a)
            ], axis=1
        )
        parts.append(
            corn.tubes(
                ring[None], np.array([0.0022]), unit(ring * [1, 1, 0])[None], [rng.integers(STALKS)],
                rng.uniform(0, 0.4), sides=3, flat=0.75, tint=tone(rng, 1, 0.80, 1.05)
            )
        )
    return parts


def tone(rng, count, low=0.78, high=1.15):
    light, warm = rng.uniform(low, high, count), rng.normal(0, 0.05, count)
    return np.stack([light * (1 + 0.4 * warm), light, light * (1 - 1.4 * warm)], axis=1)


MODELS = {"hay-armful": hay_armful, "wisp": wisp}


def main():
    folder = Path(sys.argv[-1])
    chart = corn.atlas()
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        shells = MODELS[name]()
        print(f"{name}: {corn.count(shells)} triangles")
        objects.write(folder / f"{name}.bin", [("straw", chart, [corn.packed(*shell) for shell in shells])])


if __name__ == "__main__":
    main()
