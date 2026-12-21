"""Welded cloth grids. Keep pattern-space seams independent of simulation nodes."""

from dataclasses import dataclass

import numpy as np
from mesh import unit


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3 - 2 * t)


def resample(lines, steps):
    """Redistribute the edges of a fitted surface at roughly equal arc lengths."""
    result = []
    for line in lines:
        length = np.linalg.norm(np.diff(line, axis=0), axis=1)
        s = np.r_[0, np.cumsum(length)]
        values = np.linspace(0, s[-1], steps + 1)
        result.append(np.column_stack([np.interp(values, s, dim) for dim in line.T]))
    return np.array(result)


def refine(a, factor, axis):
    """Cubic interpolation inside a pattern. Preserve sewn endpoints exactly."""
    if factor == 1:
        return a
    p = np.moveaxis(a, axis, 0)
    n = (len(p) - 1) * factor
    i = np.minimum(np.arange(n + 1) // factor, len(p) - 2)
    t = (np.arange(n + 1) / factor - i).reshape((-1,) + (1,) * (p.ndim - 1))
    m = np.gradient(p, axis=0)
    a, b = p[i], p[i + 1]
    out = a + t * (
        m[i] + t * (3 * (b - a) - 2 * m[i] - m[i + 1] + t * (2 * (a - b) + m[i] + m[i + 1]))
    )
    out[-1] = p[-1]
    return np.moveaxis(out, 0, axis)


def refine_grid(grid, n):
    return refine(refine(grid, n, 1), n, 0)


def quads(grid):
    return np.stack((grid[:-1, :-1], grid[:-1, 1:], grid[1:, 1:], grid[1:, :-1]), -1).reshape(-1, 4)


def triangles(grid, reverse=False):
    q = quads(grid)
    return q[:, [[0, 1, 2], [0, 2, 3]]].reshape(-1, 3)[:, :: -1 if reverse else 1]


def accumulate(index, values, count):
    return np.column_stack([np.bincount(index, column, minlength=count) for column in values.T])


def normals(points, faces):
    a, b, c = points[faces].transpose((1, 0, 2))
    area = np.cross(b - a, c - a)
    return unit(sum(accumulate(i, area, len(points)) for i in faces.T))


@dataclass
class Piece:
    """Node grid, grain coordinates and winding of a flat-cut piece."""

    nodes: np.ndarray
    st: np.ndarray
    reverse: bool = False
    reference: np.ndarray | None = None


class Pattern:
    def __init__(self):
        self.cloth = []
        self._nodes = []
        self._count = 0

    def add(self, grid, width, height, reverse=False):
        h, w, _ = grid.shape
        nodes = np.arange(h * w).reshape(h, w) + self._count
        self._count += h * w
        self._nodes.append(grid.reshape(-1, 3))
        u, v = np.meshgrid(np.linspace(0, width, w), np.linspace(0, height, h))
        piece = Piece(nodes, np.stack((u, v), -1), reverse)
        self.cloth.append(piece)
        return nodes

    def sew(self):
        """Collapse only coincident edges of the cut. Do not weld near contacts."""
        raw = np.concatenate(self._nodes)
        _, indices, mapping = np.unique(
            np.round(raw, 5), axis=0, return_index=True, return_inverse=True
        )
        self.base = raw[indices]
        for part in self.cloth:
            part.nodes = mapping[part.nodes]
        self.cells = np.concatenate(
            [quads(part.nodes[:, ::-1] if part.reverse else part.nodes) for part in self.cloth]
        )
        self.faces = np.concatenate([triangles(part.nodes, part.reverse) for part in self.cloth])
        self.normal = normals(self.base, self.faces)
        if (np.linalg.norm(self.normal, axis=1) < 0.5).any():
            raise ValueError("Degenerate panel in fitted garment")
        for part in self.cloth:
            part.reference = self.normal[part.nodes]
        return self
