"""Cropped sward between planted margins and worn ground.

The taller stocks stop at the wet shelf. Ordinary waysides leave the full
shoreline corridor clear. Sample that gap using the true bank, path width,
available root depth and local slope, including places where no path exists.
"""
import numpy as np

from holding_blades import fitted
from holding_eaves import MAX_PATCHES
from holding_local_growth import _Spacing, _obstacles, _paths
from holding_pasture import Habit, _fit, _prototype
from holding_pond_edge import _Shore
from holding_routes import WATER, _noise, _smooth


HABITS = (
    Habit("Fresh crowns", 3, 24, 4, (.287, .197), .091, .49, .22, .42),
    Habit("Broken runs", 3, 20, 4, (.262, .112), .073, .68, .32, .37, True),
    Habit("Tread fringe", 2, 13, 5, (.153, .093), .058, .71, .39, .21, True),
)
PREFIX = "Bank turf | "
COUNT = 1010


class _Sites:
    def __init__(self, g, barriers):
        rng = np.random.default_rng(13680423)
        shore = _Shore(g)
        n = 42000
        # Length weighting leaves the same opportunity on large and small
        # triangles. Avoid choosing the same projection at bends.
        length = np.linalg.norm(shore.delta, axis=1)
        i = rng.choice(len(length), size=n, p=length/length.sum())
        xy = shore.a[i]+rng.random((n, 1))*shore.delta[i]
        x, y = (xy+shore.uphill[i]*rng.uniform(.82, 5.12, (n, 1))).T
        z = g.height(x, y)
        cover = g.cover(x, y)
        floor, tread = _paths(g, x, y)
        free = np.minimum.reduce((floor, tread, _obstacles(x, y, barriers)[0]))
        use = (z > WATER+.36) & (z < WATER+3.6) & (cover > .23) & (free > .132)
        self.x, self.y, self.z, self.free = x[use], y[use], z[use], free[use]
        drift = _noise((x-y)/1.71, (x+y)/1.38, 231)
        runs = _noise(x/.47, y/.68, 348)
        colony = _smooth(-.58, .41, drift+.52*runs)
        path = _smooth(3.1, .55, tread)
        # Low groups survive close to wear. The fresh outer margin can
        # carry taller crowns. Leave windows into the soil in both bands.
        exposure = _smooth(.36, .94, z-WATER)*_smooth(3.6, 2.43, z-WATER)
        self.weight = (exposure*(.12+1.92*path)*(.08+colony**1.8)*cover)[use]
        self.wear = _smooth(1.58, .21, tread[use])
        self.space = _Spacing()

    def candidates(self, habit, radius, _zone, rng):
        scale = rng.uniform(.77, 1.16, len(self.x))
        priority = self.weight*(.35+self.wear if habit.laid else 1.-.69*self.wear)
        ids = np.flatnonzero((self.free > radius*scale+.016) & (priority > .001))
        k = ids[np.argsort(rng.exponential(size=len(ids))/priority[ids])]
        turn = rng.uniform(-np.pi, np.pi, len(k))
        return np.column_stack((self.x[k], self.y[k], self.z[k], turn, scale[k],
                                np.zeros((len(k), 2))))


def add(ground, barriers, patches, limit=COUNT):
    """Fit the same folded blades and contact tests used on inland pasture."""
    limit = min(limit, COUNT, MAX_PATCHES-sum(map(len, patches.values())))
    if limit <= 0:
        return 0
    sites = _Sites(ground, barriers)
    count = 0
    quota = 0.
    for i, habit in enumerate(HABITS):
        for j in range(habit.variants):
            seed = 13680722+i*47+j
            start = quota
            quota += limit*habit.fraction/habit.variants
            target = round(quota)-round(start)
            if not target:
                continue
            stock = _prototype(habit, j, seed)
            stock.group.name = f"{PREFIX}{habit.label} {j+1:02d}"
            rows = _fit(ground, sites, stock, habit, None, np.random.default_rng(seed+113), target)
            if not rows:
                continue
            obj = fitted(ground, stock, rows).finish()
            if obj.name != stock.group.name or obj.name in patches:
                raise ValueError("Repeated bank turf template "+obj.name)
            patches[obj.name] = np.asarray(rows).tolist()
            count += len(rows)
    print("Bank turf", count, "placements", flush=True)
    return count
