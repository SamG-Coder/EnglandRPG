"""Split tallies of hazel and the knife that cuts them, for the living village.

    blender.exe -b --factory-startup -P tools/blender/tallies.py -- [NAME ...] fixtures/life

  tally         one half of a split stick. +Z runs along it, the origin is its
                middle, and the cleft side looks to +X
  tally-hung    the same on a loop of cord. The origin is the nail that the cord
                hangs from, and the stick hangs down from it. There are four
                of them with other cuts, tally-hung-2 to tally-hung-4
  tally-bundle  thirty of them tied together, standing along +Z, the origin in
                the middle, where a hand goes round it
  tally-knife   a small knife, the origin in the closed hand, +Z towards the
                point, and the edge looks to +X

Measures and sources stand in docs/history/story-things.md.
"""
from functools import partial
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood  # noqa: E402
import objects  # noqa: E402
from farm_wood import CORD, HAZEL, HORN, IRON, SPLIT, TAU  # noqa: E402
from hewn import ease, mix  # noqa: E402

LONG, HALF = 0.178, 0.0088  # metres along it, and half of its width


def notches(rng):
    """Where the knife went in: place along it, half as wide as the cut, depth
    and side. A wide one stands for a shilling and a narrow one for a penny."""
    found, at = [], 0.026 + rng.uniform(0, 0.006)
    for _ in range(rng.integers(2, 6)):
        found.append((at, 0.0030, 0.0040, 1))
        at += rng.uniform(0.0088, 0.0100)
    at += 0.007
    for _ in range(rng.integers(3, 10)):
        found.append((at, 0.0013, 0.0021, 1))
        at += rng.uniform(0.0042, 0.0050)
    if rng.random() < 0.5:
        at = 0.045 + rng.uniform(0, 0.03)
        for _ in range(rng.integers(1, 5)):
            found.append((at, 0.0013, 0.0020, -1))
            at += 0.0048
    return found


