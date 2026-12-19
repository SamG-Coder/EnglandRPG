"""Inspect placed TreeGen meshes, collision boxes, bark fragments and cast leaves."""
from argparse import ArgumentParser
from pathlib import Path
import json
import struct
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding
import holding_litter as litter
from holding_ground import BARN, GARTH, HOUSES, Ground, _box
from holding_yard_check import array, check, geometry, seated


def _starts(n, tri):
    # An index boundary between sections has no triangle spanning it.
    crossing = np.zeros(n, np.int32)
    np.add.at(crossing, tri.min(1), 1)
    np.add.at(crossing, tri.max(1), -1)
    return np.r_[0, np.flatnonzero(crossing.cumsum()[:-1] == 0)+1]


def _parts(path):
    """Read both mesh streams and recover the indexed bark sections."""
    blob = path.read_bytes()
    offset = 8+struct.unpack_from("<I", blob, 4)[0]
    info = json.loads(blob[8:offset])
    for material in info["materials"]:
        image = material["maps"][0]
        offset += 12*image["width"]*image["height"]
    result = []
    for part in info["levels"][0]["parts"]:
        n, m = part["n"], part["i"]
        pos = np.frombuffer(blob, "<f4", 3*n, offset).reshape(-1, 3)
        x, z, back = pos.T
        points = np.column_stack((x, -back, z))
        if part["name"] == "bark":
            tri = np.frombuffer(blob, "<u4", m, offset+n*48).reshape(-1, 3)
            starts = _starts(n, tri)
        offset += n*48+m*4
        result.append(points)
    check(offset == len(blob), "unread data in "+path.name)
    return *result, starts


def _positions(points, plant):
    # Repeat the native uniform scale, turn and translation in float32.
    x, y, z = points.T*np.float32(plant["scale"])
    angle = np.float32(plant["angle"])
    c, s = np.cos(angle), np.sin(angle)
    return np.column_stack((x*c-y*s, x*s+y*c, z))+np.array(plant["root"], "f")


def _walks():
    segments = []
    directory = Path(__file__).resolve().parents[2]/"fixtures"/"holding"
    for layer in ("paths", "valley", "east", "baking", "manor"):
        for route in json.loads((directory/(layer+".json")).read_bytes()).values():
            segments.extend((a, b) for a, b in zip(route, route[1:]) if a != b)
    return np.array(segments)


def _approach(segments, points):
    """Minimum XY distance to a straight walking segment, endpoints included."""
    lo, hi = points.min(0)-6., points.max(0)+6.
    nearby = (segments.max(1) >= lo).all(1) & (segments.min(1) <= hi).all(1)
    gap = 6.
    x, y = points.T
    for a, b in segments[nearby]:
        dx, dy = b-a
        t = np.clip((dx*(x-a[0])+dy*(y-a[1]))/(dx**2+dy**2), .0, 1.)
        gap = min(gap, np.hypot(x-a[0]-dx*t, y-a[1]-dy*t).min())
    return gap


def _trees(g, directory, plants, boxes):
    walks = _walks()
    details = json.loads((directory/"trees"/"species.json").read_bytes())
    radius = {row["id"]: row["recipe"]["radius"] for row in details["plants"]}
    result = []
    for name in sorted({p["species"] for p in plants}):
        bark, leaf, starts = _parts(directory/"trees"/(name+".treegen"))
        roots = np.minimum.reduceat(bark[:, 2], starts) < .08
        crown = ~np.repeat(roots, np.diff(np.r_[starts, len(bark)]))
        for p, rectangle in zip(plants, boxes, strict=True):
            if p["species"] != name:
                continue
            x, y = p["root"][:2]
            r = radius[name]*p["scale"]
            bounds = [x-r, y-r, x+r, y+r]
            check(np.allclose(bounds, rectangle, atol=1.e-6, rtol=0.), "misplaced collider")
            bole = _approach(walks, np.array([[x, y]]))-r*np.sqrt(2.)
            w, l = _positions(bark, p), _positions(leaf, p)
            bark_gap = w[:, 2]-g.height(*w[:, :2].T)
            leaf_gap = l[:, 2]-g.height(*l[:, :2].T)
            low = np.vstack((w[bark_gap < 1.92, :2], l[leaf_gap < 1.92, :2]))
            fringe = _approach(walks, low)
            rim = -bark_gap[bark[:, 2] <= .00001].max()
            root = -np.minimum.reduceat(bark_gap, starts)[roots].max()
            branch = bark_gap[crown].min()
            check(rim > .0058 and root > .0058, f"open root at {name} {x}, {y}")
            check(branch > 0. and leaf_gap.min() > 0., f"buried crown at {name} {x}, {y}")
            check(bole > .16 and fringe > .16, f"obstructed approach at {name} {x}, {y}")
            result.append((roots.sum(), rim, root, branch, leaf_gap.min(), bole, fringe))
    count, rim, root, branch, leaf, bole, fringe = np.array(result).T
    print(f"{len(plants)} trees, {count.sum():.0f} basal sections. Minimum rim and section "
          f"burial {rim.min()*1000:.2f}/{root.min()*1000:.2f} mm, lowest branch/leaf "
          f"{branch.min()*1000:.2f}/{leaf.min()*1000:.2f} mm above grade. "
          f"{len(walks)} walk segments, at least {bole.min():.3f} m to trunk boxes "
          f"and {fringe.min():.3f} m to low vertices.")


