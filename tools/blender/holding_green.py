"""Access around Wharram Percy's green, with reversible individual building pads.

The positions are a reconstruction in metres east, north and up. W1 figs.
9 and 14–16, W6 and W7 establish relative positions and alternatives. The
surface follows the modern EA grid where appropriate. © Environment Agency
2022, OGL v3.0. See docs/engineering/holding/green.md.
"""
from dataclasses import dataclass

import numpy as np

import holding_cartway
from holding_fields import Fields, _REFINEMENT, _key, _retile
from holding_routes import (Routed, _bell, _blend, _box, _corridor, _curve, _distance,
                            _noise, _smooth, _smooth_samples, _survey, _tint)


HEAD = (16.3, 59.9)
FORK = (17.9, -39.5)
LOWER = (-201., -327.)
UPPER = (197., 126.)

# Independent wear histories. Heavier traffic leaves less of the crown
# intact on the green and through the links than on the open approaches.
_CARTWAYS = {"1B": (12, .63), "1C": (44, .91), "2B": (91, .64),
             "4": (112, .96), "link": (128, .96)}

# These are interpreted stations, chosen on cross sections of the survey.
# On 2B the narrow low bench at the foot of the scar lies several metres
# downhill of a first reading from the small-scale plan.
STATIONS = {
    "1B": ((-192., 114.), (-183., 101.), (-167.1, 95.), (-109.2, 90.1),
           (-55.1, 85.6), (-29.2, 82.7), (-5.5, 76.4), (5.6, 72.4), (12.6, 66.7), HEAD),
    "1C": (HEAD, (21.1, 51.2), (22.3, 41.8), (26.8, 30.3), (28.5, 19.9),
           (29.1, 7.6), (28.1, -8.6), (25., -19.8), (22.4, -31.4), FORK),
    "2B": (FORK, (32.8, -26.3), (41.8, -16.5), (57.8, -4.7), (71.5, 7.2),
           (85.9, 15.5), (99.9, 24.3), (117.3, 32.7), (131.6, 39.1),
           (146.7, 46.7), (165.2, 60.2), (175.8, 71.2), (187., 81.5)),
    "3": (HEAD, (41.1, 62.3), (53.1, 62.), (74., 66.4), (103.3, 66.9),
          (120.5, 71.4), (140.3, 79.8), (146.4, 88.4)),
    "4": ((2.95, 33.), (5.64, 42.), (9.7, 48.), (12.5, 54.), HEAD),
    # A short connecting tread at the lower end of the study. The rest
    # of Track 5a and the possible alternatives farther west remain open.
    "link": (FORK, (13.1, -41.6), (8.1, -43.4), (3.2, -45.9), (-2.7, -47.8)),
}


@dataclass(frozen=True)
class Plot:
    """An optional working hypothesis. Positive U follows the long wall."""

    key: str
    road: str
    centre: tuple
    yaw: float
    length: float
    width: float
    door: float
    side: int
    frontage: float

    @property
    def gate(self):
        """U of the gable-side branch into the rear working yard."""
        return -.5*self.length-1.35

    def xy(self, u, v):
        angle = np.radians(self.yaw)
        axis, across = np.cos(angle), np.sin(angle)
        u, v = np.asarray(u), np.asarray(v)
        return self.centre[0]+axis*u-across*v, self.centre[1]+across*u+axis*v

    def uv(self, x, y):
        dx, dy = np.asarray(x)-self.centre[0], np.asarray(y)-self.centre[1]
        angle = np.radians(self.yaw)
        axis, across = np.cos(angle), np.sin(angle)
        return axis*dx+across*dy, axis*dy-across*dx


# Identifiers are project references, independent of numbered earthworks.
# Only explicitly selected plots acquire floors, paths or yard wear.
PLOTS = {
    p.key: p for p in (
        Plot("E1", "2B", (46., -22.9, -9.47), 47.7, 11., 4.50, -1.04, 1, 18.7),
        Plot("E2", "2B", (60.4, -10.3, -10.64), 39.4, 11., 4.50, -.8, 1, 18.1),
        Plot("E3", "2B", (90.2, 11.1, -13.52), 33.7, 11., 4.50, .9, 1, 19.3),
        Plot("N1", "3", (36.7, 70.6, -.42), 3.3, 11., 4.50, .65, -1, 19.7),
        Plot("N2", "3", (55.9, 68.9, -1.21), 12.3, 11., 4.50, -.95, -1, 18.4),
        Plot("N3", "3", (77.3, 72.7, -3.10), 7.4, 11., 4.50, .75, -1, 20.2),
    )
}


