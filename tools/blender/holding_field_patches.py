"""Reusable, terrain-fitted vegetation for the outer Wharram field study."""
import numpy as np

from holding_fields import Fields, TAU, _limits, _outside, _ridges, _stooks, gathering
from holding_margins import BLADE, ROSETTE, STRAW, UP, _Batch, _along, _bearing, _mix, _tube, _unit
from holding_routes import _noise, _smooth


# Keep the open fields, rough grazing and the shorter turf physically
# separate. A stock piece is an actual clump with its own below-grade roots.
PLOTS = (
    ("Cut grain", 3, 2250),
    ("Fallow", 2, 750),
    ("Dale slope", 4, 3200),
    ("Grazed croft", 3, 1800),
)


class _Stock(_Batch):
    def __init__(self, name):
        from holding_yard_surface import YardGroup
        self.group = YardGroup(name)
        self.feet, self.crowns = [], []

    def add(self, xyz, *args, **kw):
        # Every section rises independently from the ground. Retain one
        # actual mesh vertex at each end for the contact audit.
        if len(xyz):
            verts = xyz.astype("f").reshape(len(xyz), -1, 3)
            self.feet.append(verts[:, 0])
            self.crowns.append(verts[np.arange(len(verts)), np.argmax(verts[:, :, 2], 1)])
        super().add(xyz, *args, **kw)


def _scatter(rng, count):
    # Uneven groups of crowns with a thinning leeward toe. The principal
    # local axis lies along X. Offset the lighter, wind-swept end.
    centres = rng.uniform([-.45, -.194], [.38, .17], (5, 2))
    xy = centres[rng.integers(0, len(centres), count)]
    xy = xy+rng.normal(0., [.193, .155], (count, 2))
    r = np.hypot(xy[:, 0]/.938, xy[:, 1]/.565)
    xy *= np.where(r < 1., 1., rng.uniform(.78, 1., count)/np.maximum(r, .001))[:, None]
    return xy-xy.mean(0)*.67


def _roots(xy):
    return np.column_stack((xy, np.full(len(xy), -.047)))


def _cut(batch, rng, centres, height):
    """Clusters of cropped hollow stems with a slanting broken lip."""
    count = 5
    n = count*len(centres)
    theta = np.arange(n)*2.39997+rng.uniform(-.37, .37, n)
    spread = rng.uniform(.005, .049, n)
    root = _roots(np.repeat(centres, count, axis=0))+_along(theta, spread)
    bend = _along(theta, rng.uniform(.014, .087, n))
    t = np.array([0., .39, .66, .96, 1., .991, .94])
    t0 = np.repeat(rng.uniform(.60, 1.25, len(centres)), count)
    h = .047+height*t0*rng.uniform(.72, 1.19, n)
    folded = rng.random(n) < .13
    bend[folded] *= 1.73
    h[folded] *= .71
    line = root[:, None]+bend[:, None]*(t*t)[:, None]+UP*(h[:, None]*t)[:, :, None]
    line += np.array([1., 0., 0.])*(.024*t*t)[:, None]
    tangent = _unit(np.gradient(line[:, :5], axis=1))
    tangent = np.concatenate((tangent, np.repeat(tangent[:, -1:], 2, axis=1)), axis=1)
    a = _unit(np.cross(tangent, _bearing(theta)[:, None]))
    b = np.cross(tangent, a)
    r = rng.uniform(.00158, .00275, (n, 1))*[1.22, 1., 1.04, .94, 1., .71, .68]
    angle = np.arange(6)*TAU/6.
    ring = a[:, :, None]*np.cos(angle)[:, None]+b[:, :, None]*np.sin(angle)[:, None]
    xyz = line[:, :, None]+ring*r[:, :, None, None]
    lip = rng.normal(0., .00051, (n, 6))+.0014*np.sin(angle+theta[:, None])
    xyz[:, 4:] += UP*lip[:, None, :, None]
    dry = rng.uniform(.0, 1., n)
    tint = _mix([.294, .173, .049], [.549, .417, .179], dry)
    tone = np.array([.49, .81, .94, 1.08, 1.23, .85, .29])
    stripe = 1.+.068*np.sin(angle*2.+theta[:, None])
    batch.add(xyz, tint[:, None, None]*tone[:, None, None]*stripe[:, None, :, None],
              STRAW, .014, .79, around=True)


