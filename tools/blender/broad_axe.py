"""A broad axe for two hands, for the living village.

    blender.exe tools/blender/broad_axe.py fixtures/life/axe.bin

The carpenter hews beams with it. The origin is the middle of the free end of
the haft, +Z runs along the haft to the head and the edge looks along +X.

E: "a burdhax" stands in a will at York in 1400 and "ij brode axis" at Harome
in 1471 (Yorkshire Historical Dictionary). A carpenter in a book of 1396 at
Basel (University Library, A II 1, fol. 25v) hews with a broad axe: its haft
goes into a socket, the far side of the blade is straight and square to the
haft, the near side sweeps back towards the hand, and the edge is bright.
R: this head has that outline. C: all measures, the ground faces on both
sides of the edge and the wedge.
"""
from pathlib import Path
import sys

import numpy as np

import hewn
import objects
from edge_tools import ease, mix
from holding_build_maps import Field
from holding_wood import hardwood

TAU = 2 * np.pi
IRON, ASH = 7750, 690  # kilograms in a cubic metre
LENGTH = 0.920  # of the haft
POLL, EDGE = -0.0285, 0.1680  # where the head begins and ends along X
GROUND = 0.1470  # from here on the stone has made it bright


def head():
    """The socket round the haft and the blade before it, in slices along X."""
    around = 72
    x = np.concatenate([[POLL, POLL + 0.0004, POLL + 0.0016, POLL + 0.0036], np.linspace(POLL + 0.0065, 0.050, 40),
                        np.linspace(0.0535, GROUND - 0.0012, 32), np.linspace(GROUND, EDGE - 0.0012, 14),
                        [EDGE - 0.0005, EDGE]])  # fmt: skip
    top = np.interp(x, [POLL, 0.0, 0.03, 0.09, 0.14, EDGE], [0.9035, 0.9050, 0.9050, 0.9065, 0.9095, 0.9120])
    foot = np.interp(x, [POLL, 0.0, 0.022, 0.034, 0.050, 0.075, 0.100, 0.125, 0.147, EDGE],
                     [0.8020, 0.8000, 0.8005, 0.8010, 0.7965, 0.7820, 0.7590, 0.7270, 0.6950, 0.6720])  # fmt: skip
    thick = np.interp(x, [POLL, -0.024, -0.016, -0.006, 0.004, 0.013, 0.021, 0.029, 0.038, 0.050, 0.075, 0.110,
                          GROUND, EDGE],
                      [0.0250, 0.0330, 0.0400, 0.0428, 0.0426, 0.0392, 0.0318, 0.0226, 0.0152, 0.0110, 0.0086, 0.0070,
                       0.0056, 0.0004])  # fmt: skip
    kernel = np.hanning(9) / np.hanning(9).sum()
    for line in (top, foot, thick):
        soft = np.convolve(np.pad(line, 4, mode="edge"), kernel, mode="valid")
        line[6:74] = soft[6:74]
    middle, tall = 0.5 * (top + foot), 0.5 * (top - foot)
    inset = np.ones(len(x))
    inset[:4] = [0.80, 0.90, 0.965, 0.992]
    angle = (np.arange(around) + 0.5) * TAU / around + TAU / 4
    c, s = np.cos(angle), np.sin(angle)
    square = (np.abs(c) ** 7 + np.abs(s) ** 7) ** (-1 / 7)
    # Hammered by hand, and flat only where it was ground.
    dent = 0.00034 * objects.noise(131, len(x), around, (3, 4)) * ease(GROUND, GROUND - 0.03, x)[:, None]
    y = 0.5 * thick[:, None] * square * c * inset[:, None] + np.sign(c) * dent * ease(0.004, 0.012, thick)[:, None]
    z = middle[:, None] + tall[:, None] * square * s * inset[:, None]
    t = (z - 0.792) / 0.12
    # The edge is a little round, and one corner has met a nail.
    back = 0.0060 * np.abs(t) ** 2.4 * ease(0.06, EDGE, x)[:, None]
    back = back + 0.0011 * np.exp(-(((z - 0.742) / 0.0021) ** 2)) * ease(EDGE - 0.006, EDGE, x)[:, None]
    ring = np.stack([x[:, None] - back, y, z], axis=2)
    far = np.linalg.norm(np.diff(np.concatenate([ring, ring[:, :1]], axis=1), axis=1), axis=2)
    uv = np.empty((len(x), around + 1, 2))
    uv[:, 0, 0] = 0
    uv[:, 1:, 0] = np.cumsum(far, axis=1) / far.sum(axis=1, keepdims=True)
    uv[:, :, 1] = ((x - POLL) / (EDGE - POLL))[:, None] * 0.98 + 0.01
    return objects.shell("Head", ring, uv)


