"""BlenderCLI regression checks on exposed sheaves in the cart and barn."""
from pathlib import Path
import sys

from mathutils import Vector
from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_cart_cargo
import holding_manor_tools
import holding_manor_work
from holding_cart_frame import Park
from holding_ground import Ground
from holding_manor import Barn
from holding_manor_check import cut_ends
from holding_manor_ground import SITE
from holding_rick_check import pieces
from holding_yard_check import array, check, geometry
from holding_yard_surface import CORD, STRAW, STUBBLE


def visibility(points, triangles, fibres, eye, aim, fov):
    """Measure actual first hits on the load alone, before material filtering."""
    tree = BVHTree.FromPolygons(points.tolist(), triangles.tolist(), all_triangles=True)
    origin = Vector(eye)
    forward = (Vector(aim)-origin).normalized()
    right = forward.cross(Vector((0., 0., 1.))).normalized()
    down = forward.cross(right)
    scale = np.tan(np.deg2rad(.5*fov))/200.
    hits = strands = 0
    for row in range(225):
        line = forward+down*((row-112)*scale)
        for col in range(400):
            direction = (line+right*((col-199.5)*scale)).normalized()
            index = tree.ray_cast(origin, direction)[2]
            if index is not None:
                hits += 1
                strands += int(fibres[index])
    check(hits > 2000 and strands > .5*hits, 'Packed core dominates the visible crop')
    return strands, hits


def check_charts(points, triangles, chart, material):
    """Compare chart metres to the mesh along each face's principal directions."""
    select = material != CORD
    faces = triangles[select]
    xyz = points[faces].astype(float)
    uv = chart[faces, :2].astype(float)
    axes = np.linalg.inv(uv[:, 1:]-uv[:, :1]) @ (xyz[:, 1:]-xyz[:, :1])
    a, b = np.linalg.svd(axes, compute_uv=False).T
    ratio = a/b
    cut = ratio[material[select] == STUBBLE]
    check(len(cut) and cut.max() < 2., 'Missing or distorted cut surface')
    check(ratio.max() < 12., 'Stretched stalk ends')


def check_load(obj, expected, eye, aim, fov):
    points, triangles = geometry(obj)
    cut_ends(obj)
    chart = array(obj.data.attributes['holding_surface'].data, 'vector', 3)
    material = chart[triangles[:, 0], 2]
    check_charts(points, triangles, chart, material)
    fibres = np.zeros(len(triangles), bool)
    groups = []
    first = 0
    # Each broad core starts a bundle. The separate chart at its butt
    # is welded back to the same solid by pieces() for the contact test.
    for xyz, faces in pieces(obj):
        last = first+len(faces)
        kinds = set(material[first:last])
        tree = BVHTree.FromPolygons(xyz.tolist(), faces.tolist(), all_triangles=True)
        if STUBBLE in kinds:
            check(kinds == {STRAW, STUBBLE}, 'Missing longitudinal chart')
            groups.append([])
        elif kinds == {STRAW}:
            fibres[first:last] = True
        else:
            check(kinds == {CORD}, 'Unexpected grain material')
        check(bool(groups), 'First stalk has no sheaf')
        groups[-1].append(tree)
        first = last
    check(first == len(triangles) and len(groups) == expected, 'Missing bound sheaf')
    for i, group in enumerate(groups):
        linked, loose = group[:1], group[1:]
        for host in linked:
            for piece in loose.copy():
                if host.overlap(piece):
                    linked.append(piece)
                    loose.remove(piece)
        check(not loose, f'{len(loose)} loose pieces on {obj.name} sheaf {i+1}')
    strands, hits = visibility(points, triangles, fibres, eye, aim, fov)
    print(f'{expected} bound sheaves, {strands}/{hits} visible stalk and ear samples')
    return len(triangles)


def main():
    scene = bench.reset()
    ground = Ground()
    cargo = holding_cart_cargo.load(Park(ground))[0]
    barn = Barn(ground, SITE)
    holding_manor_work.work(barn)
    holding_manor_tools.prepare(barn)
    barn.finish()
    store = scene.objects['North Manor barn | Bound crop and cut ends']
    total = check_load(cargo, 9, (-5.39, -10.092, 1.427), (-7.7321, -13.1803, .4385), 71.)
    total += check_load(store, 14, (-48.5713, 119.4281, 5.371), (-48.8588, 117.7313, 4.459), 64.)
    print(f'SHEAVES PASS  {total} triangles')


if __name__ == '__main__':
    main()
