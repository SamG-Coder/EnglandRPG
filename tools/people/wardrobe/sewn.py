"""Finish hung cloth: felled seams, hems, a neck band and the thread in them.

Everything lies on one hung surface. A garment can cover part of it, a little
outside or inside, so two layers that share the surface cannot cross. Points
are in millimetres on the Village axes. The meshes leave in Studio axes.
"""

from copy import copy

import numpy as np
from mesh import unit
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates, maximum_filter
from scipy.spatial import cKDTree

from . import cut as pattern
from . import finish
from .cut import Layout
from .fit import studio
from .hang import length
from .panels import ramp, refine_grid
from .seams import running
from .tangle import PATIENCE, Tangle

DETAIL = 2
FELL = 6.4  # width of a felled seam allowance
BAND = 9.0  # facing around the neck
TURN = 13.0  # hem allowance
RIM = np.arange(0.0, 15.0, 1.75)  # lines of the finished mesh along the open neck


def take(field, chart):
    """Values of a field at rows and columns between its nodes."""
    at = np.moveaxis(chart, -1, 0)
    if field.ndim == 2:
        return map_coordinates(field, at, order=1, mode="nearest")
    return np.stack([map_coordinates(f, at, order=1, mode="nearest") for f in np.moveaxis(field, -1, 0)], -1)


def noise(size, spacing, wave, rng):
    """Band limited waves along a seam."""
    raw = rng.normal(size=size + 64)
    sigma = max(wave / spacing / 3.4, 0.6)
    smooth = gaussian_filter1d(raw, sigma) - gaussian_filter1d(raw, 2.2 * sigma)
    return smooth[32 : size + 32] / max(smooth.std(), 1.0e-6)


