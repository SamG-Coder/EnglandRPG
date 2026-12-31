"""A fleece that is rolled up and tied, and a sack of wool, for the living village.

    blender.exe -b --factory-startup -P tools/blender/raw_wool.py -- [NAME ...] fixtures/life

  fleece     as it left the shearer: folded in from both sides, rolled from the
             tail and tied with a rope of its own wool. It lies along X with its
             origin below its middle on the floor
  wool-sack  as much as one man takes on his shoulder. It lies along X with its
             origin below its middle, 0.16 m under its axis

Measures and sources stand in docs/history/story-things.md.
"""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import farm_wood as wood  # noqa: E402
import objects  # noqa: E402
import sack  # noqa: E402
from farm_wood import TAU, unit  # noqa: E402
from hewn import ease, mix  # noqa: E402
from house_tools import fleece as combed  # noqa: E402

TILE = (0.0768, 0.192)  # metres of the wool chart, across the fibres and along them
CREAM, GREASE, DIRT = np.array([0.80, 0.70, 0.51]), np.array([0.66, 0.50, 0.28]), np.array([0.45, 0.34, 0.21])
LONG, THICK = 0.170, 0.128  # half of its length, and half of its thickness


def body(seed):
    """The roll under its locks: radius at each place along it and round it."""
    rng = np.random.default_rng(seed)
    phase = rng.uniform(0, TAU, 8)

    def radius(x, a):
        end = np.sqrt(np.clip(1 - np.abs(x / LONG) ** 5, 0, 1))
        r = THICK * end * (1 + 0.05 * np.cos(2 * a + phase[0]) + 0.035 * np.cos(3 * a + phase[1] + 9 * x) + 0.03 * np.sin(15 * x + phase[2]))
        # The rope of wool cuts in round its middle, and the last flap ends in a step.
        r = r * (1 - 0.16 * np.exp(-(((x - 0.012 * np.sin(a)) / 0.020) ** 2)))
        step = (a - 0.9 + np.pi) % TAU / TAU
        return r * (1 - 0.075 * step)

    return radius


def lie(p):
    """Its own weight presses it flat below."""
    p = np.array(p, dtype=float)
    low = -0.80 * THICK
    under = p[..., 2] < low
    p[..., 2] = np.where(under, low + 0.18 * (p[..., 2] - low), p[..., 2])
    p[..., 2] *= 0.94
    return p


FLOOR = 0.94 * (0.80 + 0.18 * 0.22) * THICK


