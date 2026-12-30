"""What lies on the ground: cobbles, litter, turf, and the things of a street."""
import numpy as np
from scipy.spatial import cKDTree

import kit
import setts
from setts import cobbles  # noqa: F401  (also used by the way)
from kit import OAK, UP, unit

# Gritstone, pale broken limestone and darker water-worn stone.
PEBBLES = np.array([[.194, .138, .086], [.158, .110, .072], [.215, .165, .110],
                    [.245, .206, .147], [.285, .238, .179], [.204, .178, .130],
                    [.089, .071, .055], [.117, .095, .071], [.140, .119, .091]])
MUD = np.array([.150, .114, .077])
SILT = np.array([.101, .066, .037])
MUCK = np.array([.070, .044, .016])
STRAW = np.array([.42, .325, .155])
IRON = np.array([.075, .068, .06])


class Fronts:
    """One load of stone per frontage, even across a join of the maps."""

    def __init__(self, city):
        rows = np.array(city.footprints, float).reshape(-1, 6)
        self.d = rows[:, 2:4]
        self.wide = rows[:, 4]
        self.out = np.column_stack([self.d[:, 1], -self.d[:, 0]])
        mid = rows[:, :2]+self.out*rows[:, 5:]
        self.near = cKDTree(mid)
        self.load = np.array([city.lone('pitch', *np.round(p, 2)).random() for p in mid])

    def __call__(self, at):
        if not len(self.load):
            return np.zeros(len(at)), np.zeros(len(at), bool)
        # Test the ends too. Centres alone give the wider neighbour
        # too little paving, and a splay where the street turns.
        ids = self.near.query(at, np.arange(1, min(6, len(self.load))+1))[1]
        delta = at[:, None]-self.near.data[ids]
        along = (delta*self.d[ids]).sum(2)
        across = (delta*self.out[ids]).sum(2)
        far = np.hypot(np.maximum(abs(along)-self.wide[ids], 0.), across)+4.*(across < -.3)
        pick = ids[np.arange(len(ids)), far.argmin(1)]
        # A broad house stands in for a well-to-do household.
        rich = (self.wide[pick] >= 3.55) & (far.min(1) < 4.)
        return self.load[pick], rich


def sill(rng):
    return setts.slab(rng).placed([0., 0., -.014], [1., 0.])


DRIFT = 1.1                              # metres of wall that a drift lies against


def drift(rng, long=DRIFT):
    """Earth, grit and straw that wind, rain and feet have left against a wall.
    The wall stands along x at y nought and the street lies at negative y."""
    mesh = kit.Mesh()
    nx, ny = 19, 8
    x, t = np.meshgrid(np.linspace(-.5*long, .5*long, nx), np.linspace(0., 1., ny), indexing='ij')
    ends = np.clip((.5*long-abs(x))/.24, 0., 1.)
    ends = ends*ends*(3.-2.*ends)
    a = rng.uniform(0., 6.28, 6)
    way = .5+.24*np.sin(x*4.1+a[0])+.16*np.sin(x*9.7+a[1])+.10*np.sin(x*21.+a[2])
    wide = (.08+.26*np.clip(way, .08, 1.))*(.35+.65*ends)
    high = (.03+.061*np.clip(.5+.35*np.sin(x*5.3+a[3])+.2*np.sin(x*13.+a[4]), .05, 1.))*ends
    y = .07-t*(wide+.07)
    z = high*(1.-t)**1.6-.012*t-.004+rng.normal(0., .0022, x.shape)*(1.-t)
    p = np.stack([x, y, z], -1)
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    n = unit(n*np.sign(n[..., 2:]))
    tone = kit.paint(SILT*.92, rng, 1, .16, .03)[0]*np.exp(rng.normal(0., .07, x.shape))[..., None]
    i, j = np.meshgrid(np.arange(nx-1), np.arange(ny-1), indexing='ij')
    q = (i*ny+j).ravel()
    mesh.add(p, n, np.stack([x, y], -1)+rng.uniform(0., 5., 2), tone, 'ground',
             np.concatenate([np.stack([q, q+1, q+ny+1], 1), np.stack([q, q+ny+1, q+ny], 1)]), .95)
    k = 60
    s, f = rng.uniform(-.48, .48, k)*long, rng.beta(1.2, 1.6, k)
    c = np.clip(((s/long+.5)*(nx-1)).astype(int), 0, nx-1)
    at = np.stack([s, .05-f*(wide[c, 0]+.09), high[c, 0]*(1.-f)**1.6], 1)
    size = np.clip(.0055*np.exp(rng.normal(0., .6, k)), .003, .024)
    tone = kit.paint(MUD*1.2, rng, k, .24, .03)
    chip = rng.random(k) < .3
    tone[chip] = kit.paint([.26, .23, .185], rng, int(chip.sum()), .3, .04)
    lumps(mesh, at, size, tone, rng)
    k = int(rng.integers(8, 34))
    s, f = rng.normal(0., .19, k)*long, rng.beta(1.2, 1.6, k)
    c = np.clip(((s/long+.5)*(nx-1)).astype(int), 0, nx-1)
    at = np.stack([s, .05-f*(wide[c, 0]+.05), high[c, 0]*(1.-f)**1.6+.005], 1)
    yaw, half = rng.normal(0., .8, k), rng.uniform(.015, .08, k)
    straw(mesh, at, yaw, 2.*half, rng)
    return mesh


