"""A collarless linen shirt over the short braies and individual hose."""

import numpy as np
from mesh import unit, write_item

from . import finish, linen_folds, tailor
from .panels import normals, ramp, refine_grid
from .seams import running
from .weave import Weave

DYE = np.array([0.541, 0.403, 0.264])
DETAIL = 2


def face(part, points, ends, dye, seams=()):
    p = refine_grid(points[part.nodes], DETAIL)
    normal = unit(refine_grid(part.reference, DETAIL))
    # Use the same interpolant on both sides of a branch in the seam.
    # A cubic tangent across the branch depends on the next panel.
    row = 0 if ends == (-1,) else -1
    p[row, 1::2] = (p[row, 0:-2:2] + p[row, 2::2]) * 0.5
    normal[row, 1::2] = unit(normal[row, 0:-2:2] + normal[row, 2::2])
    uv = refine_grid(part.st, DETAIL)
    chart = np.moveaxis(np.indices(p.shape[:2]), 0, -1)
    if ends == (-1,):
        # Keep the cross-grain level over the chest. Individual
        # shoulder paths are longer than the course at the breastbone.
        z = p[:, :, 1]
        h = z - z[:1]
        uv[:, :, 1] = h + (uv[:, :, 1] - h) * ramp(z, 1350.0, 1560.0)
        # Distribute the change of circumference over the columns,
        # without pulling the two edges of the neckline apart.
        width = np.median(uv[:, -1, 0] - uv[:, 0, 0])
        uv[:, :, 0] = np.linspace(-0.5 * width, 0.5 * width, uv.shape[1])
    u, v = np.moveaxis(uv, -1, 0)
    pale = 0.034 * np.sin(0.079 * u + 0.43 * np.sin(0.012 * v)) + 0.016 * np.sin(
        0.178 * u + 0.018 * v
    )
    pale += 0.02 * np.sin(0.067 * v - 0.015 * u) + 0.024 * np.cos(0.018 * u - 0.019 * v)
    dust = ramp(p[:, :, 1], 778.0, 610.0) if ends == (0,) else 0.0
    crease = 1.0 + pale - 0.15 * dust
    yield finish.surface(p, normal, dye * crease[..., None], part.reverse, uv * 1.17), chart
    if ends == (-1,):
        yield from shirtband(p, normal, chart, dye)
        return
    yield from finish.turn(p, normal, chart, dye, part.reverse, thickness=1.64, ends=ends)
    for row in ends:
        k = 2 * DETAIL if row == 0 else -2 * DETAIL - 1
        yield running(p[k], normal[k], dye * 0.78, 4.2, 0.29, 34 + k, chart=chart[k])
    for col in seams:
        j = col * DETAIL
        # End the long seam before its return into the gusset.
        s = slice(None, -3 * DETAIL)
        yield running(p[s, j], normal[s, j], dye * 0.8, 4.3, 0.28, 298 + j, chart=chart[s, j])


def shirtband(p, normal, chart, dye):
    """Narrow doubled band around the neck and down both sides of the opening."""
    n = DETAIL * tailor.SLIT
    edge = 3 * DETAIL
    # The facing is laid back on the garment, rounded on the cut side.
    for col, step, rev in [(0, 1, False), (-1, -1, True)]:
        s = slice(-n - 1, None)
        q = np.arange(0, edge + 1)
        band = p[s][:, col + step * q]
        norm = normal[s][:, col + step * q]
        tape = chart[s][:, col + step * q]
        trim = np.interp(q, [0, 1, 2, edge - 1, edge], [0.18, 1.0, 1.35, 1.45, 0.29])
        g = band + norm * trim[None, :, None]
        yield finish.surface(g, finish.normal_at(g, rev, False), dye * 0.81, rev), tape
        yield running(g[:, -2], norm[:, -2], dye * 0.57, 3.2, 0.27, 19 + col, chart=tape[:, -2])
        yield from finish.turn(
            g.transpose(1, 0, 2),
            norm.transpose(1, 0, 2),
            tape.transpose(1, 0, 2),
            dye,
            not rev,
            thickness=1.72,
            ends=(0,),
        )
    # The collar crosses the ends of the two facings.
    t = slice(-edge - 1, None)
    lip = (
        p[t]
        + normal[t]
        * np.interp(np.arange(edge + 1), [0, 1, edge - 1, edge], [0.25, 1.61, 1.82, 1.63])[
            :, None, None
        ]
    )
    yield finish.surface(lip, finish.normal_at(lip, False, False), dye * 0.80, False), chart[t]
    yield from finish.turn(lip, normal[t], chart[t], dye * 0.81, False, thickness=2.24, ends=(-1,))
    yield running(lip[1], normal[t][1], dye * 0.58, 3.3, 0.27, 283, chart=chart[t][1])


def simulation(pattern, support):
    p = pattern.base
    z = p[:, 1]
    anchor = np.zeros(len(p), bool)
    anchor[pattern.cloth[3].nodes[-1]] = True
    anchor |= (z > 1450.0) & (np.abs(p[:, 0]) > 140.0) & (np.abs(p[:, 2]) < 30.0)
    skirt = ramp(z, 935.0, 640.0) * (1.0 - support)
    limit = 6.5 + 16.0 * skirt + 2.0 * support
    # Ease movement on the underarm seam, which lies between two limbs.
    close = (
        ramp(abs(p[:, 0]), 141.0, 176.0)
        * ramp(abs(p[:, 0]), 239.0, 189.0)
        * ramp(abs(p[:, 2]), 105.0, 43.0)
    )
    limit *= 1.0 - 0.74 * close
    room = ramp(z, 963.0, 1110.0) * ramp(z, 1320.0, 1190.0) * ramp(np.abs(p[:, 0]), 96.0, 157.0)
    limit += 14.0 * room
    limit *= 1.0 - 0.94 * close
    limit[anchor] = 0.0
    return Weave(pattern, p, limit, np.minimum(limit * 0.19, 1.8))


def make(folder, skin, under, delta):
    grids = tailor.shell(tailor.Cut(delta), skin, under)
    pattern, support = tailor.sew(grids)
    pattern.base = linen_folds.form(pattern, support, delta)
    pattern.normal = normals(pattern.base, pattern.faces)
    for piece in pattern.cloth:
        piece.reference = pattern.normal[piece.nodes]
    solver = simulation(pattern, support)

    def panels():
        for i, piece in enumerate(pattern.cloth):
            ends = (-1,) if i == 3 else (0,)
            seams = (
                [tailor.BODY // 4, 3 * tailor.BODY // 4]
                if i == 0
                else ([tailor.AROUND + tailor.HALF] if i != 3 else [])
            )
            yield from solver.panel(i, face(piece, pattern.base, ends, DYE, seams), DETAIL)

    name = "linen-shirt"
    item = write_item(folder, "shirt", name, panels())
    solver.write(folder / (name + ".cloth"), item["vertices"], support)
    return dict(item, fabric="linen", swatch="short-linen")
