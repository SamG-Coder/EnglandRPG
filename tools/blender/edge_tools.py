"""A sickle and a hatchet, for the living village.

    blender.exe tools/blender/edge_tools.py fixtures/life

The smith sells them and they can lie about. No find has been measured for
them. The shapes are a guess from what such tools have in common (C), and
they weigh a little less than assets/life/things/goods.json says. The edge
looks along +X. The origin is the middle of the closed hand, and the side of
-Y lies on the ground.
"""
from pathlib import Path
import sys

import numpy as np

import objects

TAU = 2 * np.pi
IRON, ASH = 7750, 690  # kg per cubic metre
# The blade of the sickle along its back, with one tooth and its first and last.
BLADE, TOOTH = 0.505, 0.0014
TOOTHED = (0.080, 0.482)
GIRTH = 0.056
# Where the head sits on the haft of the hatchet, and its length from the poll.
HEAD, LONG = 0.262, 0.146


def ease(a, b, x):
    t = np.clip((np.asarray(x, dtype=float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t, dtype=float)[..., None]
    return a + (np.asarray(b, dtype=float) - a) * t


def sweep(s):
    """The back of the blade in its own plane, and the way to its edge. It goes
    back behind the hand first, so that the point does not pull at the wrist."""
    t = np.linspace(0, BLADE, 4001)
    on = np.clip(t - 0.036, 0, None) / (BLADE - 0.036)
    turn = -1.15 * ease(0.010, 0.036, t) + 3.45 * (1.5 * on - 0.5 * on**2)
    step = BLADE / 4000
    x, z = (np.append(0, np.cumsum((f(turn[1:]) + f(turn[:-1])) / 2)) * step for f in (np.sin, np.cos))
    x, z, turn = (np.interp(s, t, a) for a in (x, z, turn))
    return np.stack([x, 0.058 + z], axis=1), np.stack([np.cos(turn), -np.sin(turn)], axis=1)


def sickle_blade():
    first, last = TOOTHED
    teeth = int(round((last - first) / TOOTH))
    # Each tooth rises slowly and ends towards the hand, because he pulls.
    phase = np.array([0.0, 0.35, 0.70, 0.93])
    row = (np.arange(teeth)[:, None] + phase).ravel() * TOOTH + first
    s = np.concatenate([np.arange(0, first - 0.0006, 0.0012), row, np.arange(last + 0.0004, BLADE, 0.0009), [BLADE]])
    bite = np.zeros(len(s))
    inside = np.isin(s, row)
    bite[inside] = np.tile(1 - phase, teeth)
    place, way = sweep(s)
    part = s / BLADE
    wide = np.interp(part, [0, 0.05, 0.15, 0.45, 0.75, 0.92, 0.985, 1],
                     [0.0125, 0.0160, 0.0225, 0.0270, 0.0225, 0.0125, 0.0040, 0.0012])  # fmt: skip
    # Whetting and use have taken more from the belly than from the rest.
    wide -= 0.0012 * np.exp(-(((part - 0.52) / 0.12) ** 2)) + 0.00045 * bite
    thick = np.interp(part, [0, 0.06, 0.5, 0.9, 1], [0.0068, 0.0062, 0.0057, 0.0033, 0.0008])
    side = np.array([0.012, 0.05, 0.22, 0.48, 0.74, 0.92])
    full = np.array([0.72, 1.00, 0.91, 0.68, 0.42, 0.16])
    across = np.concatenate([[0], side, [1], side[::-1]])
    out = np.concatenate([[0], full, [0], -full[::-1]])
    # Hammered by hand, so it is nowhere quite even.
    uneven = 1 + 0.035 * objects.noise(81, len(s), 1, (1, 60 if len(s) > 400 else 9))
    # The neck brings the blade down, so that all of it lies on the ground.
    low = -0.0118 * ease(0.012, 0.060, s) - 0.0010 * ease(0.30, 0.95, part)
    flat = place[:, None] + way[:, None] * (wide[:, None] * across)[:, :, None]
    y = low[:, None] + 0.5 * thick[:, None] * uneven * out
    ring = np.stack([flat[:, :, 0], y, flat[:, :, 1]], axis=2)
    uv = np.empty((len(s), len(across) + 1, 2))
    uv[:, :, 0] = np.concatenate([[0], side / 2, [0.5], 1 - side[::-1] / 2, [1]])
    uv[:, :, 1] = 0.96 * part[:, None]
    return objects.shell("Sickle", ring, uv)


def blade_chart():
    w, h = 256, 2048
    u = np.arange(w)[None] / w
    q = 1 - np.abs(2 * u - 1)
    s = np.arange(h)[:, None] / (0.96 * h) * BLADE
    pitch = (GIRTH / w, BLADE / (0.96 * h))
    fibre = objects.noise(82, h, w, (2.2, 70))
    cloud = objects.noise(83, h, w, (26, 60))
    spot = objects.noise(84, h, w, (3.0, 3.4))
    fine = objects.noise(85, h, w, (0.8, 0.8))
    # Black from the forge along the back, bright where the stone has been.
    ground = ease(0.60, 0.76, q + 0.035 * cloud + 0.012 * fibre) * ease(0.05, 0.09, s)
    worked = 0.55 * ease(0.20, 0.60, q + 0.05 * cloud) * ease(0.05, 0.09, s)
    colour = np.array([52, 50, 48]) * (1 + 0.06 * fibre + 0.08 * cloud + 0.05 * fine)[:, :, None]
    colour = mix(colour, np.array([112, 110, 106]) * (1 + 0.05 * fibre + 0.04 * fine)[:, :, None], worked)
    colour = mix(colour, np.array([172, 172, 168]) * (1 + 0.03 * fibre + 0.02 * cloud)[:, :, None], ground)
    rust = np.clip(0.42 * spot + 0.38 * cloud - 0.52 - 0.55 * ground + 0.9 * (1 - ease(0.0, 0.07, s)), 0, 1)
    colour = mix(colour, np.array([98, 60, 36]) * (1 + 0.14 * fine + 0.10 * spot)[:, :, None], 0.85 * rust)
    rough = 0.60 - 0.12 * worked - 0.24 * ground + 0.30 * rust + 0.03 * fine
    metal = np.clip(0.35 + 0.40 * worked + 0.65 * ground - rust, 0, 1)
    # The teeth are cut with a chisel from one side. Each cut runs up the face.
    saw = (s / TOOTH) % 1
    cut = np.where((s > TOOTHED[0]) & (s < TOOTHED[1]) & (u < 0.5), ease(0.70, 0.80, q), 0)
    dent = np.clip(objects.noise(86, h, w, (11, 13)), -1.5, 1.5)
    height = 0.000010 * fibre + 0.00007 * dent * (1 - ground) - 0.00009 * rust * np.clip(spot, 0, 1)
    height = height + 0.00010 * cut * np.abs(2 * saw - 1)
    colour *= (1 - 0.22 * cut * (np.abs(2 * saw - 1) < 0.3))[:, :, None]
    return objects.chart(colour, np.round(48 * rough) / 48, height, pitch, metal)


def turned(name, z, radius, oval=1.0, around=40):
    """Something round along the handle. Its map is that of the wood."""
    angle = np.arange(around) * TAU / around
    r = np.asarray(radius)[:, None]
    ring = np.stack([oval * r * np.cos(angle), r * np.sin(angle),
                     np.broadcast_to(np.asarray(z)[:, None], (len(z), around))], axis=2)  # fmt: skip
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = ((np.asarray(z) - z[0]) / (z[-1] - z[0]))[:, None]
    return objects.shell(name, ring, uv)


def sickle_handle():
    z = np.linspace(-0.064, 0.064, 90)
    radius = np.interp(z, [-0.064, -0.0625, -0.059, -0.051, -0.030, 0.0, 0.030, 0.048, 0.050, 0.064],
                       [0.0085, 0.0118, 0.0146, 0.0157, 0.0149, 0.0139, 0.0144, 0.0147, 0.0131, 0.0128])  # fmt: skip
    # The tool of the turner has left low rings, and hands have worn them.
    radius = radius + 0.00012 * np.sin(z / 0.0019) * (1 - 0.7 * np.exp(-((z / 0.035) ** 4)))
    return turned("Handle", z, radius, 1.06)


def ferrule():
    z = [0.0500, 0.0502, 0.0508, 0.0560, 0.0600, 0.0632, 0.0640, 0.0643]
    return turned("Ferrule", np.array(z), [0.0118, 0.0143, 0.0150, 0.0151, 0.0148, 0.0149, 0.0143, 0.0070], 1.06)


def burr():
    """The end of the tang, turned over at the foot of the handle."""
    z = np.array([-0.0668, -0.0666, -0.0655, -0.0640, -0.0630])
    return turned("Burr", z, [0.0020, 0.0034, 0.0038, 0.0036, 0.0030], 1.3, 14)


def wood_chart(length, h, seed):
    """Ash, dark where hands have held it."""
    w = 256
    z = np.arange(h)[:, None] / h * length
    pitch = (0.09 / w, length / h)
    fibre = objects.noise(seed, h, w, (0.9, 0.040 * h / length / 10))
    streak = objects.noise(seed + 1, h, w, (2.6, 0.12 * h / length / 10))
    cloud = objects.noise(seed + 2, h, w, (40, 40))
    pore = np.clip(objects.noise(seed + 3, h, w, (0.8, 7)) + 0.7 * streak - 1.4, 0, 1)
    colour = np.array([150, 119, 82]) * (1 + 0.08 * fibre + 0.10 * streak + 0.06 * cloud - 0.40 * pore)[:, :, None]
    palm = np.exp(-(((z - 0.064) / 0.066) ** 4)) * np.clip(0.85 + 0.12 * cloud, 0, 1)
    colour = mix(colour, np.array([98, 71, 46]) * (1 + 0.05 * fibre + 0.05 * streak)[:, :, None], 0.75 * palm)
    dirt = np.clip(0.30 * cloud - 0.10 + 0.5 * (1 - ease(0.0, 0.03, z)), 0, 1)
    colour = mix(colour, [88, 74, 56], 0.6 * dirt)
    rough = 0.74 + 0.04 * fibre + 0.08 * pore - 0.30 * palm
    height = 0.000020 * fibre + 0.000016 * streak - 0.00006 * pore
    return objects.chart(colour, np.round(40 * rough) / 40, height, pitch)


def hatchet_head():
    around = 56
    x = np.concatenate([[-0.0350, -0.0347, -0.0338], np.linspace(-0.0325, 0.1000, 110),
                        np.linspace(0.1008, 0.1100, 20)])  # fmt: skip
    top = np.interp(x, [-0.035, 0.0, 0.020, 0.050, 0.085, 0.110], [0.0170, 0.0182, 0.0186, 0.0232, 0.0340, 0.0440])
    foot = np.interp(x, [-0.035, 0.0, 0.020, 0.050, 0.085, 0.110], [0.0172, 0.0188, 0.0205, 0.0300, 0.0440, 0.0540])
    # Broad at the eye, thin behind it, and a wedge again before the edge.
    thick = np.interp(x, [-0.035, -0.020, -0.004, 0.010, 0.026, 0.046, 0.072, 0.094, 0.1055, 0.110],
                      [0.0250, 0.0290, 0.0332, 0.0322, 0.0212, 0.0132, 0.0092, 0.0058, 0.0024, 0.0003])  # fmt: skip
    kernel = np.hanning(11) / np.hanning(11).sum()
    for line in (top, foot, thick):
        soft = np.convolve(np.pad(line, 5, mode="edge"), kernel, mode="valid")
        line[7:-22] = soft[7:-22]
    inset = np.ones(len(x))
    inset[:4] = [0.72, 0.86, 0.95, 0.985]
    angle = (np.arange(around) + 0.5) * TAU / around
    c, s = np.cos(angle), np.sin(angle)
    square = (np.abs(c) ** 6 + np.abs(s) ** 6) ** (-1 / 6)
    y = 0.5 * thick[:, None] * square * c * inset[:, None]
    z = np.where(s > 0, top[:, None], foot[:, None]) * square * s * inset[:, None]
    # Both corners of the edge stand back, and one has met a stone.
    back = 0.0105 * np.abs(z / 0.05) ** 2.2 * ease(0.035, 0.110, x)[:, None]
    nick = 0.0016 * np.exp(-(((z + 0.031) / 0.0022) ** 2)) * ease(0.100, 0.110, x)[:, None]
    dent = 0.00022 * objects.noise(91, len(x), around, (3, 7)) * ease(0.002, 0.010, thick)[:, None]
    # The poll has driven pegs and is a little spread.
    spread = 1 + 0.05 * (1 - ease(-0.0330, -0.0240, x))[:, None]
    ring = np.stack([x[:, None] - back - nick, y * spread + np.sign(c) * dent, HEAD + z * spread], axis=2)
    far = np.linalg.norm(np.diff(np.concatenate([ring, ring[:, :1]], axis=1), axis=1), axis=2)
    uv = np.empty((len(x), around + 1, 2))
    uv[:, 0, 0] = 0
    uv[:, 1:, 0] = np.cumsum(far, axis=1) / far.sum(axis=1, keepdims=True)
    uv[:, :, 1] = ((x + 0.0355) / LONG)[:, None]
    return objects.shell("Hatchet", ring, uv)


def head_chart():
    w = h = 512
    x = np.arange(h)[:, None] / h * LONG - 0.0355
    pitch = (0.16 / w, LONG / h)
    fibre = objects.noise(92, h, w, (3, 13))
    cloud = objects.noise(93, h, w, (60, 30))
    spot = objects.noise(94, h, w, (4.5, 2.4))
    fine = objects.noise(95, h, w, (0.8, 0.6))
    scratch = objects.noise(96, h, w, (40, 0.7))
    ground = ease(0.088, 0.097, x + 0.0022 * cloud + 0.0006 * fibre)
    colour = np.array([57, 54, 51]) * (1 + 0.07 * fibre + 0.10 * cloud + 0.05 * fine)[:, :, None]
    bruised = np.clip(1 - ease(-0.0345, -0.0300, x) + 0.15 * cloud * (x < -0.028), 0, 1)
    colour = mix(colour, np.array([118, 115, 110]) * (1 + 0.05 * fine)[:, :, None], 0.7 * bruised)
    colour = mix(colour, np.array([165, 165, 161]) * (1 + 0.03 * scratch)[:, :, None], ground)
    rust = np.clip(0.40 * spot + 0.45 * cloud - 0.42 - 0.75 * ground, 0, 1)
    colour = mix(colour, np.array([101, 62, 37]) * (1 + 0.13 * fine + 0.10 * spot)[:, :, None], 0.85 * rust)
    rough = 0.61 - 0.22 * ground - 0.12 * bruised + 0.28 * rust + 0.03 * fine
    metal = np.clip(0.35 + 0.65 * ground + 0.4 * bruised - rust, 0, 1)
    height = 0.00009 * np.clip(spot, -1.5, 1.5) * (1 - ground) + 0.000004 * scratch * ground - 0.00008 * rust
    return objects.chart(colour, np.round(48 * rough) / 48, height, pitch, metal)


def haft():
    """An oval stick that swells at the end, so that it does not leave the hand."""
    foot, end = -0.094, HEAD + 0.0262
    z = np.concatenate([[foot, foot + 0.0008, foot + 0.0026], np.linspace(foot + 0.006, end - 0.001, 120), [end]])
    at = [foot, foot + 0.022, 0.0, 0.10, HEAD - 0.03, end]
    long_ = np.interp(z, at, [0.0172, 0.0186, 0.0160, 0.0158, 0.0168, 0.0160])
    short = np.interp(z, at, [0.0112, 0.0122, 0.0112, 0.0108, 0.0106, 0.0098])
    inset = np.ones(len(z))
    inset[:3], inset[-1] = [0.72, 0.90, 0.98], 0.94
    around = 40
    angle = np.arange(around) * TAU / around
    cut = 1 + 0.010 * objects.noise(97, len(z), around, (3.5, 22))
    x = (long_ * inset)[:, None] * np.cos(angle) * cut + (0.0035 * np.sin((z - 0.02) / 0.10))[:, None]
    y = (short * inset)[:, None] * np.sin(angle) * cut
    ring = np.stack([x, y, np.broadcast_to(z[:, None], x.shape)], axis=2)
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = ((z - foot) / (end - foot))[:, None]
    return objects.shell("Haft", ring, uv)


def wedge():
    """An iron wedge in the end of the haft keeps the head on it."""
    z = np.array([HEAD + 0.0200, HEAD + 0.0270, HEAD + 0.0276])
    corner = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    ring = np.stack([np.column_stack([0.0020 + 0.0098 * k * corner[:, 0], 0.0013 * k * corner[:, 1],
                                      np.full(4, at)]) for at, k in zip(z, (1, 1, 0.9), strict=True)])  # fmt: skip
    uv = np.empty((3, 5, 2))
    uv[:, :, 0], uv[:, :, 1] = np.linspace(0.1, 0.2, 5), np.linspace(0.3, 0.36, 3)[:, None]
    return objects.shell("Wedge", ring, uv)


def weigh(name, iron, wood, inside):
    """inside is the wood within the iron, in cubic metres, less the iron
    within the wood."""
    iron = sum(objects.volume(*it) for it in iron) - inside
    wood = sum(objects.volume(*it) for it in wood)
    print(f"{name}: {iron * IRON + wood * ASH:.3f} kg, {iron * IRON:.3f} of it iron")


def packed(vertices, triangles):
    """No more digits than anybody could see, so that the file stays small:
    0.008 mm, and a two thousandth of the way that a face looks."""
    digits = np.array([17] * 3 + [10] + [11] * 3 + [10] * 5 + [14] * 2 + [10] * 2)
    return np.round(vertices * 2.0**digits) / 2.0**digits, triangles


def dyed(planes):
    """A chart with every fourth shade, which nobody sees in what is so uneven."""
    planes[0][:, :, :3] = np.minimum(np.round(planes[0][:, :, :3] / 4) * 4, 252)
    return planes


if __name__ == "__main__":
    folder = Path(sys.argv[-1])

    def save(name, blade, iron, stick, wood):
        surfaces = [("metal", blade, iron), ("wood", stick, wood)]
        surfaces = [(layer, dyed(chart), [packed(*it) for it in shells]) for layer, chart, shells in surfaces]
        objects.write(folder / name, surfaces)

    # The ferrule is a ring of 1.5 mm, and the tang goes through the handle.
    iron, wood = [sickle_blade(), ferrule(), burr()], [sickle_handle()]
    weigh("Sickle", iron, wood, np.pi * 0.0134**2 * 1.06 * 0.0143 - 0.110 * 0.004**2)
    save("sickle.bin", blade_chart(), iron, wood_chart(0.128, 512, 101), wood)
    # The haft goes through the head.
    iron, wood = [hatchet_head(), wedge()], [haft()]
    weigh("Hatchet", iron, wood, np.pi * 0.0166 * 0.0104 * 0.0375)
    save("hatchet.bin", head_chart(), iron, wood_chart(0.382, 1024, 111), wood)
