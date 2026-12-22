"""Conservative strand coverage for a fitted, opaque garment.

Keep the complete groom in the body file. Only the covered intervals live
with the clothing. Unfastened edges and the area around them stay visible.
"""

import struct

import numpy as np
from scipy.spatial import cKDTree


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
            yield first, end, (lo + hi) * 0.5, np.linalg.norm(hi - lo, axis=1) * 0.5
        offset += count


def shell(folder, asset):
    """Use the registered contact planes and actual open seams of the cloth."""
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
    return xyz[live], nodes[live, 4:7], nodes[live, 7] * 1000.0, xyz[rim]


def covered(centre, radius, surface):
    points, normal, clearance, rim = surface
    inside = np.zeros(len(centre), bool)
    ids = np.flatnonzero(((centre > points.min(0)) & (centre < points.max(0))).all(1))
    if not len(ids):
        return inside
    p = centre[ids]
    # No cuts near neck openings, hems, wrists or lacing gaps. Each
    # bound includes the tip, root and every point on the strand.
    if len(rim):
        keep = cKDTree(rim).query(p)[0] > 48.0 + radius[ids]
        ids = ids[keep]
        p = p[keep]
    distance, k = cKDTree(points).query(p, k=3)
    into = np.einsum("ijk,ijk->ij", points[k] - p[:, None], normal[k])
    margin = radius[ids, None] + clearance[k] + 2.8
    inside[ids] = (distance[:, 0] < 75.0) & (into > margin).all(1)
    return inside


def fit(folder, items):
    body = items[0]
    runs = list(strands(folder, body))
    for item in items[1:]:
        if not item.get("fabric"):
            continue
        surface = shell(folder, item["asset"])
        spans = []
        for first, end, centre, radius in runs:
            hidden = covered(centre, radius, surface)
            if not hidden.any():
                continue
            begins = hidden & ~np.r_[False, hidden[:-1]]
            ends = hidden & ~np.r_[hidden[1:], False]
            spans.append(np.column_stack((first[begins], end[ends])))
        if spans:
            item["covers"] = body["asset"]
            with (folder / (item["asset"] + ".cover")).open("xb") as f:
                np.vstack(spans).astype("<u4").tofile(f)
