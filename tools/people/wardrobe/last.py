"""A soft, low-heeled leather last around the foot and the selected hose.

The turned upper has one seam on the medial side. Keep that landmark
through resampling so the lace opening never spirals into the shin.
"""

import numpy as np

from . import fit
from .panels import Pattern, ramp

SOLES = -20.5
LEATHER = 5.7
BOTTOM = SOLES + LEATHER
TOP = 194.0
ROWS = 84
WIDTH = 144
JOIN = 52
THROAT = 13
HOLES = np.array([18, 25, 32, 39, 46, 54, 61, 68, 75, 81])


def spring(y):
    """Rounded toe, some lift through the waist and no built heel."""
    return (
        9.8 * ramp(-y, 187.0, 236.0)
        + 1.8 * ramp(y, 42.0, 81.0)
        + 2.1 * np.exp(-(((y + 70.0) / 42.0) ** 2))
    )


POINT = 41.0  # by which a pointed shoe is longer than a plain one
LOW = 66.0  # and by which it is lower at the ankle


def toe(z, point=0.0):
    """Allow room beyond the longest toe. Round the tip very slightly. A point
    is stuffed and stands out before the toes."""
    level = [-15.0, -8.0, 2.0, 14.0, 26.0, 36.0, 52.0, 75.0, 89.0]
    tip = np.interp(
        z, level, [214.0, 217.4, 217.2, 213.0, 193.0, 159.0, 102.0, 50.0, 22.0]
    )
    radius = np.interp(z, level, [17.0, 17.5, 18.0, 19.5, 23.0, 30.0, 30.0, 19.0, 10.0])
    x = np.interp(z, level, [77.0, 78.0, 77.0, 77.0, 80.0, 86.0, 91.0, 89.0, 87.0])
    if point:
        low = float(ramp(z, 34.0, 12.0))
        tip, radius = tip + point * low, radius + (5.5 - radius) * low
    a = np.linspace(-1.15, 1.15, 18)
    return np.column_stack((x + radius * np.sin(a), -tip + radius * (1.0 - np.cos(a))))


def last(foot, levels, *, close=False, point=0.0):
    # Tangent half planes intersect the measured cross-sections of the
    # last. Extra space at the open top accommodates the wool underlayer.
    a = np.arange(128) * np.pi / 64
    direction = np.stack((-np.cos(a), -np.sin(a)), axis=1)
    t = np.arange(768) * np.pi / 384
    rays = np.stack((-np.cos(t), -np.sin(t)), axis=1)
    denom = np.maximum(rays @ direction.T, 1.0e-6)
    origin = np.array([89.0, -12.0])
    rings = []
    for z in levels:
        low, high = max(0.0, z) - 7.0, max(z + 7.0, 17.0)
        if z < 8.0:
            low = -30.0
        cloud = foot[(foot[:, 2] >= low) & (foot[:, 2] < high), :2]
        if not len(cloud):
            raise ValueError("Incomplete boot last")
        if z < 80.0:
            cloud = np.vstack([cloud, toe(z, point)])
        space = 5.5 + 2.7 * ramp(z, 45.0, 129.0) + 2.4 * ramp(z, 142.0, 189.0)
        if close:
            # Keep clearance where the lacing passes behind the facing.
            outside = ramp(direction[:, 0], -0.94, -0.62)
            space -= (1.1 + 2.0 * outside) * ramp(z, 114.0, 165.0)
        # The unlined quarters narrow a little as the vamp returns under
        # the foot. Leave room for a facing at the inner ankle.
        space = space + 2.4 * ramp(direction[:, 0], -0.5, -0.98) * ramp(z, 10.0, 35.0)
        limits = ((cloud - origin) @ direction.T).max(0) + space
        if min(limits) <= 0.0:
            raise ValueError("Ankle outside last")
        r = (limits / denom).min(1)
        rings.append(fit.soften(r, 6, loop=True))
    field = np.array(rings)
    # Distribute the instep and toe curvature down the vamp.
    for _ in range(9):
        field[:-1] = np.maximum(field[:-1], field[1:] - 1.85)
    smooth = fit.soften(field, 5)
    field = fit.soften(np.maximum(smooth, field - 0.82), 2)
    return origin + field[..., None] * rays


