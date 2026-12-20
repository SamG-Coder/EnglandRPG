"""Verify the new turf in BlenderCLI, optionally against an exported village."""
from argparse import ArgumentParser
from hashlib import sha256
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
import holding_rick
import holding_routes
from holding_dale_check import prior_barriers
from holding_flora import PREFIX as FLORA
from holding_dale_growth import PREFIX as DALE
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
        self.packed = {}
        self.soil = None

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

    def original(self, path, data, match=False):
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
            if match and name.startswith("Grazing | "):
                lo = tri.min()
                self.packed[name] = signature(v[lo:tri.max()+1, :3], tri-lo)
            elif match and name == Ground.mesh_name:
                p = v[tri.min():tri.max()+1]
                a, b = holding_rick.CENTRE
                sample = np.flatnonzero((abs(p[:, 0]-a) < 6.) & (abs(p[:, 1]-b) < 6.))
                self.soil = (sample, p[sample, :3], p[sample, 15])
            elif name.startswith("Verge | folded"):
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
            check(new.mean() > .81, "gap in the new turf at "+label)
        sector("Upper green", -3.8, 17.2, 63., 74.1)
        sector("Around rick", .12, 16.4, 53.1, 67.0)
        sector("Track 4", 1.9, 17.8, 40., 53.)
        sector("Lane east", 3.91, 7.13, -.6, 23.4)
        sector("Lane west", .13, 1.55, .35, 19.9)
        sector("Behind the wattle", -3.2, -.34, 2., 18.)
        sector("East Row", -13.41, 5.13, 2.32, 6.2, True)
        sector("East Row gate", -12.19, -4.31, .24, 5.93, True)
        y, x = np.indices(blades.shape)*.1-np.array([33., 15.])[:, None, None]

        def density(a, b, low, high):
            return blades[(x > a) & (x <= b) & (y > low) & (y <= high)].mean()/.09

        shoulder = density(.23, 1.02, 1.4, 7.38)
        elder = density(-2.46, -1.30, 14.77, 15.53)
        taper = [density(a, a+1.9, 47.1, 66.3) for a in (-7., -9., -11., -13., -15.)]
        print(f"Blades/m² at the lower wattle {shoulder:.0f}, under elder {elder:.0f}, "
              f"western slope {np.round(taper).astype(int)}")
        check(900. < shoulder < 3800. and 900. < elder < 3800., "uneven frontage")
        check(taper[-1] > 20. and taper[-1] < .48*taper[0], "abrupt pasture edge")


def scuff(g, soil):
    """The optional bedding affects only the exported pigment and root mat."""
    changed = grass.material_view(g)
    check(not grass.scuff(changed), "wear without the stack")
    holding_rick.make(g)
    points = g.xyz.copy()
    cover = g._cover.copy()
    check(grass.scuff(changed), "missing wear at the stack")
    check(np.array_equal(cover, g._cover) and np.array_equal(points, g.xyz), "altered turf or height")
    change = np.flatnonzero(np.any(changed.surface != g.surface, axis=1))
    diff = np.flatnonzero(changed.sward != g.sward)
    check(len(change) > 30 and np.isin(diff, change).all(), "missing soil exposure")
    x, y = g.xyz[change, :2].T
    d = np.hypot(x-holding_rick.CENTRE[0], y-holding_rick.CENTRE[1])
    check(d.max() < 5.67 and 0. <= changed.sward.min(), "excessive scuff")
    check(np.min(changed.sward[change]-g.sward[change]) < -.5, "no bare soil")
    for key in ("4", "1B"):
        _, side, _ = g.green.roads[key].project(x, y)
        check(abs(side).min() > 1.95, "stack scuff has reached a route")
    a = np.linspace(0., 2.*np.pi, 91, endpoint=False)
    x, y = holding_rick.CENTRE
    wear = grass._handling(x+1.77*np.cos(a), y+1.77*np.sin(a))
    check(wear.min() < .045 and wear.max() > .69, "uniform ring around stack")
    if soil is not None:
        indices, xyz, signed = soil
        check(np.array_equal(g.xyz[indices], xyz), "ground position change near rick")
        check(np.array_equal(-1.-changed.sward[indices], signed), "missing exported dry soil")
        print("Matched exported terrain and soil weights near rick")
    print(f"Stack scuff {len(change):,} terrain vertices, maximum reach {d.max():.2f} m")


