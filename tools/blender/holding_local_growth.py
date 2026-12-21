"""A contact-fitted September wayside library for Wharram Percy.

Call library(ground, barriers) after placing the buildings and trees. The
result merges into the same native patch table as holding_fields. Physical
roots, metre charts and stock geometry live in holding_local_plants.
"""
import math

import numpy as np

import holding_short_turf as turf
from holding_field_patches import _clearance
from holding_local_plants import TYPES, fringe, prototype
from holding_oven_ground import SITES
from holding_routes import (WATER, YARD, Routed, _SHORE, _box, _church_footprint, _noise,
                            _shore_distance, _smooth, church_uv, church_xy)


BASE_COUNT = sum(n for _, _, n in TYPES)
MAX_COUNT = BASE_COUNT+sum(n for _, _, n in turf.TYPES)
DEFAULT_COUNT = 20000


def _lines(g):
    """Road, protected half-width, candidate count per metre of length."""
    yield g.road, 1.09, 108
    yield g.south, .567, 245
    yield g.north, .43, 245
    yield g.bank, .55, 236
    if hasattr(g, "green"):
        for key, road in g.green.roads.items():
            yield road, (.615 if key == "3" else 1.09), (132 if key in ("4", "1C", "link") else 76)
    if hasattr(g, "manor"):
        for key, road in g.manor_ways.items():
            yield road, 1.078, (104 if key == "track" else 166)


def _candidates(g, rng):
    """Seed a variable-width border beside each path and clusters in yards."""
    areas = []
    for line, width, rate in _lines(g):
        n = round(rate*line.length)
        s = rng.uniform(0., line.length, n)
        x, y, _ = line.at(s)
        u, v = (np.interp(s, line.station, axis) for axis in line.tangent.T)
        # Wind in the outer fringe, occasional fine tufts on the worn edge.
        edge = _noise(x/6., y/7., 14)
        side = width+rng.gamma(1.57, .87, n)*(.97+.38*edge)
        side = np.minimum(side, 4.95)*rng.choice([-1., 1.], n)
        areas.append(np.column_stack((x+v*side, y-u*side)))

    def yard(count, span, to_xy):
        u, v = rng.uniform(*span, size=(count, 2)).T
        areas.append(np.column_stack(to_xy(u, v)))

    yard(23000, ([-23., -29.], [22., 21.]), church_xy)
    yard(11300, ([-16., -11.], [16., 11.]), church_xy)
    areas.append(rng.uniform([-82., -335.], [-24., -278.], (35500, 2)))
    if hasattr(g, "oven_trial"):
        a, b, _ = SITES[g.oven_trial]
        areas.append(rng.uniform([a-13., b-7.8], [a+6., b+7.8], (7500, 2)))
    if hasattr(g, "green"):
        areas.append(rng.uniform([16., -42.], [45., 67.], (9200, 2)))
        for plot in g.green.active:
            yard(14300, ([-10.9, -13.4], [10.1, 7.3]), plot.xy)
    if hasattr(g, "manor"):
        yard(19500, ([-18.6, -9.1], [20., 12.4]), g.manor.xy)
        # The working court extends into a broader, rising apron on the
        # west and south. Preserve access to both large threshing openings.
        yard(35400, ([-33., -2.1], [21., 26.7]), g.manor.xy)
    x, y = np.concatenate(areas).T
    # holding_verge already populates the west frontage. Leave the wet
    # ribbon within the pond's first 4.45 m to holding_margins.
    keep = (_box(x, y, -47., 24., -24., 46.) > .10) & (_shore_distance(x, y) > 4.8)
    return x[keep], y[keep]


def _obstacles(x, y, barriers):
    """Nearest obstacle and a soft preference for the sheltered north side."""
    rects = np.asarray(barriers, float).reshape(-1, 4)
    if not np.isfinite(rects).all() or np.any(rects[:, :2] > rects[:, 2:]):
        raise ValueError("Expected finite XY obstacle rectangles")
    nearest = np.full(len(x), 5.)
    shade = np.zeros(len(x))
    order = np.argsort(x)
    sorted_x = x[order]
    for l, b, r, t in rects:
        i, j = np.searchsorted(sorted_x, [l-2.1, r+2.1])
        ids = order[i:j]
        ids = ids[(y[ids] >= b-1.78) & (y[ids] <= t+2.52)]
        if not len(ids):
            continue
        distance = _box(x[ids], y[ids], l, r, b, t)
        nearest[ids] = np.minimum(nearest[ids], distance)
        north = _smooth(-.26, .24, y[ids]-.5*(b+t))
        shade[ids] = np.maximum(shade[ids], _smooth(2.47, .37, distance)*(.34+.66*north))
    return nearest, shade


