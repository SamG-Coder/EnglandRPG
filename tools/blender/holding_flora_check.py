"""BlenderCLI verification of the installed grassland and east dale."""
from argparse import ArgumentParser
from pathlib import Path
import json
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_dale_growth as growth
import holding_fields
import holding_flora as flora
import holding_green
import holding_loam
import holding_manor_ground
import holding_oven_ground
import holding_routes
from holding_grazing_check import packed_points, signature
from holding_ground import Ground
from holding_yard_check import array, check


def _world(rows, points):
    # Mirror the native column-major heading, scale and fitted slope in f32.
    x, y, z, angle, scale, dx, dy = rows.T.astype("f")
    a, b = scale*np.cos(angle), scale*np.sin(angle)
    matrix = np.zeros((len(rows), 3, 3), "f")
    matrix[:, 0, 0], matrix[:, 0, 1] = a, -b
    matrix[:, 1, 0], matrix[:, 1, 1] = b, a
    matrix[:, 2, 0], matrix[:, 2, 1] = dx*a+dy*b, dy*a-dx*b
    matrix[:, 2, 2] = scale
    check(np.min(np.linalg.det(matrix)) > .18, "invalid slope transform")
    return points.astype('f')@matrix.transpose(0, 2, 1)+np.column_stack((x, y, z))[:, None, :]


def _planted(ground, rows, points):
    p = _world(rows, points)
    return p[:, :, 2]-ground.height(p[:, :, 0], p[:, :, 1])


def _packed(scene, data):
    n, m = data["vertices"], data["triangles"]
    mesh = scene.with_suffix(".bin")
    check(mesh.stat().st_size == 64*n+12*m, "wrong Village pack size")
    v = np.memmap(mesh, "<f4", "r", 0, (n, 16))
    f = np.memmap(mesh, "<u4", "r", n*64, (m, 3))
    records = {}
    start = 0
    for part in data["parts"]:
        name = part["name"]
        tri = f[start:start+part["triangles"]]
        start += len(tri)
        if name.startswith((flora.PREFIX, growth.PREFIX)):
            lo = tri.min()
            block = v[lo:tri.max()+1]
            check(np.isfinite(block).all() and (block[:, 14] >= 0.).all(), "invalid surface")
            records[name] = signature(block[:, :3], tri-lo)
    return records


def _dale(g, plants, placed, recorded):
    """Check the new stock against the installed geometry and terrain."""
    samples = []
    bundles = 0

    def audit(obj, stock, rows):
        nonlocal bundles
        mesh = obj.data
        mesh.calc_loop_triangles()
        xyz = array(mesh.vertices, "co", 3)
        faces = array(mesh.loop_triangles, "vertices", 3, np.int32)
        packed_points(obj, xyz, faces, recorded)
        check(np.array_equal(rows, placed[obj.name]), "changed placements for "+obj.name)
        feet = np.concatenate(stock.feet)
        tips = np.concatenate(stock.crowns)
        if obj.name.startswith(growth.PREFIX+"Tied grain"):
            bundles += len(feet)*len(rows)
            p = _world(rows, xyz)
            check(g.cut(p[:, :, 0], p[:, :, 1]).min() > .55, "grain outside the harvest")
        else:
            check(g.arable(*rows[:, :2].T).max() < .001, "dale plants in a working strip")
        low = _planted(g, rows, feet)
        high = _planted(g, rows, tips)
        samples.append((low.size, -low.max(), high.min()))

    rebuilt = {}
    growth.add(g, plants, rebuilt, audit)
    check(rebuilt == placed and bundles == 196, "incomplete east bank or harvest")
    n, cover, top = np.asarray(samples).T
    check(cover.min() > .0089 and top.min() > .0109, "floating feet or buried tips")
    print(f"{len(placed)} matching meshes, {bundles} sheaves, {int(n.sum()):,} basal points. "
          f"Minimum cover {1000*cover.min():.2f} mm, tip clearance {1000*top.min():.2f} mm")
    print("EAST DALE PASS")


def verify(scene):
    bench.reset()
    g = holding_fields.apply(holding_routes.apply(Ground()))
    g = holding_oven_ground.apply(g, "common")
    g = holding_manor_ground.apply(holding_green.apply(g, ("E1",)))
    holding_loam.finish(g)
    data = json.loads(scene.read_bytes())
    barriers = data["site"]["barriers"]
    patches = data["site"]["patches"]
    placed = {k: v for k, v in patches.items() if k.startswith(flora.PREFIX)}
    recorded = _packed(scene, data)
    dale = {k: v for k, v in patches.items() if k.startswith(growth.PREFIX)}
    plants = data["site"]["plants"]
    check(placed.keys() | dale.keys() == recorded.keys(), "missing grassland geometry")
    del data
    samples = []

    def audit(obj, stock, rows):
        xyz, faces, *_ = stock
        packed_points(obj, xyz, faces, recorded)
        check(np.array_equal(rows, placed[obj.name]), "changed placements for "+obj.name)
        free, _, _ = flora._grassland(g, barriers, *rows[:, :2].T)
        check(free.all(), "obstructed or cultivated land")
        if "Quaking grass" in obj.name:
            starts, step = flora._components(xyz, faces)
            heads = starts[step == 30]
            check(len(heads) > 0, "missing spikelets")
            length = np.ptp(xyz[heads[:, None]+np.arange(30), 2], axis=1)
            planted = length[:, None]*rows[:, 4]
            check(planted.min() >= .004 and planted.max() <= .0072,
                  "spikelets out of scale")
            check(np.max(abs(xyz[heads[:, None]+np.arange(24, 29)].mean(1)
                             -xyz[heads[:, None]-np.arange(2, 5)].mean(1))) < 2e-6,
                  "detached spikelets")
        feet, tips = flora._supports(xyz, faces)
        points = np.vstack((feet, tips))
        for i in range(0, len(rows), 32):
            gap = _planted(g, rows[i:i+32], points)
            samples.append((gap[:, :len(feet)].size, -gap[:, :len(feet)].max(),
                            gap[:, len(feet):].min()))

    rebuilt = {}
    flora.add(g, scene.parent, barriers, rebuilt, audit)
    check(rebuilt == placed and sum(map(len, placed.values())) == flora.COUNT,
          "incomplete grassland")
    n, cover, top = np.asarray(samples).T
    check(cover.min() > .0059 and top.min() > .0149, "exposed roots or buried tips")
    print(f"{len(placed)} matching meshes, {int(n.sum()):,} basal points. "
          f"Minimum cover {1000*cover.min():.2f} mm, tip clearance {1000*top.min():.2f} mm")
    print("CHALK GRASSLAND PASS")
    _dale(g, plants, dale, recorded)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True)
    verify(parser.parse_args(sys.argv[1:]).scene)