def stick(seed, long=LONG, half=HALF, fine=True):
    """Half of a hazel rod. Its bark is left on the back only, and the notches go
    in at the edge, so that the other half has got them too."""
    rng = np.random.default_rng(seed)
    cuts = notches(rng)
    lips = [at + side * wide for at, wide, _, _ in cuts for side in (-1, 1)]
    z = np.concatenate([[0, 0.0007, 0.0020], np.linspace(0.006, long - 0.006, 15 if fine else 8), [long - 0.0020, long - 0.0007, long]])
    # A row that lies on a cut would blunt it.
    z = np.array([v for v in z if all(abs(v - at) > wide + 0.0006 for at, wide, _, _ in cuts)])
    z = np.sort(np.concatenate([z, np.repeat(lips, 2), [at for at, *_ in cuts]]))
    side = np.linspace(0, 1, 3)
    #: Each piece of the way round has points of its own: the cleft face, the shaved
    #: side, the bark of the back and the other shaved side.
    flat = np.stack([np.array([-1, -0.72, -0.35, 0, 0.35, 0.72, 1]), np.zeros(7)], axis=1)
    right = np.stack([1 - 0.22 * side**1.5, 0.52 * side], axis=1)
    a = np.linspace(np.arctan2(0.52, 0.78), np.pi - np.arctan2(0.52, 0.78), 8)
    back = np.stack([np.cos(a), np.sin(a)], axis=1) * np.hypot(0.78, 0.52)
    left = right[::-1] * [-1, 1]
    shape = np.concatenate([flat, right, back, left])
    kinds = np.repeat([0, 1, 2, 3], [7, 3, 8, 3])
    ends = np.interp(z, [0, 0.0007, 0.0020, long - 0.0020, long - 0.0007, long], [0.84, 0.95, 1, 1, 0.95, 0.84])
    bow = rng.uniform(-0.0016, 0.0016) * np.sin(np.pi * z / long) + rng.uniform(-0.0006, 0.0006) * np.sin(TAU * z / long)
    swell = 1 + 0.035 * np.interp(z, np.linspace(0, long, 9), rng.normal(0, 1, 9))
    x = half * (swell * ends)[:, None] * shape[:, 0]
    y = half * (swell * ends)[:, None] * shape[:, 1] * 0.92
    # The cleft side follows the grain and is never quite flat.
    y += np.where(kinds == 0, 0.00030, 0.0) * np.interp(z, np.linspace(0, long, 14), rng.normal(0, 1, 14))[:, None] * (1 - shape[:, 0] ** 2)
    deep = np.zeros((len(z), 2))
    for at, wide, far, way in cuts:
        row = np.abs(z - at) < 1e-9
        deep[row, 0 if way > 0 else 1] = far
    fresh = np.maximum((x > (half * swell * ends - deep[:, 0])[:, None] + 1e-6), (x < -(half * swell * ends - deep[:, 1])[:, None] - 1e-6))
    x = np.minimum(x, (half * swell * ends - deep[:, 0])[:, None])
    x = np.maximum(x, -(half * swell * ends - deep[:, 1])[:, None])
    rings = np.stack([-y, x + bow[:, None], np.broadcast_to(z[:, None] - long / 2, x.shape)], axis=-1)
    place = rng.uniform(-0.10, 0.10)
    face = wood.on(SPLIT, np.clip(0.0004 + 0.95 * shape[:, 0] * half, -0.0155, 0.0155) + 0 * z[:, None], place + z[:, None] - long / 2)
    shaved = wood.on(SPLIT, np.where(kinds == 1, 0.0112, -0.0112) + 0.0050 * (shape[:, 1] - 0.3) + 0 * z[:, None], -place + z[:, None] - long / 2)
    bark = wood.on(HAZEL, 0.0140 * np.where(kinds == 2, shape[:, 0], 0) + 0 * z[:, None], place + 0.12 + z[:, None] - long / 2)
    uv = np.where((kinds == 0)[:, None], face, np.where((kinds == 2)[:, None], bark, shaved))
    hands = wood.palms(z, (long * 0.62, 0.05))[:, None] * np.ones(len(shape))
    aged = rng.uniform(0.70, 0.94)
    tint = mix(np.ones((*x.shape, 3)) * [0.92, 0.80, 0.62], [0.74, 0.55, 0.37], 0.75 * hands) * aged
    tint = np.where((kinds == 2)[None, :, None], np.ones(3) * [1.05, 0.98, 0.9], tint)
    # Smoke has settled on it, but a cut stays light.
    tint = mix(tint, [1.05, 0.95, 0.78], 0.8 * fresh)
    shells = wood.skin(rings, uv, 1 - 0.30 * hands, 1.0, (True, True), closed=False)
    shells[0][0][:, 8:11] = tint.reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = [0.85, 0.74, 0.6]
    return wood.outward(shells)


def moved(shells, turn=None, by=(0.0, 0.0, 0.0)):
    for v, _ in shells:
        if turn is not None:
            v[:, :3], v[:, 4:7] = v[:, :3] @ np.transpose(turn), v[:, 4:7] @ np.transpose(turn)
        v[:, :3] += by
    return shells


def about(axis, angle):
    axis = np.asarray(axis, dtype=float) / np.linalg.norm(axis)
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + np.sin(angle) * k + (1 - np.cos(angle)) * k @ k


def string(path, radius=0.0011, tint=(0.80, 0.74, 0.62), around=6):
    """Thin hemp cord. The chart goes there and back along it."""
    path = np.asarray(path, dtype=float)
    _, side, up = wood.frame(path, (0.31, 0.17, 0.93))
    a = np.arange(around) * TAU / around
    rings = path[:, None] + radius * (np.cos(a)[:, None] * side[:, None] + np.sin(a)[:, None] * up[:, None])
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    uv = wood.on(CORD, 0.0098 * (1 - 2 * np.abs(2 * np.arange(around + 1) / around - 1)), wood.along(CORD, 2.0 * run)[:, None])
    return wood.outward(wood.skin(rings, uv, 1.0, tint, end_uv=np.repeat(wood.on(CORD, 0.0, 0.0)[None], around + 1, axis=0)))


def curve(points, count):
    """A soft line through a few places."""
    p = np.asarray(points, dtype=float)
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1)))
    q = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    out = []
    for s in np.linspace(0, run[-1], count):
        i = min(np.searchsorted(run, s, side="right") - 1, len(p) - 2)
        t = (s - run[i]) / (run[i + 1] - run[i])
        a, b, c, d = q[i : i + 4]
        out.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t**2 + (3 * b - a - 3 * c + d) * t**3))
    return np.array(out)


