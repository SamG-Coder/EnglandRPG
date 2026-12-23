"""The flail of a thresher and the staff of a man of the watch, for the living
village.

    blender.exe tools/blender/farm_tools.py [NAME ...] fixtures/life

The flail has two parts, because the program moves them one by one. The staff
lies along +Z from its free end to the joint. The beater begins in the joint
and lies along +Z too, and it strikes with its side towards -X.

E: in the north of England the handstaff was of dressed ash, about an inch and
a quarter thick and some nine inches longer than the beater, which was of
holly, thorn, ash or hazel and stouter. A cap of horn or wood was bent over the
end of the staff and laced into grooves, so that it turned but could not come
off, and a double loop of leather led to a leather cap on the beater
(T. M. Allison, The Flail and its Varieties, Archaeologia Aeliana, 3rd series,
2, read in 1904, about flails that were still in use or remembered). R: that a
flail of 1368 was made like them. The Luttrell Psalter (British Library, Add MS
42130, f. 74v) is said to show two men who thresh with flails. Its picture was
not seen for this. C: the wear, and every measure below that is not named
above.
"""
from pathlib import Path
import sys

import numpy as np

import farm_wood as wood
import objects
from farm_wood import HORN, IRON, LEATHER, TAU
from hewn import ease

# The flail.
JOINT = 1.41  # the middle of the joint, from the free end of the staff
STAFF_END, STAFF_R = 1.366, 0.0150
CAP = (1.262, 1.372, 0.0195)  # the foot of the horn, the middle of its bend, and how far it lies from the axis
LACES = (1.284, 1.318)
BEATER = (0.027, 0.800)  # from here to here is wood
BEATER_R, BEATER_FLAT = 0.0210, 0.74  # the flat side lies at this share of the radius
STRAP = 0.0035  # how thick the leather is
# The staff of the watch.
WATCH_FOOT, WATCH_TOP = -1.10, 0.75
WATCH_R = (0.0168, 0.0162, 0.0148)  # at the foot, in the hand and at the top


def rows(a, b, step):
    return np.linspace(a, b, max(2, int(round((b - a) / step)) + 1))


def bow(z, low, high, x, y, waves=()):
    """A pole is never straight, but both of its ends lie on the axis."""
    t = np.clip((z - low) / (high - low), 0, 1)
    x = x * np.sin(np.pi * t) + sum(a * np.sin(n * np.pi * t) for n, a, _ in waves)
    y = y * np.sin(np.pi * t) + sum(b * np.sin(n * np.pi * t) for n, _, b in waves)
    return np.stack([x, y, z], axis=1)


