"""The short blade that the smith picked up near Durham, as he has mended it.

    blender.exe tools/blender/durham_sword.py fixtures/arms/durham.bin

R: Oakeshott's type XII, in use until the middle of the 14th century: a broad
flat blade that tapers evenly from the hilt, a hollow down two thirds or three
quarters of it, a short straight guard with eight sides and a thick disc with
strongly bevelled edges for a pommel (myarmoury.com, spotlight on type XII).
Blades of 30 to 36 inches are listed there, without widths or weights. The
widths and thicknesses here are ours, chosen so that it has the mass, the
length and the balance of assets/story/work.json.

C: all that happened to it. The point broke off in 1346 and he ground a new one
farther up, so the hollow runs right into it. He straightened the blade, ground
both edges and gave it a grip of ash bound with cord. The rest of the iron stayed
brown, and the crack at the bend is still there. No find of a sword that was
pointed anew was looked at.

Millimetres about the middle of a closed hand, +Z to the point.
"""
from pathlib import Path
import sys

import numpy as np

import objects

THROAT, LENGTH, RADIUS = 51.0, 598.5, 22.0
POMMEL = -50.3 - RADIUS
TAU = np.pi * 2
# The chart holds the whole sword once: half a millimetre for each texel, from
# the end of the pommel to the point and then one arm of the cross.
W, H = 128, 2048
FOOT, ARM, LEVEL = POMMEL - RADIUS, 80.0, 780.0
NOSE, ASIDE = LENGTH - 78, 2.4  # Where the new point begins, and how far it is off the middle.
CRACK = 342.0
PITCH, TURNS = 2.05, 8


def shell(name, rings, uv, rough=1.0, tint=1.0):
    return objects.shell(name, np.asarray(rings) * 0.001, uv, rough, tint)


def closed(points):
    """The map runs along the shape and ends where it began."""
    return np.concatenate([points, points[:, :1]], axis=1)


def place(across, along):
    return np.stack(np.broadcast_arrays(across / (W / 2), (along - FOOT) / (H / 2)), axis=-1)


def edges(z):
    """Where the left and the right edge of the blade are."""
    wide = np.interp(z, [0, 200, 420, LENGTH], [25.4, 22.6, 19.1, 15.9])
    wide += 0.12 * np.sin(z / 23) + 0.08 * np.sin(z / 9.1 + 1)  # Ground by eye.
    t = np.clip((z - NOSE) / (LENGTH - NOSE), 0, 1)
    left, right = t**1.45, t**1.75
    tip = ASIDE - 0.25, ASIDE + 0.25
    return -wide * (1 - left) + tip[0] * left, wide * (1 - right) + tip[1] * right


def blade():
    half = np.array([0, 0.09, 0.17, 0.24, 0.29, 0.32, 0.345, 0.38, 0.45, 0.55, 0.67, 0.78, 0.87,
                     0.94, 0.98, 0.995])  # fmt: skip
    x = np.concatenate([[-1], -half[::-1], half[1:], [1]])
    x = np.concatenate([x, x[-2:0:-1]])
    side = np.where(np.arange(len(x)) < len(half) * 2, 1, -1)
    rows = np.array([-5, 0, *np.arange(4, NOSE, 5), *(NOSE + 78 * np.sin(np.linspace(0, TAU / 4, 20)))])
    rings, rough = [], []
    for z in rows:
        left, right = edges(z)
        thick = np.interp(z, [0, 60, 330, NOSE, LENGTH - 20, LENGTH], [2.71, 2.5, 1.84, 1.5, 1.07, 0.2])
        # The hollow should have ended near 560. The new point cuts it short.
        end = 1 - np.clip((z - 400) / 170, 0, 1) ** 1.6
        hollow = 0.36 * thick * end * np.clip(1 - (x / 0.335) ** 2, 0, 1) ** 0.75
        y = side * np.maximum(thick * (1 - np.abs(x) ** 2.0) - hollow, 0)
        across = (left + right) / 2 + x * (right - left) / 2
        rings.append(np.column_stack([across, y, np.full_like(x, z + THROAT)]))
        rough.append(1 - 0.1 * np.abs(x) ** 6)
    rings = np.array(rings)
    # Hammered straight over a block of wood: a slight swell where the bend
    # was, and the rest leans a little the other way.
    area = (rings[:, :, 0].max(axis=1) - rings[:, :, 0].min(axis=1)) * rings[:, :, 1].max(axis=1)
    swell = np.exp(-(((rows - CRACK) / 55) ** 2))
    lean = (area * swell)[2:].sum() / (area * np.maximum(rows, 0))[2:].sum()
    rings[:, :, 1] += (0.8 * (swell - lean * np.maximum(rows, 0)))[:, None]
    return shell("Blade", rings, closed(place(rings[:, :, 0] + W / 4, rings[:, :, 2])), rough)