def skirt(rng, wide=.42):
    """Earth, crumbs and straw round the foot of a thing that has long stood
    there. It is flat in the middle and nothing at its edge."""
    mesh = kit.Mesh()
    a = np.linspace(0., 2*np.pi, 25)
    w = rng.uniform(0., 6.28, 4)
    out = 1.+.13*np.sin(2*a+w[0])+.10*np.sin(3*a+w[1])+.05*np.sin(7*a+w[2])
    share, high = np.array([0., .55, .75, .9, 1.05]), np.array([.014, .013, .010, .003, -.012])
    r = share[:, None]*wide*out
    p = np.stack([r*np.cos(a), r*np.sin(a), np.repeat(high[:, None], 25, 1)+rng.normal(0., .0012, (5, 25))], -1)
    p[:, -1] = p[:, 0]
    n = np.repeat(np.array([[[0., 0., 1.]]]), 5, 0)+np.stack([np.cos(a), np.sin(a), 0*a], -1)*np.array(
        [0., .02, .08, .12, .2])[:, None, None]
    tone = kit.paint(MUD, rng, 1, .1, .03)[0]*np.exp(rng.normal(0., .06, r.shape))[..., None]
    i, j = np.meshgrid(np.arange(4), np.arange(24), indexing='ij')
    q = (i*25+j).ravel()
    mesh.add(p, unit(n), p[..., :2]+rng.uniform(0., 5., 2), tone, 'ground',
             np.concatenate([np.stack([q, q+25, q+26], 1), np.stack([q, q+26, q+1], 1)]), .95)
    k = 46
    t, f = rng.uniform(0., 2*np.pi, k), rng.uniform(.6, 1.1, k)*wide
    size = np.clip(.0045*np.exp(rng.normal(0., .55, k)), .002, .016)
    lumps(mesh, np.stack([f*np.cos(t), f*np.sin(t), np.full(k, .006)], 1), size, kit.paint(MUD*1.2, rng, k, .25, .03), rng)
    k = 14
    t, f = rng.uniform(0., 2*np.pi, k), rng.uniform(.65, 1.05, k)*wide
    c = np.stack([f*np.cos(t), f*np.sin(t), np.full(k, .013)], 1)
    yaw, half = rng.uniform(0., 6.28, k), rng.uniform(.015, .07, k)
    straw(mesh, c, yaw, 2.*half, rng)
    return mesh


