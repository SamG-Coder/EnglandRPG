"""Measure the West Row eaves in BlenderCLI with or without native waysides."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_eaves as eaves
import holding_ground_detail
import holding_loam
import holding_local_growth as growth
from holding_fields_check import _world
from holding_ground import BARN, HOUSES, Ground, _box
from holding_litter_check import _walks
from holding_local_growth_check import _Flat, _surface
from holding_yard_check import check, routes, seated


def _mask():
    check(eaves.drift(30., -80.) == 0., "soil outside the West Row")
    for edge in eaves.EDGES:
        u = np.arange(*edge.extent, .02)
        d = np.arange(.01, .95, .02)[:, None]
        x, y = edge.world(u, d)
        stain = eaves.drift(x, y)
        check(np.isfinite(stain).all() and stain.min() == 0. and stain.max() <= 1.,
              "unbounded soil on "+edge.name)
        check(.04 < (stain > .20).mean() < .45, "uniform staining on "+edge.name)
        check((stain[-3:] == 0.).all(), "drift outside the splash")
        if edge.door:
            a, b = edge.door
            check((stain[:, (u >= a) & (u <= b)] == 0.).all(), "drift in the doorway")
        j, i = np.unravel_index(stain.argmax(), stain.shape)
        scalar = eaves.drift(*edge.world(u[i], d[j, 0]))
        check(abs(stain[j, i]-scalar) < 1.e-9, "scalar soil disagrees with the mesh")


def _soil(g):
    before = g.xyz.copy()
    surface, turf = g.surface.copy(), g.sward.copy()
    holding_ground_detail.splash(g, eaves.drift)
    check(np.array_equal(g.xyz, before), "changed the grade")
    touched = ((surface != g.surface).any(1) | (turf != g.sward))
    check(np.isfinite(g.surface[touched]).all(), "invalid earth")
    check((g.sward[touched] >= turf[touched]).all() and g.sward[touched].max() <= 1.,
          "invalid grass response")
    weights = eaves.drift(*before[touched, :2].T)
    check(len(weights) > 1000 and weights.min() > 0., "soil outside the planting mask")
    print(len(weights), "soil samples changed")


def _protected(discs, boxes):
    x, y, r = discs.T
    routes(np.column_stack((x-r, y-r, x+r, y+r)))
    masonry = min((_box(x, y, b)-r).min() for b in (*HOUSES, BARN))
    workplace = min((_box(x, y, b)-r).min() for b in eaves.WORK)
    check(masonry > .1429 and workplace > .0139, "masonry or work surface overlap")
    for l, b, h, t in boxes:
        gap = _box(x, y, (l, h, b, t))-r
        check(gap.min() > .0139, "reaches a collision rectangle")
    for edge in eaves.EDGES:
        if not edge.door:
            continue
        u, d = edge.local(x, y)
        clear = _box(u, d, (*edge.door, -.19, 1.83))-r
        check(clear.min() > .0139, "shoots in "+edge.name+" approach")
    gap = np.inf
    for a, b in _walks():
        dx, dy = b-a
        t = np.clip(((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy), 0., 1.)
        gap = min(gap, (np.hypot(x-a[0]-dx*t, y-a[1]-dy*t)-r).min())
    check(gap > .35, "insufficient clearance to a walking route")
    check(len(np.unique(discs[:, :2], axis=0)) == len(discs), "stacked centres")
    print(f"Nearest wall {masonry:.3f} m, nearest walk {gap:.3f} m")


def _test(g, boxes, table):
    scene = bpy.context.scene
    names = set(scene.objects.keys())
    before = {name: list(rows) for name, rows in table.items()}
    patches = set()
    bounds = [-np.inf, np.inf]
    counts = np.zeros(4, int)
    discs = []
    walls = set()

    def audit(label, stock, rows):
        obj = scene.objects[stock.name]
        v, f = _surface(obj)
        check(seated(_Flat(), [(v, f)]) > 0, "detached parts")
        witnesses = np.vstack((stock.feet, stock.crowns))
        check(np.isin(witnesses.view("V12"), v.view("V12")).all(), "support outside mesh")
        check(np.isfinite(rows).all() and rows.shape[1] == 7, "non-finite placements")
        check(np.hypot(*v[:, :2].T).max() <= stock.radius+1.e-6, "short radius")
        base = _world(g, rows, stock.feet).max()
        crown = _world(g, rows, stock.crowns).min()
        lower, upper = (.0029, .0034) if label == "Chalk" else (.0069, .0109)
        check(base < -lower and crown > upper, "loss of contact on "+stock.name)
        bounds[:] = max(bounds[0], base), min(bounds[1], crown)
        x, y = rows[:, :2].T
        if label == "Sill straw":
            check(((x > -15.5) & (x < -8.) & (((y > 6.50) & (y < 7.4)) |
                  ((y > 1.1) & (y < 2.)))).all(), "shed straw outside the barn edges")
        if label in ("Ribwort", "Wall", "Bent tips"):
            check(eaves.drift(x, y).min() > .24, "tall clump on a bare spot")
        for edge in eaves.EDGES:
            u, d = edge.local(x, y)
            lo, hi = edge.extent
            if ((u >= lo) & (u <= hi) & (d > .14) & (d < .89)).any():
                walls.add(edge.name)
        discs.append(np.column_stack((x, y, stock.radius*rows[:, 4])))
        counts[:] += ((stock.name not in names)*len(f), len(rows)*len(f),
                      len(rows)*len(stock.feet), (stock.name in names)*len(rows))
        check(stock.name not in patches and table[stock.name][-len(rows):] == rows.tolist(),
              "misrouted placement rows")
        patches.add(stock.name)

    added = eaves.add(g, boxes, table, audit)
    check(set(scene.objects.keys())-names == patches-before.keys(), "unregistered eaves object")
    check(all(rows == table[name][:len(rows)] for name, rows in before.items()),
          "changed earlier fields or waysides")
    check(added == sum(map(len, table.values()))-sum(map(len, before.values())),
          "unexpected placement count")
    check(350 <= added < 700 and len(walls) == len(eaves.EDGES), "missing eaves growth")
    _protected(np.vstack(discs), boxes)
    print(f"Additional templates {counts[0]:,} triangles, expanded {counts[1]:,}, "
          f"{counts[2]:,} contact tests, {counts[3]} placements on existing stock")
    print(f"Shallowest contact {-bounds[0]*1000:.2f} mm, minimum growth "
          f"{bounds[1]*1000:.2f} mm")
    check(0 < counts[0] < 65000 and counts[1] <= 800000, "triangle budget")
    if sum(map(len, before.values())) == growth.DEFAULT_COUNT:
        check(counts[0] <= 8000 and counts[3] >= 115, "insufficient reuse")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--waysides", type=int, default=0, help="Build a routed library first")
    parser.add_argument("--scene", type=Path, help="Read the current village collision boxes")
    args = parser.parse_args(sys.argv[1:])
    bench.reset()
    _mask()
    g = Ground()
    if args.waysides:
        import holding_fields
        import holding_green
        import holding_manor_ground
        import holding_oven_ground
        import holding_routes
        g = holding_fields.apply(holding_routes.apply(g))
        g = holding_oven_ground.apply(g, "common")
        g = holding_manor_ground.apply(holding_green.apply(g, ("E1",)))
    holding_loam.finish(g)
    _soil(g)
    boxes = json.loads(args.scene.read_bytes())["site"]["barriers"] if args.scene else []
    table = growth.library(g, boxes, args.waysides) if args.waysides else {}
    _test(g, boxes, table)
    # The budget guard runs before reading the stock or emitting new geometry.
    full = {"full": [None]*eaves.MAX_PATCHES}
    check(eaves.add(g, boxes, full) == 0 and len(full) == 1, "instance limit exceeded")
    print("EAVES PASS", len(boxes), "collision rectangles")


if __name__ == "__main__":
    main()
