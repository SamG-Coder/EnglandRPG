"""Stamford Bridge in 1368: a mill and its weir, a chapel with a hermit, six
houses and an oven by the street that leads to the bridge.

make.py builds it into the way between the village and York. path.HOMES says
where the ground is level, yards.py works on that ground, and mill.py, chapel.py
and homes.py make what stands on it. docs/history/stamford.md says what is
evidence and what is a guess."""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import boulders  # noqa: E402
import chapel  # noqa: E402
import doorsteps  # noqa: E402
import fence  # noqa: E402
import front  # noqa: E402
import homes  # noqa: E402
import house  # noqa: E402
import inn  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import mill  # noqa: E402
import path  # noqa: E402
import roof  # noqa: E402
import stone  # noqa: E402
import street  # noqa: E402
import tackle  # noqa: E402
import village_rooms  # noqa: E402
import water  # noqa: E402
import wares  # noqa: E402
import way  # noqa: E402
import wood  # noqa: E402
import yards  # noqa: E402
from kit import UP, Mesh, unit  # noqa: E402
import weather  # noqa: E402
from weather import noise, smooth  # noqa: E402
from yards import Frame, Path as Trodden, beds, patch  # noqa: E402

FILE = HERE.parents[1]/'assets'/'life'/'stamford-places.json'
MILL_UP, MILL_OFF = 147.5, 16.3          # metres up the river from the bridge, and from its middle
MILL_FLOOR = -45.66
CLOSED = {'Smith': 1, 'Ferryman': 0, 'Reeve': 4, 'Widow': 6}      # by their number in path.HOMES
ALE, TALL, OVEN = 3, 5, 2
WIDE = 9.2                               # the front of the house with two storeys
CELL = .125                              # of the grid on which walls stop him


def order():
    """The level places as path.HOMES has them, found by where they lie."""
    want = [(-240.5, 34.5), (-229.5, 58.5), (-265.5, 63.), (-238., 80.), (-271.5, 86.), (-240., 101.), (-243., 126.)]
    rows = path.HOMES
    return [min(rows, key=lambda h: np.hypot(h[0]-x, h[1]-y)) for x, y in want]


HOMES = order()


def places(river, bridge):
    """The frames of all that stands here, by name."""
    out = {}
    for name, k in CLOSED.items():
        x, y, _, _, look = HOMES[k][:5]
        b = homes.CLOSED[name].bounds
        out[name] = Frame(name, (x, y), look, b[2]-b[0], b[3]-b[1])
    x, y, _, _, look = HOMES[ALE][:5]
    out['Ale house'] = Frame('Ale house', (x, y), look, homes.LONG, homes.DEEP)
    x, y, long, _, look = HOMES[TALL][:5]
    out['Franklin'] = Frame('Franklin', (x, y), look, WIDE, 6.2)
    x, y, _, _, look = HOMES[OVEN][:5]
    out['Oven'] = Frame('Oven', np.array([x, y])+3.0*unit(np.array(look, float)), look, 4.0, 3.8)
    p, d = river.at(bridge-MILL_UP)
    n = np.array([-d[1], d[0]])
    out['Mill'] = Frame('Mill', p+n*MILL_OFF, n, mill.LONG, mill.DEEP, MILL_FLOOR, back=.8)
    out['Chapel'] = Frame('Chapel', (-269.5, 125.6), (.10, -.995), chapel.LONG, chapel.WIDE+chapel.OUT, margin=.7)
    return out


def corner(f):
    """Where the zero of the chapel lies in its frame."""
    return np.array([-.5*f.long, -.5*f.deep])


def to_road(f, x, y=None, more=0.):
    """A path from the road to a door of a house, x along its front."""
    door = f.there([x, (y if y is not None else -.5*f.deep-.35)])
    step = f.there([x, (y if y is not None else -.5*f.deep-.35)-1.2])
    s = way.ROAD.near(*step[:, None])[1][0]+more
    on, d = way.ROAD.at(s)
    n = unit(step-on)
    return Trodden([on+n*1.3, .5*(on+n*1.3+step)+.5*np.array([-n[1], n[0]]), step, door])


def two_storeys():
    """The front of the only house here with two, and random numbers for the rest."""
    rng = np.random.default_rng([1368, 1366])
    it, _ = front.choose(rng, [], WIDE, 2, trade=False)
    return it, rng


def ground(york):
    """The land of the way with this village on it."""
    river = way.Line(way.spline(way.RIVER, 1.))
    bridge = float(river.near(*way.ROAD.at(way.BRIDGE)[0])[1])
    f = places(river, bridge)
    mid = lambda name, side='S', k=0: .5*sum(homes.CLOSED[name].holes[side][k][1:3])
    paths = [to_road(f[name], mid(name)) for name in CLOSED if name != 'Widow']
    paths.append(to_road(f['Ale house'], .5*sum(homes.ALE_DOOR)))
    paths.append(to_road(f['Oven'], -.2))
    # those that open on the green are reached over it
    w, tall, c, m = f['Widow'], f['Franklin'], f['Chapel'], f['Mill']
    paths.append(Trodden([(-257.8, 122.), (-253., 125.5), w.there([mid('Widow'), -.5*w.deep-1.3]), w.there([mid('Widow'), -.5*w.deep-.35])]))
    door = next(.5*(q['a']+q['b']) for q in two_storeys()[0].rows[0] if q['type'] == 'door')-.5*tall.long
    paths.append(Trodden([(-256.6, 96.), (-251., 99.5), tall.there([door, -.5*tall.deep-1.5]), tall.there([door, -.5*tall.deep-.35])]))
    o = corner(c)
    south = lambda y: c.there(o+[chapel.DOOR, y])
    at = way.ROAD.at(way.ROAD.near(*south(-2.)[:, None])[1][0])[0]
    paths.append(Trodden([at+unit(south(-2.)-at)*1.4, south(-2.6), south(-.4)], .6))
    x = chapel.CELL[1]-chapel.CELL_DOOR
    end = c.there(o+[x, chapel.WIDE+chapel.OUT+.35])
    paths.append(Trodden([(-259.4, 136.), (-262.5, 135.2), c.there(o+[x, chapel.WIDE+chapel.OUT+2.4]), end], .38, .8))
    door = .5*sum(mill.DOOR)
    paths.append(Trodden([(-245.3, 242.5), (-240.6, 248.5), m.there([door-1.2, -.5*m.deep-3.6]), m.there([door, -.5*m.deep-.4])], .95))
    spots = [patch((-252., 111.), (5.4, 13.), (1., 0.), .78, .1, 551), patch((-255.5, 96.), (4., 5.), (1., 0.), .8, .2, 561),
             patch(m.there([-.6, -.5*m.deep-3.2]), (6.2, 3.4), m.along, .95, .25, 571),
             patch(f['Oven'].there([0., -2.6]), (2.6, 1.5), f['Oven'].along, .95, 0., 581),
             patch(f['Ale house'].there([-1.2, -5.1]), (4.6, 1.9), f['Ale house'].along, .95, .15, 591),
             patch((-279.5, 135.), (2.4, 5.), (1., 0.), .7, .3, 601)]
    at, along = drawn_up(river, bridge)
    spots.append(yards.cleared(at, (2.45, .62), along))
    dug = []
    for k, name in enumerate((*CLOSED, 'Ale house', 'Franklin')):
        g = f[name]
        if name != 'Ale house':
            spots.append(patch(g.there([.6*(-1)**k, -.5*g.deep-1.5]), (2.8, 1.5), g.along, .85, .05*k, 611+10*k))
        at, half = GARDENS[name]
        spots.append(beds(g.there(at), half, g.along, 701+10*k))
        dug.append(Frame(name, g.there(at), g.front, 2.*half[0], 2.*half[1]))
    out = yards.Land(york, f.values(), paths, spots, lambda land, x, y, look: pit(m, x, y, look))
    out.place, out.dug = f, dug
    out.yards = [(m.there([1.0, -5.0]), m.along, (13.5, 10.)), ((-243., 118.), (0., 1.), (22., 11.))]
    return out


