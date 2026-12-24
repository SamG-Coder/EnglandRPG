"""A nobleman's mantle of fine wool, lined with miniver, in millimetres.

It lies round his neck below the hood, covers the left shoulder and the back,
and leaves the front and the right arm free. It is part of a wide ring with a
seam down the back. The hung surface is the middle of the wool and the skins.
See docs/history/ranks.md.
"""

import math
from dataclasses import dataclass

import numpy as np
from mesh import unit, write_item
from scipy.spatial import cKDTree

from . import cut, finish, fur, hang, hose, textile
from . import wear as marks
from .fit import studio
from .hang import FLOAT, length
from .hood import Ground
from .motion import Body, Motion
from .panels import ramp
from .sewn import DETAIL, Hung, crumple
from .tangle import Tangle

NAME = "furred-mantle"
#: Wool and skins together. They are heavy and fall in few large folds.
FURRED = hang.Cloth(1.05, 3.4e-4, 40.0, 9.0, 13.0)
LEFT = 2  # the arm that hangs under it, in the marks of the engine
GAP = 9.0  # from the coat to the middle of the mantle
ARM = 13.0  # more room over the left arm, which swings
OUTER, INNER = 2.6, 3.4  # from the middle to the wool and to the skins
FIRST, LAST = 27.0, 256.0  # where the two free edges begin round the neck, from his front to his left
LONG = 985.0
HEM = 2760.0
RIM = 34.0  # the fur shows so wide round the edges
TINT = np.array([0.020, 0.056, 0.170])
STILL = (0.0, 0.0, 0.0, 0.0)


@dataclass(frozen=True)
class Layout(cut.Pieces):
    """Two halves with a seam down the back. Rows run upwards and columns to
    the right, seen from outside."""

    down: int = 64
    half: int = 48
    names = ("near", "far")

    def shape(self, name):
        return self.down + 1, self.half + 1

    def edges(self):
        return {"behind": (self.grid("near")[:, -1], self.grid("far")[:, 0])}


LIVE = Layout(32, 24)


def neck(over, h):
    """The line round his neck where the mantle begins, on top of the coat."""
    a = np.radians(np.linspace(FIRST, LAST, 241))
    way = np.column_stack((np.sin(a), -np.cos(a)))
    reach = np.column_stack((132.0 * way[:, 0], np.where(way[:, 1] < 0, 98.0, 92.0) * way[:, 1] + 22.0))
    p, n = over
    high = p[(p[:, 2] > 1330.0 + 0.9 * h) & (n[:, 2] > 0.1)]
    near = cKDTree(high[:, :2])
    # The highest point of a wide patch would stand off where the coat rises
    # steeply to the neck, and one would look in between them.
    beside = [near.query_ball_point(q, 6.0) for q in reach]
    top = np.array([high[k, 2].mean() if k else 0.0 for k in beside])
    good = top > 0.0
    top = np.interp(a, a[good], top[good])
    for _ in range(60):
        top[1:-1] = 0.25 * (top[:-2] + 2.0 * top[1:-1] + top[2:])
    return np.column_stack((reach, top + GAP))


def pieces(c_neck, layout):
    """The flat halves, as parts of one ring."""
    turn = (HEM - c_neck) / LONG
    inner = c_neck / turn
    r = inner + LONG * np.linspace(1.0, 0.0, layout.down + 1)[:, None]
    result = {}
    for name, first in (("near", -0.5), ("far", 0.0)):
        a = turn * np.linspace(first, first + 0.5, layout.half + 1)
        result[name] = np.stack((r * np.sin(a), np.broadcast_to(-r * np.cos(a), (len(r), len(a)))), -1)
    return result


def spread(line, layout, lift):
    """The ring in the air above the shoulders, opened like a wide cone."""
    share = np.linspace(0.0, 1.0, 2 * layout.half + 1)
    run = np.r_[0.0, np.cumsum(length(np.diff(line, axis=0)))]
    top = np.stack([np.interp(share * run[-1], run, k) for k in line.T], -1)
    a = np.radians(FIRST + (LAST - FIRST) * share)
    wide = HEM / np.radians(LAST - FIRST)
    slope = math.acos(np.clip((wide - 120.0) / LONG, 0.0, 0.95))
    way = np.column_stack((math.cos(slope) * np.sin(a), -math.cos(slope) * np.cos(a), np.full(len(a), -math.sin(slope))))
    s = np.linspace(LONG, 0.0, layout.down + 1)[:, None, None]
    whole = top + s * way + [0.0, 0.0, lift]
    k = layout.half
    return top, np.concatenate([whole[:, : k + 1].reshape(-1, 3), whole[:, k:].reshape(-1, 3)])


