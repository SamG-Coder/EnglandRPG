"""Run the H01 and neighbouring yard checks with BlenderCLI, without rendering."""
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
from holding_ground import Ground
from holding_yard import make


def check(predicate, message):
    if not predicate:
        raise ValueError(message)


def array(data, prop, n, dtype=np.float32):
    a = np.empty((len(data), n), dtype=dtype)
    data.foreach_get(prop, a.ravel())
    return a


def geometry(obj):
    data = obj.data
    data.calc_loop_triangles()
    vertices = array(data.vertices, "co", 3)
    faces = array(data.loop_triangles, "vertices", 3, np.int32)
    normals = array(data.vertices, "normal", 3)
    rgba = array(data.color_attributes["surface"].data, "color", 4)
    rough = array(data.attributes["roughness"].data, "value", 1)
    surface = data.attributes["holding_surface"]
    chart = array(surface.data, "vector", 3)
    family = chart[faces, 2]
    check(surface.domain == 'POINT' and np.isfinite(chart).all() and
          np.isin(family, np.r_[1:11, 18, 20, 22]).all() and (family == family[:, :1]).all(),
          "Invalid or mixed native surface family "+obj.name)
    u, v, w = chart[faces, :2].transpose(1, 0, 2)
    ds, dt = (v-u).T
    dx, dy = (w-u).T
    check(np.min(abs(ds*dy-dt*dx)) > 2.e-10, "Degenerate metre chart "+obj.name)
    a, b, c = vertices[faces].transpose(1, 0, 2)
    area = .5*np.linalg.norm(np.cross(b-a, c-a), axis=1)
    valid = (np.isfinite(vertices).all() and len(faces) and area.min() > 1.e-10 and
             np.allclose(np.linalg.norm(normals, axis=1), 1., atol=1.e-4) and
             data.color_attributes["surface"].domain == "POINT" and
             data.attributes["roughness"].domain == "POINT" and
             (rgba >= 0.).all() and (rgba <= 1.).all() and
             (rough >= .10).all() and (rough <= 1.).all() and obj["emitter"] == 0)
    check(valid, "Invalid yard surface "+obj.name)
    print(f"{len(faces):6d} triangles  {obj.name}")
    return vertices, faces


def seated(ground, parts):
    """Trace support from the terrain through touching pieces of each assembly.

    Group.grid appends connected sections in index order. A break after vertex
    k is real only if no indexed triangle spans both sides of that break.
    """
    points, faces = [], []
    count = 0
    for xyz, indices in parts:
        points.append(xyz)
        faces.append(indices+count)
        count += len(xyz)
    xyz, tri = np.concatenate(points), np.concatenate(faces)
    delta = np.zeros(len(xyz), dtype=np.int32)
    np.add.at(delta, tri.min(1), 1)
    np.add.at(delta, tri.max(1), -1)
    ends = np.flatnonzero(np.cumsum(delta) == 0)
    pieces = np.searchsorted(ends, tri[:, 0])
    parent = np.arange(len(ends))
    tree = BVHTree.FromPolygons(xyz.tolist(), tri.tolist(), all_triangles=True, epsilon=.0004)
    pairs = np.asarray(tree.overlap(tree), np.int32).reshape(-1, 2)
    i, j = pairs[pairs[:, 0] < pairs[:, 1]].T
    hit = pieces[i] != pieces[j]
    i, j = pieces[i[hit]], pieces[j[hit]]
    # An end-grain chart and a longitudinal chart have intentionally
    # separate corner indices. Join exact shared locations as well.
    labels = np.searchsorted(ends, np.arange(len(xyz)))
    _, first, inverse = np.unique(xyz.view("V12").reshape(-1), return_index=True,
                                  return_inverse=True)
    owner = labels[first[inverse]]
    shared = owner != labels
    i, j = np.r_[i, owner[shared]], np.r_[j, labels[shared]]
    while True:
        old = parent.copy()
        np.minimum.at(parent, i, parent[j])
        np.minimum.at(parent, j, parent[i])
        parent = parent[parent]
        if np.array_equal(old, parent):
            break
    group = parent[np.searchsorted(ends, np.arange(len(xyz)))]
    lower = np.full(len(ends), np.inf)
    offsets = xyz[:, 2]-ground.height(xyz[:, 0], xyz[:, 1])
    np.minimum.at(lower, group, offsets)
    airborne = np.flatnonzero(np.isfinite(lower) & (lower > .001))
    if len(airborne):
        k = airborne[0]
        raise ValueError(f"{len(airborne)} airborne sections, first near "
                         f"{xyz[group == k].mean(0)} with {lower[k]:.4f} m clearance")
    return len(ends)