def _prior(ground):
    if "oven_trial" in vars(ground):
        import holding_oven_ground as oven
        return oven._patches(ground, *oven.SITES[ground.oven_trial][:2])
    return _REFINEMENT if isinstance(ground, Fields) else {}


def _patches(ground, active):
    prior = _prior(ground)
    result = dict(prior)

    def extra(h, x, y):
        selected = np.zeros((len(y), x.size), bool)
        if h in prior:
            # Evaluate existing work on its own grid. This keeps the long
            # thin pond collar out of the memory cost of the northern arm.
            (l, r, s, n), select = prior[h]
            i, j = np.searchsorted(x.ravel(), (l, r))
            k, m = np.searchsorted(y.ravel(), (s, n))
            selected[k:m, i:j] = select(h, x[:, i:j], y[k:m])
        radius = {.125: 1.24, .25: 3.55, .50: 7.8, 1.: 11.}[h]
        for key, controls in STATIONS.items():
            width = radius if key != "3" else .77*radius
            more = _corridor(x.ravel(), y.ravel(), np.asarray(controls), width)
            if key == "4":
                more &= y > 40.5
            selected |= more
        for plot in active:
            u, v = plot.centre[:2]
            reach = radius+3.2
            i, j = np.searchsorted(x.ravel(), (u-reach-8., u+reach+8.))
            k, m = np.searchsorted(y.ravel(), (v-reach-8., v+reach+8.))
            a, b = plot.uv(x[:, i:j], y[k:m])
            selected[k:m, i:j] |= ((abs(a) < .5*plot.length+radius+1.) &
                                   (abs(b) < .5*plot.width+reach))
        return selected

    for h, bounds in (
            (.125, (-198., 192., -135., 120.)),
            (.25, (-204., 198., -140., 126.)),
            (.50, (-212., 206., -150., 134.)),
            (1., (-224., 218., -164., 146.))):
        left, right, south, north = bounds
        if h in prior:
            (lo, hi, base, top), _ = prior[h]
            left, right = min(left, lo), max(right, hi)
            south, north = min(south, base), max(north, top)
        result[h] = ((left, right, south, north), extra)
    for h, bounds in ((2., (-232., 228., -168., 152.)), (4., (-240., 240., -176., 160.))):
        if h not in result:
            result[h] = (bounds, lambda step, x, y: False)
    return result


