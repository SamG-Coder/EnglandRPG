"""Paint living skin and eyes into the exterior's own atlas.

The generator gives a smooth tint per vertex and a quiet modulation map. This
keeps both, reads the pigment they describe, and lays it down again at the
scales that a close view shows. Everything random is a function of the rest
position in millimetres, so charts meet without a seam and a second run gives
the same bytes.
"""

import struct
from typing import NamedTuple

import numpy as np
from exterior import EYES, HAIR, HEIGHT, SIDE, SKIN, atlas, read, village
from eyes import eye_paint, lining
from grain import (
    ASKEW,
    BLOOD,
    EYE_ROWS,
    HANDS,
    HEAD,
    MELANIN,
    bell,
    blurred,
    encoded,
    lay,
    linear,
    meshed,
    noise,
    smooth,
    spots,
    spread,
    stirred,
    strewn,
    words,
)
from mesh import unit
from scipy import ndimage
from scipy.interpolate import CubicSpline
from scipy.spatial import Delaunay, cKDTree

# Undo the three densities: melanin, blood and a neutral shade.
UNMIX = np.linalg.inv(np.column_stack((MELANIN, BLOOD, np.ones(3)))).astype("f4")
GREEN = np.array([MELANIN[1], BLOOD[1], 1.0], "f4")
# Folds that years press into a face, as columns beside the middle and rows
# of the head chart, with their depth and width in millimetres. The first runs
# from the nose past the mouth, then come one below its corner, one between
# the brows, one over the cheek, the fan beside the eye and one below it.
FOLDS = (
    (((68, 380), (88, 354), (110, 320), (123, 288), (125, 262)), 0.95, 2.4),
    (((90, 298), (99, 279), (102, 252)), 0.45, 1.6),
    (((15, 546), (20, 570), (17, 600)), 0.36, 0.75),
    (((172, 392), (181, 348), (176, 306)), 0.22, 1.4),
    (((210, 504), (238, 524), (272, 556)), 0.24, 0.6),
    (((212, 499), (244, 508), (286, 526)), 0.32, 0.6),
    (((212, 494), (246, 490), (290, 488)), 0.34, 0.6),
    (((210, 488), (240, 472), (280, 450)), 0.28, 0.6),
    (((205, 482), (228, 458), (256, 424)), 0.20, 0.6),
    (((84, 446), (137, 424), (196, 440)), 0.20, 0.8),
)
# Lines right across the brow and the neck.
FURROWS = (
    (((-118, 588), (-60, 597), (0, 590), (66, 596), (112, 586)), 0.30, 0.75),
    (((-136, 610), (-64, 621), (4, 614), (70, 622), (140, 608)), 0.42, 0.8),
    (((-140, 637), (-70, 646), (0, 640), (62, 648), (134, 634)), 0.40, 0.8),
    (((-120, 668), (-50, 674), (10, 670), (74, 676), (126, 664)), 0.30, 0.8),
    (((-230, 168), (-110, 150), (0, 144), (120, 152), (240, 172)), 0.34, 1.2),
    (((-220, 104), (-100, 90), (0, 86), (104, 92), (214, 108)), 0.28, 1.2),
)
# Millimetres of one column and one row on the face.
TEXEL = np.array((0.52, 0.345))
# Veins on the back of a hand as columns and rows of its chart. They rise
# between the knuckles, meet in an arch and leave at the wrist. The chart of
# the other hand is the mirror image.
VEINS = (
    ((772, 470), (768, 545), (779, 630), (803, 705), (820, 800), (814, 925)),
    ((846, 460), (850, 540), (842, 620), (826, 672), (803, 705)),
    ((904, 470), (908, 550), (899, 640), (888, 700), (872, 830), (868, 925)),
    ((842, 620), (868, 655), (888, 700)),
    ((706, 590), (722, 680), (742, 770), (752, 850), (748, 925)),
    ((779, 630), (754, 696), (742, 770)),
)


def masks(row, col):
    """Landmarks of the head chart. They match headGrain in skin_surface.glsl."""
    side = np.abs(col - 512)
    nose = bell(side, 46) * smooth(338, 372, row) * (1 - smooth(440, 530, row))
    wing = bell(side - 58, 20) * bell(row - 385, 24)
    return dict(
        nose=np.maximum(nose, 0.9 * wing),
        cheek=bell(side - 150, 80) * bell(row - 405, 62),
        brow=bell(side, 230) * smooth(545, 600, row) * (1 - smooth(740, 900, row)),
        lid=bell(side - 137, 84) * bell(row - 500, 40),
        ear=bell(side - 440, 55) * bell(row - 495, 85),
        mouth=bell(side, 105) * bell(row - 309, 38),
        front=1 - smooth(330, 420, side),
    )


