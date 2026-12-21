"""A pair of separately fitted, side-laced turnshoes with soft quarters."""

import numpy as np
from mesh import unit, write_item

from . import finish, last, leather, textile
from .chart import check_chart, unroll
from .cord import line
from .panels import ramp, refine_grid, triangles
from .seams import running
from .weave import Weave

DYE = np.array([0.175, 0.067, 0.027])
EDGE = np.array([0.087, 0.039, 0.018])
TWINE = np.array([0.211, 0.127, 0.072])
N = 3


def sole(border, reverse):
    """Roll the edge into the bottom. The last sets the footprint and spring."""
    x, y, z = border.T
    centre = np.array([89.0 * np.sign(x.mean()), -64.0])
    xy = border[:, [0, 2]]
    normal = unit(xy - centre)
    stages = [
        (0.0, 0.0),
        (0.9, 0.46),
        (1.44, 1.25),
        (1.59, 2.2),
        (1.31, 4.3),
        (0.6, 5.35),
        (-0.34, last.LEATHER),
    ]
    p = np.array(
        [
            border + np.column_stack([normal[:, 0] * r, np.full(len(y), -d), normal[:, 1] * r])
            for r, d in stages
        ]
    )
    # The boundary is shared with the upper. Inset courses follow the
    # changing contact height, keeping the inner arch out of the dirt.
    base = p[-1, :, [0, 2]].T
    inner = centre + (base - centre) * np.linspace(0.98, 0.018, 30)[:, None, None]
    fill = np.stack(
        [inner[..., 0], last.SOLES + last.spring(-inner[..., 1]), inner[..., 1]], axis=2
    )
    p = np.concatenate((p, fill))
    norms = finish.normal_at(p, not reverse)
    shades = np.r_[[0.74, 0.86, 1.14, 0.85, 1.09, 0.96, 0.79], np.full(len(fill), 0.81)]
    paint = EDGE * shades[:, None, None]
    yield finish.surface(p, norms, paint, not reverse, p[:, :, [0, 2]])
    tip = np.vstack([p[-1, :-1], [centre[0], last.SOLES + last.spring(-centre[1]), centre[1]]])
    norm = np.tile([0.0, -1.0, 0.0], (len(tip), 1))
    idx = np.arange(len(tip) - 1)
    faces = np.column_stack((idx, np.roll(idx, -1), np.full(len(idx), len(idx))))
    yield textile.cloth(
        tip, norm, EDGE * 0.81, faces if reverse else faces[:, ::-1], tip[:, [0, 2]]
    )


def perforate(panel, unit_size, reverse):
    """Cut actual holes through the facing and bridge each rim to the inside."""
    columns = panel.shape[1]
    ids = np.arange(np.prod(panel.shape[:2])).reshape(panel.shape[:2])
    keep = np.ones((len(panel) - 1, columns - 1), dtype=bool)
    loops = []
    for u in last.HOLES * unit_size:
        for v in (3 * unit_size, columns - 1 - 3 * unit_size):
            # The sixteen points of the square cut become a round edge.
            r = 2
            dv = np.r_[
                np.arange(-r, r), np.full(2 * r, r), np.arange(r, -r, -1), np.full(2 * r, -r)
            ]
            du = np.roll(dv, -2 * r) * -1
            row, col = u + du, v + dv
            point = panel[u, v]
            along = unit(panel[u, v + 1] - panel[u, v - 1])
            up = unit(panel[u + 1, v] - panel[u - 1, v])
            up = unit(up - along * np.dot(along, up))
            ring = unit(dv[:, None] * along + du[:, None] * up)
            panel[row, col] = point + 1.99 * ring
            keep[u - r : u + r, v - r : v + r] = False
            loops.append((np.r_[row, row[0]], np.r_[col, col[0]], point.copy()))
    faces = triangles(ids, reverse).reshape(*keep.shape, 2, 3)[keep].reshape(-1, 3)
    return faces, loops


