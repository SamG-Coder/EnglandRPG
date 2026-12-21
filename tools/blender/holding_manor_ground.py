"""Reversible North Manor barn floor, western working yard and Track 1.

W1 figs. 10–11 and pp. 27–31, W6 pp. 30 and 46, W7. Positions and dimensions
of the worn routes are interpretations. Elevations © Environment Agency 2022
under OGL v3.0. See docs/engineering/holding/manor-ground.md.
"""
from dataclasses import dataclass

import numpy as np

from holding_fields import Fields, _key, _retile
from holding_green import LOWER, Street, _patches as _green_patches
from holding_ground import axle
from holding_routes import (_bell, _blend, _box, _corridor, _curve, _distance,
                            _noise, _smooth, _smooth_samples, _tint)


UPPER = (197., 165.)

_AXLE_SEEDS = {"track": 67, "entry": 72, "south": 77, "north": 82}


@dataclass(frozen=True)
class Barn:
    """Plan origin at floor centre, U towards the north door, V to the west."""
    key = "North Manor barn"
    centre: tuple = (-47.95, 129.32, 4.10)
    yaw: float = 96.3
    doors: tuple = (-5.35, 4.)
    length: float = 28.72
    width: float = 8.22

    def xy(self, u, v):
        a = np.radians(self.yaw)
        u, v = np.asarray(u), np.asarray(v)
        return (self.centre[0]+u*np.cos(a)-v*np.sin(a),
                self.centre[1]+u*np.sin(a)+v*np.cos(a))

    def uv(self, x, y):
        a = np.radians(self.yaw)
        x, y = np.asarray(x)-self.centre[0], np.asarray(y)-self.centre[1]
        return x*np.cos(a)+y*np.sin(a), y*np.cos(a)-x*np.sin(a)

    def reserve(self, x, y):
        """Keep tree trunks and unrelated foreground work clear of the approach."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        mask = ((x >= -99.) & (x <= -28.) & (y >= 90.) & (y <= 158.))
        mask |= ((x >= -99.) & (x <= -79.) & (y >= 83.) & (y <= 165.))
        return bool(mask) if mask.ndim == 0 else mask


SITE = Barn()


# The courtyard branch turns between the two small western structures on
# W7. Its precise crossing of the old boundary is a design choice. Carry a
# lighter line into each western opening from one common turning area.
TRACK = ((-85.5, 88.14), (-85.2, 95.5), (-86.57, 103.25), (-87.89, 114.6),
         (-89.29, 128.), (-90.32, 136.87), (-93.38, 147.7), (-95.3, 160.25))
ENTRY = ((-89.29, 128.), (-84.45, 128.07), (-81.08, 128.33),
         (-76.45, 128.68), (-70.9, 128.18), (-65.31, 127.83))
SOUTH = (ENTRY[-1], (-62.37, 127.13), (-58.9, 125.23),
         SITE.xy(SITE.doors[0], 8.20), SITE.xy(SITE.doors[0], SITE.width*.5))
NORTH = (ENTRY[-1], (-62.83, 128.93), (-60.46, 130.64),
         SITE.xy(SITE.doors[1], 8.10), SITE.xy(SITE.doors[1], SITE.width*.5))
WAYS = {"track": TRACK, "entry": ENTRY, "south": SOUTH, "north": NORTH}


def _patches(ground):
    previous = _green_patches(ground, ground.green.active)
    refinement = dict(previous)

    def extra(h, x, y):
        mask = previous[h][1](h, x, y)
        radius = {.125: 1.29, .25: 3.12, .5: 6.8, 1.: 11.}[h]
        i, j = np.searchsorted(x.ravel(), (-111., -19.))
        k, m = np.searchsorted(y.ravel(), (74., 173.))
        xx, yy = x[:, i:j], y[k:m]
        part = mask[k:m, i:j]
        for line in WAYS.values():
            part |= _corridor(xx.ravel(), yy.ravel(), np.asarray(line), radius)
        u, v = SITE.uv(xx, yy)
        apron = _box(u, v, -14.36, 14.36, -4.11, 4.11)
        part |= apron < radius+.82
        for at in SITE.doors:
            part |= _box(u, v, at-1.7, at+1.7, -7.01, 7.24) < radius
        if h >= .25:
            part |= _box(u, v, -14., 13., 4., 32.) < radius
        return mask

    for h, top in ((.125, 164.), (.25, 168.), (.5, 174.), (1., 182.)):
        (left, right, south, north), _ = previous[h]
        refinement[h] = ((left, right, south, max(north, top)), extra)
    if 2. in refinement:
        (left, right, south, north), select = previous[2.]
        refinement[2.] = ((left, right, south, max(north, 188.)), select)
    if 4. in refinement:
        (left, right, south, north), select = previous[4.]
        refinement[4.] = ((left, right, south, max(north, 200.)), select)
    return refinement


class Way(Street):
    """Stationed access line. The courtyard arms are measured eastwards."""

    def __init__(self, key, ground):
        self.key = key
        self.controls = np.asarray(WAYS[key], float).copy()
        self.axis = int(key == "track")
        if self.axis:
            arm = ground.green.roads["1B"]
            self.controls[0, 1] = np.interp(self.controls[0, 0], *arm.xy.T)
        self.xy = _curve(self.controls)
        self.station = np.r_[0., np.cumsum(np.linalg.norm(np.diff(self.xy, axis=0), axis=1))]
        self.length = self.station[-1]
        self.tangent = np.gradient(self.xy, self.station, axis=0)
        self.tangent /= np.linalg.norm(self.tangent, axis=1)[:, None]
        self.keys = self.xy[:, self.axis]
        self.direction = 1.
        if np.min(np.diff(self.keys)) <= 0.:
            raise ValueError("Nonmonotone access "+key)
        self.raw = ground.height(*self.xy.T)
        self.z = _smooth_samples(self.raw, 2.6 if key == "track" else 1.84)
        if key == "track":
            # Ease into the existing verge. The travelled beds of 1B stay put.
            self.z = _blend(self.raw+.034, self.z, _smooth(1.5, 5.7, self.station))


def _traffic(g, ids, x, y, old, clump, grit, chip):
    weighted, mass, bench, worn, tracks, silt = np.zeros((6, len(x)))
    for key, line in g.manor_ways.items():
        use = np.flatnonzero(_distance(x, y, line.controls) < 6.25)
        s, d, crest = line.project(x[use], y[use])
        a, b, c = clump[use], grit[use], chip[use]
        # Two pale tracks in the open, dispersed into a broad foot-worn
        # turning area at the fork. Rain has cut into one shoulder.
        path, gap = axle(d, s, a, seed=_AXLE_SEEDS[key])
        mark = _bell(gap, .135+.011*c)
        uneven = _noise(2.1*d, .46*s, 913)
        rut = mark*(.76+.163*uneven+.072*c)
        drain = _bell(d-1.68-.12*a, .24)*(.62+.23*a+.14*b)
        fade = _smooth(4.23, 1.74, abs(d)+.118*a)
        profile = (crest-.017*d*d-.013*d-.046*rut+.011*_bell(abs(gap)-.201, .08)
                   -.058*drain+.007*c+.004*b-.012*_bell(path, .39))
        if key == "track":
            away = _smooth(1.82, 4.54, abs(y[use]-ENTRY[0][1]))
            bank = _bell(abs(d+.107*a)-2.59, .735)*(.188+.021*a+.017*c)
            profile += bank*away*_smooth(4.1, 8.3, s)
            fade *= _smooth(line.length, line.length-8., s)
        width = 1.29+.102*a+.105*_noise(.48*d, .135*s, 297)
        wear = _smooth(width+.49, width-.22, abs(d)+.115*c+.066*b)
        weight = fade*(.17+.83*_bell(d, 1.57))
        weighted[use] += profile*weight
        mass[use] += weight
        for field, value in ((bench, fade), (worn, fade*wear),
                             (tracks, fade*rut), (silt, fade*drain)):
            field[use] = np.maximum(field[use], value)
    touch = y < 97.
    _, cross, _ = g.green.roads["1B"].project(x[touch], y[touch])
    bench[touch] *= _smooth(1.23, 3.53, abs(cross))
    worn[touch] *= _smooth(1.07, 1.23, abs(cross))
    height = _blend(old, weighted/np.maximum(mass, 1.e-12), bench)
    # Abrasion by the gate and a short, broad sweep where carts turn.
    turn = _smooth(5.72, 1.33, np.hypot(.79*(x+65.), y-128.)+.21*clump)
    worn = np.maximum(worn, turn*(.856+.084*grit))
    tracks *= 1.-.76*turn
    soil = _tint((.145, .093, .054), (.311, .243, .160),
                 np.clip(.519+.237*clump+.141*chip+.126*grit, 0., 1.))
    soil = _tint(soil, (.092, .064, .042), np.minimum(.92, .77*tracks+.56*silt))
    finish = np.column_stack((soil, .014+.009*tracks+.019*silt,
                              .773-.114*tracks-.142*silt+.041*chip))
    g.surface[ids] = _tint(g.surface[ids], finish, worn)
    g._cover[ids] *= 1.-worn
    g.sward[ids] *= 1.-worn
    return height


def _yard(g, ids, x, y, old, clump, grit, chip):
    u, v = SITE.uv(x, y)
    h, w = SITE.length*.5, SITE.width*.5
    level = SITE.centre[2]
    axis = np.minimum(abs(u-SITE.doors[0]), abs(u-SITE.doors[1]))
    hull = _box(u, v, -h, h, -w, w)
    threshold = _box(axis, abs(v), 0., 1.71, w-.17, w+.943)
    nose = _box(u, v, h-.2, h+.94, -.934, .934)
    floor = np.minimum.reduce((hull, threshold, nose))
    # The broad west entrances were worn. Shorter runs on the opposing
    # side retain a gravel sill even in the trial with blocked doors.
    gate = _smooth(2.857, 1.433, axis+.136*chip+.078*grit)
    west = gate*_smooth(3.3, 4.28, v)*_smooth(12.14, 7.96, v)
    east = gate*_smooth(-3.3, -4.28, v)*_smooth(-9.21, -5.62, v)
    service = _smooth(1.54, .695, abs(v+.104*chip))*_smooth(h-.62, h+.24, u)
    service *= _smooth(h+4.72, h+1.83, u)
    if g.manor_blocked:
        east *= _smooth(-6.1, -4.7, v)
    outside = _smooth(.18, .93, floor)
    wear = np.maximum.reduce((west, east, service))
    step = _smooth(.151, 1.739, floor)
    wash = -.051*outside + step*(.008*clump+.009*chip+.006*grit)
    point = level+wash
    # Flare the threshold grades on the rising side of the yard. Fade
    # into the measured slope before meeting the main manor buildings.
    length = _blend(3.71, 5.66, gate*_smooth(2., w, abs(v)))
    height = _blend(point, old, _smooth(.224, length, floor))
    court = _smooth(2.25, 9.43, v)*_smooth(27.1, 14., v)*_smooth(13.57, 6.7, abs(u))
    foot = _smooth(1.31, .249, floor+.11*chip+.057*grit)
    scuff = _smooth(.93, .136, floor)
    worn = np.maximum.reduce((foot, wear, (.461+.184*clump+.092*chip)*court))
    # A mix of gritty, light chalk and tread-darkened loam marks the
    # trampled shell around the doors. Drier clay continues under cover.
    salt = _noise(x/.107+.08*grit, y/.143, 681)
    soil = _tint((.119, .081, .049), (.261, .188, .101),
                 np.clip(.541+.238*clump+.123*grit+.178*chip, 0., 1.))
    rubble = np.clip(.282+.338*salt+.114*chip-.161*clump, 0., .76)
    soil = _tint(soil, (.393, .314, .222), rubble*np.maximum(wear, .69*foot))
    soil = _tint(soil, (.146, .098, .057), .75*_smooth(.11, .01, hull))
    finish = np.column_stack((soil, .011+.007*wear+.003*scuff,
                              .79-.079*wear+.04*chip+.029*salt))
    g.surface[ids] = _tint(g.surface[ids], finish, worn)
    g.sward[ids] *= 1.-worn
    g._cover[ids] *= 1.-np.maximum(worn, scuff)
    return height


def apply(ground, blocked=False):
    """Add after the green layout. Match blocked to the east doorway trial."""
    if "green" not in vars(ground) or "manor" in vars(ground):
        raise ValueError("Apply one barn study after holding_green")
    result = object.__new__(type(ground))
    result.__dict__.update(vars(ground))
    result.manor = SITE
    result.manor_blocked = bool(blocked)
    result.manor_ways = {k: Way(k, ground) for k in WAYS}
    xx, yy, z = _retile(result, ground, _patches(ground))
    before = z.copy()
    ids = np.flatnonzero((xx > -104.) & (xx < -26.) & (yy > 81.) & (yy < 166.))
    x, y = xx[ids], yy[ids]
    a, b = SITE.uv(x, y)
    clump = _noise(.654*a, .452*b, 669)
    grit = _noise(5.11*a+.181*clump, 6.45*b, 671)
    chip = _noise(2.45*a+.141*grit, 2.08*b, 673)
    h = _traffic(result, ids, x, y, z[ids].astype(float), clump, grit, chip)
    z[ids] = _yard(result, ids, x, y, h, clump, grit, chip)
    for layer, previous in zip(result.levels, ground.levels):
        centres, q = layer.centre, layer.diagonal
        matched = np.isin(_key(xx[centres], yy[centres]), _key(*ground.xyz[previous.centre, :2].T))
        active = ~matched | (z[q] != before[q]).any(1) | (z[centres] != before[centres])
        fields = [z, result.surface, result._cover, result.sward]
        if isinstance(result, Fields):
            fields.extend((result._cut, result._arable))
        for field in fields:
            field[centres[active]] = field[q[active]].mean(1)
    result.xyz = np.column_stack((xx, yy, z)).astype("f")
    return result