def cross():
    """A short bar with eight sides, worn round at its ends."""
    q = (np.arange(8) + 0.5) * TAU / 8
    corner = np.column_stack([np.cos(q), np.sin(q)]) / np.cos(TAU / 16)
    run = np.arange(9) / 8
    out = np.concatenate([[ARM, ARM - 0.35, ARM - 1.2], np.arange(76, 0, -4)])
    rings, uv = [], []
    for x in np.concatenate([-out, [0], out[::-1]]):
        far = abs(x)
        size = np.interp(far, [0, 12, 30, 66, 78.8, 79.65, 80], [6.2, 6.0, 4.75, 4.05, 4.3, 3.95, 3.1])
        rings.append(np.column_stack([np.full(8, x), corner * size * [1, 0.94] + [0, THROAT - 5]]))
        uv.append(place(run * 36, np.full(9, FOOT + LEVEL + far)))
    return shell("Cross", rings, uv)


def pommel():
    """A thick disc with strongly bevelled edges and a flat boss on each face."""
    half = [(0, RADIUS), (4.0, RADIUS), (4.5, RADIUS - 0.2), (4.9, RADIUS - 0.7), (9.45, 12.4),
            (9.85, 11.6), (10.05, 10.6), (10.1, 5), (10.1, 0.3)]  # fmt: skip
    q = np.arange(72) * TAU / 72
    rings = [np.column_stack([r * np.cos(q), np.full(72, y), r * np.sin(q) + POMMEL])
             for y, r in [(-y, r) for y, r in half[:0:-1]] + half]  # fmt: skip
    rings = np.array(rings)
    return shell("Pommel", rings, closed(place(rings[:, :, 0] + W / 4, rings[:, :, 2])))


def rivet():
    """The end of the tang, hammered over square."""
    q = np.arange(16) * TAU / 16
    square = 1 + 0.09 * np.cos(4 * q)
    rings = [np.column_stack([r * square * np.cos(q), r * square * np.sin(q), np.full(16, FOOT + z)])
             for z, r in [(-1.0, 1.7), (-0.75, 2.8), (-0.1, 3.5), (1.5, 3.5)]]  # fmt: skip
    rings = np.array(rings)
    return shell("Rivet", rings, closed(place(rings[:, :, 0] + W / 4, rings[:, :, 2] + 2)))


def tang():
    """Whole, inside the new grip."""
    corner = np.array([[1, -0.6], [1, 0.6], [0.8, 1], [-0.8, 1], [-1, 0.6], [-1, -0.6], [-0.8, -1],
                       [0.8, -1]])  # fmt: skip
    rings = [np.column_stack([corner * [np.interp(z, [-52, 45], [4.4, 7.6]), 2.1], np.full(8, z)])
             for z in np.linspace(-52, 45, 12)]  # fmt: skip
    rings = np.array(rings)
    return shell("Tang", rings, closed(place(rings[:, :, 0] + W / 4, rings[:, :, 2])))