def roots(path):
    """Where every hair leaves the skin, in rest millimetres."""
    found = []
    for layer, v, t in read(path):
        if layer == HAIR:
            start = np.unique(t[::2, 0] // 2)
            linked = np.zeros(len(v) // 2 + 2, bool)
            linked[start + 1] = True
            found.append(v[2 * start[~linked[start]], :3] * 1000)
    return np.concatenate(found)


def furrow(row, col, path, sigma, reach):
    """Depth profile of one line in the chart. path gives its row by column."""
    d = (row - path(col)) / sigma
    return np.exp(-0.5 * d * d) * smooth(0, reach[2], col - reach[0]) * smooth(
        0, reach[2], reach[1] - col
    )


def wander(x, size, salt):
    """The same noise along one line."""
    p = np.zeros((x.size, 3), "f4")
    p[:, 0] = x.ravel()
    return noise(p, size, salt).reshape(x.shape)


def head_relief(row, col, seed):
    """Fine expression lines in millimetres of depth, broken along their run."""
    h = np.zeros_like(row)
    # Every course is a function of the column alone.
    row, col = row[:, :1], col[:1]
    # The brow. Three uneven lines, none of them straight or continuous.
    for k, (base, left, right, deep) in enumerate(
        ((628, 345, 640, 0.026), (661, 322, 706, 0.038), (698, 360, 668, 0.030))
    ):

        def path(c, k=k, base=base):
            bend = 5.0 * np.cos((c - 512) / 92.0) + 3.4 * wander(c, 74, seed + 11 * k)
            return base + bend + 1.1 * wander(c, 17, seed + 3 + 11 * k)

        run = np.clip(0.42 + 0.62 * wander(col, 38, seed + 5 + 11 * k), 0, 1.2)
        h -= deep * run * furrow(row, col, path, 1.5, (left, right, 80))
        h -= 1.8 * deep * run * furrow(row, col, path, 5.5, (left, right, 80))
    # Beside the eyes and under them.
    side = np.abs(col - 512)
    for s in (-1, 1):
        half = np.sign(col - 512) == s
        fan = (-0.62, 0.022), (-0.20, 0.036), (0.13, 0.034), (0.52, 0.020)
        for k, (rise, deep) in enumerate(fan):

            def path(c, k=k, rise=rise, s=s):
                x = np.abs(c - 512) - 218
                return 494 + rise * x * (1 + 0.004 * x) + 1.4 * wander(c, 15, seed + 70 + k + 9 * s)

            line = np.exp(-0.5 * np.square((row - path(col)) / 1.05))
            h -= half * deep * line * smooth(214, 228, side) * (1 - smooth(238, 262 - 5 * k, side))
        for k, (base, deep) in enumerate(((458, 0.020), (449, 0.026), (438, 0.016))):

            def path(c, k=k, base=base, s=s):
                x = (np.abs(c - 512) - 137) / 70
                return base + 9 * x * x + 1.2 * wander(c, 19, seed + 90 + k + 9 * s)

            line = np.exp(-0.5 * np.square((row - path(col)) / 1.1))
            h -= half * deep * line * smooth(74, 96, side) * (1 - smooth(176, 206, side))
    return h


def aged_relief(row, col, seed, years, brow=1.0):
    """What years and weather add to a head, in millimetres of depth. The two
    halves of a face never fold alike, and no line is as deep all along. brow
    is the share of the lines on and between the brows."""
    h = 2.4 * years * head_relief(row, col, seed)
    rng = np.random.default_rng(seed + 401)
    lines = [(side, *fold) for fold in FOLDS for side in (-1, 1)]
    lines += [(1, *furrow) for furrow in FURROWS]
    lines = [(s, p, d * brow if p[0][1] > 540 else d, w) for s, p, d, w in lines]
    for side, points, deep, wide in lines:
        way = np.array(points, float) + rng.normal(0, (2.5, 3.0), (len(points), 2))
        t = np.linspace(0, 1, 1200)
        way = CubicSpline(np.linspace(0, 1, len(points)), way * (side, 1) + (512, 0))(t)
        run = np.column_stack((way * TEXEL, 0 * t)).astype("f4")
        step = np.linalg.norm(np.gradient(run, axis=0), axis=1)
        salt = int(rng.integers(1 << 20))
        way += 0.7 * np.column_stack([noise(run, 14, salt + k) for k in (0, 1)]) / TEXEL
        full = smooth(0, 0.35, t) * smooth(0, 0.45, 1 - t) * rng.uniform(0.6, 1.15)
        full *= np.clip(0.85 + 0.40 * noise(run, 19, salt + 2), 0.2, 1.3)
        # Soft dents all along the way join into a furrow without an edge,
        # however it bends.
        lo = np.maximum(np.floor(way.min(0) - 9 * wide / TEXEL), 0).astype(int)
        hi = np.ceil(way.max(0) + 9 * wide / TEXEL).astype(int)
        box = np.s_[lo[1] : hi[1], lo[0] : hi[0]]
        laid = np.zeros(h[box].shape)
        cell, part = np.divmod(way - lo, 1)
        x, y = cell.astype(int).T
        for right, up in ((0, 0), (0, 1), (1, 0), (1, 1)):
            share = np.abs(1 - right - part[:, 0]) * np.abs(1 - up - part[:, 1])
            np.add.at(laid, (y + up, x + right), full * step * share / TEXEL.prod())
        for share, size in ((1.0, wide), (0.6, 3.2 * wide)):
            dent = ndimage.gaussian_filter(laid, size / np.sqrt(2) / TEXEL[::-1])
            h[box] -= (years * deep * share * size * np.sqrt(np.pi) * dent).astype("f4")
    return h


def brow_lines(row, col):
    """Where the generator rules straight lines across the brow."""
    band = smooth(614, 632, row) * (1 - smooth(706, 724, row))
    return band * (1 - smooth(190, 250, np.abs(col - 512)))


def dark_folds(row, col):
    """Where something dark is a fold or a nostril and not a freckle."""
    side = np.abs(col - 512)
    lid = 1 - smooth(84, 104, np.abs(side - 137))
    above = lid * smooth(504, 512, row) * (1 - smooth(556, 566, row))
    below = lid * smooth(454, 460, row) * (1 - smooth(482, 488, row))
    mouth = (1 - smooth(11, 18, np.abs(row - 309))) * (1 - smooth(130, 165, side))
    nostril = (1 - smooth(11, 17, np.abs(row - 370))) * (1 - smooth(24, 34, np.abs(side - 50)))
    return np.maximum.reduce((above, below, mouth, nostril))


def unruled(field, amount):
    """Take out what runs along the rows of the chart and leave the grain."""
    along = ndimage.gaussian_filter1d(field, 5, axis=1)
    return field - along * amount.reshape(amount.shape + (1,) * (field.ndim - 2))


def mottling(p, seed):
    """Broad unevenness of blood and melanin, and how lively it is at each
    place. Calm and flushed areas alternate over a few centimetres."""
    p = strewn(p, seed + 26)
    lively = 0.25 + 1.3 * smooth(-1.7, 1.7, noise(p, 24, seed + 25))
    blood = 0.045 * noise(p, 13, seed + 21) + lively * 0.055 * noise(p, 4.6, seed + 22)
    brown = 0.018 * noise(p, 17, seed + 31) + lively * 0.022 * noise(p, 5.2, seed + 32)
    return blood, brown, lively


def skin_paint(field, texels, hair, seed, years=0.0, clear=0.0):
    """New pigment and slopes for every charted texel of skin. years says how
    far age and weather have gone, from 0 as the generator made it to 1, and
    clear how much of what the weather left on a man is missing."""
    inside = np.isfinite(field[..., 0])
    row, col = np.mgrid[0:HEIGHT, 0:SIDE].astype("f4")
    p, n = field[inside][:, :3], field[inside][:, 3:6]
    tint = np.where(inside[..., None], field[..., 6:9], 1).astype("f4")
    old = tint * 2 * linear(texels[:, :, 0, :3])
    density = -np.log(np.clip(old, 0.004, 1)) @ UNMIX.T
    rough = texels[:, :, 0, 3] / np.float32(255)

    # Keep what makes this person's complexion. Drop its fixed grain.
    broad = blurred(density, inside, 5)
    fine = blurred(density[..., 2], inside, 0.8)
    top = np.s_[:HEAD]
    depth = density[top] @ GREEN
    marks = blurred(depth, inside[top], 0.9) - broad[top] @ GREEN - 0.05
    marks *= 1 - dark_folds(row[top], col[top])
    face = np.zeros_like(inside)
    face[250:760, 200:824] = inside[250:760, 200:824]
    centre = np.median(density[face], axis=0)
    r, c = row[inside], col[inside]
    head = r < HEAD
    hand = (r >= EYE_ROWS) & (r < HANDS)
    b = broad[inside]
    k = {name: np.where(head, value, 0) for name, value in masks(r, c).items()}
    if clear:
        # Of the broad stains on a face only the red of the cheeks stays.
        wide = [blurred(broad[top][..., i], inside[top], 16)[inside[top]] for i in range(3)]
        for i, much in enumerate((0.50, 0.20, 0.35)):
            b[head, i] -= clear * much * (wide[i] - centre[i])
            # Nor is the skin round the eyes dark or red after a good night.
            b[head, i] -= clear * 0.5 * k["lid"][head] * (b[head, i] - centre[i])
    m = 0.93 * centre[0] + 0.80 * (1 - 0.30 * clear) * (b[:, 0] - centre[0])
    h = np.where(hand, 0.78, 0.83) * (centre[1] + 0.88 * (b[:, 1] - centre[1]))
    g = centre[2] + 0.085 + 0.85 * (1 - 0.20 * clear) * (b[:, 2] - centre[2])

    # Weather and work. The collar line follows the rest height, so the
    # throat, the chest and the arms agree where their charts meet.
    collar = np.percentile(p[head, 1], 0.5) + 16
    open_air = np.where(hand, 1.0, smooth(collar - 14, collar + 22, p[:, 1]))
    m += open_air * 0.11 * smooth(-0.3, 0.85, n[:, 1]) - 0.14 * (1 - open_air)
    h += 0.05 * open_air * smooth(-0.2, 0.9, n[:, 1])
    m -= 0.10 * k["lid"]
    if clear:
        # Sun and wind redden what stands out of a fair face.
        chin = np.where(head, bell(c - 512, 70) * bell(r - 232, 34), 0)
        h += clear * (0.13 * k["nose"] + 0.11 * k["cheek"] + 0.14 * k["ear"] + 0.05 * k["brow"] + 0.05 * chin)
        m += clear * 0.03 * (k["nose"] + k["cheek"] + 0.8 * k["brow"])

    # Mottling from a few centimetres down to the capillary loops.
    close = head | hand
    blood, brown, lively = mottling(p, seed)
    q, lively = p[close] @ ASKEW.T, lively[close]
    blood[close] += lively * 0.070 * noise(q, 1.9, seed + 23) + 0.055 * noise(q, 0.85, seed + 24)
    brown[close] += lively * 0.026 * noise(q, 2.1, seed + 33) + 0.024 * noise(q, 0.95, seed + 34)
    # Redness comes in blotches, and years of sun in uneven patches above the
    # beard.
    rosy = k["nose"] + 0.7 * k["cheek"] + 0.5 * k["ear"]
    sunned = k["front"] * smooth(400, 470, r) * (1 - 0.7 * k["lid"])
    flush = blood * (1 + 0.7 * rosy + 0.2 * sunned) * (1 - 0.10 * clear)
    # Skin never runs dry of blood. A pale patch would turn olive.
    brown = brown * (1 - 0.1 * clear)
    h *= 1 + np.where(flush < 0, 0.18 * np.tanh(flush / 0.18), flush)
    m += brown * (1 + 1.2 * sunned + 0.5 * rosy)

    # Freckles that the generator placed, with ragged outlines, then others.
    marks = np.clip(marks, 0, 0.8)
    q = p[head]
    shift = np.stack([noise(q, 1.3, seed + 41), noise(q, 1.3, seed + 42)])
    at = np.stack([r[head], c[head]]) + 1.25 * shift
    kept = ndimage.map_coordinates(marks, at, order=1, mode="nearest")
    fair = 1 - 0.35 * clear * (1 - np.clip(1.3 * k["cheek"] + k["nose"], 0, 1)[head])
    m[head] += 2.2 * fair * kept * (1 + 0.25 * noise(q, 0.8, seed + 43))
    share = open_air[close] * np.where(
        head[close],
        0.10 * (1 - 0.4 * clear) + 0.34 * (k["cheek"] + k["nose"] + 0.8 * (1 - 0.4 * clear) * k["brow"])[close],
        0.16 * smooth(0.0, 0.5, np.abs(n[close, 0])),
    )
    q = p[close]
    m[close] += 0.26 * spots(q, 3.1, seed + 51, share, (0.28, 0.75))
    m[close] += 0.30 * (1 + 0.3 * clear) * spots(q, 8.5, seed + 52, 0.42 * share, (0.5, 1.7))

    if years:
        # Broad brown marks where the sun has fallen for decades.
        share = 0.5 * years * open_air[close] * np.where(
            head[close],
            smooth(40, 200, np.abs(c[close] - 512)) * smooth(330, 430, r[close]),
            0.7 * smooth(0.0, 0.5, np.abs(n[close, 0])),
        )
        m[close] += 0.20 * spots(q, 11.0, seed + 55, share, (1.0, 3.2), edge=0.5)
        m[close] += 0.12 * years * open_air[close]

    # Fine red threads beside the nose.
    q = q @ ASKEW.T
    web = np.abs(noise(q, 3.4, seed + 61) + 0.55 * noise(q, 1.5, seed + 62))
    thread = np.exp(-np.square(web / 0.055)) * smooth(0.2, 1.1, noise(q, 7.5, seed + 63))
    h[close] += 0.20 * (1 + 1.6 * years) * thread * (0.9 * k["cheek"] + k["nose"])[close]

    if clear:
        even_lips(r, c, head, p, (m, h, g), seed)
    else:
        lips(density, inside, r, c, head, p, (m, h, g), seed)
    beard(p, r, c, head, hair, (m, h, g), seed, clear)

    # Slopes. Quiet folds of the generator gain depth where work puts it.
    slope = -(texels[:, :, 1, :2].astype("f4") / 127.5 - 1)
    crease = fine - broad[..., 2]
    calm = blurred(broad[top][..., 2], inside[top], 14) - broad[top][..., 2]
    ruled = brow_lines(row[top], col[top])
    slope[top] = unruled(slope[top], ruled)
    if clear:
        # Pores stay, the lines of an older face go.
        calm_face = clear * 0.40 * (1 - bell((col[top] - 512) / 118, 1) * bell((row[top] - 309) / 34, 1))
        for i in range(2):
            slope[top][..., i] -= calm_face * blurred(slope[top][..., i], inside[top], 3.0)
        crease[top] *= 1 - 0.6 * calm_face
        even = np.median(rough[face])
        rough[top] = np.where(inside[top], rough[top] + 0.6 * calm_face * (even - rough[top]), rough[top])
    crease[top] = unruled(crease[top], ruled)
    g[head] += 0.85 * (ruled * calm)[inside[top]]
    wrist = smooth(880, 1000, (r - EYE_ROWS) % 1024)
    gain = np.where(hand, 2.1 - 0.85 * wrist, np.where(head, 1.35 - 0.45 * k["mouth"], 1.25))
    slope = slope[inside] * gain[:, None]
    height = np.zeros(row.shape, "f4")
    height[top] = (1 - 0.7 * clear) * head_relief(row[top], col[top], seed + 100)
    if years:
        # A woman's brow stays calm, or she would scowl.
        folds = aged_relief(row[top], col[top], seed + 100, years, 1 - 0.7 * clear)
        height[top] += folds
        # Less of the sky reaches the bottom of a groove.
        g[head] += np.clip(-folds[inside[top]], 0, 0.3)
    crease = np.clip(crease[inside], 0, 0.5)
    g += np.where(hand, 1.1, np.where(head, 0.8, 1.0)) * crease
    m += np.where(hand, 0.6, 0) * crease
    h += np.where(head, 0.35, 0) * crease
    if hand.any():
        hands(row, col, rough, inside, (r, c, p, hand), (m, h, g), height, slope, seed)
    slope += gradient(field, height, inside)
    lines = np.clip(-height[inside], 0, 0.2)
    m += np.where(head, 0.7, 0.4) * lines
    h += np.where(head, 0.5, 0.1) * lines

    new = np.exp(-(np.outer(m, MELANIN) + np.outer(h, BLOOD) + g[:, None]))
    return inside, np.clip(new, 0.01, 0.78), slope, rough


def lips(density, inside, r, c, head, p, pigment, seed):
    """A vermilion border about a millimetre wide and dry upright folds."""
    m, h, g = pigment
    top = np.s_[:HEAD]
    red = np.zeros(len(r), "f4")
    red[head] = blurred(density[top][..., 1], inside[top], 1.6)[inside[top]]
    around = head & (np.abs(c - 512) < 70)
    skin = np.median(red[around & ((np.abs(r - 254) < 7) | (np.abs(r - 356) < 7))])
    deep = np.percentile(red[around & (np.abs(r - 309) < 12)], 85)
    at = head & (np.abs(c - 512) < 112) & (np.abs(r - 309) < 46)
    share = (red[at] - skin) / max(deep - skin, 0.05) * bell((c[at] - 512) / 104, 1) ** 0.2
    share += 0.035 * noise(p[at], 1.6, seed + 81)
    lip = smooth(0.38, 0.54, share)
    rim = np.exp(-np.square((share - 0.24) / 0.12))
    folds = np.stack([(c[at] - 512) * 0.27, (r[at] - 309) * 0.055, 0 * r[at]], 1)
    fold = noise(folds, 0.85, seed + 82) + 0.6 * noise(folds, 2.1, seed + 83)
    dry = smooth(0.1, 1.5, noise(p[at], 2.3, seed + 84))
    inner = np.exp(-np.square((r[at] - 309) / 5.0))
    new = np.stack(
        (
            1.37 + 0.02 * fold - 0.05 * dry,
            1.08 + 0.045 * fold - 0.09 * dry + 0.18 * inner,
            0.52 + 0.028 * fold - 0.05 * dry + 0.24 * inner,
        )
    )
    for field, value, edge in zip((m, h, g), new, (-0.07, -0.02, -0.035), strict=True):
        old = field[at] + edge * rim
        field[at] = old + (value - old) * lip


def lip_red(r, c):
    """How far a place of the head chart belongs to the lips of a woman."""
    u = np.clip((c - 512) / 124, -1, 1)
    side, y = np.abs(c - 512), r - 309
    # The line between the lips rises by a trace to the corners.
    bow = 1 + 0.13 * np.exp(-np.square((side - 27) / 17)) - 0.10 * np.exp(-np.square(side / 11))
    upper = 20.5 * bow * (1 - u * u) ** 0.85
    lower = 24.5 * (1 - u * u) ** 0.72
    return smooth(-1.6, 2.6, np.minimum(upper - y, y + lower)) * smooth(124, 114, side)


def even_lips(r, c, head, p, pigment, seed):
    """The lips of a woman, whose shape no beard hides. Their red ends in an
    even line that goes to the corners of the mouth."""
    at = head & (np.abs(c - 512) < 128) & (np.abs(r - 309) < 40)
    y = r[at] - 309
    inner = np.exp(-np.square(y / 5.0))
    lip = lip_red(r[at], c[at])
    folds = np.stack([(c[at] - 512) * 0.27, y * 0.055, 0 * y], 1)
    fold = noise(folds, 0.85, seed + 82) + 0.6 * noise(folds, 2.1, seed + 83)
    above = 0.10 * smooth(-2, 3, y)
    new = (1.30 + 0.012 * fold, 1.06 + above + 0.03 * fold + 0.16 * inner, 0.42 + above + 0.016 * fold + 0.20 * inner)
    for field, value in zip(pigment, new, strict=True):
        old = field[at]
        field[at] = old + (value - old) * 0.92 * lip


def beard(p, r, c, head, hair, pigment, seed, clear=0.0):
    """Follicles under the hair, and stubble that fades into the bare skin."""
    m, h, g = pigment
    at = np.flatnonzero(head)
    tree = cKDTree(p[at])
    distance, nearest = tree.query(hair, distance_upper_bound=1.2, workers=-1)
    nearest = nearest[np.isfinite(distance)]
    count = np.zeros(HEAD * SIDE, "f4")
    cell = r[at].astype(int) * SIDE + c[at].astype(int)
    np.add.at(count, cell[nearest], 1)
    count = count.reshape(HEAD, SIDE)
    dots = np.clip(ndimage.gaussian_filter(np.minimum(count, 2), 0.55) * 1.7, 0, 1)
    cover = np.clip(ndimage.gaussian_filter(count, 5) * 9, 0, 1)
    wide = np.clip(ndimage.gaussian_filter(count, 13) * 9, 0, 1)
    dots, cover, wide = (a.ravel()[cell] for a in (dots, cover, wide))
    low = 1 - smooth(395, 440, r[at])
    keys = np.column_stack((cell, cell, cell))
    stubble = stirred(*words(keys, seed + 91), 0).astype("f4") / 2**32
    bristle = low * (stubble < 0.13 * wide * (1 - 0.6 * cover))
    g[at] += 0.20 * dots + low * (0.05 * cover + 0.03 * wide) + 0.20 * bristle
    h[at] -= low * 0.03 * cover
    if clear:
        # Under thick hair little light reaches the scalp.
        # Above the hairline, not on the forehead.
        g[at] += clear * 0.45 * cover * smooth(575, 640, r[at])
        crown = clear * smooth(690, 730, r[at])
        g[at] += 0.22 * crown
        h[at] -= 0.22 * crown


def veins(r, c, p, seed):
    """Rise of the veins on the back of each hand, from 0 to about 1."""
    rng = np.random.default_rng(seed)
    rise = np.zeros(len(r), "f4")
    for chart in (EYE_ROWS, EYE_ROWS + 1024):
        back = np.flatnonzero((r >= chart) & (r < chart + 1024) & (c > 512))
        if not len(back):
            continue
        place = p[back]
        side = 1535 - c[back] if chart == EYE_ROWS else c[back]
        chart_at = cKDTree(np.column_stack((side, r[back] - chart)))
        joints = {}
        for course in VEINS:
            for at in course:
                joints.setdefault(at, at + rng.normal(0, (5.0, 9.0)))
            t = np.linspace(0, 1, 700)
            run = CubicSpline(np.linspace(0, 1, len(course)), [joints[at] for at in course])(t)
            sway = noise((run * (0.37, 0.24)).astype("f4") @ np.eye(2, 3, dtype="f4"), 9, chart)
            run[:, 0] += 3.2 * sway * smooth(0, 0.12, t) * smooth(0, 0.12, 1 - t)
            line = place[chart_at.query(run)[1]]
            line = ndimage.gaussian_filter1d(line, 11, axis=0).astype("f4")
            # Each one sinks and surfaces along its way.
            full = 0.72 + 0.30 * noise(line, 14, rng.integers(1 << 20))
            full = np.clip(full, 0.15, 1.1) * smooth(0, 0.16, t) * rng.uniform(0.75, 1.05)
            away, k = cKDTree(line).query(place, distance_upper_bound=4.5, workers=-1)
            near = np.isfinite(away)
            wide = 1.05 + 0.45 * full[k[near]]
            rise[back[near]] = np.maximum(
                rise[back[near]], full[k[near]] * bell(away[near], wide).astype("f4")
            )
    return rise


def hands(row, col, rough, inside, where, pigment, height, slope, seed):
    """Veins, nails with a pale root and a worn rim, and dirt in the folds."""
    r, c, p, hand = where
    m, h, g = pigment
    block = np.s_[EYE_ROWS:HANDS]
    cover = inside[block]
    dorsal = col[block] > 512  # both charts keep the back of the hand there
    vein = veins(r[hand], c[hand], p[hand], seed + 97)
    raised = np.zeros(cover.shape, "f4")
    raised[cover] = 0.48 * vein
    height[block] += raised
    # Blood below the surface takes the red out of the light, not the blue.
    m[hand] -= 0.05 * vein
    h[hand] -= 0.17 * vein
    g[hand] += 0.12 * vein

    plate = ndimage.gaussian_filter(rough[block], 1.0)
    label, _ = ndimage.label((plate < 0.365) & dorsal & cover)
    solid = np.zeros(cover.shape, bool)
    for k, box in enumerate(ndimage.find_objects(label), 1):
        found = np.argwhere(label[box] == k)
        if len(found) > 60:
            # Marks in the roughness bite into the plate. Its outline is convex.
            grid = np.argwhere(np.ones(label[box].shape, bool))
            solid[box] |= (Delaunay(found).find_simplex(grid) >= 0).reshape(label[box].shape)
    nail = ndimage.gaussian_filter(solid.astype("f4"), 0.8) * cover
    label, _ = ndimage.label(solid)
    q = np.stack([(col[block] * 0.37)[cover], (row[block] * 0.24)[cover], 0 * p[hand][:, 0]], 1)
    ridge = noise(q * (1, 0.06, 1), 0.7, seed + 95)
    tip = np.zeros(cover.shape, "f4")
    root = np.zeros(cover.shape, "f4")
    for k, box in enumerate(ndimage.find_objects(label), 1):
        y, x = np.nonzero(label[box] == k)
        # Fingers point towards the lower rows of the chart.
        t = y / max(y.max(), 1)
        tip[box][y, x] = 1 - smooth(0.10, 0.17, t)
        across = (x / max(x.max(), 1) - 0.5) * 2
        root[box][y, x] = smooth(0.80, 0.86, t + 0.10 * (1 - across * across) - 0.05)
    nail, tip, root = nail[cover], tip[cover], root[cover]
    worn = smooth(-0.4, 1.2, noise(p[hand], 1.7, seed + 96))
    plate_pigment = (
        1.24 + 0.10 * worn + 0.14 * tip - 0.10 * root,
        0.54 - 0.20 * tip - 0.12 * root + 0.010 * ridge,
        0.36 + 0.010 * ridge - 0.05 * root + 0.12 * tip * worn,
    )
    for field, value in zip((m, h, g), plate_pigment, strict=True):
        field[hand] += (value - field[hand]) * nail
    # Soil under the free edge and along the cuticle, in the groove there.
    edge = blurred(ndimage.gaussian_filter((label > 0).astype("f4"), 1.6), cover, 0.6)[cover]
    edge = np.clip(4 * edge * (1 - edge), 0, 1)
    grime = edge**2 * (1 - nail)
    m[hand] += 0.85 * grime * (0.5 + 0.5 * worn)
    g[hand] += 0.42 * grime
    groove = np.zeros(cover.shape, "f4")
    groove[cover] = 0.11 * edge**3
    height[block] -= groove
    # The lowest roughness of all tells the shader that a plate has no pores.
    rough[block][cover] += (0.25 + 0.012 * worn - rough[block][cover]) * nail
    slope[np.flatnonzero(hand)[nail > 0.5]] *= 0.8


def gradient(field, height, inside):
    """Slope of a height in millimetres along the tangents that the shader builds."""
    p = field[..., :3]
    here = p[inside]
    out = []
    for axis in (1, 0):
        ahead, behind = np.roll(p, -1, axis), np.roll(p, 1, axis)
        up, down = np.roll(height, -1, axis), np.roll(height, 1, axis)
        a, b = ahead[inside], behind[inside]
        ok_a, ok_b = np.isfinite(a[:, 0]), np.isfinite(b[:, 0])
        step = np.where(ok_a[:, None], a, here) - np.where(ok_b[:, None], b, here)
        level = height[inside]
        rise = np.where(ok_a, up[inside], level) - np.where(ok_b, down[inside], level)
        out.append((step, rise))
    (du, hu), (dv, hv) = out
    length = np.maximum(np.linalg.norm(du, axis=1), 0.05)
    t = du / length[:, None]
    along = (dv * t).sum(1)
    across = np.maximum(np.linalg.norm(dv - t * along[:, None], axis=1), 0.05)
    gu = hu / length
    gv = (hv - gu * along) / across
    s = np.stack((gu, gv), 1)
    size = np.linalg.norm(s, axis=1, keepdims=True)
    return s * np.minimum(1, 0.7 / np.maximum(size, 1e-6))


def repaint(path, years=0.0, clear=0.0):
    """New paint for the exterior of one HGE2 export. See skin_paint."""
    with path.open("rb") as src:
        seed = struct.unpack("<4sI", src.read(8))[1] % 1_000_003
    texels = atlas(path)
    v, t = next((v, t) for layer, v, t in read(path) if layer == SKIN)
    charted = mapped_faces(v[:, 12:14], t)
    values = np.column_stack((v[:, :3] * 1000, unit(v[:, 4:7]), v[:, 8:11])).astype("f4")
    field = lay(v[:, 12:14], values, t[charted])
    inside, new, slope, rough = skin_paint(field, texels, roots(path), seed, years, clear)

    out = texels.copy()
    tint = field[..., 6:9]
    image = np.ones((HEIGHT, SIDE, 3), "f4") * 0.5
    image[inside] = np.clip(new / np.maximum(2 * tint[inside], 1e-3), 0, 1)
    normal = np.zeros((HEIGHT, SIDE, 3), "f4")
    normal[..., 2] = 1
    lift = 1 / np.sqrt(1 + (slope * slope).sum(1))
    normal[inside] = np.column_stack((-slope * lift[:, None], lift))
    out[:, :, 0, 3] = rough * 255 + 0.5
    done = inside.copy()
    done[HEAD:EYE_ROWS] = True
    edge = spread(image, done)
    normal[edge] = 0, 0, 1
    out[:, :, 0, :3] = encoded(image)
    out[:, :, 1, :3] = np.clip(normal * 127.5 + 128, 0, 255).astype(np.uint8)
    out[HEAD:EYE_ROWS] = eye_paint(texels, seed)
    tint = continued(v, t, charted, inside, new, seed)
    eyes = [(a, f) for layer, a, f in read(path) if layer & EYES]
    rim, films, white = lining(v, t, tint, eyes)
    if clear:
        # The flesh at the inner corners of rested eyes is a light pink.
        rim[:, 6:9] += 0.7 * clear * (np.array((0.62, 0.37, 0.30), "f4") - rim[:, 6:9])
    return Paint(out, tint, parts(v, t, charted), rim, films, white)


class Paint(NamedTuple):
    """Everything that a fitting takes from here."""

    texels: np.ndarray  # pigment and roughness, tangent normal, as in the export
    tint: np.ndarray  # pigment of each vertex where no chart covers the skin
    part: np.ndarray  # 0 body, 1 hand or foot, 2 head
    rim: np.ndarray  # rest position, normal, pigment, roughness, height of the lid lining, part 3
    films: list  # rest position, normal and chart of the film over the white, for each eye
    white: np.ndarray | None  # rest position of both whites

    def bare(self, vertices, rest, keep):
        """Village vertices for the skin that has no chart. They carry their
        rest position, so that the shader can place its pores."""
        v = vertices.copy()
        v[:, 8:11] = self.tint[keep]
        v[:, 12:14] = packed(rest[keep, :3] * 1000, self.part[keep])
        return v

    def lids(self, vertices, rest):
        """The lid lining in place, and an even film over the white."""
        rim, over = rest[:, 3] == 255, rest[:, 3] == 5
        if (rest[:, 3] == 6).any():
            vertices[:, :3] = village(self.white)
        if rim.any():
            place, normal, pigment, rough, high = np.split(self.rim, (3, 6, 9, 10), axis=1)
            vertices[rim, :3], vertices[rim, 4:7] = village(place), village(normal)
            vertices[rim, 8:11] = pigment
            vertices[rim, 3] = rough[:, 0]
            vertices[rim, 12:14] = packed(place * 1000, np.full(rim.sum(), 3))
            # The drier a lid, the more it reflects. The shader also reads
            # the height over the globe from this ramp, from -0.6 to 1 mm.
            vertices[rim, 7] = 0.022 + 0.025 * np.clip((high[:, 0] + 0.6) / 1.6, 0, 1)
        for taut in self.films:
            k = np.flatnonzero(over & (rest[:, 0] * taut[0, 0] > 0))
            if len(k):
                vertices[k, :3], vertices[k, 4:7] = village(taut[:, :3]), village(taut[:, 3:6])
                vertices[k, 12:14] = taut[:, 6:]


def packed(mm, part):
    """48 bits in two whole floats. X and Y take 16 bits each in steps of
    1/32 mm, Z takes 14 in steps of 1/16 mm, the part of the body takes 2."""
    x, y = (np.clip(np.round((mm[:, k] + s) * 32), 0, 65535) for k, s in ((0, 1024), (1, 64)))
    z = np.clip(np.round((mm[:, 2] + 512) * 16), 0, 16383)
    x, y, z = (a.astype(np.int64) for a in (x, y, z))
    return np.column_stack((x + ((y & 255) << 16), z + (part << 14) + ((y >> 8) << 16)))


def parts(v, t, charted):
    """Uncharted skin belongs to the part of the nearest chart."""
    known = np.unique(t[charted])
    row = v[known, 13] * HEIGHT
    part = np.where(row < HEAD, 2, np.where(row < 4608, 1, 0))
    _, nearest = cKDTree(v[known, :3]).query(v[:, :3], workers=-1)
    return part[nearest]


def mapped_faces(uv, t):
    st = uv[t]
    du, dv = st[:, 1] - st[:, 0], st[:, 2] - st[:, 0]
    return (st[:, :, 0] >= 0).all(1) & (du[:, 0] * dv[:, 1] > du[:, 1] * dv[:, 0])


def continued(v, t, charted, inside, new, seed):
    """Colour of every vertex as it looks beside its chart. Between charts the
    generator's own tint is kept, shifted to agree along each border."""
    painted = np.zeros((*inside.shape, 3), "f4")
    painted[inside] = np.log(new)
    calm = blurred(painted, inside, 2.5)
    known = np.unique(t[charted])
    # Weld by position. Both copies of a border vertex share one value.
    _, weld = np.unique(np.round(v[:, :3] * 1e6).astype(np.int64), axis=0, return_inverse=True)
    weld = weld.ravel()
    size = weld.max() + 1
    at = (v[known, 12:14] * (SIDE, HEIGHT) - 0.5).round().astype(int)
    at = np.clip(at, 0, (SIDE - 1, HEIGHT - 1))
    count = np.bincount(weld[known], minlength=size)
    shift = calm[at[:, 1], at[:, 0]] - np.log(np.clip(v[known, 8:11], 0.01, 1))
    value = np.column_stack([np.bincount(weld[known], a, minlength=size) for a in shift.T])
    value /= np.maximum(count, 1)[:, None]
    free = count == 0
    place = np.zeros((size, 3))
    place[weld] = v[:, :3] * 1000
    distance, nearest = cKDTree(place[~free]).query(place[free], workers=-1)
    value[free] = value[~free][nearest]
    # Relax towards a membrane between the charts around each gap.
    link, linked = meshed(weld[t[~charted]], size)
    free &= linked
    for _ in range(120):
        value[free] = (link @ value)[free]
    # The broader mottling of the charts, once clear of their border.
    away = np.zeros(size)
    away[count == 0] = distance
    blood, brown, _ = mottling(place.astype("f4"), seed)
    mottle = np.outer(brown, MELANIN) + np.outer(0.5 * blood, BLOOD)
    value -= mottle * smooth(1, 7, away)[:, None]
    return np.clip(v[:, 8:11] * np.exp(value[weld]), 0.01, 0.78).astype("f4")