def _pond_clearance(x, y):
    # The shore coordinate is measured horizontally. At the head of the
    # pond it changes several times faster than true plan distance. Bound it
    # over the entire reach of even the largest prototype (1.23 m scaled).
    n, w, e = _SHORE.T
    slope = np.maximum(abs(np.diff(w)), abs(np.diff(e)))/abs(np.diff(n))
    head = n[:-1] >= -294.
    high = np.hypot(1., np.max(slope[head]))
    low = np.hypot(1., np.max(slope[~head]))
    rate = np.where(y >= n[0]+1.4, 1., np.where(y < n[1:][head].min()-1.4, low, high))
    return (_shore_distance(x, y)-4.68)/rate


def _rebuilt():
    """Read the optional comparative chancel from the actual placed masonry."""
    import bpy
    return any(obj.get("holding_structure") == "St Martin's" and obj.get("east_end") == "rebuilt"
               for obj in bpy.context.scene.objects)


def _paths(g, x, y, rebuilt=False):
    """Clear the whole swept disc of each instance, including tilted tips."""
    tread = np.full(len(x), 12.)
    for line, width, _ in _lines(g):
        a, b = line.xy.min(0)-8.
        c, d = line.xy.max(0)+8.
        ids = np.flatnonzero((x > a) & (x < c) & (y > b) & (y < d))
        if not len(ids):
            continue
        s, side, _ = line.project(x[ids], y[ids])
        if line is g.bank:
            width = width+.64*_smooth(line.length-4., line.length, s)
        elif line is g.south or line is g.north:
            gate = YARD[0] if line is g.south else YARD[4]
            dist = np.hypot(x[ids]-gate[0], y[ids]-gate[1])
            width = width+.24*np.exp(-(dist/2.1)**2)+.33*_smooth(line.length-3., line.length, s)
        tread[ids] = np.minimum(tread[ids], abs(side)-width)

    # Reserve the tower, both aisles, porch and apse separately, leaving
    # room for tufts at each re-entrant corner and a clear footing below.
    u, v = church_uv(x, y)
    floor = _church_footprint(u, v)
    if rebuilt:
        # The comparison adds a rectangular end and a chapel in the north
        # angle. Both have their own access through the wider exterior wall.
        from holding_church_openings import APSE_R, EAST, LATE_END
        floor = np.minimum.reduce((floor,
                                   _box(u, v, EAST, LATE_END, -APSE_R, APSE_R),
                                   _box(u, v, EAST, 10.313, APSE_R, 8.249),
                                   _box(u, abs(v), 14.98, 17.05, 3.01, 5.19),
                                   _box(u, v, 9.29, 10.46, 8.1, 9.23)))
        tread = np.minimum.reduce((tread, _box(u, v, 4.42, 5.75, -6.6, -4.),
                                   _box(u, v, 4.26, 5.85, 8.15, 10.71)))
    if hasattr(g, "oven_trial"):
        x0, y0, _ = SITES[g.oven_trial]
        u, v = x-x0, y-y0
        floor = np.minimum(floor, _box(u, v, -3., 3., -3.5, 3.5))
        tread = np.minimum(tread, _box(u, v, -10., -2.9, -2.5, 2.5))
        tread = np.minimum(tread, _box(u, v, g.lane_x(y0)-x0, -9., -.84, .84))
    if hasattr(g, "green"):
        for plot in g.green.active:
            u, v = plot.uv(x, y)
            v *= plot.side
            a, b = plot.door, plot.gate
            h, w = .5*plot.length, .5*plot.width
            floor = np.minimum(floor, _box(u, v, -h, h, -w, w))
            tread = np.minimum.reduce((tread,
                                       _box(u, v, a-.645, a+.645, -13.4, 8.82),
                                       _box(u, v, b-.645, b+.645, -6.36, 8.82),
                                       _box(u, v, b, a, -6.87, -5.56),
                                       _box(u, v, a-.96, a+.96, -3.58, 3.01)))
            if plot.key == "E1":
                tread = np.minimum.reduce((tread,
                                           _box(u, v, -8.053, -5.694, 2.39, 4.81),
                                           _box(u, v, a, 2.01, -5.22, -4.44),
                                           _box(u, v, a, 5.81, -6.96, -5.50),
                                           _box(u, v, 6.12, 7., -6.03, 2.84)))
    if hasattr(g, "manor"):
        site = g.manor
        u, v = site.uv(x, y)
        h, w = .5*site.length, .5*site.width
        floor = np.minimum(floor, _box(u, v, -h, h, -w, w))
        axis = np.minimum(abs(u-site.doors[0]), abs(u-site.doors[1]))
        tread = np.minimum.reduce((tread, _box(axis, v, 0., 1.67, -7.95, 9.31),
                                   _box(u, v, h-.24, h+3.89, -.963, .963)))
    return floor, tread