def edge_wall(p, n, q, sign):
    depth = np.array([0.0, 0.32, 1.65, 2.18])[:, None, None]
    rim = p[None] - depth * n[None]
    norm = finish.normal_at(rim, sign, False)
    yield finish.surface(rim, norm, EDGE, sign), np.broadcast_to(q, (*rim.shape[:2], 2))


def burnish(g, normal):
    x, y, z = np.moveaxis(g, -1, 0)
    # Dull dust at the sole, rubbed crease highlights over the toes, slight
    # differences in colour between the upper and stitched extension.
    toe = np.clip((z - 110.0) / 86.0, 0.0, 1.0)
    dust = np.clip((14.0 - y + 2.0 * np.sin(x * 0.3 + z * 0.11)) / 23.0, 0.0, 1.0)
    # Crease troughs hold darker wax and ridges are rubbed satin by use.
    lower = np.gradient(normal, axis=0)
    curve = np.sum(lower * unit(np.gradient(g, axis=0)), axis=2)
    polish = np.clip(curve, -0.38, 0.35)
    tint = (1.0 + 0.165 * toe + 0.61 * polish + 0.041 * np.sin(0.079 * x + 0.051 * z)) * np.where(
        y > 115.0, 0.91, 1.0
    )
    # A matte band of road dust collects in the crease above the sole.
    # Broken edges and narrow ridges on the vamp lose dye first.
    speck = leather.wear_field(g, 1.48)
    patch = leather.wear_field(g, 6.2)
    dirt = np.clip(dust * (0.38 + 0.35 * speck + 0.22 * patch), 0.0, 1.2)
    dirt += np.maximum(speck + 0.55 * patch - 1.27, 0.0) * np.clip(1.0 - y / 28.0, 0.0, 1.0)
    fold = z + 0.19 * (np.abs(x) - 85.0) + 1.95 * np.sin(0.104 * x + 0.34) + 0.93 * patch
    pressure = np.exp(-(((x - np.sign(x) * 86.0) / 46.0) ** 4)) * np.clip(
        (y - 11.0) / 29.0, 0.0, 1.0
    )
    stain = np.exp(-(((fold - 118.0) / 3.1) ** 2)) + 0.63 * np.exp(-(((fold - 135.0) / 2.1) ** 2))
    tint *= 1.0 - 0.34 * pressure * stain + 0.043 * patch + 0.012 * speck
    colour = DYE * tint[..., None] + np.array([0.091, 0.073, 0.055]) * dirt[..., None]
    roughness = np.clip(0.93 + 0.06 * dust - 0.022 * toe - 0.23 * polish, 0.73, 1.0)
    return colour, roughness


