"""Short growth between the existing September tussocks and worn earth.

Use measured gaps between the first set of placed roots, independent seeds
and separate meshes. All blades retain their own fitted ground contacts.
"""
import numpy as np

from holding_local_plants import Patch
from holding_margins import BLADE, STRAW, TAU, UP, _along, _bearing, _mix, _unit
from holding_routes import _box, _noise, _smooth, church_uv


# Name, variants, maximum placements. Each type has a different footprint,
# density and proportion of torn or turned tips.
TYPES = (
    ("Scattered blades", 4, 4250),
    ("Cropped tufts", 3, 2900),
    ("Short runners", 3, 2220),
    ("Bent tips", 2, 1630),
)


def _spread(rng, n, extent, groups):
    """Thin out towards ragged, non-circular ends without planting a grid."""
    theta = rng.uniform(0., TAU, n)
    edge = np.sqrt(rng.uniform(.002, 1., n))
    wave = .86+.086*np.sin(theta*3.1)+.064*np.cos(theta*5.7+.58)
    p = _along(theta, edge*wave)
    if groups:
        # Additional blades between weakly clustered, asymmetric groups
        # soften the transition to the exposed turf on the outside.
        i = rng.integers(0, groups, size=n-groups)
        fraction = rng.uniform(.15, .85, (len(i), 1))
        p[groups:] += (p[i]-p[groups:])*fraction
    p[:, 0] *= extent[0]
    p[:, 1] *= extent[1]
    return p, edge


def _runners(rng, index):
    """Several low, broken, creeping lines, offset from one another."""
    n = 81
    x = rng.uniform(-.48, .48, n)
    group = rng.integers(0, 5, n)
    y = .046*(group-2)+.044*np.sin(8.4*x+group+.91*index)
    y += .036*np.sin(14.*x)+rng.normal(0., .031, n)
    xy = np.column_stack((x, y, np.zeros(n)))
    return xy, np.hypot(x/.622, y/.302)


def _leaves(batch, rng, bases, edge, count, height, crushed, fade):
    # The short shoots are paler than the shaded bases of upright tussocks.
    # An older outside blade usually slopes away from the younger centre.
    n = len(bases)*count
    turn = rng.uniform(0., TAU, len(bases)).repeat(count)
    ranks = np.arange(n) % count
    age = ranks/(count-1.)
    wind = rng.uniform(-.45, .45, len(bases)).repeat(count)
    angle = turn+ranks*2.397+rng.normal(0., .186, n)
    spread = (.004+.009*age)*rng.uniform(.65, 1.37, n)
    origin = np.repeat(bases, count, axis=0)+_along(angle, spread)
    size = height*(1.-.22*edge**2)*rng.uniform(.81, 1.29, len(bases))
    size = size.repeat(count)*rng.uniform(.73, 1.15, n)
    torn = rng.random(n) < crushed
    size *= np.where(torn, .86, 1.)
    # A deep basal sheath lets each tuft follow an uneven sward. Begin
    # the visible bend above the root, preserving a narrow footprint.
    length = np.maximum(.043, size)
    t = np.array([0., .16, .45, .76, 1.])
    roll = rng.uniform(-.82, .81, (n, 1))
    az = angle[:, None]+roll*t**1.71
    lay = rng.uniform(.073, .44, n)+.52*age
    rise = length[:, None]*(1.29*t-.28*t*t-.53*lay[:, None]**2*t**3)
    rise[:, 0] = -.045
    reach = length[:, None]*(.037*t+lay[:, None]*t**1.52)
    line = origin[:, None]+_along(az, reach)+UP*rise[:, :, None]
    line += _along(wind[:, None], length[:, None]*.142*t**1.81)
    axis = _unit(np.gradient(line, axis=1))
    face = _unit(np.cross(_bearing(az+np.pi*.5+roll*t), axis))
    side = np.cross(axis, face)
    width = rng.uniform(.00163, .00323, (n, 1))*(.78+.31*np.sin(np.pi*t)-.71*t**3)
    width[torn, -1] = width[torn, -2]*rng.uniform(.37, .92, torn.sum())
    rib = line+face*(width*(.394-.21*t))[:, :, None]
    horizontal = side*width[:, :, None]
    blade = np.stack((line-horizontal, rib, line+horizontal), axis=2)
    bite = axis[:, -1]*rng.uniform(-.0036, .0036, (n, 1))*torn[:, None]
    blade[:, -1, 0] -= bite
    blade[:, -1, 2] += .54*bite

    ageing = np.repeat(rng.uniform(fade-.19, fade+.18, len(bases)), count)
    dry = np.clip(ageing+.182*age+rng.normal(.0, .091, n), 0., 1.)
    dead = rng.random(n) < .201*dry
    live = _mix([.063, .124, .026], [.207, .189, .072], dry)
    straw = _mix([.169, .117, .044], [.336, .246, .106], dry)
    tint = _mix(live[:, None], straw[:, None], .59*dry[:, None]*_smooth(.53, 1., t))
    tint[dead] = straw[dead, None]
    tint *= np.array([.58, .783, .928, 1.067, 1.219])[:, None]
    tint = tint[:, :, None]*np.array([.947, 1.094, .931])[:, None]
    for mask, material in ((~dead, BLADE), (dead, STRAW)):
        batch.add(blade[mask], tint[mask], material, .012, .801)


