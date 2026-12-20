"""September woodland trial on the surveyed outer Wolds.

Run with a current TreeGen export, for example
    python tools/holding_forest.py out/holding_world --output out/forest

Dyer, W1 p. 318 discusses a limited, perhaps coppiced, supply of wood.
The 1436 extent supplies neither positions nor an area for 1368. See
docs/history/place.md, docs/engineering/holding/{hills,dale}.md. These
cohorts, their species, density, sizes and positions are visual trials.
The less heavily stocked draw is always a prefix of the same population.
"""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent / "blender"))
from holding_dale import FAR
from holding_ground import Ground, _noise
from holding_litter import _bark
from holding_wolds import Hills


SEED = 136809
MAX_STEMS = 15_000
# Existing stock IDs, biological labels in tools/holding_trees.mjs, size
# bounds around the original stock. Scale is a proxy for habit, not age.
STOCK = {
    "hazel": ("Common Hazel", .77, 1.27),
    "thorn": ("Common Hawthorn", .76, 1.22),
    "thorn-open": ("Common Hawthorn", .81, 1.20),
    "thicket": ("Common Hawthorn", .77, 1.19),
    "sloe": ("Blackthorn", .72, 1.19),
    "elder-old": ("Black Elder", .77, 1.11),
    "rowan": ("European Rowan", .78, 1.17),
    "oak": ("English Oak", .74, 1.18),
}


def _stock(directory):
    folder = Path(directory) / "trees"
    rows = json.loads((folder / "species.json").read_bytes())["plants"]
    bounds, feet = {}, {}
    for row in rows:
        key = row["id"]
        if key not in STOCK:
            continue
        if key in bounds or row["recipe"]["species"] != STOCK[key][0]:
            raise ValueError("TreeGen recipe changed or duplicated: " + key)
        b = row["bounds"]
        size = np.asarray([b["min"], b["max"]], dtype=float)
        if (size.shape != (2, 3) or not np.isfinite(size).all() or
                not np.all((size[1] - size[0] > 1.) & (size[1] - size[0] < 30.))):
            raise ValueError("Invalid TreeGen dimensions: " + key)
        # TreeGen Y is vertical. Use a mean projected crown radius for
        # competition and keep a true root envelope for basal separation.
        radius = .25 * ((size[1]-size[0])[[0, 2]]).sum()
        bark = _bark(folder / (key + ".treegen"))
        rim = np.unique(bark[bark[:, 2] <= 1.e-5], axis=0)
        if not len(rim) or not np.isfinite(rim).all():
            raise ValueError("Missing basal ring: " + key)
        bounds[key] = (radius, np.hypot(*rim[:, :2].T).max(), size[1, 1])
        feet[key] = rim
    if set(bounds) != set(STOCK):
        raise ValueError("Missing stock: " + ", ".join(sorted(set(STOCK)-set(bounds))))
    return bounds, feet


class _Land:
    """Whole-cell veto, including all fine triangles of cut or fallow land."""
    def __init__(self, hills):
        self.h = hills
        # Both holding_wolds._finish and holding_outer._finish encode
        # cultivation as .008 + .003 * use. Exclude the whole cell at
        # 0.2% or above, including under the heads of the worked strips.
        worked = hills.surface[:, 3] > .008006
        bad = (hills.index < 0) | worked[hills.index]
        block = bad[:-1, :-1] | bad[1:, :-1] | bad[:-1, 1:] | bad[1:, 1:]
        offset, count, faces = hills.refined
        used = count > 0
        if np.any(used):
            crop = np.any(worked[faces], axis=1)
            summed = np.r_[0, np.cumsum(crop)]
            start = offset[used]
            block[used] |= summed[start] != summed[start + count[used]]
        # One extra complete coarse cell for plough turns and overhang.
        self.clear = ~np.any(np.lib.stride_tricks.sliding_window_view(
            np.pad(block, 1, constant_values=True), (3, 3)), axis=(-1, -2))
        self.ry, self.rx = np.gradient(hills.planning.astype(float), hills.y, hills.x)
        self.slope = np.hypot(self.rx, self.ry)
        self.hollow = np.gradient(self.rx, hills.x, axis=1) + np.gradient(self.ry, hills.y, axis=0)
        rim = hills.xyz[hills.seam, :2]
        self.lo, self.hi = rim.min(axis=0), rim.max(axis=0)

    def parcels(self, x, y):
        i = np.searchsorted(self.h.x, x)-1
        j = np.searchsorted(self.h.y, y)-1
        if (i.min() < 0 or j.min() < 0 or i.max() >= self.clear.shape[1]
                or j.max() >= self.clear.shape[0]):
            raise ValueError("Candidate outside measured survey")
        dx = np.maximum(self.lo[0]-x, x-self.hi[0])
        dy = np.maximum(self.lo[1]-y, y-self.hi[1])
        gap = np.hypot(np.maximum(0., dx), np.maximum(0., dy))
        # All authored roads, water and buildings lie inside the protected
        # survey. Leave a broken stretch of open grazing beyond.
        usable = self.clear[j, i] & (gap > 52.+27.*_noise(x, y, 107., 32))
        usable &= (np.hypot(x, y) < 2640.) & (self.slope[j, i] < .32)
        return usable, j, i


