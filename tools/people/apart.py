"""How far apart the faces of women are, so that nobody seems to be a sister.

python tools/people/apart.py FOLDER...

Compares eyes, nose and mouth alone: the mean distance in millimetres between
the same places of two faces, each of the three counting as much as the others.
Also says how far the left half of each face is from the right one. FOLDER
holds a finished woman, light or full. No pair should come below LEAST.
"""

import sys
from functools import lru_cache
from pathlib import Path

import heads
import numpy as np
from scipy.interpolate import LinearNDInterpolator

LEAST = 2.5


@lru_cache
def weights():
    """How much each place of the grid counts."""
    p = heads.shape("maid")
    x, y, z = np.moveaxis(p, -1, 0)
    out, front = np.zeros(x.shape), y < -75
    across, along = np.gradient(p, axis=1), np.gradient(p, axis=0)
    area = np.nan_to_num(np.linalg.norm(np.cross(across, along), axis=-1))
    nose = (abs(x) < 19) & (z > 1551) & (z < 1612)
    mouth = (abs(x) < 30) & (z > 1520) & (z < 1551)
    eyes = (abs(x) > 11) & (abs(x) < 53) & (z > 1586) & (z < 1630)
    for part in (nose, mouth, eyes):
        own = part & front
        out[own] = area[own] / area[own].sum() / 3
    return out


def grid(folder):
    """The finished face on the grid of the map."""
    body = heads.woman(folder)[1][0]
    rows, columns = body.at()
    at = LinearNDInterpolator(np.column_stack((rows, columns)), body.p[body.mapped])
    return at(*np.meshgrid(heads.ROWS, heads.COLUMNS, indexing="ij"))


def distance(a, b):
    far, w = np.linalg.norm(a - b, axis=-1), weights()
    there = np.isfinite(far)
    return (w * np.where(there, far, 0)).sum() / w[there].sum()


def halves(a):
    """The mean and nearly the greatest distance between left and right."""
    own = weights() > 0
    far = np.linalg.norm(a - a[:, ::-1] * [-1, 1, 1], axis=-1)[own]
    return np.nanmean(far), np.nanpercentile(far, 95)


def mouth(a):
    """How broad the red of her lips is, and how much higher its left end lies."""
    row = np.argmin(abs(heads.ROWS - 312))
    left, right = (a[row, np.argmin(abs(heads.COLUMNS - side * 120))] for side in (1, -1))
    return left[0] - right[0], left[2] - right[2]


def main(*folders):
    names, faces = [Path(f).name for f in folders], [grid(f) for f in folders]
    print(" " * 15 + "".join(f"{n[:7]:>8}" for n in names))
    for i, a in enumerate(faces):
        print(f"{names[i]:15}" + "".join(f"{distance(a, b):8.2f}" if j < i else " " * 8 for j, b in enumerate(faces)))
    for n, a in zip(names, faces, strict=True):
        (mean, most), (broad, higher) = halves(a), mouth(a)
        print(f"{n:15} left from right {mean:.2f}, most {most:.2f}; mouth {broad:.1f} broad, left end {higher:+.2f} higher")


if __name__ == "__main__":
    main(*sys.argv[1:])
