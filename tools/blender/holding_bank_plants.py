"""Original fruiting and leafy forms for the pond banks in early September.

All dimensions in metres. A basal stem or a separate blade has a real foot
and crown. Each aerial section grows from a ring centre on an existing stem.
See docs/engineering/holding/banks.md for evidence and the modern analogues.
"""
import numpy as np

import holding_local_plants as plants
from holding_margins import (BLADE, LEAF, PAIRED, STRAW, STUBBLE, TAU, UP,
                             _along, _bearing, _leaves, _mix, _tube, _unit)
from holding_routes import _smooth


# Label, number of distinct mesh variants and maximum number of placements.
GROUPS = (
    ("Spent grass", 3, 610),
    ("Rush sprays", 3, 520),
    ("Curled dock", 3, 27),
    ("Sedge", 3, 989),
    ("Brooklime", 2, 234),
    ("Short bank", 4, 1720),
)
PREFIX = "Banks | "


class Level:
    @staticmethod
    def height(x, y):
        return np.zeros(np.broadcast(x, y).shape)


class Stand(plants.Patch):
    """Retain the top of every secondary attachment for exposure checks."""
    def __init__(self, name, j):
        super().__init__(name, j)
        self.group.name = f"{PREFIX}{name} {j+1:02d}"
        self.buds = []

    def add(self, xyz, *args, **kwargs):
        if self.attached and len(xyz):
            p = np.asarray(xyz, "f").reshape(len(xyz), -1, 3)
            self.buds.append(p[np.arange(len(p)), p[:, :, 2].argmax(1)])
        super().add(xyz, *args, **kwargs)


def _fruit(stock, rng, origin, angle, reach, rise, *, kind):
    """A narrow pedicel broadens into one asymmetric fruit or spent floret."""
    n = len(origin)
    if kind == "Rush":
        half, body, hue = (.00079, .00148), (.0023, .0041), [.317, .186, .067]
    elif kind == "Grass":
        half, body, hue = (.00054, .00113), (.0046, .0093), [.474, .354, .177]
    else:
        half, body, hue = (.00134, .0021), (.00245, .0042), [.167, .141, .046]
    t = np.array([0., .69, 1.])
    foot = _along(angle, reach)
    base = origin[:, None]+foot[:, None]*t[:, None]+UP*(rise[:, None]*t**1.37)[:, :, None]
    axis = _unit(base[:, 2]-base[:, 1]+UP*rng.uniform(-.001, .003, (n, 1)))
    tip = base[:, -1:]+axis[:, None]*(rng.uniform(*body, (n, 1))*[.31, .68, 1.])[:, :, None]
    line = np.concatenate((base, tip), axis=1)
    radius = rng.uniform(*half, (n, 1))*[.053, .161, .27, .88, 1., .11]
    if kind == "Grass":
        radius[:, 3] *= 1.16
    pigment = _mix([.098, .063, .022], hue, rng.uniform(.36, 1., n))
    pigment = pigment[:, None]*np.array([.93, 1.05, .75, 1.07, 1.29, 1.41])[:, None]
    _tube(stock, line, radius, pigment, STUBBLE, sides=4, rough=.792)


