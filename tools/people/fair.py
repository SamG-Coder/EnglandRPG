"""The fair skin of a woman of Yorkshire, for a fitted body, full or light.

python tools/people/fair.py FOLDER [SHARE]

Every man of the generator has a skin of his own, and some are far browner than
anybody was in the north of England. `complexion.py` gives a body one factor.
Here the broad colour of face, neck, chest, arms and hands is brought to its
tones place by place, so the face never stands on the neck like a mask. Brows,
folds and the shade below the hair stay. The lips get a soft red, and the irises
the colour that woman.py may give them. SHARE says
how much of the freckles, moles and blotches is left, or else `marks` of
woman.py does. At the end the tool prints the skin as CIELAB and as typology
angle in degrees, as explained in complexion.py.
"""

import json
import os
import sys
from pathlib import Path

import numpy as np
import woman
from complexion import TONES
from grain import BLOOD, MELANIN
from scipy import ndimage
from scipy.spatial import cKDTree
from skin import EYE_ROWS, HEAD, HEIGHT, SIDE, TEXEL, UNMIX, bell, dark_folds, encoded, linear, lip_red, smooth

# What the map holds where it changes nothing. Skin without a map shows the
# colour of its corners.
NEUTRAL = 0.503
# Melanin and blood that each place has beyond the tone of the face. Work out of
# doors shows as blood in cheeks, nose and hands and hardly as brown.
BROW, CHEEK, NOSE = (-0.07, -0.02), (0.00, 0.08), (0.03, 0.14)
JAW, NECK, CHEST = (0.00, 0.00), (-0.02, 0.00), (-0.05, -0.015)
ARM, HAND = (-0.05, -0.02), (0.04, 0.06)
# The red of a mouth without paint, as it shows.
LIPS = (0.49, 0.195, 0.165)
# What is left of the differences between one place and the next.
UNEVEN = 0.25
# So far round each place its skin is counted as broad colour, in metres.
BROAD = 0.012
# Whatever is larger is no freckle, in millimetres.
SPOT = 5.0


def body(folder):
    """The forms of the body, each with its corners and those of its skin."""
    found = []
    for item in json.loads((folder / "resident.json").read_text())["items"]:
        if item["slot"] != "body":
            continue
        path = folder / (item["asset"] + ".bin")
        raw = np.fromfile(path, "<u1")
        v = raw[: 64 * item["vertices"]].view("<f4").reshape(-1, 16)
        t = raw[64 * item["vertices"] :].view("<u4").reshape(-1, 3)
        first, used = 0, []
        for section in item["sections"]:
            if section["layer"] == "skin":
                used.append(np.unique(t[first : first + section["triangles"]]))
            first += section["triangles"]
        found.append((path, raw, v, np.unique(np.concatenate(used))))
    return found


def charted(s):
    return ((s[:, 12:14] >= 0) & (s[:, 12:14] <= 1)).all(1)


def paper(path):
    """The file of a map, its bytes, and its colour as densities."""
    raw = np.fromfile(path, "<u4")
    w, h = map(int, raw[:2])
    planes = raw[2:].view("u1").reshape(3, h, w, 4)
    return raw, planes, -np.log(np.clip(linear(planes[0, :, :, :3]), 0.002, 1)) @ UNMIX.T


def densities(s, sheet):
    """Pigment of skin corners as it shows, with the map where there is one."""
    d = -np.log(np.clip(s[:, 8:11], 0.002, 4)) @ UNMIX.T
    on = charted(s)
    h, w = sheet.shape[:2]
    x = np.clip((s[on, 12] * w).astype(int), 0, w - 1)
    y = np.clip((s[on, 13] * h).astype(int), 0, h - 1)
    d[on] += sheet[y, x]
    return d


def toned(who):
    """The tone of her face as densities. Nobody has quite the same."""
    corner = np.array(TONES[who.tone]) * np.random.default_rng(who.seed).uniform(0.98, 1.02)
    return -np.log(corner * NEUTRAL) @ UNMIX.T


def wanted(p, tone):
    """Melanin and blood at each place of somebody of middle height."""
    x, y, z = p.T
    side, front = abs(x), smooth(-0.02, -0.06, y)
    more = np.tile(np.array(CHEST), (len(p), 1))

    def mix(share, other):
        more[:] += share[:, None] * (np.array(other) - more)

    mix(smooth(1.40, 1.45, z), NECK)
    mix(smooth(1.475, 1.515, z), JAW)
    mix(smooth(1.590, 1.625, z), BROW)
    mix(front * bell(side - 0.045, 0.019) * bell(z - 1.570, 0.018), CHEEK)
    mix(front * bell(side, 0.011) * bell(z - 1.565, 0.014) * smooth(-0.105, -0.118, y), NOSE)
    limb = smooth(0.150, 0.185, side) * smooth(1.36, 1.28, z)
    mix(limb, ARM)
    mix(limb * smooth(0.93, 0.86, z), HAND)
    return more + tone[:2]


