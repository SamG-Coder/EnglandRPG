"""Turned armhole seam shared by the linen and wool upper garments."""

import numpy as np
from mesh import unit

from . import finish, tailor
from .panels import ramp
from .seams import running

CAP = 64
HALF = tailor.AROUND // 2


def roll(piece):
    """Inset the sleeve head and turn the allowance back towards the body."""
    row, col = np.indices(piece.nodes.shape)
    u = (np.abs(col - tailor.CHEST // 2) - tailor.CHEST // 4) / HALF
    v = row / CAP
    # Signed distance in pattern courses, with the rolled side on the sleeve.
    depth = HALF * (np.hypot(u, v) - 1.0)
    lip = 3.5 * np.exp(-(((depth + 1.75) / 1.9) ** 2))
    lip -= 1.9 * np.exp(-(((depth - 0.19) / 0.92) ** 2))
    return lip * ramp(row, 5.0, 20.0)


def _sample(grid, chart):
    """Interpolate all seam attributes at the same fractional panel coordinates."""
    i, j = np.floor(chart).astype(int).T
    w, u = (chart[:, 0] - i)[:, None], (chart[:, 1] - j)[:, None]
    low = grid[i, j] * (1.0 - u) + grid[i, j + 1] * u
    high = grid[i + 1, j] * (1.0 - u) + grid[i + 1, j + 1] * u
    return low + w * (high - low)


def seams(pattern, dye):
    """A turned join runs over the crown without dividing the contact mesh."""
    piece = pattern.cloth[3]
    panel = pattern.base[piece.nodes]
    angle = np.linspace(0.17, np.pi - 0.17, 361)
    for side in tailor.SIDES:
        row = CAP * np.sin(angle)
        col = side * (tailor.CHEST / 4 - HALF * np.cos(angle))
        if side < 0:
            col += tailor.CHEST
        chart = np.column_stack((row, col))
        n = unit(_sample(piece.reference, chart))
        pos = _sample(panel, chart)
        across = unit(np.cross(n, np.gradient(pos, axis=0))) * side
        profile = np.array(
            [[-3.1, -0.81], [-2.4, 0.8], [-1.2, 1.5], [1.1, 1.4], [2.1, 0.7], [2.7, -0.83]]
        )
        g = pos + across * profile[:, 0, None, None] + n * profile[:, 1, None, None]
        uv = np.broadcast_to(_sample(piece.st, chart), g.shape[:-1] + (2,)).copy()
        uv[:, :, 0] += profile[:, 0, None]
        reverse = side < 0
        offset = np.broadcast_to(chart, uv.shape)
        yield (
            finish.surface(g, finish.normal_at(g, reverse, False), dye * 0.87, reverse, uv),
            offset,
        )
        yield running(g[2], n, dye * 1.58, 4.4, 0.32, 62 + side, chart=chart)
