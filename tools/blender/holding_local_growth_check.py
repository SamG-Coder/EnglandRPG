"""Check the native wayside library and its direct shoots with BlenderCLI."""
from argparse import ArgumentParser
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_fields
import holding_green
import holding_local_growth as growth
import holding_manor_ground
import holding_oven_ground
import holding_routes
from holding_fields_check import _world
from holding_ground import Ground
from holding_routes import _box, _distance, _shore_distance
from holding_yard_check import array, check, seated


class _Flat:
    @staticmethod
    def height(x, y):
        return 0.


def _surface(obj):
    mesh = obj.data
    mesh.calc_loop_triangles()
    v = array(mesh.vertices, "co", 3)
    f = array(mesh.loop_triangles, "vertices", 3, np.int32)
    uv = array(mesh.attributes["holding_surface"].data, "vector", 3)
    normals = array(mesh.vertices, "normal", 3)
    check(np.allclose(np.linalg.norm(normals, axis=1), 1., atol=1.e-4), "invalid normals")
    family = uv[f, 2]
    check(np.isin(family, [7, 9, 10, 18, 20, 21]).all() and np.all(family == family[:, :1]),
          "mixed or unknown wayside family")
    for p in (v, uv):
        a, b, c = p[f].transpose(1, 0, 2)
        double = np.linalg.norm(np.cross(b-a, c-a), axis=1)
        check(np.isfinite(p).all() and double.min() > 1.e-10, "degenerate triangles or chart")
    check(0 < len(obj.name.encode("utf-8")) <= 63, "prototype name truncated")
    return v, f


def _clear(g, barriers, x, y, radius, *, individual=False):
    floor, tread = growth._paths(g, x, y, growth._rebuilt())
    objects, _ = growth._obstacles(x, y, barriers)
    west = _box(x, y, -47., 24., -24., 46.)
    check(np.min(floor-radius) > .14, "foundation clearance")
    check(np.min(tread-radius) > .005, "tread clearance")
    check(np.min(objects-radius) > .005, "plant reaches a collision rectangle")
    check(np.min(west-radius) > .005, "overlap with holding_verge")
    if individual:
        check(np.min(_shore_distance(x, y)) > 4.45, "direct shoots in the wet fringe")
    else:
        # Independently inspect the actual interpolated centrelines, also
        # across intersections and at the ends of the walk projections.
        for line, width, _ in growth._lines(g):
            l, b = line.xy.min(0)-3.
            r, t = line.xy.max(0)+3.
            use = (x > l) & (x < r) & (y > b) & (y < t)
            if use.any():
                d = _distance(x[use], y[use], line.xy)
                check(np.min(d-radius[use]) > width, "clipped centreline")
    return float(np.min(tread-radius)), float(np.min(objects-radius))


