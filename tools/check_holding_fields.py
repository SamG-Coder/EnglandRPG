"""Check the optional September field surface and both oven trials on CPU."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np

import check_holding_ground as base
import check_holding_routes as route
import holding_fields as fields
import holding_oven_ground as oven
from check_holding_ground import require


def _equal(before, after, x, y):
    require(np.array_equal(before.height(x, y), after.height(x, y)), "moved protected terrain")
    require(np.array_equal(before.cover(x, y), after.cover(x, y)), "changed protected sward")
    require(np.max(after.arable(x, y)) == 0., "working strips in an active human area")


def _treads(before, after):
    for name in ("road", "south", "north", "bank"):
        w = getattr(before, name)
        d = np.array([-.49, 0., .49])
        x = w.xy[:, 0, None]+w.tangent[:, 1, None]*d
        y = w.xy[:, 1, None]-w.tangent[:, 0, None]*d
        _equal(before, after, x, y)


def protected(before, after):
    _treads(before, after)
    x, y = np.meshgrid(np.arange(-45., 15., .17), np.arange(-21., 40., .17))
    _equal(before, after, x, y)
    x, y = np.meshgrid(np.arange(-70., -22., .12), np.arange(-269., -202., .12))
    inside = np.zeros_like(x, bool)
    for (a, b), (c, d) in zip(route.YARD, route.YARD[1:]):
        if b != d:
            inside ^= ((y < b) != (y < d)) & (x < a+(y-b)*(c-a)/(d-b))
        xy = np.linspace([a, b], [c, d], 257)
        _equal(before, after, *xy.T)
    _equal(before, after, x[inside], y[inside])
    print(f"Unchanged road, paths, holding and {inside.sum():,} churchyard samples")


def fields_and_banks(before, after):
    require(after.arable(-231., 60.) > .95 and after.cut(-231., 60.) > .95,
            "lost West Row arable")
    require(after.arable(215., -441.) > .7 and after.cut(215., -441.) < .04,
            "lost southeast fallow")
    x = np.arange(-285., -200., .125)
    y = np.full_like(x, -80.)
    relief = after.height(x, y)-before.height(x, y)
    pit = np.flatnonzero((relief[1:-1] < relief[:-2]) & (relief[1:-1] <= relief[2:]) &
                         (relief[1:-1] < -.025))+1
    crown = np.flatnonzero((relief[1:-1] > relief[:-2]) & (relief[1:-1] >= relief[2:]) &
                           (relief[1:-1] > .02))+1
    spacing = np.median(np.diff(x[pit]))
    rise = np.median(relief[crown])-np.median(relief[pit])
    require(7 <= len(pit) <= 11 and 8. < spacing < 12. and .105 < rise < .23,
            "unexpected ridge relief")
    x, y = np.meshgrid(np.arange(-55., -44., .125), np.arange(-296., -290., .125))

    def profile(g):
        return np.quantile(np.hypot(*np.gradient(g.height(x, y), .125)), .99)

    old, new = profile(before), profile(after)
    require(new < .45 and new < .55*old, "visible sawteeth at pond head")
    print(f"West section median spacing {spacing:.2f} m, crown to trough {rise*100:.1f} cm")
    print(f"Pond head 99th percentile gradient {old:.3f} to {new:.3f}")


def oven_trial(ground, trial):
    g = oven.apply(ground, trial)
    _treads(ground, g)
    x0, y0, z0 = oven.SITES[trial]
    for left, right, half, pad in ((-3., 3., 3.5, True), (-10., -3., 2.5, False)):
        x, y = np.meshgrid(np.linspace(x0+left, x0+right, 147), np.linspace(y0-half, y0+half, 137))
        if pad:
            require(abs(g.height(x, y)-z0).max() < 1.e-6, "oven pad is uneven")
        require(g.cover(x, y).max() == 0., "living cover in oven or queue")
        # The later apron pass blends a turf *material* at the margins.
        # The pad and worn centre still need bare soil across the full run.
        turf = g._lookup(x, y, g.sward)
        if pad:
            require(turf.max() == 0., "turf on the oven floor")
        else:
            require(turf[abs(y-y0) <= .5].max() == 0., "turf on the loading path")
            require(0. < turf.max() <= .790001, "missing or excessive apron fringe")
    x = np.arange(float(g.lane_x(y0)), x0-2.99, .025)
    z = g.height(x, y0)
    grade = abs(z[16:]-z[:-16]).max()/.4
    require(grade < .245 and np.max(g.cover(x, y0)) < .03, "oven approach obstructed")
    x, y = np.meshgrid(np.arange(x0-12., x0+8., .125), np.arange(y0-9., y0+9., .125))
    dz = g.height(x, y)-ground.height(x, y)
    cut, fill = (np.maximum(0., k*dz).sum()*.125**2 for k in (-1., 1.))
    require(abs(dz).max() < 1., "oven cut or fill too deep")
    print(f"Oven {trial}, working area cut {cut:.2f} and fill {fill:.2f} m³, "
          f"maximum 40 cm grade {100*grade:.2f}%")
    return g


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--oven", choices=oven.SITES)
    args = parser.parse_args()
    site = {}
    if args.export:
        data = json.loads(args.export.with_suffix(".json").read_text(encoding="utf8"))
        site = data.get("site", {})
    routed = route.apply(route.Ground())
    arrays = (routed.xyz, routed.triangles, routed.surface, routed.sward, routed._cover)
    source = [a.copy() for a in arrays]
    g = fields.apply(routed)
    require(all(np.array_equal(a, b) for a, b in zip(source, arrays)), "mutated route")
    base.topology(g, len(routed.triangles)+1_500_000)
    base.datum(g)
    base.access(g)
    protected(routed, g)
    fields_and_banks(routed, g)
    route.paths(g, site)
    route.church(g)
    route.pond(g)
    for trial in oven.SITES:
        option = oven_trial(g, trial)
        if args.export and args.oven == trial:
            base.exported(option, args.export)
        del option
    if args.export and not args.oven:
        base.exported(g, args.export)


if __name__ == "__main__":
    main()