def broad(p, d, weight):
    """The colour round each place without lips, freckles and folds."""
    cell = np.unique(np.round(p / 0.004), axis=0, return_index=True)[1]
    few = np.random.default_rng(3).permutation(len(p))[:60_000]
    tree = cKDTree(p[few])
    mean = np.empty((len(cell), 2))
    for k, near in enumerate(tree.query_ball_point(p[cell], 2.0 * BROAD, workers=-1)):
        near = few[near]
        share = weight[near] * np.exp(-0.5 * ((p[near] - p[cell[k]]) ** 2).sum(1) / BROAD**2) + 1e-9
        mean[k] = share @ d[near, :2] / share.sum() if len(near) else d[cell[k], :2]
    away, k = cKDTree(p[cell]).query(p, k=6)
    share = 1 / (away + 1e-3) ** 2
    return (mean[k] * share[..., None]).sum(1) / share.sum(1, keepdims=True)


def shifts(s, stature, sheet, tone):
    """What each corner of the skin gets in melanin, blood and shade, and what
    the lips get."""
    p = s[:, :3].astype(float) - [0, 0, stature]
    d = densities(s, sheet)
    face = (p[:, 2] > 1.50) & (p[:, 2] < 1.67) & (p[:, 1] < -0.05)
    shade = np.median(d[face, 2])
    mouth = np.where(charted(s), lip_red(s[:, 13] * HEIGHT, s[:, 12] * SIDE), 0)
    off = wanted(p, tone)
    # The map ends below the neck, and the skin beyond may have another tone.
    for part in (charted(s), ~charted(s)):
        if part.any():
            off[part] -= broad(p[part], d[part], ((1 - mouth) * (d[:, 2] < shade + 0.35))[part])
    even = np.median(off[face], axis=0)
    off = even + (1 - UNEVEN) * (off - even)
    off = np.column_stack((off, np.full(len(p), tone[2] - shade)))
    return off, -np.log(np.array(LIPS)) @ UNMIX.T - np.median(d[mouth > 0.95], axis=0)


def grid(h, w):
    """Row and column of each texel in the map of full size."""
    row, col = np.mgrid[0:h, 0:w].astype("f4")
    return (row + 0.5) * HEIGHT / h, (col + 0.5) * SIDE / w


def freckled(sheet, spotted):
    """The map with this share of its freckles and blotches."""
    h, w = sheet.shape[:2]
    size = SPOT / (TEXEL[::-1] * (HEIGHT / h, SIDE / w))
    row, col = grid(h, w)
    # Nothing changes in the mouth and in the folds of the lids.
    keep = np.where(row < HEAD, np.maximum(dark_folds(row, col), lip_red(row, col)), 0)
    out = sheet.copy()
    for k in range(2):
        fine = sheet[..., k] - ndimage.gaussian_filter(sheet[..., k], size, mode="nearest")
        out[..., k] -= (1 - spotted) * (1 - keep) * fine
    return out


def rgb(d):
    return np.exp(-(d @ np.column_stack((MELANIN, BLOOD, np.ones(3))).T))


def lab(colour):
    """CIELAB of linear colours under daylight D65."""
    to = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    q = colour @ to.T / [0.9505, 1.0, 1.089]
    f = np.where(q > 0.008856, np.cbrt(np.maximum(q, 1e-9)), 7.787 * q + 16 / 116)
    return np.column_stack((116 * f[:, 1] - 16, 500 * (f[:, 0] - f[:, 1]), 200 * (f[:, 1] - f[:, 2])))


def typology(value):
    return float(np.degrees(np.arctan2(value[0] - 50, value[2])))


def measured(folder):
    """CIELAB of forehead, cheeks, neck and hands."""
    folder = Path(folder)
    stature = json.loads((folder / "resident.json").read_text())["motion"]["stature"]
    _, _, v, own = body(folder)[0]
    s = v[own]
    d = densities(s, paper(next(folder.glob("english-*.maps")))[2])
    x, y, z = s[:, 0], s[:, 1], s[:, 2] - stature
    places = dict(
        brow=(z > 1.635) & (z < 1.675) & (abs(x) < 0.045) & (y < -0.07),
        cheek=(z > 1.555) & (z < 1.588) & (abs(x) > 0.028) & (abs(x) < 0.055) & (y < -0.055),
        neck=(z > 1.44) & (z < 1.485) & (abs(x) < 0.05) & (y < -0.02),
        chest=(z > 1.36) & (z < 1.42) & (abs(x) < 0.06) & (y < -0.02),
        hand=(abs(x) > 0.17) & (z < 0.90),
    )
    return {name: np.median(lab(rgb(d[k])), axis=0) for name, k in places.items() if k.any()}


