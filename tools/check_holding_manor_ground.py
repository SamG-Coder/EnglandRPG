"""North Manor floor, doors, approaches and West Row regression checks."""
from argparse import ArgumentParser
import json
from pathlib import Path

import numpy as np

import check_holding_fields as fields_check
from check_holding_green import _access, _stance, _tracks
from check_holding_ground import Ground, exported, require, topology
from holding_fields import apply as fields
from holding_green import apply as green
from holding_manor_ground import LOWER, UPPER, apply
from holding_oven_ground import SITES, apply as oven
from holding_routes import apply as routes


def _protected(before, g):
    _access(before, g)
    for road in before.green.roads.values():
        d = np.linspace(-.955, .955, 11)
        x = road.xy[:, 0, None]+d*road.tangent[:, 1, None]
        y = road.xy[:, 1, None]-d*road.tangent[:, 0, None]
        require(np.array_equal(g.height(x, y), before.height(x, y)) and
                np.array_equal(g.cover(x, y), before.cover(x, y)), "moved "+road.key)
    for plot in g.green.active:
        u, v = np.meshgrid(np.linspace(-9., 9., 120), np.linspace(-14., 8., 158))
        fields_check._equal(before, g, *plot.xy(u, v))


def _floor(before, g):
    barn = g.manor
    u, v = np.meshgrid(np.linspace(-14.36, 14.36, 365), np.linspace(-4.11, 4.11, 171))
    x, y = barn.xy(u, v)
    require(np.allclose(barn.uv(x, y), (u, v)), "axes reversed")
    require(np.all(barn.reserve(x, y)), "tree reserve misses barn")
    z = g.height(x, y)
    require(np.max(abs(z-barn.centre[2])) < 1.e-6, "uneven floor")
    require(g.cover(x, y).max() == g._lookup(x, y, g.sward).max() == 0., "turf inside")
    delta = z-before.height(x, y)
    require(np.max(abs(delta)) < .53, "excessive earthworks")
    print(f"Barn floor Z {z.mean():+.3f}, change {delta.min():+.3f} to {delta.max():+.3f} m")
    for label, at in (("South pair", barn.doors[0]), ("North pair", barn.doors[1]),
                      ("North end", None)):
        for side in ((-1, 1) if at is not None else (1,)):
            step = np.arange(0., 5.01, .025)[:, None]
            if at is not None:
                u = at+np.linspace(-1.5, 1.5, 147)
                x, y = barn.xy(u, side*(4.11+step))
            else:
                x, y = barn.xy(14.36+step, np.linspace(-.72, .72, 85))
            z = g.height(x, y)
            require(abs(z[:37]-barn.centre[2]).max() < 1.e-6, "uneven sill")
            require(g.cover(x[:37], y[:37]).max() == 0., "grass crosses door")
            grade = np.max(abs(z[16:]-z[:-16]))/.4
            require(grade < .22, "steep approach")
            print(f"{label} V sign {side:+}, maximum 40 cm grade {100*grade:.2f}%")


def _walk(g, site):
    line = g.manor_ways["track"]
    _, d, _ = g.green.roads["1B"].project(*line.xy[0])
    require(abs(d) < .003, "track detached from 1B")
    _, d, _ = line.project(*g.manor_ways["entry"].xy[0])
    require(abs(d) < .003, "gate detached from track")
    for key, at in zip(("south", "north"), g.manor.doors):
        w = g.manor_ways[key]
        require(np.allclose(w.xy[0], g.manor_ways["entry"].xy[-1]) and
                np.allclose(w.xy[-1], g.manor.xy(at, 4.11)), "disconnected west entrance")
    for key, w in g.manor_ways.items():
        s = np.linspace(0., w.length, 1+int(np.ceil(w.length/.05)))
        x, y, _ = w.at(s)
        require(g.manor.reserve(x, y).all(), "unreserved route")
        zz = g.height(x, y)
        cover = g.cover(x, y)
        active = (s < w.length-8.) if key == "track" else np.ones_like(s, bool)
        require(cover[active].max() < .04, "grass over track "+key)
        grade = np.max(abs(zz[8:]-zz[:-8]))/(s[8]-s[0])
        require(grade < .22, "steep route "+key)
        error = _stance(g, x, y, zz, site)
        print(f"{key} {w.length:.2f} m, Z {zz[0]:+.3f} to {zz[-1]:+.3f}, "
              f"maximum grade {100*grade:.2f}%, support error {error*1000:.2f} mm")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--blocked", action="store_true", help="Reduced east approach wear")
    parser.add_argument("--without-e1", action="store_true")
    parser.add_argument("--oven", choices=SITES)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    g = fields(routes(Ground()))
    if args.oven:
        g = oven(g, args.oven)
    before = green(g, sites=() if args.without_e1 else ("E1",))
    source = (before.xyz, before.surface, before._cover, before.sward, before._cut, before._arable)
    saved = [a.copy() for a in source]
    g = apply(before, blocked=args.blocked)
    require(all(np.array_equal(a, b) for a, b in zip(source, saved)), "modified earlier layer")
    del saved
    shape = np.rint(np.subtract(UPPER, LOWER)/.125).astype(int)+1
    require(shape.max() <= 4096, "walk grid too large")
    site = {"lower": LOWER, "shape": shape, "pitch": .125}
    if args.export:
        site = json.loads(args.export.with_suffix(".json").read_text(encoding="utf8"))["site"]
        if "height_mm" in site:
            site["height_mm"] = np.asarray(site["height_mm"], np.int32)
    print(f"Added {len(g.triangles)-len(before.triangles):,} terrain triangles")
    topology(g, len(before.triangles)+205_000)
    _protected(before, g)
    _tracks(g, site)
    _floor(before, g)
    _walk(g, site)
    if args.export:
        exported(g, args.export)


if __name__ == "__main__":
    main()
