"""BlenderCLI checks of the E1 furniture, native charts and circulation."""
from io import BytesIO
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_charts
import holding_east
import holding_east_check
import holding_east_inside
import holding_green
import holding_materials
import holding_routes
from holding_craft_maps import FADED_WOOL, SPEC, tile
from holding_ground import Ground
from holding_neighbours_check import bvh
from holding_yard_check import array, check, seated


def shape(obj):
    data = obj.data
    data.calc_loop_triangles()
    p = array(data.vertices, 'co', 3)
    t = array(data.loop_triangles, 'vertices', 3, np.int32)
    pose = np.array(obj.matrix_world, dtype=np.float32)
    return p @ pose[:3, :3].T+pose[:3, 3], t


def determinant(uv, faces):
    a, b, c = uv[faces, :2].astype(float).transpose(1, 0, 2)
    x, y = (b-a).T
    u, v = (c-a).T
    return abs(x*v-y*u).min()


def surfaces(objects):
    for ob in objects:
        d = ob.data
        p, tri = shape(ob)
        a, b, c = p[tri].astype(float).transpose(1, 0, 2)
        check(np.isfinite(p).all() and len(tri) and ob.get('holding_plot') == 'E1',
              'Invalid E1 placement '+ob.name)
        check(np.linalg.norm(np.cross(b-a, c-a), axis=1).min() > 2.e-10,
              'Degenerate transformed triangle '+ob.name)
        uv = array(d.attributes['holding_surface'].data, 'vector', 3)
        label = uv[tri, 2]
        check(np.isfinite(uv).all() and (label == label[:, :1]).all()
              and determinant(uv, tri) > 2.e-10, 'Bad metric chart '+ob.name)
        check(d.normals_domain == 'POINT' and not d.uv_layers.active and ob['emitter'] == 0,
              'Wrong export layout '+ob.name)
        yield p, tri


def linked(parts):
    """Test the actual contacts, including both ends of each stitch."""
    trees = [bvh(*part) for part in parts]
    check(len(parts) == 16, "Revisit the E1 groups")
    expected = {(0, 1), (1, 2), (1, 3), (2, 3), (0, 4), (0, 5), (0, 6),
                (8, 9), (8, 10), (8, 11), (12, 13), (13, 14), (13, 15)}
    for i, a in enumerate(trees):
        for j in range(i):
            pair = j, i
            hits = a.overlap(trees[j])
            check(bool(hits) == (pair in expected), 'Unexpected E1 contact '+str(pair))
            if pair == (13, 15):
                # No part of the ticking can poke through the upper face.
                tri = parts[i][1][np.array(hits)[:, 0]]
                check((tri.max(1) >= 105*190).all(), 'Exposed casing through wool')
            if pair in ((1, 3), (2, 3)):
                p, tri = parts[i]
                first = np.bincount(tri.min(1), minlength=len(p))
                last = np.bincount(tri.max(1), minlength=len(p))
                ends = np.flatnonzero(np.cumsum(first-last) == 0)
                touched = np.unique(np.searchsorted(ends, tri[np.array(hits)[:, 0], 0]))
                # Seventy-four independent lines precede the needle and its thread.
                check(np.isin(np.arange(74), touched).all(),
                      'Overcast seam does not pass through both cloths')


def clear(shell, parts):
    """Reject any unplanned intersection with the full E1 building or hearth."""
    groups = (parts[:8], parts[8:12], parts[12:])
    for ob in shell:
        p, f = shape(ob)
        for group in groups:
            xyz = np.vstack([v for v, _ in group])
            lo, hi = xyz.min(0)-.001, xyz.max(0)+.001
            if (p.min(0) > hi).any() or (p.max(0) < lo).any():
                continue
            code = np.zeros(len(p), np.uint8)
            for k in range(3):
                code |= (p[:, k] < lo[k]).astype(np.uint8) << (k*2)
                code |= (p[:, k] > hi[k]).astype(np.uint8) << (k*2+1)
            culled = (code[f[:, 0]] & code[f[:, 1]] & code[f[:, 2]]) > 0
            if not culled.all():
                used, remap = np.unique(f[~culled], return_inverse=True)
                tree = bvh(p[used], remap.reshape(-1, 3))
                for item in group:
                    check(not tree.overlap(bvh(*item)), 'Collision with '+ob.name)


