"""A broken wet margin for the southern pond. All distances in metres.

The water, bed and vegetation stay put. Only the upper sediment skin
changes colour. Small tongues dredged up on that skin cross the standing
level and return below grade. Their placement uses the actual triangles,
including the small inlets missed by the survey's smoothed outline.
"""
import numpy as np

from holding_routes import WATER, _blend, _noise, _shore_distance, _smooth
from holding_yard_surface import BARK, EARTH, STONE, STRAW, STUBBLE, YardGroup

GROUPS = ("Wet bank | soft silt and torn edges", "Wet bank | embedded grit",
          "Wet bank | exposed rootlets", "Wet bank | broken rushes")


def _near(xyz):
    x, y, z = xyz.T
    return ((x > -83.) & (x < -26.) & (y > -427.) & (y < -284.)
            & (abs(z-WATER) < .37))


def stain(ground):
    """Rain-darkened earth, wetter at the lip, drying out in broken patches."""
    ids = np.flatnonzero(_near(ground.xyz))
    x, y, z = ground.xyz[ids].astype(float).T
    # Use the same overlap as the water mesh. There are unrelated patches
    # at this elevation on the far slope and back of the dam.
    overlap = _smooth(1.78, .75, abs(_shore_distance(x, y)))
    h = z-WATER
    smear = _noise((x+.35*y)/.69, (y-.35*x)/.52, 239)
    grain = _noise((x+y)/.28, (x-y)/.26, 253)
    reach = .134+.060*smear+.036*grain
    damp = _smooth(reach, -.021, h)*_smooth(-.31, -.062, h)
    contact = _smooth(.077+.027*grain, .002, abs(h))
    clay = np.array([.031, .025, .016])*(1.+.21*smear+.14*grain)[:, None]
    clay *= (1.+.17*_smooth(-.02, -.17, h)-.14*contact)[:, None]
    saturated = np.column_stack((clay, .029+.006*contact,
                                 .49+.035*grain-.172*contact))
    surface = ground.surface[ids]
    amount = overlap*damp*(.80+.15*contact)
    ground.surface[ids] = _blend(surface, saturated, amount[:, None])


def _perp(direction):
    return np.stack((-direction[..., 1], direction[..., 0]), axis=-1)


def _unit(direction):
    return direction/np.linalg.norm(direction, axis=-1, keepdims=True)


def _rotate(axis, angle):
    return np.cos(angle)[..., None]*axis+np.sin(angle)[..., None]*_perp(axis)


def _ground(g, xy):
    return g.height(xy[..., 0], xy[..., 1])


def _line(g):
    """Endpoints and uphill normal of every bed edge crossing still water."""
    near = _near(g.xyz)
    triangles = g.triangles[near[g.triangles].all(axis=1)]
    pts = g.xyz[triangles].astype(float)
    up = pts[:, :, 2] > WATER
    cross = up.any(axis=1) & ~up.all(axis=1)
    pts, up = pts[cross], up[cross]
    ends = up != up[:, [1, 2, 0]]
    a, b = pts[ends], pts[:, [1, 2, 0]][ends]
    xy = a[:, :2]+((WATER-a[:, 2])/(b-a)[:, 2])[:, None]*(b-a)[:, :2]
    left, right = xy.reshape(-1, 2, 2).transpose(1, 0, 2)
    dx = right-left
    length = np.linalg.norm(dx, axis=1)
    x, y = (.5*(left+right)).T
    use = (length > .0001) & (abs(_shore_distance(x, y)) < 1.74)
    normal = np.cross(pts[:, 1]-pts[:, 0], pts[:, 2]-pts[:, 0])
    slope = -normal[use, :2]/normal[use, 2, None]
    return left[use], dx[use], length[use], _unit(slope)


class _Shore:
    def __init__(self, g):
        self.a, self.delta, length, self.uphill = _line(g)
        x, y = (self.a+.5*self.delta).T
        # Concentrate on the reachable western bank, in discontinuous
        # pockets. A length-weighted draw avoids picking the shortest
        # sections at the corners of the ground lattice too often.
        reach = _smooth(-53., -61., x)
        head = _smooth(-337., -306., y)
        landing = _smooth(11., 3., abs(y+301.6))
        emphasis = .53+1.3*head+reach*(1.55+2.3*head+9.2*landing)
        drift = .68*_noise(x/1.27, y/1.04, 219)+.41*_noise(x/.32, y/.34, 206)
        weight = length*emphasis*(.16+_smooth(-.36, .49, drift))
        self.choice = weight/weight.sum()
        self.silt = None

    def exposed(self, points):
        """Keep small fragments and emerging roots clear of raised silt."""
        if self.silt is None:
            return np.ones(len(points), bool)
        centre, axis, half, width = self.silt
        delta = points[:, None]-centre
        u = np.einsum("ijk,jk->ij", delta, axis)/half
        v = np.einsum("ijk,jk->ij", delta, _perp(axis))/width
        return ~((abs(u) < .89) & (abs(v) < 1.)).any(axis=1)

    def sample(self, rng, n, clearance):
        i = rng.choice(len(self.a), 5*n, p=self.choice)
        centres = self.a[i]+rng.random((len(i), 1))*self.delta[i]
        points = np.empty((n, 2))
        slopes = np.empty((n, 2))
        size = 0
        for k in np.flatnonzero(self.exposed(centres)):
            if (np.sum((points[:size]-centres[k])**2, axis=1) < clearance**2).any():
                continue
            points[size] = centres[k]
            slopes[size] = self.uphill[i[k]]
            size += 1
            if size == n:
                return points, slopes
        raise ValueError("Insufficient clear stretches of bank")