def steel():
    along = ((np.arange(H) + 0.5) / 2 + FOOT)[:, None]
    across = ((np.arange(W) + 0.5) / 2 - W / 4)[None]
    cloud = objects.noise(1, H, W, (10, 44))
    fine = objects.noise(2, H, W, (0.8, 5))
    pit = np.clip(objects.noise(3, H, W, (1.5, 1.7)) + 0.6 * objects.noise(4, H, W, (12, 20)) - 1.3, 0, 1.6)
    # An old dark skin, browner where it has been damp.
    damp = np.clip(0.5 + 0.35 * cloud + 0.3 * objects.noise(7, H, W, (5, 14)), 0, 1)[:, :, None]
    brown = np.array([57, 50, 45]) * (1 - damp) + np.array([80, 60, 46]) * damp
    brown = brown * (1 + 0.05 * fine)[:, :, None]
    brown = brown + (np.array([88, 57, 38]) - brown) * 0.6 * np.clip(pit, 0, 1)[:, :, None]
    # The stone has laid the iron bare along both edges and all over the point.
    z = along - THROAT
    left, right = edges(np.clip(z[:, 0], 0, LENGTH))
    near = np.minimum(across - left[:, None], right[:, None] - across)
    ground = 4.3 + 0.9 * np.sin(z / 37) + 0.55 * np.sin(z / 13 + 2) + 0.25 * objects.noise(5, H, 16, (30, 6))[:, :1]
    ground = ground + np.interp(z, [NOSE - 30, NOSE + 10, LENGTH], [0, 3.5, 13])
    bare = np.clip((ground - near) / 0.7 + 0.5, 0, 1) * ((z > 6) & (z < LENGTH + 2))
    streak = objects.noise(6, H, W, (7, 0.55))
    grey = np.array([168, 167, 163]) * (1 + 0.03 * cloud + 0.05 * streak)[:, :, None]
    left_over = np.clip(pit - 0.55, 0, 1)
    bare = bare * (1 - 0.85 * left_over)
    # The crack runs in from the right edge, dark and as fine as a hair.
    way = z - CRACK - 1.1 * np.sin(across / 1.7) - 0.4 * np.sin(across / 0.6)
    deep = right[:, None] - across
    crack = np.exp(-((way / 0.42) ** 2)) * np.clip((8.5 - deep) / 2.5, 0, 1) * (z < LENGTH)
    colour = brown + (grey - brown) * bare[:, :, None]
    colour = colour * (1 - 0.8 * crack[:, :, None])
    rough = 0.47 + 0.05 * cloud + 0.05 * fine + 0.22 * np.clip(pit, 0, 1)
    rough = rough + (0.40 + 0.05 * streak - rough) * bare
    # Cloth and hands have rubbed the corners of the hilt bright.
    out = np.hypot(across, along - POMMEL)
    worn = 0.75 * np.exp(-(((out - 12.0) / 0.6) ** 2)) + np.clip((out - 20.7) / 0.6, 0, 1)
    worn = worn * (along < THROAT - 100)
    side = (across + W / 4) / 4.5
    worn = worn + np.exp(-(((side - np.round(side)) / 0.10) ** 2)) * (along > FOOT + LEVEL - 1)
    worn = np.clip(worn * (0.45 + 0.25 * fine + 0.15 * cloud), 0, 0.8)
    colour = colour + (np.array([132, 127, 120]) - colour) * worn[:, :, None]
    rough = rough + (0.36 - rough) * worn
    height = -3.2e-5 * pit + 2.5e-6 * fine + (4e-6 * streak - 2.5e-6 * fine) * bare - 6e-5 * crack
    metal = 0.72 - 0.5 * np.clip(pit, 0, 1)
    metal = (metal + (1 - metal) * np.maximum(bare, worn)) * (1 - 0.7 * crack)
    return objects.chart(colour, np.clip(rough, 0.2, 0.95), height, (0.0005, 0.0005), metal)


