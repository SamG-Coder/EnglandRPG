"""Short September growth across the green and both occupied row frontages.

Insert after the waysides and eaves. Only the lowest growth is added here.
The upright refuges and herbs remain in holding_verge and holding_local_plants.
"""
from dataclasses import dataclass

import numpy as np

from holding_blades import fitted
from holding_eaves import MAX_PATCHES, _room
from holding_field_patches import _clearance
from holding_local_growth import _paths, _Spacing
from holding_local_plants import Patch
from holding_margins import BLADE, STRAW, TAU, UP, _along, _bearing, _mix, _unit
from holding_rick import CENTRE, PAD
from holding_routes import _box, _noise, _smooth


@dataclass(frozen=True)
class Habit:
    name: str
    variants: int
    shoots: int
    fan: int
    extent: tuple
    height: float
    cropped: float
    dry: float
    targets: tuple  # Green, West Row, East Row


HABITS = (
    Habit("New growth", 3, 108, 4, (1.075, .731), .095, .62, .29, (1080, 218, 130)),
    Habit("Grazed fans", 4, 63, 5, (.594, .432), .131, .48, .31, (468, 304, 223)),
    Habit("Flattened", 4, 31, 5, (.478, .142), .082, .69, .47, (78, 237, 155)),
    Habit("Torn ends", 3, 24, 6, (.183, .123), .073, .73, .37, (53, 85, 62)),
    Habit("Sheltered", 3, 24, 6, (.267, .091), .133, .34, .244, (24, 177, 66)),
)
COUNT = sum(sum(h.targets) for h in HABITS)
ZONES = ("Green", "West Row", "East Row")


def _handling(x, y):
    """Wear near the stack, tapering towards the closest point on Track 4."""
    x, y = x-CENTRE[0], y-CENTRE[1]
    u, v = .841*x-.541*y, .541*x+.841*y
    broken = _noise(x/.279, y/.218, 157)
    clods = _noise(x/.713, y/.817, 251)
    reach = u+.151*clods+.082*broken
    across = v+.184*np.sin(1.49*u)-.173*clods+.077*broken
    # Unequal patches against the sheaf ends, a clear footing at the
    # loading side, and a few steps towards the track. Avoid a bare ring.
    bed = _smooth(1.87, .716, np.hypot(.963*reach, across))
    turn = _smooth(1.88, .23, np.hypot((reach-1.27)*1.07, (across-.257)*.71))
    heel = _smooth(1.01, .286, np.hypot((reach+.472)*1.06, across+1.06))
    walk = _smooth(5.06, 1.71, reach)*_smooth(-.05, 1.12, reach)
    walk *= _smooth(.756, .136, abs(across-.094))
    worn = np.maximum.reduce((.89*bed, .93*turn, .721*heel, .623*walk))
    return np.clip(worn*(.941+.346*clods+.238*broken), 0., .961)


def material_view(ground):
    """Isolate the two surface streams in exports without the outer hills."""
    terrain = object.__new__(type(ground))
    terrain.__dict__.update(vars(ground))
    terrain.sward = ground.sward.copy()
    terrain.surface = ground.surface.copy()
    return terrain


def scuff(ground):
    """Blend a small dry footing only in scenes with the rick platform."""
    import bpy
    if bpy.context.scene.objects.get(PAD) is None:
        return False
    sx, sy = ground.xyz[:, :2].T
    a, b = CENTRE
    ids = np.flatnonzero((abs(sx-a) < 6.) & (abs(sy-b) < 6.))
    x, y = ground.xyz[ids, :2].astype(float).T
    wear = _handling(x, y)
    speckle = .59*_noise(x/.47, y/.35, 59)+.41*_noise(x/.125, y/.13, 197)
    dry = _smooth(-.64, .71, speckle)
    soil = _mix([.119, .081, .048, .013, .773], [.238, .171, .109, .017, .824], dry)
    ground.surface[ids] = _mix(ground.surface[ids], soil, wear)
    ground.sward[ids] *= 1.-wear
    return True