def _clods(g, shore, rng, grit):
    """Thin, irregular projections of wet sediment with buried outer rims."""
    if grit:
        size, m, n = 398, 5, 7
        # Most grit clings to a small number of pockets.
        base, uphill = shore.sample(rng, 128, .087)
        picks = rng.integers(len(base), size=size)
        centre, uphill = base[picks], uphill[picks]
        centre += rng.normal(0., .074, (size, 1))*_perp(uphill)
        inset = rng.uniform(-.042, .19, (size, 1))
        half = rng.uniform(.008, .031, (size, 1, 1))
        height = rng.uniform(.003, .013, (size, 1, 1))
        slope = rng.uniform(-2., 2., size)
    else:
        size, m, n = 258, 7, 10
        centre, uphill = shore.sample(rng, size, .179)
        inset = rng.uniform(-.032, .059, (size, 1))
        half = rng.uniform(.041, .172, (size, 1, 1))
        height = rng.uniform(.0065, .0195, (size, 1, 1))
        slope = rng.normal(0., .44, size)
    centre += inset*uphill
    axis = _rotate(-_perp(uphill), slope)
    width = np.minimum(.092, half*rng.uniform(.33, .87, half.shape))
    u, v = np.meshgrid(np.linspace(-1., 1., n), np.linspace(-1., 1., m))
    ledge = rng.uniform(.08, .29, (size, 1, 1))
    bend = rng.uniform(-.34, .34, (size, 1, 1))
    along = half*(u*(1.-.16*v*v)+rng.uniform(-.024, .024, (size, m, n)))
    across = width*(v*(1.-ledge*u*u)+bend*(1.-u*u)
                    +rng.uniform(-.035, .035, (size, m, n)))
    xy = (centre[:, None, None]+along[..., None]*axis[:, None, None]
          +across[..., None]*_perp(axis)[:, None, None])
    p = _ground(g, xy)
    rim = np.maximum(abs(u), abs(v))
    relief = (1.-.43*u*u-.18*v*v+v*rng.uniform(-.39, .28, height.shape)
              +rng.uniform(-.18, .15, p.shape))
    offset = _blend(height*relief, -.003 if grit else -.005, _smooth(.64, 1., rim))
    z = p+offset
    xyz = np.concatenate((xy, z[..., None]), axis=-1)
    wet = _smooth(.039, .002, z-WATER)
    if grit:
        chalk = rng.random(size) < .29
        shade = np.where(chalk[:, None], (.191, .154, .106), (.078, .054, .033))
        shade *= rng.uniform(.54, 1.12, (size, 1))
        code = np.where(chalk, STONE, EARTH)
    else:
        shade = np.array([.075, .052, .032])*rng.uniform(.62, 1.24, (size, 1))
        code = np.full(size, EARTH)
    tone = shade[:, None, None]*(1.-.54*wet[..., None])
    rgb = tone*rng.uniform(.81, 1.09, z.shape+(1,))
    group = YardGroup(GROUPS[int(grit)])
    active = np.flatnonzero(shore.exposed(centre))
    if not grit:
        shore.silt = centre, axis, half.ravel(), width.ravel()
    for k in active:
        uv = xy[k]-np.floor(centre[k])
        group.grid(xyz[k], rgb[k], .016+.014*wet[k], .69-.34*wet[k],
                   material=code[k], uv=uv)
    return group