def handstaff():
    z = np.concatenate([[0, 0.0008, 0.0025, 0.006], rows(0.014, 1.256, 0.024)])
    grooves = np.concatenate([[at - 0.0055, at - 0.0035, at, at + 0.0035, at + 0.0055] for at in LACES])
    z = np.concatenate([z, [1.268], grooves, [1.342, 1.354, 1.3625, STAFF_END - 0.0008, STAFF_END]])
    r = STAFF_R * np.interp(z, [0, 0.02, 0.10, 0.7, 1.24, 1.30, STAFF_END], [1.06, 1.07, 1.0, 0.985, 1.05, 1.10, 1.08])
    for at in LACES:
        r = r - 0.0024 * np.exp(-(((z - at) / 0.0032) ** 4))

    # One hand stays near the end and the other slides.
    def hands(at, _):
        return np.maximum(wood.palms(at, (0.20, 0.15), (0.72, 0.25)), 0.30 * ease(1.15, 0.8, at))

    def tint(at, turn):
        return wood.worn(hands(at, turn), 0.30 * ease(0.03, 0.0, at) + 0.20 * ease(1.20, 1.30, at))[0]

    def rough(at, turn):
        return wood.worn(hands(at, turn))[1]

    path = bow(z, 0, STAFF_END, 0.0035, -0.0020, ((2, 0.0012, 0.0015),))
    parts = wood.pole(path, r, 20, seed=11, start=0.10, rough=rough, tint=tint, edge=0.004,
                      lumps=((0.47, 1.9, 0.05), (0.93, 4.4, 0.06), (1.12, 0.6, 0.04)))  # fmt: skip
    # The horn: up one side, over the end and down the other.
    foot, bend, far = CAP
    q = np.linspace(0, np.pi, 11)
    leg = rows(foot, bend, 0.010)[:-1]
    y = np.concatenate([np.full(len(leg), far), far * np.cos(q), np.full(len(leg), -far)])
    up = np.concatenate([leg, bend + far * np.sin(q), leg[::-1]])
    path = np.stack([np.zeros_like(y), y, up], axis=1)
    out = wood.unit(
        np.stack(
            [
                np.zeros_like(y), np.concatenate([np.ones(len(leg)), np.cos(q), -np.ones(len(leg))]),
                np.concatenate([np.zeros(len(leg)), np.sin(q), np.zeros(len(leg))])
            ], axis=1
        )
    )
    over = ease(bend - 0.020, bend + 0.010, up)
    wide = 0.033 + (0.018 - 0.033) * over
    curl = (0.0088 + (0.0012 - 0.0088) * over)[:, None]
    # The ends of the horn are cut round and the surface is scraped, not even.
    s = np.minimum(np.arange(len(y)), np.arange(len(y))[::-1])
    wide = wide * np.interp(s, [0, 1, 2], [0.72, 0.93, 1.0])
    parts += wood.strip(path, out, wide, 0.0032 * np.interp(s, [0, 1, 3], [0.6, 0.85, 1.0]), HORN, curl=curl, around=14)
    # Two laces hold it in the grooves.
    turn = np.arange(20) * TAU / 20
    for k, at in enumerate(LACES):
        side = np.abs(np.sin(turn)) ** 0.8
        far = 0.0166 + 0.0058 * ease(0.25, 0.75, side)
        ring = np.stack([far * np.cos(turn), far * np.sin(turn), at + 0.0012 * np.sin(turn + k)], axis=1)
        parts += wood.loop(ring, wood.unit(ring * [1, 1, 0]), 0.0052, 0.0028, LEATHER, (0.004 * k, 0.01 * k), 0.82)
        # The knot sits in the gap of the horn.
        sign = 1 if k else -1
        parts += wood.stud([sign * 0.0162, 0.001, at], [sign, 0, 0], 0.0052, 0.0050, LEATHER, (0.004, -0.02), tint=0.8)
        for lean in (-1, 1):
            t = np.linspace(0, 1, 5)
            tail = np.stack(
                [
                    sign * (0.0178 + 0.0052 * np.sin(np.pi * (0.2 + 0.7 * t))), lean * (0.002 + 0.010 * t),
                    at - lean * 0.002 - 0.017 * t**1.4
                ], axis=1
            )
            parts += wood.strip(tail, [sign, 0, 0.0], 0.0042, 0.0018, LEATHER, (0.0, 0.02 * lean), 0.8)
    # The thong goes through below the bend and reaches a little past the joint.
    low, high, half = CAP[1] + CAP[2] - 0.0016 - 0.5 * STRAP - 0.0012, JOINT + 0.5 * STRAP + 0.0002, 0.0120
    q = np.arange(24) * TAU / 24
    middle, tall = 0.5 * (low + high), 0.5 * (high - low)
    ring = np.stack(
        [
            half * np.sign(np.cos(q)) * np.abs(np.cos(q)) ** 0.8, 0.0006 * np.sin(2 * q),
            middle + tall * np.sign(np.sin(q)) * np.abs(np.sin(q)) ** 0.9
        ], axis=1
    )
    parts += wood.loop(ring, wood.unit(ring - [0, 0, middle]), 0.0100, STRAP, LEATHER, (0.0, 0.0))
    return parts


def beater():
    a, b = BEATER
    z = np.concatenate(
        [
            [a, a + 0.0008, a + 0.003, a + 0.007], rows(a + 0.013, b - 0.012, 0.020),
            [b - 0.006, b - 0.0025, b - 0.0007, b]
        ]
    )
    r = BEATER_R * np.interp(z, [a, a + 0.05, a + 0.10, 0.4, b], [0.62, 0.88, 0.96, 1.0, 1.02])

    def struck(at, turn):
        """Where it meets the corn: the flat side, most of all its outer half."""
        return np.exp(-(((turn + np.pi) % TAU - np.pi) / 0.85) ** 4) * ease(0.10, 0.30, at)

    def tint(at, turn):
        s = struck(at, turn)
        grey = wood.mix(np.full((*at.shape, 3), 1.0) * [0.80, 0.70, 0.58], [1.10, 0.95, 0.76], s)
        return wood.mix(grey, [0.55, 0.47, 0.38], 0.45 * ease(b - 0.015, b, at + a))

    def rough(at, turn):
        return 1.0 - 0.52 * struck(at, turn)

    path = bow(z, a, b, 0.0040, 0.0030, ((3, 0.0010, 0.0014),))
    parts = wood.pole(
        path, r, 22, seed=23, start=0.35, flats=0.018, rough=rough, tint=tint, edge=0.0055, flat=(0.0, BEATER_FLAT),
        lumps=((0.14, 2.1, 0.09), (0.31, 3.7, 0.11), (0.52, 2.7, 0.08), (0.66, 4.3, 0.10))
    )
    # Its leather: from one side round the thong of the staff to the other.
    q = np.linspace(0, np.pi, 9)
    leg = np.array([0.104, 0.095, 0.082, 0.068, 0.054, 0.041, 0.030, 0.020, 0.012])
    face = np.interp(leg, [0.0, 0.012, 0.030, 0.077, 0.127], [0.0088, 0.0092, 0.0148, 0.0205, 0.0225])
    turn = 0.0088
    y = np.concatenate([face, turn * np.cos(q)[1:-1], -face[::-1]])
    up = np.concatenate([leg, -0.5 * STRAP - 0.0002 + turn - turn * np.sin(q)[1:-1], leg[::-1]])
    path = np.stack([np.zeros_like(y), y, up], axis=1)
    out = np.gradient(path, axis=0)[:, [0, 2, 1]] * [0, 1, -1]
    wide = np.interp(up, [-0.002, 0.012, 0.030, 0.085, 0.104], [0.0095, 0.0110, 0.0230, 0.0265, 0.0240])
    curl = np.interp(up, [0.0, 0.025, 0.06], [0.0, 0.0010, 0.0052])[:, None]
    parts += wood.strip(path, out, wide, STRAP, LEATHER, (0.0, 0.0), 0.92, curl=curl, around=14)
    # Two laces round it, and a nail with a broad head on each side.
    turn = np.arange(18) * TAU / 18
    for k, at in enumerate((0.052, 0.090)):
        half = np.interp(at, [a, a + 0.05, a + 0.10], [0.62, 0.88, 0.96]) * BEATER_R
        side = np.abs(np.sin(turn))
        far = half + 0.0014 + 0.0040 * ease(0.30, 0.70, side)
        flat = 1 - (1 - BEATER_FLAT) * ease(0.80, 1.0, -np.cos(turn))
        ring = np.stack([far * flat * np.cos(turn), far * np.sin(turn), at + 0.0014 * np.sin(2 * turn + k)], axis=1)
        parts += wood.loop(ring, wood.unit(ring * [1, 1, 0]), 0.0056, 0.0028, LEATHER, (0.006 * k, 0.012), 0.78)
    for side in (-1, 1):
        parts += wood.stud([0, side * 0.0228, 0.072], [0, side, 0.0], 0.0058, 0.0028, IRON, (0.02 * side, 0.01))
    return parts