def _roots(rng, habit, index):
    """Mingled runs and small families. Avoid a ring of clipped outer tips."""
    n = habit.shoots
    angle = rng.uniform(0., TAU, n)
    distance = np.sqrt(rng.random(n))
    x, y = distance*np.cos(angle), distance*np.sin(angle)
    # Some daughter shoots near the larger offsets. Retain a scattered
    # population at the edges so two overlapping patches can read as one.
    j = np.arange(n//2, n)
    k = rng.integers(0, n//2, len(j))
    f = rng.uniform(.41, .92, len(j))
    x[j] += f*(x[k]-x[j])
    y[j] += f*(y[k]-y[j])
    edge = np.hypot(x, y)
    bend = .24*np.sin(4.51*x+index*1.84)+.096*np.sin(10.74*x-1.63*index)
    y += bend
    x += .16*np.cos(4.21*y+index*.91)
    base = np.column_stack((x*habit.extent[0], y*habit.extent[1], np.zeros(n)))
    return base, edge


def _blades(patch, rng, centres, edge, habit, height, dry, drift, *, fine=False, ground=None):
    """Younger erect shoots partly enclosed by older, bent outer blades."""
    count = habit.fan
    n = len(centres)*count
    def expand(x):
        return np.broadcast_to(x, len(centres)).repeat(count)

    rank = np.arange(n) % count
    outer = rank/(count-1.)
    side = expand(rng.choice([-1., 1.], len(centres)))
    az = expand(rng.uniform(0., TAU, len(centres)))+rank*2.392*side+rng.normal(0., .134, n)
    worn = rng.random(n) < habit.cropped
    age = np.clip(expand(dry+rng.uniform(-.18, .13, len(centres)))+.279*outer
                  +rng.normal(0., .104, n), 0., 1.)
    dead = rng.random(n) < .28*age*outer
    height = expand(height*(1.-.29*edge**2)*rng.uniform(.69, 1.37, len(centres)))
    length = height*rng.uniform(.79, 1.17, n)*np.where(worn, .819, 1.)
    length = np.maximum(.049, length)
    base = np.repeat(centres, count, axis=0)+_along(az, (.003+.016*outer)*rng.uniform(.47, 1.3, n))
    # Integrate tangents at successive section midpoints. The outer blades
    # turn nearly horizontal and a few of the longest fold back down.
    levels = [0., .15, .394, .614, .841, 1.] if fine else [0., .17, .462, .767, 1.]
    t = np.array(levels)
    u = .5*(t[1:]+t[:-1])
    step = length[:, None]*np.diff(t)
    laid = .39 if habit.name == "Flattened" else 0.
    tilt = rng.uniform(.02, .205, n)+.298*outer+.271*laid
    curl = .114+.89*outer+.39*dead+laid+rng.uniform(.08, .462, n)
    pitch = tilt[:, None]+curl[:, None]*u**1.39
    twist = rng.uniform(-.97, 1.07, (n, 1))
    mid = az[:, None]+twist*u**1.77
    delta = _along(mid, step*np.sin(pitch))+UP*(step*np.cos(pitch))[..., None]
    sway = expand(drift)[:, None]
    delta += _along(sway, step*(.11+.31*laid)*u**1.22)
    line = np.empty((n, len(t), 3))
    line[:, 0] = base
    line[:, 1:] = base[:, None]+delta.cumsum(1)
    # A continuous sheath below the ground lets the lowest part of the
    # blade follow the soil even across the little hummocks in the grass.
    line[:, 0, 2] -= .021 if ground is not None else .044
    tangent = _unit(np.gradient(line, axis=1))
    roll = rng.uniform(-.61, .59, (n, 1))
    eye = az[:, None]+np.pi*.5+twist*t**1.77
    r = _unit(np.cross(_bearing(eye), tangent))
    rib = r*np.cos(roll*t)[..., None]+np.cross(tangent, r)*np.sin(roll*t)[..., None]
    across = np.cross(tangent, rib)
    width = rng.uniform(.00143, .00331, (n, 1))*(.77+.304*np.sin(t*np.pi)-.708*t**3)
    width[worn, -1] = width[worn, -2]*rng.uniform(.46, .98, worn.sum())
    w = across*width[..., None]
    fold = width*(.524-.33*t)
    xyz = np.stack((line-w, line+rib*fold[..., None], line+w), axis=2)
    cut = tangent[:, -1]*rng.uniform(-.0031, .0038, (n, 1))*worn[:, None]
    xyz[:, -1, 0] -= cut
    xyz[:, -1, 2] += .42*cut
    if ground is not None:
        xyz[..., 2] += ground.height(xyz[..., 0], xyz[..., 1])

    fresh = _mix([.068, .138, .026], [.22, .208, .073], age)
    spent = _mix([.149, .114, .048], [.367, .275, .105], age)
    fox = _smooth(.582, 1.04, t+age[:, None]*.16)*(.33+.57*age[:, None])
    fox[:, -1] += .086*worn
    colour = _mix(fresh[:, None], spent[:, None], fox)
    colour[dead] = spent[dead, None]
    colour *= (.56+.67*t)[:, None]
    colour = colour[:, :, None]*np.array([.931, 1.046, .98])[:, None]
    for mask, material in ((~dead, BLADE), (dead, STRAW)):
        patch.add(xyz[mask], colour[mask], material, .013, .797)


def _prototype(habit, j, rng):
    stock = Patch(habit.name, j)
    stock.group.name = f"Grazing | {habit.name} {j+1:02d}"
    centres, edge = _roots(rng, habit, j)
    _blades(stock, rng, centres, edge, habit, habit.height*(1.+.141*np.sin(.51+j*2.41)),
            habit.dry+.097*np.cos(j*2.231), rng.uniform(-.47, .47),
            fine=habit.name in ("Torn ends", "Flattened"))
    xyz = np.concatenate(stock.group.points)
    stock.radius = float(np.max(np.hypot(*xyz[:, :2].T)))
    return stock


def clearance(g, barriers, x, y):
    """Keep whole plants outside every reserved opening and wheel bed."""
    floor, tread = _paths(g, x, y)
    free = _room(x, y, barriers)
    # Include both positions of the moving leaves and their whole arcs.
    free = np.minimum(free, _box(x, y, -4.2, 2.62, 7.604, 11.80))
    for gate in (-10.30, 29.70):
        free = np.minimum(free, _box(x, y, -4.5, 2.52, gate-1.59, gate+1.59))
    # The lane below Track 4 follows the independent West Row grade.
    lane = np.hypot(np.maximum(y-34.4, 0.), x-g.lane_x(np.minimum(y, 34.4)))
    return np.minimum.reduce((floor-.155, tread, free, lane-1.13))


def _density(x, y, patches):
    """Nearby larger growth moderates the layer in sheltered spots."""
    cell = .25
    origin = np.array([x.min(), y.min()])-2.
    shape = np.ceil((np.array([x.max(), y.max()])+2.-origin)/cell).astype(int)
    mass = np.zeros(shape)
    for label, rows in patches.items():
        if not label.startswith("Wayside | ") or "Chalk" in label or not len(rows):
            continue
        xy = np.asarray(rows, float)
        a, b = np.floor((xy[:, :2]-origin)/cell).astype(int).T
        use = (a >= 0) & (a < shape[0]) & (b >= 0) & (b < shape[1])
        np.add.at(mass, (a[use], b[use]), xy[use, 4]**2)
    for _ in range(2):
        for axis in (0, 1):
            mass = .54*mass+.23*(np.roll(mass, -1, axis)+np.roll(mass, 1, axis))
    return mass[tuple(np.floor((np.column_stack((x, y))-origin)/cell).astype(int).T)]


class _Sites:
    def __init__(self, g, barriers, patches, rick):
        rng = np.random.default_rng(13680913)
        green = rng.uniform([-23.6, 32.1], [31.7, 90.8], (63800, 2))
        west = rng.uniform([-3.47, -15.9], [10.7, 38.41], (42200, 2))
        west = np.vstack((west, rng.uniform([-3.23, .73], [1.24, 19.7], (13200, 2))))
        areas = [green, west]
        if any(plot.key == "E1" for plot in g.green.active):
            u, v = rng.uniform([-15.41, -4.07], [11.4, 12.91], (42100, 2)).T
            areas.append(np.column_stack(g.green.plots["E1"].xy(u, v)))
        zone = np.repeat(np.arange(len(areas)), list(map(len, areas)))
        x, y = np.concatenate(areas).T
        self.zones = len(areas)
        cover = g.cover(x, y)
        clear = clearance(g, barriers, x, y)
        use = (clear > .085) & (cover > .13)
        self.clear, self.cover = clear[use], cover[use]
        self.x, self.y, self.zone = x, y, zone = x[use], y[use], zone[use]
        self.z = g.height(x, y)
        step = .233
        self.gx = (g.height(x+step, y)-g.height(x-step, y))/(2.*step)
        self.gy = (g.height(x, y+step)-g.height(x, y-step))/(2.*step)
        # A long drift across the grain of the slope, broken up by grazing
        # at much smaller scales. The rank uses the whole stand width.
        ripple = _noise(x/.427, y/.683, 103)
        swell = _noise((x+y)/5.91, (x-y)/3.71, 242)
        self.current = .68*_noise(x/3.87, y/3.94, 131)+.16*ripple
        self.wither = _noise(x/3.67, y/2.94, 73)
        self.weight = (.48+.52*_smooth(-.5, .47, .391*ripple+.71*swell))
        self.weight *= _smooth(.611, .257, np.hypot(self.gx, self.gy))
        self.weight /= 1.+2.79*_density(x, y, patches)
        self.touch = _smooth(1.231, .21, self.clear)

        # A long ragged edge loses height and density as it reaches the
        # outer slopes. Avoid a line of equally tall tufts at the boundary.
        a = x+2.36*swell+.45*ripple+.137*(y-61.)
        b = y+1.74*self.wither+.84*ripple-.139*(x-6.)
        reach = _box(a, b, -1.8, 15.3, 48.3, 70.7)
        intensity = _smooth(13.1, .51, reach)**1.43
        intensity += .096*_smooth(19.3, 3., reach)**1.52
        self.outside = _smooth(3.7, 16., reach)*(zone == 0)
        self.weight[zone == 0] *= intensity[zone == 0]
        self.wear = _handling(x, y) if rick else np.zeros_like(x)
        self.weight *= (.05+.95*_smooth(.857, .042, self.wear))

        lip = abs(x-g.lane_x(y))
        refuge = np.exp(-.39*(lip-2.29)**2)
        frontage = _smooth(26.6, 6.4, abs(y-9.7))
        intensity = (1.35*refuge+.33)*(.26+1.17*frontage)
        self.weight[zone == 1] *= intensity[zone == 1]
        lane = _smooth(.58, .154, abs(x-.671))
        south = _smooth(4.61, 1.89, abs(y-4.81))
        north = _smooth(4.74, 1.92, abs(y-14.93))
        self.opening = lane*(south+.88*north)
        self.elder = _smooth(1.79, .42, np.hypot(x+1.74, (y-15.63)*1.17))
        if len(areas) == 3:
            u, v = g.green.plots["E1"].uv(x, y)
            left = _box(u, v, -10.4, -2.27, .26, 6.45)
            right = _box(u, v, .37, 5.71, .67, 6.33)
            intensity = .37+.43*_smooth(6.4, .34, right)+1.19*_smooth(5.82, .61, left)
            self.weight[zone == 2] *= intensity[zone == 2]
        self.tangent = np.choose(zone, [.31+self.current, .5*np.pi, np.radians(47.7)])
        self.space = _Spacing()

    def candidates(self, habit, radius, zone, rng):
        short = habit.shoots <= 31
        edge = self.touch
        if habit.name == "Sheltered":
            weight = self.weight*(.016+edge)*_smooth(.258, .72, self.cover)
            if zone == 1:
                weight *= .003+.87*self.elder+1.53*self.opening
        elif short:
            weight = self.weight*(.084+2.06*edge)*_smooth(.135, .56, self.cover)
            weight *= 1.+self.elder+1.73*self.opening
        else:
            weight = self.weight*(.38+.62*(1.-edge))*_smooth(.38, .84, self.cover)
            weight *= _smooth(.57, .043, self.wear)
            if habit.name == "Grazed fans":
                weight *= _smooth(.79, .018, self.outside)
        size = rng.uniform(.792, 1.217, len(edge))
        size -= (size-.79)*self.outside
        ids = np.flatnonzero((self.zone == zone) & (weight > .001) & (self.clear > radius*size+.009))
        rank = rng.exponential(size=len(ids))/weight[ids]
        k = ids[np.argsort(rank)]
        if short:
            yaw = self.tangent[k]+.46*self.current[k]+rng.normal(0., .39, len(k))
            yaw += rng.integers(0, 2, len(k))*np.pi
        else:
            yaw = rng.uniform(-np.pi, np.pi, len(k))
        return np.column_stack((self.x[k], self.y[k], self.z[k], yaw, size[k],
                                self.gx[k], self.gy[k]))


def _fit(g, sites, stock, habit, zone, rng, count):
    if not count:
        return []
    candidates = sites.candidates(habit, stock.radius, zone, rng)
    feet, tips = np.concatenate(stock.feet), np.concatenate(stock.crowns)
    rows = []
    for j in range(0, len(candidates), 80):
        test = candidates[j:j+80]
        block = np.array([p for p in test if sites.space.free(p[0], p[1], .081)])
        if not len(block):
            continue
        hi = np.minimum(.021, -.008-_clearance(g, block, feet).max(1))
        lo = np.maximum(-.024, .009-_clearance(g, block, tips).min(1))
        block[:, 2] += np.clip(0., lo, hi)
        for p in block[lo <= hi]:
            r = min(.248, p[4]*stock.radius*.263)
            if sites.space.accept(p[0], p[1], r):
                rows.append(p)
                if len(rows) == count:
                    return rows
    return rows


def _border(g, sites, rng, fraction):
    """Narrow, strongly curved lips where even a small shared patch bridges soil."""
    totals = (464, 1856, 732)
    habit = next(h for h in HABITS if h.name == "Torn ends")
    n = 0
    for zone, target in enumerate(totals[:sites.zones]):
        count = round(target*fraction)
        if not count:
            continue
        mask = ((sites.zone == zone) & (sites.clear > .179) & (sites.clear < 1.42))
        weight = sites.weight*(.049+sites.touch**2)*_smooth(.187, .572, sites.cover)
        weight *= 1.+5.12*sites.elder+2.83*sites.opening
        ids = np.flatnonzero(mask & (weight > .001))
        rank = rng.exponential(size=len(ids))/weight[ids]
        sample = []
        for k in ids[np.argsort(rank)]:
            if sites.space.accept(sites.x[k], sites.y[k], .028):
                sample.append(k)
                if len(sample) == count:
                    break
        if not sample:
            continue
        patch = Patch("Fringe", zone)
        patch.group.name = "Grazing | "+ZONES[zone]+" edge shoots"
        xy = np.column_stack((sites.x[sample], sites.y[sample], np.zeros(len(sample))))
        height = .057+.017*sites.wither[sample]+.019*sites.cover[sample]
        height += .022*sites.opening[sample]+.012*sites.elder[sample]
        dry = .422-.21*sites.wither[sample]
        dry -= .168*sites.elder[sample]
        _blades(patch, rng, xy, np.zeros(len(xy)), habit, height, dry,
                sites.tangent[sample], fine=True, ground=g)
        vertices = np.concatenate(patch.group.points)
        if patch.group.name != patch.finish().name:
            raise ValueError("Repeated grazing edge")
        n += len(vertices)
    return n


def add(ground, barriers, patches, limit=COUNT, audit=None, *, rick=False):
    """Add the grass library to the exported table, returning the number placed."""
    if not hasattr(ground, "green"):
        return 0
    limit = min(limit, COUNT, MAX_PATCHES-sum(map(len, patches.values())))
    if limit <= 0:
        return 0
    fraction = limit/COUNT
    sites = _Sites(ground, barriers, patches, rick)
    placed, extra = 0, 0
    for i, habit in enumerate(HABITS):
        for j in range(habit.variants):
            seed = 13680918+i*31+j
            stock = _prototype(habit, j, np.random.default_rng(seed))
            rows = []
            for zone, target in enumerate(habit.targets[:sites.zones]):
                n = (round(target*fraction)+habit.variants-1-j)//habit.variants
                n = min(n, limit-placed-len(rows))
                rng = np.random.default_rng(seed+1031+zone*317)
                rows.extend(_fit(ground, sites, stock, habit, zone, rng, n))
            if not rows:
                continue
            stock = fitted(ground, stock, rows)
            extra += len(rows)*sum(len(f) for f in stock.group.faces)*2
            obj = stock.finish()
            if obj.name != stock.group.name or obj.name in patches:
                raise ValueError("Repeated grazing template "+obj.name)
            if audit is not None:
                audit(obj, stock, np.asarray(rows))
            patches[obj.name] = np.asarray(rows).tolist()
            placed += len(rows)
    direct = _border(ground, sites, np.random.default_rng(13680921), fraction)
    print("Grazing", placed, "placements,", extra, "placed triangles,", direct,
          "direct vertices", flush=True)
    return placed