def drawn_up(river, bridge):
    """Where the boat lies on the bank, and which way."""
    p, d = river.at(bridge-13.5)
    n = np.array([-d[1], d[0]])
    return p+n*14.6, unit(n*.75-d*.66)


# the garden behind each house: its middle by the house, and half its length and width
GARDENS = {'Smith': ((-1.5, 6.6), (3.4, 1.9)), 'Ferryman': ((1.0, 6.0), (2.8, 1.7)), 'Reeve': ((-.6, 7.3), (3.6, 1.8)),
           'Widow': ((-1.0, 5.6), (2.6, 1.6)), 'Ale house': ((2.4, 6.2), (3.2, 1.8)), 'Franklin': ((.4, 6.4), (3.6, 2.0))}


def pit(m, x, y, look):
    """The hollow under the mill for its gear, and the race beside it."""
    on = m.near(x, y, 12.)
    if not len(on):
        return
    u, v = m.own(x[on], y[on])
    z = look['z'][on]
    # It ends within the walls, so that no gap shows outside at their foot.
    within = (abs(u) < .5*m.long-.30) & (abs(v) < .5*m.deep-.30)
    deep = smooth((v+.7)/.9)*smooth((2.3-u)/.8)
    z = np.where(within, m.z-.42-3.55*deep, z)
    # from the wall of the mill to the wall in the river, and below the sluice
    # Earth lies level behind the wall that holds the bank.
    for a, b, top in mill.BANKED:
        behind = smooth((u-a+.05)/.1)*smooth((b+.35-u)/.4)*smooth((v-.5*m.deep+1.6)/.7)*(v < mill.BANK[1]-.08)
        z = z+behind*np.maximum(m.z+top-.10-z, 0.)
    race = smooth((v-.5*m.deep+.18)/.12)*smooth((mill.RACE[1]+.55-v)/.12)*smooth((9.5-u)/2.5)*smooth((u+11.)/3.)
    bed = np.where(u > mill.GATE, -3.30, -4.05)+m.z
    z = z+race*~within*(np.minimum(z, bed)-z)
    look['z'][on] = z
    look['wet'][on] = np.maximum(look['wet'][on], race)
    look['bare'][on] = np.maximum(look['bare'][on], np.maximum(race, within))


# what is on the water

def river(land):
    """The sheet of the river: over the slanting weir, and through the race."""
    crest = land.bridge-way.WEIR
    s = np.unique(np.concatenate([np.arange(0., land.river.metres[-1], 2.), crest+np.arange(-23., 6., .5),
                                  land.bridge-MILL_UP-mill.GATE+np.array([-.02, .02])]))
    t = np.array([-18., -15.5, -14., -13., -12., -10., -6., -2., 2., 6., 10., 11.58, 11.60, 13., 14., 15.5, 18.])
    along, off = np.repeat(s, len(t)), np.tile(t, len(s))
    z = land.stands_at(off, along)
    # It shoots out under the gate, strikes the wheel and slows down behind it.
    u = land.bridge-MILL_UP-along
    low = land.water(land.bridge-130.)
    high = land.water(land.bridge-170.)
    shot = np.interp(u, [-6., -2., 0., 1.2, mill.GATE-.03, mill.GATE+.01], [low, low+.03, low+.10, low+.20, low+.34, high])
    race = (off > 11.59) & (u > mill.BELOW)
    z = np.where(race & (u < mill.GATE+.005), shot, z)
    # Before and behind the wall its speed changes little by little to the side,
    # else one would see lines where the race begins and ends.
    speed, chart = water.flow(land, along, off)
    walled = (u > mill.BELOW) & (u < mill.ABOVE)
    drawn = 1.3*smooth((9.-u)/5.)*smooth((u+9.)/5.)*np.where(walled, race, smooth((off-9.6)/2.6))
    return water.beside(land.river, along, off), z, water.grid(len(s), len(t)), water.RIVER, np.maximum(speed, drawn), chart


# what stands on the ground

def bare_stall(rng):
    """A stall between two markets: boards on trestles, four poles, no cloth."""
    m = Mesh()
    m.join(street.table(rng, 2.3, .78, .82))
    grey = np.array([.235, .205, .165])
    q = np.array([[-1.25, -.62], [1.25, -.62], [1.25, .62], [-1.25, .62]])
    top = np.array([1.94, 1.98, 2.24, 2.20])
    kit.rods(m, np.c_[q, np.full(4, -.3)], np.c_[q+rng.normal(0., .02, (4, 2)), top], .030, kit.paint(grey, rng, 4, .1, .02), 'bark', 8, .8, rng=rng)
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        d = .12*unit(np.append(q[b]-q[a], 0.))
        kit.rods(m, [np.append(q[a], top[a]-.05)-d], [np.append(q[b], top[b]-.05)+d], .022, kit.paint(grey, rng, 1, .1, .02)[0], 'bark', 7, .8, rng=rng)
    return m


def midden(rng):
    """The dung of the green, heaped for the fields, straw in it."""
    m = Mesh()
    n = 61
    g = np.linspace(-1.5, 1.5, n)
    x, y = np.meshgrid(g, g, indexing='ij')
    p = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
    r = np.hypot(x/1.15, y/.95)+.25*(noise(p+5., .7).reshape(x.shape)-.5)
    # thrown there by the forkful
    inside = smooth((1.12-r)/.2)
    z = .72*smooth((1.05-r)/.95)+inside*(.17*(noise(p+9., .30)-.5)+.09*(noise(p+2., .11)-.5)).reshape(x.shape)-.05-.7*np.clip(r-1.05, 0., 1.)
    q = np.stack([x, y, z], -1)
    tone = np.array([.115, .078, .046])*np.exp(.9*(noise(p+3., .4)-.5)+.5*(noise(p+1., .1)-.5)).reshape(x.shape)[..., None]
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(n-1), indexing='ij'))
    a = i*n+j
    m.add(q, unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1))), q[..., :2], tone, 'earth',
          np.concatenate([np.stack([a, a+n, a+n+1], 1), np.stack([a, a+n+1, a+1], 1)]), .9)
    clod, f = boulders.ball(2)
    for k in range(110):
        s = rng.normal(0., .5, 2)*[1.15, .95]
        i, j = np.clip(((s+1.5)/3.*(n-1)).round().astype(int), 0, n-1)
        size = float(min(np.exp(rng.normal(np.log(.030), .45)), .065))
        c = clod*[size, size*rng.uniform(.6, 1.), size*rng.uniform(.4, .7)]*(1.+1.1*(noise(clod+k, .6)-.5)+.8*(noise(clod+k, .3)-.5))[:, None]
        m.add(c+[*s, z[i, j]-.1*size], unit(clod+.35*(noise(clod+k, .2)-.5)[:, None]), c[:, :2]+c[:, 2:], np.array([.115, .078, .046])*rng.uniform(.6, 1.5), 'earth', f, .9)
    k = 3000
    s = rng.uniform(-1.3, 1.3, (k, 2))
    on = (np.hypot(s[:, 0]/1.15, s[:, 1]/.95) < 1.1) & (noise(np.column_stack([s, 0.*s[:, 0]]), .35, 9) > .34+.12*rng.random(k))
    s = s[on]
    i, j = (np.clip(((s+1.5)/3.*(n-1)).round().astype(int), 0, n-1)).T
    turn, long = rng.uniform(0., 6.28, len(s)), rng.uniform(.06, .19, len(s))
    a = np.column_stack([s, z[i, j]+.008])
    # each lies along the side of the heap
    dz = np.stack(np.gradient(z, g, g), -1)[i, j]
    d = np.stack([np.cos(turn), np.sin(turn)], 1)
    d = np.column_stack([d, (d*dz).sum(1)+rng.normal(0., .12, len(s))])*.5*long[:, None]
    kit.rods(m, a-d, a+d, .0028, kit.paint([.30, .235, .125], rng, len(s), .25, .05), 'straw', 3, .9)
    return m


