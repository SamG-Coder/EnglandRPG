"""A nobleman's short coat of figured silk, close to the body and padded at the
chest, in millimetres.

It is cut to the man like the aketon and closes down the whole front and along
the forearms with gilt buttons. The hung surface is the middle of the padding.
The buttons stand in worked holes near the edge of his left side, which laps
over the right one. See docs/history/ranks.md for what is known of such coats
and what is ours. The linen shirt below lies out of sight and is not made.
"""

from copy import copy
from itertools import chain

import numpy as np
from mesh import unit, write_item

from . import cord, cote, cut, finish, gilt, hang, sewn, textile
from . import wear as marks
from .aketon import Plain, crowd, girth
from .aketon import front as middle
from .fit import studio
from .motion import Motion, looseness
from .panels import ramp, triangles
from .sewn import DETAIL, Panel, Surface, take

NAME = "silk-cotehardie"
SWATCH = "figured-silk"
#: Two layers of cloth with cotton between them. It keeps its shape.
PADDED = hang.Cloth(1.15, 7.0e-4, 45.0, 8.0, 7.5)
GAP = 6.5  # from the skin to the middle of the padding, over a thin shirt
FACE = 2.2  # from there to the silk
CHEST = 19.0  # more of it over the breast
HEM = 712.0  # height of the lower edge, over the middle of the thigh
LAP = 11.0  # the left edge lies so far to the right of the middle
EDGE = 4.2  # thickness of a turned edge
FRONT = 7.2  # radius of a button on the breast
WRIST = 5.0  # and on a sleeve
STEP = 33.0  # between two of them down the front
CLOSE = 15.5  # and up the forearm
ROW = 212.0  # from the wrist to the elbow
SEAM = np.array([0.150, 0.010, 0.017])
HOLE = np.array([0.36, 0.215, 0.080])
SHEEN = 0.058  # reflection of the silk, by which the shader knows it


def shape(man):
    """Close at the waist, with a short skirt that just clears the hips."""
    h = man.h
    under = cote.pit(h)
    level = cote.level(h)
    drop = under - level + 4.0
    spare = 2 * np.pi * GAP
    chest = max(girth(man, under - 12.0 * k) for k in range(5)) + spare + 46.0
    waist = girth(man, level + 24.0) + spare + 10.0
    hips = max(girth(man, 900.0 + 0.6 * h + 12.0 * k) for k in range(-4, 5)) + spare
    return cut.Cut(
        chest=chest / 4.0,
        waist=waist / 4.0,
        hem=(hips + 96.0) / 4.0,
        flare=drop - 22.0,
        length=under - HEM - 0.5 * h,
        arm=618.0 + 0.48 * h,
        bicep=388.0,
        cuff=196.0,
        neck=80.0,
        scoop=118.0,
        nape=20.0,
        slit=18.0,
        front=390.0,
        back=402.0,
    )


def fit(man):
    wear = hang.Wear(
        cloth=PADDED,
        gap=GAP,
        slit=1.0,
        creases=(30, 60),
        sharp=(6.0, 9.0),
        span=(50.0, 150.0),
        crease=(22.0, 28.0),
        seed=21,
        cuff=16.0,
        firm=5.0,
        moves=(
            (0.24, (0.0, 55.0, 0.0, 0.0), 4.0),
            (0.26, (4.0, 34.0, 8.0, 5.0), 3.0),
            (0.28, (1.0, 46.0, -6.0, -4.0), 3.0),
            (0.22, (3.0, 18.0, 3.0, 2.0), 3.0),
            (0.18, (0.0, 0.0, 0.0, 0.0), 3.0),
        ),
        rest=((0.25, 4.0), (0.45, 8.0)),
    )
    fine, drape = hang.hang(shape(man), man, wear, cote.pit(man.h), Plain())
    surface = Surface(fine, drape.grids())
    crowd(surface)
    return surface, wear


def forearm(surface, name):
    """The line of the buttons on a sleeve: the column on the outer side of the
    back at every row, and the length of the sleeve below it."""
    p = surface.point[name]
    side = 1.0 if p[..., 0].mean() > 0 else -1.0
    ring = p - p.mean(1, keepdims=True)
    way = unit(np.array([0.74 * side, 0.67, 0.0]))
    along = np.arange(p.shape[1])
    weight = np.exp(14.0 * (unit(ring) @ way))
    column = (weight * along).sum(1) / weight.sum(1)
    for _ in range(40):
        column[1:-1] = 0.25 * (column[:-2] + 2 * column[1:-1] + column[2:])
    rows = np.arange(len(column))
    run = surface.edge[name]["bottom"][rows, np.rint(column).astype(int)]
    return column, run