def _sites(land, rng):
    """Irregular patches along contours, with open gaps on exposed shoulders."""
    x, y = rng.uniform(-2470., 2470., (2, 9000))
    valid, j, i = land.parcels(x, y)
    # Prefer concave, sheltered breaks on slopes over horizontal plateau
    # or steep chalk faces. Do not project a modern stream or hedge line.
    slope = land.slope[j, i]
    hollow = np.clip(land.hollow[j, i]*145., -.7, .7)
    weight = .44 + .28*_noise(x, y, 330., 77) + .36*hollow
    weight *= .15 + .85*np.exp(-((slope-.121)/.10)**2)
    valid &= rng.random(x.size) < weight
    keep = []
    for k in np.flatnonzero(valid):
        if all((x[k]-x[n])**2+(y[k]-y[n])**2 > 109.**2 for n in keep):
            keep.append(k)
            if len(keep) == 180:
                break
    if len(keep) < 100:
        raise ValueError("Too few unworked draws on this terrain")
    ix = j[keep], i[keep]
    a = np.arctan2(land.ry[ix], land.rx[ix]) + np.pi*.5
    return x[keep], y[keep], a+rng.normal(0., .27, len(keep))


def _candidates(land, seed):
    """Generate the same proposals independent of the requested draw size."""
    rng = np.random.Generator(np.random.PCG64(seed))
    x0, y0, turn = _sites(land, rng)
    n = len(x0)
    # A few loose standards and small thickets, with denser hazel cohorts
    # elsewhere. Separate little age groups within a larger patch instead
    # of thinning an evenly seeded plantation.
    width = rng.uniform(32., 84., n)
    narrow = width*rng.uniform(.22, .64, n)
    age = rng.uniform(-.24, .20, n)
    open_side = rng.uniform(-.38, .29, n)
    span = 5
    ax = rng.uniform(-.9, .9, (span, n))
    ay = rng.uniform(-.8, .8, (span, n))
    ax[0], ay[0] = 0., 0.
    # Cycle little groups of eight across every stand before filling in.
    # Small and large trials thus share whole groups and the same turns.
    m = 64
    patch = np.broadcast_to(np.arange(n)[None, :, None], (m, n, 8)).ravel()
    sub = np.repeat(np.arange(m) % span, n*8)
    a, b, noise, spread, habit, yaw = rng.random((6, len(patch)))
    u = ax[sub, patch]+(.24+.77*spread)*(2.*a-1.)
    v = ay[sub, patch]+(.31+.83*spread)*(2.*b-1.)
    dx = width[patch]*u
    dy = narrow[patch]*v
    cs, sn = np.cos(turn[patch]), np.sin(turn[patch])
    x, y = (np.round(t, 3) for t in (x0[patch]+cs*dx-sn*dy, y0[patch]+sn*dx+cs*dy))
    clear, _, _ = land.parcels(x, y)
    edge = .54*np.hypot(u, v) + .32*_noise(x, y, 22., 83) + open_side[patch]
    # A few larger, uneven gaps let sunlight reach the shorter patches.
    clear &= (edge < 1.02) & (_noise(x, y, 38., 58) < .53)
    protected = np.array([.56, .62, .65, .69, .74, .83, .962])
    exposed = np.array([.09, .31, .50, .67, .91, .94, .985])
    key = np.where(edge < .38, np.searchsorted(protected, habit), np.searchsorted(exposed, habit))
    size = np.clip(.17+.70*noise + age[patch] - .11*edge, 0., 1.)
    keys = tuple(STOCK)
    for k in np.flatnonzero(clear):
        name = keys[key[k]]
        _, lo, hi = STOCK[name]
        yield (name, float(x[k]), float(y[k]), round(float((2.*yaw[k]-1.)*np.pi), 6),
               round(float(lo+(hi-lo)*size[k]), 5))


class _Spacing:
    """Allow some crown overlap. Basal rings and stems always clear."""
    step = 14.

    def __init__(self, bounds):
        self.cells = defaultdict(list)
        self.bounds = bounds
        self.largest = 0.

    def accept(self, species, x, y, size, reserve=False):
        crown, foot, _ = self.bounds[species]
        # Mature trees need more space than a group of stools. Each
        # participant contributes its own clearance to the pair.
        radius = size*max(foot+.42, crown*(.78 if species in ("oak", "rowan") else .61))
        i, j = math.floor(x/self.step), math.floor(y/self.step)
        if not reserve:
            pad = math.ceil((radius+self.largest)/self.step)
            for u in range(i-pad, i+pad+1):
                for v in range(j-pad, j+pad+1):
                    for a, b, r in self.cells.get((u, v), ()):
                        if (a-x)**2+(b-y)**2 < (r+radius)**2:
                            return False
        self.cells[i, j].append((x, y, radius))
        self.largest = max(self.largest, radius)
        return True


