"""BlenderCLI tests for the eastern work area and the two-hand lift trial."""
from pathlib import Path
import json
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_baking as baking
import holding_baking_vessel as vessel
import holding_baking_linen as cloth
import holding_charts
from holding_baking_route import poses
from holding_ground import Ground
from mathutils.bvhtree import BVHTree
from holding_yard_check import array, check, seated


def bvh(xyz, faces):
    return BVHTree.FromPolygons(xyz.tolist(), faces.tolist(), all_triangles=True)


def geometry(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    local = array(mesh.vertices, 'co', 3)
    tri = array(mesh.loop_triangles, 'vertices', 3, np.int32)
    uv = array(mesh.attributes["holding_surface"].data, "vector", 3)
    pose = np.array(obj.matrix_world, np.float32)
    world = local @ pose[:3, :3].T+pose[:3, 3]
    xyz, index = holding_charts.seam(obj.name, world, tri.copy().ravel())
    faces = index.reshape(-1, 3)
    check(np.array_equal(xyz[faces], world[tri]), "Native shape changed "+obj.name)
    uv = holding_charts.CORNERS.get(obj.name, uv)
    tags = uv[faces, 2]
    normals = array(mesh.vertices, "normal", 3)
    check(np.isfinite(uv).all() and (tags == tags[:, :1]).all() and
          np.isin(tags, [1, 3, 6, 14, 26, 32, 34]).all(), "Invalid chart "+obj.name)
    check(np.allclose(np.linalg.norm(normals, axis=1), 1., atol=1.e-4),
          "Invalid normals "+obj.name)
    a, b, c = xyz[faces].transpose(1, 0, 2)
    u, v, w = uv[faces, :2].transpose(1, 0, 2)
    x, y = (v-u).T
    s, t = (w-u).T
    geom = np.linalg.norm(np.cross(b-a, c-a), axis=1)
    projected = abs(x*t-y*s)
    check(projected.min() > 2.e-10 and geom.min() > 2.e-10, "Degenerate chart "+obj.name)
    if obj.name == vessel.NAME:
        check(set(tags[:, 0]) == {3, 34} and np.all(projected > .569*geom),
              "Trough grain stretched around end cuts")
    return (world, tri), (local, tri)


def solid(part):
    """Check welded edge pairs and integrate the oriented enclosed volume."""
    xyz, tri = part
    _, welded = np.unique(xyz, axis=0, return_inverse=True)
    faces = welded.reshape(-1)[tri]
    edge = faces[:, [0, 1, 1, 2, 2, 0]].reshape(-1, 2).astype(np.int64)
    forward = np.sort(edge[:, 0]*len(xyz)+edge[:, 1])
    reverse = np.sort(edge[:, 1]*len(xyz)+edge[:, 0])
    check(np.array_equal(forward, reverse) and (np.diff(forward) > 0).all(),
          "Open or multiply joined edge on a carried piece")
    a, b, c = xyz[tri].astype(float).transpose(1, 0, 2)
    volumes = np.einsum('ij,ij->i', np.cross(a, b), c)/6.
    centre = (volumes @ (a+b+c))/(4.*volumes.sum())
    check(volumes.sum() > 0., "Reversed load")
    return 1000.*volumes.sum(), centre


def hands(ground, moving, obs):
    pocket = baking.carry_frames(ground)
    check(pocket['parts'] == [o.name for o in obs] and
          all(o.get('holding_pickup') == pocket['name'] and
              np.allclose(np.array(o.matrix_world), pocket['world_from_trough'],
                          atol=1.e-6, rtol=0.) for o in obs),
          "Pickup group lost its shared transform")
    xyz = np.vstack([p for p, _ in moving])
    check((abs(xyz[:, :2]) < baking.HAND_CLEARANCE[:2]).all() and
          xyz[:, 2].min() >= -.00001 and xyz[:, 2].max() < baking.HAND_CLEARANCE[2],
          "Load outside carrying bounds")
    wood = bvh(*moving[0])
    for side in (baking.LEFT, baking.RIGHT):
        grip = baking.grip(side)
        check(np.isclose(np.linalg.det(grip), 1.), "Mirrored grip")
        for x in np.linspace(-.021, .021, 9):
            for y in np.linspace(-.054, .054, 17):
                q = (grip @ [x, y, .0, 1.])[:3]
                top = wood.ray_cast((q[0], q[1], .24), (0., 0., -1.))[0]
                base = wood.ray_cast((q[0], q[1], .0), (0., 0., 1.))[0]
                check(top and base and .111 < base.z < q[2] < top.z and
                      .019 < top.z-base.z < .031, "Finger purchase lost")
    results = [solid(part) for part in moving]
    volume, centres = [r[0] for r in results], np.stack([r[1] for r in results])
    # The entire convex hull of the three centroids lies inside the
    # supported footprint, regardless of the three positive densities.
    check((abs(centres[:, :2]) < [.151, .049]).all(), "Unbalanced loaded trough")
    return np.round(volume, 4), np.round(centres*1000., 1)


def thread_contact(garment, local):
    """Every thread enters the visible cloth. The stitching clears the trough."""
    p, f = local[2]
    start = garment['holding_hem_start']
    count = garment['holding_hem_stitches']
    hem = bvh(p, f[f.max(1) < start])
    threads = f[f.min(1) >= start]
    # Recover the closed thread shells in authoring order.
    i = threads.min(1)-start
    j = threads.max(1)-start
    cuts = np.bincount(i, minlength=len(p)-start)-np.bincount(j, minlength=len(p)-start)
    ids = np.searchsorted(np.flatnonzero(cuts.cumsum() == 0), i)
    sewn = bvh(p, threads)
    hits = np.asarray(sewn.overlap(hem)).reshape(-1, 2)
    check(len(hits) and np.array_equal(np.unique(ids[hits[:, 0]]), np.arange(count+2)),
          "Detached stitch or trailing end")
    check(not sewn.overlap(bvh(*local[0])), "Thread entered trough")
    print(f"HEM PASS  {count} stitches, two free ends attached")


def contact(ground, parts):
    trees = [bvh(*part) for part in parts]
    for i, j in ((0, 1), (0, 4), (1, 2), (1, 3)):
        check(trees[i].overlap(trees[j]), f"Missing support from {i} to {j}")
    for i, j in ((1, 4), (2, 4), (3, 4), (0, 3), (0, 2), (2, 3)):
        check(not trees[i].overlap(trees[j]), f"Unintended contact {i} to {j}")
    # Face 0 of the fabric is the exposed field. Only the hidden underside
    # may be in compression against either rim.
    p, tri = parts[3]
    outer = tri[tri.max(axis=1) < cloth.WIDTH*(cloth.FIELD+2*cloth.FALL)]
    check(len(outer) > 42000 and not bvh(p, outer).overlap(trees[1]),
          "Wood through the exposed face of the cloth")
    return seated(ground, parts)


# Existing optical study. These are the original six rendered part counts.
WARE = {"Working board": 85280, "Comparator": 65744, "Bowl": 23540,
        "Crop": 14368, "Personal knife": 1380, "Linen": 16540}


def nearby(path, boxes):
    data = json.loads(path.read_text(encoding="utf8"))
    n, m = data["vertices"], data["triangles"]
    binary = path.with_suffix('.bin')
    v = np.memmap(binary, '<f4', 'r', shape=(n, 16))[:, :3]
    f = np.memmap(binary, '<u4', 'r', shape=(m, 3), offset=n*64)
    # Reject a triangle only when all three corners lie beyond one plane.
    code = np.zeros(n, np.uint8)
    for j, (lo, hi) in enumerate(((-8.4, 2.54), (8.6, 16.97), (-.063, 1.89))):
        code |= (v[:, j] < lo).astype(np.uint8) << (2*j)
        code |= (v[:, j] > hi).astype(np.uint8) << (2*j+1)
    hit = (code[f[:, 0]] & code[f[:, 1]] & code[f[:, 2]]) == 0
    offset, present = 0, False
    ware = []
    for part in data["parts"]:
        name, count = part["name"], part["triangles"]
        head = name.partition(" | ")[0]
        if head in WARE:
            ware.append((head, count))
        if name.startswith(("Ground |", baking.PREFIX)):
            hit[offset:offset+count] = False
        present |= name.startswith(baking.PREFIX)
        offset += count
    check(sorted(ware) == sorted(WARE.items()), "Original worktop inventory changed")
    old = list(data["site"]["barriers"])
    if present:
        where = np.flatnonzero(np.isclose(old, boxes[0], rtol=0., atol=1.e-6).all(axis=1))
        check(len(where) == 1, "Unexpected number of baking stations")
        old.pop(int(where[0]))
    ids, indices = np.unique(f[hit].ravel(), return_inverse=True)
    return np.asarray(old), v[ids], indices.reshape(-1, 3)


def plan_clearance(box):
    paths = json.loads(Path("fixtures/holding/paths.json").read_text(encoding="utf8"))
    gap = np.inf
    for way in paths.values():
        for a, b in zip(way, way[1:]):
            path = np.linspace(a, b, 1+int(np.ceil(np.linalg.norm(np.subtract(b, a))/.01)))
            delta = path-np.clip(path, box[:2], box[2:])
            gap = min(gap, np.linalg.norm(delta, axis=1).min()-.01)
    check(gap > .32, "Station obstructs a fixture route")
    return gap


def native(ground, boxes, parts, path):
    old, v, f = nearby(path, boxes)
    stand = boxes[0]
    overlap = np.maximum(stand[:2], old[:, :2]) < np.minimum(stand[2:], old[:, 2:])
    check(not overlap.all(axis=1).any(), "Station overlaps old barrier")
    area = bvh(v, f)
    for j, part in enumerate(parts):
        check(not area.overlap(bvh(*part)), f"Furnishing {j} overlaps native geometry")
    gap = plan_clearance(stand)
    body, fwd, pivot = poses(ground)
    walls = np.vstack((old, boxes))
    walls = walls[((walls[:, 2:] > [-8.5, 8.5]) & (walls[:, :2] < [2.7, 17.])).all(axis=1)]
    near = body[:, None]-np.clip(body[:, None], walls[:, :2], walls[:, 2:])
    radius = np.linalg.norm(near, axis=2).min()-.012
    check(radius > .245, "Bearer too close to collision walls")
    # Conservative world boxes include the two hands, with a 12 mm
    # allowance for half a sampled step. Test against triangle boxes as
    # well as the fixed two-dimensional collision definition.
    w, d, h = baking.HAND_CLEARANCE
    half = w*abs(fwd[:, ::-1])+d*abs(fwd)
    lo = pivot-np.column_stack((half, np.zeros(len(half))))-.012
    hi = pivot+np.column_stack((half, np.full(len(half), h)))+.012
    fixed = old[((old[:, 2:] > [-8.5, 8.5]) & (old[:, :2] < [2.7, 17.])).all(axis=1)]
    load_hit = ((lo[:, None, :2] < fixed[:, 2:]) &
                (hi[:, None, :2] > fixed[:, :2])).all(axis=2)
    if load_hit.any():
        i, j = np.argwhere(load_hit)[0]
        raise ValueError(f"Load reaches wall {fixed[j]} at {pivot[i]}")
    tri = v[f]
    minimum, maximum = tri.min(axis=1), tri.max(axis=1)
    valid = (minimum <= hi.max(axis=0)).all(axis=1) & (maximum >= lo.min(axis=0)).all(axis=1)
    minimum, maximum = minimum[valid], maximum[valid]
    for i, (a, b) in enumerate(zip(lo, hi)):
        hit = ((minimum < b) & (maximum > a)).all(axis=1)
        check(not hit.any(), f"Load reaches native geometry at sample {i}, {pivot[i]}")
    # The load begins on the stand. Its raised underside must clear all
    # stationary pieces before the first movement towards the bearer.
    level = max(parts[j][0][:, 2].max() for j in (0, 4))
    initial = ((lo[:, :2] < stand[2:]) & (hi[:, :2] > stand[:2])).all(axis=1)
    moved = np.abs(pivot[:, 0]-baking.STATION[0]) > .001
    check(lo[initial & moved, 2].min() > level, "Withdrawing before the lift")
    check(parts[4][0][:, 1].max() < baking.STATION[1]-w,
          "Sieve reaches under fingers")
    print(f"NATIVE PASS  {len(old)} existing barriers, {gap:.3f} m path margin, "
          f"{len(body)} lift and walk samples, {radius:.3f} m body clearance", flush=True)


def main():
    scene = bench.reset()
    ground = Ground()
    holding_charts.CORNERS.clear()
    boxes = baking.make(ground)
    scene.view_layers[0].update()
    objects = list(bpy.context.scene.objects)
    check(len(objects) == 5 and len(boxes) == 1, "Unexpected baking inventory")
    parts, local = zip(*(geometry(o) for o in objects))
    volume, centres = hands(ground, local[1:4], objects[1:4])
    thread_contact(objects[3], local[1:4])
    sections = contact(ground, parts)
    check(sum(len(f) for _, f in parts) <= 214200+170000, 'Baking detail budget')
    print(f"BAKING PASS  {sum(len(f) for _, f in parts)} triangles, "
          f"{sections} supported sections, volumes {volume} litres, "
          f"local centroids {centres.tolist()} mm", flush=True)
    if len(sys.argv) > 1:
        native(ground, boxes, parts, Path(sys.argv[1]))


if __name__ == "__main__":
    main()
