"""Strand coverage for a fitted, opaque garment.

Keep the complete groom in the body file. Only the covered intervals live
with the clothing. Unfastened edges and the area around them stay visible.
"""

import struct

import numpy as np
from scipy.spatial import cKDTree

# Millimetres from the middle of the cloth to its inner side.
THREAD = 0.5
# How far hair may stand through the resting cloth that would press it flat.
PRESS = 5.0


def strands(folder, body):
    """Find whole fibre runs, using the ring and segment topology of tubes()."""
    path = folder / (body["asset"] + ".bin")
    v = np.memmap(path, "<f4", "r", shape=(body["vertices"], 16))
    tri = np.memmap(path, "<u4", "r", offset=v.nbytes, shape=(body["triangles"], 3))
    offset = 0
    for section in body["sections"]:
        count = section["triangles"]
        if section["layer"] == "hair":
            ids = np.sort(tri[offset : offset + count : 6, 0].astype(np.int64))
            if len(ids) * 6 != count or (np.diff(ids) < 3).any():
                raise ValueError("Unexpected fibre order")
            split = np.flatnonzero(np.diff(ids) != 3)
            first = np.r_[ids[0], ids[split + 1]]
            end = np.r_[ids[split] + 6, ids[-1] + 6]
            if (first[1:] != end[:-1]).any():
                raise ValueError("Unexpected fibre gaps")
            points = v[first[0] : end[-1], :3] * 1000.0
            lo = np.minimum.reduceat(points, first - first[0])
            hi = np.maximum.reduceat(points, first - first[0])
            yield first, end, (lo + hi) * 0.5, points
        offset += count


def shell(folder, asset):
    """Use the planes of the resting cloth and its actual open seams."""
    with (folder / (asset + ".cloth")).open("rb") as f:
        magic, n, q, _ = struct.unpack("<4sIII", f.read(16))
        if magic not in (b"WVE1", b"WVE2", b"WVE3", b"WVE4"):
            raise ValueError("Expected a sewn garment")
        nodes = np.fromfile(f, "<f4", 8 * n).reshape(-1, 8)
        cells = np.fromfile(f, "<u2", 4 * q).reshape(-1, 4)
    if magic in (b"WVE3", b"WVE4"):
        # The pieces of a hanging garment only meet in space along a seam.
        place = np.rint(nodes[:, :3] * 1.0e5)
        _, first, same = np.unique(place, axis=0, return_index=True, return_inverse=True)
        cells = first[same.ravel()][cells]
    edges = np.stack([cells, np.roll(cells, 1, axis=1)], axis=-1).reshape(-1, 2)
    edges, counts = np.unique(np.sort(edges, axis=1), axis=0, return_counts=True)
    rim = np.unique(edges[counts == 1])
    live = np.unique(cells)
    xyz = nodes[:, :3] * 1000.0
    return xyz[live], nodes[live, 4:7], xyz[rim]


def covered(start, points, surface):
    """Which strands grow below the cloth and stay there.

    That holds wherever the cloth moves, because it keeps its distance from the
    skin. The points of a strand begin at its root.
    """
    place, normal, rim = surface
    lo = np.minimum.reduceat(points, start)
    hi = np.maximum.reduceat(points, start)
    inside = ((lo > place.min(0)) & (hi < place.max(0))).all(1)
    # No cuts near neck openings, hems, wrists or lacing gaps.
    if len(rim):
        ids = np.flatnonzero(inside)
        room = 48.0 + np.linalg.norm(hi[ids] - lo[ids], axis=1) * 0.5
        inside[ids] = cKDTree(rim).query((lo[ids] + hi[ids]) * 0.5)[0] > room
    if not inside.any():
        return inside
    strand = np.repeat(np.arange(len(start)), np.diff(np.r_[start, len(points)]))
    ids = np.flatnonzero(inside[strand])
    distance, k = cKDTree(place).query(points[ids], k=3)
    into = np.einsum("ijk,ijk->ij", place[k] - points[ids, None], normal[k])
    least = np.full(len(points), -PRESS)
    least[start] = THREAD
    out = (distance[:, 0] > 75.0) | (into.min(1) < least[ids])
    inside[strand[ids[out]]] = False
    return inside


def fit(folder, items):
    body = items[0]
    runs = list(strands(folder, body))
    for item in items[1:]:
        # A coif or a hat is stiff and has its own list, see headwear.py.
        if not item.get("fabric") or item.get("covers"):
            continue
        # A wimple lies still over the neck, where no hair grows.
        if item["slot"] == "wimple":
            continue
        surface = shell(folder, item["asset"])
        spans = []
        for first, end, _, points in runs:
            hidden = covered(first - first[0], points, surface)
            if not hidden.any():
                continue
            begins = hidden & ~np.r_[False, hidden[:-1]]
            ends = hidden & ~np.r_[hidden[1:], False]
            spans.append(np.column_stack((first[begins], end[ends])))
        if spans:
            item["covers"] = body["asset"]
            with (folder / (item["asset"] + ".cover")).open("xb") as f:
                np.vstack(spans).astype("<u4").tofile(f)
