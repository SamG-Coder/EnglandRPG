"""Run with BlenderCLI. Verify the harvested grain and local plant library."""
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_field_patches
import holding_fields
import holding_margins
import holding_routes
from holding_ground import Ground
from holding_yard_check import array, check, geometry, seated


def _world(ground, transforms, vertices):
    """Reconstruct the affine transform independently in native precision."""
    x, y, z, angle, s, gx, gy = transforms.T.astype("f")
    co, si = s*np.cos(angle), s*np.sin(angle)
    matrix = np.zeros((len(x), 3, 3), "f")
    matrix[:, 0, 0], matrix[:, 0, 1] = co, -si
    matrix[:, 1, 0], matrix[:, 1, 1] = si, co
    matrix[:, 2, 0] = gx*co+gy*si
    matrix[:, 2, 1] = gy*co-gx*si
    matrix[:, 2, 2] = s
    check(np.min(np.linalg.det(matrix)) > .4, "invalid instance transform")
    points = vertices@matrix.transpose(0, 2, 1)+np.column_stack((x, y, z))[:, None, :]
    return points[:, :, 2]-ground.height(points[:, :, 0], points[:, :, 1])


def _test_library(g):
    totals = np.zeros(3, np.int64)
    bounds = [-np.inf, np.inf]
    placements = []

    def check_stock(obj, stock, rows):
        check(obj.type == "MESH" and np.isfinite(rows).all() and rows.shape[1] == 7,
              "malformed stock or placements")
        data = obj.data
        data.calc_loop_triangles()
        v = array(data.vertices, "co", 3)
        f = array(data.loop_triangles, "vertices", 3, np.int32)
        uv = array(data.attributes["holding_surface"].data, "vector", 3)
        family = uv[f, 2]
        check(np.isin(family, (7, 18, 21)).all() and np.all(family[:, 0:1] == family),
              "mixed field family")
        normals = array(data.vertices, "normal", 3)
        check(np.allclose(np.linalg.norm(normals, axis=1), 1., atol=1.e-4), "invalid normals")
        for p in (v, uv):
            a, b, c = p[f].transpose(1, 0, 2)
            check(np.linalg.norm(np.cross(b-a, c-a), axis=1).min() > 1.e-10,
                  "degenerate vegetation or UV chart")
        feet, tips = np.concatenate(stock.feet), np.concatenate(stock.crowns)
        # Verify the actual Blender islands and support vertices, including
        # narrow stems and tiny leaves, before transforming those samples.
        delta = np.zeros(len(v), np.int32)
        np.add.at(delta, f.min(1), 1)
        np.add.at(delta, f.max(1), -1)
        starts = np.r_[0, 1+np.flatnonzero(np.cumsum(delta) == 0)[:-1]]
        check(np.array_equal(v[starts], feet), "root order or section count changed")
        check(np.array_equal(np.maximum.reduceat(v[:, 2], starts), tips[:, 2]), "leaf order changed")
        for first in range(0, len(rows), 128):
            block = rows[first:first+128]
            bounds[0] = max(bounds[0], _world(g, block, feet).max())
            bounds[1] = min(bounds[1], _world(g, block, tips).min())
        totals[:] += (len(f), len(f)*len(rows), len(feet)*len(rows))
        placements.append(rows)
        print(f"{obj.name}, {len(f):,} triangles, {len(rows)} placements")

    library = holding_field_patches.build(g, 8000, check_stock)
    check(len(library) == 12 and sum(map(len, library.values())) == 8000,
          "incomplete local patch library")
    check(bounds[0] < -.008 and bounds[1] > .010, "unsupported or buried field vegetation")
    x, y = np.concatenate(placements)[:, :2].T
    check(holding_routes._distance(x, y, holding_routes.ROAD).min() > 9.,
          "stock patch near an active road")
    print(f"LIBRARY PASS  {totals[0]:,} source triangles, {totals[1]:,} if expanded, "
          f"{totals[2]:,} sections, minimum burial {-1000*bounds[0]:.1f} mm, "
          f"minimum exposure {1000*bounds[1]:.1f} mm")
    return totals[0]


def main():
    bench.reset()
    before = holding_routes.apply(Ground())
    g = holding_fields.apply(before)
    check(not holding_margins.make(g), "unexpected margin collisions")
    holding_margins._check(g)
    bench.reset()
    check(not holding_fields.make(g), "unexpected outlying obstacles")
    count = sections = 0
    for obj in bpy.context.scene.objects:
        p, f = geometry(obj)
        check(g.cut(*p[:, :2].T).min() > .55, "sheaves outside the harvested area")
        sections += seated(g, [(p, f)])
        count += len(f)
    print(f"STOOKS PASS  {count:,} triangles and {sections:,} supported parts")
    stock = _test_library(g)
    extra = len(g.triangles)-len(before.triangles)+stock+count
    check(0 < extra <= 3_000_000, "field source geometry budget exceeded")
    print(f"FIELDS PASS  {extra:,} extra triangles")


if __name__ == "__main__":
    main()