class Hung:
    """Hung cloth of any cut at the resolution of the finished mesh."""

    def __init__(self, layout, fine, grids):
        self.layout = layout.finer(DETAIL)
        self.point = {name: refine_grid(g, DETAIL) for name, g in grids.items()}
        self.flat = {name: refine_grid(g, DETAIL) for name, g in fine.items()}
        self.group, self.node = self.layout.sewn()
        self.count = np.bincount(self.group)
        self.point = self.join(self.point, True)
        self.normal = self.directions(self.point)
        self.pressed = {name: np.ones(p.shape[:2]) for name, p in self.point.items()}
        self.edge = {name: self._edges(name) for name in self.layout.names}

    def list(self, field):
        """All pieces of a field in one array."""
        return np.concatenate([field[n].reshape(-1, *field[n].shape[2:]) for n in self.layout.names])

    def pieces(self, flat):
        return {n: flat[self.layout.grid(n)] for n in self.layout.names}

    def join(self, field, mean=False):
        """One value at every sewn node, shared by the pieces that meet there."""
        flat = self.list(field)
        total = np.stack([np.bincount(self.group, flat[self.node, k]) for k in range(3)], 1)
        if mean:
            total /= self.count[:, None]
        flat[self.node] = total[self.group]
        return self.pieces(flat)

    def even(self, height):
        """The same height on both sides of every seam, reached within a few
        steps, so that no gap opens between the pieces."""
        flat = self.list(height)
        mean = np.bincount(self.group, flat[self.node]) / self.count
        step = np.zeros_like(flat)
        step[self.node] = mean[self.group] - flat[self.node]
        seam = np.zeros_like(flat)
        seam[self.node] = 1.0
        out = {}
        for n in self.layout.names:
            here = self.layout.grid(n)
            total, share = (gaussian_filter(k[here], 1.2, mode="constant") for k in (step, seam))
            soft = total / np.maximum(share, 0.35)
            out[n] = height[n] + np.where(seam[here] > 0, step[here], soft)
        return out

    def directions(self, point):
        area = {}
        for name, p in point.items():
            n = np.zeros_like(p)
            a, b, c, d = p[:-1, :-1], p[:-1, 1:], p[1:, 1:], p[1:, :-1]
            face = np.cross(c - a, d - b)
            for corner in (n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]):
                corner += face
            area[name] = n
        return {name: unit(n) for name, n in self.join(area).items()}

    def _edges(self, name):
        """Distance on the flat cloth from the first and last row and column."""
        g = self.flat[name]
        across = np.zeros(g.shape[:2])
        along = np.zeros(g.shape[:2])
        across[:, 1:] = np.cumsum(length(np.diff(g, axis=1)), axis=1)
        along[1:] = np.cumsum(length(np.diff(g, axis=0)), axis=0)
        return dict(
            left=across, right=across[:, -1:] - across, bottom=along, top=along[-1:] - along
        )

    def line(self, name, side, distance):
        """Rows and columns at one distance from an edge of the flat cloth."""
        d = self.edge[name][side]
        rows, cols = d.shape
        if side in ("left", "right"):
            order = slice(None) if side == "left" else slice(None, None, -1)
            at = np.array([np.interp(distance, run[order], np.arange(cols)[order]) for run in d])
            return np.column_stack((np.arange(rows), at)).astype(float)
        order = slice(None) if side == "bottom" else slice(None, None, -1)
        at = np.array([np.interp(distance, run[order], np.arange(rows)[order]) for run in d.T])
        return np.column_stack((at, np.arange(cols))).astype(float)

    def raise_by(self, height):
        """Lift the cloth along its own directions and keep the seams closed."""
        moved = {name: self.point[name] + height[name][..., None] * self.normal[name] for name in height}
        self.point = self.join(moved, True)
        self.normal = self.directions(self.point)

    def doubled(self, reach=14.0):
        """Every second node with another part of the cloth against it."""
        some = np.concatenate([self.layout.grid(n)[::2, ::2].ravel() for n in self.layout.names])
        point, normal = self.list(self.point)[some], self.list(self.normal)[some]
        a, b = cKDTree(point).query_pairs(reach, output_type="ndarray").T
        return some[np.unique(np.r_[a, b][np.tile((normal[a] * normal[b]).sum(1) < 0.3, 2)])]

    def ease(self, stack, rounds=60, least=0.0):
        """Open the folds that are too sharp for the layers of cloth in them.

        The function gives the points of each layer on this surface and the
        nodes where it is worn. Layers in such a fold are also pressed flat,
        down to the least share of their thickness."""
        tangle = pressed = None
        near = None
        for turn in range(rounds):
            sheets, worn = stack(self)
            if tangle is None:
                tangle = Tangle(self.layout, len(sheets))
                pressed = self.list(self.pressed)
            look = tangle.spread(self.doubled(), 4) > 0 if near is None else near
            x = np.concatenate([self.list(p) for p in sheets])
            nodes = tangle.find(x, np.tile(look, len(sheets)), np.concatenate([self.list(w) for w in worn]))
            if not len(nodes):
                if near is None:
                    return
                near = None  # look at the whole garment once more
                continue
            late = turn >= PATIENCE
            share = tangle.spread(nodes, 8 + 2 * (turn - PATIENCE) if late else 7)
            near = share > 0
            point = self.list(self.point)
            if late:
                point = tangle.patch(point, share)
            else:
                tangle.smooth(point, share, 8)
            pressed = np.maximum(pressed * (1.0 - 0.3 * share), least)
            self.point, self.pressed = self.pieces(point), self.pieces(pressed)
            self.normal = self.directions(self.point)
        raise ValueError("The layers of a garment still cross")


