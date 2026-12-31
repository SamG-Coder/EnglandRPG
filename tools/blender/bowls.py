"""A turned bowl of ash, and the same with a spoon in it, for the living village.

    blender.exe -b --factory-startup -P tools/blender/bowls.py -- [NAME ...] fixtures/life

Both stand on their foot with the origin below the middle. The grain runs along
Y, and the handle of the spoon leans on the rim at +X.

Measures and sources stand in docs/history/story-things.md.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood  # noqa: E402
import hewn  # noqa: E402
import objects  # noqa: E402
from farm_wood import TAU  # noqa: E402
from hewn import ease, mix  # noqa: E402

#: Radius and height of the outside from the middle of the foot to the rim, then
#: of the inside down to the middle again.
OUTSIDE = (
    (0.0, 0.0034), (0.018, 0.0032), (0.030, 0.0024), (0.0335, 0.0), (0.0385, 0.0), (0.0410, 0.0022), (0.0425, 0.0058),
    (0.0530, 0.0098), (0.0640, 0.0165), (0.0735, 0.0258), (0.0798, 0.0368), (0.0832, 0.0470), (0.0850, 0.0540),
)
RIM = (0.0852, 0.0560), (0.0843, 0.0572), (0.0825, 0.0574), (0.0805, 0.0562)
INSIDE = (
    (0.0790, 0.0520), (0.0762, 0.0420), (0.0705, 0.0310), (0.0610, 0.0212), (0.0480, 0.0140), (0.0320, 0.0100),
    (0.0160, 0.0086), (0.0, 0.0082),
)
AROUND = 112
#: Texels of its chart, and the metres that the chart covers across the grain and
#: along it. It repeats along the grain and goes there and back across it.
SIZE, ACROSS, ALONG = (512, 256), 0.128, 0.180


def turned_ash():
    """The face of a plank of ash close to the heart, where the years lie in long
    flames. The pores stand in rows at the beginning of each year."""
    w, h = SIZE
    x = (np.arange(w) + 0.5) / w * ACROSS - 0.5 * ACROSS
    wander = 0.0010 * objects.noise(731, h, w, (220, 70)) + 0.00010 * objects.noise(732, h, w, (30, 30))
    # The board lies 21 mm beside the heart of the tree.
    far = np.hypot(x[None] + wander + 0.012, 0.021 + 0.0022 * objects.noise(733, h, w, (300, 75)))
    year = far / 0.0023
    early = np.clip(1.15 - (year % 1) / 0.46, 0, 1) * ease(0.0, 0.05, year % 1)
    fibre, dash = objects.noise(734, h, w, (0.7, 9)), objects.noise(735, h, w, (0.75, 2.6))
    pore = np.clip(1.5 * (dash - 0.10), 0, 1) * early
    ray = np.clip(objects.noise(736, h, w, (0.7, 3.5)) - 1.9, 0, 1)
    cloud = objects.noise(737, h, w, (60, 40))
    tint = 1.02 - 0.13 * early - 0.38 * pore + 0.035 * fibre + 0.05 * cloud + 0.05 * ray
    colour = np.array([176, 144, 104]) * tint[..., None] * (1 + early[..., None] * [0.0, -0.035, -0.08])
    height = 0.00001 * fibre - 0.00007 * pore
    return hewn.coarse(objects.chart(colour, 0.72 + 0.06 * pore + 0.02 * fibre, height, (ACROSS / w, ALONG / h)), (5, 8, 16))


def on_board(u, v):
    """The chart for metres across the grain and along it, from the middle."""
    return np.stack(np.broadcast_arrays(0.5 + 0.496 * wood.back(np.asarray(u, dtype=float) + 0.5 * ACROSS, 0.5 * ACROSS), np.asarray(v, dtype=float) / ALONG), axis=-1)


def round_off(points, times):
    """The corners of a line cut away again and again, with its ends kept."""
    p = np.asarray(points, dtype=float)
    for _ in range(times):
        q = np.empty((2 * len(p) - 2, 2))
        q[0::2], q[1::2] = 0.75 * p[:-1] + 0.25 * p[1:], 0.25 * p[:-1] + 0.75 * p[1:]
        q[0], q[-1] = p[0], p[-1]
        p = q
    return p


def evenly(line, step):
    run = np.append(0, np.cumsum(np.hypot(*np.diff(line, axis=0).T)))
    at = np.linspace(0, run[-1], int(run[-1] / step) + 1)
    return np.stack([np.interp(at, run, line[:, i]) for i in range(2)], axis=1), at


def bowl():
    """It was turned across the grain, so it has dried to an oval."""
    line, run = evenly(round_off([*OUTSIDE, *RIM, *INSIDE], 3), 0.0022)
    r, z = line.T
    r[0] = r[-1] = 1e-5
    inner = run > run[-1] - 0.098
    angle = np.arange(AROUND) * TAU / AROUND
    # The hook leaves fine rings behind, and two lines were cut on purpose.
    ring = 0.00013 * objects.noise(711, len(r), 1, (1, 1.3))[:, 0] * ease(0.0, 0.02, r)
    outside = ~inner & (z > 0.008)
    ring -= 0.0007 * np.exp(-(((z - 0.0445) / 0.0011) ** 2)) * outside
    ring -= 0.0005 * np.exp(-(((z - 0.0412) / 0.0010) ** 2)) * outside
    wave = 0.00035 * objects.noise(712, len(r), AROUND, (12, 6))
    far = r[:, None] + (ring[:, None] + wave) * np.where(inner, -1, 1)[:, None] * ease(0.0, 0.03, r)[:, None]
    # Where the rim was knocked.
    for at, wide, deep in ((0.9, 0.035, 0.0016), (3.7, 0.05, 0.0011), (5.2, 0.022, 0.0020)):
        off = (angle - at + np.pi) % TAU - np.pi
        far -= deep * np.exp(-((off / wide) ** 2)) * np.exp(-(((run - run[inner][0] + 0.003) / 0.004) ** 2))[:, None]
    x, y = -far * np.cos(angle), 0.972 * far * np.sin(angle)
    up = z[:, None] + 0.0011 * np.cos(2 * angle) * ease(0.04, 0.085, far)
    rings = np.stack([x, y, up], axis=-1)

    # The chart lies on it as on a board. On the walls it goes on without a stretch.
    round_ = np.append(angle, TAU)
    way = np.where(inner, run[-1] - run, run)[:, None]
    u, v = -way * np.cos(round_), way * np.sin(round_)
    shift = np.where(inner, 0.33, 0.0)[:, None]
    uv = on_board(u + 0.4 * shift, v + shift)

    # Year rings, seen where the bowl cuts through them.
    p = np.concatenate([rings, rings[:, :1]], axis=1)
    heart = np.hypot(p[..., 0] - 0.012, p[..., 2] + 0.075)
    years = np.interp(heart * 1000, np.arange(0, 220), objects.noise(713, 220, 1, (1, 2.4))[:, 0])
    cut = np.abs(np.sin(round_)) ** 3 * ease(0.050, 0.084, np.append(far, far[:, :1], axis=1)) * ~inner[:, None]
    # Pottage has darkened the inside, hands the rim, and tables the foot.
    blot = objects.noise(714, len(r), AROUND, (7, 9))
    blot = np.concatenate([blot, blot[:, :1]], axis=1)
    fat = ease(0.052, 0.036, p[..., 2] + 0.0035 * blot) * inner[:, None]
    hands = np.exp(-(((run - run[inner][0]) / 0.020) ** 2))[:, None] * np.ones_like(fat)
    tint = mix(np.ones((*fat.shape, 3)) * [0.60, 0.49, 0.37], [0.74, 0.57, 0.40], 0.7 * hands)
    tint = mix(tint, [0.34, 0.245, 0.165], 0.78 * np.clip(fat + 0.05 * blot * (fat > 0.05), 0, 1))
    tint = mix(tint, [0.30, 0.25, 0.19], 0.55 * ease(0.010, 0.0, p[..., 2]) * ~inner[:, None])
    tint = tint * (1 + 0.060 * years - 0.22 * cut + 0.022 * blot)[..., None]
    rough = 1 - 0.30 * fat - 0.28 * hands
    shells = wood.skin(rings, uv, rough, 1.0, (False, False))
    shells[0][0][:, 8:11] = tint.reshape(-1, 3)
    return shells


def spoon():
    """Cut from one piece of ash with a knife and lying in the bowl."""
    long, around = 0.172, 36
    t = np.concatenate([[0, 0.004, 0.012], np.linspace(0.03, 0.34, 15), np.linspace(0.37, 0.98, 18), [0.992, 1.0]])
    half = np.interp(t, [0, 0.004, 0.012, 0.03, 0.07, 0.14, 0.21, 0.27, 0.32, 0.36, 0.42, 0.7, 0.98, 0.992, 1.0],
                     [0.004, 0.0085, 0.0130, 0.0178, 0.0222, 0.0240, 0.0222, 0.0170, 0.0105, 0.0062, 0.0046, 0.0042, 0.0050, 0.0042, 0.0018])  # fmt: skip
    deep = 0.0090 * ease(0.0, 0.10, t) * ease(0.325, 0.22, t)
    wall = np.interp(t, [0, 0.03, 0.20, 0.32, 0.42, 1.0], [0.0011, 0.0020, 0.0030, 0.0042, 0.0040, 0.0031])
    # The handle goes up from the bowl and is a little bent.
    lift = 0.0060 * ease(0.30, 0.46, t) + 0.0025 * np.sin(np.pi * ease(0.4, 1.0, t))
    q = np.arange(around) * TAU / around
    c, s = np.cos(q), np.sin(q)
    across = half[:, None] * np.sign(c) * np.abs(c) ** 0.92
    hollow = 1 - np.minimum(np.abs(across) / np.maximum(half[:, None] - 0.0011, 1e-4), 1) ** 2.2
    top = lift[:, None] - deep[:, None] * hollow
    under = lift[:, None] - (deep[:, None] * np.maximum(hollow, 0) + wall[:, None]) * np.abs(s) ** 0.55
    high = np.where(s >= 0, top + 0.0006 * s, under)
    high += 0.00018 * objects.noise(721, len(t), around, (2.0, 2.4))
    rings = np.stack([long * t[:, None] + 0 * c, across, high], axis=-1)
    uv = on_board(0.030 + np.append(across, across[:, :1], axis=1), (long * t)[:, None])
    t2 = t[:, None] * np.ones(around + 1)
    held = np.exp(-(((t2 - 0.78) / 0.22) ** 4))
    wet = ease(0.36, 0.20, t2)
    tint = mix(np.ones((*t2.shape, 3)) * [0.72, 0.59, 0.44], [0.86, 0.66, 0.46], held)
    tint = mix(tint, [0.42, 0.30, 0.20], 0.75 * wet)
    shells = wood.skin(rings, uv, 1 - 0.32 * np.maximum(held, wet), 1.0, (True, True), end_uv=uv[0])
    shells[0][0][:, 8:11] = tint.reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = [0.6, 0.45, 0.31]
    # Its mouth rests in the bottom, its handle on the rim.
    tilt, turn = np.radians(20.5), np.radians(8)
    cs, sn = np.cos(tilt), np.sin(tilt)
    lean = np.array([[cs, 0, -sn], [0, 1, 0], [sn, 0, cs]])
    spin = np.array([[np.cos(turn), -np.sin(turn), 0], [np.sin(turn), np.cos(turn), 0], [0, 0, 1]])
    move = spin @ lean
    for v, _ in shells:
        v[:, :3] = v[:, :3] @ move.T + [-0.045, -0.010, 0.0232]
        v[:, 4:7] = v[:, 4:7] @ move.T
    return shells


MODELS = {"bowl": (bowl,), "bowl-spoon": (bowl, spoon)}


def main():
    folder, chart = Path(sys.argv[-1]), turned_ash()
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        shells = [shell for make in MODELS[name] for shell in wood.outward(make())]
        objects.write(folder / f"{name}.bin", [("wood", chart, wood.packed(shells))])


if __name__ == "__main__":
    main()