def _sward(batch, rng, centres, height, dry, count, grazed):
    """Twisting blades, occasional torn tips and curled dry outer leaves."""
    n = len(centres)*count
    order = np.arange(n) % count
    outer = order/(count-1)
    turn = np.repeat(rng.uniform(0., TAU, len(centres)), count)
    angle = turn+order*2.39+rng.uniform(-.34, .34, n)
    reach = (.017+.032*outer)*rng.uniform(.41, 1.2, n)
    root = _roots(np.repeat(centres, count, axis=0))+_along(angle, reach)
    age = np.clip(np.repeat(rng.uniform(dry-.24, dry+.16, len(centres)), count)+
                  .18*outer+rng.uniform(-.13, .09, n), .02, .986)
    dead = rng.random(n) < .41*age
    broken = rng.random(n) < (.35 if grazed else .14)
    t = np.array([0., .29, .54, .74, .92, 1.])
    length = height*rng.uniform(.73, 1.26, n)
    length *= np.repeat(rng.uniform(.67, 1.34, len(centres)), count)
    length[broken] *= .73
    length = np.maximum(length, .129)
    az = angle[:, None]+rng.uniform(-.61, .66, (n, 1))*t**2
    bend = .06+.57*outer+.17*dead+rng.uniform(-.04, .095, n)
    radius = length[:, None]*(.084*t+bend[:, None]*t**1.85)
    rise = length[:, None]*(t+.34*t*(1.-t)-.99*bend[:, None]**1.55*t**3)
    rise += .047*(1.-(1.-t)**2)
    wind = (.018*t**2)[:, None]*[1., .26, 0.]
    line = root[:, None]+_along(az, radius)+UP*rise[:, :, None]+wind
    axis = _unit(np.gradient(line, axis=1))
    face = _unit(np.cross(_bearing(az+.5*np.pi+.76*t), axis))
    side = np.cross(axis, face)
    width = rng.uniform(.0024, .0056, (n, 1))*(.74+.31*np.sin(np.pi*t)-.70*t**3)
    width[broken, -1] = .77*width[broken, -2]
    tip = rng.uniform(-.005, .006, (n, 1))*broken[:, None]
    rib = line+face*(width*(.32+.18*(1.-t)))[:, :, None]
    blade = np.stack((line-side*width[:, :, None], rib, line+side*width[:, :, None]), axis=2)
    blade[:, -1, 0] += axis[:, -1]*tip
    blade[:, -1, 2] -= axis[:, -1]*tip
    live = _mix([.043, .119, .023], [.179, .162, .042], age)
    straw = _mix([.153, .096, .030], [.342, .244, .093], age)
    aged = _smooth(.66, 1.01, t+.18*(age[:, None]-.4))*age[:, None]
    tint = _mix(live[:, None], straw[:, None], aged)
    tint[dead] = straw[dead, None]
    tint *= (.58+.55*t)[None, :, None]
    rgb = tint[:, :, None]*np.array([.88, 1.14, .96])[:, None]
    for keep, code in ((~dead, BLADE), (dead, STRAW)):
        batch.add(blade[keep], rgb[keep], code, .012, .804)


def _rosettes(batch, rng, centres, vigour):
    """Low ribbed plantain-like leaves and dry seed spikes above the turf."""
    count = 7
    n = len(centres)*count
    angle = rng.uniform(0., TAU, len(centres)).repeat(count)+np.arange(n)*2.39
    angle += rng.normal(0., .17, n)
    root = _roots(np.repeat(centres, count, axis=0))
    length = vigour*rng.uniform(.079, .157, (n, 1))
    t = np.array([0., .22, .38, .53, .68, .83, .94, 1.])
    az = angle[:, None]+rng.uniform(-.25, .32, (n, 1))*t
    spine = root[:, None]+_along(az, length*t**1.6)
    rise = .105*(1.-(1.-t)**3)+length*(t-.45*t*t-.687*t**3)
    spine += UP*rise[:, :, None]
    a = _bearing(az+.5*np.pi)
    width = rng.uniform(.011, .024, (n, 1))*[.055, .09, .28, .74, 1., .87, .47, .045]
    shape = np.array([-1., -.61, 0., .61, 1.])
    shell = (width[:, :, None]*shape)[:, :, :, None]
    warp = .116*abs(shape)+.112*np.sin(15.*t[None, :, None]+angle[:, None, None])*shape**2
    xyz = spine[:, :, None]+a[:, :, None]*shell+UP*(width[:, :, None]*warp)[:, :, :, None]
    dry = rng.uniform(.11, .94, n)
    leaf = _mix([.034, .104, .018], [.158, .148, .034], dry)
    tint = leaf[:, None, None]*(.56+.64*t)[:, None, None]
    tint = tint*np.array([.86, 1.09, 1.21, 1.04, .87])[:, None]
    batch.add(xyz, tint, ROSETTE, .019, .708)
    root = _roots(np.repeat(centres, 2, axis=0))
    n = len(root)
    t = np.array([0., .29, .54, .72, .75, .81, .87, .92, .96, 1.])
    h = rng.uniform(.216, .336, (n, 1))*vigour
    bend = _along(rng.uniform(0., TAU, n), rng.uniform(.035, .123, n))
    axis = root[:, None]+bend[:, None]*(t**1.43)[:, None]+UP*(h*t)[:, :, None]
    radii = rng.uniform(.00104, .00149, (n, 1))*[1.42, 1.21, 1., .81, 2.3, 2.9, 2.3, 1.9, 1.45, .38]
    tint = _mix([.099, .128, .026], [.144, .073, .017], _smooth(.67, .76, t))
    _tube(batch, axis, radii, tint[None]*rng.uniform(.74, 1.24, (n, 1, 1)), STRAW, sides=6)