def fleece():
    rng = np.random.default_rng(901)
    radius = body(902)
    rows, around = 60, 84
    x = LONG * np.sin(np.linspace(-0.5 * np.pi, 0.5 * np.pi, rows)) * 0.999
    a = np.arange(around) * TAU / around
    gx, ga = np.meshgrid(x, a, indexing="ij")
    lump = objects.noise(903, rows, around, (3.4, 3.0))
    r = np.maximum(radius(gx, ga) * 0.965 + 0.0014 * lump, 1e-4)
    rings = lie(np.stack([gx, r * np.cos(ga), r * np.sin(ga)], axis=-1))
    ring = np.append(a, TAU)
    uv = np.stack(np.broadcast_arrays(0.11 * ring[None] / TILE[0] * 1.0, x[:, None] / TILE[1]), axis=-1)
    uv[..., 0] = np.round(0.11 * TAU / TILE[0]) * ring / TAU
    shells = wood.outward(wood.skin(rings, uv, 1.0, 1.0, (False, False)))
    shells[0][0][:, 8:11] = (mix(CREAM, GREASE, np.clip(0.55 + 0.25 * np.concatenate([lump, lump[:, :1]], axis=1), 0, 1)) * 0.92).reshape(-1, 3)
    # Locks. Those that grew beside each other still lie the same way. Each is thin
    # and flat, waves a little and ends in a curl, where the weather had it.
    count = 1700
    cx, ca = rng.uniform(-0.99, 0.99, count) * LONG, rng.uniform(0, TAU, count)
    order = np.argsort(rng.random(count))
    drift = 1.1 * np.sin(17 * cx + 2 * ca + 1) + 0.9 * np.sin(3 * ca - 23 * cx) + rng.normal(0, 0.30, count)
    long, wide = rng.uniform(0.026, 0.050, count), rng.uniform(0.0050, 0.0105, count)
    steps, across = 8, 4
    t, s = np.linspace(0, 1, steps), np.linspace(-1, 1, across)
    for k in order:
        # The way that it lies on the roll.
        turn = drift[k] + rng.normal(0, 0.5) * t**1.5 + rng.choice([-1, 1]) * 2.3 * np.clip(t - 0.62, 0, 1)
        step = long[k] / (steps - 1)
        du, dv = np.cos(turn), np.sin(turn)
        lx = np.append(0, np.cumsum(0.5 * (du[1:] + du[:-1]))) * step
        lv = np.append(0, np.cumsum(0.5 * (dv[1:] + dv[:-1]))) * step
        crimp = 0.0011 * np.sin(TAU * (3.0 * t + rng.random()))
        shape = wide[k] * np.interp(t, [0, 0.15, 0.55, 0.85, 1.0], [0.45, 0.90, 1.0, 0.55, 0.06])
        off = shape[:, None] * s + crimp[:, None]
        here = max(radius(cx[k], ca[k]), 0.03)
        lx = np.clip(cx[k] + lx[:, None] - dv[:, None] * off, -LONG * 1.01, LONG * 1.01)
        la = ca[k] + (lv[:, None] + du[:, None] * off) / here
        lift = 0.0002 + rng.uniform(0.0002, 0.0014) * np.sin(np.pi * np.clip(t, 0, 1)) + rng.uniform(0.0, 0.0016) * np.clip(t - 0.55, 0, 1) * 2
        high = 0.0015 * (1 - s**2) + lift[:, None] - 0.0010 * (np.abs(s) > 0.9)
        r = np.maximum(radius(np.clip(lx, -0.995 * LONG, 0.995 * LONG), la), 0.0) * 0.965 + 0.0008 + high
        # Over the ends it lies on the face of the roll.
        beyond = np.clip((np.abs(lx) - 0.93 * LONG) / (0.07 * LONG), 0, 1)
        p = lie(np.stack([lx + np.sign(lx) * beyond * high, r * np.cos(la), r * np.sin(la)], axis=-1))
        way = rng.uniform(0, 1, 2)
        uv = np.stack(np.broadcast_arrays(way[0] + (shape[:, None] * s) / TILE[0], way[1] + (t * long[k])[:, None] / TILE[1]), axis=-1)
        tip = ease(0.50, 1.0, t)[:, None]
        base = mix(CREAM, GREASE, np.array(np.clip(0.45 + 0.35 * np.sin(11 * cx[k] + 2 * ca[k]) + rng.normal(0, 0.18), 0, 1))) * rng.uniform(0.90, 1.06)
        tint = mix(np.ones((steps, across, 3)) * base, DIRT, np.broadcast_to(rng.uniform(0.1, 0.8) * tip, (steps, across)))
        tint = tint * (0.80 + 0.20 * (1 - s**2))[None, :, None]
        v, f = wood.skin(p, uv, 1.0, 1.0, (False, False), closed=False)[0]
        v[:, 8:11] = tint.reshape(-1, 3)
        middle = p.reshape(-1, 3).mean(axis=0)
        if v[:, 4:7].mean(axis=0) @ (middle * [0.6, 1, 1]) < 0:
            v[:, 4:7] *= -1
            f = f[:, ::-1]
        shells.append((v, f))
    # The rope: the wool of the neck, drawn out and twisted, twice round it.
    q = np.linspace(0, TAU * 2.0, 150)
    at = 0.012 * np.sin(q) + np.interp(q, [0, TAU * 2], [-0.0065, 0.0065])
    far = radius(at, q) * 0.97 + 0.0065
    path = lie(np.stack([at, far * np.cos(q), far * np.sin(q)], axis=1))
    shells += rope(path, 0.0078)
    for way in (-1, 1):
        t = np.linspace(0, 1, 16)
        start = path[0] if way < 0 else path[-1]
        end = np.stack([start[0] + way * (0.004 + 0.055 * t), start[1] + 0.012 * np.sin(np.pi * t) - 0.004 * t, start[2] - 0.050 * t**1.8 * (1 if way < 0 else 0.6)], axis=1)
        shells += rope(end, np.interp(t, [0, 0.7, 1], [0.0072, 0.0062, 0.0018]))
    for v, _ in shells:
        v[:, 2] += FLOOR
    return [("wool", combed(), wood.packed(shells))]


def rope(path, radius):
    path = np.asarray(path, dtype=float)
    _, side, up = wood.frame(path, (0.93, 0.17, 0.31))
    around = 14
    a = np.arange(around) * TAU / around
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1)))
    # Two strands that turn about each other.
    twist = 1 + 0.17 * np.cos(2 * a - (run / 0.0075)[:, None])
    r = np.broadcast_to(radius, len(path))[:, None] * twist
    rings = path[:, None] + (r * np.cos(a))[..., None] * side[:, None] + (r * np.sin(a))[..., None] * up[:, None]
    turn = np.arange(around + 1) / around
    uv = np.stack(np.broadcast_arrays(turn * 1.0, run[:, None] / TILE[1] + 0.6 * turn), axis=-1)
    shells = wood.outward(wood.skin(rings, uv, 1.0, 1.0, (True, True), end_uv=uv[0]))
    shade = np.concatenate([twist, twist[:, :1]], axis=1)
    shells[0][0][:, 8:11] = (np.clip(2.6 * (shade - 1) + 0.80, 0.45, 1.15)[..., None] * mix(CREAM, GREASE, np.array(0.4))).reshape(-1, 3)
    for lid, _ in shells[1:]:
        lid[:, 8:11] = GREASE
    return shells


