"""BlenderCLI test for the dale shrubs in a full village pack or a prior pack."""
from argparse import ArgumentParser
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holding_dale as dale
import holding_fields
import holding_green
import holding_litter_check as litter
import holding_loam
import holding_manor_ground
import holding_outer
import holding_oven_ground
import holding_routes
import holding_wolds
from holding_banks import VIEWS
from holding_ground import Ground
from holding_yard_check import check


def prior_barriers(boxes):
    """Replay a planting pass with exactly the obstacles present at its turn.

    The exported collision array ends with one trunk box per TreeGen placement,
    in plant order. Only remove the dale suffix if every centre agrees. Actual
    clearance and coverage tests still run against all the exported boxes.
    """
    centres = np.array([[x, y] for _, x, y, _, _ in dale.NEAR+dale.FAR])
    n = len(centres)
    if 0 < n <= len(boxes):
        tail = np.asarray(boxes[-n:])
        if np.max(abs(.5*(tail[:, :2]+tail[:, 2:])-centres)) < 1.e-6:
            return boxes[:-n]
    return boxes


def _pack(path, data, hills):
    """Check the rendered terrain and collect conservative instance discs."""
    n, m = data["vertices"], data["triangles"]
    mesh = path.with_suffix(".bin")
    check(mesh.stat().st_size == n*64+m*12, "incomplete terrain pack")
    vertices = np.memmap(mesh, "<f4", "r", 0, shape=(n, 16))
    faces = np.memmap(mesh, "<u4", "r", n*64, shape=(m, 3))
    patches = data["site"]["patches"]
    seen = False
    discs = []
    start = 0
    for part in data["parts"]:
        name = part["name"]
        f = faces[start:start+part["triangles"]]
        start += len(f)
        if name != Ground.mesh_name and name not in patches:
            continue
        lo = f.min()
        p = vertices[lo:f.max()+1, :3]
        if name == Ground.mesh_name:
            check(np.array_equal(p, hills.xyz) and np.array_equal(f-lo, hills.triangles),
                  "different ground positions or topology")
            seen = True
        else:
            rows = np.array(patches[name])
            radius = np.hypot(*p[:, :2].T).max()
            discs.append(np.column_stack((rows[:, :2], rows[:, 4]*radius)))
    check(seen and len(discs) == len(patches), "missing ground or patch mesh")
    return np.vstack(discs)


def _land(ground, hills, xy, size):
    # Sample tree centres, and two rings reaching the entire crown radius.
    a = np.arange(24)*np.pi/12.
    off = np.vstack(([0., 0.], np.column_stack((np.cos(a), np.sin(a)))))
    probes = xy[:, None]+size[:, None, None]*np.vstack((off, .5*off[1:]))
    x, y = probes.transpose(2, 0, 1)
    n = len(dale.NEAR)
    near = x[:n], y[:n]
    check(np.max(ground.arable(*near)) < .001, "crown reaches known arable")
    check(not ground.green.reserve(*near).any(), "encroaches on green or future toft")
    check(not ground.manor.reserve(*near).any(), "encroaches on manor approach")
    x, y = x[n:], y[n:]
    z = hills.height(x, y)
    sx = hills.height(x+2., y)-hills.height(x-2., y)
    sy = hills.height(x, y+2.)-hills.height(x, y-2.)
    _, crop, _ = holding_outer._extent(x, y, z, .25*np.hypot(sx, sy))
    check(crop.max() < .001, "crown reaches outer cultivation")
    distance = np.linalg.norm(xy[:, None]-hills.xyz[hills.seam, :2], axis=2).min(1)
    check((distance-size > 24.).all(), "too close to the shared terrain edge")


def _views(ground, xy, radius):
    lines = [g.xy for g in (ground.road, ground.south, ground.north, ground.bank)]
    for start, end in VIEWS:
        lines.extend(np.array([start, np.array(end)+(0., offset)]) for offset in (-.51, 0., .51))
    # Preserve the existing church profile from the turn below the oven.
    lines.extend(np.array([[-2.6, -45.], holding_routes.church_xy(u, v)])
                 for u in (-12., 11.) for v in (-7., 9.))
    gap = min(np.min(holding_routes._distance(*xy.T, line)-radius) for line in lines)
    check(gap > 1., "obstructed way, water view or church profile")
    return gap