def head_chart(w=512, h=512):
    x = ((np.arange(h)[:, None] + 0.5) / h - 0.01) / 0.98 * (EDGE - POLL) + POLL
    pitch = (0.44 / w, (EDGE - POLL) / h)
    fibre = objects.noise(141, h, w, (3, 14))
    cloud = objects.noise(142, h, w, (50, 34))
    spot = objects.noise(143, h, w, (4.0, 3.0))
    fine = objects.noise(144, h, w, (0.8, 0.7))
    scratch = objects.noise(145, h, w, (0.7, 26))
    ground = ease(GROUND - 0.0012, GROUND + 0.0010, x + 0.0009 * cloud + 0.0003 * fibre)
    # Chips have rubbed the lower part of the blade.
    worked = 0.55 * ease(0.055, 0.130, x + 0.012 * cloud) * (1 - ground)
    colour = np.array([60, 56, 52]) * (1 + 0.06 * fibre + 0.10 * cloud + 0.05 * fine)[:, :, None]
    colour = mix(colour, np.array([104, 101, 97]) * (1 + 0.05 * fibre + 0.04 * fine)[:, :, None], worked)
    colour = mix(colour, np.array([176, 176, 172]) * (1 + 0.035 * scratch + 0.02 * cloud)[:, :, None], ground)
    rust = np.clip(0.40 * spot + 0.45 * cloud - 0.45 - 0.9 * ground - 0.25 * worked, 0, 1)
    colour = mix(colour, np.array([100, 63, 39]) * (1 + 0.13 * fine + 0.10 * spot)[:, :, None], 0.85 * rust)
    rough = 0.62 - 0.12 * worked - 0.30 * ground + 0.27 * rust + 0.03 * fine + 0.03 * scratch * ground
    metal = np.clip(0.35 + 0.35 * worked + 0.65 * ground - rust, 0, 1)
    height = 0.00010 * np.clip(spot, -1.5, 1.5) * (1 - ground) + 0.000005 * scratch * ground - 0.00008 * rust
    return hewn.coarse(objects.chart(colour, np.clip(rough, 0, 1), height, pitch, metal))


def haft():
    """An oval stick of ash that swells at the free end."""
    z = np.linspace(0.011, LENGTH - 0.004, 130)
    z = np.concatenate([[0, 0.0008, 0.0026, 0.0060], z, [LENGTH - 0.0012, LENGTH]])
    at = [0, 0.012, 0.034, 0.075, 0.140, 0.50, 0.76, 0.80, LENGTH]
    long_ = np.interp(z, at, [0.0214, 0.0226, 0.0218, 0.0198, 0.0188, 0.0190, 0.0192, 0.0190, 0.0186])
    short = np.interp(z, at, [0.0156, 0.0166, 0.0162, 0.0148, 0.0140, 0.0140, 0.0142, 0.0140, 0.0136])
    inset = np.ones(len(z))
    inset[:4], inset[-2:] = [0.80, 0.92, 0.975, 0.995], [0.985, 0.95]
    around = 40
    angle = np.arange(around) * TAU / around
    cut = 1 + 0.011 * objects.noise(151, len(z), around, (3.5, 16))
    bow = 0.0016 * np.sin(np.pi * z / 0.80) * (z < 0.80)
    x = (long_ * inset)[:, None] * np.cos(angle) * cut + bow[:, None]
    y = (short * inset)[:, None] * np.sin(angle) * cut
    ring = np.stack([x, y, np.broadcast_to(z[:, None], x.shape)], axis=2)
    uv = np.empty((len(z), around + 1, 2))
    uv[:, :, 0] = np.linspace(0, 1, around + 1)
    uv[:, :, 1] = (0.004 + 0.992 * z / LENGTH)[:, None]
    return objects.shell("Haft", ring, uv)