def _prototype(label, index, seed):
    rng = np.random.default_rng(seed)
    stock = _Stock(f"Fields | {label} {index+1:02d}")
    if label == "Cut grain":
        # Broken ribbons of cut straw across the width of the sickle.
        # Space the roots out along the cut instead of compact upright tufts.
        line = rng.uniform([-.98, -.19], [.98, .19], (59, 2))
        line[:, 1] += .18*np.sin(2.6*line[:, 0]+index)
        line[:, 0] *= (1.21, .92, 1.04)[index]
        _cut(stock, rng, line[:42], (.144, .183, .157)[index])
        _sward(stock, rng, line[42:], .141, .89, 7, True)
    elif label == "Fallow":
        _cut(stock, rng, _scatter(rng, 11), .132)
        _sward(stock, rng, _scatter(rng, 32), .223, .52, 10, True)
        _rosettes(stock, rng, _scatter(rng, 4), 1.06)
    elif label == "Dale slope":
        _sward(stock, rng, _scatter(rng, 36), (.245, .286, .173, .204)[index],
               (.31, .56, .64, .44)[index], 11, False)
        _rosettes(stock, rng, _scatter(rng, 3), 1.)
    else:
        _sward(stock, rng, _scatter(rng, 33), (.173, .146, .205)[index], .32, 11, True)
        _rosettes(stock, rng, _scatter(rng, 5), .92)
    return stock


def _sites(ground, label, count, rng):
    """Candidate groups outside the settlement and active human surfaces."""
    domains = {
        "Cut grain": [(-264., -176., -278., 104.), (78., 235., -371., -167.)],
        "Fallow": [(-320., -187., 137., 213.), (77., 272., -462., -251.)],
        "Dale slope": [(-15., 66., -349., -197.), (-163., -112., -302., -162.)],
        "Grazed croft": [(-158., -85., -149., 77.), (-173., -104., -233., -166.)],
    }
    pieces = []
    for j, (left, right, south, north) in enumerate(domains[label]):
        amount = max(192, 7*count)
        if label == "Dale slope" and j == 1:
            amount //= 3
        pieces.append(rng.uniform([left, south], [right, north], (amount, 2)))
    x, y = np.concatenate(pieces).T
    west, east, _, way = _limits(x, y)
    arable = ground.arable(x, y)
    cut = ground.cut(x, y)
    scatter = (_noise(x/9., y/8., 85)*.36+_noise(x/2.4, y/3.1, 86)*.24+
               _noise((x+y)/31., (y-x)/24., 87)*.19)
    score = scatter+rng.uniform(-.32, .39, len(x))
    if label == "Cut grain":
        use = cut > .935
        # Keep bundles and the space immediately around them clear.
        for _, (u, v), _, _ in _stooks(ground)+gathering(ground):
            use &= (x-u)**2+(y-v)**2 > 1.91**2
        # Leave thin lines between the scattered remnants on a worked strip.
        # The underlying soil and the cropped ends share one furrow phase.
        phase = _ridges(x, y, west, east, way)[0]
        score += .3*np.cos(TAU*phase)+.15*np.sin(phase*TAU*2.3)
    elif label == "Fallow":
        use = (arable > .918) & (cut < .03)
    else:
        use = ((arable < .02) & (ground.cover(x, y) > .5) & (_outside(x, y) > .93))
        if label == "Dale slope":
            # Favour breaks in grazing along the visible scarp and at
            # the western head of the dale. Keep sight lines over water.
            score += .14*_smooth(58., 4., x)*_smooth(-90., -31., x)
        else:
            rub = y+.125*x+1.42*np.sin(x/29.)+.013*x*np.sin(y/39.)
            score += .18*np.cos((rub+1.2)*TAU/20.4)
            # South Manor and its immediate access stay empty.
            use &= (x < -123.) | (y > -2.) | (y < -107.)
    # A thin spacing check removes coincident centres, while independent
    # rotation and offset retain natural overlaps around patch edges.
    order = np.flatnonzero(use)
    order = order[np.argsort(-score[order])]
    cell = np.floor(x[order]/.73)+2048*np.floor(y[order]/.73)
    ids = order[np.sort(np.unique(cell, return_index=True)[1])]
    if len(ids) < count:
        raise ValueError("Not enough clear positions for "+label)
    # Shuffle within short runs so one stock shape never owns a whole area.
    ids = ids[:min(len(ids), 2*count+96)]
    chunks = np.split(ids, np.arange(128, len(ids), 128))
    ids = np.concatenate([rng.permutation(chunk) for chunk in chunks])
    x, y = x[ids], y[ids]
    span = .49
    dx = (ground.height(x+span, y)-ground.height(x-span, y))/(2.*span)
    dy = (ground.height(x, y+span)-ground.height(x, y-span))/(2.*span)
    z = ground.height(x, y)
    if label == "Cut grain":
        yaw = np.where(x < 0., 1.47, -.82)+rng.normal(0., .164, len(x))
    else:
        yaw = np.arctan2(dx, -dy)+rng.normal(0., .73, len(x))
    yaw += rng.integers(0, 2, len(x))*np.pi
    scale = rng.uniform(.79, 1.24, len(x))
    return np.column_stack((x, y, z, yaw, scale, dx, dy))