def trough(rng):
    """A trough hollowed out of one block of stone, worn by beasts and ropes."""
    m = Mesh()
    n = 88
    a = np.arange(n)*2.*np.pi/n

    def ring(long, wide, power=7.):
        # a box with round corners seen from above
        c, s = np.cos(a), np.sin(a)
        r = (abs(c)**power+abs(s)**power)**(-1./power)
        return np.stack([long*c*r, wide*s*r], 1)
    turn = [(1.00, .355, -.12), (1.00, .355, .10), (.99, .350, .30), (.985, .345, .46), (.965, .330, .515), (.93, .30, .535), (.89, .262, .53),
            (.865, .240, .505), (.85, .228, .44), (.835, .218, .36)]
    # finer from ring to ring
    t = np.linspace(0., len(turn)-1., 34)
    long, wide, z = (np.interp(t, np.arange(len(turn)), q) for q in np.array(turn).T)
    p = np.stack([np.column_stack([ring(l, w), np.full(n, h)]) for l, w, h in zip(long, wide, z)])
    out = unit(p*[.3, 1., 0.])
    q = p.reshape(-1, 3)
    rough = (.030*(noise(q, .32, 41)-.5)+.014*(noise(q, .07, 42)-.5)+.005*(noise(q, .022, 43)-.5)).reshape(p.shape[:2])
    p = p+out*rough[..., None]
    # the long sides have sunk where most of them drink
    top = smooth((p[..., 2]-.40)/.1)
    p[..., 2] -= top*(.030*np.exp(-((p[..., 0]-.35)/.22)**2)+.018*np.exp(-((p[..., 0]+.45)/.18)**2)+.4*rough)
    p[0, :, 2] = -.12
    q = np.concatenate([p, p[:, :1]], 1)
    normal = np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0))
    normal[:, 0] = normal[:, -1] = normal[:, 0]+normal[:, -1]
    normal = unit(normal)
    round_ = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(q[3], axis=0), axis=1))])
    up = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(q[:, 5], axis=0), axis=1))])
    uv = np.stack(np.broadcast_arrays(round_[None], up[:, None]), -1)
    r = q.reshape(-1, 3)
    tone = np.array([.285, .262, .205])*np.exp(.5*(noise(r, .16, 44)-.5)+.4*(noise(r, .03, 45)-.5))[:, None]
    low = smooth((.22-r[:, 2]+.12*(noise(r, .1, 46)-.5))/.22)*np.repeat(t < 5., n+1)
    slime = np.repeat(smooth((t-6.)/2.), n+1)*.75
    tone = tone*(1.-.45*low-slime*.55)[:, None]+np.array([.030, .042, .012])*(.5*low+slime)[:, None]
    i, j = (v.ravel() for v in np.meshgrid(np.arange(len(t)-1), np.arange(n), indexing='ij'))
    k = i*(n+1)+j
    m.add(q, normal, uv, tone, 'limestone', np.concatenate([np.stack([k, k+1, k+n+2], 1), np.stack([k, k+n+2, k+n+1], 1)]), .85)
    u = np.column_stack([ring(.86, .236), np.full(n, .435)])
    v = np.concatenate([u, [[0., 0., .435]]])
    m.add(v, np.broadcast_to(UP, v.shape), v[:, :2], [.02, .025, .022], 'plain', np.stack([np.arange(n), (np.arange(n)+1) % n, np.full(n, n)], 1), .06)
    return m


def boat(rng):
    """A flat boat of oak boards for one man and his nets, drawn up on the bank."""
    m = Mesh()
    long, n = 4.7, 15
    t = np.linspace(-1., 1., n)
    half = .52*(1.-.72*abs(t)**2.6)
    keel = .02+.30*np.maximum(abs(t)-.55, 0.)**1.5*1.6
    sheer = .40+.10*t*t
    x = .5*long*t
    tone = np.array([.155, .125, .092])
    rows = []
    for s in (-1., 1.):
        for low, up, a, b in ((0., .5, .84, .93), (.46, 1., .915, 1.)):
            z0, z1 = keel+(sheer-keel)*low, keel+(sheer-keel)*up
            rows.append((np.stack([x, s*half*a, z0], 1), np.stack([x, s*(half*b+.012*(low > 0.)), z1], 1), s))
    for a, b, s in rows:
        c = tone*rng.uniform(.88, 1.12)
        for off, flip in ((0., False), (-.022, True)):
            q0, q1 = a+[0., s*off, 0.], b+[0., s*off, 0.]
            v = np.concatenate([q0, q1])
            i = np.arange(n-1)
            f = np.concatenate([np.stack([i, i+1, i+n+1], 1), np.stack([i, i+n+1, i+n], 1)])
            normal = np.array([0., s*(-1. if flip else 1.), .15])
            if np.dot(np.cross(v[1]-v[0], v[n+1]-v[0]), normal) < 0.:
                f = f[:, ::-1]
            m.add(v, np.broadcast_to(unit(normal), v.shape), np.stack([np.repeat([0., .24], n), np.tile(x, 2)], 1), c*(.7 if flip else 1.), 'timber', f, .85)
    # its flat bottom of three boards, seen from both sides
    for k in range(3):
        y0, y1 = -1.+2.*k/3., -1.+2.*(k+1)/3.
        c = tone*rng.uniform(.80, 1.05)
        for lift, flip in ((.0, True), (.028, False)):
            v = np.concatenate([np.stack([x, .84*half*y0, keel+lift], 1), np.stack([x, .84*half*(y1-.01), keel+lift], 1)])
            i = np.arange(n-1)
            f = np.concatenate([np.stack([i, i+1, i+n+1], 1), np.stack([i, i+n+1, i+n], 1)])
            m.add(v, np.broadcast_to(UP*(-1. if flip else 1.), v.shape), np.stack([np.repeat([0., .28], n), np.tile(x, 2)], 1), c, 'timber', f[:, ::-1] if flip else f, .85)
    for k in (3, 7, 11):
        kit.beams(m, [[x[k], -.84*half[k], keel[k]+.05]], [[x[k], .84*half[k], keel[k]+.05]], .07, .05, tone*.9, rng)
        for s in (-1., 1.):
            kit.beams(m, [[x[k], s*.80*half[k], keel[k]+.04]], [[x[k], s*.95*half[k], sheer[k]-.02]], .06, .045, tone*.9, rng, up=[1., 0., 0.], cuts=1)
    kit.beams(m, [[x[4], -.92*half[4], .30]], [[x[4], .92*half[4], .30]], .24, .032, tone*1.2, rng)
    kit.beams(m, [[x[10], -.92*half[10], .30]], [[x[10], .92*half[10], .30]], .22, .032, tone*1.15, rng)
    for k in (0, n-1):
        kit.boxes(m, [[x[k], 0., .5*(keel[k]+sheer[k])]], [.025, half[k]+.01, .5*(sheer[k]-keel[k])], tone, rng, None, .006, 'timber', .85)
    # the pole with which he pushes it, and a paddle
    kit.rods(m, [[-1.9, .20, .36]], [[2.3, -.12, .40]], .021, [.25, .20, .13], 'bark', 8, .7, rng=rng)
    kit.beams(m, [[-.2, -.30, .345]], [[.9, -.22, .345]], .04, .035, [.24, .19, .13], rng)
    kit.boxes(m, [[1.15, -.20, .345]], [.26, .08, .012], [.24, .19, .13], rng, None, .006, 'timber', .8)
    return m


