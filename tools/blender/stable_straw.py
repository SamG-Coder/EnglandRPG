"""Straw and hay: stalks that lie where they fell, and armfuls of them that
the yard uses again and again."""
import numpy as np

from aperture_craft import TAU, cos, sin, quads
from holding_yard_forms import STRAW
import holding_yard_surface as surface

HAY = np.array([.335, .287, .128])
# Straw of this harvest, straw that horses have stood on and what is left of it.
FRESH = STRAW*[.92, 1., 1.15]
SPENT = np.array([.215, .150, .074])
ROTTEN = np.array([.092, .062, .035])
# Straw that the weather of a year or two has greyed.
WORN = np.array([.300, .243, .160])


def stalks(g, paths, radius, tint, *, sides=3, rough=.84, material=surface.STRAW):
    """Sweep a small section along each path of points, all stems at once."""
    n, k = paths.shape[:2]
    along = np.gradient(paths, axis=1)
    along /= np.linalg.norm(along, axis=2, keepdims=True)
    seed = np.random.default_rng(n+17*k)
    hint = seed.normal(size=(n, 1, 3))
    v = np.cross(along, hint)
    v /= np.linalg.norm(v, axis=2, keepdims=True)
    u = np.cross(v, along)
    a = TAU*np.arange(sides)/sides
    r = np.reshape(radius, (n, 1, 1, 1))*np.linspace(1.08, .72, k)[None, :, None, None]
    xyz = paths[:, :, None]+r*(u[:, :, None]*cos(a)[:, None]+.8*v[:, :, None]*sin(a)[:, None])
    faces = quads(k, sides, True)[None]+(np.arange(n)*k*sides)[:, None, None]
    colour = np.empty((n, k, sides, 5), 'f')
    shade = seed.uniform(.9, 1.1, (n, k, 1, 1))
    colour[..., :3] = np.clip(np.reshape(tint, (n, 1, 1, 3))*shade, .004, .9)
    colour[..., 3], colour[..., 4] = .013, rough
    length = np.cumsum(np.linalg.norm(np.diff(paths, axis=1, prepend=paths[:, :1]), axis=2), axis=1)
    chart = np.empty((n, k, sides, 3), 'f')
    # Seen from between two faces no face is edge on, so none needs a seam.
    chart[..., 0] = seed.uniform(0., 1., (n, 1, 1))+np.reshape(radius, (n, 1, 1))*cos(a-np.pi/6.)
    chart[..., 1] = seed.uniform(0., 1.7, (n, 1, 1))+length[:, :, None]
    chart[..., 2] = material
    g.points.append(xyz.reshape(-1, 3))
    g.faces.append(faces.reshape(-1, 4)+g.first)
    g.colours.append(colour.reshape(-1, 5))
    g.charts.append(chart.reshape(-1, 3))
    g.first += n*k*sides


class Armfuls:
    """The same few armfuls lie in many places. Each is one mesh of its own,
    about its origin, and a row for every place says where it lies: a point,
    the way it is turned, its size and the slope of what is under it."""

    def __init__(self, name='Stable straw'):
        self.name = name
        self.rows = {}

    def lay(self, kind, rng, p, turn=None, size=1., slope=(0., 0.)):
        name = self.name+' | '+kind+' '+'abc'[rng.integers(len(MADE[kind][1]))]
        turn = rng.uniform(-np.pi, np.pi) if turn is None else turn
        self.rows.setdefault(name, []).append([float(q) for q in (*p, turn, size, *slope)])

    def meshes(self):
        """Only those that lie somewhere."""
        groups = []
        for name in sorted(self.rows):
            kind, letter = name.split(' | ')[1].rsplit(' ', 1)
            build, seeds = MADE[kind]
            g = surface.YardGroup(name, surface.STRAW)
            build(g, np.random.default_rng(seeds['abc'.index(letter)]))
            groups.append(g)
        return groups


def tints(rng, count, *shares):
    """A colour for each stalk, out of several with their shares."""
    base = np.array([q for q, _ in shares])
    share = np.array([w for _, w in shares], float)
    pick = rng.choice(len(base), count, p=share/share.sum())
    return base[pick]*rng.uniform(.62, 1.25, (count, 1))


def heaped(g, rng, count, reach, high, length, radius, tint, lie=None, tilt=.10):
    """Stalks across each other, most of them near the top of a low heap.
    Those that were trodden or forked together lie one way."""
    r, a = reach*rng.random(count)**.6, rng.uniform(0., TAU, count)
    z = high*np.clip(1.-(r/reach)**2.2, 0., 1.)*rng.uniform(.25, 1., count)
    turn = rng.uniform(0., TAU, count) if lie is None else rng.normal(0., lie, count)
    size = length*rng.uniform(.3, 1., count)
    t = np.array([-.5, 0., .5])
    way = turn[:, None]+2.*t*rng.normal(0., .22, (count, 1))
    thick = rng.uniform(*radius, count)
    rise = z[:, None]+t*size[:, None]*rng.normal(0., tilt+.5*high, (count, 1))
    rise -= abs(t)*size[:, None]*rng.uniform(0., .16, (count, 1))
    paths = np.stack((r[:, None]*cos(a)[:, None]+t*size[:, None]*cos(way),
                      r[:, None]*sin(a)[:, None]+t*size[:, None]*sin(way),
                      np.maximum(rise, thick[:, None]*.7)), axis=-1)
    stalks(g, paths, thick, tint)


