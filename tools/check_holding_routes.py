"""CPU checks for the route study. Optionally inspect a prepared native export."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np

from check_holding_ground import Ground, access, datum, exported, require, topology
from holding_routes import (CHURCH, NORTH, POND_BANK, SOUTH, WATER, YARD,
                            _runs, _survey, apply, church_uv, church_xy, water_mesh)


def _sample_grid(g, x, y, site):
    # Same millimetre conversion, grid diagonal and 12.5 cm pitch as the
    # native walk. Project only cells touched by the nine support samples.
    origin = np.asarray(site.get("lower", (-118., -323.)))
    pitch = site.get("pitch", .125)
    require(pitch == .125, "recheck the walking resolution")
    fx, fy = (x-origin[0])/pitch, (y-origin[1])/pitch
    i, j = np.floor(fx).astype(int), np.floor(fy).astype(int)
    u, v = fx-i, fy-j
    cx, cy = i[:, None]+[0, 1, 1, 0], j[:, None]+[0, 0, 1, 1]
    nodes, back = np.unique((cy*65536+cx).ravel(), return_inverse=True)
    iy, ix = np.divmod(nodes, 65536)
    mm = np.rint(g.height(origin[0]+ix*pitch, origin[1]+iy*pitch)*1000.)
    if "height_mm" in site:
        cols, rows = site["shape"]
        require(ix.max() < cols and iy.max() < rows and i.min() >= 0 and j.min() >= 0,
                "route outside native walking bounds")
        grid = np.asarray(site["height_mm"], np.int32).reshape(rows, cols)
        require(np.array_equal(grid[iy, ix], mm), "stale native site elevations")
    a, b, c, d = mm[back].reshape(len(x), 4).T
    return .001*(a*(1.-np.maximum(u, v))+b*np.maximum(u-v, 0.)+
                 c*np.minimum(u, v)+d*np.maximum(v-u, 0.))


def _clearance(x, y, boxes):
    # The centreline is sampled every five centimetres. Leave at least that
    # margin beyond the native radius and half-millimetre skin.
    best = np.inf
    for start in range(0, len(x), 192):
        xx, yy = x[start:start+192, None], y[start:start+192, None]
        dx = np.maximum(0., np.maximum(boxes[:, 0]-xx, xx-boxes[:, 2]))
        dy = np.maximum(0., np.maximum(boxes[:, 1]-yy, yy-boxes[:, 3]))
        best = min(best, np.min(dx*dx+dy*dy))
    return np.sqrt(best)


def paths(g, site):
    boxes = np.asarray(site.get("barriers", []), float)
    if not len(boxes):
        boxes = np.asarray([np.r_[np.minimum(a, b)-.13, np.maximum(a, b)+.13]
                            for _, a, b, _, _ in _runs()])
    require(np.isfinite(boxes).all() and np.all(boxes[:, :2] < boxes[:, 2:]),
            "invalid collision rectangles")
    for name, walk in (("Road", g.road), ("South", g.south),
                       ("North", g.north), ("Bank", g.bank)):
        n = int(np.ceil(walk.length/.05))
        s = np.linspace(0., walk.length, n+1)
        x, y, _ = walk.at(s)
        z = g.height(x, y)
        require(np.max(g.cover(x, y)) < .001, name+" obstructed by vegetation")
        roots = g._lookup(x, y, g.sward)
        if walk is not g.road:
            require(np.max(roots) < .001, name+" shows grass roots")
        clearance = _clearance(x, y, boxes)
        require(clearance > .271, name+" too close to a collider")
        grade = np.max(abs(z[8:]-z[:-8]))/(s[8]-s[0])
        require(grade < .245, name+" has a steep lip")
        offsets = np.array([(i, j) for i in (-.08, 0., .08) for j in (-.08, 0., .08)])
        xx, yy = x[:, None]+offsets[:, 0], y[:, None]+offsets[:, 1]
        grid = _sample_grid(g, xx.ravel(), yy.ravel(), site).reshape(len(x), 9)
        diff = abs(grid.mean(1)-z)
        require(np.max(diff) < .025 and np.quantile(diff, .99) < .012,
                name+" support height differs from mesh")
        print(f"{name} {walk.length:.2f} m, Z {z[0]:+.3f} to {z[-1]:+.3f}, "
              f"maximum 40 cm grade {100*grade:.2f}%, "
              f"clearance {clearance:.3f} m, support error {1000*diff.max():.2f} mm")
        if walk is g.road:
            # The centre bends across the grid. Cut sections normal to its
            # direction and recover the depths from the rendered mesh.
            d = np.linspace(-1.18, 1.18, 121)
            tx, ty = np.gradient(x, s), np.gradient(y, s)
            xx = x[::4, None]+d*ty[::4, None]
            yy = y[::4, None]-d*tx[::4, None]
            cross = g.height(xx, yy)
            chord = cross[:, 0, None]+(cross[:, -1]-cross[:, 0])[:, None]*(d+1.18)/2.36
            grooves = chord-cross
            a, b = grooves[:, :41].argmax(1), 80+grooves[:, 80:].argmax(1)
            gauge = np.median(d[b]-d[a])
            beds = np.column_stack((a, b))
            depth = np.take_along_axis(grooves, beds, 1)
            require(1.46 < gauge < 1.55 and .023 < np.median(depth) < .052,
                    "wheel bed spacing or relief lost")
            # Keep the footpaths and the holding bare, with intermittent
            # root mat on the crown only. Cover above still checks that no
            # standing vegetation obstructs a walker, even on those roots.
            require(roots[s < 24.].max() < .001, "roots across West Row")
            turf = np.take_along_axis(g._lookup(xx, yy, g.sward), beds, 1)
            require(np.quantile(turf, .99) < .01, "turf in the wheel beds")
            recovery = np.mean(roots > .2)
            require(.08 < recovery < .50, "missing or continuous central grass strip")
            deep = depth > .020
            paired = np.mean(deep.all(1))
            separate = np.mean(deep[:, 0] != deep[:, 1])
            require(.25 < paired < .86 and separate > .16, "wheel hollows no longer fill independently")
            print(f"Both beds over 20 mm {paired:.1%}, one bed {separate:.1%}, "
                  f"short turf on crown {recovery:.1%}")
            delta = z-_survey(g.dtm, x, y)
            print(f"Median wheel separation {gauge:.3f} m, depth {np.median(depth)*1000:.1f} mm, "
                  f"road centre minus survey {delta.min():+.3f} to {delta.max():+.3f} m")
    for walk in (g.south, g.bank):
        s, d, _ = g.road.project(*walk.xy[0])
        require(abs(d) < .002, "disconnected walk")
        print(f"Turn at {s:.2f} m, total to destination {s+walk.length:.2f} m")


def church(g):
    require(np.allclose(np.add(CHURCH, (g.easting, g.northing, g.datum)),
                        [485829.5, 464210.3, 140.]), "church datum changed")
    u, v = np.meshgrid(np.arange(-15., 15.001, .075), np.arange(-9., 9.001, .075))
    x, y = church_xy(u, v)
    require(np.allclose(church_uv(x, y), (u, v)), "reversed church axes")
    require(np.max(abs(g.height(x, y)-CHURCH[2])) < 1.e-6, "unlevel church")
    east = g.height(*church_xy(np.linspace(15., 18., 80), 0.))
    require(np.max(abs(np.diff(east))) < .003 and -.12 < east[-1]-CHURCH[2] < -.04,
            "east comparison pad")
    for left, right, bottom, top in ((-13.10, 3.75, -7.70, 4.50),
                                    (-8.50, -4.2, -8.46, -7.70),
                                    (-7.10, 3.75, 4.50, 8.26),
                                    (2.711, 3.815, 8.05, 9.215),
                                    (-14.36, -10.6, -1.77, 1.77),
                                    (3.75, 10.2, -4.12, 4.12)):
        u, v = np.meshgrid(np.linspace(left, right, 74), np.linspace(bottom, top, 63))
        x, y = church_xy(u, v)
        require(g.cover(x, y).max() < 1.e-6, f"vegetation inside footprint at U {left}")
        require(abs(g.height(x, y)-CHURCH[2]).max() < 1.e-6, "uneven outer support")
    arc = np.linspace(-np.pi/2., np.pi/2., 401)
    require(g.cover(*church_xy(10.2+4.12*np.cos(arc), 4.12*np.sin(arc))).max() < 1.e-6,
            "vegetation on apse wall")
    for walk, door, gate in ((g.south, SOUTH, 0), (g.north, NORTH, 4)):
        require(np.allclose(walk.xy[-1], church_xy(*door)), "door moved")
        require(g.cover(*YARD[gate]) == 0., "grass in gateway")
    print("Gates at Z", np.round(g.height(*YARD[[0, 4]].T), 3), "door levels", CHURCH[2])


def pond(g):
    p, tri = water_mesh()
    require(np.all(p[:, 2] == WATER), "uneven water")
    a, b, c = p[tri].transpose(1, 0, 2)
    area = .5*np.cross(b-a, c-a)[:, 2]
    require(area.min() > 0. and len(tri) == len(p)-2, "water winding")
    # Include the long end caps and every point on both paired banks.
    t = np.linspace(0., 1., 36)
    edge = p[:, None, :]+(np.roll(p, -1, 0)-p)[:, None, :]*t[:, None]
    dry = g.height(edge[:, :, 0], edge[:, :, 1])-WATER
    require(dry.min() > .04, "visible edge of water plane")
    m = len(p)//2
    x, y = (.5*(p[5:m-5, :2]+p[::-1][5:m-5, :2])).T
    depth = WATER-g.height(x, y)
    require(depth.min() > 0. and .67 < depth.max() < 1.20, "discontinuous or unformed bed")
    require(g.cover(x, y).max() < .05, "grass underwater")
    require(g.height(*POND_BANK)-WATER > .45, "footpath ends in water")
    print(f"Pond plane {area.sum():.1f} m² including buried edges, "
          f"minimum edge cover {dry.min():.3f} m, sampled depth {depth.max():.3f} m")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    site = {}
    if args.export:
        site = json.loads(args.export.with_suffix(".json").read_text(encoding="utf8")).get("site", {})
    base = Ground()
    original = [a.copy() for a in (base.xyz, base._cover, base.surface, base.sward, base.triangles)]
    g = apply(base)
    for before, after in zip(original, (base.xyz, base._cover, base.surface, base.sward, base.triangles)):
        require(np.array_equal(before, after), "route mutates original scenario")
    topology(g, len(base.triangles)+300_000)
    datum(g)
    access(g)
    paths(g, site)
    church(g)
    pond(g)
    if args.export:
        exported(g, args.export)


if __name__ == "__main__":
    main()