def nets(rng):
    """A net hung over three poles to dry, with its corks and stones."""
    m = Mesh()
    grey = np.array([.225, .19, .15])
    x = np.array([-1.7, 0., 1.7])
    kit.rods(m, np.stack([x, 0*x, 0*x-.4], 1), np.stack([x+rng.normal(0., .04, 3), 0*x, 0*x+1.62], 1), .030, kit.paint(grey, rng, 3, .1, .02), 'bark', 7, .8, rng=rng)
    kit.rods(m, [[-1.95, 0., 1.60]], [[1.95, 0., 1.58]], .024, grey, 'bark', 7, .8, rng=rng)
    nx, nz = 38, 16
    s, t = np.meshgrid(np.linspace(-1.75, 1.75, nx), np.linspace(0., 1., nz), indexing='ij')
    z = 1.62-t*(1.22+.10*np.sin(2.1*s+.4))
    y = .055+.05*np.sin(5.*s+1.)*t+.10*t*t+.02*rng.normal(0., 1., s.shape)*t
    p = np.stack([s+.03*np.sin(7.*t+3.*s), y, z], -1)
    cord = [.27, .215, .13]
    # knots join each thread to the next one in slanting lines
    a, b = p[:-1, :-1].reshape(-1, 3), p[1:, 1:].reshape(-1, 3)
    c, d = p[1:, :-1].reshape(-1, 3), p[:-1, 1:].reshape(-1, 3)
    kit.rods(m, np.concatenate([a, c]), np.concatenate([b, d]), .0024, cord, 'plain', 3, .9)
    kit.rods(m, p[:-1, -1], p[1:, -1], .006, cord, 'cord', 4, .9)
    street.lumps(m, p[::3, -1], np.full(len(p[::3]), .030), [.30, .28, .24], rng, .8, 'plain', .8)
    return m


def stake(rng, high=1.5):
    """A post in the ford with notches that say how deep it is."""
    m = Mesh()
    kit.beams(m, [[0., 0., -.7]], [[.03, .02, high]], .13, .12, np.array([.21, .185, .145]), rng, up=[1., 0., 0.], cuts=6, hewn=.008)
    z = np.arange(.25, high-.1, .25)
    kit.boxes(m, np.stack([.02*z/high, -.062+0*z, z], 1), [.05, .006, .012], [.05, .045, .04], rng, None, .002, 'timber', .9)
    return m


def fenced(city, f, at, half, rng, gate=1):
    """Hurdles round a garden, with a gap to go in."""
    for (dx, dy), (ex, ey), long, off in (((1., 0.), (0., 1.), half[0], half[1]), ((0., 1.), (1., 0.), half[1], half[0])):
        n = max(1, int(round(2.*long/1.85)))
        for side in (-1., 1.):
            for k in range(n):
                if side < 0. and dx and k == gate:
                    continue
                s = (2*k+1-n)*long/n
                p = f.there(np.array(at)+np.array([dx, dy])*s+np.array([ex, ey])*side*off)
                i = int(rng.integers(2))
                city.put(f'Hurdle {i}', lambda i=i: street.hurdle(city.own('hurdle', i)), p, f.turned([dx, dy]), 2.*long/n/1.85)
                city.taken.append(yards_rect(p, f.turned([dx, dy]), (long/n, .09)))