def hanging(g, rng, count, wide, high, length, radius, tint, down):
    """Stems on the face of a stack, which X points away from. Rain and wind
    have combed most of them down."""
    y, z = wide*rng.uniform(-.5, .5, count), high*rng.uniform(-.5, .5, count)
    fall = np.where(rng.random(count) < down, rng.normal(-.5*np.pi, .5, count), rng.uniform(-np.pi, .3, count))
    size = length*rng.uniform(.3, 1., count)
    t = np.array([0., .5, 1.])
    out = np.stack((np.full(count, -.012), rng.uniform(.0, .028, count), rng.uniform(-.006, .045, count)), axis=1)
    bend = fall[:, None]-.35*t*cos(fall)[:, None]
    paths = np.stack((out, y[:, None]+t*size[:, None]*cos(bend), z[:, None]+t*size[:, None]*sin(bend)), axis=-1)
    stalks(g, paths, rng.uniform(*radius, count), tint)


def cut(g, rng, count, wide, high, tint):
    """The face that a knife or a spade leaves: short ends in the thin layers
    in which it all was laid and trodden."""
    y, z = wide*rng.uniform(-.5, .5, count), high*rng.uniform(-.5, .5, count)
    layer = np.round(z/.021)
    z = .55*z+.45*.021*layer
    along = rng.choice((-1., 1.), count)*rng.uniform(.010, .062, count)
    proud = rng.uniform(.001, .017, count)
    paths = np.stack((np.stack((-.010+0.*y, y, z), axis=-1),
                      np.stack((.6*proud, y+.6*along, z+rng.normal(0., .002, count)), axis=-1),
                      np.stack((proud, y+along, z-rng.uniform(0., .012, count)), axis=-1)), axis=1)
    dark = .80+.30*sin(2.7*layer)*sin(1.3*layer+.7)
    stalks(g, paths, rng.uniform(.0008, .0017, count), tint*dark[:, None])


def drawn(g, rng, count, reach):
    """Straw laid straight down a roof. It runs along X, which points down."""
    x, y = rng.uniform(-.62, .38, count)*reach, reach*rng.uniform(-.5, .5, count)
    size = reach*rng.uniform(.35, .8, count)
    t = np.array([0., .5, 1.])
    way = rng.normal(0., .10, (count, 1))
    lift = np.stack((np.full(count, -.012), rng.uniform(.002, .016, count), rng.uniform(.0, .02, count)), axis=1)
    paths = np.stack((x[:, None]+t*size[:, None], y[:, None]+t*size[:, None]*way, lift), axis=-1)
    stalks(g, paths, rng.uniform(.0016, .0031, count),
           tints(rng, count, (np.array([.42, .315, .165]), 3.), (np.array([.27, .215, .135]), 2.)))


# How each kind is made, and the seeds of its armfuls.
MADE = {
    'fresh': (lambda g, rng: heaped(g, rng, 430, .36, .075, .36, (.0014, .0027), tints(
        rng, 430, (FRESH, 5.), (SPENT, 1.))), (11, 12, 13)),
    'spent': (lambda g, rng: heaped(g, rng, 430, .31, .045, .27, (.0013, .0029), tints(
        rng, 430, (FRESH*.62, 2.), (SPENT, 4.), (ROTTEN, 1.5)), lie=.7), (21, 22, 23)),
    'rotten': (lambda g, rng: heaped(g, rng, 360, .29, .030, .20, (.0014, .0030), tints(
        rng, 360, (SPENT*.7, 1.), (ROTTEN, 3.)), lie=.8), (31, 32)),
    'trodden': (lambda g, rng: heaped(g, rng, 260, .50, .002, .15, (.0011, .0022), tints(
        rng, 260, (FRESH*.72, 2.), (SPENT*1.25, 3.), (ROTTEN*1.6, 1.)), lie=1.3, tilt=.018), (41, 42, 43)),
    'hay': (lambda g, rng: heaped(g, rng, 560, .33, .085, .34, (.0008, .0017), tints(
        rng, 560, (HAY, 4.), (HAY*[1.2, 1.05, .9], 1.))), (51, 52, 53)),
    'hanging hay': (lambda g, rng: hanging(g, rng, 520, .50, .40, .34, (.0009, .0019), tints(
        rng, 520, (np.array([.355, .300, .165]), 3.), (np.array([.245, .205, .125]), 2.)), .68), (61, 62, 63)),
    'cut hay': (lambda g, rng: cut(g, rng, 620, .36, .27, tints(
        rng, 620, (HAY*[1.30, 1.26, 1.05], 3.), (HAY*.8, 1.))), (71, 72)),
    'dug': (lambda g, rng: cut(g, rng, 420, .30, .22, tints(
        rng, 420, (SPENT, 2.), (ROTTEN, 2.), (FRESH*.6, 1.))), (75, 76)),
    'old straw': (lambda g, rng: heaped(g, rng, 430, .40, .035, .46, (.0014, .0029), tints(
        rng, 430, (WORN, 4.), (WORN*.62, 2.), (FRESH*.8, 1.)), lie=1.1), (91, 92, 93)),
    'hanging straw': (lambda g, rng: hanging(g, rng, 430, .40, .17, .46, (.0014, .0029), tints(
        rng, 430, (WORN, 3.), (WORN*.62, 2.), (FRESH*.8, 1.)), .93), (94, 95, 96)),
    'drawn straw': (lambda g, rng: drawn(g, rng, 330, .46), (81, 82, 83)),
}
