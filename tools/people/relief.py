"""Shows the shape of faces as maps: how deep each place lies, and where a face is
flat, cut into or too even.

python tools/people/relief.py OUT.png FOLDER [FOLDER ...]

One row for each fitted person, seen straight from the front, with four maps:

1. depth: near is light, far is dark.
2. form: what stands out (red) or lies back (blue) against the skin around it, up
   to 1 mm. Cheeks, folds and lids of a living face have soft, broad forms here.
   A mask is pale all over.
3. cuts: how steep the lines in the map of the skin are. A fold is broad and soft,
   a scratch is thin and bright.
4. sides: how far left and right differ, up to 3 mm. No living face is black.

It prints the same as numbers, so that women can be held against men.
"""

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_opening, distance_transform_edt, gaussian_filter

STEP = 0.5  # millimetres to a pixel
BOW = 0.45  # what the roundness of any head adds to the form, in millimetres
WIDE, LOW, HIGH = 84.0, 1492.0, 1700.0
#: Parts of a face as x outward and z, in millimetres.
PARTS = {
    "brow": (0, 45, 1635, 1665),
    "lids": (16, 52, 1588, 1616),
    "cheek": (26, 58, 1552, 1584),
    "fold": (22, 42, 1536, 1562),
    "mouth": (0, 26, 1524, 1550),
    "chin": (0, 26, 1500, 1520),
}


def corners(folder):
    man = json.loads((folder / "resident.json").read_text())
    item = next(i for i in man["items"] if i["slot"] == "body" and not i.get("far"))
    raw = np.fromfile(folder / (item["asset"] + ".bin"), "<u1")
    v = raw[: 64 * item["vertices"]].view("<f4").reshape(-1, 16)
    t = raw[64 * item["vertices"] :].view("<u4").reshape(-1, 3)
    first, skin = 0, []
    for s in item["sections"]:
        if s["layer"] in ("skin", "eyes"):
            skin.append(t[first : first + s["triangles"]])
        first += s["triangles"]
    p = 1000.0 * (v[:, :3].astype(float) - [0, 0, man["motion"].get("stature", 0.0)])
    return p, v[:, 12:14], skin


def seen(p, uv, t):
    """Depth and place in the map of what somebody before the face sees."""
    t = t[(p[t][:, :, 1].min(1) < -15) & (p[t][:, :, 2].max(1) > LOW - 5) & (abs(p[t][:, :, 0]).min(1) < WIDE)]
    a = np.linspace(0, 1, 15)
    share = np.array([(1 - x - y, x, y) for x in a for y in a if x + y <= 1.0001])
    q = np.einsum("sk,fkj->fsj", share, p[t]).reshape(-1, 3)
    m = np.einsum("sk,fkj->fsj", share, uv[t]).reshape(-1, 2)
    shape = int((HIGH - LOW) / STEP), int(2 * WIDE / STEP)
    row, column = np.floor((HIGH - q[:, 2]) / STEP).astype(int), np.floor((q[:, 0] + WIDE) / STEP).astype(int)
    k = (row >= 0) & (row < shape[0]) & (column >= 0) & (column < shape[1])
    order = np.flatnonzero(k)[np.argsort(-q[k, 1])]
    depth, place = np.full(shape, np.nan), np.full((*shape, 2), np.nan)
    depth[row[order], column[order]] = q[order, 1]
    place[row[order], column[order]] = m[order]
    return depth, place


def filled(a, bad):
    at = distance_transform_edt(bad, return_indices=True)[1]
    return a[at[0], at[1]]


def maps(folder):
    folder = Path(folder)
    p, uv, parts = corners(folder)
    depth, place = seen(p, uv, np.concatenate(parts))
    gaps = np.isnan(depth)
    # Single pixels between two samples are no holes.
    bad = binary_opening(gaps, iterations=3)
    d = filled(depth, gaps)
    form = gaussian_filter(d, 6.0 / STEP) - gaussian_filter(d, 1.0 / STEP)
    form -= BOW
    path = next(folder.glob("english-*.maps"))
    w, h = np.fromfile(path, "<u4", 2)
    plane = np.fromfile(path, "u1", offset=8).reshape(-1, h, w, 4)[1]
    q = filled(place, gaps)
    on = ((q >= 0) & (q <= 1)).all(-1) & ~bad
    q = np.clip(np.nan_to_num(q), 0, 1)
    n = plane[np.minimum((q[..., 1] * h).astype(int), h - 1), np.minimum((q[..., 0] * w).astype(int), w - 1), :3] / 127.5 - 1.0
    slope = np.where(on[..., None], n[..., :2] / np.maximum(n[..., 2:], 0.2), 0)
    # Pores are finer than this and stay out.
    cuts = np.linalg.norm(np.stack([gaussian_filter(slope[..., k], 0.45 / STEP) for k in (0, 1)], -1), axis=-1)
    sides = np.where(bad | bad[:, ::-1], 0, abs(d - d[:, ::-1]))
    return d, bad, form, cuts, sides


def heat(a, most):
    """Black, red, yellow, white."""
    x = np.clip(a / most, 0, 1)[..., None]
    return np.clip(np.concatenate((3 * x, 3 * x - 1, 3 * x - 2), -1), 0, 1)


def both(a, most):
    """Blue for less, red for more, grey for nothing."""
    x = np.clip(a / most, -1, 1)[..., None]
    grey, red, blue = np.array((0.86,) * 3), np.array((0.75, 0.05, 0.05)), np.array((0.05, 0.15, 0.75))
    return np.where(x > 0, grey + x * (red - grey), grey - x * (blue - grey))


def row_of(folder):
    d, bad, form, cuts, sides = maps(folder)
    tiles = [np.repeat(np.clip((-20 - d) / 115, 0, 1)[..., None], 3, -1), both(form, 1.0), heat(cuts, 0.45), heat(sides, 3.0)]
    x, z = np.meshgrid(abs(-WIDE + (np.arange(d.shape[1]) + 0.5) * STEP), HIGH - (np.arange(d.shape[0]) + 0.5) * STEP)
    out = []
    for name, (a, b, low, high) in PARTS.items():
        k = (x >= a) & (x < b) & (z >= low) & (z < high) & ~bad
        out.append(f"{name} {form[k].std():.2f}/{np.percentile(cuts[k], 98):.2f}/{sides[k].mean():.2f}")
    for tile in tiles:
        tile[bad] = 0.08
    return np.concatenate(tiles, 1), out


def main(out, *folders):
    rows = []
    print("form in mm / cuts as slope / left against right in mm")
    for folder in folders:
        tiles, numbers = row_of(folder)
        name = "/".join(Path(folder).parts[-2:])
        print(f"{name:28s}", "  ".join(numbers))
        im = Image.fromarray((255 * tiles).astype("u1"))
        ImageDraw.Draw(im).text((6, 4), name, fill=(255, 255, 0))
        rows.append(np.asarray(im))
    Image.fromarray(np.concatenate(rows)).save(out)


if __name__ == "__main__":
    main(*sys.argv[1:])
