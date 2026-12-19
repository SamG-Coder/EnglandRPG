"""BlenderCLI checks for wall geometry, contact, native seams and the two tiles."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_buildings
import holding_charts
import holding_east
import holding_east_frame
import holding_east_wall
import holding_endgrain
import holding_green
import holding_routes
from holding_build_check import require, topology
from holding_build_maps import SPEC, tile
from holding_build_parts import ENDS, SKINS, Parts, Wall
from holding_east_check import supports
from holding_ground import Ground
from holding_yard_check import array

# The earlier village12 subtotals cover wall components exclusively. The
# roof, ground apron and carpentry have independent checks and budgets.
V12 = {
    'H01 House': 230848+9660+22084+130612,
    'H01 Barn': 227472+21612+21784+109816,
    'South House': 226252+8712+22084+153818,
    'North House': 229836+22040+119200,
    'E1 House': 174696+8712+1680+143424,
}
GROUPS = {'Chalk core', 'Course work', 'Daub and washes', 'Revealed weave',
          'Raised chalk beds', 'Packed earth'}


def materials():
    extra = 0
    for name, prior in (('plaster', 1024), ('chalk', 512)):
        w, h = SPEC[name][:2]
        pix, mean, rough = tile(name)
        extra += pix.nbytes-12*prior**2
        require(pix.nbytes == 12*w*h and pix.nbytes % 64 == 0, 'Unaligned '+name)
        require(rough > .76 and mean.min() > .4 and mean.max() < .62, name+' tint')
        normal = pix[1, ..., :3].astype('f')/127.5-1.
        require(abs(np.linalg.norm(normal, axis=2)-1.).max() < .008, name+' normal')
        light = pix[0, ..., 1].astype('f')
        for axis in (0, 1):
            delta = abs(light-np.roll(light, 1, axis))
            seam = np.take(delta, 0, axis=axis).mean()
            require(seam < 1.78*delta.mean() and delta.mean() > .25, name+' seam')
        print(name, w, h, 'normal RMS', normal[..., :2].std(), 'roughness', rough)
    require(extra <= 35_000_000, 'Wall texture budget')
    print('Additional map bytes', extra, flush=True)


def native(ob):
    """Every cut keeps its original positions and receives a usable chart."""
    mesh, name = ob.data, ob.name
    p = array(mesh.vertices, 'co', 3)
    t = array(mesh.loop_triangles, 'vertices', 3, np.int32)
    source = np.zeros((len(p), 16), 'f')
    source[:, :3] = p
    source[:, 4:7] = array(mesh.vertices, 'normal', 3)
    v, index = holding_charts.seam(name, source, t.copy().ravel())
    tri = index.reshape(-1, 3)
    require(np.array_equal(p[t], v[tri, :3]), name+' seam motion')
    if name in SKINS:
        kind, uv, xyz = SKINS[name]
        require(np.array_equal(v[:, :3], xyz) and ob['holding_material'] == kind,
                name+' wrong material order')
        cut = np.zeros(len(v), bool)
        if name in holding_endgrain.CHARTS:
            cut[holding_endgrain.CHARTS[name]] = True
        labels = cut[tri]
    else:
        attr = mesh.attributes['holding_surface']
        raw = array(attr.data, 'vector', 3)
        uv = holding_charts.CORNERS.get(name, raw)
        labels = uv[tri, 2]
    require(np.all(labels == labels[:, :1]), name+' mixed material face')
    a, b, c = uv[tri, :2].astype(float).transpose(1, 0, 2)
    x, y = b-a, c-a
    area = abs(x[:, 0]*y[:, 1]-x[:, 1]*y[:, 0])
    require(np.isfinite(area).all() and area.min() > 1.e-12, name+' collapsed chart')
    return area.min()


def rubble(spec, ob):
    """A folded face can still be manifold and have positive signed volume."""
    from mathutils.bvhtree import BVHTree
    p = array(ob.data.vertices, 'co', 3)
    f = array(ob.data.loop_triangles, 'vertices', 3, np.int32)
    # Each clast has its own contiguous set of vertices. Overlap with a
    # second piece seated against it is intentional. Test self-contact.
    delta = np.bincount(f.min(1), minlength=len(p))-np.bincount(f.max(1), minlength=len(p))
    ends = np.flatnonzero(np.cumsum(delta) == 0)
    part = np.searchsorted(ends, f[:, 0])
    tree = BVHTree.FromPolygons(p.tolist(), f.tolist(), all_triangles=True)
    i, j = np.asarray(tree.overlap(tree), dtype=np.int32).reshape(-1, 2).T
    same = (i < j) & (part[i] == part[j])
    common = (f[i[same], None, :] == f[j[same], :, None]).any((1, 2))
    require(common.all(), spec.name+' stone intersects itself')
    x0, y0, x1, y1 = spec.bounds
    require((p.min(0) >= [x0-.094, y0-.094, spec.z-.115]).all() and
            (p.max(0) <= [x1+.094, y1+.094, spec.z+.427]).all(),
            spec.name+' stone out of bounds')
    print(spec.name, 'checked individual stones and wedges', len(ends))


def walls(ground, spec):
    """Advance each building's actual random stream up to each wall."""
    for registry in (SKINS, ENDS, holding_charts.CORNERS, holding_endgrain.CHARTS):
        registry.clear()
    scene = bench.reset()
    if spec.name == 'E1 House':
        h = holding_east.House(ground, ground.green.plots['E1'])
        holding_east_frame.structure(h)
        holding_east_wall.exterior(h)
        h.other = {k: g for k, g in h.other.items() if k in GROUPS}
    else:
        h = Parts(ground, spec)
        holding_buildings.structure(h)
        for side in 'SENW':
            wall = Wall(h, side)
            wall.build()
            for aperture in wall.holes:
                holding_buildings.opening(wall, *aperture)
    h.groups = {k: g for k, g in h.groups.items() if k in GROUPS}
    h.finish()
    if spec.name.startswith('H01 '):
        blocks = scene.objects[spec.name+' | Course work']
        rubble(spec, blocks)
        mass = len(blocks.data.loop_triangles)+len(scene.objects[spec.name+' | Chalk core'].data.loop_triangles)
        previous = 234660 if spec.name == 'H01 House' else 201264
        require(mass <= previous+50_000, spec.name+' rubble budget')
    total = sum(topology(ob)[1] for ob in scene.objects)
    count = supports(scene, ground)
    least = min(native(ob) for ob in scene.objects)
    delta = total-V12[spec.name]
    print(spec.name, total, 'triangles, delta', delta, 'supported', count,
          'minimum chart determinant', least, flush=True)
    return delta


def main():
    materials()
    ground = holding_green.apply(holding_routes.apply(Ground()), sites=('E1',))
    specs = holding_buildings.layouts(ground)+[holding_east.layout(ground.green.plots['E1'])]
    extra = sum(walls(ground, spec) for spec in specs)
    require(extra <= 550_000, 'Wall triangle budget')
    print('Wall checks passed, additional triangles', extra, flush=True)


if __name__ == '__main__':
    main()
