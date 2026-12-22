"""A whetstone for scythe and knife, for the living village.

    blender.exe tools/blender/whetstone.py fixtures/life/whetstone.bin

A bar of fine mica schist. Its size follows from the weight in
assets/life/things/goods.json and the density of the stone (C). It is hollow
where it has been used, and one end is an old break.
"""
from pathlib import Path
import sys

import numpy as np

import objects

LENGTH, WIDTH, DEPTH = 0.168, 0.036, 0.027
DENSITY = 2750
ROWS, AROUND = 180, 120
GIRTH = 2 * (WIDTH + DEPTH)


def stone():
    t = np.linspace(-1, 1, ROWS)
    # The ends close in a few rings, so that no corner is sharp. The row where
    # an end face begins comes twice, because the face has a map of its own.
    close = np.array([0.35, 0.7, 0.9, 0.955, 0.955, 0.985])
    t = np.concatenate([np.full(6, -1.0), t, np.full(6, 1.0)])
    inset = np.concatenate([close, np.ones(ROWS), close[::-1]])
    face = np.zeros(len(t), dtype=bool)
    face[:4] = face[-4:] = True
    angle = np.arange(AROUND) * 2 * np.pi / AROUND
    # A square with eased edges.
    ease = (np.abs(np.cos(angle)) ** 7 + np.abs(np.sin(angle)) ** 7) ** (-1 / 7)
    x, y = ease * np.cos(angle), ease * np.sin(angle)
    # Used from both sides, more in the middle and more on the broad faces.
    use = np.exp(-(((t + 0.08) / 0.55) ** 2))[:, None]
    half_x = WIDTH / 2 * (1 - 0.05 * use * np.abs(x) ** 3)
    half_y = DEPTH / 2 * (1 - 0.20 * use * np.abs(y) ** 3)
    rows = len(t)
    even = objects.noise(7, rows, AROUND, (9, 5)) * 0.00012
    edge = np.clip((np.minimum(np.abs(x), np.abs(y)) - 0.72) / 0.2, 0, 1)
    chip = np.clip(objects.noise(11, rows, AROUND, (1.6, 1.6)) - 1.3, 0, 1) * 0.0009 * edge
    # The outer rings lie on one another, so an end has the relief of its rim.
    for relief in (even, chip):
        relief[:6], relief[-6:] = relief[6], relief[-7]
    grow = inset[:, None] * (1 + (even - chip) / (WIDTH / 2))
    broken = np.clip((t - 0.93) / 0.07, 0, 1)[:, None]
    wave = 0.0045 * (1 + x * inset[:, None]) + 0.0006 * objects.noise(3, 1, AROUND, (9, 1))
    ring = np.stack([half_x * x * grow + 0.0012 * np.sin(2.1 * t)[:, None], half_y * y * grow,
                     t[:, None] * LENGTH / 2 - broken * wave], axis=2)  # fmt: skip
    step = np.hypot(np.diff(np.append(x, x[0])) * WIDTH / 2,
                    np.diff(np.append(y, y[0])) * DEPTH / 2)  # fmt: skip
    around = np.append(0, np.cumsum(step)) / step.sum()
    uv = np.empty((rows, AROUND + 1, 2))
    uv[:, :, 0], uv[:, :, 1] = around, (t[:, None] + 1) / 2
    loop = np.append(np.arange(AROUND), 0)
    flat = ring[face][:, loop]
    uv[face] = np.stack([0.5 + flat[:, :, 0] / GIRTH, 0.5 + flat[:, :, 1] / LENGTH], axis=2)
    # Hands and iron have polished the middle.
    return objects.shell("Whetstone", ring, uv, 1 - 0.16 * use)


def surface():
    w, h = 256, 512
    pitch = (GIRTH / w, LENGTH / h)
    bed = objects.noise(1, h, w, (6, 90))
    grain = objects.noise(2, h, w, (1.1, 1.6))
    cloud = objects.noise(4, h, w, (60, 60))
    mica = np.clip(objects.noise(5, h, w, (0.8, 0.8)) - 2.1, 0, 1)
    tone = 1 + 0.05 * bed + 0.035 * grain + 0.05 * cloud
    colour = np.array([117, 119, 116]) * tone[:, :, None] + 34 * mica[:, :, None]
    rough = 0.74 + 0.03 * grain - 0.25 * mica - 0.03 * cloud
    height = 0.000011 * grain + 0.000016 * bed
    return objects.chart(colour, rough, height, pitch)


if __name__ == "__main__":
    body = stone()
    print(f"{objects.volume(*body) * DENSITY:.3f} kg")
    objects.write(Path(sys.argv[-1]), [("stone", surface(), [body])])