def _heads(stock, rng, roots, j, *, rush):
    """Lateral rush sprays and open branched panicles of spent bank grass."""
    n = len(roots)
    t = np.array([0., .12, .32, .54, .733, .801, .877, .939, 1.])
    if rush:
        heights = (.837, .925, .704)
        extent = (.059, .233)
        thickness = (.00123, .00172)
    else:
        heights = (.736, .624, .855)
        extent = (.082, .323)
        thickness = (.00079, .00121)
    theta = rng.uniform(0., TAU, n)
    height = rng.uniform(.76, 1.16, (n, 1))*heights[j]
    direction = theta[:, None]+rng.uniform(-.68, .65, (n, 1))*t**2
    curl = _along(direction, rng.uniform(*extent, (n, 1))*t**1.84)
    line = roots[:, None]+curl+UP*(height*t)[:, :, None]
    if rush:
        dry = rng.uniform(.13, .72, n)
        # The fruit-bearing stalks stand above shorter, simple companions.
        bearing = np.arange(n) < (7, 8, 6)[j]
        line[~bearing, :, 2] *= rng.uniform(.48, 1., ((~bearing).sum(), 1))
        line[:, 0] = roots
        radius = rng.uniform(*thickness, (n, 1))*[1.19, 1., 1., .98, .93, .88, .74, .48, .061]
        base = _mix([.043, .122, .037], [.222, .216, .068], dry)
        straw = _mix([.176, .126, .059], [.368, .253, .122], dry)
    else:
        dry = rng.uniform(.35, .92, n)
        bearing = np.full(n, True)
        radius = rng.uniform(*thickness, (n, 1))*(1.17-.847*t)
        base = _mix([.094, .149, .042], [.213, .174, .062], dry)
        straw = _mix([.219, .151, .052], [.464, .351, .186], dry)
    amount = .14+_smooth(.34, 1., t)*dry[:, None]
    if rush:
        # A short, coppery sheath at the base. Keep most of the culm green.
        amount *= .66
        amount[:, 0] = .93
    colour = _mix(base[:, None], straw[:, None], amount)
    _tube(stock, line, radius, colour, BLADE if rush else STRAW, sides=5)

    stock.attached = True
    # The long bract of a rush continues above a one-sided spray. A grass
    # head branches successively on several sides up the tapering tip.
    nodes = [5, 5, 5, 5] if rush else [4, 4, 5, 5, 6, 7]
    base = line[bearing][:, nodes].reshape(-1, 3)
    k = np.arange(len(base)) % len(nodes)
    phase = rng.uniform(0., TAU, bearing.sum()).repeat(len(nodes))
    phi = phase+(k-1.5)*.39 if rush else phase+k*2.398
    phi += rng.normal(0., .147, len(k))
    # The terminal fruit is part of the same section, avoiding a join at
    # the open end of a tube. Two other fruits emerge from its sides.
    t = np.array([0., .45, .766, .853, .912, .968, 1.])
    reach = (.027 if rush else .048)*(1.-.31*k/len(nodes))*rng.uniform(.46, 1.49, len(base))
    h = rng.uniform(-.009, .033, len(base)) if rush else rng.uniform(.035, .086, len(base))
    branch = (base[:, None]+_along(phi, reach)[:, None]*t[:, None]
              +UP*(h[:, None]*t-.011*t*(1.-t))[:, :, None])
    r = rng.uniform(.00033, .00066, (len(base), 1))*(1.-.62*t)
    r[:, 4:] = rng.uniform(.00073, .00136, (len(base), 1))*[.94, .83, .13]
    pigment = np.repeat(straw[bearing], len(nodes), axis=0)
    _tube(stock, branch, r, pigment[:, None], STRAW, sides=3)
    buds = branch[:, [1, 2]].reshape(-1, 3)
    angle = phi.repeat(2)+np.tile([1.47, -1.22], len(base))
    angle += rng.uniform(-.53, .56, len(angle))
    side = rng.uniform(.0041, .0142, len(buds))
    rise = rng.uniform(-.003, .012, len(buds)) if rush else rng.uniform(.0032, .014, len(buds))
    _fruit(stock, rng, buds, angle, side, rise, kind="Rush" if rush else "Grass")
    stock.attached = False


def _brooklime(stock, rng, j):
    """Low fleshy creeping stems, paired leaves and a few spent side racemes."""
    bases = plants._roots(rng, 4, (.127, .091), 2)
    n = len(bases)
    phi = rng.uniform(0., TAU, n)
    reach = rng.uniform(.069, .183, n)
    h = rng.uniform(.109, .227, (n, 1))
    t = np.array([0., .18, .334, .492, .656, .818, 1.])
    line = bases[:, None]+_along(phi, reach)[:, None]*(t**.73)[:, None]
    line[:, :, 2] += .058*(1.-(1.-t)**8)+h*t**1.45
    radius = rng.uniform(.0027, .0042, (n, 1))*(1.-.64*t)
    dry = rng.uniform(.123, .522, n)
    colour = _mix([.047, .128, .033], [.149, .077, .038], dry)
    _tube(stock, line, radius, colour[:, None], BLADE, sides=6)
    stock.attached = True
    _leaves(stock, Level(), rng, line, phi, dry, mint=False)
    # A paired ascending raceme at an upper leaf axil. The scattered
    # blue remnants elsewhere at the water's edge stay in the first pass.
    origin = line[:1+j, 4].repeat(2, axis=0)
    angle = phi[:1+j].repeat(2)+np.tile([.5, 1.5], 1+j)*np.pi
    t = np.array([0., .32, .57, .744, .88, .96, 1.])
    reach = _along(angle, rng.uniform(.024, .046, len(origin)))
    rise = rng.uniform(.043, .087, (len(origin), 1))
    axis = origin[:, None]+reach[:, None]*(t**.81)[:, None]+UP*(rise*t)[:, :, None]
    radius = rng.uniform(.00068, .00111, (len(origin), 1))*(1.14-.53*t)
    _tube(stock, axis, radius, np.array([[[.083, .146, .049]]]), BLADE, sides=4)
    buds = axis[:, 2:6].reshape(-1, 3)
    a = angle.repeat(4)+np.arange(len(buds))*2.39
    _fruit(stock, rng, buds, a, rng.uniform(.006, .011, len(a)),
           rng.uniform(-.002, .005, len(a)), kind="Brooklime")
    stock.attached = False