def _clearance(ground, descriptor, points):
    """Vertical offset from the exact terrain under the transformed vertices."""
    x, y, z, yaw, size, gx, gy = descriptor.T[:, :, None]
    a, b, h = points.T
    px = size*(np.cos(yaw)*a-np.sin(yaw)*b)
    py = size*(np.sin(yaw)*a+np.cos(yaw)*b)
    return z+px*gx+py*gy+h*size-ground.height(x+px, y+py)


def _fit(ground, stock, candidates, count):
    feet, tips = np.concatenate(stock.feet), np.concatenate(stock.crowns)
    rows = []
    have = 0
    for start in range(0, len(candidates), 128):
        block = candidates[start:start+128].copy()
        # Limit the shift from the centre elevation. Discard a clump if
        # even one root would float or one section would be fully buried.
        highest = _clearance(ground, block, feet).max(1)
        lowest = _clearance(ground, block, tips).min(1)
        upper = np.minimum(-.009-highest, .022)
        lower = np.maximum(.011-lowest, -.022)
        block[:, 2] += np.clip(0., lower, upper)
        accepted = block[(lower <= upper) & (np.hypot(block[:, 5], block[:, 6]) < .61)]
        rows.append(accepted)
        have += len(accepted)
        if have >= count:
            return np.concatenate(rows)[:count]
    raise ValueError(f"Only {have} supported positions for {stock.group.name}, need {count}")


def build(ground, limit, audit=None):
    if not isinstance(ground, Fields):
        raise ValueError("Apply field surfaces before fitting the plant library")
    if not 0 <= limit <= 8000 or int(limit) != limit:
        raise ValueError("Choose an instance limit from 0 to 8000")
    counts, cumulative = {}, 0
    index = 0
    for i, (name, variants, weight) in enumerate(PLOTS):
        last = cumulative
        cumulative += weight
        count = round(cumulative*limit/8000.)-round(last*limit/8000.)
        if not count:
            continue
        candidates = _sites(ground, name, count, np.random.default_rng(13681011+i))
        for j in range(variants):
            target = (count+variants-1-j)//variants
            if not target:
                continue
            stock = _prototype(name, j, 13681001+13*i+j)
            placements = _fit(ground, stock, candidates[j::variants], target)
            obj = stock.finish()
            if obj.name != stock.group.name or obj.name in counts:
                raise ValueError("Repeated local plant library object "+obj.name)
            if audit is not None:
                audit(obj, stock, placements)
            counts[obj.name] = placements.tolist()
            index += len(placements)
    if index != limit:
        raise ValueError("Lost a plant instance")
    print("FIELD LIBRARY", len(counts), "objects,", index, "placements")
    return counts