def tally():
    return stick(733)


def hung(seed):
    """The cord goes round it in a groove near its end, is tied there and hangs
    from the nail in a loop."""
    shells = moved(stick(seed), None, (0, 0, -0.105 - LONG / 2))
    top = -0.105
    a = np.linspace(0.3, 0.3 + TAU * 2.3, 40)
    turns = np.stack([-0.0036 - 0.0056 * np.cos(a), 0.0100 * np.sin(a), top - 0.0125 + 0.0042 * (a - a[0]) / (a[-1] - a[0])], axis=1)
    shells += string(turns)
    knot = (0.0036, 0.0008, top - 0.010)
    line = [knot, (0.0044, -0.0010, top - 0.003), (0.0030, -0.0050, top + 0.020), (0.0010, -0.0062, top + 0.060), (0.0, -0.0036, -0.0065),
            (0.0, 0.0, 0.0), (0.0, 0.0036, -0.0065), (0.0016, 0.0070, top + 0.056), (0.0034, 0.0046, top + 0.018), (0.0046, 0.0012, top - 0.002), knot]  # fmt: skip
    shells += string(curve(line, 54))
    q = np.linspace(0, TAU * 1.3, 16)
    shells += string(np.array(knot) + np.stack([0.0008 + 0.0012 * np.sin(2 * q), 0.0026 * np.cos(q), 0.0028 * np.sin(q)], axis=1))
    for way, long in ((-1, 0.022), (1, 0.014)):
        t = np.linspace(0, 1, 7)
        shells += string(np.array(knot) + np.stack([0.0012 + 0.003 * t, way * (0.0014 + 0.005 * t), -long * t**1.2], axis=1))
    return shells


def bundle():
    """They lie as they fell into the hand, no two at the same height."""
    rng = np.random.default_rng(751)
    # Places for thirty sticks, found by letting them press on each other.
    p = rng.normal(0, 0.016, (30, 2))
    for _ in range(600):
        d = p[:, None] - p[None]
        far = np.linalg.norm(d, axis=2) + np.eye(30)
        push = np.clip(0.0142 - far, 0, None)[..., None] * d / far[..., None]
        p += 0.35 * push.sum(axis=1) - 0.020 * p
    shells = []
    for k, (x, y) in enumerate(p):
        size = rng.uniform(0.86, 1.12)
        one = stick(760 + k, LONG * rng.uniform(0.84, 1.10), HALF * size * 0.84, fine=False)
        lean = about((0, 0, 1), rng.uniform(0, TAU))
        away = np.array([-y, x, 0]) * rng.uniform(-0.6, 1.0) + rng.normal(0, 0.004, 3) * [1, 1, 0]
        shells += moved(one, about((*away[:2], 1e-6), np.linalg.norm(away) * 2.2) @ lean, (x, y, rng.normal(0, 0.007)))
    # The cord lies on whatever stands out furthest.
    points = np.concatenate([v[:, :3] for v, _ in shells])
    for low, start in ((0.030, 0.2), (0.0355, 2.6)):
        near = points[np.abs(points[:, 2] - low) < 0.012]
        turn, reach = np.arctan2(near[:, 1], near[:, 0]), np.hypot(near[:, 0], near[:, 1])
        a = np.linspace(start, start + TAU * 2.15, 96)
        off = np.abs((a[:, None] - turn + np.pi) % TAU - np.pi)
        r = np.array([reach[row < 0.20].max() if (row < 0.20).any() else 0.03 for row in off])
        r = np.convolve(np.pad(r, 4, mode="edge"), np.hanning(11)[1:-1] / np.hanning(11).sum(), mode="valid") + 0.0014
        shells += string(np.stack([r * np.cos(a), r * np.sin(a), low - 0.004 + 0.0032 * (a - start) / TAU], axis=1), 0.0013)
    first = np.array([r[0] * np.cos(start), r[0] * np.sin(start), 0.0335])
    out = np.array([np.cos(start), np.sin(start), 0])
    side = np.array([-out[1], out[0], 0])
    q = np.linspace(0, TAU * 1.3, 18)
    shells += string(first + 0.0022 * out + (0.0032 * np.cos(q))[:, None] * side + np.outer(0.0034 * np.sin(q), [0, 0, 1]) + np.outer(0.0014 * np.sin(2 * q), out), 0.0013)
    for way, long in ((-1, 0.060), (1, 0.044)):
        t = np.linspace(0, 1, 12)
        path = first + np.outer(0.003 + 0.010 * t - 0.006 * t**2, out) + np.outer(way * (0.002 + 0.014 * np.sin(1.8 * t)), side) + np.outer(-long * t**1.25, [0, 0, 1])
        shells += string(path, 0.0013)
    return shells


