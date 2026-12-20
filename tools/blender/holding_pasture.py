"""Short growth linking the sheltered stands along Wharram's walked routes.

After the taller plants have been built, sample the actual blade feet. Use
those measurements to grow into the gaps and fade out over open pasture.
Only the stock meshes and seven-number placements leave Blender.
"""
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np

import holding_cart_path as cart
import holding_eaves
import holding_grazing as grazing
from holding_field_patches import _clearance
from holding_local_growth import _Spacing, _lines, _paths, _pond_clearance, _rebuilt
from holding_local_plants import Patch
from holding_oven_ground import SITES
from holding_routes import _box, _noise, _smooth, church_xy
from holding_short_turf import Coverage


@dataclass(frozen=True)
class Habit:
    label: str
    variants: int
    shoots: int
    fan: int
    span: tuple
    length: float
    cropped: float
    dry: float
    fraction: float
    laid: bool = False

    @property
    def name(self):
        # The grazing blade generator uses this to bend the outer leaves.
        return "Flattened" if self.laid else self.label


HABITS = (
    Habit("Close bite", 5, 98, 3, (.927, .684), .083, .68, .36, .29),
    Habit("Rising", 5, 66, 4, (.584, .427), .153, .39, .273, .25),
    Habit("Low sprays", 5, 61, 3, (.406, .247), .093, .58, .284, .216),
    Habit("Combed", 4, 45, 3, (.317, .121), .077, .64, .436, .157, True),
    Habit("Stubble", 4, 22, 4, (.152, .096), .063, .798, .377, .087, True),
)
BUDGET = {"Manor": 4700, "Church": 4500, "East": 1630, "West": 2080,
          "Oven": 2430, "Lanes": 6660}
COUNT = sum(BUDGET.values())
PREFIX = "Pasture | "


