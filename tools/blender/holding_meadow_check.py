"""Certify all-direction meadow wind on a full packed Wharram Percy scene."""
from argparse import ArgumentParser
import json
from pathlib import Path
import re
import sys

from mathutils.bvhtree import BVHTree
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import holding_banks as banks
import holding_eaves as eaves
import holding_fields
import holding_grazing as grazing
import holding_green
from holding_ground import Ground
import holding_local_growth as wayside
import holding_manor_ground
import holding_oven_ground
import holding_pasture as pasture
import holding_routes as routes
from holding_yard_check import check


# Each kind is stressed by so much more than it ever bends, in any direction. It
# is what the first check had over the largest value.
SPARE = .085/.078
MOST = .100  # horizontal metres per metre of local height
RESERVE = .002
# Stones and loose straw, and what lies flat.
RIGID = {"Wayside | Chalk", "Eaves | Sill straw", "Shoal | Worn gravel",
         "Dale | Rough chalk", "Dale | Tied grain",
         "Cartway | Fractured chalk and clay", "Cartway | Cropped blades"}


# These stand right on the ground and have no root below it. Nothing here can
# judge them.
ROOTLESS = "Chalk grassland | "


def _eligibility(table):
    """Read the native match arms, failing closed if the table changes form."""
    source = Path(__file__).resolve().parents[2] / "src/accel/meadow.rs"
    match = re.search(r"match\s+kind\s*\{([^{}]+)\}", source.read_text(encoding="utf-8"))
    check(match, "Cannot locate native compliance table")
    names = {}
    default = None
    for arm in match[1].strip().rstrip(",").split(","):
        choices, value = arm.split("=>")
        limit = float(value)
        if choices.strip() == "_":
            default = limit
            continue
        check(0. < limit <= MOST, f"Wind exceeds certified range for {choices.strip()}")
        kinds = re.findall(r'"([^"]+)"', choices)
        check(kinds and re.fullmatch(r'\s*"[^"]+"(?:\s*\|\s*"[^"]+")*\s*', choices),
              "Unexpected native name pattern")
        check(not names.keys() & set(kinds), "Repeated compliance arm")
        names.update(dict.fromkeys(kinds, SPARE*limit))
    check(default == 0. and not names.keys() & RIGID, "Rigid mesh selected for sway")
    check(all(re.fullmatch(r".+ [0-9]{2}", name) for name in table), "Bad patch suffix")
    kinds = {name[:-3] for name in table}
    known = names.keys() | RIGID
    check(kinds == known, f"Unreviewed or missing patch types {kinds ^ known}")
    moving = {name: (rows, names[name[:-3]]) for name, rows in table.items() if name[:-3] in names}
    print("Not judged, for they have no roots:", *sorted(name for name in moving if name.startswith(ROOTLESS)))
    moving = {name: it for name, it in moving.items() if not name.startswith(ROOTLESS)}
    still = sum(len(rows) for name, rows in table.items() if name not in moving)
    print(f"{len(names)} moving types, {len(moving)} meshes, {still:,} stationary instances")
    return moving


def _scene(path):
    data = json.loads(path.read_bytes())
    n, count = data["vertices"], data["triangles"]
    file = path.with_suffix(".bin")
    check(file.stat().st_size == 64*n+12*count, "Packed scene size mismatch")
    vertices = np.memmap(file, "<f4", "r", 0, (n, 16))
    faces = np.memmap(file, "<u4", "r", 64*n, (count, 3))
    table = data["site"]["patches"]
    required = set(table) | {Ground.mesh_name}
    meshes = {}
    offset = 0
    for part in data["parts"]:
        name = part["name"]
        f = faces[offset:offset+part["triangles"]]
        offset += len(f)
        if name in required:
            check(name not in meshes and part.get("motion") is None and len(f),
                  "Missing, nonstatic or repeated geometry for "+name)
            lo, hi = int(f.min()), int(f.max())
            check(hi < n, "Invalid vertex index")
            meshes[name] = vertices[lo:hi+1, :3], (f-lo).astype("i4")
    check(offset == count and meshes.keys() == required, "Incomplete packed geometry")
    return _eligibility(table), meshes, data["site"]["barriers"]


