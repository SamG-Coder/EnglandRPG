"""A basket of split hazel with charcoal, for the forge.

    blender.exe tools/blender/coal_basket.py fixtures/life/coal-basket.bin

The origin lies in the middle of the outside of its bottom and the two handles
stand on +X and -X. Surface 0 is the basket and surface 1 what lies in it.

E: charcoal of alder, ash, birch, hazel and willow has been found at Wharram (S.
Wrathmell, A History of Wharram Percy, 2012, p. 334). C: the basket. Its shape
follows no find.
"""
from pathlib import Path
import sys

import numpy as np

import objects
import smithy
from hewn import TAU, ease, mix
from smithy import rough_lumps, unit

LONG, BROAD, HIGH = 0.46, 0.36, 0.27  # along X, along Y and up to the grip of the handles
RIM = 0.228  # the height of the basket itself
GRIPS = 0.245  # x of the middle of each handle
RIBS, ROWS = 26, 10
STRIP = (512, 256, 0.30, 0.030)  # texels along and across, and metres along and across


def outline(z):
    """Half of the length and of the breadth at a height. It bellies out."""
    t = np.clip(np.asarray(z, dtype=float) / RIM, 0, 1.2)
    grow = 0.66 + 0.34 * np.sin(0.5 * np.pi * np.clip(t, 0, 1)) ** 0.75
    return (0.5 * LONG - 0.010) * grow, (0.5 * BROAD - 0.010) * (grow - 0.02 * t)


def on_wall(q, z, off=0.0):
    """A place on the wall: the angle, the height and how far outside of it."""
    a, b = outline(z)
    x = np.sign(np.cos(q)) * np.abs(np.cos(q)) ** 0.88
    y = np.sign(np.sin(q)) * np.abs(np.sin(q)) ** 0.88
    out = unit(np.stack([x * b, y * a, 0 * x], axis=-1))
    return np.stack([a * x, b * y, np.broadcast_to(z, x.shape)], axis=-1) + np.asarray(off)[..., None] * out


def chart():
    """Split hazel: the inside of a rod, with its fibres along the rows."""
    w, h, long, broad = STRIP
    fibre, wide = objects.noise(811, h, w, (40, 0.8)), objects.noise(812, h, w, (70, 5))
    cloud, fine = objects.noise(813, h, w, (50, 30)), objects.noise(814, h, w, (3, 0.7))
    pore = np.clip(objects.noise(815, h, w, (9, 0.7)) - 1.4, 0, 1)
    tone = 1 + 0.12 * fibre + 0.10 * wide + 0.10 * cloud + 0.05 * fine - 0.35 * pore
    colour = np.array([152, 135, 108]) * np.clip(tone, 0.3, 1.45)[:, :, None]
    height = 0.00004 * fibre + 0.00005 * wide - 0.00010 * pore
    return smithy.plainer(objects.chart(colour, 0.74 + 0.05 * cloud, height, (long / w, broad / h)), (8, 12, 24), 28)


def shade(p, tone, seed):
    """Grey from use outside, black from the coal inside and near the rim."""
    n = rough_lumps(p, 0.05, seed)
    a, b = outline(p[..., 2])
    inside = (np.abs(p[..., 0]) / a) ** 2.27 + (np.abs(p[..., 1]) / b) ** 2.27 < 0.985
    out = np.asarray(tone) * (1 + 0.14 * n)[..., None]
    out = mix(out, [0.10, 0.098, 0.095], 0.85 * inside)
    out = mix(out, [0.17, 0.16, 0.15], 0.60 * ease(-0.2, 0.7, n) + 0.30 * ease(0.15, 0.24, p[..., 2]))
    return np.clip(mix(out, [0.32, 0.26, 0.20], 0.7 * ease(0.05, 0.0, p[..., 2] + 0.02 * n)), 0.02, 1.95)


def ribbon(name, path, side, wide, thick, shift, tone, seed, around=6):
    """A strip along a path that is not closed. shift says which wood it gets."""

    def place(u, v):
        return np.stack([u / STRIP[2] + 0.37 * shift, v / STRIP[3] + 0.23 * shift], axis=-1)

    vertices, triangles = smithy.bar(name, path, side, wide, thick, place, around, 0.55)
    vertices[:, 8:11] = shade(vertices[:, :3], tone, seed)
    return smithy.thrifty(vertices, triangles)


def weave():
    rng = np.random.default_rng(88)
    out = []
    for k in range(ROWS):
        z = 0.010 + (RIM - 0.026) * (k + 0.5) / ROWS
        q = np.linspace(0, TAU * 1.02, 4 * RIBS + 3) + rng.uniform(0, TAU / RIBS)
        # Before one rib and behind the next.
        wave = np.cos(0.5 * RIBS * q + np.pi * k)
        high = z + 0.0018 * np.sin(2 * q + k) + 0.0010 * rng.normal(size=len(q))
        wide = (RIM - 0.020) / ROWS * 0.94 * rng.uniform(0.90, 1.04)
        tone = np.array([0.66, 0.60, 0.51]) * rng.uniform(0.62, 1.0)
        path = on_wall(q, high, 0.0036 * wave)
        out.append(ribbon("Strip", path, [0, 0, 1], wide, 0.0021, k + rng.random(), tone, k, 4))
    # The ribs run across below the bottom and up both sides.
    z = np.concatenate([[0.004], np.linspace(0.012, RIM + 0.004, 15)])
    for k in range(RIBS):
        q = TAU * k / RIBS
        wall = on_wall(np.full(len(z), q) + 0.02 * rng.normal() * z / RIM, z, np.full(len(z), 0.0004))
        foot = np.array([[*(wall[0, :2] * t), 0.0016 + 0.0010 * (k % 3)] for t in (0.05, 0.4, 0.8, 0.95)])
        side = unit(np.array([-np.sin(q), np.cos(q), 0]))
        tone = np.array([0.66, 0.59, 0.50]) * rng.uniform(0.60, 0.95)
        path = np.concatenate([foot, wall])
        out.append(ribbon("Rib", path, side, 0.0145, 0.0020, 20 + k + rng.random(), tone, 11, 4))
    return out