def routes(boxes):
    boxes = np.asarray(boxes, float)
    check(np.isfinite(boxes).all() and (boxes[:, :2] < boxes[:, 2:]).all(),
          "Non-finite or inverted collision rectangles")

    def path(name, x0, y0, x1, y1):
        overlap = ((boxes[:, 0] < x1) & (boxes[:, 2] > x0) &
                   (boxes[:, 1] < y1) & (boxes[:, 3] > y0))
        check(not overlap.any(), f"{name} blocked by {boxes[overlap]}")

    for y in (-10.3, 9.7, 29.7):
        path("Gate", -2., y-1.7, 1.7, y+1.7)
        path("Wheel track", -19.48, y-1.29, 1.72, y+1.29)
    path("Dwelling", -7.77, 9.7, -6.93, 13.1)
    path("Barn", -12.87, 6.41, -11.21, 9.7)
    path("South house", -11.48, -10.3, -10.72, -6.95)
    path("North house", -8.17, 29.7, -7.33, 33.05)
    path("Garden", -29., 9.22, -18., 10.22)
    path("Croft turn", -19.19, 9.7, -18.16, 16.55)
    path("Croft", -40.5, 15.86, -18.16, 16.91)


def foliage(obj, code):
    """Each blade has a signed transverse distance and a centreline in metres."""
    chart = array(obj.data.attributes["holding_surface"].data, "vector", 3)
    blade = chart[chart[:, 2] == code]
    check(len(blade) and blade[:, 0].min() < 0. < blade[:, 0].max() and
          blade[:, 1].min() == 0., "Blade chart axes "+obj.name)
    indices = np.flatnonzero((chart[:, 2] == code) & (chart[:, 0] == 0.))
    xyz = array(obj.data.vertices, "co", 3)[indices]
    arc = chart[indices, 1]
    running = arc[1:] > 0.
    check(np.allclose(np.diff(arc)[running], np.linalg.norm(np.diff(xyz, axis=0), axis=1)[running],
                      atol=.00001), "Blade midrib length mismatch "+obj.name)
    print(f"{(arc == 0.).sum()} fitted blades in family {code}, "
          f"V up to {arc.max():.3f} m")


def main():
    bench.reset()
    ground = Ground()
    boxes = make(ground)
    routes(boxes)
    objects = list(bpy.context.scene.objects)
    parts = [geometry(obj) for obj in objects]
    foliage(objects[14], 9)
    foliage(objects[16], 20)
    h01 = sum(len(faces) for _, faces in parts[:17])
    adjacent = sum(len(faces) for _, faces in parts[17:])
    check(len(parts) == 22 and len(boxes) == 108, "Recheck the assembly partitions for new groups")
    assemblies = [(0, 5), (5, 6), (6, 7), (7, 8), (8, 12), (12, 13), (13, 17),
                  (17, 18), (18, 19), (19, 20), (20, 22)]
    count = sum(seated(ground, parts[i:j]) for i, j in assemblies)
    print(f"YARD PASS  {h01} H01 + {adjacent} adjacent triangles, "
          f"{len(boxes)} barriers, {count} supported sections")


if __name__ == "__main__":
    main()