class Sink:
    """Exercise the actual exporter in memory, without saving another scene."""
    def with_suffix(self, suffix):
        return self

    def open(self, mode):
        return BytesIO()

    def write_text(self, text, encoding):
        pass

    def __str__(self):
        return 'E1 (memory)'


def native():
    maps = BytesIO(b'\0'*64)
    maps.seek(0, 2)
    materials = {}
    holding_charts.CORNERS.clear()

    def pack(name, vertices, triangles):
        v, f = holding_charts.seam(name, vertices, triangles)
        f = f.reshape(-1, 3)
        holding_materials.assign(name, v, materials, maps)
        label = v[f, 14]
        valid = ((label == label[:, :1]).all() and label.min() > 0
                 and determinant(v[:, 12:14], f) > 1.e-10
                 and np.allclose(np.linalg.norm(v[:, 4:7], axis=1), 1., atol=.0001)
                 and (v[:, 3] > .1).all() and (v[:, 3] <= 1.).all())
        check(valid, 'Bad packed E1 surface '+name)
        return v, f.ravel()

    data = {}
    bench.export(Sink(), data, seam=pack)
    check('faded_wool' in materials and 'iron' in materials and 'latten' in materials,
          'Missing E1 native maps')
    return len(materials)


def contrast():
    """Relative linear luminance RMS at the physical resolution of the maps."""
    def rms(name):
        pixels, mean, _ = tile(name)
        srgb = pixels[0, ..., :3].astype(float)/255.
        linear = ((srgb+.055)/1.055)**2.4/mean
        return (linear @ [.2126, .7152, .0722]).std()

    check(SPEC['faded_wool'][:4] == SPEC['wool'][:4], 'E1 wool repeat changed')
    ratio = rms('faded_wool')/rms('wool')
    check(.55 < ratio < .70, 'Unexpected faded twill contrast')
    return ratio


def approaches(scene, site, boxes):
    """Continue both of the shell routes to actual inspection positions."""
    context = bpy.context.evaluated_depsgraph_get()
    walls = np.asarray(boxes)
    minimum = np.inf
    for route in (((.861, .675), (1.065, .894), (3.332, .894), (3.528, .091),
                   (3.528, -.79), (3.664, -.972)),
                  ((-2.136, .008), (-4.22, .074))):
        for a, b in zip(route, route[1:]):
            stations = np.linspace(a, b, 121)
            p = np.array(site.xy(*stations.T)).T[:, None, :]
            distance = np.linalg.norm(p-np.clip(p, walls[:, :2], walls[:, 2:]), axis=2)
            minimum = min(distance.min(), minimum)
            check(distance.min() > .34, f'Insufficient access {a} to {b} {distance.min()}')
            walk = np.subtract(b, a)
            side = np.array([-walk[1], walk[0]])/np.linalg.norm(walk)
            for shift in np.linspace(-.3, .3, 11):
                for height in np.linspace(.051, 1.916, 22):
                    start = holding_east_check.world(site, (*np.add(a, shift*side), height))
                    end = holding_east_check.world(site, (*np.add(b, shift*side), height))
                    ray = end-start
                    hit = scene.ray_cast(context, start, ray.normalized(), distance=ray.length)
                    check(not hit[0], f'Furniture route blocked by {hit[4]}')
    return minimum


def main():
    scene = bench.reset()
    ground = holding_green.apply(holding_routes.apply(Ground()), sites=('E1',))
    site = ground.green.plots['E1']
    boxes = holding_east_inside.make(ground)
    scene.view_layers[0].update()
    items = list(scene.objects)
    parts = list(surfaces(items))
    for index in (1, 2, 6, 15):
        attr = items[index].data.attributes['holding_surface']
        check(FADED_WOOL in array(attr.data, 'vector', 3)[:, 2], 'Wrong twill family')
    linked(parts)
    count = sum(seated(ground, g) for g in (parts[:8], parts[8:12], parts[12:]))
    ratio, maps = contrast(), native()
    prior = holding_east.make(ground)
    scene.view_layers[0].update()
    clear([o for o in scene.objects if o not in items], parts)
    walked = holding_east_check.routes(scene, site, boxes+prior)
    margin = approaches(scene, site, boxes+prior)
    print(f"E1 INTERIOR PASS  {sum(len(t) for _, t in parts)} triangles, "
          f"{count} supported sections, {maps} maps, relative twill RMS {ratio:.3f}, "
          f"{len(boxes)} new and {len(prior)} prior barriers, {walked}, {margin:.3f} m to stations")


if __name__ == '__main__':
    main()