def _contact(g, v, f):
    """Sample the actual tessellation, including the interior of each face."""
    start = _starts(len(v), f)
    gap = v[:, 2]-g.height(v[:, 0], v[:, 1])
    check(gap.max() < .06, "implausible leaf clearance")
    check(np.maximum.reduceat(gap, start).min() > .0, "buried leaf")
    lower = np.minimum.reduceat(gap, start)
    check(lower.max() < .00003, "hovering leaf")
    a, b, c = v[f].astype(float).transpose(1, 0, 2)
    deepest = 0.
    for i in range(5):
        for j in range(5-i):
            x, y, z = (.25*(a*i+b*j+c*(4-i-j))).T
            deepest = min(deepest, (z-g.height(x, y)).min())
    check(deepest > -.00002, "terrain cuts through broad leaf")
    print(f"{15*len(f):,} leaf samples, maximum burial {-deepest*1.e6:.2f} microns, "
          f"highest support {lower.max()*1.e6:.2f} microns")


def _debris(g, plants):
    check(litter.make(g, []) == [], "empty tree list")
    check(litter.make(g, plants) == [], "unexpected litter obstacle")
    bpy.context.view_layer.update()
    triangles, support = 0, 0
    for obj in bpy.context.scene.objects:
        if not obj.name.startswith("Litter |"):
            continue
        v, f = geometry(obj)
        materials = array(obj.data.attributes["holding_surface"].data, "vector", 3)[:, 2]
        check(np.isin(materials, [2, 3, 20]).all(), "unmapped litter material")
        support += seated(g, [(v, f)])
        triangles += len(f)
        x, y, z = v.T
        check(np.all((y > -283.) | (z > litter.WATER)), "submerged debris")
        foot = np.minimum.reduce([_box(x, y, box) for box in (*HOUSES, BARN, GARTH)])
        check(foot.min() > .07, "litter in a building or vegetable bed")
        if np.all(materials == 20):
            _contact(g, v, f)
    check(0 < triangles <= 200000 and support > 0, "litter triangle budget")
    print(f"{triangles:,} triangles, {support:,} supported sections")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Export directory with trees/")
    parser.add_argument("--scene", type=Path, help="Use a village JSON for structural obstacles")
    parser.add_argument("--base", action="store_true", help="Test the West Row in isolation")
    parser.add_argument("--controlled", action="store_true", help="Controlled oven and stopped barn")
    args = parser.parse_args(sys.argv[1:])
    bench.reset()
    g = Ground()
    if not args.base:
        import holding_fields
        import holding_green
        import holding_loam
        import holding_manor_ground
        import holding_oven_ground
        import holding_routes
        g = holding_fields.apply(holding_routes.apply(g))
        g = holding_oven_ground.apply(g, "controlled" if args.controlled else "common")
        g = holding_green.apply(g, ("E1",))
        g = holding_manor_ground.apply(g, blocked=args.controlled)
        holding_loam.finish(g)
    walls = []
    if args.scene:
        site = json.loads(args.scene.read_bytes())["site"]
        n = len(site["plants"])
        walls = site["barriers"][:-n] if n else site["barriers"]
        del site
    trees = holding.planting(g, args.directory, walls)
    litter.seat(g, trees, args.directory)
    original = g.xyz.copy()
    colour = g.surface.copy()
    litter.tone(g, [])
    check(np.array_equal(colour, g.surface), "phantom trunk")
    litter.tone(g, trees)
    check(np.array_equal(original, g.xyz), "altered grade")
    changed = np.any(g.surface != colour, axis=1)
    check(changed.any() and not np.any(g.surface[changed] < 0.), "invalid tone")
    check(np.all((g.sward >= 0.) & (g.sward <= 1.)), "sward map mix")
    _trees(g, args.directory, trees, walls[-len(trees):])
    _debris(g, trees)
    print("TREE LITTER PASS", changed.sum(), "ground surface edits")


if __name__ == "__main__":
    main()
