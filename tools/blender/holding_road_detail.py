"""Small, physically seated chalk and grazed tufts on cartways and paths."""
import numpy as np

from holding_ground import _noise, _smooth
from holding_yard_surface import EARTH, STONE, YardGroup

PREFIX = "Cartway | "
CHIPS = PREFIX+"Fractured chalk and clay"
TURF = PREFIX+"Cropped blades"
RADIUS = .030
HEIGHT = .065


def _stone(i, rng):
    from holding_relief import _chip

    xyz = _chip(0., 0., RADIUS, rng)
    mineral = i % 4 != 0
    family = STONE if mineral else EARTH
    base = np.array([.386, .345, .263] if mineral else [.148, .097, .052])
    face = np.array([.62, .763, .912, 1.])[:, None]*rng.uniform(.91, 1.09, xyz.shape[:2])
    colour = base*rng.uniform(.79, 1.18)*face[..., None]
    group = YardGroup(f"{CHIPS} {i+1:02d}", family)
    group.grid(xyz, colour, .013, .794, around=True, caps=True, cap_material=family)
    return group, xyz[0], xyz[-1]


def _tuft(i, rng, dry):
    from holding_local_plants import Patch
    from holding_short_turf import _leaves

    stock = Patch("Cropped blades", i)
    stock.group.name = f"{TURF} {i+1:02d}"
    _leaves(stock, rng, np.zeros((1, 3)), np.array([.25]), 7+i%3, HEIGHT, .51, dry)
    return stock.group, np.concatenate(stock.feet), np.concatenate(stock.crowns)


def _lanes(g):
    # Existing detailed scatter covers the West Row entrance. Stop at the
    # dam, short of the water. Leave the narrower church paths to their
    # separate gate and threshold pass.
    yield g.road, 28., g.road.length-3., 1., 701
    if hasattr(g, "green"):
        for key, road in g.green.roads.items():
            start = 12. if key in ("1B", "4") else 3.
            end = 12. if key in ("2B", "3") else 3.
            seed = {"1B": 713, "1C": 724, "2B": 735, "4": 746, "link": 757, "3": 768}[key]
            yield road, start, road.length-end, .60 if key == "3" else 1., seed
    if hasattr(g, "manor_ways"):
        line = g.manor_ways["track"]
        yield line, 4., line.length-9., .96, 779


def _sites(line, s, d):
    x, y, _ = line.at(s)
    dx, dy = (np.interp(s, line.station, a) for a in line.tangent.T)
    return x-d*dy, y+d*dx, np.arctan2(dy, dx)


def _fragments(g, line, start, end, width, rng, spacing):
    # A few exposed chalk seams, not an even spray of gravel. Search the
    # finished surface rather than repeating the formula for the wheel line.
    n = round((end-start)*3.8*width)
    along = rng.uniform(start, end, n)
    cross = rng.uniform(-1.44, 1.44, n)*width
    x, y, _ = _sites(line, along, cross)
    lime = g._lookup(x, y, g.surface[:, 1])
    seam = _noise(x, y, 1.84, 196)+.36*_noise(x, y, .52, 197)
    exposed = _smooth(.105, .213, lime)
    keep = rng.random(n) < (.13+.75*exposed)*_smooth(-.91, .64, seam)
    parent = np.repeat(np.flatnonzero(keep), rng.integers(2, 6, keep.sum()))
    size = rng.uniform(.021, .061, n)
    radius = size[parent]*rng.uniform(.36, 1., len(parent))
    s = along[parent]+rng.normal(0., .175, len(parent))
    d = cross[parent]+rng.normal(0., .091, len(parent))
    x, y, heading = _sites(line, s, d)
    available = g._lookup(x, y, g.sward) < .34
    valid = [i for i in np.flatnonzero(available)
             if spacing.accept(x[i], y[i], 1.17*radius[i])]
    return np.column_stack((x, y, heading, radius))[valid]


def _shoots(g, line, start, end, width, rng, spacing):
    # Sparse, very short survivors between the wheel beds. The longer
    # shoots lean in from a soft bank, rooted only in the swept turf mask.
    n = round((end-start)*9.8)
    s = rng.uniform(start, end, n)
    verge = rng.random(n) < .66
    d = rng.uniform(-.37, .37, n)
    d[verge] = rng.choice((-1., 1.), verge.sum())*rng.uniform(1.18, 1.78, verge.sum())
    x, y, _ = _sites(line, s, d*width)
    turf = g._lookup(x, y, g.sward)
    cover = g.cover(x, y)
    keep = (turf > .32) & (rng.random(n) < .23+.69*turf)
    # Each tuft sits on a triangle at its own height. The shared folded
    # blade builder varies the angle, curl, bend and dryness within it.
    height = (.037+.021*turf+.041*cover)*rng.uniform(.75, 1.23, n)
    dry = np.clip(.53+.27*_noise(x, y, 2.3, 83)+.15*_noise(x, y, .26, 74), .14, .91)
    good = [i for i in np.flatnonzero(keep) if spacing.accept(x[i], y[i], .039)]
    return np.column_stack((x, y, height, dry))[good]


def _place(g, patches, stock, x, y, yaw, scale, max_height):
    from holding_relief import fit

    group, feet, crowns = stock
    rows = fit(g, x, y, yaw, scale, feet, crowns, max_height=max_height)
    if len(rows):
        obj = group.object()
        if obj.name != group.name or obj.name in patches:
            raise ValueError('Repeated cartway template '+group.name)
        patches[obj.name] = rows.tolist()
    return len(rows)


def add(g, patches):
    """Reuse the same small set of meshes for primary, shadow and bounce rays."""
    from holding_local_growth import _Spacing

    space = _Spacing(.18)
    chips, tufts = [], []
    for line, start, end, width, seed in _lanes(g):
        rng = np.random.default_rng(seed)
        chips.append(_fragments(g, line, start, end, width, rng, space))
        tufts.append(_shoots(g, line, start, end, width, rng, space))

    rng = np.random.default_rng(526391)
    fragments = shoots = 0
    for i, part in enumerate(np.array_split(rng.permutation(np.concatenate(chips)), 24)):
        if len(part):
            x, y, angle, radius = part.T
            yaw = angle+rng.uniform(-np.pi, np.pi, len(part))
            fragments += _place(g, patches, _stone(i, rng), x, y, yaw, radius/RADIUS, .019)
    # Bin by local dryness, independently of the order of the roads.
    roots = np.concatenate(tufts)
    for i, part in enumerate(np.array_split(roots[np.argsort(roots[:, 3], kind='stable')], 24)):
        if len(part):
            x, y, height, dry = part.T
            yaw = rng.uniform(-np.pi, np.pi, len(part))
            stock = _tuft(i, rng, np.median(dry))
            shoots += _place(g, patches, stock, x, y, yaw, height/HEIGHT, .14)
    print('CARTWAY', fragments, 'fragments,', shoots, 'tufts')
    return fragments, shoots