class Collar:
    """Lowers the neck of the mantle on to his shoulders and holds it there."""

    def __init__(self, layout, top, lift):
        k = layout.half
        self.node = np.r_[layout.grid("near")[-1], layout.grid("far")[-1]]
        self.goal = np.concatenate((top[: k + 1], top[k:]))
        self.lift = self.whole = lift

    def search(self, drape):
        pass

    def project(self, drape):
        drape.x[self.node] = (self.goal + [0.0, 0.0, self.lift]).astype(FLOAT)


def settle(over, h):
    """Let the ring sink on his shoulders and hang from them."""
    layout = Layout()
    line = neck(over, h)
    flat = pieces(length(np.diff(line, axis=0)).sum(), layout)
    p, n = over
    some = hang.sparse(p, n, 7.0)
    fine = hang.sparse(p, n, 3.5)
    p, n = hang.level(p[some], p[fine], n[fine], 40, 14.0)
    tree = cKDTree(p)
    lift = 90.0
    while True:
        top, start = spread(line, layout, lift)
        away, k = tree.query(start)
        if np.einsum("ij,ij->i", start - p[k], n[k])[away < 60.0].min(initial=GAP) >= GAP - 0.5:
            break
        lift += 12.0
    drape = hang.Drape(layout, flat, FURRED, start)
    hang.rumple(drape, flat, 26, 5.0, 71, (90.0, 260.0))
    collar = Collar(layout, top, lift)
    ground = Ground(p, n, GAP, 0.05, np.zeros(len(p), bool), np.zeros(layout.count(), bool))
    apart = hang.Layers(start, FURRED.thick, 30.0)
    drape.contacts = [apart, ground, collar]
    dt = 1.0 / 240.0

    def go(steps, drag):
        for _ in range(0, steps, 6):
            hang.run(drape, None, ground, STILL, [(6 * dt, STILL, 1.0, drag)], dt, 7, (30.0, 0.1))

    for k in range(1, 41):
        collar.lift = lift * (1.0 - ramp(k / 40, 0.0, 1.0))
        go(6, 6.0)
    go(300, 2.0)
    ground.friction = 0.4
    go(240, 5.0)
    if not Tangle(layout).free(drape.x):
        raise ValueError("The mantle passes through itself")
    return layout, flat, drape


class Panel:
    """One half, with the wool outside and the skins inside."""

    def __init__(self, surface, name):
        self.surface, self.name = surface, name
        self.normal, self.flat = surface.normal[name], surface.flat[name]
        self.outer = surface.point[name] + OUTER * self.normal
        self.inner = surface.point[name] - INNER * self.normal
        self.grain = textile.grain(self.flat, 1.0)
        edge = surface.edge[name]
        self.free = np.minimum(edge["left" if name == "near" else "right"], edge["bottom"])

    def wool(self):
        p, n = studio(self.outer), studio(self.normal)
        cloud = marks.field(self.outer.reshape(-1, 3), 70.0, 91).reshape(self.free.shape)
        colour = TINT * (1.0 + 0.05 * cloud)[..., None]
        rim = ramp(self.free, RIM - 2.0, RIM - 5.0)[..., None]
        colour = colour * (1.0 - rim) + fur.skin(self.outer, self.normal, self.flat) * rim
        yield finish.surface(p, n, colour, False, self.grain)
        for way in ("bottom", self.name):
            q, m, st = (p, n, self.grain) if way == "bottom" else (a.swapaxes(0, 1) for a in (p, n, self.grain))
            if way == "far":
                q, m, st = (a[::-1] for a in (q, m, st))
            chart = np.zeros((*q.shape[:2], 2))
            for draw, _ in finish.turn(q, m, chart, fur.WHITE * 0.5, way == "near", OUTER + INNER, (0,), grain=st):
                yield draw

    def skins(self):
        yield finish.surface(studio(self.inner), -studio(self.normal), fur.skin(self.inner, self.normal, self.flat), True)


def relief(surface):
    """The seam behind, the turned edge of the fur and the large soft bumps of
    a thick lining."""
    height = {name: extra for name, extra in crumple(surface, 72, 0.9, 60.0).items()}
    for name in surface.layout.names:
        edge = surface.edge[name]
        d = edge["right" if name == "near" else "left"]
        height[name] = height[name] - 1.1 * np.exp(-((d / 3.0) ** 2)) + 0.5 * np.exp(-(((d - 8.0) / 6.0) ** 2))
        free = np.minimum(edge["left" if name == "near" else "right"], edge["bottom"])
        height[name] += 1.6 * ramp(free, RIM + 1.0, RIM - 3.0)
    return surface.even(height)


