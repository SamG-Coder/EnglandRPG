"""A separate open-ankle hose with a high point on each thigh.

Fit on the bias over the prepared skin and the actual linen. Local X is
reflected so both patterns run from the calf seam towards the inner knee.
"""

import numpy as np
from mesh import write_item

from . import creases, fit, wear
from .cord import line
from .finish import closed_panel
from .panels import Pattern, ramp
from .textile import wool
from .weave import Weave

RINGS = 100
COLUMNS = 96
POINT = 51
BEHIND = 92  # where a second point holds the seat
DYE = [0.163, 0.101, 0.064]
GREY = [0.089, 0.081, 0.070]
#: The two legs of a nobleman: scarlet dyed with kermes, and a deep blue.
SCARLET = [0.500, 0.027, 0.031]
AZURE = [0.034, 0.080, 0.215]
FINE = "fine-twill"  # one swatch for all fine wool on a man


def leg_section(skin, linen, levels, theta, h, loose=1.0):
    centre = np.column_stack(
        (
            np.interp(levels, [80, 160, 320, 490, 650, 900], [86, 92, 94, 84, 96, 94]),
            np.interp(levels, [80, 180, 320, 490, 650, 900], [7, 21, 31, -6, -3, 0]),
        )
    )
    # At the braies hem the support changes from skin to the loose linen
    # cuff. Carry the ease down the thigh so there is no abrupt ridge.
    knee = 482.0 + 0.414 * h
    cuff = linen[:, 2].min()
    free = 0.2 + 0.8 * loose
    gap = 2.6 + 2.7 * loose + 3.15 * free * ramp(levels, cuff - 95.0, cuff - 18.0)
    gap += 2.9 * np.exp(-(((levels - 167.0 - 0.13 * h) / 65.0) ** 2))
    gap += 3.6 * np.exp(-(((levels - knee) / 58.0) ** 2)) * (0.6 + 0.4 * loose)
    direction = np.column_stack((-np.sin(theta), np.cos(theta)))
    cloud = np.vstack([skin, linen])
    field = fit.ring_field(cloud, levels, centre, direction, gap)
    delta = field - centre[:, None]
    radius = np.linalg.norm(delta, axis=-1)
    # Spread a small amount of the extra circumference over the transition.
    # Close cloth is stretched over the edge below it and falls in sooner.
    for _ in range(25):
        wider = np.vstack([radius[1:], radius[-1:]]) - (1.95 + 1.2 * (1.0 - loose))
        radius = np.maximum(wider, radius)
    # Never within the thigh itself, where it grows wider all at once.
    radius = np.maximum(fit.soften(radius, 8), np.linalg.norm(delta, axis=-1) - 1.2)
    return centre[:, None] + radius[..., None] * direction


def cut(skin, linen, sign, h, *, full=False, high=False, loose=1.0):
    skin = skin[
        (skin[:, 0] * sign > 0)
        & (skin[:, 0] * sign < 191)
        & (skin[:, 2] < (815.0 if high else 770.0) + 0.7 * h)
    ]
    linen = linen[(linen[:, 0] * sign > 0) & (linen[:, 2] < 925.0 + 0.69 * h)]
    skin = skin * [sign, 1, 1]
    linen = linen * [sign, 1, 1]
    a = np.arange(COLUMNS) * (2 * np.pi / COLUMNS)
    t = np.linspace(0.0, 1.0, RINGS + 1)[:, None]
    d = 1.0 - np.cos(a - a[POINT])
    base = 101.0 + 0.065 * h + 4.5 * np.cos(a + 1.0)
    top = (
        736.0 + 0.55 * h - 85.0 * ramp(np.sin(a), 0.32, 1.0) + 163.0 * np.exp(-5.7 * d)
    )
    if high:
        # A short coat leaves the thigh bare to the hip, so the hose go up there.
        top = 798.0 + 0.55 * h - 24.0 * ramp(np.sin(a), 0.32, 1.0) + 92.0 * np.exp(-5.7 * d)
    # The back goes up over the seat, else its edge stands off below it.
    top += (140.0 if not high else 78.0) * np.exp(-1.7 * (1.0 - np.cos(a - a[BEHIND])))
    z = base + t * (615.0 + 0.5 * h - base) + (top - 615.0 - 0.5 * h) * t**3
    levels = np.arange(z.min() - 4.0, z.max() + 8.0, 4.0)
    rings = leg_section(skin, linen, levels, a, h, loose)
    xy = fit.interpolate(rings, levels, z)
    # Small folds follow the ankle and hollow behind the knee. The seam
    # is a low physical welt along the back, not an albedo stripe.
    ankle = np.exp(-(((z - 154.0 - 0.09 * h) / 57.0) ** 2))
    knee = np.exp(-(((z - 471.0 - 0.414 * h) / 44.0) ** 2)) * ramp(np.cos(a), -0.5, 0.8)
    bias = (
        0.343 * z
        + 1.75 * np.sin(a + 0.027 * z)
        + 0.53 * np.sin(4 * a - 0.04 * z)
        + 0.75 * sign
    )
    fold = (ankle + 1.24 * knee) * (
        0.83 * np.sin(bias) + 0.55 * np.sin(0.62 * bias + np.sin(2 * a))
    )
    fold += creases.hose(a, z, sign, h)
    fold *= 0.45 + 0.55 * loose
    if full:
        # Spare lengths of bias-cut wool gather above the lacing and
        # below the kneecap. Keep the inner thigh clear of the other leg.
        fold += creases.bank(
            a,
            z - 0.414 * h + 5.0 * sign,
            [
                (205.0, 3.83, 1.20, 12.0, 6.6, 4.2),
                (217.0, 2.65, 0.84, -21.0, 6.3, 3.9),
                (239.0, 4.96, 1.35, -12.0, 7.0, 3.1),
                (371.0, 2.71, 0.92, 28.0, 9.3, 3.8),
                (410.0, 4.02, 1.19, -15.0, 8.0, 5.3),
                (453.0, 3.09, 1.07, -27.0, 10.5, 4.4),
                (472.0, 5.42, 0.83, 29.0, 8.0, 5.7),
            ],
        )
    fold += 0.37 * np.sin(13 * a + 0.023 * z) + 0.33 * np.sin(7 * a - 0.04 * z)
    fold += 1.5 * np.exp(-350.0 * (1.0 - np.cos(a)))
    fold += 1.3 * np.exp(-(((z - base - 3.0) / 3.4) ** 2)) + 1.2 * np.exp(
        -(((top - z - 5.0) / 4.0) ** 2)
    )
    xy += np.column_stack((-np.sin(a), np.cos(a))) * fold[..., None]
    # Leave a narrow gap where the two inner thighs pass one another.
    xy[..., 0] = np.maximum(xy[..., 0], 2.9)
    xy[..., 0] *= sign
    points = np.dstack([xy, z])
    points = np.concatenate((points, points[:, :1]), axis=1)
    pattern = Pattern()
    pattern.add(fit.studio(points), 1.0, 1.0, reverse=sign < 0)
    pattern.cloth[0].st = fit.grain(points, np.pi * 0.25)
    return pattern.sew()


