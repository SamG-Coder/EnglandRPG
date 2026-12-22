"""A narrow leather girdle fitted around the belted cote, in millimetres."""

import numpy as np
from mesh import unit, write_item

from . import finish, fit, leather, textile, wear
from .cord import line
from .panels import Pattern, ramp, refine_grid
from .seams import running
from .weave import Weave

COLUMNS = 256
ROWS = 8
WIDTH = 24.0
THICKNESS = 2.25
DETAIL = 2
HIDE = np.array([0.088, 0.032, 0.014])
TWINE = np.array([0.120, 0.072, 0.035])


def level(angle, delta):
    """One slightly dropped line shared by the belt and the gathers."""
    return 1001.0 + 0.674 * delta + 4.0 * np.sin(angle) + 2.0 * np.cos(angle)


def cut(torso, delta):
    # Intersect each direction with the convex envelope of the actual
    # cloth across the whole band. A stiff strap bridges the hollows.
    a = np.linspace(np.pi / 2, 2.5 * np.pi, COLUMNS, endpoint=False)
    directions = np.column_stack((np.cos(a), np.sin(a)))
    centre = level(a, delta)
    levels = centre.mean() + np.arange(-21.0, 22.0, 3.0)
    radii = fit.support(
        torso.reshape(-1, 3),
        levels,
        np.zeros((len(levels), 2)),
        directions,
        np.full(len(levels), THICKNESS + 3.1),
        halfwidth=6.8,
    )
    # Taper over the hips. A single cylindrical section would float off
    # the upper edge, or cut through the coat at the bottom of the belt.
    radii = fit.soften(fit.soften(radii, 3, axis=1, loop=True), 3)
    fraction = np.linspace(-1.0, 1.0, ROWS + 1)[:, None]
    height = centre + fraction * (WIDTH * 0.5)
    radius = fit.interpolate(radii[..., None], levels, height)[..., 0]
    radius += 0.28 * (1.0 - fraction**2)
    radius += 6.9 * ramp(abs(np.cos(a)), 0.57, 0.91) * ramp(fraction, 0.7, -1.0)
    xy = radius[..., None] * directions
    grid = np.dstack([xy, height])
    grid = np.concatenate([grid, grid[:, :1]], axis=1)
    pattern = Pattern()
    pattern.add(fit.studio(grid), 1.0, 1.0)
    # A strap is cut straight. Bending it does not lengthen either edge.
    length = fit.arc_distance(grid[ROWS // 2], 0)
    pattern.cloth[0].st = np.stack(np.broadcast_arrays(length, fit.arc_distance(grid, 0)), -1)
    return pattern.sew()


class Front:
    """Use distances along the bent leather for both fittings and their ties."""

    def __init__(self, pattern):
        self.grid = pattern.base[pattern.cloth[0].nodes]
        self.s = fit.arc_distance(self.grid[ROWS // 2], 0)
        self.s -= self.s[COLUMNS // 2]
        self.out = finish.normal_at(self.grid)

    def project(self, along, up, lift):
        x, y, z = np.broadcast_arrays(along, up, lift)
        row = (0.5 + y / WIDTH) * ROWS
        col = np.interp(x, self.s, np.arange(COLUMNS + 1))
        i = np.clip(np.floor(row).astype(int), 0, ROWS - 1)
        j = np.clip(np.floor(col).astype(int), 0, COLUMNS - 1)
        u = (col - j)[..., None]

        def sample(v):
            a = (1.0 - u) * v[i, j] + u * v[i, j + 1]
            b = (1.0 - u) * v[i + 1, j] + u * v[i + 1, j + 1]
            w = (row - i)[..., None]
            return a + w * (b - a)

        position = sample(self.grid) + z[..., None] * unit(sample(self.out))
        return position, np.stack([row, col], -1)


def strap(pattern):
    piece = pattern.cloth[0]
    points = refine_grid(pattern.base[piece.nodes], DETAIL)
    n = finish.normal_at(points)
    chart = np.moveaxis(np.indices(points.shape[:2]), 0, -1) / DETAIL
    uv = refine_grid(piece.st, DETAIL)
    x, y = np.moveaxis(uv, -1, 0)
    shade = 1.0 + 0.085 * np.sin(0.083 * x) - 0.22 * ramp(abs(y - 12.0), 9.0, 12.0)
    shade += 0.11 * leather.wear_field(points, 8.0) + 0.073 * leather.wear_field(
        points, 2.4
    )
    yield finish.surface(points, n, HIDE * shade[..., None], False, uv), chart
    yield from finish.turn(points, n, chart, HIDE, False, THICKNESS)
    for k in (2, -3):
        yield running(points[k], n[k], TWINE, 4.5, 0.25, 93 + k, chart=chart[k])


def end(front):
    """A tapered end passes through a separate arched leather keeper."""
    along = np.linspace(-147.0, -16.25, 116)[None]
    width = np.linspace(-1.0, 1.0, 17)[:, None]
    taper = np.clip((along + 147.0) / 18.0, 0.0, 1.0)
    up = width * (1.1 + 9.6 * np.sin(1.57 * taper**0.76))
    up -= 4.2 * ramp(along, -57.0, -147.0)
    lift = 2.43 + 1.62 * ramp(along, -38.0, -15.0) + 3.4 * ramp(along, -77.0, -147.0)
    g, chart = front.project(along, up, lift)
    # The fourth hole lies under the keeper. Roll the rims and leave a
    # little of the underlying strap visible down each passage.
    centres = [(8, j) for j in (23, 43, 62, 82, 102)]
    faces, rims = leather.punch(g, centres, radius=2.15)
    n = finish.normal_at(g, loop=False)
    uv = np.stack(np.broadcast_arrays(along, up), -1)
    shade = 1.14 + 0.13 * leather.wear_field(g, 4.1) - 0.22 * width**4
    for row, col, _ in rims:
        shade[row, col] *= 1.28
    yield (
        textile.cloth(
            g.reshape(-1, 3),
            n.reshape(-1, 3),
            HIDE * shade.reshape(-1, 1),
            faces,
            uv.reshape(-1, 2),
        ),
        chart,
    )
    for row, col, _ in rims:
        yield from leather.edge_wall(
            g[row, col], n[row, col], chart[row, col], False, HIDE * 0.54
        )
    yield from finish.turn(g, n, chart, HIDE, False, 2.06)
    yield from finish.turn(
        g.transpose(1, 0, 2),
        n.transpose(1, 0, 2),
        chart.transpose(1, 0, 2),
        HIDE,
        True,
        2.06,
    )
    for k in (1, -2):
        yield running(g[k], n[k], TWINE, 3.8, 0.25, 113 + k, chart=chart[k])
    # Turn over both edges of the broad strap and stitch to the back.
    t = np.linspace(-1.0, 1.0, 29)[:, None]
    u = np.linspace(-56.0, -47.0, 8)[None]
    v = 13.2 * np.sin(t * 1.98)
    lift = 5.36 - 6.0 * ramp(abs(t), 0.48, 1.0)
    g, chart = front.project(u, v, lift)
    n = finish.normal_at(g, loop=False)
    uv = np.stack(np.broadcast_arrays(u, 19.0 * t), -1)
    yield finish.surface(g, n, HIDE * 0.85, False, uv), chart
    yield from finish.turn(
        g.transpose(1, 0, 2),
        n.transpose(1, 0, 2),
        chart.transpose(1, 0, 2),
        HIDE,
        True,
        1.73,
    )
    for j in (1, -2):
        yield running(g[:, j], n[:, j], TWINE, 3.1, 0.29, 47 + j, chart=chart[:, j])
    # The broad strap doubles around the pin bar. Leave a slit through
    # the middle of the fold for the eye of the tongue to rotate.
    angle = np.linspace(-1.90, 2.41, 31)[None]
    for side in (-1, 1):
        along = -11.0 + 4.2 * np.sin(angle)
        up = side * np.linspace(2.8, 10.8, 9)[:, None]
        lift = 5.7 + 4.2 * np.cos(angle)
        g, chart = front.project(along, up, lift)
        n = finish.normal_at(g, side < 0, False)
        grain = np.stack(np.broadcast_arrays(angle * 3.14, up), -1)
        yield finish.surface(g, n, HIDE * 0.93, side < 0, grain), chart
        yield from finish.turn(g, n, chart, HIDE, side < 0, 1.44)


def buckle(front):
    """A forged D frame with a straight pin bar and a curved tongue."""
    angle = np.linspace(-np.pi / 2, np.pi / 2, 24)
    arc = np.column_stack([-8.0 + 25.0 * np.cos(angle), 15.1 * np.sin(angle)])
    bar = [[-11, 12], [-11, 6], [-11, 0], [-11, -6], [-11, -12]]
    u, v = np.vstack([bar[2:], arc, bar[:3]]).T
    frame, _ = front.project(u, v, 4.6 - 0.10 * u)
    eye = np.linspace(2.5 * np.pi, 0.5 * np.pi, 18)
    pin, _ = front.project(
        np.r_[-11.0 + 2.79 * np.cos(eye), -7, -2.5, 6, 14, 17, 19],
        np.r_[np.zeros(len(eye)), 0, 0, 0, -0.1, -0.2, -0.45],
        np.r_[5.7 + 2.79 * np.sin(eye), 7.5, 5.5, 4.2, 5.4, 5.97, 5.31],
    )
    # Keep the hardware in its own material slot. It follows the waist,
    # with no flexible nodes or leather normal map on the metal.
    for path, radius in [(frame, 1.85), (pin, 1.21)]:
        _, vertices, triangles = line(
            path, radius, np.array([0.031, 0.025, 0.018]), False
        )
        rust = leather.wear_field(vertices[:, :3] * 1000, 1.43)
        vertices[:, :3] += vertices[:, 4:7] * (0.000107 * rust[:, None])
        vertices[:, 8:11] *= 1.0 + 0.26 * rust[:, None]
        vertices[:, 3] = np.clip(0.39 - 0.08 * rust, 0.27, 0.68)
        vertices[:, 7] = 0.084
        yield ("metal", "lower"), vertices, triangles


def make(folder, torso, delta):
    pattern = cut(torso, delta)
    front = Front(pattern)
    x, _, depth = pattern.base.T
    travel = 1.8 * (1.0 - ramp(depth, 112.0, 159.0) * ramp(abs(x), 88.0, 59.0))
    travel[pattern.cloth[0].nodes[:, COLUMNS // 2]] = 0.0
    solver = Weave(pattern, pattern.base, travel, travel * 0.21)

    def layers():
        for part in (strap(pattern), end(front)):
            for layer, v, t in solver.panel(0, part, 1):
                v[:, 12:14] *= textile.REPEAT / leather.REPEAT
                wear.girdle(v)
                yield layer, v, t

    name = "leather-girdle"
    item = write_item(folder, "girdle", name, layers())
    solver.write(folder / (name + ".cloth"), item["vertices"])
    leather.swatch(folder / "calfskin.maps")
    yield dict(item, fabric="leather", swatch="calfskin")
    yield write_item(folder, "buckle", "iron-buckle", buckle(front))