class Fall(Motion):
    """The moving nodes of a mantle. It hangs from the shoulders alone."""

    def _support(self, man):
        """Everything follows the chest, close to where the cloth bears."""
        p = self.points
        wide = np.hypot(p[:, 0], p[:, 1] - hang.AXIS)
        near = np.minimum(1.0, 150.0 / np.maximum(wide, 1.0))
        place = np.column_stack((p[:, 0] * near, (p[:, 1] - hang.AXIS) * near + hang.AXIS, p[:, 2]))
        place[:, 2] = np.clip(place[:, 2], 1270.0 + 0.8 * man.h, 1450.0 + man.h)
        return np.column_stack((place * 0.001, np.zeros(len(p))))


def dressed(man, over):
    """The places on his body, raised to the outside of his coat."""
    body = Body(man)
    p, n = over
    away, k = cKDTree(p).query(body.points, k=12)
    d = p[k] - body.points[:, None]
    up = np.einsum("ijk,ik->ij", d, body.normals)
    beside = np.sqrt(np.maximum((d**2).sum(-1) - up**2, 0.0))
    alike = np.einsum("ijk,ik->ij", n[k], body.normals) > 0.5
    up = np.where((beside < 14.0) & alike, up, 0.0)
    body.points = body.points + np.clip(up.max(1), 0.0, 36.0)[:, None] * body.normals
    return body


def looseness(surface):
    """It lies still round the neck and under the hood, and swings below."""
    sag = {}
    for name in surface.layout.names:
        d = surface.edge[name]["top"]
        # Under the leaves of the hood it may not come up through them.
        sag[name] = np.interp(d, [0.0, 40.0, 170.0, 310.0, 560.0, LONG], [0.0, 1.0, 2.5, 7.0, 90.0, 190.0])
    return sag


class Mantle:
    """Hung over the finished coat. The hood lies on it."""

    def __init__(self, man, over):
        """`over` holds the points and directions of everything below it."""
        p, n = over
        left = ramp(p[:, 0], 205.0, 225.0) * ramp(p[:, 2], 1390.0, 1330.0)
        over = p + (ARM * left)[:, None] * n, n
        layout, flat, drape = settle(over, man.h)
        self.man, self.over = man, over
        self.surface = Hung(layout, flat, drape.grids())
        self.surface.raise_by(relief(self.surface))
        self.panels = [Panel(self.surface, name) for name in layout.names]

    def outside(self):
        """Its upper surface with directions, for the hood."""
        return [np.concatenate([getattr(p, k).reshape(-1, 3) for p in self.panels]) for k in ("outer", "normal")]

    def write(self, folder, swatch, above=None):
        """`above` holds the points of a hood that lies on it."""
        body = dressed(self.man, self.over)
        motion = Fall(self.surface, self.man, looseness(self.surface), GAP, LIVE, body)
        motion.clear = np.clip(motion.clear, 1.0, GAP)
        rng = np.random.default_rng(1365)

        lies = None if above is None else cKDTree(above)

        def grown(panel, inside, density, near):
            room = None
            if lies is not None and not inside:
                away, k = lies.query(panel.outer)
                over = np.einsum("...i,...i", above[k] - panel.outer, panel.normal)
                room = np.where((away < 26.0) & (over > -4.0), over - 1.0, 99.0)
            draw, chart = fur.hairs(panel, inside, density, rng, near=near, room=room)
            motion.attach(panel.name, chart / DETAIL)
            return draw

        def parts():
            for panel in self.panels:
                rows, cols = np.indices(panel.free.shape).astype(float)
                whole = np.stack((rows, cols), -1)
                motion.attach(panel.name, whole.reshape(-1, 2) / DETAIL)
                wool = panel.wool()
                yield next(wool)
                for way, draw in zip(("bottom", "side"), wool, strict=True):
                    line = whole[0] if way == "bottom" else whole[:, 0 if panel.name == "near" else -1]
                    motion.attach(panel.name, np.tile(line, (len(draw[1]) // len(line), 1)) / DETAIL)
                    yield draw
                motion.attach(panel.name, whole.reshape(-1, 2) / DETAIL)
                yield from panel.skins()
                yield grown(panel, False, 0.44, ramp(panel.free, RIM + 1.0, RIM - 3.0))
                # Farther in a few are enough. It is dark there.
                yield grown(panel, True, 0.27, 0.12 + 0.88 * ramp(panel.free, 330.0, 90.0))

        item = write_item(folder, "mantle", NAME, marks.marked(parts(), clean, self.man.h))
        motion.write(folder / (NAME + ".cloth"), item["vertices"], cloth=FURRED, slit=0.0, covers=LEFT)
        return dict(item, fabric="wool", swatch=swatch)


def clean(v, h):
    """Some dust along the lower edge."""
    p = marks._place(v, h)
    dust = 0.10 * ramp(p[:, 2], 640.0, 480.0) * (1.0 + 0.4 * marks.field(p, 23.0, 93))
    v[:, 8:11] += dust[:, None] * (np.array([0.19, 0.145, 0.095]) - v[:, 8:11])
    v[:, 7] = marks.CLOTH
