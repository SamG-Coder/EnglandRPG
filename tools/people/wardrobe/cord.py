"""Small tied flax cords. Sweep curved, laid plies in a transported frame."""

import numpy as np
from mesh import unit

from .panels import refine, resample, triangles
from .textile import cloth


SIDES = 17  # points in one ring round a cord


def line(nodes, radius, colour, turns=True, *, lay=1.68, deep=0.067):
    """A cord along a path. Its three strands go round by `lay` radians in a
    millimetre, and the grooves between them are so deep a share of it."""
    points = np.asarray(nodes, dtype=float)
    length = np.linalg.norm(np.diff(points, axis=0), axis=1).sum()
    count = max(12, round(length * 1.7))
    path = resample(refine(points, 6, 0)[None], count)[0]
    tangent = unit(np.gradient(path, axis=0))
    axis = np.eye(3)[np.argmin(abs(tangent[0]))]
    right = np.empty_like(path)
    for i, t in enumerate(tangent):
        axis = unit(axis - t * np.dot(axis, t))
        right[i] = axis
    up = np.cross(tangent, right)
    angle = np.linspace(0.0, 2 * np.pi, SIDES)[None, :, None]
    radial = np.cos(angle) * right[:, None] + np.sin(angle) * up[:, None]
    along = np.linspace(0, length, count + 1)[:, None, None]
    pitch = angle * 3 - along * lay
    strand = (1.0 + deep * np.cos(pitch)) if turns else 1.0
    g = path[:, None] + radial * (radius * strand)
    a, b = np.gradient(g, axis=(1, 0))
    normal = unit(np.cross(a, b))
    normal[:, 0] = normal[:, -1] = unit(normal[:, 0] + normal[:, -1])
    tri = triangles(np.arange(g.size // 3).reshape(g.shape[:2]))
    shade = 1 + 0.077 * np.cos(pitch) if turns else np.ones_like(radial)
    return cloth(
        g.reshape(-1, 3), normal.reshape(-1, 3), (shade * colour).reshape(-1, 3), tri, roughness=0.8
    )


def tie(pattern, points):
    """A cord emerges through two bound slits and ties just below the casing."""
    left, _, right, _ = pattern.cloth
    anchor = points[left.nodes[-3, 0]]
    tint = np.array([0.382, 0.265, 0.148])
    for panel, sign in ((left, -1), (right, 1)):
        p = points[panel.nodes[-3, 6]]
        # The buried end passes through the return into the channel.
        run = np.array(
            [
                p + [sign * 2, 0, -0.6],
                p + [0, 0, 4.9],
                p + [-sign * 5, -0.4, 7.1],
                anchor + [sign * 12, -1.8, 8.8],
                anchor + [sign, -4, 12],
            ]
        )
        yield line(run, 2.4, tint)
        t = np.linspace(0, 2 * np.pi, 13)
        edge = np.stack((3.3 * np.cos(t), 4.6 * np.sin(t), 0.55 * np.cos(t) + 3), axis=1)
        yield line(edge + p, 0.66, tint * 1.44, False)

    # The two bights have different lengths. The standing ends come around
    # one another over the knot before they drop under their own weight.
    curves = (
        [
            [0, -4, 11],
            [-8, -11, 17],
            [-16, -30, 25],
            [-22, -57, 28],
            [-20, -69, 30],
            [-13, -70, 31],
            [-8, -64, 31],
            [-8, -52, 32],
            [-9, -29, 29],
            [-4, -14, 21],
            [2, -7, 15],
        ],
        [
            [2, -6, 13],
            [14, -15, 18],
            [25, -31, 22],
            [28, -40, 24],
            [25, -45, 26],
            [18, -44, 28],
            [13, -36, 27],
            [9, -20, 23],
            [5, -11, 21],
            [-2, -6, 16],
        ],
        [
            [-6, -6, 12],
            [-2, 0, 14],
            [4, -2, 18],
            [7, -8, 16],
            [4, -12, 11],
            [-2, -10, 9],
            [-6, -5, 12],
            [-6, -4, 17],
            [-3, -8, 20],
            [2, -10, 19],
            [6, -8, 15],
        ],
        [[1, -4, 11], [-2, -17, 17], [1, -37, 24], [1, -65, 26], [-2, -85, 26], [-2, -103, 23]],
        [[4, -8, 15], [6, -22, 20], [5, -41, 26], [7, -62, 28], [12, -79, 27]],
    )
    for i, path in enumerate(curves):
        nodes = np.array(path) + anchor
        yield line(nodes, 2.43 if i == 2 else 2.12, tint * (0.96 + 0.037 * i))
        if i >= 3:
            tip = nodes[-1]
            for k in range(7):
                theta = k * 2 * np.pi / 7
                offset = np.array([np.cos(theta), 0.0, np.sin(theta)])
                tuft = [
                    tip + offset,
                    tip + offset * 1.75 - [0, 3, 0],
                    tip + offset * 3 - [0, 6 + 2 * np.cos(3 * theta), 0],
                ]
                yield line(tuft, 0.59, tint * 1.13, False)