def haft_chart(w=256, h=1024):
    """Ash, grey from the weather and dark where the hands go."""
    f = Field("carved", {"carved": (928, h, 0.380, LENGTH, 2731, 1)})
    height, tint, hue, _ = (field[:, 250 : 250 + w].astype(float) for field in hardwood(f, carved=True))
    z = (np.arange(h)[:, None] + 0.5) / h * LENGTH
    cloud = objects.noise(161, h, w, (50, 60))
    # Fine fibres and the short dark pores of ash, for a look from close by.
    fibre = objects.noise(162, h, w, (0.7, 9))
    pore = np.clip(objects.noise(163, h, w, (0.7, 4)) - 1.3, 0, 1)
    tint = tint + 0.12 * fibre - 0.40 * pore
    height = height + 0.00002 * fibre - 0.00006 * pore
    colour = np.array([143, 118, 86]) * np.clip(0.45 + 0.55 * tint, 0.3, 1.4)[:, :, None]
    colour *= 1 + hue[:, :, None] * np.array([0.10, 0.0, -0.16])
    lower = np.exp(-(((z - 0.105) / 0.085) ** 4))
    upper = np.exp(-(((z - 0.560) / 0.150) ** 4))
    palm = np.clip((lower + 0.75 * upper) * (0.86 + 0.12 * cloud), 0, 1)
    colour = mix(colour, np.array([93, 70, 47]) * np.clip(0.75 + 0.25 * tint, 0.4, 1.2)[:, :, None], 0.72 * palm)
    dirt = np.clip(0.28 * cloud - 0.05 + 0.6 * ease(0.03, 0.0, z) + 0.5 * ease(0.76, 0.80, z), 0, 1)
    colour = mix(colour, [74, 63, 50], 0.6 * dirt)
    rough = 0.76 - 0.32 * palm + 0.05 * dirt
    return hewn.coarse(objects.chart(colour, rough, 0.55 * height, (0.106 / w, LENGTH / h)))


def wedge():
    """An iron wedge spreads the haft in its socket."""
    z = np.array([LENGTH - 0.03, LENGTH + 0.0012, LENGTH + 0.0022])
    corner = np.array([[-1, -1], [1, -1], [1, 1], [-1, 1]])
    ring = np.stack([np.column_stack([0.0005 + 0.0125 * k * corner[:, 0], 0.0016 * k * corner[:, 1], np.full(4, at)])
                     for at, k in zip(z, (1, 1, 0.92), strict=True)])  # fmt: skip
    uv = np.empty((3, 5, 2))
    uv[:, :, 0], uv[:, :, 1] = np.linspace(0.1, 0.2, 5), np.linspace(0.3, 0.4, 3)[:, None]
    return objects.shell("Wedge", ring, uv, 1.0, np.array([1.4, 1.35, 1.3]))


def heart(vertices, triangles):
    """Volume and centre of what a closed shell holds."""
    a, b, c = (vertices[triangles[:, i], :3].astype(float) for i in range(3))
    parts = (a * np.cross(b, c)).sum(axis=1) / 6
    return parts.sum(), (parts[:, None] * (a + b + c) / 4).sum(axis=0) / parts.sum()


def weigh(iron, wood):
    """The haft fills the socket, so that much of the head is wood."""
    high = np.array([0.8005, 0.9045])
    bore = np.pi * 0.0190 * 0.0140 * (high[1] - high[0])
    middle = np.array([0.0, 0.0, high.mean()])
    (full, at), (stick, there) = heart(*iron), heart(*wood)
    steel = (full - bore) * IRON
    centre = (full * at - bore * middle) / (full - bore)
    ash = stick * ASH
    whole = (steel * centre + ash * there) / (steel + ash)
    print(f"Head {steel:.3f} kg, haft {ash:.3f} kg, together {steel + ash:.3f} kg")
    print(f"Centre of mass at x = {whole[0]:.4f}, y = {whole[1]:.4f}, z = {whole[2]:.4f}")


def main():
    iron, wood = head(), haft()
    weigh(iron, wood)
    edge = iron[0][np.abs(iron[0][:, 0] - iron[0][:, 0].max()) < 0.012]
    long_, far = 1000 * np.ptp(edge[:, 2]), 1000 * edge[:, 0].max()
    print(f"The edge is {long_:.0f} mm long and lies up to {far:.0f} mm from the axis")
    objects.write(Path(sys.argv[-1]), [("metal", head_chart(), [hewn.packed(*iron), hewn.packed(*wedge())]),
                                       ("wood", haft_chart(), [hewn.packed(*wood)])])  # fmt: skip


if __name__ == "__main__":
    main()
