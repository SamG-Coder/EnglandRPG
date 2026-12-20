"""Small patches of rounded gravel resting in the actual shallows.

Stone, silt and reflection remain separate surfaces. Each placement must
bury every rim and expose part of every crown, even after draping the patch
on the local slope. No view-specific placement or baked water colour.
"""
import numpy as np

from holding_eaves import MAX_PATCHES
from holding_field_patches import _clearance
from holding_local_growth import _Spacing
from holding_pasture import _tilt
from holding_pond_edge import _Shore
from holding_routes import WATER, _noise, _smooth
from holding_yard_surface import STONE, YardGroup


PREFIX = "Shoal | Worn gravel "
COUNT = 400
VARIANTS = 8
PIECES = 9
SIDE = 9


def _patch(index, rng):
    """Rolled chips with a biased crest, asymmetric sides and buried heels."""
    group = YardGroup(f"{PREFIX}{index+1:02d}", STONE)
    u, v = np.meshgrid(*[np.linspace(-1., 1., SIDE)]*2)
    x, y = u*np.sqrt(1.-.46*v*v), v*np.sqrt(1.-.46*u*u)
    mantle = _smooth(1., .53, x*x+y*y)
    discs = _Spacing()
    for k in range(PIECES):
        radius = rng.uniform(.051, .072) if k < 2 else rng.uniform(.025, .049)
        for trial in range(448):
            centre = rng.uniform(-.216, .216, 2)
            if trial and trial % 64 == 0:
                radius = max(.021, .89*radius)
            if np.linalg.norm(centre) < .221 and discs.accept(*centre, 1.12*radius):
                break
        else:
            raise ValueError("Could not seat a gravel patch")
        angle = rng.uniform(-np.pi, np.pi)
        axis = np.array([np.cos(angle), np.sin(angle)])
        width = rng.uniform(.55, .90)
        along = x*(.93+rng.uniform(-.082, .082)*y)
        across = y*width+rng.uniform(-.11, .11)*(1.-x*x)
        xy = centre+radius*(along[..., None]*axis+across[..., None]*[-axis[1], axis[0]])
        # A steep heel can enter the bed while the worn crown stays shallow.
        crest = max(.014, radius*rng.uniform(.36, .65))
        profile = 1.-.205*x*x-.179*y*y+rng.uniform(-.218, .218)*x
        profile += .046*np.sin(5.*x+3.*y+angle)+rng.uniform(-.037, .037, x.shape)
        z = -.019+(crest*profile+.019)*mantle
        xyz = np.dstack((xy, z))
        shade = rng.uniform(.06, .265)
        tint = np.array([1., rng.uniform(.71, .92), rng.uniform(.47, .72)])
        rgb = shade*tint*(1.+.062*np.sin(5.*u-1.5*v+angle))[..., None]
        group.grid(xyz, rgb, .016, rng.uniform(.50, .68), uv=xy)
    return group


def _candidates(g, rng):
    shore = _Shore(g)
    n = 36000
    i = rng.choice(len(shore.a), n, p=shore.choice)
    edge = shore.a[i]+shore.delta[i]*rng.random((n, 1))
    x, y = (edge-shore.uphill[i]*rng.uniform(.12, 2.6, (n, 1))).T
    z = g.height(x, y)
    depth = WATER-z
    gravel = _noise(x/1.09, y/.73, 268)+.47*_noise(x/.45, y/.37, 45)
    weight = _smooth(.07, .19, depth)*_smooth(.71, .31, depth)
    weight *= .083+_smooth(-.39, .54, gravel)
    # Keep the length-weighted, accessible-bank distribution of the draw.
    ids = np.flatnonzero(weight > .001)
    order = ids[np.argsort(rng.exponential(size=len(ids))/weight[ids])]
    rows = np.column_stack((x, y, z, rng.uniform(-np.pi, np.pi, n),
                            rng.uniform(.77, 1.21, n), np.zeros((n, 2))))
    return rows[order]


def _fit(g, points, rows, space, wanted):
    p = points.reshape(PIECES, SIDE, SIDE, 3)
    rim = np.ones((SIDE, SIDE), bool)
    rim[1:-1, 1:-1] = False
    border = p[:, rim].reshape(-1, 3)
    centres = p[:, SIDE//2, SIDE//2]
    radius = np.linalg.norm(border[:, :2], axis=1).max()
    accepted = []
    for i in range(0, len(rows), 80):
        block = rows[i:i+80].copy()
        _tilt(g, block, centres[:, :2].T)
        high = np.minimum(.016, -.004-_clearance(g, block, border).max(1))
        low = np.maximum(-.016, .005-_clearance(g, block, centres).min(1))
        block[:, 2] += np.clip(0., low, high)
        # Bound the uppermost point after applying scale and slope.
        grade = np.hypot(block[:, 5], block[:, 6])
        highest = block[:, 2]+block[:, 4]*(p[..., 2].max()+radius*grade)
        for row in block[(low <= high) & (highest < WATER-.019) & (grade < .86)]:
            if space.accept(*row[:2], radius*row[4]):
                accepted.append(row)
                if len(accepted) == wanted:
                    return accepted
    return accepted


def add(g, patches, limit=COUNT):
    limit = min(limit, COUNT, MAX_PATCHES-sum(map(len, patches.values())))
    if limit <= 0:
        return 0
    rng = np.random.default_rng(13680615)
    # Radius bound is (.221 m + 1.12 × .072 m) × 1.21 < .37 m.
    rows, space = _candidates(g, rng), _Spacing(cell=.76)
    placed = 0
    for i in range(min(VARIANTS, limit)):
        group = _patch(i, rng)
        target = (limit+VARIANTS-1-i)//VARIANTS
        fits = _fit(g, np.concatenate(group.points), rows[i::VARIANTS], space, target)
        if not fits:
            continue
        obj = group.object()
        if obj.name != group.name or obj.name in patches:
            raise ValueError("Repeated gravel template "+obj.name)
        patches[obj.name] = np.asarray(fits).tolist()
        placed += len(fits)
    print("Shallows", placed*PIECES, "submerged stones", flush=True)
    return placed
