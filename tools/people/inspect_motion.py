"""Check surface crossings on the GPU samples with the Blender CLI.

This uses the full fitting mesh. No render, body export or geometry changes.
"""

import json
import sys
from pathlib import Path

import numpy as np
from mathutils.bvhtree import BVHTree


def mesh(points, faces):
    selected, inverse = np.unique(faces, return_inverse=True)
    return BVHTree.FromPolygons(
        (points[selected] * 1000).tolist(), inverse.reshape(-1, 3).tolist(), all_triangles=True
    )


def contacts(points, other, tree, faces):
    # Broad-phase rejection is by triangle box, not vertex membership. A long
    # edge can cross a cuff when neither end is inside its bounding box.
    garment = points[faces.min() : faces.max() + 1]
    lo, hi = garment.min(0), garment.max(0)
    sites = points[other]
    intersects = ((sites.min(1) <= hi) & (sites.max(1) >= lo)).all(1)
    if not intersects.any():
        return 0
    return len(tree.overlap(mesh(points, other[intersects])))


def check(folder):
    parts = json.loads((folder / "index.json").read_text())
    rest = np.fromfile(folder / "rest.bin", "<f4").reshape(-1, 3)
    triangles = np.fromfile(folder / "triangles.bin", "<u4").reshape(-1, 3)
    poses = np.memmap(folder / "posed.bin", "<f4", "r").reshape(-1, len(rest), 3)
    groups = [triangles[p["first"] : p["first"] + p["count"]] for p in parts]
    errors = []
    for i, part in enumerate(parts):
        if part["part"].split(" | ")[1] == "body":
            continue
        faces = groups[i]
        edges = faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2)

        def lengths(p, e=edges):
            return np.linalg.norm(p[e[:, 0]] - p[e[:, 1]], axis=1)

        length = lengths(rest)
        use = length > 0.00025
        maximum = 0.0
        for frame, points in enumerate(poses):
            tree = mesh(points, faces)
            maximum = max(maximum, np.max(lengths(points)[use] / length[use]))
            for j, other in enumerate(groups[:i]):
                count = contacts(points, other, tree, faces)
                if count:
                    errors.append((frame, i, j, count))
        print(part["part"], "peak edge ratio", round(float(maximum), 3))
    print(len(poses), "pose samples,", len(errors), "overlapping section pairs")
    if errors:
        raise ValueError(f"Sample, garment, other section and overlapping triangles {errors[:12]}")


if __name__ == "__main__":
    check(Path(sys.argv[sys.argv.index("--") + 1]))