def around(outline, width, opening):
    edge = np.vstack([outline, outline[:1]])
    u = fit.arc_distance(edge, 0)
    # Reserve a consistent facing width on both sides of the opening.
    sample = np.interp(
        np.arange(width + 1),
        [0, 6, width - 6, width],
        [opening, 24.0, u[-1] - 24.0, u[-1] - opening],
    )
    return np.column_stack([np.interp(sample, u, x) for x in edge.T])


def cut(skin, under, sign, *, short=False, point=0.0):
    p = np.vstack([skin, under])
    p = p[(p[:, 0] * sign > 0) & (p[:, 2] < TOP + 20.0)] * [sign, 1, 1]
    levels = np.linspace(BOTTOM, TOP, ROWS + 1)
    if short:
        # A shorter ankle extension, with the same seam at the instep.
        # Keep the last, foot roll and articulation of the sole unchanged.
        levels[JOIN:] -= np.linspace(0.0, LOW if point else 21.0, ROWS + 1 - JOIN)
    rings = last(p, levels, close=short, point=point)
    gap = 0.036 + 1.65 * ramp(np.arange(len(levels)), THROAT, THROAT + 12)
    xy = np.array([around(r, WIDTH, g) for r, g in zip(rings, gap, strict=True)])
    # Join the seam below the lacing. Avoid welding the separated quarters.
    xy[: THROAT + 1, 0] = xy[: THROAT + 1, -1] = (
        xy[: THROAT + 1, 0] + xy[: THROAT + 1, -1]
    ) * 0.5
    level = levels[:, None]
    x, y = np.moveaxis(xy, -1, 0)
    z = level + spring(y) * (1.0 - ramp(level, -15.0, 14.0))
    a = np.arctan2(y - 9.0, x - 89.0)
    far = ramp(x, 42.0, 75.0)
    z += ramp(level, min(147.0, levels[-1] - 25.0), levels[-1]) * (
        2.9 * np.sin(a - 0.3) + 3.7 * np.cos(2.0 * a + 1.4)
    )
    cuff = np.exp(-(((level - levels[JOIN]) / 2.65) ** 2))
    grain = 0.35 * np.sin(0.082 * y + 0.31 * x + z * 0.09) * ramp(level, -7.0, 17.0)
    crease = (
        1.95
        * np.sin(0.275 * z + 0.094 * x + 0.019 * y)
        * np.exp(-(((z - 99.0) / 34.0) ** 2))
    )
    crease += (
        1.2
        * np.sin(0.193 * z - 0.05 * y + 0.3 * sign)
        * np.exp(-(((z - 133.0) / 35.0) ** 2))
    )
    if short:
        hinge = z + 12.0 * np.cos(a + 0.12 * sign) - 3.4 * np.sin(a * 3.0)
        crease += 1.65 * np.exp(-(((hinge - 88.0) / 6.5) ** 2))
        crease += 1.08 * np.exp(-(((hinge - 145.0) / 5.4) ** 2))
    if point:
        # It is cut close and new, so it has hardly any folds.
        crease *= 0.3
    # Carry the ridges around the quarters, not across the change
    # of direction at the hinge of the ankle.
    instep = ramp(-y, 30.0, 63.0) * (1.0 - ramp(z, 76.0, 112.0))
    ripple = (far * crease + grain) * (1.0 - 0.72 * instep) + 0.84 * cuff
    x += np.cos(a) * ripple
    y += np.sin(a) * ripple
    # Compression over the ball of the foot. A pair of short broken creases
    # along the flex line, strongest on top and dissipating on the flanks.
    toe = -y + 0.15 * (x - 85.0) + 4.0 * np.sin(0.066 * x + sign)
    bend = np.exp(-(((x - 91.0) / 47.0) ** 4)) * ramp(z, 16.0, 37.0)
    for shift, height, width in [
        (111.0, 1.8, 4.6),
        (122.0, -1.32, 3.0),
        (128.0, 1.92, 4.0),
        (142.0, 0.76, 4.0),
    ]:
        z += bend * height * np.exp(-(((toe - shift) / width) ** 2))
    points = np.dstack([x * sign, y, z])
    points += instep[..., None] * (fit.soften(points, 2) - points)
    panel = Pattern()
    panel.add(fit.studio(points), 1.0, 1.0, reverse=sign < 0)
    return panel.sew()
