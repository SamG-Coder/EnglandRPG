"""Static September field work and small plants on the east bank."""
import numpy as np

import holding_bank_plants
from holding_dale_relief import valley_axis, wear
from holding_field_patches import _Stock, _fit, _rosettes, _scatter, _sward
from holding_fields import gathering
from holding_routes import _noise


PREFIX = "Dale | "
# Variant count and placements per variant. Keep a thin open corridor at
# the lowest part of the valley. The largest group is dry grass on slopes.
GROUPS = (("Rush sprays", 2, 110), ("Sedge", 3, 118),
          ("Spent grass", 3, 104), ("Rough chalk", 4, 156))


def _pose(ground, xy, angle, size, span):
    x, y = xy.T
    gx = (ground.height(x+span, y)-ground.height(x-span, y))/(2.*span)
    gy = (ground.height(x, y+span)-ground.height(x, y-span))/(2.*span)
    return np.column_stack((x, y, ground.height(x, y), angle, size, gx, gy))


def _candidates(g, plants, wet, count, rng):
    # Scatter in irregular stands. Use related axes for the wet hollow and
    # the worn bank map, then resolve height at the exact terrain triangle.
    n = 22*count
    s = rng.uniform(-95., 93., n)
    if wet:
        axis = valley_axis(s)
        w = axis+rng.choice([-1., 1.], n)*rng.uniform(1.3, 6.7, n)
    else:
        w = rng.uniform(149., 220., n)
    x, y = (s+w)*.70710678, (s-w)*.70710678
    xy = np.column_stack((x, y))
    rows = _pose(g, xy, np.zeros(n), rng.uniform(.76, 1.28, n), .36)
    z, gx, gy = rows[:, 2], rows[:, 5], rows[:, 6]
    slope = np.hypot(gx, gy)
    free = (g.arable(x, y) < .001) & (g.cover(x, y) > .38)
    drift = _noise(s/7.2, w/5.1, 124)
    clumps = _noise(s/2.6+.21*drift, w/1.74, 160)
    if wet:
        free &= (z < -19.65) & (slope < .21)
    else:
        free &= (slope < .55) & (wear(s, w, z, slope, drift, clumps, 0., earth=True) < .17)
    roots = np.asarray([plant['root'][:2] for plant in plants]).reshape(-1, 2)
    for u, v in roots[(roots[:, 0] > 3.) & (roots[:, 1] < -16.)]:
        free &= (x-u)**2+(y-v)**2 > 2.15**2
    score = .46*clumps+.25*drift+.31*_noise(x/.84, y/.96, 159)+rng.uniform(-.12, .17, n)
    valid = np.flatnonzero(free)
    order = valid[np.argsort(-score[valid])]
    cells = np.floor(x[order]/.48)+2048*np.floor(y[order]/.48)
    picked = order[np.sort(np.unique(cells, return_index=True)[1])]
    rows[:, 3] = np.arctan2(gx, -gy)+rng.normal(0., .42, n)+rng.integers(0, 2, n)*np.pi
    return rows[picked]


def _growth(label, variant, seed):
    name = f"{PREFIX}{label} {variant+1:02d}"
    if label != "Rough chalk":
        stock = holding_bank_plants.prototype(label, variant, seed)
        stock.group.name = name
        stock.crowns.extend(stock.buds)
        return stock
    rng = np.random.default_rng(seed)
    stock = _Stock(name)
    _sward(stock, rng, _scatter(rng, 33), (.246, .36, .19, .28)[variant],
           (.37, .73, .59, .49)[variant], 11, False)
    _rosettes(stock, rng, _scatter(rng, 4), 1.07)
    return stock


def _stand(g, pairs, rows):
    from holding_yard_surface import STRAW
    from holding_yard_work import bundle

    # Each pair leans together just above the binding. Use the same tied
    # sheaves as the yard. Fit the feet to the crossfall of each crown.
    rng = np.random.default_rng(13680921+pairs)
    stock = _Stock(f"{PREFIX}Tied grain {pairs-2:02d}")
    stock.group.material = STRAW
    for j in range(pairs):
        along = j-.5*(pairs-1)
        for sign in (-1., 1.):
            foot = np.array([along*.37+rng.uniform(-.016, .016),
                             sign*rng.uniform(.263, .292), -.047])
            tip = np.array([along*.329+rng.normal(0., .015),
                            sign*.022, rng.uniform(1.06, 1.18)])
            start = len(stock.group.points)
            bundle(stock.group, foot, tip, len(stock.feet)*13+21, rng, stalks=16)
            body = stock.group.points[start]
            stock.feet.append(body[body[:, 2].argmin()][None])
            stock.crowns.append(body[body[:, 2].argmax()][None])
    along = np.array([p for _, p, _, n in rows if n == pairs])
    turn = np.array([a for _, _, a, n in rows if n == pairs])
    turn += np.pi*rng.integers(0, 2, len(turn))
    poses = _pose(g, along, turn, rng.uniform(.93, 1.085, len(turn)), .58)
    if np.min(g.cut(*along.T)) < .65:
        raise ValueError("Tied grain outside the harvested strips")
    return stock, poses


def add(g, plants, patches, audit=None):
    """The older, independently replayable distribution passes run first."""
    def place(stock, positions, count):
        rows = _fit(g, stock, positions, count)
        obj = stock.finish()
        if obj.name in patches or obj.name != stock.group.name:
            raise ValueError("Repeated dale object "+obj.name)
        if audit:
            audit(obj, stock, rows)
        patches[obj.name] = rows.tolist()

    rows = gathering(g)
    for pairs in (3, 4):
        stock, poses = _stand(g, pairs, rows)
        place(stock, poses, len(poses))
    total = 0
    for wet in (True, False):
        groups = GROUPS[:2] if wet else GROUPS[2:]
        count = sum(n*k for _, n, k in groups)
        sites = _candidates(g, plants, wet, count, np.random.default_rng(13680928+int(wet)))
        step = sum(n for _, n, _ in groups)
        i = 0
        for label, variants, amount in groups:
            for j in range(variants):
                stock = _growth(label, j, 13681109+i+32*int(wet))
                place(stock, sites[i::step], amount)
                i += 1
        total += count
    print("EAST DALE", len(rows), "stooks,", total, "patches", flush=True)