def knife():
    """A blade of 86 mm on a tang, in a handle of horn."""
    z = np.concatenate([[-0.054, -0.0532, -0.051], np.linspace(-0.046, 0.040, 13), [0.0440, 0.0452]])
    wide = np.interp(z, [-0.054, -0.0532, -0.051, -0.030, 0.0, 0.030, 0.0440, 0.0452], [0.012, 0.0158, 0.0182, 0.0190, 0.0166, 0.0158, 0.0150, 0.0138])
    around = 20
    q = np.arange(around) * TAU / around
    x = 0.5 * wide[:, None] * np.sign(np.cos(q)) * np.abs(np.cos(q)) ** 0.8 + (0.0016 * np.sin(np.pi * (z + 0.054) / 0.1))[:, None]
    y = 0.36 * wide[:, None] * np.sign(np.sin(q)) * np.abs(np.sin(q)) ** 0.8
    rings = np.stack([x, y, np.broadcast_to(z[:, None], x.shape)], axis=-1)
    fold = 0.020 * (1 - 2 * np.abs(2 * np.arange(around + 1) / around - 1))
    uv = wood.on(HORN, fold, z[:, None])
    hands = wood.palms(z, (0.0, 0.04))[:, None] * np.ones(around + 1)
    shells = wood.outward(wood.skin(rings, uv, 1 - 0.2 * hands, 1.15, (True, True), end_uv=np.repeat(wood.on(HORN, 0, 0)[None], around + 1, axis=0)))
    z = np.concatenate([[0.0445, 0.0475], np.linspace(0.052, 0.120, 12), [0.125, 0.1285, 0.1305]])
    back = np.interp(z, [0.0445, 0.095, 0.1305], [-0.0066, -0.0062, 0.0036])
    edge = np.interp(z, [0.0445, 0.052, 0.080, 0.105, 0.120, 0.1305], [0.0068, 0.0072, 0.0060, 0.0062, 0.0056, 0.0040])
    # Years on the stone have hollowed its edge.
    s = np.array([0, 0.03, 0.3, 0.72, 0.965, 1.0])
    thick = np.interp(s, [0, 0.03, 0.3, 0.72, 0.965, 1.0], [0.0007, 0.0011, 0.0010, 0.0007, 0.0002, 0.00004])
    share = np.concatenate([s, s[-2:0:-1]])
    way = np.concatenate([thick, -thick[-2:0:-1]])
    thin = np.interp(z, [0.0445, 0.11, 0.1305], [1.15, 0.85, 0.35])
    x = back[:, None] + (edge - back)[:, None] * share
    rings = np.stack([x, thin[:, None] * way, np.broadcast_to(z[:, None], x.shape)], axis=-1)
    closed = np.append(share, share[0])
    uv = wood.on(IRON, (0.5 - closed) * 0.014 + 0 * z[:, None], (z - 0.087)[:, None] * 0.9)
    bright = ease(0.55, 0.95, closed) * np.ones((len(z), 1))
    blade = wood.outward(wood.skin(rings, uv, 1 - 0.45 * bright, 1.0, (True, True), end_uv=np.repeat(wood.on(IRON, 0, 0)[None], len(share) + 1, axis=0)))
    blade[0][0][:, 8:11] = mix(np.ones((*bright.shape, 3)) * [1.45, 1.5, 1.55], [1.95, 1.97, 1.97], bright).reshape(-1, 3)
    return shells + blade


MODELS = {"tally": tally, **{f"tally-hung{end}": partial(hung, seed) for end, seed in (("", 745), ("-2", 748), ("-3", 754), ("-4", 757))}, "tally-bundle": bundle, "tally-knife": knife}


def main():
    folder, chart = Path(sys.argv[-1]), wood.atlas()
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        objects.write(folder / f"{name}.bin", [("wood", chart, wood.packed(MODELS[name]()))])


if __name__ == "__main__":
    main()
