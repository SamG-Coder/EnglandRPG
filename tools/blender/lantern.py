"""A horn lantern as the watch could carry it, for the living village.

    blender.exe tools/blender/lantern.py fixtures/life/lantern.bin

Base and cap are turned from beech, five posts stand between them, and thin
horn is bent round inside the posts (R, after the lantern from the Mary Rose
and Asser's words on King Alfred's). One pane is a door. The iron bail goes
through a wooden grip with the section of the sword's grip in arming_sword.py,
because the same fist closes round it. The origin is the middle of the closed
hand, +Z runs along the grip and +X is up. The horn is not clear. What shines
through it is drawn by burn.comp a little outside of it.
"""
from pathlib import Path
import sys

import numpy as np

import objects

TAU = 2 * np.pi
SPAN = 0.16  # metres of wood on the chart, each way
TOP, LID, FLOOR, FOOT = -0.104, -0.133, -0.317, -0.337
HORN, POSTS, WIDE = 0.0570, 0.0605, 0.0665
STAND = np.arange(5) * TAU / 5 + TAU / 10  # where the posts are, from +Z to +Y
RNG = np.random.default_rng(1285)


def ease(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return a + (np.asarray(b, dtype=float) - a) * np.asarray(t)[..., None]


def turned(name, profile, around, dents=None):
    """A piece from the lathe. The grain runs straight across it."""
    angle = np.arange(around) * TAU / around
    up, far = np.array(profile).T[:, :, None]
    x = np.broadcast_to(up, (len(up), around)).copy()
    y, z = far * np.sin(angle), far * np.cos(angle)
    tint = np.ones((len(up), around, 3))
    if dents is not None:
        deep, dark = dents(y, z, x)
        x, tint = x - deep, tint * dark[:, :, None]
    ring = np.stack([x, y, z], axis=-1)
    loop = np.append(np.arange(around), 0)
    uv = np.stack([y[:, loop] / SPAN, (z[:, loop] + 0.7 * x[:, loop]) / SPAN], axis=-1)
    return objects.shell(name, ring, uv, 1.0, tint)


def bar(name, path, across, wide, thick, at, around=20):
    """A straight or bent bar with rounded edges. `across` says which way its
    wide side goes at each point of the path."""
    path, across = np.asarray(path, float), np.asarray(across, float)
    step = np.gradient(path, axis=0)
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    out = np.cross(step, across)
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    q = np.arange(around) * TAU / around
    square = lambda v: np.sign(v) * np.abs(v) ** 0.32  # noqa: E731
    a, b = 0.5 * wide * square(np.cos(q)), 0.5 * thick * square(np.sin(q))
    ring = path[:, None] + a[None, :, None] * across[:, None] + b[None, :, None] * out[:, None]
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    round_ = np.append(0, np.cumsum(np.hypot(*np.diff(np.stack([np.append(a, a[0]), np.append(b, b[0])]), axis=1))))
    uv = np.empty((len(path), around + 1, 2))
    uv[:, :, 0] = at[0] + round_ / SPAN
    uv[:, :, 1] = at[1] + far[:, None] / SPAN
    return objects.shell(name, ring, uv)


def radial(x, angle, far):
    angle, x = np.broadcast_arrays(np.asarray(angle, float), np.asarray(x, float))
    return np.stack([x, far * np.sin(angle), far * np.cos(angle)], axis=-1)


def smoke_holes(y, z, x):
    """Six holes in the cap let the smoke out. Soot lies round them."""
    deep, dark = np.zeros_like(y), np.ones_like(y)
    for k in range(6):
        a = k * TAU / 6 + 0.2
        off = np.hypot(y - 0.036 * np.sin(a), z - 0.036 * np.cos(a))
        inside = 1 - ease(0.0040, 0.0052, off)
        deep += 0.0075 * inside * (x > LID + 0.004)
        dark *= 1 - 0.93 * inside - 0.35 * np.exp(-((off / 0.010) ** 2)) * (1 - inside)
    return deep, dark


def cap():
    fine = np.linspace(0.0005, 0.052, 64)
    dome = np.interp(fine, [0, 0.012, 0.030, 0.052], [TOP, TOP - 0.0012, TOP - 0.0050, TOP - 0.0110])
    rim = [(TOP - 0.0128, 0.0565), (TOP - 0.0150, 0.0600), (TOP - 0.0158, 0.0605), (TOP - 0.0162, 0.0640),
           (TOP - 0.0180, 0.0660), (TOP - 0.0205, 0.0665), (TOP - 0.0245, 0.0662), (TOP - 0.0268, 0.0648),
           (TOP - 0.0280, 0.0625), (LID, 0.0590), (LID, 0.0300), (LID, 0.0005)]  # fmt: skip
    return turned("Cap", [*zip(dome, fine), *rim], 168, smoke_holes)


def base():
    return turned("Base", [
        (FLOOR, 0.0005), (FLOOR, 0.0300), (FLOOR, 0.0590), (FLOOR - 0.0010, 0.0625), (FLOOR - 0.0024, 0.0648),
        (FLOOR - 0.0050, 0.0662), (FLOOR - 0.0085, 0.0665), (FLOOR - 0.0094, 0.0645), (FLOOR - 0.0106, 0.0642),
        (FLOOR - 0.0116, 0.0663), (FLOOR - 0.0150, 0.0672), (FLOOR - 0.0178, 0.0665), (FLOOR - 0.0196, 0.0640),
        (FOOT, 0.0600), (FOOT, 0.0300), (FOOT, 0.0005),
    ], 144)  # fmt: skip


def frame():
    """The posts, the door between two of them, its button and the pegs that
    hold all of it together."""
    shells = []
    high = np.linspace(LID + 0.003, FLOOR - 0.003, 40)
    for k, a in enumerate(STAND):
        lean = 0.0003 * np.sin(9 * high * 12 + k)
        path = radial(high, a, POSTS) + lean[:, None] * [0, 1, 0]
        side = np.broadcast_to([0, np.cos(a), -np.sin(a)], path.shape)
        shells.append(bar(f"Post {k}", path, side, 0.0095, 0.0085, (0.13 * k, 0.21 * k)))
        for x, wide in ((LID + 0.010, 0.0652), (FLOOR - 0.0055, 0.0652)):
            t = np.linspace(0, 0.0016, 5)
            peg = radial(np.full(5, x), a, wide + t)
            shells.append(bar(f"Peg {k}", peg, np.broadcast_to([1.0, 0, 0], peg.shape), 0.0038, 0.0038, (0.3, 0.1 * k), 12))
    # The door, a little proud of the posts, with a gap on both sides.
    low, far = STAND[0] + 0.105, STAND[1] - 0.105
    for a in (low, far):
        path = radial(np.linspace(LID - 0.0025, FLOOR + 0.0025, 40), a, POSTS + 0.0005)
        side = np.broadcast_to([0, np.cos(a), -np.sin(a)], path.shape)
        shells.append(bar("Stile", path, side, 0.0072, 0.0058, (0.71 * a, 0.4)))
    turn = np.linspace(low, far, 40)
    for x in (LID - 0.0062, FLOOR + 0.0062):
        path = radial(np.full(40, x), turn, POSTS + 0.0003)
        shells.append(bar("Rail", path, np.broadcast_to([1.0, 0, 0], path.shape), 0.0074, 0.0056, (0.55, 3 * x)))
    middle = 0.5 * (LID + FLOOR)
    turn = np.linspace(STAND[1] - 0.17, STAND[1] + 0.05, 16)
    path = radial(np.full(16, middle), turn, POSTS + 0.0062)
    shells.append(bar("Button", path, np.broadcast_to([1.0, 0, 0], path.shape), 0.0062, 0.0036, (0.05, 0.63)))
    return shells


def grip():
    z = np.linspace(-0.049, 0.049, 60)
    round_ = np.sqrt(np.clip(1 - (np.clip(np.abs(z) - 0.0455, 0, None) / 0.0037) ** 2, 0.09, 1))
    r = (0.0117 + 0.0004 * np.cos(z / 0.049 * np.pi)) * round_
    q = np.arange(48) * TAU / 48
    ring = np.stack([1.22 * r[:, None] * np.cos(q), r[:, None] * np.sin(q), np.broadcast_to(z[:, None], (60, 48))], -1)
    uv = np.empty((60, 49, 2))
    uv[:, :, 0] = 0.35 + 0.46 * np.linspace(0, 1, 49)
    uv[:, :, 1] = 0.1 + z[:, None] / SPAN
    dark = 0.62 + 0.10 * np.exp(-((np.abs(z)[:, None] - 0.049) ** 2) / 0.008**2)
    return objects.shell("Grip", ring, uv, 0.72, np.broadcast_to(dark[:, :, None], (60, 48, 3)))


def tube(name, path, radius, around=12):
    path = np.asarray(path, float)
    step = np.gradient(path, axis=0)
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    step /= np.linalg.norm(step, axis=1, keepdims=True)
    aside = np.cross(step, [0.02, 1.0, 0.03])
    aside /= np.linalg.norm(aside, axis=1, keepdims=True)
    up = np.cross(step, aside)
    q = np.arange(around) * TAU / around
    ring = path[:, None] + radius * (np.cos(q)[None, :, None] * aside[:, None] + np.sin(q)[None, :, None] * up[:, None])
    uv = np.empty((len(path), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = far[:, None] / 0.05
    return objects.shell(name, ring, uv)


def smooth(points, count):
    """A curve through a few points that does not overshoot much."""
    p = np.asarray(points, float)
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** 0.5))
    m = np.gradient(p, far, axis=0)
    t = np.linspace(0, far[-1], count)
    i = np.clip(np.searchsorted(far, t, side="right") - 1, 0, len(p) - 2)
    h = (far[i + 1] - far[i])[:, None]
    s = ((t - far[i])[:, None]) / h
    a, b = 2 * s**3 - 3 * s**2 + 1, s**3 - 2 * s**2 + s
    return a * p[i] + b * h * m[i] + (1 - a) * p[i + 1] + (s**3 - s**2) * h * m[i + 1]


def bail():
    shells = []
    for side in (-1, 1):
        z = lambda v: side * v  # noqa: E731
        path = smooth([(0, 0, z(0.046)), (0, 0, z(0.054)), (-0.004, 0, z(0.0605)), (-0.016, 0.001, z(0.0615)),
                       (-0.050, 0.002, z(0.0600)), (-0.088, 0.001, z(0.0545)), (-0.1035, 0, z(0.0525)),
                       (-0.1095, 0.0010, z(0.0475)), (-0.1060, 0.0022, z(0.0425)), (-0.1000, 0.0032, z(0.0450)),
                       (-0.0990, 0.0042, z(0.0495))], 110)  # fmt: skip
        shells.append(tube("Bail", path, 0.0021))
        # The staple in the cap that it hangs in.
        t = np.linspace(0, np.pi, 36)
        ring = np.stack([-0.1150 + 0.0098 * np.sin(t) ** 0.8, 0.0052 * np.cos(t), np.full(36, z(0.0478))], axis=-1)
        shells.append(tube("Staple", ring, 0.0013))
    return shells


def pane():
    rows, around = 90, 200
    x = np.linspace(LID + 0.001, FLOOR - 0.001, rows)
    q = np.arange(around) * TAU / around
    wave = objects.noise(5, rows, around, (14, 9))
    ring = radial(x[:, None], q[None], (HORN + 0.0004 * wave)[..., None][..., 0])
    uv = np.empty((rows, around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = np.linspace(0, 1, rows)[:, None]
    return objects.shell("Horn", ring, uv)


def wood_chart():
    n = 512
    pitch = (SPAN / n, SPAN / n)
    fibre = objects.noise(11, n, n, (0.9, 26))
    streak = objects.noise(12, n, n, (3.4, 90))
    cloud = objects.noise(13, n, n, (60, 60))
    # Beech shows short dark flecks along the grain.
    fleck = np.clip(objects.noise(14, n, n, (0.8, 5)) - 1.25, 0, 1)
    colour = np.array([128, 92, 58]) * (1 + 0.08 * fibre + 0.10 * streak + 0.09 * cloud - 0.30 * fleck)[:, :, None]
    colour = mix(colour, [70, 52, 35], np.clip(0.30 + 0.22 * cloud, 0, 1))
    rough = 0.62 + 0.05 * fibre + 0.05 * cloud
    return objects.chart(colour, np.round(40 * rough) / 40, 0.00002 * fibre + 0.00001 * streak, pitch)


def horn_chart():
    w, h = 512, 256
    pitch = (TAU * HORN / w, (LID - FLOOR) / h)
    layer = objects.noise(21, h, w, (5, 60))
    cloud = objects.noise(22, h, w, (40, 34))
    fine = objects.noise(23, h, w, (1.4, 12))
    colour = np.array([150, 112, 62]) * (1 + 0.10 * layer + 0.13 * cloud + 0.04 * fine)[:, :, None]
    x = np.arange(h)[:, None] / h
    soot = np.clip((1 - ease(0.0, 0.30, x)) * (0.55 + 0.35 * cloud), 0, 1)
    colour = mix(colour, [46, 34, 23], np.broadcast_to(0.75 * soot, (h, w)))
    # Where one sheet laps over the next.
    seam = np.zeros(w)
    for a in STAND:
        off = (np.arange(w) / w * TAU - a + np.pi) % TAU - np.pi
        seam += np.exp(-((off / 0.05) ** 2))
    colour *= (1 - 0.35 * seam)[None, :, None]
    rough = np.clip(0.36 + 0.05 * cloud + 0.25 * soot, 0.2, 0.9)
    return objects.chart(colour, np.round(40 * rough) / 40, 0.00003 * layer + 0.00001 * fine, pitch)


def iron_chart():
    n = 64
    spot = objects.noise(31, n, n, (4, 4))
    fine = objects.noise(32, n, n, (1, 1))
    colour = np.array([74, 66, 60]) * (1 + 0.14 * spot + 0.06 * fine)[:, :, None]
    colour = mix(colour, [96, 60, 38], np.clip(0.45 * spot - 0.25, 0, 0.6))
    return objects.chart(colour, np.round(40 * (0.55 + 0.08 * spot)) / 40, 0.00002 * fine, (0.0002, 0.0008))


if __name__ == "__main__":
    wood = [cap(), base(), *frame(), grip()]
    mass = 700 * sum(objects.volume(*part) for part in wood) + 7800 * sum(objects.volume(*part) for part in bail())
    print(f"{mass:.3f} kg without the horn and the candle")
    objects.write(Path(sys.argv[-1]), [
        ("wood", wood_chart(), objects.tidy(wood)),
        ("ceramic", horn_chart(), objects.tidy([pane()])),
        ("metal", iron_chart(), objects.tidy(bail())),
    ])  # fmt: skip