def points_to_girdle(p, linen, sign, weave, face=1.0):
    """Tied points from the head of each hose to the breech girdle, in front or
    (`face` -1) behind."""
    linen = linen * [1.0, face, 1.0]
    p = p * [1.0, 1.0, face]
    edge = linen[(linen[:, 1] < -80) & (abs(linen[:, 0] - p[0]) < 6.0)]
    height = edge[:, 2].max() - 7.0

    def front(x, z):
        patch = linen[(abs(linen[:, 0] - x) < 10) & (abs(linen[:, 2] - z) < 7)]
        return -patch[:, 1].min()

    def there(route):
        return np.asarray(route, float) * [1.0, 1.0, face]

    tint = np.array([0.361, 0.265, 0.146])
    for j in [-1, 1]:
        x = p[0] + j * 4.1
        route = [p + [j * 4.0, -7.0, -0.6], p + [j * 4.5, -4.0, 2.5]]
        for z in np.linspace(p[1] + 3.0, height, 10):
            route.append([x + sign * (z - p[1]) * 0.029, z, front(x, z) + 5.8])
        route = there(route)
        yield weave.lace(line(route, 1.35, tint), route, [0.36 * sign, 0.0, face], 1.35)
    phi = np.linspace(0, 2 * np.pi, 18)
    for z, y in [(p[1] - 6.0, p[2] + 1.0), (height, front(p[0], height) + 5.8)]:
        loop = np.column_stack(
            (
                5.7 * np.cos(phi) + p[0],
                3.4 * np.sin(phi) + z,
                y + 0.78 * np.sin(2 * phi),
            )
        )
        yield from weave.fixed([line(there(loop), 1.0, tint * 1.23, False)])


def make(folder, skin, linen, sign, h, dye=DYE, *, grey=False, fine=False, loose=1.0):
    """`fine` hose are longer, of a better cloth, and brushed by a servant. How
    loose they sit: 1 as wool that has been worn for long, 0 like a second skin."""
    pattern = cut(skin, linen, sign, h, full=grey, high=fine, loose=loose)
    piece = pattern.cloth[0]
    points = pattern.base
    height = points[:, 1]
    # Allow ease over the kneecap but keep the back seam close. The two
    # sides of the hollow approach one another as the shin swings back.
    joint = height - 485.0 - h * 0.414
    travel = (3.6 + 1.7 * np.exp(-((joint / 61.0) ** 2))) * (0.6 + 0.4 * loose)
    rear = ramp(-points[:, 2], 9.0, 43.0) * ramp(abs(joint), 120.0, 48.0)
    travel *= 1.0 - 0.79 * rear
    travel *= ramp(abs(points[:, 0]), 2.8, 16.0)
    travel[piece.nodes[0]] = 0.0
    for held in (POINT, BEHIND):
        travel[piece.nodes[-2:, held - 3 : held + 4]] = 0.0
    clearance = np.minimum(travel * 0.27, 1.6)
    weave = Weave(pattern, points, travel, clearance, row_step=4, col_step=4)

    def layers():
        yield from weave.panel(
            0, closed_panel(piece, points, 3, GREY if grey else dye), 3
        )
        yield from points_to_girdle(points[piece.nodes[-1, POINT]], linen, sign, weave)
        yield from points_to_girdle(points[piece.nodes[-1, BEHIND]], linen, sign, weave, -1.0)

    slot = "hose-left" if sign > 0 else "hose-right"
    name = ("grey-wool-" if grey else "fine-" if fine else "wool-") + slot
    marks = wear.tended(wear.hose, 0.3) if fine else wear.hose
    item = write_item(folder, slot, name, wear.marked(layers(), marks, h))
    weave.write(folder / (name + ".cloth"), item["vertices"])
    swatch = "grey-twill" if grey else FINE if fine else "brown-twill"
    target = folder / (swatch + ".maps")
    if not target.exists():
        wool(target, seed=739 if grey else 853)
    return dict(item, fabric="wool", swatch=swatch)
