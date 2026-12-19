"""BlenderCLI checks for E1’s entrances, lower yard and optional dry flax work."""
from argparse import ArgumentParser
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_east_flax
import holding_east_yard as yard
import holding_green
import holding_routes
from holding_ground import Ground
from holding_yard_check import check, geometry, seated


def _gate(ground):
    model = yard.Yard(ground)
    a = np.linspace(0., yard.OPEN, 102)[None, :, None]
    length = np.linspace(.048, yard.LENGTH+.052, 125)[:, None, None]
    side = np.array([-.055, 0., .055])
    x = yard.PIVOT[0]+length*np.cos(a)+side*np.sin(a)
    y = yard.PIVOT[1]-length*np.sin(a)+side*np.cos(a)
    grade = model.height(x, y)
    clearance = yard.sill(model)-yard.FALL*length-.011-grade
    check(clearance.min() > .04, "gate runs aground during swing")
    print(f"Minimum clearance under the swept leaf {clearance.min()*1000:.1f} mm")


def _walk(scene, terrain, boxes):
    site = terrain.green.plots["E1"]
    _, gate_v = terrain.green.approach("E1", True)
    _, door_v = terrain.green.approach("E1")
    context = bpy.context.evaluated_depsgraph_get()
    walls = np.asarray(boxes)
    check(np.isfinite(walls).all() and np.all(walls[:, :2] < walls[:, 2:]), "bad colliders")

    def test(name, start, end, required):
        line = np.asarray(end)-start
        length = np.linalg.norm(line)
        normal = np.array([-line[1], line[0]])/length
        path = np.linspace(start, end, 1+int(np.ceil(length/.023)))
        xy = np.column_stack(site.xy(*path.T))
        q = xy[:, None]-np.clip(xy[:, None], walls[:, :2], walls[:, 2:])
        distance = np.linalg.norm(q, axis=2).min()
        check(distance > required, f"{name} obstructed, nearest box {distance:.4f} m")
        ray_count = 0
        path = np.linspace(start, end, 1+int(np.ceil(length/.32)))
        for side in (-.231, 0., .231):
            x, y = site.xy(*(path+side*normal).T)
            z = terrain.height(x, y)
            for level in (.065, .45, .94, 1.36, 1.87):
                points = np.column_stack((x, y, z+level))
                for a, b in zip(points, points[1:]):
                    d = Vector(b-a)
                    hit = scene.ray_cast(context, Vector(a), d.normalized(), distance=d.length)
                    if hit[0]:
                        raise ValueError(f"{name} at height {level} meets {hit[4].name}")
                    ray_count += 1
        print(f"{name} minimum clearance {distance:.3f} m, {ray_count} clear rays")

    test("Southwest gate", (site.gate, gate_v), (site.gate, -6.2), .59)
    test("Passage", (site.door, door_v), (site.door, -6.2), .29)
    test("Yard", (site.gate, -6.2), (site.door, -6.2), .72)
    test("Croft", (site.door, -6.2), (site.door, -13.1), .78)
    test("To work stone", (site.door, -4.83), (2.01, -4.83), .313)
    test("Below board", (site.door, -6.23), (5.81, -6.23), .72)
    test("Gable return", (6.56, -6.), (6.56, 2.81), .395)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--house", action="store_true", help="Include E1 shell and furnishings")
    parser.add_argument("--without-flax", action="store_true")
    parser.add_argument("--full-terrain", action="store_true")
    args = parser.parse_args(sys.argv[1:])
    scene = bench.reset()
    g = holding_routes.apply(Ground())
    if args.full_terrain:
        import holding_fields
        import holding_oven_ground
        g = holding_oven_ground.apply(holding_fields.apply(g), "common")
    g = holding_green.apply(g, sites=("E1",))
    if args.full_terrain:
        import holding_manor_ground
        g = holding_manor_ground.apply(g)

    _gate(g)
    boxes = yard.make(g)
    if not args.without_flax:
        boxes += holding_east_flax.make(g)
    objs = list(scene.objects)
    check(len(objs) == (9 if args.without_flax else 15), "review assembly partitions")
    parts = [geometry(obj) for obj in objs]
    counts = [seated(g, parts[a:b]) for a, b in ((0, 3), (3, 5), (5, 8), (8, 9))]
    if not args.without_flax:
        counts.append(seated(g, parts[9:]))
    triangles = sum(len(t) for _, t in parts)
    check(triangles < 550000, "yard source geometry budget exceeded")
    print(f"Exterior {len(boxes)} boxes, {triangles:,} triangles, {sum(counts):,} supported sections")
    if args.house:
        import holding_east
        import holding_east_inside
        boxes += holding_east.make(g)
        boxes += holding_east_inside.make(g)
    bpy.context.view_layer.update()
    _walk(scene, g, boxes)
    print("E1 YARD PASS")


if __name__ == "__main__":
    main()