class Street:
    """A monotone measured route with a signed transverse coordinate."""

    def __init__(self, key, ground, datum):
        self.key = key
        self.controls = np.asarray(STATIONS[key], float)
        self.xy = _curve(self.controls)
        if key == "4":
            x, y = self.xy.T
            x[:] = _blend(ground.lane_x(y), x, _smooth(37., 48., y))
        if key == "link":
            end = self.xy[-1]
            self.xy[:, 0] += (_smooth(5., -2., self.xy[:, 0])*
                              (ground.lane_x(end[1])-end[0]))
        self.station = np.r_[0., np.cumsum(np.linalg.norm(np.diff(self.xy, axis=0), axis=1))]
        self.length = self.station[-1]
        self.tangent = np.gradient(self.xy, self.station, axis=0)
        self.tangent /= np.linalg.norm(self.tangent, axis=1)[:, None]
        # Use easting on the transverse approaches and northing on the
        # green. The subsequent projection is orthogonal in world metres.
        self.axis = int(key in ("1C", "4"))
        self.direction = np.sign(self.xy[-1, self.axis]-self.xy[0, self.axis])
        self.keys = self.direction*self.xy[:, self.axis]
        if np.min(np.diff(self.keys)) <= 0.:
            raise ValueError("Nonmonotone branch "+key)
        self.raw = _survey(ground.dtm, *self.xy.T)
        z = _smooth_samples(self.raw, 3.1 if key != "3" else 2.6)
        # Neighbouring arms share the tangent plane of each junction.
        for node, level, du, dv in datum:
            x, y = self.xy.T
            a, b = x-node[0], y-node[1]
            z = _blend(z, level+du*a+dv*b, _smooth(10.6, 3.2, np.hypot(a, b)))
        if key == "4":
            old = ground.height(*self.xy.T)
            z = _blend(old+.013, z, _smooth(37., 46., self.xy[:, 1]))
        elif key == "link":
            # A monotone cubic joins the fork to the west frontage across
            # a modern scarp. Match the crossfall at the old wheel beds.
            span = self.length-1.55
            at = np.interp(span, self.station, self.xy[:, 1])
            join = ground.height(ground.lane_x(at)+1.55, at)+.028
            u = np.clip(self.station/span, 0., 1.)
            rise = (z[1]-z[0])/self.station[1]
            z = (_blend(z[0], join, _smooth(0., 1., u))
                 + span*u*(1.-u)*((1.-u)*rise-.091*u))
        self.z = z

    def at(self, s):
        """Local XYZ at distance s in metres along the plan."""
        return tuple(np.interp(s, self.station, value) for value in (*self.xy.T, self.z))

    def project(self, x, y):
        """Station, signed distance to the right and nominal surface grade."""
        x, y = np.broadcast_arrays(x, y)
        s = np.interp((x, y)[self.axis]*self.direction, self.keys, self.station)
        for _ in range(4):
            a, b = (np.interp(s, self.station, line) for line in self.xy.T)
            u, v = (np.interp(s, self.station, axis) for axis in self.tangent.T)
            s = np.clip(s+(x-a)*u+(y-b)*v, 0., self.length)
        a, b, z = self.at(s)
        right = (x-a)*v-(y-b)*u
        distance = np.hypot(x-a, y-b)
        return s, np.where(right >= 0., distance, -distance), z