def _bearing(path, ground, hills, plants, boxes, patches, fixtures):
    details = json.loads((path.parent/"trees"/"species.json").read_bytes())
    stock = {p['id']: p for p in details['plants']}
    xy = np.array([p['root'][:2] for p in plants])
    crowns = np.zeros(len(plants))
    feet = np.zeros(len(plants))
    bases = np.asarray(fixtures)
    walks = litter._walks()
    result = []
    for name in sorted({p["species"] for p in plants}):
        bark, leaf, starts = litter._parts(path.parent/"trees"/(name+".treegen"))
        roots = np.minimum.reduceat(bark[:, 2], starts) < .08
        branches = ~np.repeat(roots, np.diff(np.r_[starts, len(bark)]))
        for i, plant in enumerate(plants):
            if plant["species"] != name:
                continue
            x, y = xy[i]
            radius = stock[name]['recipe']['radius']*plant['scale']
            check(np.allclose(boxes[i], [x-radius, y-radius, x+radius, y+radius],
                              rtol=0., atol=1.e-6), "trunk collider mismatch")
            terrain = ground if i < len(dale.NEAR) else hills
            w, t = litter._positions(bark, plant), litter._positions(leaf, plant)
            gap = w[:, 2]-terrain.height(*w[:, :2].T)
            leaf_gap = t[:, 2]-terrain.height(*t[:, :2].T)
            rim = -gap[bark[:, 2] < 1.e-5].max()
            buried = -np.minimum.reduceat(gap, starts)[roots].max()
            low = np.vstack((w[gap < 1.92, :2], t[leaf_gap < 1.92, :2]))
            check(litter._approach(walks, low) > .32, "crown in walking lane")
            crowns[i] = np.hypot(*(t[:, :2]-xy[i]).T).max()
            feet[i] = np.hypot(*(w[gap < .025, :2]-xy[i]).T).max()
            twig, blade = gap[branches].min(), leaf_gap.min()
            result.append((roots.sum(), rim, buried, twig, blade))
            if min(rim, buried) <= .0058 or min(twig, blade) <= .02:
                print(f"{name} ({x}, {y}): rim {rim:.4f}, root {buried:.4f}, "
                      f"branch {twig:.4f}, leaf {blade:.4f} m", flush=True)
    total, rim, foot, branch, leaf = np.array(result).T
    check(min(rim.min(), foot.min()) > .0058 and min(branch.min(), leaf.min()) > .02,
          "open basal ring or buried crown")
    sep = np.linalg.norm(xy[:, None]-xy, axis=2)-feet[:, None]-feet
    np.fill_diagonal(sep, np.inf)
    check(sep.min() > .1, "overlapping basal spread")
    clearance = np.inf
    for (x, y), r in zip(xy, feet, strict=True):
        dx = np.maximum(0., np.maximum(bases[:, 0]-x, x-bases[:, 2]))
        dy = np.maximum(0., np.maximum(bases[:, 1]-y, y-bases[:, 3]))
        check(np.hypot(dx, dy).min() > r+.3, "basal spread hits older fixture")
        gap = np.min(np.hypot(patches[:, 0]-x, patches[:, 1]-y)-patches[:, 2]-r)
        check(gap > .05, f"root at ({x}, {y}) clears nearest patch by {gap:.4f} m")
        clearance = min(clearance, gap)
    _land(ground, hills, xy, crowns)
    view = _views(ground, xy, crowns)
    triangles = sum(stock[p["species"]]["stats"]["triangles"] for p in plants)
    print(f"{len(plants)} placed, {triangles:,} instanced triangles, {total.sum():.0f} basal sections")
    print(f"Minimum burial rim {1000*rim.min():.2f} mm, section {1000*foot.min():.2f} mm."
          f" Above grade, branch {1000*branch.min():.2f} mm, leaf {1000*leaf.min():.2f} mm")
    print(f"Clear of {len(patches):,} patch discs by {clearance:.3f} m minimum."
          f" View and path clearance {view:.3f} m")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True)
    parser.add_argument("--match", action="store_true", help="Verify the packed dale placements")
    args = parser.parse_args(sys.argv[1:])
    ground = holding_fields.apply(holding_routes.apply(Ground()))
    ground = holding_oven_ground.apply(ground, "common")
    ground = holding_manor_ground.apply(holding_green.apply(ground, ("E1",)))
    holding_loam.finish(ground)
    hills = holding_wolds.Hills(ground)
    data = json.loads(args.scene.read_bytes())
    patch = _pack(args.scene, data, hills)
    site = data["site"]
    prior = prior_barriers(site["barriers"])
    count = len(site["barriers"])-len(prior)
    if args.match:
        check(count == len(dale.NEAR)+len(dale.FAR), "missing late trunk records")
    old = site["plants"][:len(site["plants"])-count]
    boxes, plants = list(prior), list(old)
    dale.add(ground, hills, args.scene.parent, boxes, plants)
    check(prior_barriers(boxes) == prior and plants[:len(old)] == old, "changed prior plants")
    if args.match:
        check(plants == site["plants"] and boxes == site["barriers"], "mismatched packed dale")
    _bearing(args.scene, ground, hills, plants[len(old):], boxes[len(prior):], patch, prior)
    print("DALE PASS")


if __name__ == "__main__":
    main()