def wool_sack():
    """Canvas filled with fleeces that were trodden down. Its mouth was sewn and
    tied, and each corner is drawn out to an ear, to lift it by."""
    rng = np.random.default_rng(911)
    phase = rng.uniform(0, TAU, 12)
    half, thick = 0.46, 0.178
    rows, around = 104, 132
    # Rows lie closer at the ends, where the cloth is gathered.
    s = np.linspace(-1, 1, rows)
    x = half * np.sign(s) * (1 - (1 - np.abs(s)) ** 1.5)
    a = np.arange(around) * TAU / around
    gx, ga = np.meshgrid(x, a, indexing="ij")
    u = np.abs(gx) / half
    # Towards both ends it is sewn flat, so its section goes from round to wide.
    flat = ease(0.62, 1.0, u)
    high = thick * np.sqrt(np.clip(1 - (0.985 * u) ** 5.5, 0, 1)) * (1 - 0.06 * u)
    broad = thick * (1.02 - 0.10 * u**3 + 0.10 * flat)
    lumps = 0.013 * np.cos(2 * ga + phase[0] + 13 * gx) + 0.011 * np.cos(3 * ga + phase[1] - 17 * gx) + 0.008 * np.cos(4 * ga + phase[2] + 25 * gx)
    lumps += 0.0075 * objects.noise(912, rows, around, (9, 10))
    lumps *= ease(1.0, 0.75, u)
    # A cord round its middle keeps it from bursting.
    waist = np.exp(-(((gx - 0.02) / 0.022) ** 2)) + 0.45 * np.exp(-(((gx - 0.02) / 0.075) ** 2))
    pleat = np.cos(17 * (ga + 0.12 * np.cos(2 * ga + phase[3])) + phase[4]) + 0.5 * np.cos(9 * ga + phase[5])
    fold = 0.0036 * pleat * np.exp(-(((np.abs(gx - 0.02) - 0.030) / 0.040) ** 2))
    gather = 0.0050 * (np.cos(13 * ga + phase[6]) + 0.6 * np.cos(21 * ga + phase[7])) * ease(0.70, 0.93, u) * ease(1.0, 0.95, u)
    r = 1 + (lumps + fold + gather) / thick - 0.085 * waist
    y, z = broad * r * np.cos(ga), np.maximum(high, 0.0035) * r * np.sin(ga)
    # The seam at both ends stands out as a flat edge.
    crease = objects.noise(913, rows, around, (4, 2.2))
    z += 0.0016 * crease * ease(1.0, 0.9, u)
    p = np.stack([gx + 0.010 * np.sin(2.2 * y / thick + phase[8]) * u**4 * np.sign(gx), y, z], axis=-1)
    low = -0.86 * thick
    p[..., 2] = np.where(p[..., 2] < low, low + 0.12 * (p[..., 2] - low), p[..., 2])
    # It gives way a little where its middle lies on a shoulder or a floor.
    p[..., 2] += 0.010 * (gx / half) ** 2
    tile = sack.SIDE / 4 * sack.THREAD
    ring = np.arange(around + 1) / around
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=2).mean(axis=1)))
    uv = np.stack(np.broadcast_arrays(1.13 * ring / tile * 1.0, run[:, None] / tile), axis=-1)
    stain = np.concatenate([(n := objects.noise(914, rows, around, (9, 8))), n[:, :1]], axis=1)
    pz = np.concatenate([p, p[:, :1]], axis=1)
    dirt = np.clip(0.42 * ease(-0.55 * thick, -0.95 * thick, pz[..., 2] + 0.02 * stain) + 0.16 * np.maximum(stain - 0.7, 0) + 0.22 * ease(0.90, 1.0, np.abs(pz[..., 0]) / half), 0, 0.8)
    tint = mix(np.ones((*dirt.shape, 3)) * [1.10, 1.06, 0.98], [0.46, 0.37, 0.26], dirt) * (1 + 0.05 * stain)[..., None]
    shells = wood.skin(p, uv, 1.0, 1.0, (True, True), end_uv=uv[0])
    shells[0][0][:, 8:11] = tint.reshape(-1, 3)
    shells = wood.outward(shells)
    parts = []
    # Overcast stitches close both ends.
    for end in (0, -1):
        edge = p[end]
        top = edge[np.sin(a) >= -1e-9]
        top = top[np.argsort(top[:, 1])]
        way = -1 if end == 0 else 1
        for y in np.arange(top[0, 1] + 0.012, top[-1, 1] - 0.010, 0.0145):
            here = np.array([np.interp(y, top[:, 1], top[:, i]) for i in range(3)])
            t = np.linspace(-0.9, 1.0, 7)[:, None] * np.pi * 0.62
            path = here + np.concatenate([way * (0.0050 * np.cos(t) - 0.004), 0.0035 * t, 0.0062 * np.sin(t)], axis=1)
            parts += sack.cord(path, 0.0014, float(rng.uniform(0, 0.2)), (1.05, 0.98, 0.86), 5)
    # Ears, each tied off with a cord.
    for ex in (-1, 1):
        for ey in (-1, 1):
            corner = np.array([ex * (half - 0.020), ey * (broad[0, 0] * 0.93), p[0, 0, 2]])
            out = unit(np.array([ex * 0.86, ey * 0.62, -0.10 + 0.22 * rng.uniform(-1, 1)]))
            t = np.concatenate([np.linspace(0, 0.050, 9), np.linspace(0.056, 0.105, 9)])
            rr = np.interp(t, [0, 0.022, 0.044, 0.050, 0.056, 0.075, 0.095, 0.105], [0.047, 0.031, 0.0165, 0.0135, 0.0150, 0.0225, 0.0265, 0.0240])
            q = np.arange(36) * TAU / 36
            side = unit(np.cross(out, [0, 0, 1.0]))
            up = np.cross(side, out)
            bulge = 1 + 0.16 * np.cos(7 * q + rng.uniform(0, 6)) + 0.10 * np.cos(4 * q + rng.uniform(0, 6))
            rr = rr[:, None] * bulge
            squeeze = np.interp(t, [0, 0.05, 0.105], [0.62, 1.0, 0.55])[:, None]
            ear = corner + t[:, None, None] * out + (rr * np.cos(q))[..., None] * side + (rr * squeeze * np.sin(q))[..., None] * up
            euv = np.stack(np.broadcast_arrays(np.arange(37) / 36 * 0.6 + rng.random(), t[:, None] / tile), axis=-1)
            one = wood.outward(wood.skin(ear, euv, 1.0, (0.92, 0.86, 0.76), (True, True), end_uv=euv[0]))
            shells += one
            k = np.linspace(0, TAU * 3.1, 50)
            loop = corner + (0.0475 + 0.0070 * k / k[-1])[:, None] * out + 0.0155 * (np.cos(k)[:, None] * side + np.sin(k)[:, None] * up)
            parts += sack.cord(loop, 0.0022)
    # The cord round its middle, with a knot on top and two ends.
    q = np.linspace(0.5 * np.pi, 0.5 * np.pi + TAU * 2.05, 190)
    at = 0.02 + np.interp(q, [q[0], q[-1]], [-0.0058, 0.0058])
    row = np.array([np.argmin(np.abs(x - v)) for v in at])
    column = (q / TAU * around) % around
    i, f = column.astype(int), (column % 1)[:, None]
    base = p[row, i] * (1 - f) + p[row, (i + 1) % around] * f
    out = unit(base * [0, 1, 1])
    lie_ = base + 0.0036 * out
    for _ in range(5):
        lie_[1:-1] = 0.25 * lie_[:-2] + 0.5 * lie_[1:-1] + 0.25 * lie_[2:]
    lie_ += 0.0010 * out
    lie_[:, 0] = at
    parts += sack.cord(lie_, 0.0036)
    top = lie_[0] + [0.006, 0, 0.004]
    k = np.linspace(0, TAU * 1.3, 20)
    parts += sack.cord(top + np.stack([0.0085 * np.cos(k), 0.0080 * np.sin(k), 0.0035 + 0.0030 * np.sin(2 * k)], axis=1), 0.0036)
    for way, long in ((-1, 0.120), (1, 0.085)):
        t = np.linspace(0, 1, 18)
        ey = way * (0.006 + long * t)
        col = np.array([np.argmin(np.abs(np.where(np.sin(a) > 0, p[row[0], :, 1], 9) - v)) for v in ey])
        ez = p[row[0], col, 2] + 0.0050 + 0.006 * np.sin(np.pi * t)
        parts += sack.cord(np.stack([top[0] + 0.030 * np.sin(1.4 * t) * way, ey, ez], axis=1), 0.0034)
    for v, _ in shells + parts:
        v[:, 2] += 0.159
    low = min(v[:, 2].min() for v, _ in shells)
    print(f"the lowest point of the sack lies at {1000 * low:.1f} mm")
    return [("linen", sack.weave(), wood.packed(shells + parts))]


MODELS = {"fleece": fleece, "wool-sack": wool_sack}


def main():
    folder = Path(sys.argv[-1])
    for name in [name for name in MODELS if name in sys.argv] or MODELS:
        objects.write(folder / f"{name}.bin", MODELS[name]())


if __name__ == "__main__":
    main()