class Network:
    """Geometric controls and development reserves for this scenario."""

    def __init__(self, ground, selected):
        self.plots = PLOTS.copy()
        self.active = tuple(PLOTS[name] for name in selected)
        self.nodes = [(HEAD, float(_survey(ground.dtm, *HEAD))-.041, -.052, .018),
                      (FORK, float(_survey(ground.dtm, *FORK))-.066, -.127, .085)]
        self.roads = {key: Street(key, ground, self.nodes) for key in STATIONS}

    def approach(self, key, via_gate=False):
        """Station and local V on the lane at a door or yard approach."""
        plot = self.plots[key]
        line = self.roads[plot.road]
        u, v = plot.uv(*line.xy.T)
        across = plot.gate if via_gate else plot.door
        if np.min(np.diff(u)) <= 0. or not u[0] < across < u[-1]:
            raise ValueError("Ambiguous lane crossing at "+key)
        return float(np.interp(across, u, line.station)), float(np.interp(across, u, v))

    def reserve(self, x, y, include_plots=True):
        """Boolean envelope for tree clearance, including room for future yards."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        mask = np.zeros_like(x, dtype=bool)
        for road in self.roads.values():
            low, high = road.controls.min(0)-7., road.controls.max(0)+7.
            possible = (low[0] <= x) & (x <= high[0]) & (low[1] <= y) & (y <= high[1])
            if np.any(possible):
                mask[possible] |= _distance(x[possible], y[possible], road.controls) < 5.6
        if include_plots:
            for plot in self.plots.values():
                u, v = plot.uv(x, y)
                mask |= ((abs(u) < plot.frontage*.5+1.) & (v*plot.side > -14.) & (v*plot.side < 8.))
        return bool(mask) if mask.ndim == 0 else mask


def _release(g, x, y, z):
    # Recover the verge under the earlier provisional continuation of
    # the frontage. Its southern end still meets the original wheel beds.
    ids = np.flatnonzero((y > 44.) & (y < 138.) & (x > -4.) & (x < 30.))
    a, b = x[ids], y[ids]
    d = abs(a-g.lane_x(b))
    amount = _smooth(44., 49., b)*_smooth(6.8, 4.3, d)
    clump = _noise(a/1.21, b/1.75, 47)
    patch = _noise((a+b)/9., (b-a)/9., 36)
    dry = np.clip(.52+.34*patch+.18*clump, 0., 1.)
    tint = _tint((.059, .097, .023), (.147, .139, .043), dry)
    surface = np.column_stack((tint, .009+.001*clump, .815+.041*clump))
    g.surface[ids] = _tint(g.surface[ids], surface, amount)
    g._cover[ids] = _blend(g._cover[ids], np.clip(.88+.14*patch+.21*clump, 0., 1.), amount)
    g.sward[ids] = _blend(g.sward[ids], 1., amount)
    z[ids] = _blend(z[ids], _survey(g.dtm, a, b)+.017*clump, amount)


def _traffic(g, road, x, y, old, clump, chip, grit):
    s, right, level = road.project(x, y)
    key = road.key
    d = -right if key in ("1B", "1C", "link") else right
    distance = abs(d)
    # Secondary access along the edge of the escarpment receives lighter
    # traffic. The broader lanes carry wheels with some grass between.
    if key == "3":
        side = abs(d+.067*chip+.045*clump)
        bench = level-.032*d-.017*d*d+.012*chip+.006*grit
        wear = _smooth(1.35, .48, side+.077*grit)
        track = _bell(side-.38, .241)*wear
        damp = _bell(side-1.24, .231)*.49
        height = _blend(old, bench-.018*track-.024*damp, _smooth(3.35, 1.16, side))
        lime = wear*(.21+.108*chip+.037*grit)+.042*track
        roots = np.zeros_like(d)
    else:
        seed, traffic = _CARTWAYS[key]
        height, wear, track, damp, lime, roots = holding_cartway.section(
            old, road, s, d, level+.026*d, clump, chip, grit, seed=seed, traffic=traffic)
        roots *= _smooth(2., 6., np.minimum(s, road.length-s))
        if key == "link":
            # The short tread connects two turning areas.
            roots *= .25
        if key in ("1B", "2B"):
            # A low ridge of thrown-up material survives beside the older
            # hollow, interrupted by later use on the downhill side.
            ridge = (.115+.037*clump+.024*chip)*_bell(d+3.46+.24*clump, .87)
            height += ridge*_smooth(6.1, 5.05, distance)
    influence = _smooth(6.24, 4.16, distance)
    if key == "1B":
        influence *= _smooth(0., 12., s)
    elif key in ("2B", "3"):
        influence *= _smooth(road.length, road.length-12., s)
    elif key == "4":
        influence *= _smooth(40.5, 44., y)
    worn = influence*wear
    if key == "link":
        # Approach only the verge of the old frontage. Its centre, gate
        # levels, grooves and all the oven trial surfaces stay at grade.
        cross = x-g.lane_x(y)
        oven = _smooth(1., 3.1, _box(x, y, 4., 17., -58.5, -51.5))
        influence *= _smooth(1.16, 2.42, cross)*oven
        worn *= _smooth(1.13, 1.49, cross)*oven
    weight = influence*(.14+.86*_bell(distance, 1.75))
    return holding_cartway.Section(height, worn, track, damp, lime, roots), influence, weight


def _turns(net, node, x, y, chip, grit):
    """Overlapping cart sweeps between the actual arms of the junction.

    Each quadratic meets both approach directions. These are suggestions
    of traffic through a shared apron, not new routes on the plan.
    """
    def arm(key, end=False):
        road = net.roads[key]
        return np.array(road.at(road.length-5.6 if end else 5.6)[:2])

    if node == HEAD:
        start, through, branch = arm("1B", True), arm("1C"), arm("4", True)
    else:
        start, through, branch = arm("link"), arm("2B"), arm("1C", True)
    t = np.linspace(0., 1., 33)[:, None]
    pressure = np.zeros_like(x)
    for end, usage in ((through, 1.), (branch, .66)):
        curve = (1.-t)**2*start+2.*(1.-t)*t*node+t*t*end
        gap = _distance(x, y, curve)-.75+.042*chip+.024*grit
        trail = _bell(gap, .184+.024*chip)*(.78+.21*chip+.13*grit)
        pressure = np.maximum(pressure, usage*trail)
    return np.minimum(pressure, 1.)


def _streets(g, xx, yy, z):
    net = g.green
    ids = np.flatnonzero((xx > -200.) & (xx < 195.) & (yy > -54.) & (yy < 122.))
    x, y = xx[ids], yy[ids]
    selected = np.zeros(len(ids), bool)
    for road in net.roads.values():
        start, end = road.controls.min(0)-9., road.controls.max(0)+9.
        ok = (x > start[0]) & (x < end[0]) & (y > start[1]) & (y < end[1])
        selected[ok] |= _distance(x[ok], y[ok], road.controls) < 8.5
    ids, x, y = ids[selected], x[selected], y[selected]
    old = z[ids].astype(float)
    mass, total, worn, exposed, mark, wet, chalk, bench = np.zeros((8, len(ids)))
    u, v = .62*x+.79*y, .79*x-.62*y
    clump = _noise(u/1.73, v/1.35, 63)
    chip = _noise((u+.08*clump)/.42, v/.34, 64)
    grit = _noise((u+.11*chip)/.151, v/.173, 65)
    for road in net.roads.values():
        use = np.flatnonzero(_distance(x, y, road.controls) < 8.5)
        lane, strength, weight = _traffic(
            g, road, x[use], y[use], old[use], clump[use], chip[use], grit[use])
        mass[use] += weight
        total[use] += weight*lane.height
        worn[use] = np.maximum(worn[use], lane.wear)
        exposed[use] = np.maximum(exposed[use], lane.wear*(1.-lane.roots))
        bench[use] = np.maximum(bench[use], strength)
        for field, value in ((mark, lane.pressure), (wet, lane.damp), (chalk, lane.chalk)):
            field[use] = np.maximum(field[use], strength*value)
    target = total/np.maximum(mass, 1.e-12)
    height = _blend(old, target, bench)
    for node, level, east, north in net.nodes:
        a, b = x-node[0], y-node[1]
        r = np.hypot(a, b)
        blend = _smooth(5.2, 1.71, r)
        tangent = level+east*a+north*b+.013*clump+.008*chip+.004*grit
        height = _blend(height, tangent, blend)
        apron = _smooth(3.05, 1.57, r+.14*chip+.075*grit)
        worn = np.maximum(worn, apron)
        exposed = np.maximum(exposed, apron)
        mark *= 1.-.68*blend
        chalk += .105*blend*(1.+.37*chip)
        local = np.flatnonzero(blend > 0.)
        sweep = blend[local]*_turns(net, node, x[local], y[local], chip[local], grit[local])
        height[local] -= .013*sweep
        mark[local] += .28*sweep
        wet[local] = np.maximum(wet[local], .105*sweep)
        exposed[local] = np.maximum(exposed[local], sweep)
        worn[local] = np.maximum(worn[local], sweep)
    dry = np.clip(.44+.27*clump+.21*chip+.096*grit, 0., 1.)
    soil = _tint((.151, .101, .054), (.235, .172, .099), dry)
    soil = _tint(soil, (.363, .293, .207), np.clip(chalk, 0., .87))
    soil = _tint(soil, (.116, .081, .049), mark)
    soil = _tint(soil, (.084, .054, .032), wet)
    soil *= (1.+.039*clump+.044*chip+.048*grit)[:, None]
    surface = np.column_stack((soil, .013+.007*mark+.026*wet,
                               .757-.086*mark-.155*wet+.041*chip))
    g.surface[ids] = _tint(g.surface[ids], surface, exposed)
    g._cover[ids] *= 1.-worn
    g.sward[ids] *= 1.-exposed
    if isinstance(g, Fields):
        # Keep room for a laden animal beside the cropped margin too.
        for field in (g._cut, g._arable):
            field[ids] *= 1.-bench
    z[ids] = height


def _plot(g, plot, xx, yy, z):
    x0, y0, level = plot.centre
    ids = np.flatnonzero((abs(xx-x0) < 19.) & (abs(yy-y0) < 19.))
    x, y = xx[ids], yy[ids]
    u, v = plot.uv(x, y)
    v *= plot.side
    h, w = .5*plot.length, .5*plot.width
    gap, side = plot.door, plot.gate
    line = g.green.roads[plot.road]
    _, d, crest = line.project(x, y)
    lane = np.maximum(0., d*plot.side)
    pad = _box(u, v, -h, h, -w, w)
    lip = _box(u, v, gap-1., gap+1., -w-.71, w+.71)
    dist = np.minimum(pad, lip)
    clod = _noise(u/.78, v/.71, 50)
    grit = _noise(u/.17, v/.24, 51)
    scuff = _noise(v/.39, u/.35+.12*clod, 70)
    # Take the sill and both wall lines through the interpolation collar
    # at full height. A shallow front slope meets the crossfall of the lane.
    throat = _smooth(.20, .99, dist)
    approach = _smooth(1.25, 1.93, lane)
    start = w+.88-(w+.35)*_smooth(.5, 1.30, abs(u)-h)
    slope = _smooth(start, np.maximum(w+1.08, v+lane-1.49), v)
    landing = _blend(level, crest-.071*plot.side, slope)
    landing += throat*(.010*clod+.006*grit+.006*scuff)
    # A bench below the rear door takes the steepest part of the descent.
    # Keep a declining surface so the back of the building can drain.
    run = np.maximum(0., -v-w-.86)
    slope = .166 if plot.road == "2B" else -.077
    rear = level-slope*(run-.48*(1.-np.exp(-run/.48)))
    rear += throat*(.012*clod+.009*scuff+.005*grit-.024*_smooth(.3, 3., run))
    earth = _blend(rear, landing, _smooth(-1., 1., v))
    edge = _smooth(-14., -8.95, v)*_smooth(9., 6.6, v)
    plinth = _smooth(h+4.03, h+1.96, abs(u))*edge*approach
    height = _blend(z[ids], earth, plinth)
    height = _blend(height, level, _smooth(.57, .19, dist))
    z[ids] = height
    # Sight of the road through the passage, access around the southwest
    # gable, and a wider working area on the rear chalk bench.
    passage = _smooth(1.33, .67, abs(u-gap+.074*scuff))*_smooth(-8.2, -6.45, v)
    passage *= _smooth(10.1, 8.66, v)
    around = _smooth(1.38, .66, abs(u-side+.055*clod))*_smooth(-8.86, -6.77, v)
    around *= _smooth(10.2, 8.63, v)
    yard = _smooth(1.49, .27, _box(u, v, side, h-.43, -7.8, -3.24)+.15*scuff)
    tie = _smooth(1.45, .67, abs(v+6.22)) * _smooth(.93, .1, _box(u, v, side, gap, -8., -4.4))
    worn = np.maximum.reduce((passage, around, (.66+.092*clod)*yard, tie,
                              _smooth(.97, .24, dist+.046*grit)))
    # Foot traffic cuts through the near verge up to the first wheel bed.
    worn *= _smooth(.40, .83, lane)
    soil = _tint((.124, .079, .043), (.249, .181, .099),
                 np.clip(.54+.23*clod+.24*scuff+.13*grit, 0., 1.))
    soil = _tint(soil, (.153, .101, .052), .56*_smooth(.15, 0., pad))
    finish = np.column_stack((soil, .014+.005*passage, .775+.052*grit-.028*around))
    g.surface[ids] = _tint(g.surface[ids], finish, worn)
    g.sward[ids] *= 1.-worn
    g._cover[ids] *= 1.-np.maximum(worn, .81*yard)


def apply(ground, sites=()):
    """Add the W7 road study and only the requested optional trial pads."""
    if not isinstance(ground, Routed) or "green" in vars(ground):
        raise ValueError("Choose one green layout on the routed ground")
    if isinstance(sites, str) or len(set(sites)) != len(sites) or not set(sites) <= PLOTS.keys():
        raise ValueError("Select distinct locations from holding_green.PLOTS")
    result = object.__new__(type(ground))
    result.__dict__.update(vars(ground))
    result.green = Network(ground, sites)
    x, y, z = _retile(result, ground, _patches(ground, result.green.active))
    before = z.copy()
    _release(result, x, y, z)
    _streets(result, x, y, z)
    for plot in result.green.active:
        _plot(result, plot, x, y, z)
    for layer, previous in zip(result.levels, ground.levels):
        centres, q = layer.centre, layer.diagonal
        matched = np.isin(_key(x[centres], y[centres]), _key(*ground.xyz[previous.centre, :2].T))
        active = ~matched | (z[q] != before[q]).any(1) | (z[centres] != before[centres])
        for field in (z, result.surface, result._cover, result.sward):
            field[centres[active]] = field[q[active]].mean(1)
        if isinstance(result, Fields):
            for field in (result._cut, result._arable):
                field[centres[active]] = field[q[active]].mean(1)
    result.xyz = np.column_stack((x, y, z)).astype("f")
    return result
