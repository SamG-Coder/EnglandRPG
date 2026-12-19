"""BlenderCLI. Audit the actual tread pieces against the sampled ground."""
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_fields
import holding_green
import holding_loam
import holding_manor_ground
import holding_oven_ground
import holding_routes
import holding_verge
from holding_ground import Ground
from holding_yard_check import geometry, array, check
from holding_yard_gate_check import native
from holding_yard_surface import STRAW, EARTH, STONE


def tree(xyz, faces):
    return BVHTree.FromPolygons(xyz.tolist(), faces.tolist(), all_triangles=True)


def surface(ground, xyz):
    p, f = ground.xyz, ground.triangles
    lo, hi = xyz[:, :2].min(0)-.9, xyz[:, :2].max(0)+.9
    near = ((p[:, :2] >= lo) & (p[:, :2] <= hi)).all(1)
    ids, remap = np.unique(f[near[f].any(1)].ravel(), return_inverse=True)
    return tree(p[ids], remap.reshape(-1, 3))


def sections(xyz, faces):
    """Identify pieces across the intentional chart cuts at a chip's rim."""
    p, inv = np.unique(xyz[faces.ravel()], axis=0, return_inverse=True)
    f = inv.reshape(-1, 3)
    root = np.arange(len(p))
    source, dest = f.ravel(), f[:, [1, 2, 0]].ravel()
    while True:
        previous = root.copy()
        np.minimum.at(root, source, root[dest])
        np.minimum.at(root, dest, root[source])
        root = root[root]
        if np.array_equal(root, previous):
            break
    origins, group = np.unique(root, return_inverse=True)
    return p, f, origins, group.ravel()


def measure(ground, bed, vertices, faces, material):
    p, f, origins, group = sections(vertices, faces)
    bv = tree(p, f)
    part = group[f[:, 0]]
    a, b, c = p[f].astype(float).transpose(1, 0, 2)
    normal = np.cross(b-a, c-a)
    if material == STRAW:
        check(np.min(normal[:, 2]) > 0., 'Inverted straw ribbon')
    else:
        volume = np.einsum('ij,ij->i', a-p[origins[part]], normal)
        check(np.min(np.bincount(part, weights=volume)) > 0., 'Inverted fragment')
    hits = np.asarray(bed.overlap(bv), np.int32).reshape(-1, 2)
    seated = np.zeros(len(origins), bool)
    seated[part[hits[:, 1]]] = True
    check(seated.all(), f'Detached piece in family {material}')
    # The exact ground triangles must also divide the piece into an
    # exposed section and a section below grade. A tangent is insufficient.
    h = p[:, 2]-ground.height(*p[:, :2].T)
    low, high = np.full(len(origins), np.inf), np.full(len(origins), -np.inf)
    np.minimum.at(low, group, h)
    np.maximum.at(high, group, h)
    check(low.max() < 0. < high.min(), f'Buried or floating member of family {material}')
    i, j = np.asarray(bv.overlap(bv), np.int32).reshape(-1, 2).T
    same = (i < j) & (part[i] == part[j])
    shared = (f[i[same], None, :] == f[j[same], :, None]).any((1, 2))
    check(shared.all(), f'Folded surface in family {material}')
    print('Family', material, 'seated', len(origins), 'height in mm',
          np.round(np.quantile(high*1000., [0., .5, 1.]), 3))
    return len(origins)


def main():
    bench.reset()
    g = holding_fields.apply(holding_routes.apply(Ground()))
    g = holding_oven_ground.apply(g, 'common')
    g = holding_green.apply(g, ('E1',))
    g = holding_manor_ground.apply(g, blocked=False)
    cover, roots = g._cover.copy(), g.sward.copy()
    holding_loam.finish(g)
    check(np.array_equal(cover, g._cover) and np.array_equal(roots, g.sward),
          'Altered planting or ground cover')
    holding_verge.make(g)
    lane, = [o for o in bpy.context.scene.objects if o.name.startswith('Lane | chips')]
    xyz, f = geometry(lane)
    count = native(lane, (xyz, f))
    check(count <= 252_924+450_000, 'Lane vertex budget')
    codes = array(lane.data.attributes['holding_surface'].data, 'vector', 3)[:, 2]
    bed = surface(g, xyz)
    pieces = sum(measure(g, bed, xyz, f[codes[f[:, 0]] == code], code)
                 for code in (STRAW, STONE, EARTH))
    print('TREAD PASS', pieces, 'pieces,', count, 'native vertices')


if __name__ == '__main__':
    main()