def _cords(g, rng, group, base, tip, width, *, join=None):
    """Finger-fine, crooked roots with a wet taper returning into the bed."""
    size = len(base)
    main = join is None
    m, n = (16, 10) if main else (11, 8)
    t = np.linspace(0., 1., m)[None, :]
    a = np.arange(n)*2.*np.pi/n
    direction = _unit(tip-base)
    side = _perp(direction)
    phase = rng.uniform(0., 2.*np.pi, (size, 1))
    wiggle = (.011 if main else .006)*np.sin(t*np.pi)*(
        np.sin(9.*t+phase)+.31*np.sin(17.*t-2.7*phase))
    xy = base[:, None]+t[..., None]*(tip-base)[:, None]+wiggle[..., None]*side[:, None]
    level = _ground(g, xy)
    radius = width*(1.-.79*t)*(1.+.11*np.sin(18.*t+phase))
    arch = rng.uniform(.004, .016, (size, 1))*np.sin(t*np.pi)**.7
    rise = (arch*(1.+.3*np.sin(14.*t-1.3*phase))
            -.006*_smooth(.77, 1., t)-.007*_smooth(.25, 0., t))
    if not main:
        # Begin a fork precisely within the parent root. The other end
        # comes down into the bed. Both uncapped sections are hidden.
        rise = _blend(rise, join[:, 2, None]-level, _smooth(.32, 0., t))
    core = np.concatenate((xy, (level+rise)[..., None]), axis=-1)
    radius = radius[..., None]*(1.+.054*np.sin(3.*a+phase[..., None]))
    lateral = (radius*np.cos(a))[..., None]*side[:, None, None]
    xyz = core[:, :, None]+np.concatenate((lateral, (radius*np.sin(a))[..., None]), axis=-1)
    wet = _smooth(.032, -.002, xyz[..., 2]-WATER)
    skin = np.array([.124, .072, .033])*(1.-.51*wet[..., None])
    skin *= rng.uniform(.64, 1.32, (size, 1, 1, 1))
    skin *= (1.+.13*np.sin(4.*a+t[..., None]*4.+phase[..., None]))[..., None]
    for k in range(size):
        group.grid(xyz[k], skin[k], .022+.010*wet[k], .72-.30*wet[k], around=True)
    return core


def _roots(g, shore, rng):
    size = 63
    centre, up = shore.sample(rng, size, .285)
    spread = _perp(up)
    base = (centre+up*rng.uniform(.049, .14, (size, 1))
            +spread*rng.uniform(-.11, .11, (size, 1)))
    tip = (centre-up*rng.uniform(.047, .105, (size, 1))
           +spread*rng.uniform(-.078, .086, (size, 1)))
    group = YardGroup(GROUPS[2], BARK)
    width = rng.uniform(.0025, .0054, (size, 1))
    cores = _cords(g, rng, group, base, tip, width)
    owners = np.repeat(np.arange(size), rng.integers(1, 4, size))
    count = len(owners)
    y = cores[owners, rng.integers(4, 10, count)]
    dirn = _rotate(-up[owners], rng.choice((-1., 1.), count)*rng.uniform(.54, 1.72, count))
    tip = y[:, :2]+dirn*rng.uniform(.043, .129, (count, 1))
    width = width[owners]*rng.uniform(.21, .36, (count, 1))
    _cords(g, rng, group, y[:, :2], tip, width, join=y)
    return group


def _rushes(g, shore, rng):
    """Flattened spent and broken culms with ragged cut ends lodged in mud."""
    size, n = 122, 10
    start, up = shore.sample(rng, size, .108)
    start += rng.uniform(-.044, .202, (size, 1))*up
    direction = _rotate(_perp(up), rng.normal(0., .77, size))
    side = _perp(direction)
    t = np.array([0., .083, .30, .57, .8, .922, 1.])[None, :, None]
    a = np.arange(n)*2.*np.pi/n
    length = rng.uniform(.036, .185, (size, 1, 1))
    width = rng.uniform(.00135, .0044, (size, 1, 1))
    radius = width*(1.-t*rng.uniform(.023, .43, (size, 1, 1)))
    phase = rng.uniform(0., 2.*np.pi, (size, 1, 1))
    # Sections adjoin at an angle, with fibrous breaks across the end.
    bevel = width*(.24*np.cos(a+phase)+.052*np.sin(a*4.+phase)
                   +rng.uniform(-.061, .061, (size, 1, n)))
    station = length*(t-.5)+bevel*(t**6+(1.-t)**6)
    bend = length*rng.uniform(-.067, .069, length.shape)*np.sin(t*np.pi)
    across = radius*np.cos(a)+bend
    xy = (start[:, None, None]+station[..., None]*direction[:, None, None]
          +across[..., None]*side[:, None, None])
    level = _ground(g, xy.mean(axis=2))
    arch = .0025*np.sin(5.1*t+phase)
    # Sink a randomly selected cross section slightly into its support.
    lift = arch-np.min(arch, axis=1, keepdims=True)-.0002
    z = level[..., None]+lift+radius*np.sin(a)*rng.uniform(.33, .97, width.shape)
    xyz = np.concatenate((xy, z[..., None]), axis=-1)
    wet = _smooth(.045, .0, z-WATER)
    pigment = np.array([.245, .167, .068])*rng.uniform(.44, 1.17, (size, 1, 1, 1))
    tone = (1.-.52*wet)*(.86+.13*np.sin(a*3.+phase))*(1.+.1*np.cos(8.*t+phase))
    rgb = pigment*tone[..., None]
    group = YardGroup(GROUPS[3], STRAW)
    for k in np.flatnonzero(shore.exposed(start)):
        group.grid(xyz[k], rgb[k], .019+.012*wet[k], .72-.31*wet[k],
                   around=True, caps=True, cap_material=STUBBLE)
    return group


def _groups(g):
    shore = _Shore(g)
    rng = np.random.default_rng(13680219)
    yield _clods(g, shore, rng, False)
    yield _clods(g, shore, rng, True)
    yield _roots(g, shore, rng)
    yield _rushes(g, shore, rng)


def make(ground):
    for group in _groups(ground):
        group.object()
    return []
