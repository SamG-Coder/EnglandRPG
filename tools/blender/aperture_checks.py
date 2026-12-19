"""Aperture-only geometry diagnostics for grouped stock and test ligatures."""

from collections import Counter
import json

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def stock_report(obj):
    # Stock sections are contiguous in vertex order. Recover their ranges
    # from the triangulation, counting contacts between sections separately.
    data = obj.data
    data.calc_loop_triangles()
    vertices = np.empty((len(data.vertices), 3), np.float32)
    faces = np.empty((len(data.loop_triangles), 3), np.int32)
    data.vertices.foreach_get("co", vertices.ravel())
    data.loop_triangles.foreach_get("vertices", faces.ravel())
    delta = np.zeros(len(vertices), np.int64)
    np.add.at(delta, faces.min(axis=1), 1)
    np.add.at(delta, faces.max(axis=1), -1)
    boundaries = np.flatnonzero(np.cumsum(delta) == 0)
    groups = np.searchsorted(boundaries, faces[:, 0])
    # An intersecting pair is reported only once. Adjacent faces sharing
    # vertex indices are excluded. Caps belong to their parent section.
    bvh = BVHTree.FromPolygons(vertices.tolist(), faces.tolist(), all_triangles=True)
    self_crossings = Counter()
    contacts = Counter()
    pairs = np.asarray(bvh.overlap(bvh), dtype=np.int32).reshape(-1, 2)
    if len(pairs):
        a, b = pairs[pairs[:, 0] < pairs[:, 1]].T
        separate = ~(faces[a, :, None] == faces[b, None, :]).any(axis=(1, 2))
        for i, j in zip(groups[a[separate]].tolist(), groups[b[separate]].tolist()):
            if i == j:
                self_crossings[i] += 1
            else:
                contacts[(i, j)] += 1
    clusters = [{i} for i in range(len(boundaries))]
    for a, b in contacts:
        merged = clusters[a] | clusters[b]
        for k in merged:
            clusters[k] = merged
    return {"name": obj.name, "sections": len(boundaries),
            "clusters": len({frozenset(c) for c in clusters}),
            "self_crossings": dict(self_crossings),
            "contacts": [[*k, v] for k, v in sorted(contacts.items())]}


def check_sections(scene, path):
    deps = bpy.context.evaluated_depsgraph_get()
    rows = [stock_report(obj.evaluated_get(deps)) for obj in scene.objects if obj.type == 'MESH']
    path.write_text(json.dumps(rows, indent=2)+'\n', encoding='utf8')
    failed = [r for r in rows if r['self_crossings']]
    for r in failed:
        print("STOCK INTERSECTION", r["name"], r["self_crossings"])
    if failed:
        raise ValueError("Stock folds over itself")
    # Every section of each assembly must connect to the rest. The second
    # pintle and the other fruits are separate assemblies. Earth dressing
    # and plaster consist of independent patches seated on other objects.
    expected = {"Pintles": 2, "Crop": 8}
    for row in rows:
        name = row["name"].split(" |")[0]
        if name in ["Envelope", "Walls", "Margins"]:
            continue
        if row["clusters"] != expected.get(name, 1):
            raise ValueError(f'Unexpected joined section count for {name}: {row["clusters"]}')
    print("STOCK CHECK", len(rows), "objects", sum(r["sections"] for r in rows), "sections")
