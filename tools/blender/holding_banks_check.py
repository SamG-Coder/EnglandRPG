"""BlenderCLI contact, seasonal distribution and water sight-line checks."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys
from time import monotonic

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench
import holding_bank_detail as detail
import holding_banks as banks
import holding_bank_plants as plants
import holding_fields
import holding_margins
import holding_routes
from holding_dale_check import prior_barriers
from holding_flora import PREFIX as FLORA
from holding_dale_growth import PREFIX as DALE
from holding_fields_check import _world
from holding_grazing_check import packed_points, signature
from holding_ground import Ground
from holding_routes import WATER, _SHORE, _distance
from holding_yard_check import array, check


def _packed(path, data, match):
    """Reconstruct standing roots from the first margin, preserving seam order."""
    file = path.with_suffix(".bin")
    n, count = data["vertices"], data["triangles"]
    check(file.stat().st_size == 64*n+12*count, "wrong reference size")
    v = np.memmap(file, "<f4", "r", 0, (n, 16))
    f = np.memmap(file, "<u4", "r", 64*n, (count, 3))
    offset = 0
    roots, meshes = [], {}
    for part in data["parts"]:
        name = part["name"]
        tri = f[offset:offset+part["triangles"]]
        offset += len(tri)
        if match and name.startswith(plants.PREFIX):
            lo = tri.min()
            meshes[name] = signature(v[lo:tri.max()+1, :3], tri-lo)
        if name in banks.EXISTING:
            p = v[tri.min():tri.max()+1, :3]
            xyz = p[np.r_[True, (p[1:] != p[:-1]).any(1)]]
            step = banks.EXISTING[name]
            check(len(xyz) % step == 0, "changed margin sections")
            roots.append(xyz[::step])
    check(len(roots) == 3, "scene must contain the earlier planted margin")
    return roots, meshes


def _sections(obj, packed):
    """Check actual intersections from every secondary part to a rooted stem."""
    mesh = obj.data
    mesh.calc_loop_triangles()
    v = array(mesh.vertices, "co", 3)
    f = array(mesh.loop_triangles, "vertices", 3, np.int32)
    uv = array(mesh.attributes["holding_surface"].data, "vector", 3)
    normals = array(mesh.vertices, "normal", 3)
    check(np.allclose(np.linalg.norm(normals, axis=1), 1., atol=1.e-4), "invalid normals")
    family = uv[f, 2]
    check(np.isin(family, [7, 9, 18, 20, 22, *detail.FAMILY]).all() and np.all(family == family[:, :1]),
          "mixed or unknown material")
    for p in (v, uv):
        a, b, c = p[f].transpose(1, 0, 2)
        double = np.linalg.norm(np.cross(b-a, c-a), axis=1)
        check(np.isfinite(p).all() and double.min() > 1.e-10, "degenerate triangles or chart")
    packed_n = packed_points(obj, v, f, packed)
    cuts = np.zeros(len(v), np.int32)
    np.add.at(cuts, f.min(1), 1)
    np.add.at(cuts, f.max(1), -1)
    end = np.flatnonzero(cuts.cumsum() == 0)
    feet, tips = [], []
    for a, b in zip(np.r_[0, end[:-1]+1], end+1):
        z = v[a:b, 2]
        feet.append(v[a+z.argmin()])
        tips.append(v[a+z.argmax()])
    feet, tips = np.asarray(feet), np.asarray(tips)
    rooted = feet[:, 2] < -.014
    if not rooted.all():
        tree = BVHTree.FromPolygons(v.tolist(), f.tolist(), all_triangles=True, epsilon=0.)
        pairs = np.asarray(tree.overlap(tree), np.int32)
        island = np.searchsorted(end, f[:, 0])
        a, b = island[pairs].T
        use = (a != b)
        left, right = a[use], b[use]
        connected = rooted.copy()
        while True:
            before = connected.copy()
            np.logical_or.at(connected, left, before[right])
            np.logical_or.at(connected, right, before[left])
            if np.array_equal(before, connected):
                break
        check(connected.all(), f"{(~connected).sum()} unsupported sections in {obj.name}")
    return v, f, feet[rooted], tips, packed_n


def _views(g, obj, rows, radius):
    """Transform the nine world-space segments into each nearby mesh."""
    x, y, z, heading, size, gx, gy = rows.T
    c, s = np.cos(heading), np.sin(heading)

    def local(point):
        u, v = point[0]-x, point[1]-y
        return np.column_stack((c*u+s*v, c*v-s*u, point[2]-z-gx*u-gy*v))/size[:, None]

    for start, end in banks.VIEWS:
        eye = local((*start, g.height(*start)+1.60))
        for offset in (-.51, 0., .51):
            target = local((end[0], end[1]+offset, WATER))
            axis = target-eye
            t = np.clip(-(eye[:, :2]*axis[:, :2]).sum(1)/(axis[:, :2]**2).sum(1), 0., 1.)
            near = np.linalg.norm((eye+axis*t[:, None])[:, :2], axis=1) < radius+.001
            for a, d in zip(eye[near], axis[near]):
                length = float(np.linalg.norm(d))
                hit, _, _, _ = obj.ray_cast(a, d/length, distance=length)
                check(not hit, "standing water view obstructed by "+obj.name)


def _reach(x, y):
    """One half-metre bin per bank in the broad part of the northern pool."""
    n, w, e = _SHORE[::-1].T
    i = np.floor((-y-290.)*2.).astype(int)
    east = x > np.interp(y, n, .5*(w+e))
    use = (i >= 0) & (i < 90)
    cells = np.zeros((2, 90), int)
    np.add.at(cells, (east[use].astype(int), i[use]), 1)
    return cells


def run(g, barriers, table, existing, packed, reference):
    check(banks.add(g, barriers, table, 0) == 0, "disabled bank pass")
    check(not banks.add(g, barriers, {"full": [None]*banks.MAX_PATCHES}), "instance cap")
    before = {name: list(rows) for name, rows in table.items()}
    start = monotonic()
    count = banks.add(g, prior_barriers(barriers), table, existing=existing)
    print(f"Placed {count:,} in {monotonic()-start:.2f} s")
    added = {k: v for k, v in table.items() if k not in before}
    check(count == banks.COUNT and sum(map(len, added.values())) == count, "incomplete growth")
    check(len(added) == sum(n for _, n, _ in plants.GROUPS), "incomplete templates")
    check(all(table[k] == v for k, v in before.items()), "displaced existing plant")
    if reference:
        check(reference == added and packed.keys() == added.keys(), "placement mismatch")
    bpy.context.view_layer.update()
    bounds = [-np.inf, np.inf]
    discs, dock = [], []
    costs = np.zeros(5, int)
    tall, low = np.zeros((2, 90), int), np.zeros((2, 90), int)
    for name, placements in added.items():
        rows = np.asarray(placements)
        obj = bpy.context.scene.objects[name]
        v, f, feet, tips, n = _sections(obj, packed)
        radius = np.hypot(*v[:, :2].T).max()
        discs.append(np.column_stack((rows[:, :2], rows[:, 4]*radius)))
        check(np.isfinite(rows).all() and rows.shape[1] == 7, "bad placement")
        check(np.max(np.hypot(*rows[:, 5:].T)) < .774, "unstable slope")
        _views(g, obj, rows, radius)
        costs += (n, len(f), len(rows)*len(f), len(feet)*len(rows), len(tips)*len(rows))
        if "Curled dock" in name:
            dock.append(rows)
        for k in range(0, len(rows), 96):
            block = rows[k:k+96]
            gap = _world(g, block, np.vstack((feet, tips)))
            air = _world(plants.Level(), block, tips)-WATER
            bounds[0] = max(bounds[0], gap[:, :len(feet)].max())
            bounds[1] = min(bounds[1], gap[:, len(feet):].min(), air.min())
            x, y, _, yaw, scale, _, _ = block.T[:, :, None]
            c, s = scale*np.cos(yaw), scale*np.sin(yaw)
            u, v = feet[:, :2].T
            positions = _reach(x+c*u-s*v, y+s*u+c*v)
            if any(label in name for label in ("Spent grass", "Rush sprays", "Curled dock")):
                tall += positions
            else:
                low += positions
    check(bounds[0] < -.0069 and bounds[1] > .0079, "native contact or exposure")
    x, y, r = np.vstack(discs).T
    free = banks.clearance(g, barriers, x, y)-r
    check(free.min() > .021, "overlaps a reserved area")
    lane = min((_distance(x, y, line.xy)-r).min() for line in (g.bank, g.road))
    check(lane > 1.15, "overlaps approach")
    stems = np.vstack(dock)
    d = np.linalg.norm(stems[:, None, :2]-stems[None, :, :2], axis=2)
    check(np.min(d+10.*np.eye(len(stems))) > 1.20, "dock wall")
    check(g.height(*stems[:, :2].T).min() > WATER+.151, "underwater dock")
    check(costs[0] < 80000 and costs[2] <= 20000000, "bank mesh budget")
    print(f"{costs[0]:,} packed vertices, {costs[1]:,} triangles, {costs[2]:,} placed, "
          f"{costs[3]:,} roots and {costs[4]:,} total parts")
    print(f"Burial ≥ {-1000*bounds[0]:.2f} mm, exposure ≥ {1000*bounds[1]:.2f} mm,"
          f" approach ≥ {lane:.3f} m, all nine water views clear")
    for i, side in enumerate(("West", "East")):
        rich, base = np.count_nonzero(tall[i]), np.count_nonzero(low[i])
        stations = np.r_[-1, np.flatnonzero(tall[i]), len(tall[i])]
        gap = .5*(np.diff(stations).max()-1)
        check(36 <= rich < base and base > 72 and 1. <= gap < 9., "lost bank openings")
        print(f"{side} pool, taller groups in {rich} of 90 half-metre sections, "
              f"shorter in {base}, longest upper break {gap:.1f} m")
    if reference:
        print("Matched packed native meshes and transforms")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, help="Use the earlier planting from a full export")
    parser.add_argument("--match", action="store_true", help="Compare a full export with bank plants")
    args = parser.parse_args(sys.argv[1:])
    if args.match and not args.scene:
        parser.error("--match requires --scene")
    bench.reset()
    g = holding_fields.apply(holding_routes.apply(Ground()))
    barriers, table, packed, reference = [], {}, {}, {}
    existing = None
    if args.scene:
        data = json.loads(args.scene.read_bytes())
        barriers = data["site"]["barriers"]
        patches = data["site"]["patches"]
        table = {k: v for k, v in patches.items() if not k.startswith((plants.PREFIX, FLORA, DALE))}
        if args.match:
            reference = {k: v for k, v in patches.items() if k.startswith(plants.PREFIX)}
            check(reference, "no bank meshes in reference")
        existing, packed = _packed(args.scene, data, args.match)
        del data
    else:
        holding_margins.make(g)
        holding_margins._check(g)
    run(g, barriers, table, existing, packed, reference)
    print("BANKS PASS", len(barriers), "barriers")


if __name__ == "__main__":
    main()
