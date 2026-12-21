"""BlenderCLI. Audit the actual tread pieces against the sampled ground."""
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_cart_path as cart
import holding_fields
import holding_green
import holding_loam
import holding_manor_ground
import holding_oven_ground
import holding_relief
import holding_road_detail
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


def pieces(g, prefix, families):
    item, = [o for o in bpy.context.scene.objects if o.name.startswith(prefix)]
    xyz, f = geometry(item)
    count = native(item, (xyz, f))
    codes = array(item.data.attributes['holding_surface'].data, 'vector', 3)[:, 2]
    check(set(codes) == set(families), 'Unrecognised scatter material')
    bed = surface(g, xyz)
    total = sum(measure(g, bed, xyz, f[codes[f[:, 0]] == code], code)
                for code in families)
    print(prefix, total, 'pieces,', count, 'native vertices')
    return total, count


def relief(g):
    """Expand every rigid chalk placement with the native float transforms."""
    from holding_eaves import MAX_PATCHES
    from holding_meadow_check import RIGID

    samples = holding_relief.samples(g)
    full = {'full': [None]*MAX_PATCHES}
    check(not holding_relief.add(g, full, samples), 'Exceeded the shared placement limit')
    patches = {}
    count = holding_relief.add(g, patches, samples)
    check(count == holding_relief.COUNT == sum(map(len, patches.values())), 'Lost tread placements')
    points, faces, families = [], [], []
    unique = offset = 0
    for name, poses in patches.items():
        check(name[:-3] in RIGID and name[-2:].isdigit(), 'Wind on loose stone')
        item = bpy.context.scene.objects[name]
        p, f = geometry(item)
        unique += native(item, (p, f))
        chart = array(item.data.attributes['holding_surface'].data, 'vector', 3)[f]
        a, b, c = chart[:, :, :2].astype(float).transpose(1, 0, 2)
        axes = np.linalg.inv(np.stack((b-a, c-a), axis=1)) @ (p[f[:, 1:]]-p[f[:, :1]])
        major, minor = np.linalg.svd(axes, compute_uv=False).T
        check((major < 5.*minor).all(), 'Distorted fracture chart '+name)

        x, y, z, yaw, scale, gx, gy = np.asarray(poses, 'f').T[:, :, None]
        co, si = scale*np.cos(yaw), scale*np.sin(yaw)
        u = co*p[:, 0]-si*p[:, 1]
        v = si*p[:, 0]+co*p[:, 1]
        world = np.stack((x+u, y+v, z+gx*u+gy*v+scale*p[:, 2]), axis=2)
        points.append(world.reshape(-1, 3))
        starts = offset+len(p)*np.arange(len(poses), dtype='i4')
        faces.append((f+starts[:, None, None]).reshape(-1, 3))
        families.append(np.tile(chart[:, 0, 2], len(poses)))
        offset += len(p)*len(poses)

    p, f, family = map(np.concatenate, (points, faces, families))
    check(unique <= 12_000 and len(f) <= 260_000, 'Tread template or placement budget')
    check(set(family) == {STONE, EARTH}, 'Unexpected loose material')
    check((p[:, 2]-g.height(*p[:, :2].T)).max() < .0135, 'Excessive tread relief')
    lane = bpy.context.scene.objects[holding_relief.LANE]
    check(not tree(*geometry(lane)).overlap(tree(p, f)), 'New chip intersects existing scatter')
    run, cross = cart.project(*p[:, :2].T)
    _, gap = cart.treads(g, run, cross)
    along = (run >= 0.) & (run <= cart.LENGTH)
    check(along.any() and abs(gap[along]).min() > .08, 'Obstructed wheel contact')
    bed = surface(g, p)
    total = sum(measure(g, bed, p, f[family == code], code) for code in (STONE, EARTH))
    print('Rigid tread', count, 'placements,', len(f), 'placed triangles')
    return total, unique


