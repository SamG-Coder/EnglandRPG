"""The forfeited sword of the village: long, broad and heavy towards the point.

    blender.exe tools/blender/forfeited_sword.py fixtures/arms/forfeit.bin

R: Oakeshott's type XIIIb, the one-handed cutting sword with almost parallel
edges and a rounded point. One of them was laid down in the arsenal at
Alexandria in 1367, so the form was still about in the 1360s. Blades of 28 to
34.5 inches survive, a straight cross and a plain disc with its edges turned
off are usual (myarmoury.com, spotlight on type XIII). Nobody has published
where one of them balances or how thick it is. The widths and thicknesses here
are ours, chosen so that it has the mass and the balance of
assets/story/work.json, which lie among those of surviving swords.

C: two years in a damp chest. The steel is dull with freckles of rust, most of
them near the cross. Under the leather the tang is half gone.

Millimetres about the middle of a closed hand, +Z to the point.
"""
from pathlib import Path
import sys

import numpy as np

import arming_sword
import objects

THROAT, LENGTH, RADIUS = 51.0, 765.7, 23.4
POMMEL = -50.3 - RADIUS
TAU = np.pi * 2
# The chart holds the whole sword once: half a millimetre for each texel, from
# the end of the pommel to the point and then one arm of the cross.
W, H = 128, 2048
FOOT, ARM = POMMEL - RADIUS, 96.0


def shell(name, rings, uv, rough=1.0):
    return objects.shell(name, np.asarray(rings) * 0.001, uv, rough)


def closed(points):
    """The map runs along the shape and ends where it began."""
    return np.concatenate([points, points[:, :1]], axis=1)


def place(across, along):
    return np.stack(np.broadcast_arrays(across / (W / 2), (along - FOOT) / (H / 2)), axis=-1)


def blade():
    half = np.array([0, 0.09, 0.18, 0.26, 0.32, 0.352, 0.375, 0.41, 0.48, 0.58, 0.69, 0.8, 0.89,
                     0.95, 0.982, 0.995])  # fmt: skip
    x = np.concatenate([[-1], -half[::-1], half[1:], [1]])
    x = np.concatenate([x, x[-2:0:-1]])
    side = np.where(np.arange(len(x)) < len(half) * 2, 1, -1)
    nose = LENGTH - 58
    rows = [-5, 0, *np.arange(4, nose, 5), *(nose + 58 * np.sin(np.linspace(0, TAU / 4, 16)))]
    rings, rough = [], []
    for z in rows:
        wide = np.interp(z, [0, 60, 330, 610, nose], [26.4, 25.6, 22.4, 18.4, 16.6])
        wide *= np.sqrt(max(1 - max((z - nose) / 58, 0) ** 2, 0)) * 0.985 + 0.015
        thick = np.interp(z, [0, 60, 330, 610, nose, LENGTH], [3.08, 2.83, 2.05, 1.4, 1.1, 0.2])
        # Rounded faces with a wide shallow hollow that runs out past the middle.
        end = 1 - np.clip((z - 330) / 130, 0, 1) ** 1.5
        hollow = 1.12 * end * thick / 3.08 * np.clip(1 - (x / 0.36) ** 2, 0, 1) ** 0.75
        y = side * np.maximum(thick * (1 - np.abs(x) ** 2.15) - hollow, 0)
        rings.append(np.column_stack([x * wide, y, np.full_like(x, z + THROAT)]))
        rough.append(1 - 0.16 * np.abs(x) ** 6)
    rings = np.array(rings)
    return shell("Blade", rings, closed(place(rings[:, :, 0] + W / 4, rings[:, :, 2])), rough)


def cross():
    """A straight bar with broken edges, a little wider again at its ends."""
    corner = np.array([[1, -0.62], [1, 0.62], [0.62, 1], [-0.62, 1], [-1, 0.62], [-1, -0.62],
                       [-0.62, -1], [0.62, -1]])  # fmt: skip
    run = np.append(0, np.cumsum(np.linalg.norm(np.diff(corner, axis=0, append=corner[:1]), axis=1)))
    ends = [ARM, ARM - 0.4, ARM - 1.4]
    out = np.concatenate([ends, np.arange(92, 0, -4)])
    rings, uv = [], []
    for x in np.concatenate([-out, [0], out[::-1]]):
        far = abs(x)
        size = np.interp(far, [0, 14, 30, 74, 94.6, 95.6, 96], [6.0, 5.8, 4.4, 3.72, 4.4, 4.2, 3.6])
        rings.append(np.column_stack([np.full(8, x), corner * size + [0, THROAT - 5]]))
        uv.append(place(run * 4.6, np.full(9, FOOT + 916 + far)))
    return shell("Cross", rings, uv)