def relief(surface, h):
    """How far the silk stands out from the middle of the padding."""
    height = sewn.tailoring(surface, 1364, pucker=0.34, fold=0.6, band=None)
    for name, extra in sewn.crumple(surface, 1366, 1.0, 24.0).items():
        height[name] += extra
    for name in cut.NAMES:
        p = surface.point[name]
        height[name] += FACE
        if name in cut.SLEEVES:
            column, run = forearm(surface, name)
            g = surface.flat[name][..., 0]
            at = np.array([np.interp(c, np.arange(g.shape[1]), row) for c, row in zip(column, g, strict=True)])
            off = (g - at[:, None]) * (1.0 if name == "left" else -1.0)
            low = ramp(run, ROW + 22.0, ROW + 8.0)[:, None]
            height[name] += 1.3 * low * ramp(off, -7.4, -6.2) * ramp(off, 16.0, 6.0)
            continue
        z = p[..., 2] - 0.8 * h
        ahead = ramp(-surface.normal[name][..., 1], 0.05, 0.75)
        swell = ramp(z, 1040.0, 1245.0) * ramp(z, 1420.0, 1300.0)
        height[name] += CHEST * ahead * swell * np.exp(-((np.abs(p[..., 0]) / 148.0) ** 4))
        # The padding ends in a soft step where the seams of the skirt begin.
        if name.startswith("front"):
            x = surface.flat[name][..., 0]
            height[name] += 1.9 * ramp(x, -LAP - 0.7, -LAP + 0.7) * ramp(x, 30.0, 12.0)
    return surface.even(height)


def outside(surface, h):
    """The silk over the middle of the padding."""
    outer = copy(surface)
    outer.point = dict(surface.point)
    height = relief(surface, h)
    outer.raise_by({n: k * (0.3 + 0.7 * surface.pressed[n]) for n, k in height.items()})
    return outer


def silk(panel, h):
    """The face of one piece. The drawing keeps to the grain and turns with it."""
    flat = panel.flat
    u, v = np.moveaxis(flat, -1, 0)
    slip = 1.1 * np.sin(0.021 * v + 0.7) + 0.6 * np.sin(0.047 * v)
    grain = flat + np.stack((slip, 0.8 * np.sin(0.026 * u)), -1)
    cloud = marks.field(panel.point.reshape(-1, 3), 60.0, 61).reshape(u.shape)
    return np.broadcast_to((0.97 + 0.02 * cloud)[..., None], panel.point.shape), grain


def clean(v, h):
    """He has servants. Only the hem and the cuffs have seen the road."""
    p = marks._place(v, h)
    broken = marks.field(p, 19.0, 62)
    dust = 0.05 * ramp(p[:, 2], 760.0, 700.0) * (1.0 + 0.4 * broken)
    v[:, 8:11] *= 1.0 - dust[:, None] * [0.1, 0.3, 0.4]
    bright = v[:, 7] > 0.2
    v[~bright, 7] = SHEEN
    v[~bright, 3] = np.minimum(v[~bright, 3] + dust[~bright], 1.0)


def hole(at, axes, wide, tint):
    """A slit across the lap with a rim of close stitches. The button stands at
    the end near the edge."""
    x = np.linspace(-0.15 * wide, 0.85 * wide, 12)
    bow = 0.62 * np.sqrt(np.clip(1.0 - ((x - 0.35 * wide) / (0.56 * wide)) ** 2, 0.0, 1.0))
    slit = np.stack([np.column_stack((x, way * bow, np.full(len(x), 0.22))) for way in (-1.0, 1.0)])
    p = at + slit @ axes
    n = np.broadcast_to(axes[2], p.shape)
    flip = bool(np.dot(np.cross(p[0, 1] - p[0, 0], p[1, 0] - p[0, 0]), axes[2]) < 0)
    yield textile.cloth(studio(p).reshape(-1, 3), studio(n).reshape(-1, 3), np.full((24, 3), 0.004), triangles(np.arange(24).reshape(2, 12), flip))
    a = np.linspace(0.0, 2 * np.pi, 25)
    ring = np.column_stack((0.35 * wide + 0.58 * wide * np.cos(a), 1.35 * np.sin(a), np.full(25, 0.32)))
    yield cord.line(studio(at + ring @ axes), 0.62, tint)