class Surface(Hung):
    """A hung tunic with its open neck."""

    def __init__(self, fine, grids):
        super().__init__(Layout(), fine, grids)
        self.neck = {}
        self.place = {}
        for name, side in OPENING.items():
            g = self.flat[name]
            rim = g[:, 0 if side == "left" else -1]
            self.edge[name][side] = apart(g, rim[opened(name, self.layout) :])
            self.neck[name] = apart(g, rim[self.layout.slit()[1] :])
            chart = np.moveaxis(np.indices(g.shape[:2]), 0, -1).reshape(-1, 2)
            self.place[name] = LinearNDInterpolator(g.reshape(-1, 2), chart.astype(float))

    def rim(self, name, down=0.0, aside=0.0):
        """The open edge of a yoke on the flat cloth, moved down from the neck
        and sideways from the slit. The two lines meet square at the corner.
        At the shoulder the edge moves along the seam."""
        g = self.flat[name]
        sign = 1.0 if OPENING[name] == "left" else -1.0
        first = 0 if OPENING[name] == "left" else -1
        low, top = self.layout.slit()
        ring = g[top:, first]
        run = np.r_[0.0, np.cumsum(length(np.diff(ring, axis=0)))]
        along = np.gradient(ring, run, axis=0)
        into = sign * np.column_stack((along[:, 1], -along[:, 0]))
        seam = g[-1, -1 - first] - ring[-1]
        turn = ramp(run, run[-1] - 45.0, run[-1])[:, None]
        into = unit(into * (1 - turn) + turn * unit(seam))
        aside = np.broadcast_to(aside, len(g))
        at = aside[top] + run * (1.0 - aside[top] / run[-1])
        edge = g[:, first].copy()
        edge[top:] = np.column_stack(
            [np.interp(at, run, ring[:, k]) + down * np.interp(at, run, into[:, k]) for k in (0, 1)]
        )
        edge[low:top, 1] -= down * (edge[low:top, 1] - edge[low, 1]) / (ring[0, 1] - edge[low, 1])
        edge[:top, 0] += sign * aside[:top]
        return edge

    def locate(self, name, flat):
        """Rows and columns of places on the flat cloth."""
        g = self.flat[name]
        at = self.place[name](flat)
        lost = np.isnan(at[..., 0])
        if lost.any():
            near = cKDTree(g.reshape(-1, 2)).query(flat[lost])[1]
            at[lost] = np.column_stack(np.unravel_index(near, g.shape[:2]))
        for _ in range(2):
            here = np.stack([map_coordinates(k, np.moveaxis(at, -1, 0), order=1) for k in np.moveaxis(g, -1, 0)], -1)
            again = self.place[name](2 * flat - here)
            at = np.where(np.isfinite(again), again, at)
        return at

    def fan(self, name, down, aside):
        """Rows and columns for the finished mesh of a yoke.

        Its lines leave the open edge squarely, so a hem of even width can
        follow the neck round the corner of the slit."""
        rows, cols = self.point[name].shape[:2]
        first = opened(name, self.layout)
        left = OPENING[name] == "left"
        g = self.flat[name] if left else self.flat[name][:, ::-1]
        # Below the opening both halves of the yoke are one cloth.
        clear = aside * ramp(np.arange(rows), first, first + 4.0)
        lines = [self.rim(name, down + k, clear + k) for k in RIM]
        t = np.linspace(0.0, 1.0, cols - len(RIM) + 1)[1:, None, None]
        lines = np.concatenate((lines, lines[-1] + t * (g[:, -1] - lines[-1])))
        old = np.stack(np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij"), -1).astype(float)
        if not left:
            old[..., 1] = cols - 1 - old[..., 1]
        flat = lines.transpose(1, 0, 2)
        chart = self.locate(name, flat)
        share = ramp(np.arange(rows), 0.0, 0.8 * self.layout.slit()[0])[:, None, None]
        chart = old + share * (chart - old)
        # The shoulder seam and the armhole keep their places.
        away = np.interp(length(flat[-1] - g[-1, 0]), length(g[-1] - g[-1, 0]), np.arange(cols))
        chart[-1] = np.column_stack((np.full(cols, rows - 1.0), away if left else cols - 1 - away))
        chart[:, -1] = old[:, -1]
        if not down:
            chart[:, 0] = old[:, 0]
        middle = np.arange(first + 1)
        chart[middle, 0, 0] = np.interp(flat[middle, 0, 1], g[middle, 0, 1], middle)
        chart[middle, 0, 1] = old[middle, 0, 1]
        return chart if left else chart[:, ::-1]

    def within(self, height, depth, shown):
        """The same cloth as a layer beneath one at the given height.

        It follows that layer at a depth below this surface. In a tight curl
        it lies closer to the outer layer, so it cannot come out on the other
        side. Where it is shown, nothing covers it and it keeps its place."""
        names = pattern.NAMES
        over = {n: self.point[n] + height[n][..., None] * self.normal[n] for n in names}
        over = self.join(over, True)
        tree = cKDTree(np.concatenate([over[n].reshape(-1, 3) for n in names]))
        less = {n: np.zeros_like(d) for n, d in depth.items()}
        for _ in range(16):
            point, gap, tight = {}, {}, False
            for n in names:
                used = depth[n] - gaussian_filter(maximum_filter(less[n], 5), 1.5)
                point[n] = self.point[n] - used[..., None] * self.normal[n]
                gap[n] = height[n] + used
            point = self.join(point, True)
            for n in names:
                # No other part of the outer layer may be nearer than the
                # place that this one follows.
                room = tree.query(point[n].reshape(-1, 3), workers=4)[0].reshape(gap[n].shape)
                close = (room < 0.85 * gap[n]) & (gap[n] > 0.75) & ~shown[n]
                less[n] = np.where(close, less[n] + np.minimum(0.2 * gap[n], gap[n] - 0.7), less[n])
                tight |= close.any()
            if not tight:
                break
        inner = copy(self)
        inner.point = point
        inner.normal = self.directions(point)
        return inner


def alone(surface):
    """A garment of one layer."""
    return (surface.point,), ({n: np.ones(p.shape[:2], bool) for n, p in surface.point.items()},)


# Where two cut edges meet, and which piece carries the felled allowance.
SEAMS = (
    ("front", "right", True),
    ("front", "left", True),
    ("back", "left", False),
    ("back", "right", False),
    ("front-left", "right", True),
    ("back-left", "left", True),
    ("front-right", "left", True),
    ("back-right", "right", True),
    ("front-left", "top", False),
    ("front-right", "top", False),
    ("back-left", "top", True),
    ("back-right", "top", True),
    ("left", "top", False),
    ("right", "top", False),
    ("left", "left", True),
    ("left", "right", False),
    ("right", "left", False),
    ("right", "right", True),
)
OPENING = {"front-left": "left", "front-right": "right", "back-left": "right", "back-right": "left"}


def apart(points, line):
    """Distance of points on the flat cloth from a line of short straight steps."""
    best = np.full(points.shape[:-1], np.inf)
    for a, b in zip(line[:-1], line[1:], strict=True):
        d = b - a
        t = np.clip((points - a) @ d / (d @ d), 0.0, 1.0)
        best = np.minimum(best, length(points - a - t[..., None] * d))
    return best


def opened(name, layout):
    """Rows of a yoke whose centre edge lies open at the neck."""
    low, top = layout.slit()
    return low if name.startswith("front") else top


def slit_distance(surface, name):
    """Distance on the flat cloth from the open slit, or nothing for the back."""
    low, top = surface.layout.slit()
    g = surface.flat[name]
    if name.startswith("back"):
        return np.full(g.shape[:2], np.inf)
    return apart(g, g[low : top + 1, 0 if OPENING[name] == "left" else -1])


def tailoring(surface, seed, *, pucker, fold, band=0.0):
    """Relief of the seams, hems and the neck band, in millimetres."""
    rng = np.random.default_rng(seed)
    height = {name: np.zeros(p.shape[:2]) for name, p in surface.point.items()}
    for name, side, felled in SEAMS:
        d = surface.edge[name][side]
        wave = noise(d.shape[0 if side in ("left", "right") else 1], 3.1, 11.0, rng)
        if side in ("left", "right"):
            wave = wave[:, None]
        height[name] += pucker * wave * np.exp(-((d / 7.0) ** 2)) * ramp(d, 0.0, 2.5)
        height[name] -= 0.8 * fold * np.exp(-((d / 1.8) ** 2))
        if felled:
            height[name] += fold * ramp(d, 0.8, 2.6) * ramp(d, FELL + 2.4, FELL - 0.6)
    for name in (*pattern.NAMES[:2], *pattern.SLEEVES):
        d = surface.edge[name]["bottom"]
        height[name] += fold * ramp(d, TURN + 2.2, TURN - 0.8)
        wave = noise(d.shape[1], 3.3, 15.0, rng)
        height[name] += 0.8 * pucker * wave * np.exp(-(((d - TURN) / 9.0) ** 2))
    if band is not None:
        for name, side in OPENING.items():
            d = surface.edge[name][side]
            if band:
                # A neck cut back from the open edge, but not at the slit.
                d = np.minimum(surface.neck[name] - band, slit_distance(surface, name))
            height[name] += 1.5 * fold * ramp(d, BAND + 1.0, BAND - 1.0)
    return height


def crumple(surface, seed, depth, wave):
    """Low irregular creases between the hung folds, continuous over the seams."""
    rng = np.random.default_rng(seed)
    grid = rng.normal(size=(48, 48, 48))
    result = {}
    for name, p in surface.point.items():
        total = np.zeros(p.shape[:2])
        for octave, share in ((1.0, 0.62), (0.52, 0.38)):
            q = np.moveaxis(p, -1, 0) / (wave * octave) * np.array([1.0, 1.0, 0.72])[:, None, None]
            total += share * np.abs(map_coordinates(grid, q, order=3, mode="grid-wrap"))
        result[name] = depth * (total - total.mean())
    return result


def creases(surface, seed, depth, wear, *, every=1500.0, keen=6.0):
    """Keen creases that wear has pressed into the cloth, in millimetres.

    A crease runs straight for a few centimetres and turns at a point into
    the next one. The function gives for a piece how often creases lie at
    each place against the usual one in so many square millimetres, the angle
    at which they run on the flat cloth and how much that varies."""
    rng = np.random.default_rng(seed)
    result = {}
    for name in pattern.NAMES:
        g = surface.flat[name]
        often, angle, spread = (np.broadcast_to(k, g.shape[:2]).ravel() for k in wear(surface, name))
        area = np.prod([np.median(length(np.diff(g, axis=k))) for k in (0, 1)]) * often.sum()
        g = g.reshape(-1, 2)
        total = np.zeros(len(g))
        for start in rng.choice(len(g), round(area / every), p=often / often.sum()):
            at = g[start] + rng.uniform(-3.0, 3.0, 2)
            turn = angle[start] + spread[start] * rng.normal()
            high = depth * rng.uniform(0.35, 1.0) * rng.choice((-1.0, 1.0))
            chain = np.zeros(len(g))
            for _ in range(rng.integers(1, 5)):
                run = rng.uniform(16.0, 62.0)
                way = np.array([np.cos(turn), np.sin(turn)])
                near = np.flatnonzero((np.abs(g - at - 0.5 * run * way) < 0.5 * run + 4.0 * keen).all(1))
                d = g[near] - at
                t = np.clip(d @ way, 0.0, run)
                off = length(d - t[:, None] * way)
                fall = rng.uniform(0.35, 1.0)
                ridge = high * (1.0 + (fall - 1.0) * t / run) * np.exp(-off / (keen * rng.uniform(0.7, 1.3)))
                chain[near] = np.where(np.abs(ridge) > np.abs(chain[near]), ridge, chain[near])
                at = at + run * way
                high *= fall
                turn += rng.choice((-1.0, 1.0)) * rng.uniform(0.3, 1.1)
            total += chain
        edge = surface.edge[name]["bottom"] if name not in pattern.YOKES else surface.neck[name]
        result[name] = total.reshape(edge.shape) * ramp(edge, 6.0, 34.0)
    return result


class Panel:
    """Part of one piece at a chosen distance from the hung surface."""

    def __init__(self, surface, solver, name, rows=None, offset=0.0, trim=(0.0, 0.0)):
        self.surface, self.solver, self.name = surface, solver, name
        p = surface.point[name]
        self.trim = trim  # an open neck cut back downwards and aside
        if name in OPENING:
            self.chart = surface.fan(name, *trim)
        else:
            r = np.arange(p.shape[0]) if rows is None else np.arange(rows[0], rows[1] + 1)
            grid = np.meshgrid(r.astype(float), np.arange(float(p.shape[1])), indexing="ij")
            self.chart = np.stack(grid, -1)
        self.normal = unit(self.take(surface.normal[name]))
        self.offset = np.broadcast_to(offset, p.shape[:2]).astype(float)
        self.lift = self.take(self.offset)
        self.point = self.take(p) + self.lift[..., None] * self.normal
        self.flat = self.take(surface.flat[name])

    def take(self, field, chart=None):
        return take(field, self.chart if chart is None else chart)

    def emit(self, draw, chart):
        self.solver.attach(self.name, chart.reshape(-1, 2) / DETAIL)
        return draw

    def face(self, colour, grain):
        p, n = studio(self.point), studio(self.normal)
        yield self.emit(finish.surface(p, n, colour, False, grain), self.chart)

    def hem(self, dye, grain, thickness, *, side="bottom", span=slice(None), depth=TURN):
        """Round the cloth over its edge and lay the allowance against the inside."""
        p, n, chart, st = self.point, self.normal, self.chart, grain
        if side in ("left", "right"):
            p, n, chart, st = (a.swapaxes(0, 1) for a in (p, n, chart, st))
        if side == "right":
            p, n, chart, st = (a[::-1] for a in (p, n, chart, st))
        p, n, chart, st = (a[:, span] for a in (p, n, chart, st))
        flip = side == "left"
        p, n = studio(p), studio(n)
        for draw, at in finish.turn(p, n, chart, dye, flip, thickness, (0,), grain=st):
            yield self.emit(draw, at)
        # The allowance is wider than the visible return and ends in a fold.
        run = np.r_[0.0, np.cumsum(np.median(length(np.diff(p, axis=0)), axis=1))]
        k = max(2, int(np.searchsorted(run, depth)))
        inner = p[: k + 1] - n[: k + 1] * thickness * np.interp(run[: k + 1], [0.0, 0.8 * depth, depth], [1.0, 1.0, 0.45])[:, None, None]
        tint = np.broadcast_to(np.asarray(dye) * 0.62, inner.shape)
        yield self.emit(finish.surface(inner, -n[: k + 1], tint, not flip, st[: k + 1]), chart[: k + 1])

    def thread(self, chart, tint, pitch, radius, seed):
        """Hand stitches along a line given in rows and columns of the piece."""
        p = self.take(self.surface.point[self.name], chart)
        n = unit(self.take(self.surface.normal[self.name], chart))
        inside = ((chart >= self.chart.min((0, 1)) - 1e-6) & (chart <= self.chart.max((0, 1)) + 1e-6)).all(1)
        if self.name in pattern.YOKES:
            # A seam ends where this layer is cut back at the neck.
            inside &= self.take(self.surface.neck[self.name], chart) > self.trim[0] + 1.5
        if inside.sum() < 4:
            return
        p = p + self.take(self.offset, chart)[:, None] * n
        draw = running(studio(p)[inside], studio(n)[inside], tint, pitch, radius, seed, chart=chart[inside])
        yield self.emit(*draw)

    def band(self, distance):
        """Rows and columns beside the open neck, at one distance from its edge."""
        surface, name = self.surface, self.name
        down, aside = self.trim
        aside = aside + distance if name.startswith("front") else 0.0
        edge = surface.rim(name, down + distance, aside)
        return surface.locate(name, edge)[opened(name, surface.layout) :]

    def line(self, side, distance):
        return self.surface.line(self.name, side, distance)