def staff():
    z = np.concatenate(
        [
            [WATCH_FOOT, WATCH_FOOT + 0.0008, WATCH_FOOT + 0.003, WATCH_FOOT + 0.034, WATCH_FOOT + 0.040],
            rows(WATCH_FOOT + 0.06, WATCH_TOP - 0.012, 0.026),
            [WATCH_TOP - 0.007, WATCH_TOP - 0.003, WATCH_TOP - 0.0008, WATCH_TOP]
        ]
    )
    r = np.interp(z, [WATCH_FOOT, 0, WATCH_TOP], WATCH_R)

    def hands(at, _):
        at = at + WATCH_FOOT
        return np.maximum(wood.palms(at, (0.02, 0.13), (0.34, 0.12)), 0.25 * ease(0.65, 0.3, at) * ease(-0.5, -0.2, at))

    def tint(at, turn):
        return wood.worn(hands(at, turn), 0.60 * ease(0.30, 0.02, at), (0.50, 0.46, 0.40), (0.66, 0.50, 0.33))[0]

    def rough(at, turn):
        return wood.worn(hands(at, turn), 0.5 * ease(0.26, 0.02, at))[1]

    path = bow(
        z, WATCH_FOOT, WATCH_TOP, 0.0060, 0.0035, ((2, 0.0030, -0.0022), (3, 0.0016, 0.0020), (5, 0.0008, 0.0010))
    )
    parts = wood.pole(
        path, r, 20, seed=31, start=0.0, flats=0.016, rough=rough, tint=tint, edge=0.0045,
        lumps=((0.33, 0.7, 0.13), (0.61, 3.4, 0.10), (0.88, 5.2, 0.12), (1.31, 2.0, 0.11), (1.62, 4.6, 0.10))
    )
    # The ring is drawn on hot and holds the end together.
    turn = np.arange(24) * TAU / 24
    high = WATCH_FOOT + np.array([-0.0010, -0.0010, 0.0004, 0.004, 0.026, 0.0296, 0.031, 0.031])
    far = np.array([0.0165, 0.0190, 0.0199, 0.0201, 0.0198, 0.0193, 0.0183, 0.0160])
    dents = 1 + 0.010 * objects.noise(61, len(high), 24, (3, 2))
    ring = np.stack(
        [
            far[:, None] * dents * np.cos(-turn), far[:, None] * dents * np.sin(-turn),
            np.broadcast_to(high[:, None], (len(high), 24))
        ], axis=-1
    )
    run = np.append(0, np.cumsum(np.hypot(np.diff(high), np.diff(far))))
    uv = wood.on(IRON, 0.058 * np.linspace(-1, 1, 25), (run - 0.5 * run[-1])[:, None])
    parts += wood.skin(ring, uv, 0.92, 1.1, (False, False))
    parts += wood.stud([0.0198, 0.002, WATCH_FOOT + 0.017], [1, 0, 0], 0.0040, 0.0020, IRON, (0.02, 0.03))
    return parts


def make(folder, name, parts, chart, layer="wood"):
    surfaces = []
    for shells in parts:
        print(f"{name}: {wood.count(shells)} triangles")
        surfaces.append((layer, chart if not surfaces else None, wood.packed(shells)))
    objects.write(folder / f"{name}.bin", surfaces)


MODELS = {
    "flail": lambda: [handstaff(), beater()],
    "staff": lambda: [staff()],
}


def main():
    folder = Path(sys.argv[-1])
    chart = wood.atlas()
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        make(folder, name, MODELS[name](), chart)


if __name__ == "__main__":
    main()
