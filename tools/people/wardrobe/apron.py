"""An apron of linen or leather, gathered to a band round the waist.

It lies over the front of a belted cote and spans the folds of that, so it is
fitted to the round of the skirt and not to every fold. It has its own soft
pleats below the band. The pleats of leather are few and wide. What is known
about aprons stands in docs/history/ranks.md. Lengths are millimetres.
"""

import numpy as np
from mesh import unit, write_item
from scipy.ndimage import gaussian_filter

from . import cut, finish, fit, leather, shirt, textile
from . import wear as marks
from .panels import ramp
from .seams import running
from .sewn import DETAIL

ROWS, COLUMNS = 180, 200
NET = (11, 9)  # rows and columns of the nodes that carry it
GAP = 4.0
#: Width at the band and at the hem, pleats below the band, folds further down.
KINDS = {"linen": (400.0, 600.0, 2.4, 19.0), "leather": (430.0, 540.0, 0.6, 7.0)}
HIDE = np.array([0.130, 0.066, 0.032])


def spread(cloud, top, low, wide, folds):
    """Points in rows from the hem up to the band, as wide as the cloth is."""
    levels = np.arange(low - 12.0, top + 13.0, 12.0)
    a = np.linspace(-np.pi, 0.0, 241)
    way = np.column_stack((np.cos(a), np.sin(a)))
    centre = np.zeros((len(levels), 2))
    round_ = fit.support(cloud, levels, centre, way, np.full(len(levels), GAP), halfwidth=9.0)
    # Cloth that stands out hangs down from there and does not come back in.
    round_ = np.maximum.accumulate(round_[::-1], axis=0)[::-1]
    round_ = np.maximum(gaussian_filter(round_, (2.0, 3.0), mode="nearest"), round_ - 1.0)
    z = np.linspace(low, top, ROWS + 1)
    share = np.linspace(-1.0, 1.0, COLUMNS + 1)
    near, far = wide
    pleat, deep = folds
    p, flat = [], []
    for k in z:
        r = np.array([np.interp(k, levels, c) for c in round_.T])
        line = r[:, None] * way
        run = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
        run -= np.interp(-0.5 * np.pi, a, run)
        down = top - k
        half = 0.5 * (near + (far - near) * ramp(down, 0.0, 160.0))
        # Below the band the cloth is still in its pleats and so less wide.
        s = share * half * (0.80 + 0.14 * ramp(down, 0.0, 120.0))
        at = np.interp(s, run, a)
        fine = pleat * ramp(down, 130.0, 0.0) * (1.0 + np.cos(0.40 * share * near + 1.7 * np.sin(7.0 * share)))
        wave = 0.5 + 0.5 * np.cos(12.5 * share + 1.6 * np.sin(4.0 * share + 0.6) + 0.0012 * down)
        soft = deep * ramp(down, 10.0, 300.0) * wave**1.5
        wave = 0.5 + 0.5 * np.cos(27.0 * share + 2.0 * np.sin(3.0 * share) + 0.0026 * down)
        soft = soft + 0.28 * deep * ramp(down, 20.0, 160.0) * wave
        far_out = np.interp(at, a, r) + fine + soft
        p.append(np.column_stack((far_out * np.cos(at), far_out * np.sin(at), np.full(len(at), k))))
        flat.append(np.column_stack((share * half, np.full(len(at), -down))))
    return np.array(p), np.array(flat)


def stained(kind):
    """The work goes down the middle, and hands are wiped at the sides."""

    def mark(v):
        p = v[:, :3].astype(float) * 1000.0
        cloud, broken, fine = marks.field(p, 48.0, 52), marks.field(p, 15.0, 53), marks.field(p, 6.0, 54)
        lap = marks.spot(p, (0.0, -240.0, 800.0), (130.0, 120.0, 150.0))
        wiped = marks.spot(p, (150.0, -180.0, 850.0), (60.0, 90.0, 90.0))
        if kind == "linen":
            stain = (0.30 * lap + 0.28 * wiped) * ramp(cloud + 0.25 * broken, -0.6, 1.4)
            marks._stain(v, 0.05 + stain, (0.75, 1.0, 1.45))
        else:
            marks._stain(v, 0.5 * lap * ramp(cloud + 0.5 * broken, -0.6, 1.0), (0.8, 1.0, 1.1))
            v[:, 3] = np.clip(v[:, 3] * (1.0 - 0.10 * lap), 0.0, 1.0)
        dust = 0.05 + 0.10 * lap + 0.05 * ramp(p[:, 2], 720.0, 600.0)
        clean = marks.CLOTH if kind == "linen" else marks.LEATHER
        marks._soil(v, dust * (1.0 + 0.3 * cloud + 0.15 * broken + 0.15 * fine), clean)

    return mark