def yards_rect(at, along, half):
    a = unit(np.asarray(along, float))
    b = np.array([-a[1], a[0]])
    return [np.asarray(at)+u*half[0]*a+v*half[1]*b for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


class Site:
    """What rooms.Room and village_rooms.House want of the place they are in."""

    def __init__(self, city, f, origin=(0., 0.)):
        self.city, self.f, self.origin, self.seats = city, f, np.array(origin, float), []

    def house(self, title, seed):
        o = self.f.there(self.origin)
        return village_rooms.House(self, title, (seed, ), (*o, self.f.z), self.f.along)

    def part(self, name, mesh):
        self.city.part(name, mesh)

    def block(self, corners):
        self.city.taken.append([np.asarray(c, float)[:2] for c in corners])

    def hang(self, at, along):
        self.city.hang(at, along)

    def done(self):
        for s in self.seats:
            assert s['name' if 'name' in s else 'id'] not in {q.get('name', q.get('id')) for q in self.city.seats}
            self.city.seats.append(s)


def walls(city, f, boxes, origin=(0., 0.)):
    """Straight pieces of wall, by their corners in the house."""
    for (x0, y0), (x1, y1) in boxes:
        city.taken.append([f.there(np.array(origin)+p) for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])


def level(city, f, lower, upper, z=0., origin=(0., 0.), holes=()):
    """A floor for his feet, and for the heights by which others go. holes are
    left out of what lies under the boards."""
    o = np.array(origin, float)
    corners = [f.there(o+p) for p in ((lower[0], lower[1]), (upper[0], lower[1]), (upper[0], upper[1]), (lower[0], upper[1]))]
    city.floors.append((corners, f.z+z))
    pieces = [(*lower, *upper)]
    for (a, b), (c, d) in holes:
        pieces = [q for x0, y0, x1, y1 in pieces for q in ((x0, y0, a, y1), (b, y0, x1, y1), (a, y0, b, c), (a, d, b, y1)) if q[2]-q[0] > .01 and q[3]-q[1] > .01]
    for x0, y0, x1, y1 in pieces:
        n, k = max(1, int((x1-x0)/.5)), max(1, int((y1-y0)/.5))
        x, y = np.meshgrid(np.linspace(x0, x1, n+1), np.linspace(y0, y1, k+1), indexing='ij')
        p = f.there(o+np.stack([x.ravel(), y.ravel()], 1))
        i, j = (v.ravel() for v in np.meshgrid(np.arange(n), np.arange(k), indexing='ij'))
        a = i*(k+1)+j
        city.under.add(np.column_stack([p, np.full(len(p), f.z+z-.012)]), np.tile(UP, (len(p), 1)), p, [.10, .08, .06], 'ground',
                       np.concatenate([np.stack([a, a+k+1, a+k+2], 1), np.stack([a, a+k+2, a+1], 1)]), .95, 0.)


def opened(f, room, origin=(0., 0.)):
    """A room as the game wants it, from one in the axes of its house."""
    o = np.array(origin, float)
    there = lambda p: [*f.there(o+np.array(p[:2])).tolist(), float(p[2]+f.z)]
    return dict(center=there(room['center']), half=room['half'], angle=float(np.arctan2(f.along[1], f.along[0])), stops=room['stops'],
                openings=[[*there(q[:3]), *f.turned(np.array(q[3:5])).tolist(), q[5]] for q in room['openings']])


def door(city, name, f, x, y=None, side=-1., origin=(0., 0.)):
    """Note where one stands before a door, and which way it looks."""
    y = side*.5*f.deep if y is None else y
    at = f.there(np.array(origin)+[x, y+side*.75])
    city.doors.append((name, at, f.turned([0., side])))


def build(city):
    """All of it into the way."""
    land = city.land
    f = land.place
    city.under = Mesh()
    city.work = []
    for step in (cottages, ale, tall, oven, the_mill, the_chapel, green, landing, gardens, crofts, steps, waterside):
        step(city, f)
    city.part('Ground | floors', city.under)


def cornered(city, g):
    """Larger stones, one on the other, at the corners of a house, where the small
    ones of its footing would not hold."""
    rng, out = city.own('corner stones', *np.round(g.at, 1)), .075
    front = float(np.arctan2(g.along[1], g.along[0]))
    for x, y in ((-1., -1.), (1., -1.), (1., 1.), (-1., 1.)):
        for k, z in enumerate((-.085, .062, .205, .335)):
            # by turns along the one wall and along the other
            long = (k % 2 == 0) == (x*y > 0.)
            half = boulders.QUOIN[[0, 1] if long else [1, 0]]
            q = g.there(np.array([x, y])*(np.array([.5*g.long, .5*g.deep])+out+rng.uniform(-.012, .012, 2)-half))
            n = int(rng.integers(8))
            turn = front+(0. if long else .5*np.pi)+rng.normal(0., .03)+np.pi*rng.integers(2)
            city.prototype(f'Corner stone {n}', lambda n=n: boulders.quoin(city.own('quoin', n), n)).append(
                [*q, g.z+z+rng.normal(0., .004), turn, 1., 0., 0.])


def cottages(city, f):
    for name in CLOSED:
        g, spec = f[name], homes.CLOSED[name]
        mesh, _ = homes.closed(name)
        city.part(f'{name} house', mesh.placed((*g.at, g.z), g.along))
        city.taken.append(yards_rect(g.at, g.along, (.5*g.long+.12, .5*g.deep+.12)))
        cornered(city, g)
        for side, rows in spec.holes.items():
            for _, a, b, lo, hi in rows:
                if lo == 0. and side in 'SN':
                    door(city, name, g, .5*(a+b), side=-1. if side == 'S' else 1.)
        ridge = spec.spring+spec.pitch*.5*g.deep+.25
        city.smokes.append([*g.there([spec.vent, 0.]), g.z+ridge, .6+.1*(len(name) % 4)])


def ale(city, f):
    g = f['Ale house']
    mesh, boxes = homes.ale_shell()
    city.part('Ale house', mesh.placed((*g.at, g.z), g.along))
    cornered(city, g)
    site = Site(city, g)
    h = site.house('Ale house', 4110)
    homes.ale_house(h)
    h.close('Within')
    h.done()
    site.done()
    # the knees of the crucks begin above his head
    walls(city, g, [(b[:2], b[2:]) for b in boxes if abs(b[2]-b[0]-.952) > .01 or b[3]-b[1] > .4])
    x, y = .5*homes.LONG-homes.WALL, .5*homes.DEEP-homes.WALL
    level(city, g, (-x, -y), (x, y))
    level(city, g, (homes.ALE_DOOR[0]+.04, -.5*homes.DEEP-.35), (homes.ALE_DOOR[1]-.04, -y))
    at, turn = g.there(homes.FIRE), float(np.arctan2(g.along[1], g.along[0]))
    for name in inn.HEARTH:
        city.lend(name, inn.FIRE, [*at, g.z], turn)
    city.fires.append([*at, g.z+.095, .28])
    city.interiors.append(opened(g, homes.ale_rooms()))
    spec = homes.ALE
    city.smokes.append([*g.there([spec.vent, 0.]), g.z+spec.spring+spec.pitch*.5*g.deep+.25, 1.])
    door(city, 'Ale house', g, .5*sum(homes.ALE_DOOR))
    city.work += [('Ale house | tubs', g.there([-4.35, 1.75]), g.turned([-.4, 1.])), ('Ale house | casks', g.there([-4.35, -1.55]), g.turned([0., -1.]))]


def tall(city, f):
    """The only house of two storeys, with a roof of tiles, by the green."""
    g = f['Franklin']
    it, rng = two_storeys()
    h = house.House(g.long, rng, 2, int(rng.choice(roof.COURSES)), it.coat, jetty=.42, ground=it.heights[0], upper=it.heights[1:], brace=it.brace, every=it.every,
                    fine=True, louvre=True, sides=(True, True), parts=it.rows, posts=it.posts, look=city.look(g.at))
    mesh = Mesh()
    o = g.there([-.5*g.long, -.5*g.deep])
    city.stand(h, (*o, g.z-.10), g.along, mesh)
    city.part('Franklin house', mesh)
    city.taken.append([g.there([a, -.5*g.deep+b]) for a, b in ((-.5*g.long-.1, -.12), (.5*g.long+.1, -.12), (.5*g.long+.1, h.deep+.12), (-.5*g.long-.1, h.deep+.12))])
    for s in h.doors:
        door(city, 'Franklin', g, s-.5*g.long)


def oven(city, f):
    g = f['Oven']
    city.part('Common oven', homes.oven(city.own('oven')).placed((*g.at, g.z), g.along))
    walls(city, g, [((-1.22, -1.08), (1.22, 1.16)), ((1.15, -.85), (1.75, 1.15))]+[((x-.1, y-.1), (x+.1, y+.1)) for x in (-1.55, 1.55) for y in (-1.65, 1.5)])
    city.work.append(('Common oven', g.there([0., -1.75]), g.turned([0., 1.])))
    city.smokes.append([*g.there([.6, -1.0]), g.z+2.9, .5])


def the_mill(city, f):
    g, land, rng = f['Mill'], city.land, city.own('mill')
    low, high = (float(land.water(land.bridge-q))-g.z for q in (130., 170.))
    at = lambda mesh: mesh.placed((*g.at, g.z), g.along)
    # green and dark above the water as other walls are above the ground
    wet = lambda x, y: np.maximum(land.height(x, y), g.z+low-.15)
    city.part('Mill', weather.age(at(mill.shell(rng, low)), wet, years=1.3))
    city.part('Mill | Race', weather.age(at(mill.race(city.own('race'), low, high)), wet, years=1.6))
    y = np.append(-g.front, 0.)
    pivot = np.append(g.there([mill.SHAFT, 0.]), g.z+mill.LOW)
    slow = 44.                   # degrees in a second, seven turns in a minute
    city.part('Mill | Wheel', mill.wheel(city.own('wheel')).placed(pivot, g.along))
    city.motions['Mill | Wheel'] = dict(channel='wheel', pivot=pivot.tolist(), axis=y.tolist(), degrees=slow, translation=[0., 0., 0.])
    pivot = np.append(g.there(mill.STONES), g.z)
    city.part('Mill | Runner', mill.runner(city.own('runner')).placed(pivot, g.along))
    city.motions['Mill | Runner'] = dict(channel='wheel', pivot=pivot.tolist(), axis=[0., 0., 1.], degrees=-6.*slow, translation=[0., 0., 0.])
    site = Site(city, g)
    h = site.house('Mill', 1352)
    r = village_rooms.Room(h, 'mill', 0., 'Mill')
    mill.works(r)
    r.done()
    h.close('Within')
    h.done()
    site.done()
    x, d = .5*g.long, .5*g.deep
    walls(city, g, [((a, mill.BANK[0]), (b, mill.BANK[1])) for a, b, _ in mill.BANKED])
    walls(city, g, [((-x-.10, -d-.10), (mill.DOOR[0], -d+.30)), ((mill.DOOR[1], -d-.10), (x+.10, -d+.30)), ((x-.30, -d), (x+.10, d)), ((-x-.10, -d), (-x+.30, d)),
                    ((-x-.1, d-.35), (x+.1, mill.RACE[1]+.8)), ((x, d-.2), (6.0, mill.RACE[1]+.8)), ((mill.DOOR[0]-.06, -d), (mill.DOOR[0]+.05, -d+1.22))])
    level(city, g, (-x+.28, -d+.25), (x-.28, d-.32), holes=[mill.HATCH])
    level(city, g, (mill.DOOR[0], -d-.30), (mill.DOOR[1], -d+.25))
    hole = lambda s, z0, z1, along, a, b: ([.5*(a+b), s, .5*(z0+z1), .5*(b-a), 0., .5*(z1-z0)] if along == 'x' else [s, .5*(a+b), .5*(z0+z1), 0., .5*(b-a), .5*(z1-z0)])
    room = dict(center=[0., 0., 1.55], half=[x-.32, d-.32, 1.85], stops=3.7,
                openings=[hole(-d, 0., 1.96, 'x', *mill.DOOR), hole(-d, 1.02, 1.80, 'x', *mill.LIGHT), hole(d, 1.15, 1.75, 'x', 2.3, 3.0), hole(-x, 1.10, 1.85, 'y', *mill.END_LIGHT),
                          hole(-x, *mill.PIT_LIGHT[2:], 'y', *mill.PIT_LIGHT[:2])])
    city.interiors.append(opened(g, room))
    door(city, 'Mill', g, .5*sum(mill.DOOR))
    city.work.append(('Mill | hopper', g.there(mill.STONES+[.2, -1.25]), g.turned([0., 1.])))
    # outside: a cart that brings corn, sacks, an old stone by the door
    q = g.there([1.9, -d-3.0])
    city.put('Cart', lambda: street.cart(city.own('cart')), q, g.turned([1., -.12]), half=(1.9, .85))
    m = Mesh()
    for k, (a, b) in enumerate(((-.95, -3.52), (-.42, -3.60), (-.70, -4.02))):
        street.sack(m, np.array([a, b, -.02]), rng, .27+.02*k)
    kit.turned(m, [-3.55, -3.62, -.02], [(.08, .15), (.52, .15), (.53, .12), (.52, 0.)], [.33, .31, .26], 'limestone', 30, .9)
    city.part('Mill | At the door', at(m))
    walls(city, g, [((-1.25, -4.30), (-.12, -3.2)), ((-4.08, -4.16), (-3.02, -3.1))])

    # stones against the river, below the mill and where the wall of the bank ends
    k = 60
    u = np.concatenate([rng.uniform(-8.0, -4.4, 42), rng.uniform(8.2, 10.4, 18)])
    v = np.where(u < 0., rng.uniform(.9, 3.6, k), rng.uniform(2.0, 3.4, k))
    q = g.there(np.stack([u, v], 1))
    size = np.exp(rng.normal(np.log(.19), .40, k)).clip(.07, .42)
    boulders.lay(city, np.column_stack([q, land.height(*q.T)+.16*size]), size, np.clip(np.stack(land.slope(*q.T), 1), -.6, .6))

    # the weir, in the metres of the land
    crest = lambda t: water.beside(land.river, land.bridge-way.WEIR-yards.SLANT*(yards.MILL_SIDE-(11.15-23.9*np.asarray(t))), 11.15-23.9*np.asarray(t))
    def face(t, off):
        far = 11.15-23.9*np.asarray(t, float)
        return water.beside(land.river, land.bridge-way.WEIR-yards.SLANT*(yards.MILL_SIDE-far)+off, far)
    boulders.lay(city, *mill.thrown(city.own('weir stones'), crest, face, land.height))
    city.part('Weir', mill.weir(city.own('weir'), crest, face, land.height, float(land.water(land.bridge-170.)), float(land.water(land.bridge-130.))))


def the_chapel(city, f):
    g = f['Chapel']
    o = corner(g)
    look = city.look(g.at, boards=0.)
    c = chapel.shell(city.own('chapel'), look)
    origin = (*g.there(o), g.z)
    mesh = c.mesh.placed(origin, g.along)
    city.roofed(c.tiles, origin, g.along, c.look)
    city.part('Chapel', mesh, years=1.35)
    site = Site(city, g, o)
    h = site.house('Chapel', 1348)
    chapel.fitted(h)
    site.done()
    L, W, T, w = chapel.LONG, chapel.WIDE, chapel.THICK, chapel.CELL_WALL
    a, b, out = *chapel.CELL, W+chapel.OUT
    d = chapel.SOUTH[0]
    e = b-chapel.CELL_DOOR
    walls(city, g, [((0., 0.), (d.at-d.half, T)), ((d.at+d.half, 0.), (L, T)), ((L-T, 0.), (L, W)), ((0., 0.), (T, W)), ((0., W-T), (L, W)),
                    ((d.at+d.half-.02, T), (d.at+d.half+.12, T+.94)),
                    ((a, W), (a+w, out)), ((b-w, W), (b, out)), ((a, out-w), (e-.40, out)), ((e+.40, out-w), (b, out)), ((e+.40, out-w-.82), (e+.56, out-w))], o)
    level(city, g, (T, T), (L-T, W-T), 0., o)
    level(city, g, (d.at-.5, -.25), (d.at+.5, T), 0., o)
    level(city, g, (a+w, W), (b-w, out-w), 0., o)
    level(city, g, (e-.42, out-w), (e+.42, out+.25), 0., o)
    slit = lambda it, y: [it.at, y, .5*(it.sill+it.top), it.half, 0., .5*(it.top-it.sill)]
    nave = dict(center=[.5*L, .5*W, 1.9], half=[.5*L-T, .5*W-T, 1.95], stops=4.3,
                openings=[slit(it, .0) for it in chapel.SOUTH]+[[L, it.at, .5*(it.sill+it.top), 0., it.half, .5*(it.top-it.sill)] for it in chapel.EAST] +
                [[0., it.at, .5*(it.sill+it.top), 0., it.half, .5*(it.top-it.sill)] for it in chapel.WEST])
    cell = dict(center=[.5*(a+b), .5*(W+out-w), 1.25], half=[.5*(b-a)-w, .5*(out-w-W), 1.3], stops=4.5,
                openings=[[e, out, .81, .38, 0., .80], [b-3.50, out, 1.20, .14, 0., .18]])
    city.interiors += [opened(g, nave, o), opened(g, cell, o)]
    door(city, 'Chapel', g, d.at, 0., -1., o)
    door(city, 'Hermit', g, e, out, 1., o)
    city.work.append(('Chapel | altar', g.there(o+[L-T-1.35, .5*W]), g.turned([1., 0.])))


def green(city, f):
    """The place where the Tuesday market was held, on another day."""
    rng = city.own('green')
    for k, (at, way_) in enumerate((((-250.6, 107.), (.25, 1.)), ((-252.4, 112.6), (-.1, 1.)), ((-250.2, 117.6), (.12, 1.)))):
        city.put(f'Bare stall {k}', lambda k=k: bare_stall(city.own('stall', k)), at, way_, tilt=False, half=(1.3, .66))
    at = np.array([-254.8, 103.6])
    city.put('Well', lambda: market.well(city.own('well')), at, (.6, .8), tilt=False)
    city.taken.append([tuple(at+.92*np.array([np.cos(a), np.sin(a)])) for a in np.arange(12)*np.pi/6])
    city.work.append(('Well', at+[.2, -1.5], np.array([-.1, 1.])))
    city.put('Hewn trough', lambda: trough(city.own('Trough 0')), (-253.0, 100.6), (.9, .45), half=(.95, .34))
    city.put('Midden', lambda: midden(city.own('midden')), (-246.6, 109.5), (.3, .95), half=(1.05, .9))
    for k, (kind, at, make, half) in enumerate((('Cask', (-247.6, 105.9), street.cask, (.33, .33)), ('Basket', (-249.4, 105.2), street.basket, (.25, .25)),
                                                ('Logs', (-236.4, 119.6), street.logs, (.47, .5)))):
        name = f'{kind} {k % 2}'
        city.put(name, lambda make=make, name=name: make(city.own(name)), at, unit(rng.normal(0., 1., 2)), rng.uniform(.92, 1.08), half=half)
    # straw, dung and crumbs of earth, most of it where beasts stand
    for name, count, make, many, spots in (('Litter', 6, street.litter, 46, ((-252., 110., 5., 11.), (-255., 97., 4., 5.))), ('Dung', 4, street.dung, 16, ((-253., 106., 5., 14.), (-242., 254., 5., 5.))),
                                           ('Grit', 6, street.grit, 60, ((-252., 110., 6., 13.), (-240.5, 255., 7., 5.), (-266., 70., 4., 3.)))):
        s = np.array(spots)[rng.integers(len(spots), size=many)]
        p = s[:, :2]+rng.normal(0., .5, (many, 2))*s[:, 2:]
        look = city.land.form(*p.T)
        dx, dy = city.land.slope(*p.T, .2)
        for q, z, sx, sy, b in zip(p, look['z'], dx, dy, look['bare']):
            if b < .25 or np.hypot(sx, sy) > .8:
                continue
            i = int(rng.integers(count))
            city.prototype(f'{name} {i:02}', lambda: make(city.own(name, i))).append([*q, z, rng.uniform(0., 6.28), rng.uniform(.8, 1.2), sx, sy])


def landing(city, f):
    """North of the bridge the fishermen draw up a boat, and by the ford two
    stakes show how deep it is."""
    land, rng = city.land, city.own('landing')
    p, d = land.river.at(land.bridge-13.5)
    n = np.array([-d[1], d[0]])
    at, along = drawn_up(land.river, land.bridge)
    z = [float(land.height(*(at+along*s))) for s in (-1.4, 1.4)]
    tilt = (z[1]-z[0])/2.8
    city.prototype('Boat', lambda: boat(city.own('boat'))).append([*at, .5*sum(z)+.05, float(np.arctan2(along[1], along[0])), 1., tilt*along[0], tilt*along[1]])
    city.taken.append(yards_rect(at, along, (2.3, .55)))
    at = p+n*20.4-d*1.5
    city.put('Nets', lambda: nets(city.own('nets')), at, -d, half=(1.9, .25))
    city.work.append(('Landing | nets', at-n*1.0, n))
    p, d = land.river.at(land.bridge-135.)
    n = np.array([-d[1], d[0]])
    for k, (off, run) in enumerate(((9.2, 5.2), (-8.6, 4.6))):
        q = p+n*off+d*run
        city.put(f'Depth stake {k}', lambda k=k: stake(city.own('stake', k)), q, d, tilt=False, half=(.09, .09))
    # large stones mark its lower edge
    k = 46
    off = np.linspace(-12.5, 11.5, k)+rng.normal(0., .16, k)
    q = p+n*off[:, None]+d*(6.6+.5*np.sin(off/3.)+rng.normal(0., .28, k))[:, None]
    size = np.exp(rng.normal(np.log(.26), .28, k)).clip(.14, .5)
    boulders.lay(city, np.column_stack([q, land.height(*q.T)+.18*size]), size)


# What grows by the water: patches of the village, how many shapes of each, and
# how large they stand here.
WATERSIDE = ('Banks | Sedge', 3, .85, 1.35), ('Banks | Rush sprays', 3, .8, 1.25), ('Dale | Sedge', 3, .9, 1.4), ('Dale | Rush sprays', 2, .8, 1.2)
BANKSIDE = ('Dale | Rough chalk', 4, .75, 1.15), ('Wayside | Bent', 3, .75, 1.1), ('Dale | Sedge', 3, .8, 1.2), ('Banks | Spent grass', 3, .5, .8)


def waterside(city, f):
    """Sedge and rushes at the edge of the river and long grass on its banks, from
    the bridge to above the weir. They stand thick and leave gaps where people
    and cattle go down."""
    land, rng = city.land, city.own('waterside')
    run = np.arange(land.bridge-196., land.bridge+44., .16)
    out = np.arange(6., 24., .12)
    gone = [(land.bridge, 6.), (land.bridge-13.5, 4.), (land.bridge-way.WEIR+9., 5.)]
    for side in (-1., 1.):
        q = water.beside(land.river, np.repeat(run, len(out)), side*np.tile(out, len(run)))
        z = land.height(*q.T).reshape(len(run), -1)
        level = land.stands_at(side*np.tile(out, len(run)), np.repeat(run, len(out))).reshape(z.shape)
        dry = z > level+.01
        edge = out[dry.argmax(1)]
        much = smooth((noise(np.column_stack([run, 0.*run+90.*side, 0.*run]), 7., 811)-.30)/.25)
        for at, half in gone:
            much *= abs(run-at) > half
        if side > 0.:
            # by the mill the bank is stone
            much *= abs(run-land.bridge+MILL_UP) > 10.5

        def plant(kinds, share, thick, low, high):
            on = dry.any(1) & (rng.random(len(run)) < thick*much)
            far = edge[on]+rng.uniform(low, high, on.sum())
            p = water.beside(land.river, run[on]+rng.normal(0., .1, on.sum()), side*far)
            h, slope = land.height(*p.T), np.stack(land.slope(*p.T, .3), 1)
            # On the steepest places it stands less slanting than the ground.
            slope *= np.minimum(1., 1.05/np.maximum(np.hypot(*slope.T), 1e-6))[:, None]
            keep = (h > land.stands_at(side*far, run[on])-.16) & (land.free(*p.T) > .15)
            for (x, y), c, (a, b) in zip(p[keep], h[keep], slope[keep]):
                name, count, small, large = kinds[int(rng.choice(len(kinds), p=share))]
                city.borrow(f'{name} {rng.integers(count)+1:02}').append([x, y, c-.02, rng.uniform(0., 2.*np.pi), rng.uniform(small, large), a, b])

        for _ in range(4):
            plant(WATERSIDE, [.36, .22, .28, .14], .46, -.35, .65)
        # The rest of the bank is as green as it is along the Derwent today.
        for low in np.arange(.3, 2.9, .22):
            plant(BANKSIDE, [.46, .22, .22, .10], .40, low, low+.3)


def gardens(city, f):
    """Kale, leeks and onions behind the houses, no two rows the same."""
    rng = city.own('gardens')
    for k, name in enumerate(GARDENS):
        g, (at, half) = f[name], GARDENS[name]
        fenced(city, g, at, (half[0]+.55, half[1]+.6), rng, k % 2)
        # what the spade has turned up lies about on it
        n = int(34*half[0]*half[1])
        p = g.there(np.array(at)+rng.uniform(-1., 1., (n, 2))*(np.array(half)-.12))
        size = np.exp(rng.normal(-.45, .42, n))
        for q, h, s in zip(p, city.land.height(*p.T), np.minimum(size, 1.6)):
            v = int(rng.integers(5))
            city.prototype(f'Clod {v}', lambda v=v: boulders.clod(city.own('clod', v), v)).append(
                [*q, h+.012*s, rng.uniform(0., 6.28), s, *rng.normal(0., .25, 2)])
        rows = 4
        for i in range(rows):
            kind = str(rng.choice(['Kale', 'Kale', 'Leeks', 'bare'] if i else ['Leeks', 'Kale']))
            if kind == 'bare':
                continue
            step = .42 if kind == 'Kale' else .17
            s = np.arange(-half[0]+.3, half[0]-.25, step)
            s = s[rng.random(len(s)) < (.86 if kind == 'Kale' else .9)]
            t = half[1]*(2.*(i+.5)/rows-1.)
            p = g.there(np.array(at)+np.stack([s+rng.normal(0., .04, len(s)), t+rng.normal(0., .05, len(s))], 1))
            z = city.land.height(*p.T)
            for q, h in zip(p, z):
                v = int(rng.integers(3))
                city.prototype(f'{kind} {v}', lambda: plant(kind, city.own(kind, v))).append([*q, h-.012, rng.uniform(0., 6.28), rng.uniform(.75, 1.25), 0., 0.])


# the hedges between the holdings, from the street backwards
BOUNDS = (((-247.6, 68.6), (-229.5, 71.6)), ((-250.6, 89.8), (-232.2, 93.4)), ((-262.6, 97.6), (-284.5, 95.2)), ((-261.2, 75.8), (-282.5, 74.4)),
          ((-249.2, 41.6), (-251.5, 27.5)), ((-250.4, 133.8), (-236.0, 134.6)))


def steps(city, f):
    """What people have put before their doors."""
    for name in doorsteps.BY:
        g = f[name]
        # The yard lies lower than the floor of the house.
        ground = lambda x, y, g=g: city.land.height(*g.there(np.stack([x, y], 1)).T)-g.z
        mesh, shut = doorsteps.before(name, g.deep, city.own('doorstep', name), ground)
        city.part(f'{name} | At the door', mesh.placed((*g.at, g.z), g.along))
        walls(city, g, shut)


def crofts(city, f):
    """Dead hedges between one man's ground and the next."""
    for n, (a, b) in enumerate(BOUNDS):
        a, b = np.array(a), np.array(b)
        long = np.hypot(*(b-a))
        k = int(round(long/1.9))
        d = (b-a)/long
        s = (np.arange(k)+.5)*long/k
        bend = .5*np.sin(s*.31+2.*n)
        for i in range(k):
            at = a+d*s[i]+np.array([-d[1], d[0]])*bend[i]
            v = (7*i+3*n+i//4) % 4
            dx, dy = city.land.slope(*at, .8)
            t = float(np.clip(dx*d[0]+dy*d[1], -.8, .8))
            city.prototype(f'Dead hedge {v+1}', lambda v=v: fence.dead_hedge(city.own(f'Dead hedge {v+1}'))).append(
                [*at, float(city.land.height(*at)), float(np.arctan2(d[1], d[0]))+np.pi*((i+n) % 3 == 0), long/k/1.92, t*d[0], t*d[1]])
            city.taken.append(yards_rect(at, d, (.5*long/k, .22)))


def plant(kind, rng):
    m = Mesh()
    if kind == 'Kale':
        market.cabbage(m, np.array([0., 0., .10]), rng, .125)
        kit.rods(m, [[0., 0., -.02]], [[0., 0., .11]], .014, [.16, .17, .08], 'plain', 6, .7)
        return m
    k = 7
    a = np.arange(k)*np.pi+rng.normal(0., .2, k)
    for i in range(k):
        t = np.linspace(0., 1., 6)
        high, lean = rng.uniform(.26, .40), rng.uniform(.05, .17)
        c = np.stack([np.cos(a[i])*lean*t**1.7, np.sin(a[i])*lean*t**1.7, high*(t-.25*t**3)], 1)
        side = np.array([-np.sin(a[i]), np.cos(a[i]), 0.])*(.013*(1.-t**3)+.001)[:, None]
        q = np.concatenate([c-side, c+side])
        j = np.arange(5)
        f = np.concatenate([np.stack([j, j+1, j+7], 1), np.stack([j, j+7, j+6], 1)])
        n = unit(np.array([np.cos(a[i]), np.sin(a[i]), .5]))
        tone = np.array([.085, .125, .075])*rng.uniform(.85, 1.2)
        for s in (1., -1.):
            g = f if (np.dot(np.cross(q[1]-q[0], q[7]-q[0]), n) > 0.) == (s > 0.) else f[:, ::-1]
            m.add(q+n*s*.0006, np.broadcast_to(n*s, q.shape), np.zeros((12, 2)), tone, 'plain', g, .55)
    return m


# what the game asks

def stops(city):
    """Everything that stops him here, on a grid of an eighth of a metre."""
    cells = set()
    for polygon in city.taken:
        q = np.array([np.asarray(p, float)[:2] for p in polygon])
        c = q.mean(0)
        a, b = q[1]-q[0], q[2]-q[1]
        if a[0]*b[1]-a[1]*b[0] < 0.:
            q = q[::-1]
        lo, hi = np.floor(q.min(0)/CELL).astype(int), np.ceil(q.max(0)/CELL).astype(int)
        i, j = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0]+1), np.arange(lo[1], hi[1]+1), indexing='ij'))
        x, y = (i+.5)*CELL, (j+.5)*CELL
        on = np.ones(len(x), bool)
        for a, b in zip(q, np.roll(q, -1, 0)):
            d = unit(b-a)
            on &= d[0]*(y-a[1])-d[1]*(x-a[0]) > -.02
        if not on.any():
            near = np.argmin(np.hypot(x-c[0], y-c[1]))
            on[near] = True
        cells.update(zip(i[on].tolist(), j[on].tolist()))
    i, j = np.array(sorted(cells)).T
    return np.array(wood.merged(i, j, CELL))