def _dock_leaves(stock, rng, stem):
    """Long petioles and wavy lance-shaped blades below smaller stem leaves."""
    start = stem[[1, 1, 1, 1, 1, 2, 2, 2, 3, 4, 5, 6]]
    n = len(start)
    k = np.arange(n)
    phase = rng.uniform(-.21, .16, n)+2.394*k
    age = np.clip(.92-.072*k+rng.normal(0., .101, n), 0., 1.)
    size = rng.uniform(.179, .271, n)*np.clip(1.37-.079*k, .344, 1.)
    t = np.linspace(0., 1., 18)
    width = np.array([-1., -.72, -.29, 0., .29, .72, 1.])
    phi = phase[:, None]+rng.uniform(-.39, .35, (n, 1))*t**1.41
    # An outer leaf dips towards the soil. Newer ones lift on the midrib.
    reach = size[:, None]*(.63+.31*age[:, None])*t**1.22
    lift = (.33-.34*age[:, None])*t+.273*np.sin(3.03*t)
    mid = start[:, None]+_along(phi, reach)+UP*(size[:, None]*lift)[:, :, None]
    stalk = np.where(k < 8, .252, .12)
    u = np.clip((t-stalk[:, None])/(1.-stalk[:, None]), 0., 1.)
    broad = .039+np.sin(np.pi*u)**.584*(1.32-.74*u)
    half = size[:, None]*rng.uniform(.109, .175, (n, 1))*broad
    wave = 10.7*np.pi*u+phase[:, None]
    lace = np.sin(wave[:, :, None]+width*1.27)+.26*np.sin(1.97*wave[:, :, None]-1.8*width)
    cross = width*(1.+.092*lace*width**2)
    leaf = mid[:, :, None]+_bearing(phi+np.pi*.5)[:, :, None]*(half[:, :, None]*cross)[..., None]
    # Ruffled margins, cupped sides and a distinct raised midrib.
    curl = .26*lace*width**4+.24*width**2-.12*abs(width)
    curl += .46*np.sin(3.33*u+phase[:, None])[:, :, None]*width
    curl[:, :, 3] += .106
    leaf[..., 2] += half[:, :, None]*curl
    edge = age[:, None, None]+.24*np.abs(width)**3+.13*lace+.107*u[:, :, None]
    live = _mix([.031, .104, .031], [.167, .203, .048], age)
    yellow = _mix([.169, .104, .028], [.309, .222, .043], u)
    rgb = _mix(live[:, None, None], yellow[:, :, None], _smooth(.82, 1.31, edge))
    rgb = _mix(rgb, [.146, .066, .027], _smooth(1.06, 1.39, edge))
    rgb[:, :, 3] = _mix(rgb[:, :, 3], [.263, .27, .102], np.full((n, len(t)), .53))
    stock.add(leaf, rgb, LEAF, .021, .746)


