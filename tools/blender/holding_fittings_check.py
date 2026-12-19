"""BlenderCLI checks for fittings on both church plans. No rendering."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_church
import holding_fittings
from holding_ground import Ground
from holding_church_check import check_route
from holding_neighbours_check import bvh
from holding_routes import CHURCH, apply, church_uv
from holding_yard_check import array, check, seated


class Flags:
    def height(self, x, y):
        u, _ = church_uv(x, y)
        return CHURCH[2]+np.where(u < 3.24, .034, .057)


def geometry(o):
    mesh = o.data
    mesh.calc_loop_triangles()
    p = array(mesh.vertices, "co", 3)
    tri = array(mesh.loop_triangles, "vertices", 3, np.int32)
    uv = array(mesh.attributes["holding_surface"].data, "vector", 3)
    tags = uv[tri, 2]
    n = array(mesh.vertices, "normal", 3)
    check(np.isfinite(uv).all() and (tags == tags[:, :1]).all() and
          np.isin(tags, [1, 3, 5, 14, 19, 29, 30]).all(), "Invalid chart "+o.name)
    check(np.allclose(np.linalg.norm(n, axis=1), 1., atol=1.e-4), "Invalid normals "+o.name)
    a, b, c = p[tri].transpose(1, 0, 2)
    u, v, w = uv[tri, :2].transpose(1, 0, 2)
    x, y = (v-u).T
    s, t = (w-u).T
    check(abs(x*t-y*s).min() > 2.e-10 and
          np.linalg.norm(np.cross(b-a, c-a), axis=1).min() > 2.e-10,
          "Degenerate surface "+o.name)
    return p, tri


def top_edge(parts, variant):
    altars = ([(11.904, .0, 1.0945), (2.157, 5.937, 1.0475)]
              if variant == 'apse' else [(13.887, .0, 1.0945), (8.718, 5.936, 1.0625)])
    for (xyz, _), (x, y, z) in zip(parts[-2:], altars):
        u, v = church_uv(*xyz[:, :2].T)
        dz = xyz[:, 2]-z-CHURCH[2]
        centre = (abs(u-x) < .35) & (abs(v-y) < .65)
        check(centre.any() and dz[centre].min() > .00012 and dz[centre].max() < .0031,
              "Cloth not supported on the mensa")
        check(dz.min() < -.33, "Missing cloth return")


def main():
    ground = apply(Ground())
    for variant in ('apse', 'rebuilt'):
        scene = bench.reset()
        barriers = holding_church.make(ground, variant)
        prior = set(bpy.context.scene.objects)
        new = holding_fittings.make(ground, variant)
        scene.view_layers[0].update()
        props = [o for o in bpy.context.scene.objects if o not in prior]
        check(len(props) == 10, "Recheck fittings partitions")
        parts = [geometry(o) for o in props]
        sections = seated(Flags(), parts[:3])+seated(Flags(), parts[3:8])
        top_edge(parts, variant)
        c = [bvh(*part) for part in parts]
        for i, j in ((0, 1), (0, 2), (3, 4), (4, 6), (5, 6), (6, 7)):
            check(c[i].overlap(c[j]), f"Missing contact {i} to {j}")
        stone = next(o.data for o in prior if o.name.endswith(" | Flags"))
        stone.calc_loop_triangles()
        floor = bvh(array(stone.vertices, 'co', 3),
                    array(stone.loop_triangles, 'vertices', 3, np.int32))
        check(floor.overlap(c[0]) and floor.overlap(c[3]), "Feet not seated on flags")
        bounds = np.array(barriers)
        for box in new:
            x, y, a, b = box
            check(not ((x < bounds[:, 2]) & (a > bounds[:, 0]) &
                       (y < bounds[:, 3]) & (b > bounds[:, 1])).any(), "Existing barrier")
        audit = check_route(scene, ground, barriers+new, variant)
        print(f"FITTINGS PASS  {variant}, {sum(len(f) for _, f in parts)} triangles, "
              f"{sections} supported chest and desk sections, {len(new)} barriers, "
              f"church route {audit}", flush=True)


if __name__ == "__main__":
    main()