class _Habitat:
    """One deterministic pool shared by plants and loose stone."""

    def __init__(self, g, barriers, rebuilt=False):
        x, y = _candidates(g, np.random.default_rng(13680917))
        floor, tread = _paths(g, x, y, rebuilt)
        obstacle, shade = _obstacles(x, y, barriers)
        clear = np.minimum.reduce((obstacle, floor-.14, tread,
                                   _box(x, y, -47., 24., -24., 46.),
                                   _pond_clearance(x, y)))
        use = clear > .075
        x, y = x[use], y[use]
        z = g.height(x, y)
        span = .214
        gx = (g.height(x+span, y)-g.height(x-span, y))/(2.*span)
        gy = (g.height(x, y+span)-g.height(x, y-span))/(2.*span)
        self.x, self.y, self.z = x, y, z
        self.clear, self.tread = clear[use], tread[use]
        self.floor = floor[use]
        self.wall = np.minimum(obstacle[use], floor[use])
        self.shade = np.maximum(shade[use], .47*_smooth(-.016, -.246, gy))
        self.surface = np.clip(.78*g.cover(x, y)+.22*g._lookup(x, y, g.sward), 0., 1.)
        self.gx, self.gy = gx, gy
        self.damp = (_smooth(3.44, 1.31, z-WATER)*_smooth(-270., -288., y)
                     *_smooth(16., 5.16, _shore_distance(x, y)))
        self.pasture = np.zeros(len(x))
        if hasattr(g, "manor"):
            u, v = g.manor.uv(x, y)
            around = _box(u, v, -26., 12., 2., 19.)
            self.pasture = _smooth(7.4, .45, around)*_smooth(1.86, 6.61, self.wall)
        group = (.56*_noise(x/5.64, y/5.09, 285)+.29*_noise(x/.934, y/1.27, 210)
                 +.15*_noise(x/.286, y/.293, 88))
        self.colony = .057+.934*_smooth(-.34, .47, group)
        self.available = (np.hypot(gx, gy) < .57) & (z > WATER+.50)

    def score(self, label):
        wear = self.surface
        edge = _smooth(1.67, .22, self.tread)
        wall = _smooth(2.34, .14, self.wall)
        shade = self.shade
        field = _smooth(.35, .81, wear)
        green = _smooth(.67, .951, wear)
        if label == "Wet sedge":
            return self.damp**1.17*green*_smooth(.47, 1.32, self.tread)
        if label == "Chalk":
            return ((.13+.87*_smooth(.99, .16, wear))*(.035+.57*edge+.67*wall)
                    *_smooth(.016, .204, wear)*(1.-self.damp))
        if label == "Wall":
            return (wall+.052*shade)*(.25+.85*shade)*field
        if label == "Short edge":
            return (.19+edge+.73*wall)*_smooth(.145, .475, wear)*_smooth(1., .524, wear)
        if label == "Ribwort":
            return (.18+.52*edge+.53*wall)*field
        if label == "Burnet":
            return (.97-.71*shade)*green*(1.-self.damp)*_smooth(.4, 1.4, self.tread)
        if label == "Daisy":
            return field*(.15+edge+.31*wall)*(1.-.68*shade)
        if label == "Bent":
            return (.51+.39*shade+.36*wall)*green*_smooth(.396, 1.64, self.tread)
        if label == "Grazed":
            return field*(.48+.52*edge)*(1.-.52*shade)
        if label == "Rough pasture":
            return (.244+2.51*self.pasture)*green*_smooth(.8, 1.93, self.tread)
        raise KeyError(label)

    def candidates(self, label, seed):
        rng = np.random.default_rng(seed)
        weight = self.score(label)
        ids = np.flatnonzero(self.available & (weight > .001))
        x, y = self.x[ids], self.y[ids]
        patch = _noise(x/1.83, y/1.32, seed % 1024)
        density = self.colony[ids]*(.19+.81*_smooth(-.68, .76, patch))
        rank = rng.exponential(size=len(ids))/(weight[ids]*density)
        ids = ids[np.argsort(rank)]
        yaw = rng.uniform(-np.pi, np.pi, len(ids))
        scale = rng.uniform(.753, 1.23, len(ids))
        values = np.column_stack((self.x[ids], self.y[ids], self.z[ids], yaw,
                                  scale, self.gx[ids], self.gy[ids]))
        return ids, values


