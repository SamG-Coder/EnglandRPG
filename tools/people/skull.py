"""Another skull for a light man, and the bent back of an old one.

`crowd.py` makes several people from one fitted man. Another dye and another
beard leave him the same face, so every person gets a jaw, a chin, a nose, a
brow and a crown of his own. The change is a smooth shift of space: the hair,
the coif and the hood on his head go along. His eyes stay, because the game
turns them about a fixed point.

Heights are over the sole of the first resident, in metres, as in `crowd.py`.
His face looks along -y.
"""

import zlib

import numpy as np

EYE = 0.032, 1.601
#: The most that each trait changes, as a share of a width or in metres.
TRAITS = {
    "jaw": 0.100,  # width at the corners of the jaw
    "chin": 0.0100,  # down
    "jut": 0.0070,  # chin forward
    "nose": 0.0080,  # the tip down
    "beak": 0.0065,  # the tip forward
    "nostrils": 0.28,  # width of the nose
    "bridge": 0.0042,  # a hump on its back
    "bent": 0.0025,  # the nose to one side
    "brow": 0.0050,  # forward
    "cheeks": 0.075,  # width below the eyes
    "temples": 0.060,  # width above the ears
    "crown": 0.120,  # height of the skull
    "mouth": 0.180,  # its width
    "lip": 0.0045,  # the mouth down
}
#: Nobody gets a trait weaker than this share of it. Half of nothing shows.
LEAST = 0.45


def drawn(name):
    """The traits that belong to a name, always the same ones."""
    rng = np.random.default_rng(zlib.crc32(name.encode()))
    sign = rng.choice((-1.0, 1.0), len(TRAITS))
    return dict(zip(TRAITS, sign * rng.uniform(LEAST, 1.0, len(TRAITS)), strict=True))


def ramp(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def bell(x, middle, width):
    return np.exp(-0.5 * ((x - middle) / width) ** 2)


def shift(p, traits):
    """Where each point of a head with these traits lies."""
    x, y, z = p.T
    own = {k: TRAITS[k] * traits.get(k, 0.0) for k in TRAITS}
    front = ramp(-0.035, -0.080, y)
    nose = bell(x, 0.0, 0.013) * ramp(-0.095, -0.120, y)
    tip = nose * bell(z, 1.561, 0.013)
    chin = front * ramp(1.545, 1.505, z) * ramp(1.445, 1.485, z)
    lips = ramp(-0.085, -0.110, y) * bell(z, 1.531, 0.010)

    wide = own["jaw"] * ramp(1.578, 1.530, z) * ramp(1.450, 1.500, z) * ramp(0.050, 0.010, y)
    wide += own["cheeks"] * bell(z, 1.572, 0.016) * ramp(0.030, 0.055, abs(x)) * ramp(0.020, -0.020, y)
    wide += own["temples"] * ramp(1.585, 1.640, z) * ramp(0.035, 0.065, abs(x))
    wide += own["mouth"] * lips * ramp(0.045, 0.030, abs(x))
    wide += own["nostrils"] * ramp(-0.100, -0.120, y) * bell(z, 1.563, 0.012) * ramp(0.030, 0.018, abs(x))

    move = np.column_stack(
        (
            wide * x + own["bent"] * nose * bell(z, 1.568, 0.014),
            -own["jut"] * chin
            - own["beak"] * tip
            - own["bridge"] * bell(x, 0.0, 0.009) * bell(z, 1.590, 0.008) * ramp(-0.080, -0.105, y)
            - own["brow"] * bell(z, 1.627, 0.009) * bell(x, 0.0, 0.034) * ramp(-0.070, -0.095, y),
            -own["chin"] * chin
            - own["nose"] * tip
            - own["lip"] * lips * bell(x, 0.0, 0.030)
            + own["crown"] * np.maximum(z - 1.640, 0.0) * ramp(1.640, 1.670, z),
        )
    )
    away = np.hypot(abs(x) - EYE[0], z - EYE[1])
    lid = ramp(-0.060, -0.085, y) * (1.0 - ramp(0.015, 0.027, away))
    return p + move * (1.0 - lid)[:, None]


def stooped(p, depth):
    """A round back. The chest and the shoulders lie farther back by up to
    `depth`, so that the neck reaches forward to a head that stays."""
    back = ramp(1.02, 1.30, p[:, 2]) * ramp(1.52, 1.36, p[:, 2])
    round_ = 0.35 * bell(p[:, 2], 1.33, 0.07) * ramp(0.0, 0.08, p[:, 1]) * bell(p[:, 0], 0.0, 0.10)
    return p + np.column_stack((0.0 * back, depth * (back + round_), -0.35 * depth * back))


def moved(v, stature, change, low):
    """The corners `v` of a file with their places and normals changed. Below
    `low` nothing is."""
    rows = np.flatnonzero(v[:, 2] - stature > low)
    p = v[rows, :3].astype("f8") - [0.0, 0.0, stature]
    new, step = change(p), 5e-4
    across = [(change(p + step * e) - change(p - step * e)) / (2 * step) for e in np.eye(3)]
    # A normal turns with the plane that it stands on.
    n = v[rows, 4:7].astype("f8")
    a, b, c = across
    n = n[:, :1] * np.cross(b, c) + n[:, 1:2] * np.cross(c, a) + n[:, 2:] * np.cross(a, b)
    size = np.linalg.norm(n, axis=1, keepdims=True)
    v = v.copy()
    v[rows, :3] = new + [0.0, 0.0, stature]
    v[rows, 4:7] = np.where(size > 1e-9, n / np.maximum(size, 1e-9), v[rows, 4:7])
    return v