def make(folder, outside, motion, waist, low, kind="linen"):
    """Lay it over the outside of a coat, from its band down to a height."""
    near, far, pleat, deep = KINDS[kind]
    cloud, layout = outside[0], cut.Layout().finer(DETAIL)
    # The sleeves hang beside the skirt at the same height. The front and the
    # back come first in the list.
    count = sum(int(np.prod(layout.shape(name))) for name in layout.names[:2])
    cloud = cloud[:count]
    cloud = cloud[(cloud[:, 2] > low - 40.0) & (cloud[:, 2] < waist + 30.0)]
    p, flat = spread(cloud, waist + 4.0, low, (near, far), (pleat, deep))
    n = finish.normal_at(p, loop=False)
    if n[..., 1].mean() > 0.0:
        n = -n
    rough = marks.field(p.reshape(-1, 3), 17.0, 55).reshape(p.shape[:2])
    edge = np.minimum(flat[..., 0] - flat[:, :1, 0], flat[:, -1:, 0] - flat[..., 0])
    edge = np.minimum(edge, flat[..., 1] - flat[:1, :, 1])
    p = p + (0.35 * rough + 0.7 * ramp(edge, 11.5, 9.5))[..., None] * n
    n = finish.normal_at(p, loop=False)
    if n[..., 1].mean() > 0.0:
        n = -n
    chart = np.moveaxis(np.indices(p.shape[:2]), 0, -1).astype(float)
    rows, cols = (np.linspace(0, k, m).round().astype(int) for k, m in ((ROWS, NET[0]), (COLUMNS, NET[1])))
    nodes = motion.nearest(p[np.ix_(rows, cols)].reshape(-1, 3)).reshape(NET)
    scale = np.array([(NET[0] - 1) / ROWS, (NET[1] - 1) / COLUMNS])
    linen = kind == "linen"
    tint = 0.92 * shirt.DYE if linen else HIDE
    grain = textile.grain(flat, 1.17) if linen else flat * textile.REPEAT / leather.REPEAT
    thick = 1.3 if linen else 2.0

    def draws():
        q, m = fit.studio(p), fit.studio(n)
        flip = np.dot(np.cross(q[9, 10] - q[9, 9], q[10, 9] - q[9, 9]), m[9, 9]) < 0.0
        colour = tint * (1.0 + 0.05 * rough)[..., None]
        yield finish.surface(q, m, colour, flip, grain), chart
        yield finish.surface(q - thick * m, -m, 0.8 * colour, not flip, grain), chart
        yield from finish.turn(q, m, chart, tint, flip, thick, (0,), grain=grain)
        sides = [k.swapaxes(0, 1) for k in (q, m, chart, grain)]
        yield from finish.turn(sides[0], sides[1], sides[2], tint, not flip, thick, (0, -1), grain=sides[3])
        if linen:
            k = int(np.searchsorted(flat[:, 0, 1] - flat[0, 0, 1], 9.0))
            yield running(q[k], m[k], tint, 4.2, 0.3, 81, chart=chart[k])
            for side in (0, -1):
                at = np.array([np.interp(9.0, np.abs(row - row[side])[:: 1 if side == 0 else -1], np.arange(len(row))) for row in flat[..., 0]])
                at = at if side == 0 else COLUMNS - at
                line = np.column_stack((np.arange(ROWS + 1), at))
                a, b = (np.stack([[np.interp(c, np.arange(COLUMNS + 1), row) for c, row in zip(at, g, strict=True)] for g in np.moveaxis(f, -1, 0)], -1) for f in (q, m))
                yield running(a, unit(b), tint, 4.2, 0.3, 82 + side, chart=line)

    def tied():
        for draw, at in draws():
            motion.lay(nodes, at.reshape(-1, 2) * scale)
            yield draw

    name = f"{kind}-apron"
    item = write_item(folder, "apron", name, marks.marked(tied(), stained(kind)))
    motion.write(folder / (name + ".cloth"), item["vertices"], cloth=None, slit=0.0, rides=True)
    if linen:
        if not (folder / "short-linen.maps").exists():
            textile.linen(folder / "short-linen.maps")
        return dict(item, fabric="linen", swatch="short-linen")
    leather.swatch(folder / "calfskin.maps")
    return dict(item, fabric="leather", swatch="calfskin")