def wrap(piece, points, reverse):
    g = refine_grid(points[piece.nodes], N)
    chart = np.moveaxis(np.indices(g.shape[:2]), 0, -1)
    faces, holes = perforate(g, N, reverse)
    normal = finish.normal_at(g, reverse, False)
    colour, roughness = burnish(g, normal)
    # Keep the seam welded for motion. Split only the material chart.
    row = last.JOIN * N
    upper = faces.min(1) >= row * g.shape[1]
    for start, end, mask in [(0, row, ~upper), (row, len(g) - 1, upper)]:
        section = slice(start, end + 1)
        outline = points[piece.nodes[start // N : end // N + 1]]
        uv = refine_grid(unroll(outline), N)
        check_chart(uv)
        local = faces[mask] - start * g.shape[1]
        yield (
            textile.cloth(
                g[section].reshape(-1, 3),
                normal[section].reshape(-1, 3),
                colour[section].reshape(-1, 3),
                local,
                uv.reshape(-1, 2),
                roughness=roughness[section].ravel(),
            ),
            chart[section],
        )
    for row, col, _ in holes:
        yield from edge_wall(g[row, col], normal[row, col], chart[row, col], reverse)
    start = last.THROAT * N
    for j in [0, -1]:
        yield from edge_wall(g[start:, j], normal[start:, j], chart[start:, j], reverse != (j == 0))
        k = 4 if j == 0 else -5
        yield running(g[start:, k], normal[start:, k], TWINE, 4.3, 0.29, 3, chart=chart[start:, k])
    for h in [2 * N, last.JOIN * N - 3, last.JOIN * N + 3, -5]:
        yield running(g[h], normal[h], TWINE, 4.1, 0.27, 420 + h, chart=chart[h])
    # A separate, turned top edge. Keep the throat open between the facings.
    yield from finish.turn(g, normal, chart, DYE, reverse, thickness=2.18, ends=(-1,))


def lacing(p, sign, weave):
    """Cross the opening on the outside and return between facing and foot."""
    tint = DYE * 0.92
    out = np.array([-sign, 0.0, 0.13])
    route = []
    for k in last.HOLES:
        a, b = p[k, 3], p[k, -4]
        mid = 0.5 * (a + b)
        peak = max(np.dot(a, out), np.dot(b, out)) - np.dot(mid, out)
        route.extend(
            [
                a - out * 2.6,
                a,
                a + out * 2.65,
                mid + out * (peak + 4.0),
                b + out * 2.65,
                b,
                b - out * 2.55,
            ]
        )
    # Split at each turn so the leather lace stays in the punched channels.
    for i in range(len(last.HOLES)):
        path = route[7 * i : 7 * i + 7]
        yield weave.lace(line(path, 1.13, tint, False), path, out, 1.13, 0.74)
        if i:
            start = route[7 * i - 1]
            end = route[7 * i]
            yield from weave.fixed(
                [line([start, (start + end) * 0.5 - out * 1.4, end], 1.13, tint, False)]
            )
    mid = route[-4]
    for s in (-1.0, 1.0):
        phi = np.linspace(-0.8, 2.0 * np.pi + 0.5, 16)
        offset = np.stack(
            [
                -(2.0 + 1.75 * np.sin(phi)) * sign,
                2.5 * np.cos(phi) + 1.6,
                1.2 * s + 0.84 * np.sin(phi * 2.0),
            ],
            1,
        )
        yield from weave.fixed([line(mid + offset, 1.08, DYE * 0.91, False)])
    for s in (-1.0, 1.0):
        tail = [
            mid,
            mid + [0.0, 3.0, 2.5 * s],
            mid + [-2.0 * sign, 6.0, 7.0 * s],
            mid + [-6.0 * sign, 4.0, 13.0 * s],
            mid + [-9.0 * sign, -4.0, 17.0 * s],
            mid + [-11.0 * sign, -18.0 - s * 8.0, 19.0 * s],
        ]
        yield weave.lace(line(tail, 1.35, DYE, False), tail, out, 1.35, 2.65)


def make(folder, skin, under, sign):
    pattern = last.cut(skin, under, sign)
    points = pattern.base
    piece = pattern.cloth[0]
    p = points[piece.nodes]
    z = points[:, 1]
    travel = 1.65 + 1.85 * np.clip((z - 65.0) / 95.0, 0.0, 1.0)
    # The vamp is stretched taut over the instep. Allow the soft upper
    # and the folds at the sides to move more than this reinforced turn.
    hinge = ramp(points[:, 2], 7.0, 40.0) * (1.0 - ramp(z, 88.0, 130.0))
    travel *= 1.0 - 0.91 * hinge
    travel[z < 20.0] = 0.0
    travel[piece.nodes[:, [0, 3, -4, -1]]] = 0.0
    closure = Weave(
        pattern,
        points,
        travel,
        travel * 0.18,
        row_step=3,
        col_step=3,
        joins=(last.THROAT, last.JOIN),
    )

    def panels():
        yield from closure.panel(0, wrap(piece, points, piece.reverse), N)
        yield from closure.fixed(sole(refine_grid(p[:2], N)[0], piece.reverse))
        yield from lacing(p, sign, closure)

    def layers():
        for layer, v, t in panels():
            v[:, 12:14] *= textile.REPEAT / leather.REPEAT
            v[:, 7] = 0.039
            yield layer, v, t

    slot = "boot-left" if sign > 0 else "boot-right"
    name = "laced-" + slot
    item = write_item(folder, slot, name, layers())
    closure.write(folder / (name + ".cloth"), item["vertices"])
    leather.swatch(folder / "calfskin.maps")
    return dict(item, fabric="leather", swatch="calfskin")