def lumps(mesh, at, size, tone, rng, flat=.6, kind='limestone', rough=.92):
    """Small stones and clods, each of twenty faces."""
    k = len(at)
    g = (1.+5.**.5)/2.
    v = unit(np.array([[-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g], [0, -1, -g],
                       [0, 1, -g], [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1]]))
    f = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2],
                  [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5],
                  [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    p = v[None]*rng.uniform(.68, 1.2, (k, 12, 1))
    a = rng.uniform(0., 2*np.pi, k)
    c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    wide = rng.uniform(.7, 1., (k, 1))
    p = np.stack([p[..., 0]*c-p[..., 1]*wide*s, p[..., 0]*s+p[..., 1]*wide*c, p[..., 2]*flat], -1)
    n = unit(p*[1., 1., 1./flat])
    p = p*np.asarray(size)[:, None, None]+np.asarray(at)[:, None]
    mesh.add(p, n, p[..., :2]+p[..., 2:], np.broadcast_to(kit.rows(tone, k)[:, None], p.shape), kind,
             f[None]+np.arange(k)[:, None, None]*12, rough)


def stalks(mesh, path, radii, colour, around=7):
    """Rounds along a bent stem. A shared ring at the bend keeps it whole."""
    k, m, _ = path.shape
    along = unit(np.gradient(path, axis=1))
    across = unit(np.cross(UP, along))
    up = np.cross(along, across)
    a = np.arange(around)*2.*np.pi/around
    n = across[:, :, None]*np.cos(a)[:, None]+up[:, :, None]*np.sin(a)[:, None]
    p = path[:, :, None]+n*np.asarray(radii)[..., None, None]
    q = np.arange(k*m*around).reshape(k, m, around)[:, :-1]
    w = np.roll(q, -1, axis=2)
    f = np.stack([q, w, w+around, q, w+around, q+around], -1).reshape(-1, 3)
    start = np.arange(k)[:, None]*m*around
    a = start+np.arange(1, around-1)
    fan = np.stack([start+np.zeros_like(a), a+1, a], -1).reshape(-1, 3)
    rgb = kit.rows(colour, k)[:, None, None]*(.84+.16*n[..., 2:])
    mesh.add(p, n, p[..., :2], rgb, 'plain', np.vstack([f, fan, fan[:, ::-1]+(m-1)*around]), .81)


def straw(mesh, at, yaw, long, rng):
    k = len(at)
    t = np.linspace(-.5, .5, 9)
    bend = rng.normal(0., .76, (k, 1))
    turn = yaw[:, None]+bend*t+rng.normal(0., .36, (k, 1))*(t > .12)
    step = np.stack([np.cos(turn), np.sin(turn), rng.normal(0., .041, turn.shape)], 2)
    path = np.cumsum(step, 1)*(long[:, None, None]/8.)
    path += at[:, None]-path[:, 4:5]
    path[:, :, 2] += rng.uniform(-.08, .05, (k, 1))*long[:, None]*(2*t)**2
    thick = rng.uniform(.00072, .00165, (k, 1))*[.83, 1., 1., 1., 1.23, .96, .89, .78, .54]
    tone = STRAW*rng.uniform(.31, .88, (k, 1))*[1., .91, .68]
    stalks(mesh, path, thick, tone)


def clots(mesh, at, radii, rng, tone=MUCK, rough=.68, cuts=2):
    """Crumbled at the sides, pressed down where they touch the ground."""
    d, f = setts.ball(cuts)
    radii = kit.rows(radii, len(at))
    p = d+rng.normal(0., .047, (len(at), len(d), 1))*d
    pick = p+rng.uniform(0., 6., (len(at), 1, 3))
    grain = setts.noise(pick.reshape(-1, 3), .64, 85).reshape(p.shape[:2])
    p *= 1.+.49*(grain[..., None]-.5)
    p[..., 2] = np.maximum(-.73+.12*p[..., 2], p[..., 2])
    p = p*radii[:, None]+np.asarray(at)[:, None]
    rgb = np.asarray(tone)*np.exp(1.15*(grain-.5)+rng.normal(0., .24, grain.shape))[:, :, None]
    faces = (f+np.arange(len(p))[:, None, None]*len(d)).reshape(-1, 3)
    v, n, uv, split = setts.boulders.skin(p.reshape(-1, 3), faces, rng)
    colour = np.empty_like(v)
    colour[split] = rgb.reshape(-1, 3)[faces]
    mesh.add(v, n, uv, np.minimum(.85, colour), 'earth', split, rough)


def kitchen(mesh, rng, item):
    """A gnawed bone, an oyster valve, a piece of pot or a wilted leaf."""
    if item == 0:
        t = np.linspace(-1., 1., 15)
        r = .006+.006*np.exp(-((abs(t)-.83)/.18)**2)
        path = np.stack([.065*t, .009*t**2, .010+.002*t**2], 1)
        bone = [.36, .283, .177]
        stalks(mesh, path[None], r[None], bone, 13)
        for end in path[[1, -2]]:
            clots(mesh, end+np.array([[0., -.006, 0.], [0., .006, 0.]]), [.011, .008, .013], rng, bone, .79)
        return
    d, faces = setts.ball(3)
    x, y, z = d.T
    if item == 1:
        # A cupped shell, ridged towards the lip.
        r = np.hypot(x, y)
        lip = np.sin(17.*np.arctan2(y, x+.9))*r**4
        p = np.stack([.039*x, .026*y*(1.+.38*x), .014*r*r+.002*lip+.002*z+.002], 1)
        tone = np.where(z[:, None] > 0., [.40, .36, .293], [.183, .165, .130])
        kind = 'plain'
    elif item == 2:
        u = np.sign(x)*abs(x)**.62
        v = np.sign(y)*abs(y)**.68
        p = np.stack([.034*u, .024*v*(1.-.27*u), .009*u*u+.004*z+.004], 1)
        tone = np.where(z[:, None] > .4, [.137, .072, .029], [.289, .106, .041])
        kind = 'clay'
    else:
        fold = .009*np.abs(y)+.004*y*np.sin(16.*x+5.*y)
        p = np.stack([.064*x, .045*y*(1.+.36*x), fold+.012*x*x+.001*z+.001], 1)
        tone = np.array([.103, .113, .026])*(1.+.38*x[:, None])
        mid = np.linspace(-.069, .046, 13)
        path = np.stack([mid, mid*0., .002+.012*(mid/.064)**2], 1)
        stalks(mesh, path[None], np.linspace(.003, .0005, 13)[None], [.26, .241, .094])
        kind = 'plain'
    p *= 1.+rng.normal(0., .032, (len(p), 1))
    v, n, uv, f = setts.boulders.skin(p, faces, rng)
    colour = np.empty_like(v)
    colour[f] = (tone*rng.uniform(.76, 1.12, (len(d), 1)))[faces]
    mesh.add(v, n, uv, colour, kind, f, .73)


def sweepings(rng, kind):
    mesh = kit.Mesh()
    if kind == 'Heap':
        at = rng.uniform([-.31, -.14, 0.], [.31, .14, 0.], (74, 3))
        at[:, 2] = .057*np.maximum(0., 1.-(at[:, 0]/.37)**2-(at[:, 1]/.18)**2)
        clots(mesh, at, rng.uniform([.036, .029, .02], [.068, .056, .038], at.shape), rng, cuts=1)
        straw(mesh, at+UP*.022, rng.normal(0., .63, len(at)), rng.uniform(.036, .158, len(at)), rng)
    elif kind == 'Rubble':
        for p in rng.normal(0., .067, (8, 2)):
            r = rng.uniform(.017, .064)
            mesh.join(setts.stone(rng, [r, .72*r, .59*r], True).placed([*p, -.004], rng.normal(size=2)))
    elif kind in ('Chips', 'Parings'):
        k = 9 if kind == 'Chips' else 4
        t = np.linspace(-.5, .5, 12)
        angle = rng.uniform(-3., 3., (k, 1))+t*rng.uniform(.08, .72 if kind == 'Chips' else 2.7, (k, 1))
        q = np.stack([np.cos(angle), np.sin(angle), .18*np.sin(angle*2.)], 2)
        q = q.cumsum(1)*rng.uniform(.003, .008, (k, 1, 1))
        q += rng.normal(0., [.043, .029, 0.], (k, 1, 3))-q[:, 6:7]+UP*.003
        tone = [.30, .178, .076] if kind == 'Chips' else [.143, .103, .062]
        stalks(mesh, q, rng.uniform(.002, .005, (k, 1))*(1.-2.8*t*t), kit.paint(tone, rng, k, .22, .04))
    elif kind == 'Pig':
        t = np.linspace(-1., 1., 6)
        at = np.stack([.058*t, .024*t*t, .012+.004*np.cos(4.*t)], 1)
        clots(mesh, at, rng.uniform(.014, .023, at.shape), rng, MUCK*.82, .54)
    elif kind in ('Cow', 'Hoof'):
        a = rng.uniform(0., 6.28, 13)
        r = rng.uniform(.015, .113, len(a))
        at = np.stack([r*np.cos(a), .78*r*np.sin(a), .009-.045*r], 1)
        size = rng.uniform(.031, .068, (len(a), 1))*[1., .94, .30]
        if kind == 'Hoof':
            at[:, 1] *= .52
            size *= [1., .61, .70]
        clots(mesh, at, size, rng, MUCK*1.15)
        straw(mesh, at+UP*.009, a, rng.uniform(.012, .039, len(a)), rng)
    else:
        kitchen(mesh, rng, 0 if kind == 'Offal' else rng.integers(4))
        if kind == 'Offal':
            at = rng.normal([0., .019, .006], [.041, .024, .003], (7, 3))
            clots(mesh, at, [.031, .019, .015], rng, [.118, .023, .012], .42)
    return mesh


def boards(city):
    return cKDTree(np.array([p for p, _ in city.counters]).reshape(-1, 2))


def doorways(city):
    """Keep the approach to a door clear as well as its threshold."""
    spots = list(city.entries)
    for p, out in city.doors:
        spots.extend([p, p+.65*out, p+1.2*out])
    return cKDTree(np.array(spots).reshape(-1, 2))


def thresholds(city, inside):
    """Lay a slab only where all four corners have firm ground. Its deck
    raises the height for feet without changing the barriers."""
    if not city.doors:
        return
    p, out = np.asarray(city.doors).transpose(1, 0, 2)
    centre = p+.24*out
    along = np.column_stack([-out[:, 1], out[:, 0]])
    corners = np.stack([centre+u*along+v*out for u, v in ((-.46, -.23), (.46, -.23), (.46, .23), (-.46, .23))])
    ok = inside(centre) & inside(corners[2]) & inside(corners[3])
    ids = np.flatnonzero(ok)
    if not len(ids):
        return
    x, y = corners[:, ids].transpose(2, 0, 1)
    z = city.ground.height(x, y)
    for i, low, high in zip(ids, z.min(0), z.max(0)):
        rng = city.lone('threshold', *np.round(p[i], 2))
        if rng.random() > .38 or high-low > .084:
            continue
        name = 'Door slab '+str(int(rng.integers(4)))
        top = high+.034
        city.prototype(name, lambda: sill(city.own(name))).append(
            [*centre[i], top-.056, np.arctan2(*along[i, ::-1]), 1., 0., 0.])
        city.decks.append((corners[:, i], top))


def cuttings(city, inside, doors, stones):
    """The boards give the outward direction even at a shop without a seller."""
    if not city.counters:
        return
    rows = np.asarray(city.counters)
    near = cKDTree(rows[:, 0])
    piles = {}
    # The lorimer has the anvil and horse gear. There is no separate
    # shoeing shop in the present roll of trades.
    waste = dict(turner='Chips', butcher='Offal', smith='Parings', lorimer='Parings')
    for p, trade in city.trades:
        if trade not in waste:
            continue
        gap, i = near.query(p)
        if gap > 1.25:
            continue
        at, out = rows[i]
        rng = city.lone('scraps', *np.round(p, 2))
        q = at+out*.32+np.array([-out[1], out[0]])*rng.uniform(-.64, .64)
        piles.setdefault(waste[trade], []).append(q)
    for kind, points in piles.items():
        q = np.array(points)
        ok = inside(q) & (doors.query(q)[0] >= 1.) & (city.ground.look('gap', *q.T) >= 60)
        city.strew(kind, 4, lambda own: sweepings(own, kind), *q[ok].T, stones=stones)


def grit(rng, count=98):
    """What lies loose on trodden earth: crumbs of it, chips and small stones."""
    mesh = kit.Mesh()
    p = np.clip(rng.normal(0., .34, (count, 2)), -.9, .9)
    size = np.clip(.0035*np.exp(rng.normal(0., .62, count)), .002, .019)
    tone = kit.paint(MUD*1.12, rng, count, .2, .02)
    stone = rng.random(count) < .20
    tone[stone] = kit.paint([.19, .165, .13], rng, int(stone.sum()), .28, .04)
    lumps(mesh, np.concatenate([p, (size*.12)[:, None]], 1), size, tone, rng)
    return mesh


def litter(rng, count=9):
    mesh = kit.Mesh()
    width = .22 if count > 50 else .016
    at = rng.normal([0., 0., .001], [width, width*.62, .0016], (count, 3))
    straw(mesh, at, rng.normal(0., .84, count), rng.uniform(.023, .158, count), rng)
    return mesh


# outlines as (radius, height) of a pot whose belly is one wide and round
POTS = {'jar': [(.52, 0.), (.60, .05), (.82, .38), (.97, .80), (1., 1.12), (.93, 1.48), (.74, 1.76), (.62, 1.90),
                (.60, 1.98), (.70, 2.08), (.73, 2.14), (.68, 2.17), (.60, 2.10), (.52, 1.90), (.50, 1.60), (0., 1.5)],
        'pan': [(.20, .02), (.55, 0.), (.82, .10), (.97, .34), (1., .62), (.93, .92), (.80, 1.10), (.78, 1.16),
                (.94, 1.27), (.97, 1.32), (.90, 1.34), (.76, 1.22), (.72, 1.0), (.70, .6), (0., .5)],
        'jug': [(.62, 0.), (.66, .05), (.72, .25), (.92, .72), (1., 1.18), (.96, 1.58), (.78, 2.02), (.58, 2.38),
                (.50, 2.72), (.50, 3.10), (.53, 3.36), (.57, 3.44), (.53, 3.48), (.45, 3.40), (.42, 3.0), (0., 2.9)]}
WARES = {'buff': ([.42, .315, .205], .82), 'red': ([.33, .165, .090], .80), 'grey': ([.17, .155, .140], .84),
         'green': ([.105, .125, .045], .24), 'olive': ([.155, .125, .045], .28)}


def pot(mesh, at, size, rng, kind=None, ware=None):
    """A pot from the wheel, a little out of round. size is its widest radius."""
    kind = kind or str(rng.choice(['jar', 'pan', 'jug'], p=[.38, .30, .32]))
    ware = ware or str(rng.choice(['green', 'olive', 'buff'] if kind == 'jug' else ['buff', 'red', 'grey', 'olive'],
                                  p=[.5, .25, .25] if kind == 'jug' else [.4, .28, .2, .12]))
    size = size*(.74 if kind == 'jug' else 1.)
    line = np.array(POTS[kind])*[1., rng.uniform(.9, 1.12)]
    t = np.linspace(0., len(line)-1., 2*len(line)-1)
    fine = np.stack([np.interp(t, np.arange(len(line)), line[:, c]) for c in range(2)], 1)
    # a curve through the corners instead of straight lines between them
    mid = fine[1:-1:2]
    fine[1:-1:2] = mid+.125*(2.*mid-np.roll(mid, 1, 0)-np.roll(mid, -1, 0))*(np.arange(len(mid)) > 0)[:, None]*(
        np.arange(len(mid)) < len(mid)-1)[:, None]
    fine[:, 0] *= 1.+rng.normal(0., .006, len(fine))*(fine[:, 0] > .3)
    tone, rough = WARES[ware]
    body = kit.paint(tone, rng, 1, .16, .05)[0]
    raw = kit.paint(WARES['buff'][0], rng, 1, .1, .04)[0]
    glazed = rough < .5
    to = rng.uniform(.25, .7)*fine[:, 1].max() if glazed else -1.

    def colour(s):
        # Glaze was poured from above and often stops short of the foot.
        return raw if glazed and fine[s, 1] < to*.6 else body*(1.+.06*np.sin(s*2.3))
    start = rng.uniform(0., 6.)
    kit.turned(mesh, at, fine*size, body, 'glaze' if glazed else 'clay', 20, rough, start, tone=colour, soft=True,
               wobble=rng.uniform(0., .018))
    if kind == 'jug':
        a = np.linspace(0., 1., 8)
        far = size*(.52+.62*np.sin(np.pi*a)**.8+.44*a)
        high = size*(3.15-1.95*a)*fine[:, 1].max()/3.48
        way = np.array([np.cos(start), np.sin(start), 0.])
        q = np.asarray(at, float)+far[:, None]*way+high[:, None]*UP
        kit.rods(mesh, q[:-1], q[1:], size*.13, body, 'glaze' if glazed else 'clay', 7, rough)


def dung(rng, fresh=True):
    """Horse dung, still in balls or trodden underfoot."""
    if not fresh:
        return sweepings(rng, 'Hoof')
    mesh = kit.Mesh()
    k = int(rng.integers(9, 14))
    angle = np.arange(k)*2.4
    r = .025*np.sqrt(np.arange(k))
    xy = np.stack([r*np.cos(angle), r*np.sin(angle)], 1)+rng.normal(0., .007, (k, 2))
    xy[-3:] *= .44
    size = rng.uniform(.021, .032, (k, 3))
    at = np.column_stack([xy, size[:, 2]*.56])
    at[-3:, 2] += .031
    clots(mesh, at, size, rng, [.089, .057, .019], .52)
    # Short fibres show at the breaks.
    straw(mesh, at+UP*size[:, 2:]*.92, angle, rng.uniform(.014, .035, k), rng)
    # Loose crumbs cling to the lower balls.
    which = rng.integers(k-3, size=26)
    crumbs = at[which]+unit(rng.normal(size=(26, 3)))*size[which]*.91
    clots(mesh, crumbs, rng.uniform(.003, .009, crumbs.shape), rng, MUCK, cuts=1)
    return mesh


def _end(mesh, z, way, r, rng):
    """The head of a cask, four or five boards let into the staves."""
    edge = np.linspace(-1., 1., int(rng.integers(4, 6))+1)
    edge[1:-1] += rng.uniform(-.06, .06, len(edge)-2)
    for a, b in zip(edge[:-1], edge[1:]):
        x = np.linspace(a+.004, b-.004, 5)*r
        y = np.sqrt(np.maximum(r*r-x*x, 0.))
        p = np.stack([np.append(x, x), np.append(-y, y), np.full(10, z+rng.normal(0., .0008))], 1)
        q = np.arange(4)
        f = np.concatenate([np.stack([q, q+1, q+6], 1), np.stack([q, q+6, q+5], 1)])
        mesh.add(p, np.broadcast_to([0., 0., way], p.shape), p[:, 1::-1]+rng.uniform(0., 3., 2),
                 kit.paint(OAK*.95, rng, 1, .12, .02)[0], 'timber', f if way > 0. else f[:, ::-1], .8)


def cask(rng, high=.82, belly=.31):
    mesh = kit.Mesh()
    count, cuts = 18, 8
    t = np.linspace(0., 1., cuts+1)
    r = belly*(.80+.20*np.sin(np.pi*t))
    a = np.linspace(0., 2*np.pi, count+1)
    tone = kit.paint(OAK*1.05, rng, count, .12, .02)
    for i in range(count):
        b = np.linspace(a[i]+.004, a[i+1]-.004, 3)
        ring = np.stack([np.cos(b), np.sin(b)], 1)
        p = np.empty((3, cuts+1, 3))
        p[..., :2] = ring[:, None]*r[None, :, None]
        p[..., 2] = t*high
        n = np.empty_like(p)
        n[..., :2] = ring[:, None]
        n[..., 2] = 0.
        uv = np.stack(np.broadcast_arrays((b*belly)[:, None], (t*high)[None]), -1)+i*.31
        q = (np.arange(2)[:, None]*(cuts+1)+np.arange(cuts)).ravel()
        m = cuts+1
        f = np.stack([q, q+m, q+m+1, q, q+m+1, q+1], 1).reshape(-1, 3)
        mesh.add(p, n, uv, np.broadcast_to(tone[i], p.shape), 'timber', f, .8)
    for z in (.05, .16, .30, high-.30, high-.16, high-.05):
        s = belly*(.80+.20*np.sin(np.pi*z/high))
        kit.turned(mesh, (0., 0., z-.02), [(s+.001, 0.), (s+.011, .004), (s+.011, .036), (s+.001, .04)],
                   OAK*.9, 'osier', 28)
    ring = np.stack([np.cos(a), np.sin(a)], 1)
    p = np.stack([np.append(ring*(r[0]-.006), np.zeros((count+1, 1))+.004, 1),
                  np.append(ring*(belly-.012), np.zeros((count+1, 1))+.5*high, 1),
                  np.append(ring*(r[0]-.006), np.zeros((count+1, 1))+high-.004, 1)])
    q = (np.arange(2)[:, None]*(count+1)+np.arange(count)).ravel()
    mesh.add(p, np.broadcast_to(np.append(-ring, np.zeros((count+1, 1)), 1), p.shape), p[..., 1:], OAK*.35, 'timber',
             np.concatenate([np.stack([q, q+count+2, q+1], 1), np.stack([q, q+count+1, q+count+2], 1)]), .9)
    for z, way in ((high-.028, 1.), (.028, -1.)):
        _end(mesh, z, way, r[0]-.003, rng)
    return mesh


def basket(rng, high=.34, wide=.24):
    mesh = kit.Mesh()
    a = np.linspace(0., 2*np.pi, 49)
    tone = np.array([.30, .215, .115])
    for i in range(int(high/.017)):
        z = .012+i*.017
        r = wide*(.78+.22*np.sqrt(z/high))+.006*np.cos(12*a+(i % 2)*np.pi)
        p = np.stack([r*np.cos(a), r*np.sin(a), np.full_like(a, z)], 1)
        kit.rods(mesh, p[:-1], p[1:], .0095, kit.paint(tone, rng, 48, .12, .03), 'osier', 5, .8)
    b = np.linspace(0., 2*np.pi, 13)[:-1]
    foot = np.stack([wide*.78*np.cos(b), wide*.78*np.sin(b), np.zeros(12)], 1)
    head = np.stack([wide*np.cos(b), wide*np.sin(b), np.full(12, high+.02)], 1)
    kit.rods(mesh, foot, head, .007, tone, 'osier', 5)
    kit.flat(mesh, np.stack([wide*.8*np.cos(b), wide*.8*np.sin(b), np.full(12, .02)], 1), tone*.6,
             'osier')
    return mesh


def hurdle(rng, long=1.85, high=1.15):
    """Hazel woven between ten stakes."""
    mesh = kit.Mesh()
    n = 10
    x = np.linspace(-.5*long, .5*long, n)
    tone = np.array([.255, .195, .125])
    kit.rods(mesh, np.stack([x, 0*x, 0*x-.12], 1), np.stack([x, 0*x, 0*x+high+.06], 1),
             rng.uniform(.014, .019, n), tone, 'bark', 7, rng=rng)
    s = np.linspace(-.5*long-.03, .5*long+.03, 37)
    for i in range(int(high/.038)):
        z = .04+i*.038
        w = .021*np.cos((s+.5*long)/long*(n-1)*np.pi+(i % 2)*np.pi)
        p = np.stack([s, w, np.full_like(s, z)+rng.normal(0., .003, len(s))], 1)
        kit.rods(mesh, p[:-1], p[1:], rng.uniform(.009, .015), kit.paint(tone, rng, 1, .2, .03)[0],
                 'bark', 5, rng=rng)
    return mesh


def wood(mesh, *way, **how):
    """Timber of things in use, cleft and trimmed by hand."""
    kit.beams(mesh, *way, hewn=.0028, checks=.7, **how)


def wheel(mesh, centre, radius, rng):
    c = np.asarray(centre, float)
    n = 12
    a = np.arange(n)*2*np.pi/n
    ray = np.stack([np.cos(a), np.zeros(n), np.sin(a)], 1)
    wood(mesh, c+ray*.09, c+ray*(radius-.06), .05, .035, kit.paint(OAK, rng, n, .1, .01), rng,
              up=[0., 1., 0.], cuts=1)
    b = np.linspace(0., 2*np.pi, 37)
    ring = np.stack([np.cos(b), np.zeros(37), np.sin(b)], 1)
    for i in range(6):
        t = ring[i*6:i*6+7]*(radius-.045)
        kit.beams(mesh, c+t[:-1], c+t[1:], .075, .09, OAK*1.02, rng, up=[0., 1., 0.], cuts=1,
                  wander=0., caps=False)
    t = ring*(radius+.004)
    kit.beams(mesh, c+t[:-1], c+t[1:], .062, .012, IRON, rng, up=[0., 1., 0.], cuts=1, wander=0.,
              caps=False, kind='iron', rough=.6, edge=.002)
    y = np.array([0., 1., 0.])
    kit.rods(mesh, [c-y*.16], [c+y*.16], .095, OAK*.95, 'timber', 16, rng=rng)
    kit.rods(mesh, [c-y*.165, c+y*.06], [c-y*.13, c+y*.095], .101, IRON, 'iron', 16, .6)


def cart(rng, load=True):
    """A two wheeled cart with its shafts on the ground."""
    mesh = kit.Mesh()
    long, wide, bed, r = 2.5, 1.12, .86, .68
    for s in (-1., 1.):
        wheel(mesh, (0., s*(.5*wide+.14), r), r, rng)
        wood(mesh, [[-.5*long, s*.44, bed-.06]], [[.5*long+.05, s*.44, bed-.06]], .09, .1, OAK, rng)
        wood(mesh, [[.5*long, s*.40, bed-.06]], [[.5*long+1.75, s*.36, .09]], .07, .075, OAK, rng,
                  bow=[[0., 0., .09]], cuts=6)
        for z in (.18, .42):
            wood(mesh, [[-.5*long, s*.53, bed+z]], [[.5*long, s*.53, bed+z]], .035, .05, OAK, rng)
        x = np.linspace(-.5*long+.05, .5*long-.05, 9)
        kit.rods(mesh, np.stack([x, 0*x+s*.53, 0*x+bed], 1), np.stack([x, 0*x+s*.545, 0*x+bed+.5], 1),
                 .015, OAK, 'timber', 6, rng=rng)
    wood(mesh, [[0., -.5*wide-.2, r]], [[0., .5*wide+.2, r]], .08, .08, OAK, rng)
    n = 7
    y = np.linspace(-.5*wide+.08, .5*wide-.08, n)
    wood(mesh, np.stack([0*y-.5*long, y, 0*y+bed], 1), np.stack([0*y+.5*long, y, 0*y+bed], 1),
              wide/n-.006, .028, kit.paint(OAK, rng, n, .1, .01), rng, cuts=3)
    for x in (-.5*long, .5*long):
        z = np.array([.09, .24, .39])
        wood(mesh, np.stack([0*z+x, 0*z-.5, bed+z], 1), np.stack([0*z+x, 0*z+.5, bed+z], 1), .022,
                  .14, OAK, rng)
    if load:
        for x, y in ((-.92, -.22), (-.85, .24), (-.36, .02), (.12, -.24), (.16, .22), (.68, .03)):
            if rng.random() < .9:
                sack(mesh, (x+rng.normal(0., .03), y+rng.normal(0., .02), bed+.015), rng, rng.uniform(.27, .33))
    return mesh


def sack(mesh, at, rng, size=.30):
    """A full sack that stands or leans, tied at its neck. What is in it
    bulges, and the cloth folds where it is drawn together."""
    n, m = 26, 37
    t, a = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 2*np.pi, m), indexing='ij')
    r = np.interp(t, [0., .02, .08, .22, .45, .66, .78, .85, .89, .94, 1.],
                  [0., .40, .62, .72, .70, .60, .42, .20, .12, .19, .30])
    w = rng.uniform(0., 6.28, 9)
    lump = (1.+.09*np.cos(2*a+w[0])+.05*np.cos(3*a+w[1]+2.*t)+.035*np.sin(5*a+w[2]+6.*t)
            + .025*np.sin(9.*t*2.+w[3]+a*2.))
    fold = np.clip((t-.60)/.25, 0., 1.)
    lump += fold*(.11*np.sin(11*a+w[4])+.07*np.sin(17*a+w[5]+4.*t))+.012*np.sin(23*a+w[6]+9.*t)
    lean = rng.normal(0., .10, 2)
    z = 1.75*size*t*(1.-.05*np.cos(a-w[7])*t)-.05*size*np.sin(np.pi*t)
    p = np.stack([size*r*lump*np.cos(a)+lean[0]*z, size*r*lump*np.sin(a)+lean[1]*z, np.maximum(z, 0.)], -1)
    p[:, -1] = p[:, 0]
    normal = unit(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
    away = p-np.array([0., 0., .8*size])
    normal = normal*np.where((normal*away).sum(-1, keepdims=True) < 0., -1., 1.)
    tone = kit.paint([[.36, .29, .19], [.42, .36, .26], [.28, .22, .15]][rng.integers(3)], rng, 1, .12, .03)[0]
    dirt = 1.-.30*np.exp(-t/.08)-.10*np.clip(np.sin(3.*a+w[8])*np.sin(7.*t+w[3]), 0., 1.)
    i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
    q = (i*m+j).ravel()
    mesh.add(np.asarray(at, float)+p, normal, np.stack([a*size, t*1.75*size], -1)*2.5, tone*dirt[..., None], 'linen',
             np.concatenate([np.stack([q, q+1, q+m+1], 1), np.stack([q, q+m+1, q+m], 1)]), .95)
    ring = np.linspace(0., 2*np.pi, 15)
    for k in range(3):
        o = np.asarray(at, float)+np.array([*(lean*1.55*size), 1.55*size+.011*k])
        e = o+.145*size*np.stack([np.cos(ring), np.sin(ring), 0.*ring], 1)
        kit.rods(mesh, e[:-1], e[1:], .006, [.33, .27, .17], 'cord', 5)


def table(rng, long=2.2, wide=.8, high=.84, cloth=None):
    """Boards on two trestles, as a stall is set up in the morning."""
    mesh = kit.Mesh()
    n = 4
    y = (np.arange(n)+.5)/n*wide-.5*wide
    wood(mesh, np.stack([0*y-.5*long, y, 0*y+high], 1), np.stack([0*y+.5*long, y, 0*y+high], 1),
              wide/n-.004, .032, kit.paint(OAK*1.15, rng, n, .1, .01), rng, cuts=3)
    for x in (-.32*long, .32*long):
        wood(mesh, [[x, -.5*wide+.03, high-.05]], [[x, .5*wide-.03, high-.05]], .07, .07, OAK, rng)
        for s in (-1., 1.):
            wood(mesh, [[x-.12, s*.27, 0.], [x+.12, s*.27, 0.]],
                      [[x, s*.22, high-.07], [x, s*.22, high-.07]], .05, .045, OAK, rng, cuts=1)
    return mesh


def lantern():
    """A lantern of tinned iron with panes of horn, below its grip at zero.
    The frame and the horn, whose measures the light of the game knows."""
    tin = np.array([.20, .19, .17])
    frame, horn = kit.Mesh(), kit.Mesh()
    kit.turned(frame, (0., 0., -.335), [(0., 0.), (.066, 0.), (.068, .008), (.062, .018), (0., .02)], tin, 'iron', 20, .6)
    kit.turned(frame, (0., 0., -.133), [(.064, 0.), (.066, .006), (.040, .045), (.022, .075), (.020, .092), (0., .095)],
               tin, 'iron', 20, .6)
    a = np.arange(6)*np.pi/3
    p = np.stack([.0575*np.cos(a), .0575*np.sin(a), 0*a], 1)
    kit.rods(frame, p-UP*.318, p-UP*.130, .0032, tin, 'iron', 6, .6)
    a = np.linspace(-.5*np.pi, 1.5*np.pi, 17)
    ring = np.stack([.026*np.cos(a), 0*a, .026*np.sin(a)-.014], 1)
    kit.rods(frame, ring[:-1], ring[1:], .003, IRON, 'iron', 6, .6)
    kit.turned(horn, (0., 0., -.317), [(.055, 0.), (.0555, .184)], [.42, .30, .15], 'plain', 24, .4, soft=True)
    return frame, horn


def trough(rng):
    mesh = kit.Mesh()
    for s in (-1., 1.):
        kit.boxes(mesh, [[0., s*.27, .27], [s*.85, 0., .27]], [[.95, .07, .27], [.10, .2, .27]],
                  [.36, .33, .27], rng, bevel=.025)
    kit.boxes(mesh, [[0., 0., .06]], [.9, .25, .06], [.3, .28, .23], rng)
    kit.flat(mesh, [[-.78, -.2, .42], [.78, -.2, .42], [.78, .2, .42], [-.78, .2, .42]],
             [.02, .025, .022], 'plain', .06)
    return mesh


def logs(rng, long=.9, count=26):
    mesh = kit.Mesh()
    row, z, x = 7, .07, 0
    at = []
    for r in range(5):
        for i in range(row-r):
            at.append(((i-.5*(row-r-1))*.135, z+r*.118))
    at = np.array(at)[:count]
    k = len(at)
    a = np.stack([np.full(k, -.5*long)+rng.normal(0., .03, k), at[:, 0], at[:, 1]], 1)
    b = a+np.stack([np.full(k, long), rng.normal(0., .01, k), rng.normal(0., .008, k)], 1)
    kit.rods(mesh, a, b, rng.uniform(.05, .068, k), kit.paint([.19, .15, .10], rng, k, .15, .02), 'bark',
             9, rng=rng)
    return mesh