def tinted(eyes, colour):
    """Other irises in the rows of the eyes. Fibres, pupil and rim stay."""
    h, w = eyes.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype("f4")
    away = np.hypot((x + 0.5) * SIDE / w % 512 - 256, (y + 0.5) * (EYE_ROWS - HEAD) / h - 128)
    old = linear(eyes[..., :3])
    ratio = np.array(colour) / np.median(old[(away > 50) & (away < 72)], axis=0)
    # The ring round the pupil has a colour of its own.
    share = smooth(23, 27, away) * smooth(86, 74, away) * (0.4 + 0.6 * smooth(32, 52, away))
    eyes[..., :3] = encoded(old * ratio ** share[..., None])


def paint(folder, who, spotted=None):
    """Give the body in the folder the skin of this woman."""
    folder = Path(folder)
    stature = json.loads((folder / "resident.json").read_text())["motion"]["stature"]
    forms = body(folder)
    path = next(folder.glob("english-*.maps"))
    raw, planes, sheet = paper(path)
    tone = toned(who)
    s = forms[0][2][forms[0][3]]
    off, red = shifts(s, stature, sheet, tone)
    on = charted(s)
    h, w = sheet.shape[:2]
    # Every chart lies on the tone of the face, so the map stays about neutral.
    tint = np.median(s[on, 8:11], axis=0) / (rgb(tone[None])[0] / NEUTRAL)
    row, col = grid(h, w)
    at = np.column_stack((col.ravel() * TEXEL[0], row.ravel() * TEXEL[1]))
    away, k = cKDTree(s[on, 12:14] * (SIDE * TEXEL[0], HEIGHT * TEXEL[1])).query(at, k=3, workers=-1)
    share = 1 / (away + 0.2) ** 2
    move = (off[on][k] * share[..., None]).sum(1) / share.sum(1, keepdims=True)
    move = move.reshape(h, w, 3)
    move += lip_red(row, col)[..., None] * (red - move)
    sheet = freckled(sheet, who.marks if spotted is None else spotted) + move
    colour = np.clip(rgb(sheet.reshape(-1, 3)).reshape(h, w, 3) * tint, 0, 1)
    # Eyes have rows of their own in the same map. Breast and legs come last.
    skin = (row < HEAD) | (row >= EYE_ROWS)
    planes[0, :, :, :3][skin] = encoded(colour)[skin]
    softened(planes[1], row, col)
    if who.iris:
        tinted(planes[0, HEAD * h // HEIGHT : EYE_ROWS * h // HEIGHT], who.iris)
    replaced(path, raw)
    tree = cKDTree(s[:, :3])
    for file, data, v, own in forms:
        t = v[own]
        flat = charted(t)
        change = rgb(off[tree.query(t[:, :3])[1]])
        v[own[flat], 8:11] /= tint
        v[own[~flat], 8:11] *= change[~flat]
        replaced(file, data)


def softened(slopes, row, col):
    """The lines below the corners of the mouth and on the cheeks, less than half as deep."""
    side = np.abs(col - 512)
    mouth = smooth(60, 78, side) * smooth(128, 114, side) * smooth(236, 250, row) * smooth(312, 300, row)
    cheek = smooth(150, 164, side) * smooth(202, 188, side) * smooth(286, 302, row) * smooth(412, 396, row)
    field = slopes[..., :3].astype("f8")
    wide = 14 * slopes.shape[1] / SIDE
    calm = ndimage.gaussian_filter(field, (wide, wide, 0))
    share = 0.6 * np.maximum(mouth, cheek)[..., None]
    slopes[..., :3] = np.clip(field + share * (calm - field), 0, 255).round().astype("u1")


def replaced(path, data):
    """Another woman may share this file."""
    fresh = path.with_name(path.name + ".fresh")
    data.tofile(fresh)
    os.replace(fresh, path)


def main(folder, spotted=None):
    who = woman.known(int(next(Path(folder).glob("english-*.maps")).stem.split("-")[1]))
    if who is None:
        raise ValueError("Only the women of woman.py have this skin")
    paint(folder, who, None if spotted is None else float(spotted))
    for name, value in measured(folder).items():
        print(f"{Path(folder).name:14} {name:6} L {value[0]:.1f}  a {value[1]:.1f}  b {value[2]:.1f}  {typology(value):.0f} degrees")


if __name__ == "__main__":
    main(*sys.argv[1:])