def _valves(stock, rng, nodes, age):
    """Packed whorls. Three papery valves surround each ripening nutlet."""
    n = len(nodes)*5
    origin = np.repeat(nodes, 5, axis=0)
    phase = np.repeat(rng.uniform(0., 1.27, len(nodes)), 5)
    a = np.arange(n)*TAU/5.+phase+rng.normal(0., .112, n)
    e = _bearing(a)
    side = _bearing(a+TAU/4.)
    arm = rng.uniform(.0042, .0087, (n, 1))
    axis = _unit(.77*e+UP*rng.uniform(-1.02, .97, (n, 1)))
    h = rng.uniform(.00354, .00547, (n, 1))
    mid = origin+arm*(.58*e+UP*.41)
    seat = origin+arm*(.63*e+.57*axis)
    # Extend the pedicel into the nutlet so the valves pass through its
    # surface, including on the smaller fruits towards the tip.
    body = np.stack((origin, mid, seat, seat+axis*h*.54), axis=1)
    r = rng.uniform(.000194, .000303, (n, 1))*[1.12, .69, .79, 1.48]
    maturity = np.clip(np.repeat(age, 5)+rng.uniform(-.25, .16, n), .0, 1.)
    colour = _mix([.174, .155, .033], [.213, .071, .026], maturity)
    _tube(stock, body, r, colour[:, None], STRAW, sides=3, rough=.824)
    across = np.cross(side, axis)
    t = np.array([0., .31, .654, 1.])
    for j in range(3):
        b = j*TAU/3.+.41
        radial = np.cos(b)*side+np.sin(b)*across
        wide = np.cross(radial, axis)
        blade = seat[:, None]+axis[:, None]*(h*t)[..., None]
        blade += radial[:, None]*(h*[.0, .218, .199, .029])[..., None]
        wing = wide[:, None]*(h*[.023, .43, .313, .034])[..., None]
        brown = _mix([.294, .225, .058], [.268, .091, .035], maturity)
        pigment = brown[:, None, None]*np.array([.73, 1.13, 1.23, .91])[:, None, None]
        stock.add(np.stack((blade-wing, blade+wing), axis=2), pigment, STUBBLE, .014, .809)


def _dock(stock, rng, j):
    """Curled dock habit on disturbed upper banks. Site placement is inferred."""
    t = np.array([0., .108, .152, .236, .329, .422, .516, .588, .65, .717,
                  .797, .846, .882, .916, .942, .969, .988, 1.])
    h = (.911, .769, 1.031)[j]
    stem = _along(2.71*t+j, (.116-.012*j)*t**1.68)
    stem[:, 2] += h*t-.046
    radius = (.00547-.00491*t)*(1.+.139*np.cos(t*41.))
    colour = _mix([.126, .159, .041], [.227, .076, .028], _smooth(.364, .837, t))
    _tube(stock, stem[None], radius[None], colour[None], BLADE, sides=8)
    stock.attached = True
    _dock_leaves(stock, rng, stem)
    k = np.arange(6+j%2, 11+j%2)
    a = 2.391*k+j+rng.normal(0., .148, len(k))
    t = np.array([0., .34, .541, .673, .789, .887, .951, 1.])
    rise = h*np.linspace(.213, .134, len(k))*rng.uniform(.91, 1.11, len(k))
    reach = rise*rng.uniform(.22, .414, len(k))
    branches = stem[k, None]+_along(a, reach)[:, None]*(t*(1.28-.28*t))[:, None]
    branches += UP*(rise[:, None]*t)[:, :, None]
    r = rng.uniform(.0013, .00191, (len(k), 1))*(1.-.786*t)
    pigment = _mix([.187, .119, .031], [.236, .091, .033], t)
    _tube(stock, branches, r, pigment[None], STRAW, sides=5)
    buds = np.vstack((branches[:, 2:].reshape(-1, 3), stem[11:]))
    age = np.clip(1.18-.44*buds[:, 2]/h+.119*j, 0., 1.)
    _valves(stock, rng, buds, age)
    stock.attached = False


def prototype(label, index, seed):
    rng = np.random.default_rng(seed)
    stock = Stand(label, index)
    if label == "Curled dock":
        _dock(stock, rng, index)
    elif label == "Brooklime":
        _brooklime(stock, rng, index)
    elif label == "Rush sprays":
        roots = plants._roots(rng, (33, 41, 36)[index], (.172, .121), 3)
        _heads(stock, rng, roots, index, rush=True)
    elif label == "Sedge":
        roots = plants._roots(rng, 8, (.263, .108), 4)
        stock.label = "Wet sedge"
        plants._grass(stock, rng, roots, 11, (.253, .341, .393)[index], (.35, .49, .63)[index])
        plants._spikes(stock, rng, roots[::2], stock.label)
        stock.label = label
    elif label == "Spent grass":
        roots = plants._roots(rng, 8, (.279, .149), 4)
        plants._grass(stock, rng, roots, 7, (.259, .205, .315)[index], .56)
        _heads(stock, rng, roots, index, rush=False)
    elif label == "Short bank":
        roots = plants._roots(rng, (21, 18, 17, 19)[index], (.382, .232), 6)
        plants._grass(stock, rng, roots, 6, (.138, .211, .174, .112)[index], .398, .346)
    else:
        raise KeyError(label)
    xyz = np.concatenate(stock.group.points)
    stock.radius = float(np.hypot(*xyz[:, :2].T).max())
    stock.height = float(xyz[:, 2].max())
    return stock