def pommel():
    """A thick disc with both edges turned off and the riveted end of the tang."""
    half = [(0, RADIUS), (4, RADIUS), (4.45, RADIUS - 0.25), (4.8, RADIUS - 0.75),
            (8.7, 16.9), (9.05, 16.2), (9.2, 15.3), (9.25, 8), (9.25, 0.3)]  # fmt: skip
    q = np.arange(72) * TAU / 72
    rings = [np.column_stack([r * np.cos(q), np.full(72, y), r * np.sin(q) + POMMEL])
             for y, r in [(-y, r) for y, r in half[:0:-1]] + half]  # fmt: skip
    rings = np.array(rings)
    return shell("Pommel", rings, closed(place(rings[:, :, 0] + W / 4, rings[:, :, 2])))


def rivet():
    q = np.arange(16) * TAU / 16
    rings = [np.column_stack([r * 1.25 * np.cos(q), r * np.sin(q), np.full(16, FOOT + z)])
             for z, r in [(-1.1, 1.5), (-0.8, 2.7), (-0.1, 3.4), (1.5, 3.4)]]  # fmt: skip
    rings = np.array(rings)
    return shell("Rivet", rings, closed(place(rings[:, :, 0] + W / 4, rings[:, :, 2] + 2)))


def tang():
    """What two damp years have left of it. The grip hides it."""
    corner = np.array([[1, -0.6], [1, 0.6], [0.8, 1], [-0.8, 1], [-1, 0.6], [-1, -0.6], [-0.8, -1],
                       [0.8, -1]])  # fmt: skip
    rng = np.random.default_rng(1366)
    rings = []
    for z in np.linspace(-52, 45, 40):
        wide = np.interp(z, [-52, 45], [4.6, 8.2])
        left = np.interp(z, [-52, -40, -20, 25, 38, 45], [1, 0.85, 0.5, 0.5, 0.8, 1])
        pits = 1 - 0.12 * rng.random((8, 1)) * (left < 1)
        rings.append(np.column_stack([corner * [wide, 2.3 * left] * pits, np.full(8, z)]))
    rings = np.array(rings)
    return shell("Tang", rings, closed(place(rings[:, :, 0] + W / 4, rings[:, :, 2])), 2.0)


def steel():
    along = (np.arange(H) + 0.5) / 2 + FOOT
    cloud = objects.noise(1, H, W, (9, 60))
    fine = objects.noise(2, H, W, (0.8, 14))
    spots = objects.noise(3, H, W, (1.7, 1.9)) + 0.75 * objects.noise(4, H, W, (14, 26))
    # The leather lay on the cross, and there the damp stayed longest.
    damp = np.interp(along, [FOOT, -52, 50, 60, 170, 420, 760, 815, 818, 830],
                     [0.55, 0.6, 0.75, 0.8, 0.3, 0.1, 0.1, 0.25, 0.5, 0.5])[:, None]  # fmt: skip
    rust = np.clip((spots - 3.1 + 1.55 * damp) / 0.55, 0, 1)
    halo = np.clip((spots - 2.3 + 1.7 * damp) / 1.5, 0, 1)
    grey = np.array([163, 163, 160]) * (1 + 0.035 * cloud + 0.022 * fine)[:, :, None]
    grey = grey * (1 - 0.30 * halo[:, :, None] * [0.75, 0.95, 1.12])
    brown = np.array([88, 58, 40]) * (1 + 0.12 * fine)[:, :, None]
    colour = grey + (brown - grey) * rust[:, :, None]
    rough = np.clip(0.42 + 0.035 * cloud + 0.03 * fine + 0.14 * halo + 0.28 * rust, 0.2, 0.95)
    height = 1.6e-6 * fine - 2.6e-5 * rust + 1.1e-5 * rust * objects.noise(5, H, W, (0.9, 0.9))
    return objects.chart(colour, rough, height, (0.0005, 0.0005), 1 - 0.75 * rust)


def leather():
    cloud, grain = objects.noise(6, 128, 128, (9, 11)), objects.noise(7, 128, 128, (1, 1))
    bloom = np.clip(objects.noise(8, 128, 128, (16, 12)) - 0.6, 0, 1.2)[:, :, None]
    colour = np.array([54, 36, 26]) * (1 + 0.10 * cloud + 0.08 * grain)[:, :, None]
    colour = colour + bloom * [16, 17, 13]
    rough = 0.68 + 0.05 * cloud + 0.04 * grain
    return objects.chart(colour, rough, 5e-5 * grain + 4e-5 * cloud, (0.0004, 0.0004))


if __name__ == "__main__":
    objects.write(Path(sys.argv[-1]), [
        ("metal", steel(), [blade(), cross(), pommel(), rivet(), tang()]),
        ("leather", leather(), [arming_sword.handle()]),
    ])  # fmt: skip
