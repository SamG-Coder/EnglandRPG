"""The tub in which a smith cools his iron: a barrel cut down.

    blender.exe tools/blender/tub.py fixtures/life/tub.bin

The origin lies on the ground in the middle. Surface 0 is the tub and surface
1 the water.

R: an old barrel that no longer holds ale, cut down, its staves bound with
split hazel. C: its measures. The black scum is scale, ash and grease from the
iron.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
import smithy
from hewn import TAU, ease, lines, mix
from smithy import rough_lumps

BROAD, HIGH, WATER = 0.46, 0.42, 0.33  # across the widest hoop, the height, and the water
STAVES, THICK = 15, 0.017
SIZE = 512  # texels of the water, each way


def radius(z):
    """The outer side of the staves. A barrel cut in the middle is widest there."""
    return 0.5 * BROAD - 0.0095 - 0.028 * (1 - np.clip(z / HIGH, 0, 1)) ** 1.7


def staves():
    rng = np.random.default_rng(42)
    share = rng.uniform(0.82, 1.18, STAVES)
    edge = np.append(0, np.cumsum(share / share.sum())) * TAU
    out = []
    for k in range(STAVES):
        top = HIGH - 0.010 * rng.random() ** 2
        z = lines((-0.012, 0, 0.012), (0, top - 0.008, 0.020), (top - 0.008, top, 0.004))
        stock = hewn.Stock(np.array([-1.0, -0.5, 0.0]), np.array([-1, -0.94, -0.6, -0.2, 0.2, 0.6, 0.94, 1]), z)
        p, first = stock.points, stock.lattice.copy()
        middle, wide = 0.5 * (edge[k] + edge[k + 1]), 0.5 * (edge[k + 1] - edge[k])
        flat = 0.0012 * (1 - first[:, 1] ** 2) + rng.normal(0, 0.0008)
        far = radius(first[:, 2]) + flat + THICK * first[:, 0]
        q = middle + first[:, 1] * (wide - 0.0010 / 0.2)
        p[:, 0], p[:, 1] = far * np.cos(q), far * np.sin(q)
        arc = first[:, 1] * wide * 0.21
        stock.grown = np.column_stack([far - 0.2, arc, first[:, 2]])
        stock.wear(2, 0.9)
        n, m = rough_lumps(p, 0.09, k), rough_lumps(p * [1, 1, 0.4], 0.03, 4)
        tone = np.array([1.05, 0.90, 0.70]) * (rng.normal(0.92, 0.09) + 0.12 * n + 0.07 * m)[:, None]
        # Dark where water runs over the rim, wet and muddy at the foot, and black inside.
        z, inside = first[:, 2], first[:, 0] < -0.4
        tone = mix(tone, np.array([0.34, 0.30, 0.25]), 0.75 * ease(0.30, 0.43, z + 0.05 * n))
        wet = ease(0.13, 0.04, z + 0.05 * n)
        tone = mix(tone, np.array([0.26, 0.205, 0.15]), 0.85 * wet)
        tone = mix(tone, np.array([0.12, 0.11, 0.10]), 0.9 * inside * ease(HIGH, HIGH - 0.05, z + 0.02 * n))
        rough = 1 - 0.30 * wet - 0.35 * inside * ease(WATER + 0.03, WATER + 0.005, z)
        start, row = rng.uniform(0, 1.5), rng.uniform(-0.045, 0.045)

        def place(g, way, start=start, row=row):
            if way[1] == "z":
                return hewn.across(g[:, 0], g[:, 1])
            return hewn.along(g[:, 2], g[:, 1] + row if way[1] == "x" else g[:, 0] + row, start)

        out.append(hewn.packed(*stock.shell("Stave", place, rough, np.clip(tone, 0.02, 1.95))))
    return out


def hoops():
    """Split rods of hazel, in two groups. Each one is tucked under itself and
    bound with a strip of bast."""
    rng = np.random.default_rng(43)
    out = []
    for k, z in enumerate((0.052, 0.068, 0.084, 0.292, 0.309, 0.326)):
        around, whole = 96, 1.10
        q = np.linspace(0, TAU * whole, around)
        start = rng.uniform(0, TAU)
        # The two ends lie over each other for a tenth of the way.
        over = 0.0052 * ease(TAU * 0.985, TAU * 1.03, q)
        slip = 0.0035 * ease(TAU, TAU * 1.05, q)
        thick = 0.0095 * np.minimum(1, 0.25 + 9 * np.minimum(q, q[-1] - q) / TAU)
        wide = 0.0150 * np.minimum(1, 0.35 + 9 * np.minimum(q, q[-1] - q) / TAU)
        knots = 1 + 0.10 * np.exp(-(((q * 0.22 + 0.05 * k) % 0.17 - 0.085) ** 2) / 0.00008)
        height = z + 0.0012 * np.sin(3 * q + k) + slip
        far = radius(height) + 0.0013 + over + 0.40 * thick
        path = np.column_stack([far * np.cos(q + start), far * np.sin(q + start), height])
        tone = np.array([1.05, 0.72, 0.46]) * rng.uniform(0.75, 1.0) * (1 - 0.45 * ease(0.15, 0.03, z))

        def place(u, v, k=k):
            return hewn.along(u, v + 0.012 * k - 0.05, 0.21 * k)

        out.append(smithy.bar("Hoop", path, [0, 0, 1], wide * knots, thick * knots, place, 10, 0.72, tint=tone))
        for at in (0.018, 0.082):
            i = at * TAU
            angle = start + i
            loop = np.linspace(0, TAU * 3.0, 34)
            r = radius(z)
            up = 0.0098 * np.sin(loop)
            off = 0.0065 * np.cos(loop) + 0.0085
            turn = angle + (loop / TAU - 1.5) * 0.0040 / r
            path = np.column_stack([(r + off) * np.cos(turn), (r + off) * np.sin(turn), z + 0.0016 + up])
            out.append(smithy.bar("Bast", path, [-np.sin(angle), np.cos(angle), 0], 0.0046, 0.0014,
                                  lambda u, v: hewn.along(u, v + 0.03, 0.4), 6, 0.6, tint=0.75 * tone))  # fmt: skip
    return [hewn.packed(*it) for it in out]


def water():
    rows, around = 16, 72
    q = np.linspace(0, TAU, around + 1)
    t = np.linspace(0.01, 1, rows)[:, None]
    far = t * (radius(WATER) - THICK + 0.004)
    p = np.stack([far * np.cos(q), far * np.sin(q), np.full((rows, around + 1), WATER)], axis=-1)
    # It creeps up a little at the wood.
    p[..., 2] += 0.0012 * ease(0.97, 1.0, t)
    uv = 0.5 + p[..., :2] / 0.46
    vertices, triangles = smithy.sheet(p, uv)
    vertices[:, 7] = 0.02
    return hewn.packed(vertices, triangles)


def water_chart(n=SIZE):
    """Still and black. Scale and ash float at the edge and in a few rafts."""
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n - 0.5
    x, y = 0.46 * x, 0.46 * y
    far = np.hypot(x, y) / (radius(WATER) - THICK)
    cloud, soft = objects.noise(801, n, n, (60, 60)), objects.noise(802, n, n, (13, 13))
    grain, fine = objects.noise(803, n, n, (3.2, 3.2)), objects.noise(804, n, n, (0.9, 0.9))
    rim = ease(0.80, 1.0, far + 0.045 * cloud + 0.03 * soft)
    raft = ease(0.9, 1.6, cloud + 0.35 * soft + 0.5 * far)
    scum = np.clip(np.maximum(rim, 0.85 * raft) + 0.22 * grain * np.maximum(rim, raft), 0, 1)
    scum = ease(0.35, 0.75, scum)
    crumb = np.clip(objects.noise(805, n, n, (1.5, 1.5)) - 2.35, 0, 0.5) / 0.5
    scum = np.maximum(scum, 0.8 * crumb)
    colour = np.array([12, 13, 13]) * np.ones((n, n, 1))
    colour = mix(colour, np.array([46, 43, 40]) * (1 + 0.20 * fine + 0.15 * grain)[:, :, None], scum)
    colour = mix(colour, np.array([92, 88, 82]), 0.45 * scum * np.clip(grain - 0.8, 0, 1))
    rough = 0.045 + 0.70 * scum
    height = scum * (0.00025 + 0.00008 * fine + 0.00010 * grain)
    planes = objects.chart(colour, np.clip(rough, 0, 1), height, (0.46 / n, 0.46 / n))
    # What is smooth has to stay exactly smooth.
    for plane, step in zip(planes, (6, 10, 11), strict=True):
        part = plane[:, :, :3].astype(int)
        base = 128 if step == 10 else 0
        plane[:, :, :3] = np.clip(base + step * np.round((part - base) / step), 0, 255)
    return planes


def main():
    wood = [*staves(), *hoops()]
    objects.write(Path(sys.argv[-1]), [("wood", hewn.atlas(90), wood), ("other", water_chart(), [water()])])
    print(f"The water stands at z = {WATER:.3f}, {2 * (radius(WATER) - THICK):.3f} m across")


if __name__ == "__main__":
    main()
