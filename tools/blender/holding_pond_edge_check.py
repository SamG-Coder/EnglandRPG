"""BlenderCLI audit of the wet edge, uncovered roots and water views."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_banks
import holding_fields
import holding_pond
import holding_pond_edge as edge
import holding_routes
from holding_grazing import material_view
from holding_grazing_check import packed_points
from holding_ground import Ground
from holding_routes import WATER, _distance
from holding_tread_check import sections, surface, tree
from holding_yard_check import check, geometry
from holding_yard_gate_check import native


def _rims(g, p, f, group, obj, bv):
    edges = np.sort(f[:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
    indices, count = np.unique(edges, axis=0, return_counts=True)
    check(count.max() <= 2, "overlapping surface")
    border = indices[count == 1]
    if not len(border):
        return
    a, b = p[border].transpose(1, 0, 2)
    samples = a[:, None]+(b-a)[:, None]*np.linspace(0., 1., 9)[None, :, None]
    h = samples[..., 2]-g.height(samples[..., 0], samples[..., 1])
    if obj.name != edge.GROUPS[2]:
        check(h.max() < -.001, "silt edge visible above bed")
        return
    # A fork begins inside the thicker root, the other end returns
    # below grade. Test the surface of the *other* root at the join.
    parts = group[f[:, 0]]
    forks = set()
    for k in np.flatnonzero(h.max(1) >= 0.):
        own = group[border[k, 0]]
        for point in samples[k, ::4]:
            # At one origin two fine forks can emerge together.
            # Test each adjacent section against its nearest face.
            nearest = {}
            for q, n, i, d in bv.find_nearest_range(point, .008):
                other = parts[i]
                if other != own and (other not in nearest or d < nearest[other][0]):
                    nearest[other] = d, np.dot(point-q, n)
            check(any(sign <= .00002 for d, sign in nearest.values()), "exposed root end")
        forks.add(own)
    check(len(forks) > 60, "lost rootlets")
    print(len(forks), "root forks nested in thicker parent roots")


def _pieces(g, bed, obj, xyz, faces):
    p, f, origins, group = sections(xyz, faces)
    part = group[f[:, 0]]
    bv = tree(p, f)
    contacts = np.array(bed.overlap(bv), np.int32).reshape(-1, 2)
    check(len(np.unique(part[contacts[:, 1]])) == len(origins), "detached bank detail")
    h = p[:, 2]-g.height(*p[:, :2].T)
    lower = np.full(len(origins), np.inf)
    upper = np.full(len(origins), -np.inf)
    np.minimum.at(lower, group, h)
    np.maximum.at(upper, group, h)
    check(lower.max() < 0. < upper.min() and upper.max() < .026, "wrong bank contact")
    i, j = np.asarray(bv.overlap(bv), np.int32).reshape(-1, 2).T
    same = (i < j) & (part[i] == part[j])
    check((f[i[same], None, :] == f[j[same], :, None]).any((1, 2)).all(),
          "folded bank detail")
    a, b, c = p[f].astype(float).transpose(1, 0, 2)
    if obj.name in edge.GROUPS[:2]:
        check(np.cross(b-a, c-a)[:, 2].min() > 0., "inverted bed detail")
    _rims(g, p, f, group, obj, bv)
    check(_distance(*p[:, :2].T, g.bank.xy).min() > .91, "detail over bank path")
    print(len(origins), "seated pieces, maximum rise", round(1000*upper.max(), 2), "mm")
    return bv, len(origins)


def _contact(g, terrain, trees):
    a, delta, length, slope = edge._line(g)
    midpoint = a+.5*delta
    x, y = midpoint.T
    check(np.max(abs(g.height(x, y)-WATER)) < 1.e-6, "missed true water level")
    green = g._lookup(x, y, terrain.surface[:, 1])
    relative = green/g._lookup(x, y, g.surface[:, 1])
    u, v = (midpoint+.34*slope).T
    dry = g._lookup(u, v, terrain.surface[:, 1])/g._lookup(u, v, g.surface[:, 1])
    check(.32 < np.median(relative) < .56 and np.median(dry) > .85, "wet colour reach")
    # The saturated edge has less tonal spread than the drying bank.
    check(.05*np.mean(relative) < np.std(relative) < np.std(dry), "uniform stain")
    for begin, end in holding_banks.VIEWS:
        eye = np.r_[begin, g.height(*begin)+1.6]
        for offset in (-.51, 0., .51):
            ray = np.r_[end, WATER]-eye+[0., offset, 0.]
            check(all(bv.ray_cast(eye, ray, np.linalg.norm(ray))[0] is None
                      for bv in trees), "obstructed water view")
    # Length-weighted midpoint estimate of contact screened by relief
    # more than one millimetre above the still-water level.
    filled = np.array([any(bv.ray_cast((u, v, WATER+.1), (0., 0., -1.), .099)[0]
                           is not None for bv in trees) for u, v in midpoint])
    fractions = []
    for mask in (length > 0., (x < -58.) & (y > -312.) & (y < -294.),
                 (x < -60.) & (y > -305.) & (y < -298.)):
        ratio = length[filled & mask].sum()/length[mask].sum()
        fractions.append(ratio)
        print("Lip", round(length[mask].sum(), 2), "m,", round(100*ratio, 1), "% raised")
    check(.04 < fractions[0] < .22 and min(fractions[1:]) > .18 and
          max(fractions) < .51, "lost open stretches or new detail")
    print("Median wet and dry green relative to earlier soil",
          np.round([np.median(relative), np.median(dry)], 3), "all nine views clear")


def _tips(v, f):
    # The native seam duplicates shared chart corners adjacent to their
    # source. Count contiguous connected sections in sorted vertex order.
    cuts = np.zeros(len(v), np.int32)
    np.add.at(cuts, f.min(1), 1)
    np.add.at(cuts, f.max(1), -1)
    end = np.flatnonzero(cuts.cumsum() == 0)
    tips = [v[a+v[a:b, 2].argmax()] for a, b in zip(np.r_[0, end[:-1]+1], end+1)]
    return np.asarray(tips)


def _world_tips(tips, rows):
    x, y, z, yaw, scale, gx, gy = np.asarray(rows, np.float32).T[:, :, None]
    u, v, w = tips.T
    co, si = scale*np.cos(yaw), scale*np.sin(yaw)
    dx, dy = co*u-si*v, si*u+co*v
    return np.stack((x+dx, y+dy, z+scale*w+gx*dx+gy*dy), axis=-1).reshape(-1, 3)


def _patch_contacts(g, name, packed, rows):
    """Check the actual instanced mesh after UV splits and float packing."""
    import holding_bank_turf as turf
    import holding_shingle as stone
    from holding_field_patches import _clearance
    # A UV cut duplicates consecutive points in source vertex order.
    p = packed[np.r_[True, np.any(packed[1:] != packed[:-1], axis=1)]]
    rows = np.asarray(rows, np.float32)
    if name.startswith(stone.PREFIX):
        side = stone.SIDE
        grid = p.reshape(stone.PIECES, side, side, 3)
        rim = np.ones((side, side), bool)
        rim[1:-1, 1:-1] = False
        feet = grid[:, rim].reshape(-1, 3)
        tips = grid[:, side//2, side//2]
        check(_world_tips(p, rows)[:, 2].max() < WATER-.0189, "exposed gravel "+name)
    else:
        habit = next(h for h in turf.HABITS if name.startswith(turf.PREFIX+h.label))
        blades = p.reshape(habit.shoots*habit.fan, 18 if habit.laid else 15, 3)
        feet = blades[:, 0]
        tips = blades[np.arange(len(blades)), blades[:, :, 2].argmax(axis=1)]
    check(_clearance(g, rows, feet).max() < -.0039, "unseated "+name)
    check(_clearance(g, rows, tips).min() > .0049, "covered "+name)
    return len(rows)*len(tips)


def _packed(path, g, trees, match):
    import holding_bank_plants
    import holding_bank_turf
    import holding_shingle
    from holding_grazing_check import signature
    data = json.loads(path.read_bytes())
    file = path.with_suffix(".bin")
    n, count = data["vertices"], data["triangles"]
    check(file.stat().st_size == 64*n+12*count, "wrong packed size")
    v = np.memmap(file, "<f4", "r", 0, (n, 16))
    f = np.memmap(file, "<u4", "r", 64*n, (count, 3))
    off = total = near = blades = gravel = 0
    surfaces, margins = {}, []
    for part in data["parts"]:
        name = part["name"]
        tri = f[off:off+part["triangles"]]
        off += len(tri)
        patch = name.startswith(holding_bank_plants.PREFIX)
        margin = name.startswith("Pond | ") and name != holding_pond.NAME
        turf = name.startswith(holding_bank_turf.PREFIX)
        stone = name.startswith(holding_shingle.PREFIX)
        if not (patch or margin or name in edge.GROUPS or name == holding_pond.NAME or turf or stone):
            continue
        idx = tri.min()
        p = v[idx:tri.max()+1, :3]
        if name == holding_pond.NAME:
            column = v[idx:tri.max()+1, 7]
            expected = holding_pond.shoal_weight(g, p)
            check(np.max(abs(column-expected)) < 1.e-5, "mismatched bed depth")
            check(column.min() == 0. and column.max() == 1. and
                  ((column > .5) & (column < .75)).any(), "missing shallow transition")
            print(len(column), "water column samples matched")
            continue
        if turf or stone:
            contacts = _patch_contacts(g, name, p, data["site"]["patches"][name])
            if stone:
                gravel += contacts
            else:
                blades += contacts
            continue
        if name in edge.GROUPS:
            surfaces[name] = signature(p, tri-idx)
            continue
        tips = _tips(p, tri-idx)
        if patch:
            tips = _world_tips(tips, data["site"]["patches"][name])
        total += len(tips)
        tips = tips[tips[:, 2] < WATER+.16]
        gap = tips[:, 2]-g.height(*tips[:, :2].T)
        candidates = tips[gap < .026]
        near += len(candidates)
        for x, y, z in candidates:
            for bv in trees:
                hit = bv.ray_cast((x, y, z+.064), (0., 0., -1.), .104)[0]
                if hit is not None:
                    margins.append(z-hit.z)
    check(total > 0 and min(margins, default=.01) > 0., "missing or concealed planting")
    print(blades, "short blades,", gravel, "gravel contacts")
    print(total, "packed plant sections,", near, "low tips,", len(margins), "over relief")
    if margins:
        print("Least height above relief", round(1000*min(margins), 2), "mm")
    if match:
        check(set(surfaces) == set(edge.GROUPS), "packed shoreline missing")
        return surfaces
    return {}


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, help="Check the tips of a packed planted margin")
    parser.add_argument("--match", action="store_true", help="Compare the packed wet bank")
    args = parser.parse_args(sys.argv[1:])
    if args.match and not args.scene:
        parser.error("--match requires --scene")
    bench.reset()
    g = holding_fields.apply(holding_routes.apply(Ground()))
    terrain = material_view(g)
    before = [a.copy() for a in (g.xyz, g._cover, g.sward, g.surface)]
    depth = holding_pond.shoal(g)
    edge.stain(terrain)
    check(edge.make(g) == [], "wet bank added a barrier")
    check(holding_pond.shoal(g) == depth and np.array_equal(terrain.sward, g.sward),
          "water access or visible cover changed")
    for old, now in zip(before, (g.xyz, g._cover, g.sward, g.surface)):
        check(np.array_equal(old, now), "altered the planting surface")
    parts = [bpy.context.scene.objects[name] for name in edge.GROUPS]
    objects = [(obj, *geometry(obj)) for obj in parts]
    bed = surface(g, np.concatenate([v for obj, v, f in objects]))
    trees = []
    pieces = vertices = triangles = 0
    for obj, v, f in objects:
        vertices += native(obj, (v, f))
        triangles += len(f)
        bv, count = _pieces(g, bed, obj, v, f)
        pieces += count
        trees.append(bv)
    check(vertices <= 90000 and triangles <= 170000, "review bank budget")
    _contact(g, terrain, trees)
    if args.scene:
        expected = _packed(args.scene, g, trees, args.match)
        if args.match:
            for obj, v, f in objects:
                packed_points(obj, v, f, expected)
            print("Matched packed native positions and indices")
    print("WET BANK PASS", pieces, "pieces,", vertices, "native vertices,", triangles, "triangles")


if __name__ == "__main__":
    main()
