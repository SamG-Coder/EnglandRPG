"""BlenderCLI checks for September grass in the active village."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from time import monotonic

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_fields
import holding_green
import holding_loam
import holding_manor_ground
import holding_oven_ground
import holding_pasture as turf
import holding_routes
from holding_dale_check import prior_barriers
from holding_flora import PREFIX as FLORA
from holding_dale_growth import PREFIX as DALE
from holding_fields_check import _world
from holding_grazing_check import packed_points, signature
from holding_ground import Ground
from holding_local_growth import _lines
from holding_local_growth_check import _surface
from holding_routes import _distance, church_xy
from holding_yard_check import check


class Roots:
    """Count occupied 10 cm squares on the approach to each working area."""

    def __init__(self):
        self.previous = np.zeros((5300, 3200), bool)
        self.growth = np.zeros_like(self.previous, dtype="u2")
        self.packed = {}

    def record(self, x, y, previous):
        i, j = np.rint((x+105.)*10.).astype(int), np.rint((y+343.)*10.).astype(int)
        if previous:
            self.previous[j, i] = True
        else:
            np.add.at(self.growth, (j, i), 1)

    def instance(self, feet, rows, previous=False):
        u, v = feet[:, :2].T
        for j in range(0, len(rows), 128):
            x, y, _, yaw, scale, _, _ = rows[j:j+128].T[:, :, None]
            c, s = scale*np.cos(yaw), scale*np.sin(yaw)
            self.record(x+u*c-v*s, y+u*s+v*c, previous)

    def original(self, path, data, table, match):
        """Read the actual meshes in the pack. Remove repeated seam vertices."""
        file = path.with_suffix(".bin")
        n, count = data["vertices"], data["triangles"]
        check(file.stat().st_size == 64*n+12*count, "wrong reference size")
        v = np.memmap(file, "<f4", "r", 0, (n, 16))
        f = np.memmap(file, "<u4", "r", 64*n, (count, 3))
        offset = 0
        meshes = []
        for part in data["parts"]:
            name = part["name"]
            tri = f[offset:offset+part["triangles"]]
            offset += len(tri)
            if match and name.startswith(turf.PREFIX):
                lo = tri.min()
                self.packed[name] = signature(v[lo:tri.max()+1, :3], tri-lo)
            if not (turf._direct(name) or turf._stock(name, table)):
                continue
            p = v[tri.min():tri.max()+1, :3]
            if turf._direct(name):
                before = p[np.r_[True, (p[1:] != p[:-1]).any(1)]]
                check(len(before)*20 == len(tri)*18, "direct blade sections changed")
                p = before[::18]
                self.record(*p[:, :2].T, True)
            else:
                blades = p[p[:, 2] < -.026]
                self.instance(blades, np.array(table[name]), True)
            meshes.append((name, p))
        check(len(meshes) > 20 and self.previous.any(), "no earlier growth")
        return meshes

    def measure(self, g, boxes, limit):
        full = limit == turf.COUNT

        def sector(label, x, y):
            x, y = x.ravel(), y.ravel()
            ok = (g.cover(x, y) > .48) & (turf.clearance(g, boxes, x, y, rick=True) > .164)
            x, y = x[ok], y[ok]
            check(len(x) > 550, "insufficient eligible turf")
            i, j = np.rint((x+105.)*10.).astype(int), np.rint((y+343.)*10.).astype(int)
            new, old = np.zeros(len(x), int), np.zeros(len(x), bool)
            for a in (-1, 0, 1):
                for b in (-1, 0, 1):
                    old |= self.previous[j+a, i+b]
                    new += self.growth[j+a, i+b]
            fraction = (old | (new > 0)).mean()
            print(f"{label}, {len(x):,} eligible cells, before {old.mean():.1%}, "
                  f"added {(new > 0).mean():.1%}, together {fraction:.1%}, "
                  f"mean added blades/m² {new.mean()/.09:.0f}")
            if label == "Lower road":
                check(fraction > (.80 if full else .65), "sparse lane shoulders")
                for a, b in ((-250., -220.), (-220., -155.), (-155., -91.), (-91., -68.), (-68., -25.)):
                    active = (y >= a) & (y < b)
                    total = (old | (new > 0))[active]
                    print(f"  {a:.0f}..{b:.0f} m, {old[active].mean():.1%} to {total.mean():.1%}")
                    check(total.mean() > (.62 if full else .44), "gap on steep slope")
            else:
                check(fraction > (.947 if full else .91), "bare turf at "+label)

        def grid(a, b, c, d):
            return np.meshgrid(np.arange(a, b, .1), np.arange(c, d, .1))

        sector("Manor north", *g.manor.xy(*grid(12., 24., -8., 10.)))
        sector("Manor east", *g.manor.xy(*grid(3., 21., -16., -7.)))
        sector("Church gate", *grid(-76., -56., -258., -247.))
        sector("South churchyard", *church_xy(*grid(-18., 8., -31., -18.)))
        sector("Cart yard", *grid(-16., 2., -19.4, -6.3))
        sector("East Row croft", *grid(23., 38., -50., -39.))
        sector("Oven", *grid(.1, 16., -62., -48.))
        sector("Opposite bank", *grid(-10., -2., -65., -43.))
        s, d = grid(21., g.road.length-10., 1.26, 4.8)
        x, y, _ = g.road.at(s)
        u, v = (np.interp(s, g.road.station, axis) for axis in g.road.tangent.T)
        sector("Lower road", np.r_[x+v*d, x-v*d], np.r_[y-u*d, y+u*d])

        profile = []
        for near in np.arange(16., 43., 2.):
            x, y = g.manor.xy(*grid(near, near+2., -9., 6.))
            i, j = np.rint((x+105.)*10.).astype(int), np.rint((y+343.)*10.).astype(int)
            profile.append(round(self.growth[j, i].mean()*100.))
        print("Manor north added blades/m² in consecutive two-metre strips", profile)
        check(max(profile[2:6]) > 185 and max(profile[7:11]) > 41 and
              0 < sum(profile[8:]) < .32*sum(profile[2:7]), "lost taper at Manor")


def run(g, boxes, table, samples, meshes, reference, limit):
    before = {name: list(rows) for name, rows in table.items()}
    check(not turf.add(g, boxes, table, 0), "disabled growth changed the scene")
    full = {"full": [None]*turf.holding_eaves.MAX_PATCHES}
    check(not turf.add(g, boxes, full), "added growth to a full site")
    started = monotonic()
    placed = turf.add(g, prior_barriers(boxes), table, limit, rick=True, meshes=meshes)
    print(f"Built {placed:,} placements in {monotonic()-started:.2f} s", flush=True)
    check(placed == limit, "pasture count")
    check(all(table[name] == rows for name, rows in before.items()), "original plants changed")
    groups = {name: rows for name, rows in table.items() if name not in before}
    check(len(groups) == sum(h.variants for h in turf.HABITS), "missing mesh")
    check(sum(map(len, table.values())) <= turf.holding_eaves.MAX_PATCHES, "placement budget")
    if reference:
        check(reference == groups and groups.keys() == samples.packed.keys(),
              "new placements differ from exported scene")

    total = np.zeros(4, int)
    discs = []
    bounds = [-np.inf, np.inf]
    for name, rows in groups.items():
        obj = bpy.context.scene.objects[name]
        v, f = _surface(obj)
        rows = np.asarray(rows)
        check(np.isfinite(rows).all() and rows.shape[1] == 7, "malformed placement")
        max_grade = 1.435 if ("Combed" in name or "Stubble" in name) else .815
        check(np.max(np.hypot(*rows[:, 5:].T)) < max_grade, "steep placement")
        # Read each complete independent blade from its triangle strip.
        cuts = np.zeros(len(v), int)
        np.add.at(cuts, f.min(1), 1)
        np.add.at(cuts, f.max(1), -1)
        ends = np.flatnonzero(cuts.cumsum() == 0)+1
        check(len(v) % len(ends) == 0 and np.all(np.diff(ends) == len(v)//len(ends)),
              "strand connectivity or row length changed")
        blades = v.reshape(len(ends), -1, 3)
        feet = blades[np.arange(len(blades)), blades[:, :, 2].argmin(1)]
        crowns = blades[np.arange(len(blades)), blades[:, :, 2].argmax(1)]
        check(np.all(feet[:, 2] < -.04) and np.all(crowns[:, 2] > .013), "empty blade")
        for start in range(0, len(rows), 128):
            part = rows[start:start+128]
            gap = _world(g, part, np.vstack((feet, crowns)))
            bounds[0] = max(bounds[0], gap[:, :len(feet)].max())
            bounds[1] = min(bounds[1], gap[:, len(feet):].min())
        samples.instance(feet, rows)
        size = np.hypot(*v[:, :2].T).max()
        discs.append(np.column_stack((rows[:, :2], size*rows[:, 4])))
        total += (packed_points(obj, v, f, samples.packed), len(f), len(f)*len(rows),
                  len(feet)*len(rows))
    x, y, r = np.vstack(discs).T
    gap = turf.clearance(g, boxes, x, y, rick=True)-r
    check(gap.min() > .011, "mesh touches a reserved area or barrier")
    bend = turf.cart.forward(np.linspace(-.50, turf.cart.LENGTH+.90, 384))
    near = (x > -14.) & (x < 2.) & (y > -18.) & (y < -6.)
    check((_distance(x[near], y[near], np.column_stack(bend[:2]))-r[near]).min() > 1.11,
          "blade reaches the cart turn")
    for road, width, _ in _lines(g):
        a, b = road.xy.min(0)-4.
        c, d = road.xy.max(0)+4.
        near = (x >= a) & (x <= c) & (y >= b) & (y <= d)
        if near.any():
            d = _distance(x[near], y[near], road.xy)-r[near]
            check(d.min() > width, "mesh approaches an actual route segment")
    check(bounds[0] < -.0079 and bounds[1] > .0089, "ground contact or exposed crown")
    print(f"{len(groups)} templates, {total[0]:,} packed vertices, {total[1]:,} source "
          f"triangles, {total[2]:,} placed triangles, {total[3]:,} blades")
    print(f"Native burial ≥ {-1000*bounds[0]:.2f} mm, exposed crown ≥ {1000*bounds[1]:.2f} mm,"
          f" disc margin ≥ {gap.min()*1000:.2f} mm")
    check(total[0] <= 100000 and total[1] <= 90000 and total[2] <= 83000000, "mesh budget")
    samples.measure(g, boxes, limit)
    if reference:
        print("Matched exported placements and native indexed meshes")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True, help="Full village, common oven")
    parser.add_argument("--match", action="store_true", help="Compare to an export with pasture")
    parser.add_argument("--limit", type=int, choices=(11000, 22000), default=turf.COUNT)
    args = parser.parse_args(sys.argv[1:])
    bench.reset()
    data = json.loads(args.scene.read_bytes())
    boxes = data["site"]["barriers"]
    patches = data["site"]["patches"]
    table = {k: v for k, v in patches.items() if not k.startswith((turf.PREFIX, FLORA, DALE))}
    reference = {}
    if args.match:
        reference = {k: v for k, v in patches.items() if k.startswith(turf.PREFIX)}
        check(reference, "scene has no pasture")
    samples = Roots()
    meshes = samples.original(args.scene, data, table, args.match)
    del data
    g = holding_fields.apply(holding_routes.apply(Ground()))
    g = holding_oven_ground.apply(g, "common")
    g = holding_manor_ground.apply(holding_green.apply(g, ("E1",)))
    holding_loam.finish(g)
    run(g, boxes, table, samples, meshes, reference, args.limit)
    print("PASTURE PASS", len(boxes), "barriers")


if __name__ == "__main__":
    main()