def carried(city, x, y, z):
    """The heights by which people go, where they stand on a floor."""
    for corners, high in city.floors:
        c = np.mean(corners, 0)
        wide = np.array([c+(q-c)*(1.+.2/np.linalg.norm(q-c)) for q in np.array(corners)])
        on = np.ones(x.shape, bool)
        for p, q in zip(wide, np.roll(wide, -1, 0)):
            on &= (q[0]-p[0])*(y-p[1])-(q[1]-p[1])*(x-p[0]) >= 0.
        z[on] = high
    return z


def living(city):
    """What shines, smokes and seats people here, for the game."""
    noted(city)
    return dict(smokes=np.round(city.smokes, 3).tolist(), lamps=np.round(city.lamps, 3).tolist(), fires=np.round(city.fires, 3).tolist(),
                interiors=city.interiors, seats=rounded(city.seats), looks=dict(sorted(city.looks.items())))


def rounded(v):
    """The same with four figures behind the point."""
    if isinstance(v, dict):
        return {k: rounded(q) for k, q in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [rounded(q) for q in v]
    return round(float(v), 4) if isinstance(v, (float, np.floating)) else v


def noted(city):
    """Doors, beds, seats and places of work, for whoever gives them people."""
    row = lambda name, at, look: dict(name=name, at=[round(float(v), 2) for v in at[:2]], look=[round(float(v), 3) for v in unit(np.asarray(look, float)[:2])])
    seats = [row(s.get('name', s.get('id')), s['feet'], s['front']) for s in city.seats]
    about = ('What Stamford Bridge has for people, in metres of the way. Made by tools/way/stamford.py from the scene, so change it there. '
             'Doors and places of work are where one stands, and look says which way he looks: from a door outwards, at work to the work. Seats and beds give the '
             'spot before them. Two houses, the mill, the chapel and the cell can be entered. docs/history/stamford.md has the sources.')
    FILE.write_text(json.dumps(dict(about=about, doors=[row(*d) for d in city.doors], work=[row(*w) for w in city.work],
                                    beds=[s for s in seats if 'bed' in s['name']], seats=[s for s in seats if 'bed' not in s['name']]), indent=1)+'\n', encoding='utf8', newline='\n')
