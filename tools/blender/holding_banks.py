"""Optional second growth around the pond in the September village.

Append to the native patch table after holding_pasture. The planted margin
remains in place. Upper shelves support seed-bearing grass. The lower and
wetter parts retain open mud between rush, sedge and brooklime.
"""
import numpy as np

import holding_bank_plants as plants
from holding_eaves import MAX_PATCHES
from holding_field_patches import _clearance
from holding_local_growth import _Spacing, _obstacles
from holding_margins import _clear
from holding_pasture import _tilt
from holding_routes import WATER, _SHORE, _noise, _shore_distance, _smooth
from holding_short_turf import Coverage


COUNT = sum(n for _, _, n in plants.GROUPS)
# Existing sections are ordered rows with a buried first ring.
EXISTING = {"Pond | sedge fans and bent tips": 21,
            "Pond | soft rush tufts and cut stems": 20,
            "Pond | bank grasses and grazed tufts": 15}
VIEWS = (((-65.5, -302.), (-46., -303.)),
         ((-67., -296.), (-54., -311.)),
         ((-64.8, -300.8), (-58., -297.7)))


def _existing():
    import bpy
    for obj in bpy.context.scene.objects:
        step = EXISTING.get(obj.name)
        if step:
            points = np.empty((len(obj.data.vertices), 3), "f")
            obj.data.vertices.foreach_get("co", points.ravel())
            yield points[::step]


def _old(sites, roots):
    """Measure the first planting without displacing any earlier stem."""
    growth = Coverage(sites)
    for points in roots:
        i, j = np.floor(points[:, :2]*growth.px).astype(int).T
        i, j = i-growth.ox, j-growth.oy
        use = (i >= 0) & (i < growth.w) & (j >= 0) & (j < growth.h)
        np.add.at(growth.counts, (j[use], i[use]), 1)
    small, wide = growth.sample(sites)
    return (.14+.86*_smooth(47., 0., small))*(.24+.76*_smooth(439., 13., wide))


def clearance(g, barriers, x, y):
    free, _ = _obstacles(x, y, barriers)
    approach = np.minimum(abs(g.bank.project(x, y)[1]), abs(g.road.project(x, y)[1]))
    landing = np.hypot(.51*(x+62.6), y+302.)
    return np.minimum.reduce((free-.032, approach-1.16, _clear(x, y)-1.13, landing-.94))


def _views(g, x, y):
    """Vertical ceiling of a disc on each standing view to open water."""
    rays = []
    for start, end in VIEWS:
        z = g.height(*start)+1.60
        for offset in (-.51, 0., .51):
            dx, dy = np.array(end)-start+[0., offset]
            length = np.hypot(dx, dy)
            u = ((x-start[0])*dx+(y-start[1])*dy)/length
            v = ((x-start[0])*dy-(y-start[1])*dx)/length
            distance = np.hypot(v, np.maximum(0., np.maximum(-u, u-length)))
            rays.append((distance, u, length, z))
    return rays


def _moisture(z, lo, mid, hi):
    return _smooth(lo, mid, z)*_smooth(hi, mid, z)