def signature(v, f):
    digest = sha256(v.astype("<f4").tobytes())
    digest.update(f.astype("<u4").tobytes())
    return digest.digest()


def packed_points(obj, v, f, expected):
    uv = array(obj.data.attributes["holding_surface"].data, "vector", 3)
    short = obj.name.startswith(("Grazing | ", "Pasture | ")) and obj.name[-2:].isdigit()
    if short:
        check(np.all(uv[:, 2] == grass.BLADE), "short grass uses non-blade material in "+obj.name)
    change = holding_charts.project(v, f.ravel(), uv[:, :2].astype(float))
    if change is not None:
        v, f = v[change[0]], change[1]
    if short:
        chart = uv[:, :2] if change is None else change[2]
        corners = chart[f.reshape(-1, 3)]
        a, b = corners[:, 1]-corners[:, 0], corners[:, 2]-corners[:, 0]
        check(np.min(abs(a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0])) > 1.e-10,
              "collapsed blade chart in "+obj.name)
    if expected:
        check(signature(v, f) == expected[obj.name], "native mesh mismatch in "+obj.name)
    return len(v)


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
        cost[:] += (packed_points(obj, v, f, samples.packed), len(f), len(rows)*len(f),
                    len(rows)*len(feet))

    check(grass.add(g, boxes, table, 0) == 0, "disabled grazing changed scene")
    full = {"full": [None]*grass.MAX_PATCHES}
    check(grass.add(g, boxes, full) == 0, "full patch table changed scene")
    placed = grass.add(g, prior_barriers(boxes), table, audit=audit, rick=True)
    check(placed == grass.COUNT and sum(map(len, table.values())) <= grass.MAX_PATCHES, "wrong count")
    check(all(table[name] == rows for name, rows in before.items()), "previous planting changed")
    check(set(table)-set(before) == groups and len(groups) == sum(h.variants for h in grass.HABITS),
          "wrong grazing table")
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
        direct[:] += (packed_points(obj, v, f, samples.packed), len(f), len(delta))
    if reference:
        check(len(samples.packed) == len(groups)+len(grass.ZONES) and samples.soil is not None,
              "incomplete export comparison")
        print(f"Matched {len(samples.packed)} exported indexed meshes")
    print(f"Direct {direct[0]:,} vertices, {direct[1]:,} triangles, {direct[2]:,} blades")
    check(cost[1] <= 70000 and cost[2] < 18000000 and 0 < direct[0] <= 400000, "grazing budget")
    samples.measure(g, boxes)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, help="Read collision rectangles, plant table and earlier roots")
    parser.add_argument("--match", action="store_true", help="Verify the current full default export")
    args = parser.parse_args(sys.argv[1:])
    if args.match and not args.scene:
        parser.error("--match requires --scene")
    bench.reset()
    samples = Samples()
    boxes, table, reference = [], {}, {}
    if args.scene:
        data = json.loads(args.scene.read_bytes())
        boxes = data["site"]["barriers"]
        table = {k: v for k, v in data["site"]["patches"].items() if not k.startswith(("Grazing | ", FLORA, DALE))}
        if args.match:
            reference = {k: v for k, v in data["site"]["patches"].items() if k.startswith("Grazing | ")}
            check(reference, "no exported grazing layer")
        samples.original(args.scene, data, args.match)
        del data
    g = holding_fields.apply(holding_routes.apply(Ground()))
    g = holding_oven_ground.apply(g, "common")
    g = holding_manor_ground.apply(holding_green.apply(g, ("E1",)))
    holding_loam.finish(g)
    scuff(g, samples.soil)
    run(g, boxes, table, samples, reference)
    print("GRAZING PASS", len(boxes), "barriers")


if __name__ == "__main__":
    main()