def prototype(label, index, seed):
    rng = np.random.default_rng(seed)
    stock = Patch(label, index)
    if label == "Scattered blades":
        points, edge = _spread(rng, 149, (.892, .649), 0)
        _leaves(stock, rng, points, edge, 5, (.063, .074, .053, .068)[index], .73, .378)
    elif label == "Cropped tufts":
        points, edge = _spread(rng, 119, (.655, .461), 28)
        _leaves(stock, rng, points, edge, 5, (.082, .069, .077)[index], .59, .296)
    elif label == "Short runners":
        points, edge = _runners(rng, index)
        _leaves(stock, rng, points, edge, 6, (.058, .063, .072)[index], .68, .451)
    elif label == "Bent tips":
        points, edge = _spread(rng, 74, (.281, .176), 18)
        _leaves(stock, rng, points, edge, 6, (.073, .091)[index], .41, .334)
    else:
        raise KeyError(label)
    v = np.concatenate(stock.group.points)
    stock.radius = float(np.hypot(v[:, 0], v[:, 1]).max())
    return stock


class Coverage:
    """Count the existing blade feet near potential grazing sites.

    Accumulate actual transformed centres in a temporary 12.5 cm raster.
    Use integral images for the two search distances. No raster point is
    used as a plant location and the raster never leaves the exporter.
    """
    def __init__(self, sites):
        self.px = 8.
        self.ox = int(np.floor(sites.x.min()*self.px))-24
        self.oy = int(np.floor(sites.y.min()*self.px))-24
        self.w = int(np.ceil(sites.x.max()*self.px))-self.ox+24
        self.h = int(np.ceil(sites.y.max()*self.px))-self.oy+24
        self.counts = np.zeros((self.h, self.w), "i4")

    def add(self, stock, rows):
        if stock.label == "Chalk":
            return
        u, v = np.concatenate(stock.feet)[:, :2].T
        for first in range(0, len(rows), 160):
            x, y, _, yaw, scale, _, _ = rows[first:first+160].T[:, :, None]
            a, b = scale*np.cos(yaw), scale*np.sin(yaw)
            i = np.floor((x+a*u-b*v)*self.px).astype("i4")-self.ox
            j = np.floor((y+b*u+a*v)*self.px).astype("i4")-self.oy
            np.add.at(self.counts, (j, i), 1)

    def sample(self, sites):
        count = self.counts
        count.cumsum(1, dtype="i4", out=count)
        count.cumsum(0, dtype="i4", out=count)
        i = np.floor(sites.x*self.px).astype("i4")-self.ox
        j = np.floor(sites.y*self.px).astype("i4")-self.oy

        def square(radius):
            a, b = i-radius-1, i+radius
            c, d = j-radius-1, j+radius
            return count[d, b]-count[d, a]-count[c, b]+count[c, a]

        fine, coarse = square(1), square(6)
        self.counts = None
        return fine, coarse


class Gaps:
    """A second, decorrelated sample of clear locations around the village."""
    def __init__(self, ground, sites, coverage):
        fine, coarse = coverage.sample(sites)
        # The shorter plants follow both broad bare slopes and seams
        # between the dark, taller groups. Preserve runs of exposed chalk.
        self.open = _smooth(61., 1., fine)
        self.light = _smooth(1510., 60., coarse)
        self.edge = _smooth(42., 450., coarse)*_smooth(2170., 341., coarse)
        x, y = sites.x, sites.y
        u, v = church_uv(x, y)
        church = _smooth(8.1, .67, _box(u, v, -17., 15.5, -22.5, 11.5))
        manor = np.zeros(len(x))
        if hasattr(ground, "manor"):
            u, v = ground.manor.uv(x, y)
            manor = _smooth(7.4, .41, _box(u, v, -26., 16., -7.8, 20.1))
        self.priority = .093+church+.947*manor

    def candidates(self, sites, label, seed):
        rng = np.random.default_rng(seed)
        near = _smooth(1.3, .19, np.minimum(sites.tread, sites.wall))
        occupied = self.open*(.09+.91*self.light)
        wear = _smooth(.367, .863, sites.surface)
        if label == "Scattered blades":
            weight = (.014+occupied)*wear*_smooth(.70, 1.57, sites.tread)
        elif label == "Cropped tufts":
            weight = (.041+occupied+.39*self.edge*self.open)*wear
        elif label == "Short runners":
            weight = (.053+occupied+.57*self.edge*self.open)*(.47+.73*near)*wear
        else:
            weight = (.056+occupied+.55*self.edge*self.open)*(.23+near)
            weight *= _smooth(.217, .62, sites.surface)
        slope = np.hypot(sites.gx, sites.gy)
        weight *= self.priority*_smooth(.552, .241, slope)
        ids = np.flatnonzero(sites.available & (weight > .001))
        x, y = sites.x[ids], sites.y[ids]
        group = .72*_noise((x+y)/2.6, (y-x)/3.9, seed)+.28*_noise(x/.42, y/.38, seed+31)
        density = .43+.57*_smooth(-.51, .58, group)
        rank = rng.exponential(size=len(ids))/(weight[ids]*density)
        ids = ids[np.argsort(rank)]
        angle = rng.uniform(-np.pi, np.pi, len(ids))
        scale = rng.uniform(.8, 1.195, len(ids))
        rows = np.column_stack((sites.x[ids], sites.y[ids], sites.z[ids], angle,
                                scale, sites.gx[ids], sites.gy[ids]))
        return ids, rows
