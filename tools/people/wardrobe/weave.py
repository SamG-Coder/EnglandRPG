"""A coarse, welded simulation mesh under a full-resolution sewn garment.

WVE1 stores node positions in metres, one-sided clearance, free travel,
ordered quad cells and one bilinear attachment for each render vertex.
WVE2 appends one byte of sleeve support per node on tailored patterns.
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
        self.sewn = nodes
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

    def lace(self, draw, path, outward, radius, travel=1.8):
        """Simulate the length between two knots as a narrow strip.

        Both endpoints stay on their mount. The wound plies share the
        centre displacement so that turns cannot unzip under tension.
        """
        from mesh import unit

        path = np.asarray(path)
        tangent = unit(np.gradient(path, axis=0))
        width = np.cross(tangent, outward)
        # A lace entering a hole points directly through the hide. Carry
        # the strip orientation into the hole from the exposed span.
        length = np.linalg.norm(width, axis=1)
        valid = np.flatnonzero(length > 1.0e-5)
        if not len(valid):
            raise ValueError("No exposed span on lace")
        for k in np.flatnonzero(length <= 1.0e-5):
            width[k] = width[valid[np.abs(valid - k).argmin()]]
        across = unit(width)
        normal = unit(np.cross(across, tangent))
        strip = path[:, None, :] + np.array([-radius, radius])[None, :, None] * across[:, None, :]
        nodes = len(self.data) + np.arange(len(path) * 2).reshape(-1, 2)
        stroke = np.full(len(path), travel)
        # Lock the two stitches at each point. A sharp turn leaving an
        # eyelet may be shorter than the free travel of a hanging ply.
        stroke[[0, 1, -2, -1]] = 0.0
        header = np.column_stack(
            (
                village(strip.reshape(-1, 3)) * 0.001,
                np.repeat(stroke, 2) * 0.001,
                np.repeat(village(normal), 2, axis=0),
                np.repeat(stroke, 2) * 0.00022,
            )
        )
        self.data = np.vstack([self.data, header])
        self.cells = np.vstack([self.cells, quads(nodes)])
        # Use closest segment rather than assuming equal stitch spacing.
        edges = np.diff(village(path), axis=0)
        delta = draw[1][:, None, :3] * 1000.0 - village(path)[:-1]
        t = np.clip((delta * edges).sum(2) / np.sum(edges * edges, axis=1), 0.0, 1.0)
        nearest = np.argmin(np.sum((delta - t[..., None] * edges) ** 2, axis=2), axis=1)
        f = t[np.arange(len(nearest)), nearest]
        grid = Grid(nodes, np.arange(len(nodes)), np.arange(2), False)
        self.attachments.append(grid.coordinates(nearest + f, np.full_like(f, 0.5)))
        return draw

    def write(self, path, count, sleeves=None):
        mapping = np.concatenate(self.attachments)
        if len(mapping) != count or not np.isfinite(self.data).all() or len(self.data) > 65535:
            raise ValueError("Incomplete cloth attachment")
        header = b"WVE1" if sleeves is None else b"WVE2"
        with path.open("xb") as f:
            f.write(struct.pack("<4sIII", header, len(self.data), len(self.cells), len(mapping)))
            self.data.astype("<f4").tofile(f)
            self.cells.astype("<u2").tofile(f)
            mapping.astype("<u2").tofile(f)
            if sleeves is not None:
                weights = np.asarray(sleeves)[self.sewn]
                if weights.shape != (len(self.data),) or not np.all(
                    (weights >= 0.0) & (weights <= 1.0)
                ):
                    raise ValueError("Invalid sewn sleeve support")
                np.rint(255.0 * weights).astype("u1").tofile(f)