def handle():
    """Ash, with cord wound round it from the pommel almost to the cross. The
    left half of the chart is the cord, and the right half is the wood."""
    q = np.arange(41) * TAU / 40
    rings, uv, tint = [], [], []

    def ring(z, bound, first=0.0):
        r = np.interp(z, [-54, -51, -49, -41, -19, 18, 37, 39.5, 42],
                      [8, 9.9, 10.6, 10.1, 11.7, 11.3, 11.95, 11.87, 10.4])  # fmt: skip
        turn = z / PITCH + q / TAU
        if bound:
            r = r - 0.45 + 0.8 * np.sqrt(np.clip(1 - (2 * (turn % 1) - 1) ** 2, 0, 1))
            uv.append(np.column_stack([0.01 + 0.48 * (turn - first) / (TURNS + 1), q / TAU]))
            grime = 0.80 + 0.20 * min(abs(z + 4) / 34, 1)
            tint.append(np.tile([grime, grime * 0.985, grime * 0.96], (40, 1)))
        else:
            r = np.full(41, r - 0.55)
            uv.append(np.column_stack([0.51 + 0.48 * q / TAU, np.full(41, (z + 60) / 104)]))
            tint.append(np.ones((40, 3)))
        rings.append(np.column_stack([1.22 * r * np.cos(q), r * np.sin(q), np.full(41, z)])[:40])

    low, high = -44.0, 34.0
    for z in [-54, -52, -50, -48, -46, low]:
        ring(z, False)
    step = PITCH / 6
    part = TURNS * 6
    many = round((high - low) / step)
    for start in range(0, many, part):
        first = (low + start * step) / PITCH
        for k in range(start, min(start + part, many) + 1):
            ring(low + k * step, True, first)
    for z in [high, 36, 38, 39.5, 41, 42]:
        ring(z, False)
    return shell("Grip", np.array(rings), np.array(uv), 1.0, np.array(tint))


def grip():
    h, w = 512, 256
    s, c = np.meshgrid((np.arange(h) + 0.5) / h, (np.arange(w // 2) + 0.5) / (w // 2), indexing="ij")
    turn = np.clip((c - 0.02) / 0.96, 0, 1) * (TURNS + 1)
    round_ = 2 * (turn % 1) - 1
    # Two strands laid round each other.
    strand = np.abs(np.sin(np.pi * (34 * s + 0.62 * np.arcsin(np.clip(round_, -0.99, 0.99)))))
    hair = objects.noise(11, h, w // 2, (0.9, 0.9))
    cloud = objects.noise(12, h, w // 2, (6, 30))
    deep = np.clip(np.abs(round_) - 0.6, 0, 0.4) / 0.4
    cord = np.array([181, 156, 118]) * (0.80 + 0.22 * strand + 0.05 * hair + 0.035 * cloud)[:, :, None]
    cord = cord * (1 - 0.42 * deep[:, :, None] ** 1.5)
    ring = objects.noise(13, h, w // 2, (1.0, 90)) + 0.8 * objects.noise(14, h, w // 2, (5, 160))
    pore = np.clip(objects.noise(15, h, w // 2, (0.7, 9)) - 1.5, 0, 1)
    wood = np.array([203, 176, 137]) * (1 + 0.055 * ring - 0.16 * pore)[:, :, None]
    colour = np.concatenate([cord, wood], axis=1)
    rough = np.concatenate([0.86 - 0.05 * strand, 0.58 + 0.03 * ring], axis=1)
    height = np.concatenate([1.5e-4 * strand + 1.5e-5 * hair, -2.5e-5 * pore + 3e-6 * ring], axis=1)
    return objects.chart(colour, np.clip(rough, 0.3, 0.95), height, (0.00015, 0.00015))


if __name__ == "__main__":
    objects.write(Path(sys.argv[-1]), [
        ("metal", steel(), [blade(), cross(), pommel(), rivet(), tang()]),
        ("wood", grip(), [handle()]),
    ])  # fmt: skip
