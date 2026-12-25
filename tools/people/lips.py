"""Paints the lips of a light man anew, from corner to corner.

python tools/people/lips.py LIGHT_FOLDER

The generator gives the lips a red that covers only the middle of the mouth, so
a natural mouth looks pursed. `skin.py` keeps that shape for the men, and lays
strong upright folds on it. Here the red goes, from the map and from the corners
of the skin, and lips as broad as the mouth come in, with a dark line between
them. Only the map holds them, so any tone of `complexion.py` takes them along.

Run it once on each light form, before `crowd.py`. A second run changes nothing
but the grain of the skin.
"""

import json
import os
import sys
from pathlib import Path

import numpy as np
from complexion import skin
from mouth import CORNER, HEIGHT, LINE, MAPPED, MIDDLE, SIDE, line, places
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree
from skull import ramp

#: The colour of the lips as a share of that of the skin around them.
RED = np.array([0.86, 0.60, 0.62])
GAMMA = 2.2


def ends(c):
    """How many rows the red reaches up and down from the line, by the column."""
    u = np.clip(np.abs(c) / CORNER, 0.0, 1.0)
    bow = 1.0 + 0.10 * np.exp(-(((np.abs(c) - 27) / 17) ** 2)) - 0.12 * np.exp(-((c / 11) ** 2))
    return 23.0 * bow * (1.0 - u * u) ** 0.85, 25.0 * (1.0 - u * u) ** 0.72


def drawn(r, c):
    """What the lips multiply the skin with at a place of the map."""
    y = r - line(c)
    up, down = ends(c)
    side = np.abs(c)
    # The edge of the lower lip is softer than that of the upper one.
    red = ramp(-1.5, 3.5, np.minimum(up - y, 0.7 * (y + down))) * ramp(CORNER + 2, CORNER - 22, side)
    out = 1.0 + 0.95 * red[..., None] * (RED - 1.0)
    # Upright folds, and the lower lip a little fuller of light than the upper.
    fold = 0.030 * np.sin(0.55 * c + 1.3 * np.sin(0.11 * c)) + 0.020 * np.sin(1.13 * c + 2.0)
    out *= 1.0 + (red * (fold + 0.05 * ramp(4, -8, y) - 0.03))[..., None]
    # The line, and the shadow in the corners.
    dark = np.exp(-((y / 2.6) ** 2)) * ramp(CORNER + 1, CORNER - 14, side)
    deep = np.exp(-((y / 5.0) ** 2) - ((side - CORNER + 6) / 7.0) ** 2)
    out *= (1.0 - 0.52 * dark - 0.10 * deep)[..., None] ** np.array([0.85, 1.05, 1.0])
    return out


def bare(image, r, c):
    """The map with skin where the old lips are."""
    old = ramp(LINE + 42, LINE + 31, r) * ramp(LINE - 40, LINE - 29, r) * ramp(CORNER + 12, CORNER - 6, np.abs(c))
    free = (old <= 0)[..., None].astype("f8")
    width = 24 * image.shape[1] / SIDE
    soft = (width, 1.6 * width, 0)
    broad = gaussian_filter(image * free, soft) / np.maximum(gaussian_filter(free, soft), 1e-6)
    # The grain comes from the chin, as far below as that has no lips.
    step = round(84 * image.shape[1] / SIDE)
    grain = image / np.maximum(gaussian_filter(image, (width / 4, width / 4, 0)), 1e-6)
    grain = np.roll(grain, step, axis=0)
    return image + old[..., None] * (broad * grain - image)


def colours(v):
    """The corners of the skin without the red of the old lips."""
    r, c = places(v)
    at = (v[:, 14] == MAPPED) & (np.abs(r - LINE) < 90) & (np.abs(c) < 230)
    red = ramp(46, 34, np.abs(r - LINE)) * ramp(CORNER + 14, CORNER - 4, np.abs(c)) * at
    around, lips = np.flatnonzero(at & (red <= 0)), np.flatnonzero(red > 0)
    place = np.column_stack((r, 0.7 * c))
    away, k = cKDTree(place[around]).query(place[lips], k=24)
    near = 1.0 / (away + 4.0) ** 2
    near /= near.sum(1, keepdims=True)
    fill = (v[around, 8:11][k] * near[..., None]).sum(1)
    v = v.copy()
    v[lips, 8:11] += red[lips, None] * (fill - v[lips, 8:11])
    return v


def main(folder):
    folder = Path(folder)
    man = json.loads((folder / "resident.json").read_text())
    charts = set()
    for item in man["items"]:
        if item["slot"] != "body":
            continue
        charts.add(item["swatch"])
        path = folder / (item["asset"] + ".bin")
        raw = np.fromfile(path, "<u1")
        v, own = skin(raw, item)
        v[own] = colours(v[own])
        fresh = path.with_suffix(".fresh")
        raw.tofile(fresh)
        os.replace(fresh, path)
    for name in charts:
        path = folder / (name + ".maps")
        raw = np.fromfile(path, "<u1")
        wide, high = raw[:8].view("<u4").astype(int)
        colour = raw[8:].reshape(3, high, wide, 4)[0]
        r, c = np.mgrid[0:high, 0:wide] + 0.5
        r, c = r * HEIGHT / high, c * SIDE / wide - MIDDLE
        near = np.s_[: int(high * 700 / HEIGHT)]
        image = (colour[near][..., :3] / 255.0) ** GAMMA
        image = bare(image, r[near], c[near]) * drawn(r[near], c[near])
        colour[near][..., :3] = (np.clip(image, 0, 1) ** (1 / GAMMA) * 255).round().astype("u1")
        fresh = path.with_suffix(".fresh")
        raw.tofile(fresh)
        os.replace(fresh, path)
    print(f"{folder.name}: lips from corner to corner")


if __name__ == "__main__":
    main(sys.argv[1])
