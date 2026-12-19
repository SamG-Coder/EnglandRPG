"""CPU checks for the two green junctions, the long roads and E1."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np

import check_holding_fields as fields_check
import check_holding_ground as base
import check_holding_routes as route
import holding_fields
import holding_green as green
import holding_oven_ground as oven
from check_holding_ground import require
from holding_routes import _survey


def _stance(ground, x, y, z, site):
    # Mirror the support samples in the native walk. The exported grid
    # is millimetres above datum on a fixed diagonal through each cell.
    offset = np.array([(a, b) for a in (-.08, 0., .08) for b in (-.08, 0., .08)])
    xy = np.column_stack((x, y))[:, None]+offset
    samples = route._sample_grid(ground, *xy.reshape(-1, 2).T, site)
    error = abs(samples.reshape(len(x), 9).mean(1)-z)
    require(np.max(error) < .025 and np.quantile(error, .99) < .012, "support differs from mesh")
    if len(site.get("barriers", [])):
        nearest = route._clearance(x, y, np.asarray(site["barriers"], float))
        require(nearest > .271, f"collider within {nearest:.3f} m of route")
    return error.max()


def _access(before, ground):
    fields_check.protected(before, ground)
    for key, (a, b, level) in oven.SITES.items():
        active = getattr(ground, "oven_trial", None) == key
        for left, right, half in ((-10., -3., 2.5), (-3., 3., 3.5)):
            x, y = np.meshgrid(np.linspace(a+left, a+right, 197), np.linspace(b-half, b+half, 171))
            if active or left == -3.:
                fields_check._equal(before, ground, x, y)
            else:
                # Unoccupied grass at the hypothetical queue may acquire
                # new subdivision vertices, rounded to native precision.
                dz = abs(before.height(x, y)-ground.height(x, y)).max()
                require(dz < 1.e-6, "altered unbuilt queue at "+key)
        if active:
            x = np.linspace(before.lane_x(b), a, 451)
            fields_check._equal(before, ground, x, b)
            require(abs(ground.height(a, b)-level) < 1.e-6, "oven moved")
    # Include the actual wheel beds, not just the central strip of the lane.
    tread = ground.road
    d = np.linspace(-.97, .97, 31)
    x = tread.xy[:, 0, None]+tread.tangent[:, 1, None]*d
    y = tread.xy[:, 1, None]-tread.tangent[:, 0, None]*d
    fields_check._equal(before, ground, x, y)
    base.access(ground)


def _tracks(ground, site):
    network = ground.green
    for junction, arms in ((green.HEAD, {"1B": -1, "1C": 0, "3": 0, "4": -1}),
                           (green.FORK, {"1C": -1, "2B": 0, "link": 0})):
        for name, end in arms.items():
            xy = network.roads[name].xy[end]
            require(np.linalg.norm(xy-junction) < .001, "open junction on "+name)
    for name, end in (("link", -1), ("4", 0)):
        x, y = network.roads[name].xy[end]
        require(abs(x-ground.lane_x(y)) < .001, "detached from West Row")
    for key, road in network.roads.items():
        s = np.linspace(0., road.length, int(np.ceil(road.length/.05))+1)
        x, y, _ = road.at(s)
        require(np.all(network.reserve(x, y, False)), "missing road reserve "+key)
        station, d, _ = road.project(x, y)
        require(np.max(abs(station-s)) < .003 and np.max(abs(d)) < .003, "projection error "+key)
        z = ground.height(x, y)
        grade = np.max(abs(z[8:]-z[:-8]))/(s[8]-s[0])
        clear = ((s > 12.1) if key == "1B" else
                 (s < road.length-12.1) if key in ("2B", "3") else np.ones_like(s, bool))
        require(np.max(ground.cover(x[clear], y[clear])) < .05, "grass in the route "+key)
        require(grade < .245, "steep centreline "+key)
        delta = z-_survey(ground.dtm, x, y)
        require(abs(delta).max() < .42, "excessive central earthwork "+key)
        support = _stance(ground, x, y, z, site)
        print(f"{key} {s[-1]:.2f} m, mesh Z {z[0]:+.3f} to {z[-1]:+.3f}, "
              f"maximum grade {100.*grade:.2f}%, support error {1000*support:.2f} mm, "
              f"centre minus survey {delta.min():+.2f} to {delta.max():+.2f} m")
        # Check both wheel hollows outside the junctions. Track 3 is a
        # narrow access path and the fork link crosses the old frontage.
        if key in ("1B", "1C", "2B", "4"):
            use = (s > 12.1) & (s < road.length-7.)
            side = np.linspace(-1.18, 1.18, 121)
            tx, ty = np.gradient(x, s), np.gradient(y, s)
            xx = x[use, None]+side*ty[use, None]
            yy = y[use, None]-side*tx[use, None]
            surface = ground.height(xx[::5], yy[::5])
            chord = surface[:, :1]+(surface[:, -1:]-surface[:, :1])*(side+1.18)/2.36
            rut = chord-surface
            a, b = rut[:, :41].argmax(1), 80+rut[:, 80:].argmax(1)
            gauge = np.median(side[b]-side[a])
            depth = np.median(np.take_along_axis(rut, np.column_stack((a, b)), 1))
            print(f"    median gauge {gauge:.3f} m, depth {depth*1000:.1f} mm")
            require(1.43 < gauge < 1.58 and .023 < depth < .075, "wheel beds lost "+key)


def _plot(before, ground, site):
    for plot in ground.green.plots.values():
        u = np.linspace(-.5*plot.length, .5*plot.length, 187)
        v = np.linspace(-.5*plot.width, .5*plot.width, 87)[:, None]
        x, y = plot.xy(u, v)
        require(ground.green.reserve(*plot.centre[:2]), "missing development reserve")
        require(np.allclose(plot.uv(x, y)[0], u) and np.allclose(plot.uv(x, y)[1], v),
                "plot axes reversed")
        z = ground.height(x, y)
        if plot not in ground.green.active:
            require(np.ptp(z) > .10, "unexpected trial pad "+plot.key)
            continue
        require(abs(z-plot.centre[2]).max() < 1.e-6 and ground.cover(x, y).max() == 0.,
                "uneven or overgrown floor")
        change = z-before.height(x, y)
        print(f"{plot.key} floor Z {z.mean():.3f}, changes {change.min():+.3f} to {change.max():+.3f} m")
        for sign in (-1, 1):
            lips = plot.xy(np.linspace(plot.door-1., plot.door+1., 93),
                           sign*np.linspace(.5*plot.width, .5*plot.width+.70, 51)[:, None])
            require(abs(ground.height(*lips)-plot.centre[2]).max() < 1.e-6, "uneven threshold")
            require(not np.max(ground.cover(*lips)) and
                    not np.max(ground._lookup(*lips, ground.sward)), "grass at threshold")
        for gate, centre in ((False, plot.door), (True, plot.gate)):
            station, at = ground.green.approach(plot.key, gate)
            line = ground.green.roads[plot.road]
            require(np.allclose(line.at(station)[:2], plot.xy(centre, at)), "approach displaced")
            v = np.linspace(-6.5*plot.side, at, 301)
            x, y = plot.xy(centre+np.linspace(-.55, .55, 11), v[:, None])
            z = ground.height(x, y)
            grade = np.max(abs(z[8:]-z[:-8]))/abs(v[8]-v[0])
            cover = np.max(ground.cover(x, y))
            require(grade < .245 and cover < .02, "steep or obstructed yard approach")
            support = _stance(ground, x[:, 5], y[:, 5], z[:, 5], site)
            print(f"    U {centre:+.2f} meets {plot.road} at {station:.3f} m, V {at:+.3f}, "
                  f"grade {grade*100.:.2f}%, cover {cover:.3f}, support error {support*1000:.2f} mm")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--oven", choices=oven.SITES)
    parser.add_argument("--roads-only", action="store_true")
    args = parser.parse_args()
    extent = np.subtract(green.UPPER, green.LOWER)
    shape = 1+np.rint(extent/.125).astype(int)
    require(np.max(shape) <= 4096, "walk grid exceeds native limit")
    site = {"lower": green.LOWER, "shape": shape, "pitch": .125}
    if args.export:
        site = json.loads(args.export.with_suffix(".json").read_text(encoding="utf8"))["site"]
        if "height_mm" in site:
            site["height_mm"] = np.asarray(site["height_mm"], np.int32)
    base_ground = holding_fields.apply(route.apply(base.Ground()))
    before = oven.apply(base_ground, args.oven) if args.oven else base_ground
    sites = () if args.roads_only else ("E1",)
    arrays = [before.xyz, before.triangles, before.surface, before.sward,
              before._cover, before._cut, before._arable]
    previous = [a.copy() for a in arrays]
    ground = green.apply(before, sites=sites)
    require(all(np.array_equal(a, b) for a, b in zip(arrays, previous)), "changed source")
    del previous
    print(f"Added {len(ground.triangles)-len(before.triangles):,} triangles")
    base.topology(ground, len(before.triangles)+500_000)
    _access(before, ground)
    _tracks(ground, site)
    _plot(before, ground, site)
    if args.export:
        base.exported(ground, args.export)


if __name__ == "__main__":
    main()