def _build(g, barriers):
    totals = np.zeros(3, np.int64)
    bounds = [-np.inf, np.inf]
    placements = []
    shoreline = [np.inf]
    before = set(bpy.context.scene.objects.keys())

    def audit(obj, stock, rows):
        v, f = _surface(obj)
        check(np.isfinite(rows).all() and rows.shape[1] == 7 and len(rows), "bad descriptors")
        check(seated(_Flat(), [(v, f)]) > 0, "unattached leaf or flower")
        feet = np.concatenate(stock.feet)
        crowns = np.concatenate(stock.crowns)
        witnesses = np.vstack((feet, crowns))
        check(np.isin(witnesses.view("V12"), v.view("V12")).all(), "unverified support point")
        check(np.hypot(*v[:, :2].T).max() <= stock.radius+1.e-6, "unbounded stock")
        for first in range(0, len(rows), 96):
            block = rows[first:first+96]
            bounds[0] = max(bounds[0], _world(g, block, feet).max())
            bounds[1] = min(bounds[1], _world(g, block, crowns).min())
            # Check every vertex near the fast-changing northern pond cap.
            bank = block[block[:, 1] < -280.]
            if len(bank):
                x, y, _, a, s, _, _ = bank.T.astype("f")[:, :, None]
                u, w = v[:, :2].T
                c, q = np.cos(a)*s, np.sin(a)*s
                shore = _shore_distance(x+c*u-q*w, y+q*u+c*w)
                shoreline[0] = min(shoreline[0], shore.min())
        totals[:] += (len(f), len(f)*len(rows), len(feet)*len(rows))
        placements.append(np.column_stack((rows[:, :2], stock.radius*rows[:, 4])))
        print(f"{obj.name}, {len(f):,} triangles, {len(rows)} placements", flush=True)

    stock = growth.library(g, barriers, audit=audit)
    check(len(stock) == sum(v for _, v, _ in growth.TYPES), "missing stock")
    check(0 < totals[0] <= 180000 and sum(map(len, stock.values())) == 15000,
          "instance budget exceeded")
    check(bounds[0] < -.0029 and bounds[1] > .0034, "support in native precision")
    check(4.45 < shoreline[0] < 10., "wet fringe clearance")
    x, y, radius = np.concatenate(placements).T
    path, obstacle = _clear(g, barriers, x, y, radius)
    if hasattr(g, "manor"):
        u, w = g.manor.uv(x, y)
        apron = (u > -26.) & (u < -13.) & (w > 4.) & (w < 19.)
        check(apron.sum() > 65, "bare southern manor apron")
        print(f"Southwest manor apron {apron.sum()} patches")
    print(f"Library {totals[0]:,} source, {totals[1]:,} expanded triangles, "
          f"{totals[2]:,} rooted pieces, minimum burial {-1000*bounds[0]:.2f} mm, "
          f"minimum exposure {1000*bounds[1]:.2f} mm")
    print(f"Minimum plan gap {path:.4f} m to a tread, {obstacle:.4f} m to a collision box, "
          f"minimum pond bank coordinate {shoreline[0]:.3f} m")

    static = set(bpy.context.scene.objects.keys())-before-set(stock)
    extra = blades = 0
    for name in sorted(static):
        check(name.endswith("scattered shoots"), "unexpected direct mesh")
        v, f = _surface(bpy.context.scene.objects[name])
        # Each section consists of seven rings with a separate central rib.
        dz = (v[:, 2]-g.height(*v[:, :2].T)).reshape(-1, 21)
        check(np.all(dz.min(1) < -.019) and np.all(dz.max(1) > .012),
              "directly fitted blade lost contact")
        _clear(g, barriers, *v[:, :2].T, np.zeros(len(v)), individual=True)
        extra += len(f)
        blades += len(dz)
    check(0 < extra <= 150000, "direct shoot budget")
    print(f"Direct shoots {extra:,} triangles, {blades:,} supported blades")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--routes-only", action="store_true")
    parser.add_argument("--controlled", action="store_true")
    parser.add_argument("--rebuilt", action="store_true", help="Check the comparative chancel")
    parser.add_argument("--structures", action="store_true", help="Include detailed building colliders")
    args = parser.parse_args(sys.argv[1:])
    bench.reset()
    g = holding_routes.apply(Ground())
    if not args.routes_only:
        g = holding_fields.apply(g)
        g = holding_oven_ground.apply(g, "controlled" if args.controlled else "common")
        g = holding_green.apply(g, ("E1",))
        g = holding_manor_ground.apply(g, blocked=args.controlled)
    boxes = g.boundary()
    if not args.routes_only:
        import holding_east_flax
        import holding_east_yard
        import holding_stems
        boxes.extend(holding_east_yard.make(g))
        boxes.extend(holding_east_flax.make(g))
        if args.structures:
            import holding_church
            import holding_east
            import holding_manor
            import holding_oven
            boxes.extend(holding_east.make(g))
            boxes.extend(holding_manor.make(g, blocked=args.controlled))
            boxes.extend(holding_church.make(g, variant="rebuilt" if args.rebuilt else "apse"))
            check(growth._rebuilt() == args.rebuilt, "chancel detection")
            boxes.extend(holding_oven.make(g))
        # Conservative test trunks, without loading a TreeGen archive.
        for _, x, y, _, _ in holding_stems.additional(g, boxes):
            boxes.append((x-.245, y-.245, x+.245, y+.245))
    check(growth.library(g, boxes, 0) == {}, "zero budget")
    _build(g, boxes)
    print("WAYSIDE PASS", len(boxes), "collision rectangles")


if __name__ == "__main__":
    main()
