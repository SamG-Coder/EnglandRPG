"""The plain linen that covers a woman from below the neck to the knee.

It takes the place of her skin there. The body of the generator is only used
to find how far she reaches, then a smooth cloth is laid over the whole of it
and the skin below is left out of the file. So no file of her holds a naked
body, whatever she wears over this. Millimetres on the Village axes.
"""

import numpy as np
from mesh import unit, vertex, write_item
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

TAG = 11  # marks the page, as 10 marks the lining of the men
LINEN = (0.54, 0.47, 0.37)
STEP = 5.0  # of the grid
SPAN = 9.0  # the cloth lies smooth over whatever is smaller
STAND = 1.5
OVERLAP = 12.0  # skin that goes on under the edge of the cloth
KNEE = 462.0
LEG = 0.414  # the share of her height by which a knee moves
REACH = 0.24  # no hip lies further out, in metres


def neckline(x, h):
    """Upper edge at each distance from the middle. Smock and kirtle are cut
    a little higher."""
    return 1352.0 + 0.94 * h + 74.0 * np.clip((np.abs(x) - 45.0) / 75.0, 0.0, 1.0) ** 1.5


def knee(h):
    """Where the cloth ends. The knee of a short woman lies lower."""
    return KNEE + LEG * min(h, 0.0)


def field(points, normals, low, high):
    """Distance to a surface of points, positive outside, made smooth."""
    size = np.ceil((high - low) / STEP).astype(int) + 1
    grid = np.stack(np.meshgrid(*(np.arange(n) for n in size), indexing="ij"), -1) * STEP + low
    _, near = cKDTree(points).query(grid.reshape(-1, 3), k=4, workers=4)
    away = np.einsum("ijk,ijk->ij", grid.reshape(-1, 1, 3) - points[near], normals[near]).mean(1)
    away = np.clip(away, -4 * SPAN, 4 * SPAN).reshape(size)
    return gaussian_filter(away, SPAN / STEP)


def make(points, normals, arm, h):
    """Points, directions and triangles of the cover, and the places it hides
    among the given ones. `arm` is the share of each place in an arm."""
    from skimage.measure import marching_cubes

    level, end = neckline(points[:, 0], h), knee(h)
    own = (arm < 0.6) & (points[:, 2] > end - 40) & (points[:, 2] < level + 40)
    p, n = points[own], normals[own]
    low, high = p.min(0) - 25.0, p.max(0) + 25.0
    v, t, _, _ = marching_cubes(field(p, n, low, high), STAND, gradient_direction="ascent")
    v = v * STEP + low
    away, near = cKDTree(p).query(v)
    keep = (away < 16.0) & (arm[own][near] < 0.45) & (v[:, 2] > end) & (v[:, 2] < neckline(v[:, 0], h))
    t = t[keep[t].all(1)]
    t = whole(t, len(v))
    used, t = np.unique(t, return_inverse=True)
    v, t = v[used], t.reshape(-1, 3)
    way = np.zeros_like(v)
    face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    for k in range(3):
        np.add.at(way, t[:, k], face)
    way = unit(way)
    out = np.einsum("ij,ij->i", way, n[cKDTree(p).query(v)[1]])
    if np.median(out) < 0:
        way, t = -way, t[:, ::-1]
    # Skin stays only near the open edges of the cloth.
    pairs = np.sort(t[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2), axis=1)
    pairs, count = np.unique(pairs, axis=0, return_counts=True)
    edge = np.unique(pairs[count == 1])
    far = cKDTree(v[edge]).query(points)[0] > OVERLAP
    below = cKDTree(v).query(points)[0] < 30.0
    inside = (arm < 0.45) & (points[:, 2] > end) & (points[:, 2] < level)
    return v, way, t, far & below & inside


def whole(t, count):
    """The triangles of the largest piece."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    i, j = t[:, [0, 1]].ravel(), t[:, [1, 2]].ravel()
    part = connected_components(coo_matrix((np.ones(len(i)), (i, j)), (count, count)))[1][t[:, 0]]
    return t[part == np.bincount(part).argmax()]


def page(v, n):
    """As a page of an export."""
    out = np.zeros((len(v), 12), "<f4")
    out[:, :3] = v[:, (0, 2, 1)] * [0.001, 0.001, -0.001]
    out[:, 3] = TAG
    out[:, 4:7] = n[:, (0, 2, 1)] * [1, 1, -1]
    out[:, 8:11] = LINEN
    out[:, 11] = 0.86
    return out


def item(folder, v, t, pose):
    """Write it in the standing pose."""
    v = pose.apply(v)
    if np.abs(v[:, 0]).max() > REACH:
        raise ValueError("The pose takes her hip for an arm")
    p, n = (v[:, k][:, (0, 2, 1)] * [1, -1, 1] for k in (slice(0, 3), slice(4, 7)))
    return write_item(folder, "braies", "linen-cover", [("cloth", vertex(p, n, v[:, 8:11], v[:, 11], 0.031), t)])


def check(v, delta):
    """A page that says it is this cover reaches from the neck to the knee."""
    low, high = v[:, 1].min() - LEG * delta, v[:, 1].max() - delta
    whole_ = (v[:, 3] == TAG).all() and low < 0.52 and high > 1.33
    front, back = v[v[:, 2] > 0], v[v[:, 2] < 0]
    for side in (front, back):
        level = np.sort(side[:, 1])
        whole_ = whole_ and len(level) > 1000 and np.diff(level).max() < 0.02
    if not whole_:
        raise ValueError("Missing or incomplete cover")