class _Sites:
    def __init__(self, ground, barriers, existing):
        rng = np.random.default_rng(13680926)
        # Overlap the head and the narrower southern reach. A height
        # restriction is more reliable than a fixed setback from water.
        x, y = np.vstack((rng.uniform([-82., -423.], [-27., -285.], (192000, 2)),
                          rng.uniform([-69., -339.], [-28., -286.], (56000, 2)))).T
        d = _shore_distance(x, y)
        take = (d > -.81) & (d < 4.37)
        x, y = x[take], y[take]
        z = ground.height(x, y)
        gap = clearance(ground, barriers, x, y)
        use = (z > WATER-.076) & (z < WATER+1.37) & (gap > .081)
        self.x, self.y, self.z, self.free = x, y, z, gap = x[use], y[use], z[use], gap[use]
        self.rays = _views(ground, x, y)
        self.space = _Spacing()
        self.docks = []
        older = _old(self, _existing() if existing is None else existing)
        h = .128
        self.gx = (ground.height(x+h, y)-ground.height(x-h, y))/(2.*h)
        self.gy = (ground.height(x, y+h)-ground.height(x, y-h))/(2.*h)
        self.slope = np.hypot(self.gx, self.gy)
        self.grade = np.arctan2(self.gx, -self.gy)

        n, west, east = _SHORE[::-1].T
        self.east = x > np.interp(y, n, .5*(west+east))
        head = _smooth(-354., -316., y)
        # Retain a grazed west edge with windows onto the pool. Loose
        # sweeps of foliage on the opposite bank meet the open mud.
        drift = _noise(x/4.77, y/6.67, 612)
        notch = _noise((x+y)/1.48, (x-y)/1.36, 333)
        small = _noise(x/.45, y/.78, 34)
        self.colony = _smooth(-.487, .413, drift+.48*notch+.24*small)
        across = .72*_noise(x/4.13, y/3.71, 59)+.48*_noise(y/1.12, x/1.84, 357)
        self.upright = _smooth(-.175, .292, across)
        self.dry = _smooth(-.53, .69, _noise(x/4.7, y/3.6, 375)+.32*notch)
        opening = _smooth(1.07, 2.86, np.hypot(.51*(x+62.6), y+302.))
        sheltered = (.107+.93*self.colony**1.7)*opening
        strength = .57+.92*head+head*self.east*1.06
        self.weight = strength*sheltered*older*_smooth(.837, .445, self.slope)
        self.worn = _smooth(6.5, .44, gap)
        self.cover = ground.cover(x, y)

    def favour(self, label):
        z = self.z-WATER
        if label == "Rush sprays":
            return _moisture(z, -.071, .047, .303)*(.29+.81*self.colony)*self.upright
        if label == "Sedge":
            return _moisture(z, -.032, .142, .484)*(.28+.72*self.upright)
        if label == "Brooklime":
            return _moisture(z, -.014, .049, .218)*(1.18-.52*self.colony)
        if label == "Spent grass":
            return _moisture(z, .146, .347, .91)*(.42+.58*self.cover)*self.upright
        if label == "Curled dock":
            # Compacted margins near the landing and the access track.
            near = _smooth(-321., -303., self.y)*(~self.east)
            return _moisture(z, .16, .428, .952)*(.022+near)*(1.+3.32*self.worn)
        if label == "Short bank":
            return _moisture(z, .239, .541, 1.34)*self.cover*(1.21-.58*self.colony)
        raise KeyError(label)

    def candidates(self, stock, j, rng):
        age = self.dry if j == 2 else 1.-self.dry if j == 0 else .67
        score = self.weight*self.favour(stock.label)*(.43+.69*age)
        if stock.label == "Short bank":
            # Let low growth continue across the openings between stands.
            score /= .32+self.colony
        size = rng.uniform(.824, 1.174, len(score))
        radius = size*stock.radius+.022
        visible = (self.free > radius) & (score > .0012)
        ceiling = self.z+size*stock.height+radius*np.maximum(.32, self.slope)+.09
        for d, u, length, z in self.rays:
            visible &= ((d > radius+.15) |
                        (ceiling < z-(z-WATER)*np.minimum(1., (u+radius)/length)))
        ids = np.flatnonzero(visible)
        priority = rng.exponential(size=len(ids))/score[ids]
        k = ids[np.argsort(priority)]
        yaw = self.grade[k]+rng.normal(0., .45, len(k))+rng.integers(0, 2, len(k))*np.pi
        return np.column_stack((self.x[k], self.y[k], self.z[k], yaw, size[k],
                                self.gx[k], self.gy[k]))


def _fit(g, sites, stock, j, rng, wanted):
    """Keep all basal pieces rooted and every attached section exposed."""
    rows = []
    special = stock.label == "Curled dock"
    feet = np.concatenate(stock.feet)
    crowns = np.concatenate(stock.crowns+stock.buds)
    markers = np.vstack((feet, crowns))
    candidates = sites.candidates(stock, j, rng)
    for first in range(0, len(candidates), 96):
        test = candidates[first:first+96]
        if len(feet) > 2:
            _tilt(g, test, feet[:, :2].T)
        gap = _clearance(g, test, markers)
        # Each detached root must cross the soil. Every crown has to
        # extend beyond the soil or the water, whichever is higher.
        top = gap[:, len(feet):].min(1)
        _, _, z, yaw, size, gx, gy = test.T
        c, s = np.cos(yaw), np.sin(yaw)
        u, v, h = crowns.T
        level = h+np.outer(c*gx+s*gy, u)+np.outer(c*gy-s*gx, v)
        air = z+size*level.min(1)-WATER
        lower = np.maximum(-.018, .008-np.minimum(top, air))
        upper = np.minimum(.016, -.007-gap[:, :len(feet)].max(1))
        test[:, 2] += np.clip(0., lower, upper)
        for p in test[(lower <= upper) & (np.hypot(test[:, 5], test[:, 6]) < .774)]:
            x, y = p[:2]
            if special and any((x-u)**2+(y-v)**2 < 1.21**2 for u, v in sites.docks):
                continue
            if not sites.space.accept(x, y, min(.204, stock.radius*p[4]*.329)):
                continue
            if special:
                sites.docks.append((x, y))
            rows.append(p)
            if len(rows) == wanted:
                return rows
    return rows


def add(ground, barriers, patches, limit=COUNT, *, existing=None):
    if not hasattr(ground, "bank"):
        return 0
    limit = min(limit, COUNT, MAX_PATCHES-sum(map(len, patches.values())))
    if limit <= 0:
        return 0
    sites = _Sites(ground, barriers, existing)
    placed, triangles, total = 0, 0, 0
    for i, (label, variants, quota) in enumerate(plants.GROUPS):
        start = total
        total += quota
        count = round(limit*total/COUNT)-round(limit*start/COUNT)
        for j in range(variants):
            target = (count+variants-1-j)//variants
            if not target:
                continue
            seed = 13681121+i*61+j
            stock = plants.prototype(label, j, seed)
            rows = _fit(ground, sites, stock, j, np.random.default_rng(seed+705), target)
            if not rows:
                continue
            triangles += len(rows)*sum(len(f) for f in stock.group.faces)*2
            obj = stock.finish()
            if obj.name != stock.group.name or obj.name in patches:
                raise ValueError("Repeated bank template "+obj.name)
            patches[obj.name] = np.asarray(rows).tolist()
            placed += len(rows)
    print("Banks", placed, "placements,", triangles, "placed triangles", flush=True)
    return placed