def approaches(g, before):
    """Both trodden centres darken while the turf and survey remain intact."""
    for walk in (g.south, g.north):
        s = np.linspace(2.36, walk.length-1.13, 241)
        x, y, _ = walk.at(s)
        centre = g._lookup(x, y, g.surface[:, 1])
        former = g._lookup(x, y, before)
        contrast = 1.-centre/former
        check(g.cover(x, y).max() < .1, 'Standing growth across an approach')
        check(.042 < np.median(contrast) < .52, 'Missing or excessive foot wear')
        check(np.std(contrast) > .043, 'Unbroken tread')
        print('Approach', round(walk.length, 2), 'm, median change',
              round(float(np.median(contrast)), 3))


def cartway(g):
    """Check every transformed chip and blade, including float32 rounding."""
    from holding_field_patches import _clearance
    from holding_margins import BLADE
    from holding_meadow_check import RIGID

    patches = {}
    chips, shoots = holding_road_detail.add(g, patches)
    unique = triangles = blades = 0
    materials = set()
    heights = []
    for name, poses in patches.items():
        item = bpy.context.scene.objects[name]
        xyz, f = geometry(item)
        unique += native(item, (xyz, f))
        triangles += len(poses)*len(f)
        check(name[:-3] in RIGID, 'Unexpected wind on tread '+name)
        codes = array(item.data.attributes['holding_surface'].data, 'vector', 3)[:, 2]
        materials.update(codes)
        p, _, origins, group = sections(xyz, f)
        gap = _clearance(g, np.asarray(poses, 'f'), p)
        for i in range(len(origins)):
            local = gap[:, group == i]
            top = local.max(1)
            check(local.min(1).max() < 0. < top.min(), 'Floating or buried detail '+name)
            if name.startswith(holding_road_detail.TURF):
                check(set(codes) <= {BLADE, STRAW} and top.max() < .141, 'Invalid tuft')
                blades += len(poses)
                heights.append(top)
            else:
                check(len(origins) == 1 and set(codes) <= {STONE, EARTH} and top.max() < .020,
                      'Broken or oversized fragment '+name)
    check(materials == {STONE, EARTH, BLADE, STRAW}, 'Missing road material')
    check(chips > 1500 and shoots > 2000 and blades >= 7*shoots, 'Lost cartway detail')
    check(.025 < np.median(np.concatenate(heights)) < .085, 'Road grass out of scale')
    check(chips+shoots == sum(map(len, patches.values())) <= 8000, 'Cartway placement budget')
    check(unique <= 7500 and triangles <= 820_000, 'Cartway geometry budget')
    print('CARTWAY', blades, 'blades,', unique, 'native vertices,', triangles, 'placed triangles')



def main():
    bench.reset()
    g = holding_fields.apply(holding_routes.apply(Ground()))
    g = holding_oven_ground.apply(g, 'common')
    g = holding_green.apply(g, ('E1',))
    g = holding_manor_ground.apply(g, blocked=False)
    cover, roots = g._cover.copy(), g.sward.copy()
    region = g.xyz[:, 1] < -190.
    height, pigment = g.xyz[region, 2].copy(), g.surface[:, 1].copy()
    holding_loam.finish(g)
    check(np.array_equal(height, g.xyz[region, 2]), 'Changed church or pond grade')
    approaches(g, pigment)
    check(np.array_equal(cover, g._cover) and np.array_equal(roots, g.sward),
          'Altered planting or ground cover')
    holding_verge.make(g)
    cartway(g)
    chips, lane = pieces(g, 'Lane | chips', (STRAW, STONE, EARTH))
    grit, yard = pieces(g, 'Churchyard | Dispersed', (STONE, EARTH))
    loose, stock = relief(g)
    check(lane+yard+stock <= 252_924+450_000, 'Combined tread vertex budget')
    print('TREAD PASS', chips+grit+loose, 'pieces,', lane+yard+stock, 'native vertices')


if __name__ == '__main__':
    main()