def _ground(mesh):
    """Recover the adaptive cell index, then use the actual packed elevations."""
    g = holding_fields.apply(routes.apply(Ground()))
    g = holding_oven_ground.apply(g, "common")
    g = holding_manor_ground.apply(holding_green.apply(g, ("E1",)))
    v, f = mesh
    inner = v[:len(g.xyz)]
    check(np.array_equal(g.xyz[:, :2], inner[:, :2]) and
          np.array_equal(g.triangles, f[:len(g.triangles)]), "Unrecognized terrain topology")
    g.xyz = inner.astype(float)
    # Ring.lookup interpolates each transition fan's centre along its AC
    # diagonal. Bound the possible interpolation error on the packed faces. The
    # outermost ring follows the country beyond and is far off there.
    z = g.xyz[:, 2]
    fans = np.vstack([np.column_stack((g.xyz[np.asarray(r.centre).ravel(), :2],
                                       np.ravel(abs(z[r.centre]-z[r.diagonal].mean(1)))))
                      for r in g.levels])
    far = fans[:, 2] > 1e-4
    error = fans[~far, 2].max(initial=0.)
    print(f"Packed {len(g.triangles):,} inner faces, fan error ≤ {error*1000:.5f} mm, "
          f"{far.sum()} fans farther off", flush=True)
    return g, _Fans(error, fans[far])


class _Fans:
    """By how much the ground may be misread where a plant stands."""

    reach = 32.  # metres, more than the widest fan

    def __init__(self, most, far):
        self.most, self.far = most, far

    def at(self, x, y):
        error = np.full(len(x), self.most)
        for a, b, off in self.far:
            near = (abs(x-a) < self.reach) & (abs(y-b) < self.reach)
            error[near] = np.maximum(error[near], off)
        return error