def _seat(hills, plants, feet):
    """Match holding_litter.seat's entire basal rim, with batched lookups."""
    groups = defaultdict(list)
    for p in plants:
        groups[p["species"]].append(p)
    for name, group in groups.items():
        rim = feet[name]
        u, v, w = rim.T
        batch = max(1, 65000//len(rim))
        for k in range(0, len(group), batch):
            rows = group[k:k+batch]
            # Quantise the transform before probing the mesh. The native
            # application receives f32 coordinates, radians and scale.
            xyas = [[*r["root"][:2], r["angle"], r["scale"]] for r in rows]
            x, y, a, s = np.asarray(xyas, dtype="f").astype(float).T[:, :, None]
            cs, sn = s*np.cos(a), s*np.sin(a)
            px, py = x+cs*u-sn*v, y+sn*u+cs*v
            grade = hills.height(px, py)
            z = np.min(grade-s*w, axis=1)-.012
            if not np.isfinite(z).all():
                raise ValueError("Non-finite seat in measured ground")
            for row, h in zip(rows, z):
                row["root"][2] = round(float(h), 6)


def generate(hills, directory, count=1500, seed=SEED):
    """Return a list of native Plant records. Never modify the caller's site.

    Call only after the standard dale pass. The entire inner study and
    the current outlying dale planting are reserved in both entry paths.
    """
    if (type(count) is not int or not 0 <= count <= MAX_STEMS or
            type(seed) is not int or not 0 <= seed < 2**32):
        raise ValueError("Expected 0..15000 trees and a uint32 seed")
    if count == 0:
        return []
    bounds, feet = _stock(directory)
    space = _Spacing(bounds)
    for name, x, y, _, size in FAR:
        # The existing outlying plants include an experimental young elm.
        # Reserve extra space for it without introducing that species here.
        space.accept(name if name in STOCK else "oak", x, y, size, reserve=True)
    plants = []
    for name, x, y, a, size in _candidates(_Land(hills), seed):
        if space.accept(name, x, y, size):
            plants.append(dict(species=name, root=[x, y, None], angle=a, scale=size))
            if len(plants) == count:
                break
    if len(plants) < count:
        raise ValueError(f"Only {len(plants)} eligible stems for this layout")
    _seat(hills, plants, feet)
    return plants


def diagnostics(hills, directory, plants):
    """Keep review information separate from strict native Plant records."""
    stock, _ = _stock(directory)
    x, y, z = np.array([p["root"] for p in plants]).T
    distance = np.hypot(x, y)
    surface = hills.height(x, y)
    crowns = np.array([np.asarray(stock[p["species"]])*p["scale"] for p in plants])
    tops = z+crowns[:, 2]
    def extent(v):
        return np.round(np.percentile(v, [0, 50, 100]), 4).tolist()
    return dict(stems=len(plants), stock=dict(Counter(p["species"] for p in plants)),
                range_m=extent(distance), past_1500=int((distance > 1500.).sum()),
                above_ground_m=extent(tops-surface), canopy_z_m=extent(tops),
                root_depth_m=extent(surface-z), projected_crown_sum_ha=round(
                    float(np.pi*np.sum(crowns[:, 0]**2)/10000.), 4))


def reference_hills():
    """Reproduce the graded seam and the packed outer terrain on the CPU."""
    import holding_fields
    import holding_green
    import holding_loam
    import holding_manor_ground
    import holding_oven_ground
    import holding_routes
    # Coarsening the unused village interior leaves the outer ring and
    # the 372 seam indices in the same positions as the default export.
    g = holding_fields.apply(holding_routes.apply(Ground(detail=2)))
    g = holding_oven_ground.apply(g, "common")
    g = holding_manor_ground.apply(holding_green.apply(g, sites=("E1",)))
    holding_loam.finish(g)
    return Hills(g)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing trees/species.json")
    parser.add_argument("--output", type=Path, default=Path("out/forest"))
    parser.add_argument("--counts", type=int, nargs="+", default=[1500, MAX_STEMS])
    parser.add_argument("--seed", type=int, default=SEED)
    args = parser.parse_args()
    if min(args.counts) < 1 or max(args.counts) > MAX_STEMS:
        parser.error("choose 1..15000 trees")
    hills = reference_hills()
    plants = generate(hills, args.directory, max(args.counts), args.seed)
    args.output.mkdir(parents=True, exist_ok=True)
    review = dict(seed=args.seed, quantiles=["minimum", "median", "maximum"], draws={})
    for n in sorted(set(args.counts)):
        rows = plants[:n]
        file = args.output/f"forest{n}.json"
        file.write_text(json.dumps(rows, separators=(",", ":"), allow_nan=False)+"\n", encoding="utf8")
        result = review["draws"][n] = diagnostics(hills, args.directory, rows)
        print(file, result, flush=True)
    (args.output/"diagnostics.json").write_text(
        json.dumps(review, indent=2, allow_nan=False)+"\n", encoding="utf8")


if __name__ == "__main__":
    main()