class _Spacing:
    """Disc rejection only. The search cells never determine a position."""

    def __init__(self, cell=.52):
        # The cell side must span the largest possible pair of radii.
        self.cell = cell
        self.occupied = {}

    def free(self, x, y, r):
        i, j = math.floor(x/self.cell), math.floor(y/self.cell)
        for a in (i-1, i, i+1):
            for b in (j-1, j, j+1):
                for u, v, h in self.occupied.get((a, b), ()):
                    if (x-u)**2+(y-v)**2 < (r+h)**2:
                        return False
        return True

    def accept(self, x, y, r):
        if not self.free(x, y, r):
            return False
        i, j = math.floor(x/self.cell), math.floor(y/self.cell)
        self.occupied.setdefault((i, j), []).append((x, y, r))
        return True


def _shoots(g, sites, space, limit):
    """Individually rooted blades in narrow pockets between larger fans."""
    x, y = sites.x, sites.y
    near = _smooth(.95, .23, sites.wall)
    road = _smooth(1.11, .261, sites.tread)
    edge = _smooth(1.35, .23, sites.floor)
    parts = [("St Martin's", 208, (x < -20.) & (y > -271.) & (y < -196.)),
             ("Bank", 80, y < -276.),
             ("Lanes", 138, (sites.tread < 1.12) & (y >= -196.))]
    if hasattr(g, "oven_trial"):
        a, b, _ = SITES[g.oven_trial]
        parts.append(("Oven", 114, (abs(x-a) < 6.) & (abs(y-b) < 6.)))
    if hasattr(g, "green") and any(p.key == "E1" for p in g.green.active):
        u, v = g.green.plots["E1"].uv(x, y)
        parts.append(("E1", 180, (abs(u) < 9.2) & (abs(v) < 10.)))
    if hasattr(g, "manor"):
        u, v = g.manor.uv(x, y)
        parts.append(("Manor", 320, (abs(u) < 17.) & (abs(v) < 8.5)))
    room = sites.available & (sites.clear > .186)
    room &= (sites.surface > .123) | ((sites.floor < .59) & (sites.tread > .78))
    rate = (.013+near+2.7*edge+.19*road)*(.14+sites.colony)
    rng = np.random.default_rng(13680921)
    result = 0
    for label, amount, zone in parts:
        count = round(amount*limit/BASE_COUNT)
        if not count:
            continue
        ids = np.flatnonzero(zone & room)
        ids = ids[np.argsort(rng.exponential(size=len(ids))/rate[ids])]
        selected = []
        for k in ids:
            if space.accept(float(x[k]), float(y[k]), .028):
                selected.append(k)
                if len(selected) == count:
                    break
        if selected:
            xy = np.column_stack((x[selected], y[selected]))
            fringe(g, label, xy, rng)
            result += len(xy)
    return result