def rim():
    """Two rods with the ends of the ribs between them, bound all round."""
    rng = np.random.default_rng(89)
    out = []
    q = np.linspace(0, TAU * 1.03, 74)
    for off, high in ((0.0068, 0.0), (-0.0068, 0.001)):
        path = on_wall(q + off * 30, RIM + high + 0.0012 * np.sin(3 * q), np.full(len(q), off))
        out.append(ribbon("Rim", path, [0, 0, 1], 0.0150, 0.0088, off * 90, np.array([0.62, 0.50, 0.36]), 12, 7))
    s = np.linspace(0, 30, 30 * 7)
    q = s / 30 * TAU
    path = on_wall(q, RIM + 0.0118 * np.sin(s * TAU), 0.0150 * np.cos(s * TAU))
    away = unit(on_wall(q + 0.05, RIM + 0 * q) - on_wall(q - 0.05, RIM + 0 * q))
    wide = 0.0062 * (1 + 0.1 * rng.normal(size=len(q)))
    out.append(ribbon("Binding", path, away, wide, 0.0015, 3.3, np.array([0.56, 0.48, 0.38]), 13, 4))
    return out


def handles():
    """A rod on each side, bent over and pushed down beside two ribs, with a
    winding of bast where the hand goes."""
    out = []
    for way in (-1, 1):
        t = np.linspace(-1, 1, 29)
        y = 0.062 * np.sin(0.5 * np.pi * np.clip(1.22 * t, -1, 1))
        z = HIGH - 0.098 * np.clip(1.22 * np.abs(t) - 0.20, 0, None) ** 1.5
        a, _ = outline(np.minimum(z, RIM))
        x = np.minimum(a * (1 - 0.5 * np.abs(y / (0.5 * BROAD)) ** 2.2) + 0.010, GRIPS)
        x = x + (GRIPS - x) * ease(RIM - 0.01, RIM + 0.03, z)
        path = np.column_stack([way * x, y, z])
        out.append(ribbon("Handle", path, [1.0, 0, 0], 0.0135, 0.0120, 5.1 * way, np.array([0.46, 0.37, 0.28]), 14, 8))
        s = np.linspace(-0.040, 0.040, 72)
        loop = s / 0.080 * TAU * 9
        wind = np.column_stack([way * GRIPS + 0.0076 * np.cos(loop), s, np.interp(s, y, z) + 0.0070 * np.sin(loop)])
        out.append(ribbon("Winding", wind, [0, 1.0, 0], 0.0080, 0.0014, 7.7 * way, np.array([0.70, 0.55, 0.38]), 15, 4))
    return out


def coal():
    """Heaped in the middle. Small stuff has run down between the pieces."""
    rng = np.random.default_rng(90)
    a, b = outline(RIM - 0.045)

    def top(x, y):
        far = np.sqrt((x / a) ** 2 + (y / b) ** 2)
        return RIM - 0.045 + 0.034 * (1 - far**2) + 0.012 * np.sin(9 * x + 2) * np.cos(11 * y)

    q = np.linspace(0, TAU, 49)
    t = np.linspace(0.01, 1, 11)[:, None]
    x, y = t * a * 0.985 * np.cos(q), t * b * 0.985 * np.sin(q)
    p = np.stack([x, y, top(x, y) - 0.014], axis=-1)
    p[..., 2] += 0.005 * rough_lumps(p, 0.03, 16)
    out = [smithy.thrifty(*smithy.sheet(p, smithy.dust_at(x, y), 1.0, 0.75))]

    def spread(r, n):
        turn, far = r.uniform(0, TAU, n), np.sqrt(r.random(n))
        return np.column_stack([0.182 * far * np.cos(turn), 0.132 * far * np.sin(turn)])

    for layer, many, near, build in ((0, 48, 0.029, smithy.BIT), (1, 26, 0.038, smithy.LUMP)):
        at = smithy.scattered(rng, many, near, spread, lambda x, y: np.ones_like(x))
        long = rng.uniform(0.026, 0.056, len(at))
        size = np.column_stack([long * rng.uniform(0.45, 0.80, len(at)), long * rng.uniform(0.40, 0.70, len(at)), long])
        place = np.column_stack([at, top(*at.T) + 0.002 + 0.013 * layer])
        shades = rng.uniform(0.75, 1.2, (len(at), 1)) * np.ones(3)
        out.append(smithy.thrifty(*smithy.coals(rng, place, size, shades, build), 1))
    return out


def main():
    basket = [*weave(), *rim(), *handles()]
    objects.write(Path(sys.argv[-1]), [("wood", chart(), basket), ("other", smithy.coal_chart(), coal())])


if __name__ == "__main__":
    main()