def closing(outer):
    """The buttons down the front, each with its hole, and the seam of the lap."""
    spot = middle(outer)
    top = outer.flat["front-left"][outer.layout.slit()[1], 0, 1] - 13.0
    low = outer.flat["front"][0, 0, 1] + 24.0
    for y in np.arange(top, low, -STEP):
        name, chart, p, n = spot(-1.5, y)
        axes = gilt.frame(n, [0.0, 0.0, 1.0])
        # From in front his left lies to the right of whoever looks.
        axes = axes if axes[0, 0] > 0 else axes * [[-1.0], [1.0], [1.0]]
        for draw in hole(p, axes, 2.1 * FRONT, HOLE):
            yield name, chart, draw
        yield name, chart, gilt.button(p + 0.6 * n, gilt.frame(n, [0.0, 0.0, 1.0]), FRONT)


def lap(outer):
    """A silk cord along the edge that lies on top, down the whole front."""
    spot = middle(outer)
    top = outer.flat["front-left"][outer.layout.slit()[1], 0, 1] - 6.0
    found = [spot(-LAP, y) for y in np.arange(top, outer.flat["front"][0, 0, 1] + 1.0, -2.5)]
    for name in ("front-left", "front-right", "front"):
        own = [f for f in found if f[0] == name]
        if len(own) > 3:
            chart, p, n = (np.array([np.ravel(f[k]) for f in own]) for k in (1, 2, 3))
            draw = cord.line(studio(p + 0.35 * n), 0.85, 1.25 * SEAM)
            # The cord has rings of points at even steps along the line.
            rings = len(draw[1]) // cord.SIDES
            run = np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            at = np.linspace(0.0, run[-1], rings)
            chart = np.column_stack([np.interp(at, run, k) for k in chart.T])
            yield name, np.repeat(chart, cord.SIDES, 0), draw


def cuffs(outer):
    """A close row of small buttons from each wrist to the elbow."""
    for name in cut.SLEEVES:
        column, run = forearm(outer, name)
        for d in np.arange(11.0, ROW, CLOSE):
            row = float(np.interp(d, run, np.arange(len(run))))
            chart = np.array([[row, float(np.interp(row, np.arange(len(column)), column))]])
            p = take(outer.point[name], chart)[0]
            n = unit(take(outer.normal[name], chart))[0]
            axes = gilt.frame(n, [0.0, 0.0, 1.0])
            for draw in hole(p, axes, 1.9 * WRIST, HOLE):
                yield name, chart, draw
            yield name, chart, gilt.button(p + 0.5 * n, axes, WRIST)


def stitches(panel):
    """The seams of the coat show as fine silk stitches beside each join."""
    for k, (name, side, felled) in enumerate(sewn.SEAMS):
        if name == panel.name and felled:
            yield from panel.thread(panel.line(side, 3.0), SEAM, 3.4, 0.22, 700 + k)
    if panel.name not in cut.YOKES:
        for d in (4.5, 9.0):
            yield from panel.thread(panel.line("bottom", d), SEAM, 3.2, 0.22, 730)


def make(folder, man):
    """The coat, its outer surface and the moving nodes, for whatever lies on
    it."""
    surface, wear = fit(man)
    surface.ease(lambda s: ((outside(s, man.h).point,), ({n: np.ones(p.shape[:2], bool) for n, p in s.point.items()},)))
    outer = outside(surface, man.h)
    sag = looseness(surface, man, waist=cote.level(man.h), share=0.5)
    motion = Motion(surface, man, sag, wear.gap + 1.0)
    motion.make_room()

    def piece(name):
        panel = Panel(outer, motion, name)
        colour, grain = silk(panel, man.h)
        yield from panel.face(colour, grain)
        if name in cut.YOKES:
            span = slice(sewn.opened(name, outer.layout), None)
            yield from panel.hem(np.full(3, 0.9), grain, EDGE, side=sewn.OPENING[name], span=span, depth=16.0)
        else:
            yield from panel.hem(np.full(3, 0.9), grain, EDGE, depth=60.0)
        yield from stitches(panel)

    def attached(parts):
        for name, chart, draw in parts:
            motion.attach(name, np.broadcast_to(chart, (len(draw[1]), 2)) / DETAIL)
            yield draw

    def whole():
        for name in cut.NAMES:
            yield from marks.marked(piece(name), clean, man.h)
        yield from marks.marked(attached(chain(closing(outer), lap(outer))), clean, man.h)
        yield from marks.marked(attached(cuffs(outer)), clean, man.h)

    item = write_item(folder, "cote", NAME, whole())
    motion.write(folder / (NAME + ".cloth"), item["vertices"], cloth=wear.cloth, slit=wear.slit)
    textile.silk(folder / (SWATCH + ".maps"))
    return dict(item, fabric="wool", swatch=SWATCH), outer, motion