def _fit(ground, stock, sites, space, ids, rows, target, compact=False):
    """Tilt with the local terrain and solve for a valid vertical interval."""
    stone = stock.label == "Chalk"
    burial, growth, shift = (.003, .0035, .005) if stone else (.007, .011, .017)
    feet, crowns = np.concatenate(stock.feet), np.concatenate(stock.crowns)
    accepted = []
    # The route alone lacks the broad northern working pasture.
    # Revisit remaining narrow pockets with smaller groups of low blades
    # when necessary, retaining the same contact and path constraints.
    for attempt in range(2 if compact else 1):
        if attempt:
            rows = rows.copy()
            rows[:, 3] += 1.615
            rows[:, 4] = .767+.043*(rows[:, 4]-.80)
        free = sites.clear[ids] > stock.radius*rows[:, 4]+.016
        available = rows[free]
        factor = (.163 if attempt else .258)*stock.radius
        for first in range(0, len(available), 128):
            block = available[first:first+128]
            if compact:
                # Skip already occupied candidates before sampling hundreds
                # of vertices. Test again at acceptance within each block.
                keep = [space.free(float(row[0]), float(row[1]),
                                   min(.246, max(.052, factor*float(row[4])))) for row in block]
                if not any(keep):
                    continue
                block = block[keep]
            top = np.minimum(shift, -burial-_clearance(ground, block, feet).max(1))
            base = np.maximum(-shift, growth-_clearance(ground, block, crowns).min(1))
            block[:, 2] += np.clip(0., base, top)
            for row in block[base <= top]:
                spacing = min(.246, max(.052, factor*float(row[4])))
                if space.accept(float(row[0]), float(row[1]), spacing):
                    accepted.append(row)
                    if len(accepted) == target:
                        return np.array(accepted)
    raise ValueError(f"{len(accepted)} supported placements for {stock.group.name}, need {target}")


def library(ground, barriers, limit=DEFAULT_COUNT, audit=None, *, reserved=()):
    """Create ordinary Blender prototypes and native patch descriptors.

    Each row is x, y, z, yaw in radians, uniform scale and slopes dz/dx,
    dz/dy. Pass all active XY collision boxes including planted tree trunks.
    Limits above 15,000 retain the original layer and add low grazing.
    """
    if not isinstance(ground, Routed):
        raise ValueError("Apply the village route before fitting the waysides")
    if not 0 <= limit <= MAX_COUNT or int(limit) != limit:
        raise ValueError(f"Choose a wayside instance limit from 0 to {MAX_COUNT}")
    if limit == 0:
        return {}
    sites = _Habitat(ground, barriers, _rebuilt())
    # Keep the candidate order and light levels outside the root zones
    # independent of obstacles from a later pass.
    if reserved:
        clearance, _ = _obstacles(sites.x, sites.y, reserved)
        sites.clear = np.minimum(sites.clear, clearance)
    space = _Spacing()
    result = {}
    coverage = turf.Coverage(sites) if limit > BASE_COUNT else None

    def place(types, build, candidates, amount, mesh_seed, site_seed, *, low=False):
        maximum = sum(n for _, _, n in types)
        previous = 0
        for i, (label, variants, weight) in enumerate(types):
            total = previous+weight
            count = round(total*amount/maximum)-round(previous*amount/maximum)
            previous = total
            if not count:
                continue
            ids, rows = candidates(label, site_seed+i)
            for j in range(variants):
                target = (count+variants-1-j)//variants
                if not target:
                    continue
                stock = build(label, j, mesh_seed+i*7+j)
                positions = _fit(ground, stock, sites, space, ids[j::variants],
                                 rows[j::variants], target, compact=low)
                if coverage is not None and not low:
                    coverage.add(stock, positions)
                obj = stock.finish()
                if obj.name != stock.group.name or obj.name in result:
                    raise ValueError("Repeated wayside library object "+obj.name)
                if audit is not None:
                    audit(obj, stock, positions)
                result[obj.name] = positions.tolist()

    baseline = min(limit, BASE_COUNT)
    place(TYPES, prototype, sites.candidates, baseline, 13680907, 13681081)
    shoots = _shoots(ground, sites, space, baseline)
    if coverage is not None:
        gaps = turf.Gaps(ground, sites, coverage)
        place(turf.TYPES, turf.prototype, lambda label, seed: gaps.candidates(sites, label, seed),
              limit-BASE_COUNT, 13681202, 13681376, low=True)
    if sum(map(len, result.values())) != limit:
        raise ValueError("Missing wayside placement")
    print("WAYSIDE LIBRARY", len(result), "objects,", limit, "placements,", shoots,
          "directly rooted tufts")
    return result
