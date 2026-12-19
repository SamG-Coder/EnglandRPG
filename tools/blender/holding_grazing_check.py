"""Verify the new turf in BlenderCLI, optionally against an exported village."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_charts
import holding_fields
import holding_grazing as grass
import holding_green
import holding_loam
import holding_manor_ground
import holding_oven_ground
import holding_routes
from holding_fields_check import _world
from holding_ground import Ground
from holding_local_growth import _lines
from holding_local_growth_check import _surface
from holding_routes import _distance
from holding_yard_check import array, check


class Samples:
    """Root locations at ten-centimetre intervals, before and after."""
    def __init__(self):
        self.cells = np.zeros((2, 1201, 801), bool)
        self.density = np.zeros((1201, 801), int)

    def roots(self, x, y, layer=1):
        i = np.rint((x+15.)*10.).astype(int)
        j = np.rint((y+33.)*10.).astype(int)
        ok = (i >= 0) & (j >= 0) & (i < 801) & (j < 1201)
        self.cells[layer, j[ok], i[ok]] = True
        if layer == 1:
            np.add.at(self.density, (j[ok], i[ok]), 1)

    def transform(self, rows, feet, layer=1):
        u, v = feet[:, :2].T
        x, y, _, angle, size, _, _ = rows.T[:, :, None]
        c, s = np.cos(angle)*size, np.sin(angle)*size
        self.roots(x+u*c-v*s, y+u*s+v*c, layer)

    def original(self, path, data):
        """Read existing roots directly from the packed, seam-split meshes."""
        file = path.with_suffix(".bin")
        n, count = data["vertices"], data["triangles"]
        check(file.stat().st_size == 64*n+12*count, "wrong reference size")
        v = np.memmap(file, "<f4", "r", 0, (n, 16))
        f = np.memmap(file, "<u4", "r", 64*n, (count, 3))
        patches = data["site"]["patches"]
        offset = 0
        for part in data["parts"]:
            name = part["name"]
            tri = f[offset:offset+part["triangles"]]
            offset += len(tri)
            if name.startswith("Verge | folded"):
                # Each West Row blade has six cross-sections and 20
                # triangles. The first corner belongs to its basal row.
                self.roots(*v[tri[::20, 0], :2].T, layer=0)
            elif name.startswith("Wayside | ") and name in patches and "Chalk" not in name:
                p = v[tri.min():tri.max()+1, :3]
                feet = p[p[:, 2] < -.026]
                rows = np.array(patches[name])
                x, y = rows[:, :2].T
                take = (x > -12.) & (x < 63.) & (y > -32.) & (y < 84.)
                if take.any() and len(feet):
                    self.transform(rows[take], feet, layer=0)

    def measure(self, g, boxes):
        reach = self.cells.copy()
        blades = self.density.copy()
        for axis in (1, 2):
            reach |= np.roll(reach, -1, axis) | np.roll(reach, 1, axis)
            blades += np.roll(blades, -1, axis-1)+np.roll(blades, 1, axis-1)

        def sector(label, x0, x1, y0, y1, east=False):
            x, y = np.meshgrid(np.arange(x0, x1, .1), np.arange(y0, y1, .1))
            if east:
                x, y = g.green.plots["E1"].xy(x, y)
            d = grass.clearance(g, boxes, x.ravel(), y.ravel()).reshape(x.shape)
            test = (g.cover(x, y) > .51) & (d > .18)
            if label == "Lane west":
                test &= abs(x-g.lane_x(y)) < 2.41
            if label == "Lane east":
                test &= abs(x-g.lane_x(y)) < 4.12
            i, j = np.rint((x[test]+15.)*10.).astype(int), np.rint((y[test]+33.)*10.).astype(int)
            check(len(i) > 150, "empty grazing test region")
            old, new = reach[:, j, i]
            inner = self.cells[1, j, i]
            quantiles = np.percentile(blades[j, i]/.09, [10, 50, 90]).astype(int)
            print(f"{label} over {len(i):,} eligible points, previous {old.mean():.1%}, "
                  f"added layer {new.mean():.1%}, together {(old | new).mean():.1%}, "
                  f"added in cell {inner.mean():.1%}, added blades/m² p10/50/90 {quantiles}")
            check(new.mean() > .82, "gap in the new turf at "+label)
        sector("Upper green", -3.8, 17.2, 63., 74.1)
        sector("Around rick", .12, 16.4, 53.1, 67.0)
        sector("Track 4", 1.9, 17.8, 40., 53.)
        sector("Lane east", 3.91, 7.13, -.6, 23.4)
        sector("Lane west", .13, 1.55, .35, 19.9)
        sector("Behind the wattle", -3.2, -.34, 2., 18.)
        sector("East Row", -13.41, 5.13, 2.32, 6.2, True)
        sector("East Row gate", -12.19, -4.31, .24, 5.93, True)


def packed_points(obj, v, f):
    uv = array(obj.data.attributes["holding_surface"].data, "vector", 3)
    change = holding_charts.project(v, f.ravel(), uv[:, :2].astype(float))
    return len(change[0]) if change is not None else len(v)


def run(g, boxes, table, samples, reference):
    before = {name: list(rows) for name, rows in table.items()}
    names = set(bpy.context.scene.objects.keys())
    groups = set()
    discs = []
    bounds = [-np.inf, np.inf]
    cost = np.zeros(4, int)

    def audit(obj, stock, rows):
        v, f = _surface(obj)
        feet = np.concatenate(stock.feet)
        crowns = np.concatenate(stock.crowns)
        check(len(feet) > 0, "missing contact")
        check(np.isin(np.vstack((feet, crowns)).view("V12"), v.view("V12")).all(), "missing roots")
        check(np.isfinite(rows).all() and rows.shape[1] == 7, "bad grazing transform")
        size = np.hypot(*v[:, :2].T).max()
        for i in range(0, len(rows), 96):
            block = rows[i:i+96]
            bounds[0] = max(bounds[0], _world(g, block, feet).max())
            bounds[1] = min(bounds[1], _world(g, block, crowns).min())
        samples.transform(rows, feet)
        discs.append(np.column_stack((rows[:, :2], size*rows[:, 4])))
        groups.add(obj.name)
        cost[:] += (packed_points(obj, v, f), len(f), len(rows)*len(f), len(rows)*len(feet))

    check(grass.add(g, boxes, table, 0) == 0, "disabled grazing changed scene")
    full = {"full": [None]*grass.MAX_PATCHES}
    check(grass.add(g, boxes, full) == 0, "full patch table changed scene")
    placed = grass.add(g, boxes, table, audit=audit)
    check(placed == grass.COUNT and sum(map(len, table.values())) <= grass.MAX_PATCHES, "wrong count")
    check(all(table[name] == rows for name, rows in before.items()), "previous planting changed")
    check(set(table)-set(before) == groups and len(groups) == 14, "wrong grazing table")
    if reference:
        check(reference == {name: table[name] for name in groups}, "site placement mismatch")
        print("Matched exported placements")
    x, y, r = np.vstack(discs).T
    gap = grass.clearance(g, boxes, x, y)-r
    check(gap.min() > .008, "touching road or obstruction")
    for road, width, _ in _lines(g):
        a, b = road.xy.min(0)-4.
        c, d = road.xy.max(0)+4.
        near = (x >= a) & (y >= b) & (x <= c) & (y <= d)
        if near.any():
            radius = _distance(x[near], y[near], road.xy)-r[near]
            check(radius.min() > width, "overlaps a tread on the surveyed line")
    check(bounds[0] < -.0079 and bounds[1] > .0089, "native root support failed")
    print(f"Templates {cost[0]:,} vertices, {cost[1]:,} triangles, {cost[2]:,} placed triangles, "
          f"{cost[3]:,} blades, burial ≥ {-1000*bounds[0]:.2f} mm, visible ≥ {1000*bounds[1]:.2f} mm")
    print(f"Smallest margin to occupied ground {gap.min():.4f} m")
    direct = np.zeros(3, int)
    for name in set(bpy.context.scene.objects.keys())-names-groups:
        check(name.endswith("edge shoots"), "unregistered model")
        obj = bpy.context.scene.objects[name]
        v, f = _surface(obj)
        delta = (v[:, 2]-g.height(*v[:, :2].T)).reshape(-1, 18)
        check(delta.min(1).max() < -.019 and delta.max(1).min() > .013, "detached direct shoot")
        check(grass.clearance(g, boxes, *v[:, :2].T).min() > 0., "direct shoots in a reserved area")
        samples.roots(*v[::18, :2].T)
        direct[:] += (packed_points(obj, v, f), len(f), len(delta))
    print(f"Direct {direct[0]:,} vertices, {direct[1]:,} triangles, {direct[2]:,} blades")
    check(cost[1] <= 70000 and 0 < direct[0] <= 400000, "grazing budget")
    samples.measure(g, boxes)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, help="Read collision rectangles, plant table and earlier roots")
    args = parser.parse_args(sys.argv[1:])
    bench.reset()
    samples = Samples()
    boxes, table, reference = [], {}, {}
    if args.scene:
        data = json.loads(args.scene.read_bytes())
        boxes = data["site"]["barriers"]
        table = {k: v for k, v in data["site"]["patches"].items() if not k.startswith("Grazing | ")}
        reference = {k: v for k, v in data["site"]["patches"].items() if k.startswith("Grazing | ")}
        samples.original(args.scene, data)
        del data
    g = holding_fields.apply(holding_routes.apply(Ground()))
    g = holding_oven_ground.apply(g, "common")
    g = holding_manor_ground.apply(holding_green.apply(g, ("E1",)))
    holding_loam.finish(g)
    run(g, boxes, table, samples, reference)
    print("GRAZING PASS", len(boxes), "barriers")


if __name__ == "__main__":
    main()
