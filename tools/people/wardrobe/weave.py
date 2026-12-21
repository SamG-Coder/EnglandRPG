"""A coarse, welded simulation mesh under a full-resolution sewn garment.

WVE1 stores node positions in metres, one-sided clearance, free travel,
ordered quad cells and one bilinear attachment for each render vertex.
"""

import struct
from dataclasses import dataclass

import numpy as np
from exterior import village

from .panels import quads


def stations(end, step, landmarks=()):
    """Keep all seams, including ends of inserts, on simulation rows."""
    stops = sorted({0, end, *landmarks})
    return np.r_[
        np.concatenate([np.arange(a, b, step) for a, b in zip(stops[:-1], stops[1:], strict=True)]),
        end,
    ]


@dataclass
class Grid:
    nodes: np.ndarray
    rows: np.ndarray
    columns: np.ndarray
    reverse: bool

    def coordinates(self, row, col):
        def axis(stations, t):
            x = np.clip(t, 0, stations[-1])
            i = np.minimum(np.searchsorted(stations, x, side="right") - 1, len(stations) - 2)
            return i, np.rint((x - stations[i]) / (stations[i + 1] - stations[i]) * 65535)

        i, v = axis(self.rows, row)
        j, u = axis(self.columns, col)
        g = self.nodes
        return np.column_stack([g[i, j], g[i, j + 1], g[i + 1, j], g[i + 1, j + 1], u, v]).astype(
            "<u2"
        )


class Weave:
    def __init__(self, pattern, points, travel, clearance, row_step=4, col_step=4, joins=()):
        self.panels = []
        self.attachments = []
        for p in pattern.cloth:
            h, w = p.nodes.shape
            rows = stations(h - 1, row_step, [a for a in joins if a < h - 1])
            columns = stations(w - 1, col_step)
            self.panels.append(Grid(p.nodes[np.ix_(rows, columns)], rows, columns, p.reverse))
        nodes = np.unique(np.concatenate([g.nodes.ravel() for g in self.panels]))
        if len(nodes) > 65535:
            raise ValueError("Too many simulated nodes")
        for g in self.panels:
            g.nodes = np.searchsorted(nodes, g.nodes)
        self.cells = np.concatenate(
            [quads(g.nodes[:, ::-1] if g.reverse else g.nodes) for g in self.panels]
        )
        self.data = np.column_stack(
            [
                village(points[nodes]) * 0.001,
                travel[nodes] * 0.001,
                village(pattern.normal[nodes]),
                clearance[nodes] * 0.001,
            ]
        )

    def panel(self, idx, layers, n):
        for draw, chart in layers:
            index = chart.reshape(-1, 2) / n
            if len(index) != len(draw[1]):
                raise ValueError("Incomplete garment seam")
            self.attachments.append(self.panels[idx].coordinates(index[:, 0], index[:, 1]))
            yield draw

    def fixed(self, layers):
        """Fasten a small accessory to the nearest fixed node of the casing."""
        locked = np.flatnonzero(self.data[:, 3] == 0)
        if not len(locked):
            raise ValueError("No fixed point on the garment")
        for layer, v, t in layers:
            k = locked[np.argmin(np.linalg.norm(self.data[locked, :3] - v[:, :3].mean(0), axis=1))]
            self.attachments.append(np.tile(np.array([k, k, k, k, 0, 0], "<u2"), (len(v), 1)))
            yield layer, v, t

    def write(self, path, count):
        mapping = np.concatenate(self.attachments)
        if len(mapping) != count or not np.isfinite(self.data).all():
            raise ValueError("Incomplete cloth attachment")
        with path.open("xb") as f:
            f.write(struct.pack("<4sIII", b"WVE1", len(self.data), len(self.cells), len(mapping)))
            self.data.astype("<f4").tofile(f)
            self.cells.astype("<u2").tofile(f)
            mapping.astype("<u2").tofile(f)