def _prototype(habit, j, seed):
    """A few winding lines of growth merging into independent tufts."""
    rng = np.random.default_rng(seed)
    n = habit.shoots
    # First scatter the larger shoots, then break some into runs. Vary
    # both the gaps along each run and the lengths of its daughter shoots.
    angle = rng.uniform(-np.pi, np.pi, n)
    d = np.sqrt(rng.random(n))
    x, y = d*np.cos(angle), d*np.sin(angle)
    for k in range(0, n//2-2, 3):
        turn = rng.uniform(-np.pi, np.pi)
        for p in (k+1, k+2):
            stride = rng.uniform(.077, .273)
            x[p] = x[p-1]+stride*np.cos(turn)
            y[p] = y[p-1]+stride*np.sin(turn)
            turn += rng.normal(0., .59)
    edge = np.minimum(1., np.hypot(x, y))
    y += .229*np.sin(4.92*x+j*1.704)+.078*np.sin(12.1*x-j)
    x += .081*np.sin(7.04*y+j*.965)
    # Suppress conspicuous isolated outliers. The populated edge itself
    # is wavy and leaves room for interleaving neighbouring runs.
    norm = np.maximum(1., np.hypot(x, y)/1.167)
    u, v = x*habit.span[0]/norm, y*habit.span[1]/norm
    bases = np.column_stack((u, v, np.zeros(n)))
    age = habit.dry+.077*np.sin(.96+2.437*j)+.114*np.cos(4.6*x+2.9*y+j)
    length = habit.length*(.991+.13*np.cos(j*2.37)-.12*np.sin(3.7*y-2.1*x))
    drift = rng.uniform(-.52, .56)+.23*np.sin(4.7*y+.92*x)
    patch = Patch(habit.label, j)
    patch.group.name = f"{PREFIX}{habit.label} {j+1:02d}"
    grazing._blades(patch, rng, bases, edge, habit, length, age, drift, fine=habit.laid)
    v = np.concatenate(patch.group.points)
    patch.radius = float(np.hypot(*v[:, :2].T).max())
    return patch


def _direct(name):
    return name.startswith("Verge | folded") or (
        name.startswith("Grazing | ") and name.endswith("edge shoots"))


def _stock(name, table):
    return (name in table and name.startswith(("Wayside | ", "Grazing | ", "Eaves | "))
            and "Chalk" not in name and "straw" not in name)


def _old_growth(table):
    """World-space direct roots, then local vertices of the existing stock."""
    import bpy
    for obj in bpy.context.scene.objects:
        name = obj.name
        if not (_direct(name) or _stock(name, table)):
            continue
        xyz = np.empty((len(obj.data.vertices), 3), "f")
        obj.data.vertices.foreach_get("co", xyz.ravel())
        # Direct folded blades have six rows of three vertices.
        yield name, xyz[::18] if _direct(name) else xyz


def _survey(sites, table, meshes):
    """Count basal vertices, independent of metre-chart splits in the pack."""
    growth = Coverage(sites)
    for name, xyz in meshes:
        if _direct(name):
            i, j = np.floor(xyz[:, :2]*growth.px).astype(int).T
            i, j = i-growth.ox, j-growth.oy
            keep = (i >= 0) & (i < growth.w) & (j >= 0) & (j < growth.h)
            np.add.at(growth.counts, (j[keep], i[keep]), 3)
            continue
        # A stem's three basal vertices give three votes. Deduplication
        # keeps an extra copy at a UV seam from counting as more growth.
        roots = np.unique(xyz[xyz[:, 2] < -.026], axis=0)
        rows = np.asarray(table[name])
        if len(roots) and len(rows):
            x, y = rows[:, :2].T
            use = ((x >= sites.x.min()-1.) & (x <= sites.x.max()+1.) &
                   (y >= sites.y.min()-1.) & (y <= sites.y.max()+1.))
            growth.add(SimpleNamespace(label=name, feet=[roots]), rows[use])
    small, wide = growth.sample(sites)
    return small/(3.*.375**2), wide/(3.*1.625**2)


def _areas(g, rng):
    """Overlapping recruitment areas, with no straight outer plant boundary."""
    def sample(lo, hi, n):
        a, b = rng.uniform(lo, hi, size=(n, 2)).T
        # Warp the outer gradients in the local coordinates of each plot.
        u = a+2.34*_noise(a/6.24, b/5.61, 151)+.62*_noise(a, b, 272)
        v = b+2.77*_noise(a/4.12, b/7.13, 114)+.46*_noise(a, b, 239)
        return a, b, u, v

    def edge(d, length):
        return _smooth(length, .12, d)**1.62

    if hasattr(g, "manor"):
        a, b, u, v = sample([-60., -36.], [48., 53.], 106000)
        d = np.minimum(_box(u, v, -30.7, 19.4, -1., 24.),
                       _box(u, v, -17., 19.7, -9.4, 10.))
        near = _box(u, v, 5., 21.4, -12., 8.)
        # A longer sparse tail avoids moving the old hard edge out onto
        # the next slope. Let a few irregular tongues reach further.
        tail = _noise((u+v)/7.3, (u-v)/9.2, 326)
        weight = .73*edge(d, 16.7)+1.13*edge(near, 12.9)
        weight += (.157+.094*tail)*edge(d, 24.1)+.24*edge(near, 22.1)
        yield "Manor", *g.manor.xy(a, b), weight

    a, b, u, v = sample([-39., -56.], [38., 37.], 80200)
    d = _box(u, v, -22., 21., -28., 17.)
    bank = _box(u-.43*(v+39.), v, -18.6, -11., -39.2, -24.)
    yield "Church", *church_xy(a, b), .81*edge(d, 13.2)+2.64*edge(bank, 12.8)

    if any(plot.key == "E1" for plot in g.green.active):
        x, y, u, v = sample([8., -65.], [66., -5.], 44900)
        d = np.minimum(_box(u, v, 23., 34., -48., -40.),
                       _box(u-.53*(v+26.), v, 29., 44.1, -35.1, -22.))
        yield "East", x, y, edge(d, 13.6)

    x, y, u, v = sample([-36., -34.], [23., 51.], 74400)
    low = _box(u, v, -15., 7., -19.7, -4.1)
    high = _box(u, v, -13., 6., 25.1, 35.)
    yield "West", x, y, 2.4*edge(low, 12.)+.84*edge(high, 12.)

    if hasattr(g, "oven_trial"):
        a, b, _ = SITES[g.oven_trial]
        flank = float(g.lane_x(b))-a
        x, y, u, v = sample([flank-20., -21.], [21., 21.], 54100)
        d = _box(u, v, flank-5., 5., -5.1, 6.2)
        shoulder = _box(u, v, flank-3.6, flank+4.3, -4.2, 5.1)
        yield "Oven", x+a, y+b, .83*edge(d, 12.7)+.89*edge(shoulder, 9.9)

    parts = []
    for line, width, _ in _lines(g):
        # The higher branches lead to fields. The main road gets denser
        # cover and a longer drift on the outside of the grade.
        road = line is g.road
        n = round(line.length*(224 if road else 91))
        s = rng.uniform(0., line.length, n)
        x, y, _ = line.at(s)
        u, v = (np.interp(s, line.station, axis) for axis in line.tangent.T)
        spread = _noise(x/8.1, y/8.4, 58)
        distance = rng.uniform(.072, 10.4, n)
        side = (width+distance)*rng.choice([-1., 1.], n)
        if road:
            # The long cut on the western slope has little level footing
            # between the wheel beds and the rising ground.
            bank = _smooth(-134., -162., y)*_smooth(-264., -241., y)
            gain = 1.04+1.39*bank
        else:
            gain = .572
        gain *= _smooth(8.1+2.1*spread, .34, distance)**1.61
        parts.append(np.column_stack((x+v*side, y-u*side, gain)))
    yield "Lanes", *np.vstack(parts).T


def clearance(g, barriers, x, y, rebuilt=False, rick=False):
    clear = np.minimum(grazing.clearance(g, barriers, x, y), _pond_clearance(x, y))
    if rebuilt:
        floor, tread = _paths(g, x, y, True)
        clear = np.minimum.reduce((clear, floor-.155, tread))
    # West Row has its own passages outside the surveyed routes.
    for bounds in ((-35.2, -22.8, 2.8, 13.2), (-22.5, -19.12, 12.32, 15.42),
                   (-11.5, -5.3, -15.1, -12.15), (-13., -4., -11.04, -9.54),
                   (-15., -4., 8.94, 10.46), (-12., -4., 28.84, 30.43),
                   (-8.06, -6.54, 10.44, 13.), (-13.5, -10.5, 6.5, 8.97),
                   (-11.82, -10.32, -9.55, -7.), (-8.6, -6.93, 30., 33.)):
        clear = np.minimum(clear, _box(x, y, *bounds))
    # Keep the trampled wheel turn clear even in scenes without the cart.
    near = (x > -13.) & (x < 2.) & (y > -17.) & (y < -7.)
    station, side = cart.project(x[near], y[near])
    end = np.maximum(0., np.maximum(-.50-station, station-cart.LENGTH-.90))
    clear[near] = np.minimum(clear[near], np.hypot(side, end)-1.11)
    if rick:
        clear = np.minimum(clear, np.hypot(x-grazing.CENTRE[0], y-grazing.CENTRE[1])-1.06)
    return clear


class _Sites:
    def __init__(self, g, barriers, table, meshes, rick):
        parts = []
        names = []
        for name, u, v, strength in _areas(g, np.random.default_rng(13680927)):
            use = strength > .003
            names.append(name)
            parts.append(np.column_stack((u[use], v[use], strength[use])))
        x, y, weight = np.vstack(parts).T
        zone = np.repeat(np.arange(len(names)), list(map(len, parts)))
        gap = clearance(g, barriers, x, y, _rebuilt(), rick)
        green = g.cover(x, y)
        if hasattr(g, "_arable"):
            weight *= _smooth(.47, .039, g._lookup(x, y, g._arable))
        if rick:
            weight *= _smooth(.437, .05, grazing._handling(x, y))
        keep = (gap > .108) & (weight > .003) & (green > .18)
        self.clear = gap[keep]
        self.zones = {name: np.flatnonzero(zone[keep] == j) for j, name in enumerate(names)}
        self.x, self.y = x, y = x[keep], y[keep]
        self.z = g.height(x, y)
        h = .193
        self.gx = (g.height(x+h, y)-g.height(x-h, y))/(2.*h)
        self.gy = (g.height(x, y+h)-g.height(x, y-h))/(2.*h)
        # Two independent scales of open ground. Give the shorter, more
        # bent fans preference in narrow seams between established plants.
        small, wide = _survey(self, table, meshes)
        self.space = _Spacing()
        self.edge = _smooth(1.28, .27, self.clear)
        self.cover = green[keep]
        self.open = _smooth(481., 0., small)
        self.light = _smooth(610., 13., wide)
        self.interrupted = _smooth(25., 356., wide)*self.open
        self.slope = np.hypot(self.gx, self.gy)
        tuft = _noise(x/.426, y/.543, 173)
        surge = _noise((x+y)/4.73, (x-y)/3.84, 302)
        rise = _noise(x/11.3, y/8.53, 278)
        group = _smooth(-.62, .59, .29*tuft+.62*surge+.37*rise)
        self.weight = weight[keep]*(.38+.78*group)*_smooth(1.449, .819, self.slope)
        self.exposed = _smooth(.79, .025, weight[keep])*(.84-.16*surge)
        self.drift = .52*surge+.37*rise+.147*tuft

    def candidates(self, habit, radius, zone, rng):
        i = self.zones[zone]
        score = self.weight[i]
        cover = self.cover[i]
        worn = self.edge[i]
        if habit.shoots > 61:
            # Beyond the old shelter cut-off, let taller growth break out
            # unevenly for a few metres. Lower its profile in the distance.
            score = score*(.11+.89*self.light[i])*(.51+.49*self.open[i])
            score *= _smooth(.33, .84, cover)*_smooth(.734, .299, self.slope[i])
            if habit.label == "Rising":
                score *= _smooth(.946, .17, self.exposed[i])
        else:
            score = score*(.125+.48*self.open[i]+.67*self.interrupted[i])
            score *= _smooth(.183, .614, cover)
            if habit.laid:
                score *= .173+1.72*worn+1.39*_smooth(.068, .563, self.slope[i])
            else:
                score *= (.67+.59*worn)*_smooth(.82, .54, self.slope[i])
        # Shorter leaves, lighter cover and progressively larger gaps
        # beyond the working parts of the settlement.
        scale = rng.uniform(.791, 1.229, len(i))
        scale -= (scale-.763)*self.exposed[i]
        use = (self.clear[i] > radius*scale+.012) & (score > .001)
        rank = rng.exponential(size=use.sum())/score[use]
        order = np.argsort(rank)
        k = i[use][order]
        scale = scale[use][order]
        heading = self.drift[k]+rng.normal(0., .537, len(k))
        # On the banks a run follows the contour instead of bridging it.
        follow = rng.random(len(k)) < _smooth(.077, .347, self.slope[k])
        heading[follow] = np.arctan2(self.gx[k[follow]], -self.gy[k[follow]])
        heading[follow] += rng.normal(0., .31, follow.sum())
        heading += np.pi*rng.integers(0, 2, len(k))
        return np.column_stack((self.x[k], self.y[k], self.z[k], heading, scale,
                                self.gx[k], self.gy[k]))


def _tilt(g, rows, anchors):
    """Fit the local tangent over the actual footprint of a broad stand."""
    x, y, z, angle, size, gx, gy = rows.T
    u, v = anchors
    c, s = size*np.cos(angle), size*np.sin(angle)
    h = g.height(x[:, None]+np.outer(c, u)-np.outer(s, v),
                 y[:, None]+np.outer(c, v)+np.outer(s, u))
    # Least squares in the unrotated system, then rotate back to world
    # axes and account for scale. The independent blade check follows.
    du, dv, _ = np.linalg.pinv(np.stack((u, v, np.ones_like(u)))).T@h.T
    gx[:] = (c*du-s*dv)/size**2
    gy[:] = (c*dv+s*du)/size**2


def _fit(g, sites, stock, habit, zone, rng, target):
    if not target:
        return []
    candidates = sites.candidates(habit, stock.radius, zone, rng)
    feet = np.concatenate(stock.feet)
    blades = np.vstack((feet, np.concatenate(stock.crowns)))
    compass = np.arange(16)*np.pi/8.
    rim = np.argmax(feet[:, :2]@np.array([np.cos(compass), np.sin(compass)]), axis=0)
    anchors = np.vstack((feet[rim, :2], feet[::len(feet)//8, :2])).T
    rows = []
    for start in range(0, len(candidates), 112):
        block = np.array([p for p in candidates[start:start+112] if sites.space.free(*p[:2], .06)])
        if not len(block):
            continue
        _tilt(g, block, anchors)
        gap = _clearance(g, block, blades)
        hi = np.minimum(.023, -.008-gap[:, :len(feet)].max(1))
        lo = np.maximum(-.023, .009-gap[:, len(feet):].min(1))
        block[:, 2] += np.clip(0., lo, hi)
        max_grade = 1.435 if habit.laid else .815
        for p in block[(lo <= hi) & (np.hypot(block[:, 5], block[:, 6]) < max_grade)]:
            radius = min(.254, .344*stock.radius*p[4])
            if sites.space.accept(p[0], p[1], radius):
                rows.append(p)
                if len(rows) == target:
                    return rows
    return rows


def add(ground, barriers, patches, limit=COUNT, audit=None, *, rick=False, meshes=None):
    """Append only the enabled habitat groups, leaving earlier entries intact."""
    if not hasattr(ground, "green"):
        return 0
    available = holding_eaves.MAX_PATCHES-sum(map(len, patches.values()))
    limit = min(limit, COUNT, available)
    if limit <= 0:
        return 0
    if meshes is None:
        meshes = _old_growth(patches)
    sites = _Sites(ground, barriers, patches, meshes, rick)
    placed, expanded = 0, 0
    end = {name: 0. for name in sites.zones}
    quota = {}
    total = 0
    for name in sites.zones:
        start = total
        total += BUDGET[name]
        quota[name] = round(limit*total/COUNT)-round(limit*start/COUNT)
    for i, habit in enumerate(HABITS):
        for j in range(habit.variants):
            seed = 13680930+i*53+j
            stock = _prototype(habit, j, seed)
            rows = []
            for zone, name in enumerate(sites.zones):
                start = end[name]
                end[name] += quota[name]*habit.fraction/habit.variants
                target = round(end[name])-round(start)
                rng = np.random.default_rng(seed+1201+zone*331)
                rows.extend(_fit(ground, sites, stock, habit, name, rng, target))
            if not rows:
                continue
            stock = grazing.fitted(ground, stock, rows)
            expanded += len(rows)*sum(len(f) for f in stock.group.faces)*2
            obj = stock.finish()
            if obj.name != stock.group.name or obj.name in patches:
                raise ValueError("Repeated pasture template "+obj.name)
            if audit is not None:
                audit(obj, stock, np.asarray(rows))
            patches[obj.name] = np.asarray(rows).tolist()
            placed += len(rows)
    print("Pasture", placed, "placements,", expanded, "placed triangles", flush=True)
    return placed
