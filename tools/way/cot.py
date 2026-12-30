"""The houses of Wharram Percy that the prepared village did not have: crucks,
daub on a foot of chalk, straw, and a hall with an open hearth in its middle.

A house is a front of twelve kinds with copies, as in York, and its household is
one of its own. household.py furnishes it. What it asks of a house stands in Hall:
x goes along the front from its left end and y into the house. docs/history/place.md
has the measures of the houses that were dug there."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent/'city'))
import cottage  # noqa: E402
import household  # noqa: E402
import inn  # noqa: E402
import kit  # noqa: E402
import within  # noqa: E402
from homes import Shim, plan  # noqa: E402
from kit import Mesh  # noqa: E402
from weather import noise, smooth  # noqa: E402

WALL = .22                       # from the outside of a wall to where the room begins
COARSE = 6.                      # how much larger the pieces are than in the prepared village
TIES = 2.20                      # what hangs in the smoke hangs so high

# Doors to the yard and behind lie opposite each other, so that one can thresh and
# drive a beast through. The foot of a cruck takes the metre from its place towards
# the middle of the house, so no door is there. No two have the same length, slope, clay, straw or age.
KINDS = {
    'Long': plan('Long', 13.2, 5.4, 5201, {
        'S': [('door', -1.35, -.25, 0., 1.98), ('open', 2.35, 3.10, 1.06, 1.80), ('half', -4.75, -4.15, 1.08, 1.68)],
        'N': [('door', -1.30, -.20, 0., 1.94), ('half', 3.55, 4.10, 1.10, 1.66)], 'E': [('open', -.32, .34, 1.14, 1.78)]}, (-3.05, .15, 3.35),
        spring=2.40, pitch=1.10, drip=.38, wash=(.480, .395, .285), straw=(.300, .212, .120), vent=1.55, ageing=.48, liggers=1, patch=('S', 4.6, 1.2, .8, .6)),
    'Broad': plan('Broad', 11.6, 5.9, 5202, {
        'S': [('door', -.20, .90, 0., 2.0), ('open', -2.75, -2.0, 1.04, 1.78), ('open', 3.95, 4.55, 1.08, 1.70)],
        'N': [('door', -.15, .90, 0., 1.95)], 'W': [('open', -.35, .30, 1.12, 1.74)]}, (-1.70, 2.05),
        spring=2.48, pitch=1.02, drip=.37, wash=(.530, .455, .350), straw=(.330, .228, .130), vent=-1.75, ageing=.28, liggers=1),
    'Old': plan('Old', 12.3, 5.2, 5203, {
        'S': [('door', -2.02, -.98, 0., 1.92), ('half', 1.55, 2.25, 1.04, 1.68), ('half', 4.35, 4.90, 1.06, 1.62)],
        'N': [('door', -2.00, -.98, 0., 1.90)], 'E': [('half', -.30, .25, 1.10, 1.64)]}, (-3.15, -.65, 2.75),
        spring=2.28, pitch=1.18, drip=.34, wash=(.400, .310, .212), straw=(.238, .172, .106), vent=.75, ageing=.90, liggers=2, patch=('S', .2, 1.3, .9, .7)),
    'Low': plan('Low', 10.0, 5.0, 5204, {
        'S': [('door', -.62, .42, 0., 1.90), ('open', 2.05, 2.70, 1.02, 1.66), ('half', -3.35, -2.80, 1.04, 1.62)],
        'N': [('door', -.60, .42, 0., 1.88)], 'W': [('open', -.28, .28, 1.08, 1.64)]}, (-1.75, 1.55),
        spring=2.24, pitch=1.14, drip=.35, wash=(.440, .350, .250), straw=(.268, .190, .112), vent=-1.75, ageing=.66, liggers=2),
    'Small': plan('Small', 7.6, 4.7, 5205, {
        'S': [('door', .75, 1.75, 0., 1.86), ('half', -1.95, -1.40, 1.00, 1.56)], 'N': [('half', -.35, .20, 1.04, 1.58)],
        'E': [('open', -.26, .26, 1.06, 1.60)]}, (-.30, ),
        spring=2.16, pitch=1.20, drip=.33, wash=(.420, .330, .235), straw=(.232, .168, .104), vent=-1.05, ageing=.80, liggers=2),
    # a house with its beasts under the same roof, who go in by a door of their own
    'Shared': plan('Shared', 15.4, 5.3, 5206, {
        'S': [('door', -1.95, -.90, 0., 1.96), ('door', 3.35, 4.65, 0., 1.98), ('half', -5.70, -5.05, 1.06, 1.68)],
        'N': [('door', -1.90, -.88, 0., 1.92), ('half', -4.35, -3.75, 1.10, 1.66)]}, (-4.20, .25, 2.85),
        spring=2.32, pitch=1.13, drip=.40, wash=(.372, .286, .196), straw=(.268, .204, .128), vent=-3.10, ageing=.72, liggers=0, stone_spacing=.84,
        spall=('S', 5.9, .70, .50, .30)),
    # walls limed not long ago, and new straw
    'Limed': plan('Limed', 10.9, 5.6, 5207, {
        'S': [('door', 1.05, 2.10, 0., 1.98), ('open', -1.75, -1.0, 1.05, 1.76), ('open', -4.30, -3.65, 1.08, 1.70)],
        'N': [('door', 1.08, 2.08, 0., 1.94)], 'E': [('half', -.30, .28, 1.12, 1.70)]}, (-2.55, .05, 3.30),
        spring=2.44, pitch=1.04, drip=.36, wash=(.640, .590, .495), straw=(.392, .284, .154), vent=-2.10, ageing=.16, liggers=1, stone_spacing=1.12),
    # the brown clay as it was laid on, never limed
    'Clay': plan('Clay', 9.4, 5.1, 5208, {
        'S': [('door', -2.10, -1.10, 0., 1.90), ('half', 1.05, 1.70, 1.02, 1.62)], 'N': [('door', -2.08, -1.12, 0., 1.86)],
        'E': [('open', -.62, -.04, 1.04, 1.60)]}, (-.35, 2.35),
        spring=2.20, pitch=1.16, drip=.36, wash=(.330, .236, .148), straw=(.302, .222, .132), vent=.80, ageing=.44, liggers=0, stone_spacing=.92),
    # old straw, grey and mended in two places
    'Grey': plan('Grey', 11.0, 5.5, 5209, {
        'S': [('door', .30, 1.35, 0., 1.94), ('half', 3.05, 3.70, 1.04, 1.68), ('open', -3.15, -2.45, 1.04, 1.70)],
        'N': [('door', .32, 1.33, 0., 1.90)]}, (-3.85, -.95, 2.55),
        spring=2.30, pitch=1.15, drip=.42, wash=(.465, .372, .262), straw=(.246, .186, .120), vent=-1.45, ageing=.86, liggers=1,
        patch=('S', -4.2, 1.1, .7, .8)),
    # a widow's one room, its daub fallen off beside the door
    'Squat': plan('Squat', 8.2, 4.6, 5210, {
        'S': [('door', -1.70, -.72, 0., 1.84), ('half', 1.25, 1.80, 1.00, 1.54)], 'N': [('half', .60, 1.12, 1.02, 1.54)]}, (.40, ),
        spring=2.10, pitch=1.22, drip=.34, wash=(.395, .318, .232), straw=(.212, .160, .108), vent=1.05, ageing=.97, liggers=0, stone_spacing=.78,
        spall=('S', 2.9, .62, .44, .36), patch=('S', .15, 1.0, .6, .5)),
    # higher walls, a larger window: the house of somebody with three oxgangs
    'Tall': plan('Tall', 12.6, 5.8, 5213, {
        'S': [('door', 2.05, 3.15, 0., 2.04), ('open', -1.10, -.20, 1.08, 1.90), ('open', -4.60, -3.85, 1.10, 1.84)],
        'N': [('door', 2.08, 3.12, 0., 1.98), ('half', -2.80, -2.20, 1.14, 1.76)], 'W': [('open', -.34, .34, 1.18, 1.86)]}, (-3.00, .70, 4.30),
        spring=2.62, pitch=.98, drip=.36, wash=(.560, .468, .338), straw=(.345, .246, .138), vent=-1.95, ageing=.34, liggers=2, stone_spacing=1.06),
    # long and low, one bay deep
    'Narrow': plan('Narrow', 10.6, 4.4, 5214, {
        'S': [('door', -.55, .45, 0., 1.86), ('half', -3.80, -3.20, 1.02, 1.58), ('half', 2.90, 3.45, 1.02, 1.58)], 'N': [('door', -.52, .42, 0., 1.84)]}, (-2.60, 1.60),
        spring=2.14, pitch=1.24, drip=.35, wash=(.430, .352, .262), straw=(.284, .204, .118), vent=2.35, ageing=.58, liggers=1, stone_spacing=.88),
}
BARNS = {
    'Barn': plan('Barn', 12.4, 5.4, 5211, {'S': [('pair', -1.20, 1.20, 0., 2.20)], 'N': [('outer', -.65, .65, 0., 2.0)]}, (-3.70, -1.60, 1.60, 3.75),
                 spring=2.62, pitch=.99, drip=.42, wash=(.330, .250, .168), straw=(.290, .186, .096), barn=True, ageing=.74, liggers=0),
    'Byre': plan('Byre', 8.6, 4.6, 5212, {'S': [('door', -.60, .60, 0., 1.96), ('half', 2.10, 2.60, 1.20, 1.60)]}, (-1.10, 1.15),
                 spring=2.18, pitch=1.12, drip=.36, wash=(.360, .275, .188), straw=(.246, .170, .100), ageing=.86, liggers=1),
}


class Hall:
    """What household.Home wants to know of a house. Nobody has built walls in it."""
    walls, rooms, ways, shops, stairs, above = [], [], [], [], None, []

    def __init__(self, spec):
        x0, y0, x1, y1 = spec.bounds
        self.name, self.wide, self.deep = spec.name, x1-x0, y1-y0
        self.x0, self.x1, self.y0, self.y1 = WALL, self.wide-WALL, WALL, self.deep-WALL
        self.back = self.y0
        side = {k: [dict(type='door' if how == 'door' else 'window', a=a-x0, b=b-x0, lo=lo, hi=hi) for how, a, b, lo, hi in spec.holes.get(k, ())] for k in 'SN'}
        self.row = side['S']
        self.doors = [q for q in side['S'] if q['type'] == 'door']
        self.windows = [q for q in side['N'] if q['type'] == 'window']
        behind = [q for q in side['N'] if q['type'] == 'door']
        self.through = bool(behind)
        # Without a door behind, that place at the wall only stays free.
        middle = .5*(self.doors[0]['a']+self.doors[0]['b'])
        self.yard = behind[0] if behind else dict(type='door', a=middle-.45, b=middle+.45, lo=0., hi=1.8)
        self.ends = [(x, -y0+.5*(a+b), .5*(lo+hi), .5*(b-a), .5*(hi-lo)) for k, x in (('W', 0.), ('E', self.wide))
                     for _, a, b, lo, hi in spec.holes.get(k, ())]
        # The fire lies in the larger half of the room, clear of the way through, and
        # its smoke finds the hole in the roof.
        x = float(np.clip(spec.vent-x0, WALL+1.2, self.wide-WALL-1.2))
        self.fire, self.fire_end = (x-.72, .5*self.deep-.58, x+.72, .5*self.deep+.58), -1

    def shut(self):
        return [self.fire]

    def shapes(self):
        """What of it is floor: the room and the doorways."""
        out = [(self.x0, self.y0, self.x1, self.y1)]
        out += [(q['a']+.05, -.30, q['b']-.05, self.y0+.05) for q in self.doors]
        return out+([(self.yard['a']+.05, self.y1-.05, self.yard['b']-.05, self.deep+.30)] if self.through else [])

    def openings(self):
        """Where its light comes from, as in within.Plan."""
        hole = lambda q, y: [.5*(q['a']+q['b']), y, within.FLOOR+.5*(q['lo']+q['hi']), .5*(q['b']-q['a'])-.04, 0., .5*(q['hi']-q['lo'])]
        out = [hole(q, 0.) for q in self.row]+[hole(q, self.deep) for q in self.windows+([self.yard] if self.through else [])]
        return out+[[x, y, within.FLOOR+z, 0., half, tall] for x, y, z, half, tall in self.ends]


class Kept:
    """As much of house.House as household.Home reads."""

    def __init__(self, hall):
        self.plan, self.high, self.shops = hall, [TIES+within.FLOOR-within.SILL+.15], []


def open_hearth(rng):
    """Stones set on edge round a bed of ash, wood that smoulders and what is used there."""
    ring = Shim(rng)
    inn.Inn.kerb(ring, np.zeros(2))
    m = Mesh()
    m.join(ring.mesh.placed([0., 0., -inn.FLOOR], (1., 0.)))
    m.join(household.fire(rng, int(rng.integers(3))).placed([-.40, 0., .012], (1., 0.)))
    return m


def cold_hearth(rng):
    """The same stones with nothing on them."""
    ring = Shim(rng)
    inn.Inn.kerb(ring, np.zeros(2))
    return ring.mesh.placed([0., 0., -inn.FLOOR], (1., 0.))


class Home(household.Home):
    """A household round an open hearth."""

    def hearth(self):
        a, b, c, e = self.plan.fire
        k = int(self.rng.integers(3))
        title = f'Open hearth {k+1}'
        at = np.array([.5*(a+c), .5*(b+e)])
        self.city.prototype(title, lambda: household.wares.righted(open_hearth(self.city.lone(title)))).append(
            [*self.there([*at, self.base]), self.yaw+np.pi*int(self.rng.integers(2)), self.size, 0., 0.])
        for s in self.rng.permutation([-1., 1.])[:int(self.rng.integers(1, 3))]:
            q = at+[s*self.rng.uniform(1.12, 1.25), self.rng.uniform(-.35, .35)]
            box = (*(q-.18), *(q+.18))
            if self.room_for(box):
                free = self.free.copy()
                free[self.cells(box)] = False
                if self.joined(free):
                    self.free = free
                    self.put('stool', q, 0., (0., -1.), turn=self.rng.uniform(0., 6.28))


    def furnish_as(self, kind):
        """What a household of this kind has. The rest is as in York."""
        self.kind = kind
        if kind == 'bare':
            # Whoever lived there is gone. The hearth is cold and swept.
            a, b, c, e = self.plan.fire
            self.city.prototype('Cold hearth', lambda: household.wares.righted(cold_hearth(self.city.lone('Cold hearth')))).append(
                [*self.there([.5*(a+c), .5*(b+e), self.base]), self.yaw, self.size, 0., 0.])
            self.against('stool')
            self.against('broom', deep=.17)
            return self
        self.hearth()
        getattr(self, '_'+kind)(None)
        self.against('hooks', 1.55)
        self.against('water')
        if self.rng.random() < .6:
            self.against('broom', deep=.17)
        self.hang(int(self.rng.integers(2, 5)))
        self.strew(int(self.rng.integers(5, 9)))
        return self

    def _rich(self, trade):
        """The largest tenant: a long table, a chest and a bed with curtains no lord has."""
        if not self.table('long table', 1, 'long form'):
            self.table()
        for name in ('chest', 'cupboard', 'wide bed', 'settle', 'cask'):
            self.against(name)
        self.against('crockery', 1.45)


def solid(name, walls):
    """Walls and roof with their height, for the lens and for looks. walls are the boxes
    that stop a man, from the left front corner of the house."""
    spec = (KINDS | BARNS)[name]
    x0, y0, x1, y1 = spec.bounds
    wide, deep = x1-x0, y1-y0
    out = [[a, b, -.6, c, d, spec.spring-.1] for a, b, c, d in walls if (c-a)*(d-b) > .16]
    for side, y in (('S', 0.), ('N', deep)):
        for how, a, b, _, hi in spec.holes.get(side, ()):
            if how in ('door', 'pair', 'outer'):
                out.append([a-x0, y-.12, hi, b-x0, y+.12, spec.spring-.1])
    # the roof in steps from the eaves to the ridge
    n = 7
    for i in range(n):
        lo, hi = .5*deep*i/n, .5*deep*(i+1)/n
        z = spec.spring+spec.pitch*lo
        for a, b in ((lo, hi), (deep-hi, deep-lo)):
            out.append([0., a, z-.05, wide, b, z+spec.pitch*(hi-lo)+.30])
    # and the gables under it
    for x in (0., wide-.24):
        for i in range(n):
            out.append([x, .5*deep*i/n, spec.spring-.1, x+.24, deep-.5*deep*i/n, spec.spring+spec.pitch*.5*deep*(i+1)/n])
    return np.array(out, float)


def trodden(spec, rng):
    """The floor of a barn: beaten chalk and clay with chaff in it, where one threshes."""
    x0, y0, x1, y1 = spec.bounds

    class Bare:
        wide, deep, through = x1-x0, y1-y0, True
        fire = -50., -50., -49., -49.
        doors = [dict(a=a-x0, b=b-x0) for _, a, b, _, _ in spec.holes['S'][:1]]
        yard = doors[0]
    m = floor(Bare, rng)
    v, _ = m.arrays()
    v[:, 6:9] *= np.array([1.5, 1.45, 1.35], 'f4')
    return m


def sheaves(rng):
    """Corn in the straw, laid as it came from the field, the ears inwards."""
    m = Mesh()
    for layer in range(5):
        for k in range(5-layer//3):
            a = np.array([-.9+.42*k+.2*(layer % 2)+rng.normal(0., .03), -.55+rng.normal(0., .04), .13+.19*layer])
            b = a+[rng.normal(0., .04), 1.05+rng.normal(0., .05), rng.normal(.02, .02)]
            n = 95
            t = rng.uniform(0., 6.28, n)
            r = .115*np.sqrt(rng.random(n))
            o = np.stack([r*np.cos(t), 0.*r, .85*r*np.sin(t)], 1)
            belt = a+(b-a)*.45
            for p, q, wide in ((a, belt, 1.25), (belt, b, 1.35)):
                kit.rods(m, p+o*(wide if p is a else 1.), q+o*(1. if p is a else wide), .0042, kit.paint([.36, .27, .135], rng, n, .22, .05), 'straw', 3, .9)
            ring = np.linspace(0., 2.*np.pi, 12)
            loop = belt+np.stack([.118*np.cos(ring), 0.*ring, .103*np.sin(ring)], 1)
            kit.rods(m, loop[:-1], loop[1:], .009, kit.paint([.30, .22, .11], rng, 11, .15, .04), 'straw', 5, .9)
    return m


def hay(rng):
    """A heap of hay that has been drawn from."""
    m = Mesh()
    n = 2600
    p = rng.normal(0., 1., (n, 2))*[.62, .42]
    top = .95*np.exp(-(p[:, 0]/.85)**2-(p[:, 1]/.62)**2)
    z = top*np.sqrt(rng.random(n))+.01
    t, long = rng.uniform(0., 6.28, n), rng.uniform(.10, .26, n)
    d = np.stack([np.cos(t), np.sin(t), rng.normal(-.05, .35, n)], 1)*long[:, None]
    c = np.column_stack([p, z])
    a, b = c-.5*d, c+.5*d
    a[:, 2], b[:, 2] = np.maximum(a[:, 2], .004), np.maximum(b[:, 2], .004)
    kit.rods(m, a, b, .0022, kit.paint([.255, .225, .105], rng, n, .28, .05), 'straw', 3, .9)
    # its heart, so that nobody looks through it
    g = np.linspace(-1., 1., 23)
    x, y = np.meshgrid(1.35*g, g, indexing='ij')
    flat = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
    h = .86*np.exp(-(x/.80)**2-(y/.58)**2)*(.85+.4*(noise(flat, .25, 71)-.4).reshape(x.shape))-.03
    q = np.stack([x, y, h], -1)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(22), np.arange(22), indexing='ij'))
    k = i*23+j
    m.add(q, kit.unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1))), q[..., :2], np.array([.135, .115, .052]), 'straw',
          np.concatenate([np.stack([k, k+23, k+24], 1), np.stack([k, k+24, k+1], 1)]), .95)
    return m


def stored(spec, rng):
    """What lies in a barn or a byre: the name and maker of each heap, its middle, the way
    it looks, its height, and half of what it takes of the floor."""
    x0, y0, x1, y1 = spec.bounds
    wide, deep = x1-x0, y1-y0
    out = []
    if spec.barn:
        for x in (1.35, 3.0, wide-1.35, wide-3.0):
            if rng.random() < .85:
                out.append(('Sheaves', sheaves, (x, deep-.95), (1., 0.), .0, (.95, .60)))
        out.append(('Hay', hay, (1.5, 1.15), (0., 1.), 0., (.75, .85)))
    else:
        out.append(('Hay', hay, (1.25, deep-1.05), (1., 0.), 0., (.90, .60)))
        if rng.random() < .7:
            out.append(('Sheaves', sheaves, (wide-1.35, deep-.95), (1., 0.), 0., (.95, .60)))
    return out


def barn_room(f):
    """How dark it is in there, and its door."""
    x0, y0, _, _ = f.spec.bounds
    holes = []
    for side, y in (('S', 0.), ('N', f.deep)):
        for how, a, b, lo, hi in f.spec.holes.get(side, ()):
            if how != 'outer':
                holes.append([*f.there(np.array([.5*(a+b)-x0, y])), f.z+.5*(lo+hi), *(f.along*(.5*(b-a)-.04)), .5*(hi-lo)])
    return dict(center=[*f.there(np.array([.5*f.long, .5*f.deep])), f.z+1.6], angle=float(np.arctan2(f.along[1], f.along[0])), stops=3.4,
                half=[.5*f.long-WALL, .5*f.deep-WALL, 2.2], openings=holes)


def floor(hall, rng):
    """Beaten earth, grey with ash about the fire and hollow where people go. Its own
    zero is the level on which they stand."""
    m = Mesh()
    nx, ny = int(hall.wide/.11), int(hall.deep/.11)
    x, y = np.meshgrid(np.linspace(.06, hall.wide-.06, nx), np.linspace(.06, hall.deep-.06, ny), indexing='ij')
    flat = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)+rng.uniform(0., 90., 3)*[1., 1., 0.]
    slow, mid, fine = (noise(flat, size, seed).reshape(x.shape) for size, seed in ((1.6, 61), (.5, 62), (.17, 63)))
    line = np.array([[.5*(q['a']+q['b']), t] for q, t in ((hall.doors[0], 0.), (hall.yard, hall.deep if hall.through else .5*hall.deep))])
    d = line[1]-line[0]
    t = np.clip(((x-line[0, 0])*d[0]+(y-line[0, 1])*d[1])/(d@d), 0., 1.)
    trod = np.exp(-((np.hypot(x-line[0, 0]-t*d[0], y-line[0, 1]-t*d[1])+.35*(mid-.5))/.50)**2)
    fire = np.hypot(x-.5*(hall.fire[0]+hall.fire[2]), y-.5*(hall.fire[1]+hall.fire[3]))
    trod = np.maximum(trod, .8*np.exp(-((fire-1.15)/.35)**2))
    z = (.014*(slow-.5)+.010*(mid-.5))*(1.-.4*trod)-.008*trod
    tone = np.array([.158, .122, .086])*(.72+.55*mid+.25*(fine-.5))[..., None]*(1.-.30*trod*(.6+.8*fine))[..., None]
    ash = .80*np.exp(-(fire/(.95+.35*(mid-.5)))**2)+.16*trod*np.exp(-fire/2.2)
    tone = tone+(np.array([.125, .115, .105])-tone)*ash[..., None]
    p = np.stack([x, y, z], -1)
    n = kit.unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
    i, j = (v.ravel() for v in np.meshgrid(np.arange(nx-1), np.arange(ny-1), indexing='ij'))
    a = i*ny+j
    m.add(p, n, p[..., :2], tone, 'earth', np.concatenate([np.stack([a, a+ny, a+ny+1], 1), np.stack([a, a+ny+1, a+1], 1)]), np.clip(.95-.20*trod, .6, .95))
    return m


def shell(name):
    """The house with its inside, black under the roof from the fire, from its left
    front corner at the level of the floor, and what stops one there."""
    spec = (KINDS | BARNS)[name]
    mesh, boxes = cottage.cottage(spec, COARSE, True)
    v, f = mesh.arrays()
    half = .5*np.array([spec.bounds[2]-spec.bounds[0], spec.bounds[3]-spec.bounds[1]])
    if name in KINDS:
        p = v[:, :3]
        inside = (abs(p[:, 0]) < half[0]-.10) & (abs(p[:, 1]) < half[1]-.08) & (p[:, 2] < spec.spring+spec.pitch*(half[1]-abs(p[:, 1]))+.16)
        q = p[inside]
        dark = smooth((q[:, 2]+.9*(noise(q, .9, 64)-.5)-1.35)/2.1)
        v[inside, 6:9] *= (1.-dark[:, None]*[.70, .74, .78]).astype('f4')
    v[:, :2] += half.astype('f4')
    out = Mesh()
    out.parts, out.faces, out.count = [v], [f], len(v)
    return out, boxes+np.tile(half, 2)