class _Slopes:
    """Bound every gradient on a swept disc, including across triangle edges."""

    cell = .5
    halo = .125

    def __init__(self, g):
        self.low = g.xyz[:, :2].min(0)
        self.high = g.xyz[:, :2].max(0)
        self.origin = self.low-1.
        self.width, height = np.ceil((self.high+1.-self.origin)/self.cell).astype(int)
        self.bounds = np.full((self.width*height, 4), -np.inf)
        for start in range(0, len(g.triangles), 131072):
            tri = g.xyz[g.triangles[start:start+131072]]
            normal = np.cross(tri[:, 1]-tri[:, 0], tri[:, 2]-tri[:, 0])
            check((normal[:, 2] > 0.).all(), "Overhang or degenerate soil triangle")
            slope = -normal[:, :2]/normal[:, 2:]
            lower = ((tri[:, :, :2].min(1)-self.origin-self.halo)/self.cell).astype("i4")
            upper = ((tri[:, :, :2].max(1)-self.origin+self.halo)/self.cell).astype("i4")
            # Enter each triangle in every bin touched by its padded XY box.
            first = lower[:, 0]+self.width*lower[:, 1]
            nx, ny = (upper-lower+1).T
            counts = nx*ny
            ids = np.repeat(np.arange(len(counts), dtype="i4"), counts)
            index = np.arange(len(ids))-(np.cumsum(counts)-counts)[ids]
            bins = first[ids]+index % nx[ids]+self.width*(index // nx[ids])
            np.maximum.at(self.bounds, bins, np.column_stack((slope, -slope))[ids])

    def loss(self, x, y, gx, gy, reach):
        check(reach.max() <= self.halo and
              min(x.min()-self.low[0], y.min()-self.low[1],
                  self.high[0]-x.max(), self.high[1]-y.max()) > self.halo,
              "Sway exceeds indexed terrain or search collar")
        i = ((x-self.origin[0])/self.cell).astype("i4")
        j = ((y-self.origin[1])/self.cell).astype("i4")
        bounds = self.bounds[i+self.width*j]
        # The moving point follows the planted tangent. Integrating along
        # any horizontal path of length r costs at most r * max|slope-g|.
        dx = np.maximum(bounds[..., 0]-gx, bounds[..., 2]+gx)
        dy = np.maximum(bounds[..., 1]-gy, bounds[..., 3]+gy)
        return reach*np.hypot(dx, dy)


def _markers(name, mesh):
    """Recover grid sections in append order, collapsing adjacent UV splits."""
    points, faces = mesh
    keep = np.r_[True, (points[1:] != points[:-1]).any(1)]
    f = np.cumsum(keep, dtype="i4")[faces]-1
    v = points[keep].astype(float)
    changes = np.zeros(len(v), "i4")
    np.add.at(changes, f.min(1), 1)
    np.add.at(changes, f.max(1), -1)
    ends = np.flatnonzero(changes.cumsum() == 0)+1
    feet, tips = [], []
    for i, j in zip(np.r_[0, ends[:-1]], ends):
        section = v[i:j]
        feet.append(section[section[:, 2].argmin()])
        tips.append(section[section[:, 2].argmax()])
    feet = np.asarray(feet)
    rooted = feet[:, 2] < -.001
    check(rooted.any() and np.isfinite(v).all(), "Invalid rooted mesh "+name)
    if not rooted.all():
        # A single invertible shear preserves the existing intersections.
        tree = BVHTree.FromPolygons(v.tolist(), f.tolist(), all_triangles=True, epsilon=0.)
        pairs = np.asarray(tree.overlap(tree), "i4").reshape(-1, 2)
        section = np.searchsorted(ends-1, f[:, 0])
        a, b = section[pairs].T
        a, b = a[a != b], b[a != b]
        connected = rooted.copy()
        while True:
            before = connected.copy()
            np.logical_or.at(connected, a, before[b])
            np.logical_or.at(connected, b, before[a])
            if np.array_equal(connected, before):
                break
        check(connected.all(), f"Detached parts in {name}")
    return v, feet[rooted], np.asarray(tips)


def _contact(name, rows, limit, feet, tips, ground, error, slopes):
    count = len(feet)
    u, v, h = np.vstack((feet, tips)).T
    soil = np.inf
    air = np.inf
    water = np.inf
    for start in range(0, len(rows), 256):
        x, y, z, yaw, scale, gx, gy = rows[start:start+256].T[:, :, None]
        c, s = scale*np.cos(yaw), scale*np.sin(yaw)
        dx, dy = c*u-s*v, s*u+c*v
        px, py = x+dx, y+dy
        pz = z+gx*dx+gy*dy+scale*h
        reach = limit*scale*abs(h)
        loss = slopes.loss(px, py, gx, gy, reach)
        gap = pz-ground.height(px, py)
        gap[:, :count] *= -1.
        certified = gap-loss-error.at(x[:, 0], y[:, 0])[:, None]
        check(np.min(certified) >= RESERVE, f"Soil contact unproven for {name} from row {start}")
        soil = min(soil, certified[:, :count].min())
        air = min(air, certified[:, count:].min())
        if name.startswith("Banks | "):
            above = pz[:, count:]-reach[:, count:]*np.hypot(gx, gy)-routes.WATER
            check(above.min() >= RESERVE, f"Water exposure unproven for {name}")
            water = min(water, above.min())
    return soil, air, water


def _room(g, boxes, groups, discs):
    """Full swept meshes against work strips, doors, barriers and roads."""
    x, y, radius, top = np.vstack(discs).T
    family = np.repeat(groups, [len(d) for d in discs])
    # _obstacles searches at least 1.78 m on all sides of a placement.
    check(radius.max()+RESERVE < 1.78, "Canopy exceeds local barrier search")
    obstacle, _ = wayside._obstacles(x, y, boxes)
    floor, tread = wayside._paths(g, x, y)
    route = np.full(len(x), np.inf)
    for line, width, _ in wayside._lines(g):
        a, b = line.xy.min(0)-4.
        c, d = line.xy.max(0)+4.
        near = (x >= a) & (x <= c) & (y >= b) & (y <= d)
        if near.any():
            distance = routes._distance(x[near], y[near], line.xy)
            route[near] = np.minimum(route[near], distance-width)
    room = np.minimum.reduce((obstacle, floor, tread, route))
    for key, clearance in (("Grazing", grazing.clearance), ("Pasture", pasture.clearance),
                           ("Banks", banks.clearance)):
        use = family == key
        options = {"rick": True} if key == "Pasture" else {}
        extra = clearance(g, boxes, x[use], y[use], **options)
        room[use] = np.minimum(room[use], extra)

    # The eaves reuse some Wayside prototypes. Release just the 14 mm
    # planting allowance at the jambs, keeping the masonry margin.
    west = (x >= -47.) & (x <= 24.) & (y >= -24.) & (y <= 46.)
    use = (family == "Eaves") | ((family == "Wayside") & west)
    room[use] = np.minimum(room[use], eaves._room(x[use], y[use], boxes)+.014)
    margins = [np.min(d-radius) for d in (obstacle, route, room)]
    check(min(margins) >= RESERVE, f"Sway approaches protected space at {margins}")
    print("Minimum swept margins in mm for barriers, treads, all reservations",
          np.round(np.array(margins)*1000, 3))

    use = family == "Banks"
    approach = min((routes._distance(x[use], y[use], line.xy)-radius[use]).min()
                   for line in (g.road, g.bank))
    check(approach > 1.15, "Bank plants overlap access to the pond")
    for distance, u, length, eye in banks._views(g, x[use], y[use]):
        # Bound each plant with a cylinder. Use the lowest ray height at
        # any possible intersection between its disc and the view segment.
        check(eye > routes.WATER, "View begins below water")
        lowest = eye-(eye-routes.WATER)*np.minimum((u+radius[use])/length, 1.)
        check(((distance > radius[use]) | (top[use] < lowest)).all(), "Obstructed water view")
    print(f"Bank vegetation ≥ {approach:.3f} m from the approach, all nine views clear")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--scene", type=Path, required=True, help="Full village with common oven")
    args = parser.parse_args(sys.argv[1:])
    moving, meshes, boxes = _scene(args.scene)
    ground, error = _ground(meshes.pop(Ground.mesh_name))
    slopes = _Slopes(ground)
    summary = {}
    groups, discs = [], []
    for name, (placements, limit) in moving.items():
        # The native reader stores f32 coefficients. Evaluate the geometry
        # from those rounded values with extra precision in the check.
        rows = np.asarray(placements, "f").astype(float)
        check(rows.ndim == 2 and rows.shape[1] == 7 and len(rows) and
              np.isfinite(rows).all() and np.all((rows[:, 4] >= .1) & (rows[:, 4] <= 4.)) and
              np.max(np.hypot(*rows[:, 5:].T)) <= 2., "Invalid transform for "+name)
        v, feet, tips = _markers(name, meshes[name])
        margins = _contact(name, rows, limit, feet, tips, ground, error, slopes)
        family = name.split(" | ")[0]
        counts, bounds = summary.setdefault(family, (np.zeros(4, int), np.full(3, np.inf)))
        counts += (1, len(rows), len(rows)*len(feet), len(rows)*len(tips))
        np.minimum(bounds, margins, out=bounds)
        # Maximise over each vertex's swept disc before taking the union.
        # This also bounds every triangle by convexity.
        radius = rows[:, 4]*np.max(np.hypot(*v[:, :2].T)+limit*abs(v[:, 2]))
        top = rows[:, 2]+rows[:, 4]*v[:, 2].max()+radius*np.hypot(*rows[:, 5:].T)
        groups.append(family)
        discs.append(np.column_stack((rows[:, :2], radius, top)))

    total = np.zeros(4, int)
    for family, (counts, bounds) in summary.items():
        total += counts
        water = f", {bounds[2]*1000:.3f} mm over water" if np.isfinite(bounds[2]) else ""
        print(f"{family}, {counts[0]} meshes, {counts[1]:,} placements, "
              f"certified burial {bounds[0]*1000:.3f} mm, exposure {bounds[1]*1000:.3f} mm{water}")
    _room(ground, boxes, groups, discs)
    print(f"MEADOW PASS at {LIMIT} lateral shear, {len(boxes):,} barriers, {total[0]} meshes, "
          f"{total[1]:,} placements, {total[2]:,} rooted and {total[3]:,} total sections")


if __name__ == "__main__":
    main()
