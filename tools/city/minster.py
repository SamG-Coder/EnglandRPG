"""The Minster from within, as it may have been in September 1368: the new nave,
the transepts of the thirteenth century and the lantern between them. Beyond the
screen one sees into archbishop Roger's low choir.

Axes: x runs east from the crossing, y north, z up from the floor. The outside is
church.minster, and the measures here follow its walls. Bays are alike, so each
is made once and set many times. A piece of a wall has x along it, its face at
y = 0 and the room on the side of +y. docs/history/york.md says what is evidence
and what is a guess."""
import numpy as np

import gothic
import glazing
import kit
import stone
from gothic import BASE, X, Y, both, capital, clustered, drums, rolls, run
from kit import OAK, UP
from stone import Opening
from weather import noise

PALE = np.array([.655, .615, .530])            # limestone under many coats of thin limewash
PURBECK = np.array([.085, .080, .072])         # dark marble, polished
GOLD = np.array([.52, .36, .11])
RED, BLUE, GREEN = np.array([.33, .045, .030]), np.array([.045, .085, .22]), np.array([.06, .17, .075])
BOARD = np.array([.215, .170, .125])

FLOOR = .10                                    # over the zero of the church
WEST, EAST = -81., -8.5                        # of the nave, outer faces
BAY = (EAST-WEST)/8.
NAVE, AISLE = 6.2, 15.7                        # inner faces of its walls, from the middle
THICK = 1.9                                    # of its arcade
ARM, SIDE, END = 6.3, 14.2, 33.6               # the same for the transepts, and their ends
STEP, FIRST = 25.3/3., 9.1                     # their bays, and where the first begins
WALL = 1.7
TOWER, OUTER = 6.65, 9.1                       # faces of the arches under the lantern
CHOIR, LAST = 5.2, 43.7
CUT = dict(course=(.30, .46), block=(.55, 1.2), tone=PALE, cell=.95, joint=(.0015, .003), bevel=.003, wear=.12, spread=.055, foul=.0, mortar=PALE*.80)


def pointed(at, sill, half, spring, high, **more):
    """An opening whose arch is so high over its springing."""
    return Opening(at, sill, half, spring, .5*(half*half+high*high)/half/half, **more)


def face(mesh, a, b, low, high, holes=(), rng=None, top=None, **more):
    """A wall from a to b on the ground plan, seen from its left hand side."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = np.append(a-b, 0.)
    long = np.linalg.norm(d)
    along, out, start = d/long, np.cross(d/long, UP), np.append(b, 0.)
    turned = [Opening(long-o.at, o.sill, o.half, o.spring, o.rise, max(o.ring, .1), o.reveal, o.kind) for o in holes]
    f = None if top is None else (lambda s: top(long-s))
    own, more = kit.Mesh(True), {**CUT, **more}
    stone.wall(own, start, along, out, long, high, rng, turned, start=low, top=f, **more)
    for o in turned:
        if o.kind == 'dark':                     # with stones of its own, and nothing behind it
            stone.frame(own, start, along, out, o, rng, PALE*1.02, foot=max(more['course'])+.02)
            q = [start+along*(o.at+s*(o.half+.02))+UP*z-out*o.reveal for s, z in ((-1., o.sill), (1., o.sill), (1., o.top), (-1., o.top))]
            kit.flat(own, q, [.02, .019, .017], 'plain', .95)
        elif o.sill > low+.1:
            # what the course under the sill leaves open
            q = [start+along*(o.at+s*(o.half+.06))+UP*z-out*.011 for s, z in ((-1., o.sill-.5), (1., o.sill-.5), (1., o.sill), (-1., o.sill))]
            kit.flat(own, q, PALE*.93, 'limestone')
    mesh.join(own)


def string(mesh, a, b, z, rng, reach=.12, tall=.22, tone=PALE):
    """A moulded band along a wall. The room lies to the left from a to b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = np.append(b-a, 0.)/np.linalg.norm(b-a)
    n = max(1, int(np.linalg.norm(b-a)/1.1))
    path = np.append(a, z)+np.linspace(0., 1., n+1)[:, None]*np.append(b-a, 0.)
    points = [(-.01, -.55*tall), (.35*reach, -.45*tall), (.55*reach, -.18*tall), (reach, -.10*tall), (reach, .12*tall), (.55*reach, .32*tall), (-.01, .45*tall)]
    run(mesh, points, path, np.cross(UP, d), UP, tone, rng)


def shaft(mesh, at, low, high, r, rng, tone=PALE, rough=.85, around=12, top=True):
    """A round shaft on its own foot with a small capital."""
    p = np.array([*at, 0.])
    kit.turned(mesh, p+UP*low, [(2.1*r, 0.), (2.1*r, .5*r), (1.5*r, .9*r), (1.7*r, 1.5*r), (1.1*r, 2.*r), (r, 2.2*r)], tone, 'limestone', around, rough)
    n = max(1, int((high-low)/2.2))
    z = np.linspace(low+2.2*r, high-(4.5*r if top else 0.), n+1)
    q = p+z[:, None]*UP
    kit.rods(mesh, q[:-1], q[1:], r, kit.paint(tone, rng, n, .06, .01), 'limestone' if rough > .6 else 'plain', around, rough)
    if top:
        kit.turned(mesh, p+UP*(high-4.5*r), [(r, 0.), (1.35*r, .1*r), (1.35*r, .5*r), (1.05*r, .8*r), (1.3*r, 2.2*r), (2.*r, 3.4*r), (2.3*r, 3.7*r),
                                             (2.3*r, 4.4*r), (0., 4.5*r)], PALE*.96, 'limestone', around, .88)


# Bays

def nave_wall(rng):
    """An arch of the arcade, the dark gallery over it and the window above that."""
    m, h = kit.Mesh(), .5*BAY
    great = pointed(h, -.5, 3.45, 9., 5.35, ring=1.24)
    high = [pointed(h+(i-2)*1.12, 16.45, .43, 17.85, .75, ring=.09, reveal=.9, kind='dark', proud=.03) for i in range(5)]
    light = pointed(h, 19.1, 3.1, 24., 5.35, ring=.0, reveal=0.)
    face(m, (-h, 0.), (h, 0.), 8.3, 30.4, [*high, light, great], rng)
    face(m, (h, -THICK), (-h, -THICK), 8.3, 15.3, [pointed(h, -.5, 3.45, 9., 5.35, ring=.80)], rng)
    points = both(gothic.hood(rolls(.72, .74, 5)), THICK)
    gothic.arch(m, (0., 0., 9.), X, Y, 3.45, 5.35, points, PALE, rng, foot=-.7, count=12)
    string(m, (-h, 0.), (h, 0.), 15.95, rng, .16, .26)
    string(m, (-h, 0.), (h, 0.), 18.98, rng, .13, .22)
    # the bars of the window go on down over the gallery
    x = (np.arange(6)-2.5)*1.12
    kit.beams(m, np.stack([x, 0*x+.02, 0*x+16.1], 1), np.stack([x, 0*x+.02, 0*x+18.9], 1), .13, .16, PALE, rng, up=Y, cuts=1, edge=.045, wander=0.,
              kind='limestone', caps=False)
    gothic.splay(m, (0., -1.11, 0.), X, Y, Opening(0., 19.6, 2.8, 24., 2.), 1.11, .30, PALE, rng, .5)
    gothic.arch(m, (0., 0., 24.), X, Y, 3.1, 5.35, [(.16, -.01), (.16, .05), (.08, .09), (.0, .03), (.0, -.05)], PALE, rng, foot=-4.9, count=9)
    return m


def _wide(o, by):
    """The same opening, wider by so much on all sides."""
    r = o.rise*o.half
    high = np.sqrt((r+by)**2-(r-o.half)**2)
    return pointed(o.at, o.sill, o.half+by, o.spring, high)


def nave_pier(rng):
    """Lozenge shaped, with shafts all round. Three of them go up to the vault."""
    m = kit.Mesh()
    core = np.array([[1.02, 0.], [0., 1.02], [-1.02, 0.], [0., -1.02]])
    ring = [(1.0, 0., .21), (-1.0, 0., .21), (0., 1.0, .21), (0., -1.0, .21)]
    ring += [(sx*x, sy*(1.02-x), r) for sx in (-1, 1) for sy in (-1, 1) for x, r in ((.26, .115), (.51, .14), (.76, .115))]
    line = clustered(core, ring, 144)
    rows = BASE+drums(1.16, 8.33, rng)[1:-1]+capital(9.)+[(9.4, -.05, 0.)]
    gothic.pier(m, line, rows, PALE, rng, (0., -.5*THICK))
    for x, y, r in ((0., .16, .15), (-.27, .07, .105), (.27, .07, .105)):
        shaft(m, (x, y), 9.0, 20.1, r, rng)
    return m


def nave_vault(rng):
    """Of timber, painted like stone, with gilded bosses."""
    m = kit.Mesh()
    v = gothic.Vault(BAY, 2.*NAVE, 19.9, 10.1)
    v.web(m, PALE*1.04, rng, 30)
    rib = lambda *p, **q: v.rib(m, p, PALE*.95, rng, **q)
    a, b = v.a, v.b
    rib((-a, -b), (-a, b), wide=.34, deep=.36, count=30)
    g = v.groin(13)
    crown = v.low+v.rise
    spots = [((0., 0.), .40), ((-a, 0.), .36)]
    for s in (-1., 1.):
        path = np.concatenate([g*[1., s, 1.], (g*[-1., -s, 1.])[-2::-1]])
        v.rib(m, path[:, :2], PALE*.95, rng, z=path[:, 2])
        for t in (-1., 1.):
            rib((s*a, t*b), (s*.45*a, 0.), count=13)
            rib((s*a, t*b), (0., t*.52*b), count=13)
            rib((s*.45*a, 0.), (0., t*.52*b), count=4)
            spots.append(((0., t*.52*b), .27))
        spots.append(((s*.45*a, 0.), .27))
    rib((-a, 0.), (a, 0.), count=5)
    rib((0., -b), (0., b), count=9)
    for (x, y), size in spots:
        gothic.boss(m, (x, y, crown-.22), size, GOLD, rng, 6+int(3*rng.random()))
    return m


def aisle_wall(rng):
    """A bench, small blind arches over it, and the great window."""
    m, h = kit.Mesh(), .5*BAY
    face(m, (-h, 0.), (h, 0.), 0., 14.9, [pointed(h, 3.0, 2.3, 9.2, 3.9)], rng)
    gothic.splay(m, (0., -1.11, 0.), X, Y, Opening(0., 3.4, 2., 9.2, 2.), 1.11, .30, PALE, rng, .4)
    gothic.arch(m, (0., 0., 9.2), X, Y, 2.3, 3.9, [(.20, -.01), (.20, .06), (.10, .11), (.0, .04), (.0, -.05)], PALE, rng, foot=-6.2, count=9)
    bench(m, -h+.55, h-.55, rng)
    blind(m, -h+.62, h-.62, 7, rng)
    string(m, (-h, 0.), (h, 0.), 2.88, rng, .11, .18)
    for x, y, r in ((-h, .10, .15), (-h-.24, .02, .10), (-h+.24, .02, .10)):
        shaft(m, (x, y), .0, 9.05, r, rng)
    return m


def bench(m, a, b, rng, deep=.40):
    """A stone seat along the wall, worn by those who sit there."""
    n = int(round((b-a)/1.3))
    c = a+(np.arange(n)+.5)*(b-a)/n
    kit.boxes(m, np.stack([c, 0*c+.5*deep, 0*c+.235], 1), [.5*(b-a)/n-.003, .5*deep, .235], stone.quarried(PALE*.93, rng, n, .06), rng, bevel=.022)


def blind(m, a, b, count, rng, foot=.47, spring=1.95, tone=PALE):
    """A row of small arches on shafts before the wall."""
    w = (b-a)/count
    for i in range(count):
        gothic.arch(m, (a+(i+.5)*w, 0., spring), X, Y, .5*w-.085, .62*w, [(.085, -.01), (.085, .08), (.045, .12), (.0, .07), (.0, -.01)], tone, rng, count=6)
    for i in range(count+1):
        shaft(m, (a+i*w, .055), foot, spring+.02, .042, rng, tone, around=8)


def aisle_vault(rng, long=BAY, wide=AISLE-NAVE-THICK, low=9., rise=6.0):
    m = kit.Mesh()
    v = gothic.Vault(long, wide, low, rise)
    v.web(m, PALE*1.02, rng, 22, more=.36)
    v.rib(m, ((-v.a, -v.b), (-v.a, v.b)), PALE*.95, rng, wide=.30, deep=.30, count=20)
    g = v.groin(11)
    for s in (-1., 1.):
        path = np.concatenate([g*[1., s, 1.], (g*[-1., -s, 1.])[-2::-1]])
        v.rib(m, path[:, :2], PALE*.95, rng, wide=.17, deep=.22, z=path[:, 2])
    gothic.boss(m, (0., 0., low+rise-.17), .27, PALE*.9, rng, kind='limestone', rough=.85)
    return m


def tunnel(rng, half, low, rise, long, tone=PALE*1.02):
    """A plain pointed tunnel along x, for what is left between two vaults."""
    m = kit.Mesh()
    q, _ = gothic.bend(half, rise, 12)
    run(m, q+[0., low], [[-.5*long, 0., 0.], [.5*long, 0., 0.]], Y, UP, tone, rng, 'plaster')
    return m


def transept_wall(rng):
    """The bay of a century before: dark shafts, round arches over pointed ones,
    and a row of lancets above."""
    m, h = kit.Mesh(), .5*STEP
    low = pointed(h, -.5, 3.2, 7.6, 5., ring=1.2)
    great = Opening(h, 14.0, 2.75, 15.1, 1.)
    lancets = [pointed(h+i*STEP/3., 18.3, .92, 22.6, 1.55) for i in (-1, 0, 1)]
    face(m, (-h, 0.), (h, 0.), 7., 24.7, [low, great, *lancets], rng)
    face(m, (h, -WALL), (-h, -WALL), 7., 13.6, [pointed(h, -.5, 3.2, 7.6, 5., ring=.78)], rng)
    gothic.arch(m, (0., 0., 7.6), X, Y, 3.2, 5., both(gothic.hood(rolls(.66, .72, 6, .06, 4)), WALL), PALE, rng, foot=-.6, count=11)
    # inside the round arch
    gothic.arch(m, (0., 0., 15.1), X, Y, 2.75, 2.75, [(.24, -.01), (.24, .08), (.12, .13), (.04, .06), (.0, .0), (.0, -.42)], PALE, rng, foot=-1.1, count=11)
    small = [pointed(2.75+x, 14.1, .50, 15.35, .85, ring=.09, reveal=.7, kind='dark', proud=.03) for x in (-2.02, -.76, .76, 2.02)]
    face(m, (-2.75, -.42), (2.75, -.42), 14., 18., small, rng, top=lambda s: 15.1+np.sqrt(np.maximum(2.8**2-(s-2.75)**2, 0.)))
    for x in (-2.68, -1.39, 0., 1.39, 2.68):
        shaft(m, (x, -.36), 14.02, 15.42, .055, rng, PURBECK, .38, 10)
    for i in (-1, 0, 1):
        x = i*STEP/3.
        gothic.splay(m, (x, -1.01, 0.), X, Y, Opening(0., 18.6, .7, 22.6, 2.), 1.01, .22, PALE, rng, .3, 7)
        gothic.arch(m, (x, 0., 22.6), X, Y, .92, 1.55, [(.15, -.01), (.15, .05), (.07, .09), (.0, .03), (.0, -.05)], PALE, rng, count=7)
    for x in (np.arange(4)-1.5)*STEP/3.:
        shaft(m, (x, .09), 18.42, 22.65, .075, rng, PURBECK, .38, 10)
    string(m, (-h, 0.), (h, 0.), 13.75, rng, .13, .22)
    string(m, (-h, 0.), (h, 0.), 18.28, rng, .13, .22)
    string(m, (-h, 0.), (h, 0.), 24.25, rng, .16, .30)
    return m


def transept_pier(rng):
    """Pale stone with dark shafts round it, held by a ring half way up."""
    m = kit.Mesh()
    a = np.arange(8)*np.pi/4.
    core = .74*np.stack([np.cos(a+np.pi/8), np.sin(a+np.pi/8)], 1)/np.cos(np.pi/8)
    pale = [(.74*np.cos(q), .74*np.sin(q), .15) for q in a]
    c = (0., -.5*WALL)
    line = clustered(core, pale, 128)
    gothic.pier(m, line, [(z*.8, 1.3*q, k) for z, q, k in BASE]+drums(.93, 6.95, rng)[1:-1]+capital(7.6, .60, .20)+[(8., -.05, 0.)], PALE, rng, c)
    for q in a+np.pi/8:
        p = np.array([c[0]+.86*np.cos(q), c[1]+.86*np.sin(q)])
        for z0, z1 in ((.93, 3.86), (3.98, 6.98)):
            kit.rods(m, [[*p, z0]], [[*p, z1]], .075, PURBECK, 'plain', 14, .34)
        kit.turned(m, [*p, 3.84], [(.075, 0.), (.115, .02), (.125, .08), (.115, .14), (.075, .16)], PURBECK*1.1, 'plain', 14, .36)
    for x, y, r in ((0., .10, .13), (-.24, .04, .09), (.24, .04, .09)):
        shaft(m, (x, y), 7.62, 24.1, r, rng, PURBECK if x else PALE, .38 if x else .85)
    return m


def transept_side(rng, open_=True):
    """The outer wall of its aisle with two lancets. Where the aisle of the
    choir lies behind it there are none."""
    m, h = kit.Mesh(), .5*STEP
    at = [-STEP/4., STEP/4.] if open_ else []
    face(m, (-h, 0.), (h, 0.), 0., 13.2, [pointed(h+x, 3.2, .97, 8.6, 1.65) for x in at], rng)
    for x in at:
        gothic.splay(m, (x, -.91, 0.), X, Y, Opening(0., 3.6, .75, 8.6, 2.), .91, .22, PALE, rng, .4, 7)
        gothic.arch(m, (x, 0., 8.6), X, Y, .97, 1.65, [(.15, -.01), (.15, .05), (.07, .09), (.0, .03), (.0, -.05)], PALE, rng, foot=-5.3, count=7)
    bench(m, -h+.5, h-.5, rng)
    blind(m, -h+.5, h-.5, 7, rng)
    string(m, (-h, 0.), (h, 0.), 2.86, rng, .11, .18)
    for x, y, r in ((-h, .08, .13), (-h-.21, .02, .08), (-h+.21, .02, .08)):
        shaft(m, (x, y), .0, 8.65, r, rng, PURBECK if x != -h else PALE, .38 if x != -h else .85)
    return m


def choir_door(rng):
    """The aisles of the choir are for the clergy: a wall with a door in it."""
    m = kit.Mesh()
    face(m, (-3.3, 0.), (3.3, 0.), 0., 13.2, (), rng)
    door(m, 0., 1.15, 2.4, 1.6, rng)
    for s in (-1., 1.):
        blind(m, *sorted((s*1.7, s*3.0)), 2, rng)
    string(m, (-3.3, 0.), (3.3, 0.), 4.7, rng, .11, .18)
    for s in (-1., 1.):                          # and what is left beside it up to the next wall
        a, b = (s*3.1, 0.), (s*3.1, 1.3)
        face(m, *((a, b) if s > 0. else (b, a)), 0., 13.2, (), rng)
    return m


def door(m, x, half, spring, high, rng, tone=OAK*.95):
    """A shut door of oak in a moulded arch before the wall."""
    gothic.arch(m, (x, 0., spring), X, Y, half, high, [(.34, -.01), (.34, .10), (.24, .17), (.13, .15), (.10, .07), (.04, .10), (.0, .05), (.0, -.01)], PALE, rng,
                foot=-spring, count=8)
    planks(m, x, .012, half, spring, high, rng, tone)


def planks(m, x, y, half, spring, high, rng, tone=OAK*.95):
    n = 2*max(3, int(half/.19))
    s = -half+(np.arange(n)+.5)*2.*half/n
    r = .5*(half*half+high*high)/half
    top = spring+np.sqrt(np.maximum(r*r-(abs(s)+r-half)**2, 0.))
    foot = np.stack([x+s, 0*s+y, 0*s+.02], 1)
    kit.beams(m, foot, foot*[1., 1., 0.]+top[:, None]*UP, 2.*half/n-.003, .03, kit.paint(tone, rng, n, .12, .012), rng, up=Y, cuts=3)
    q = [[x-half, y-.018, 0.], [x+half, y-.018, 0.], [x+half, y-.018, spring+high], [x-half, y-.018, spring+high]]
    kit.flat(m, q[::-1], tone*.4, 'timber')
    for z in (.45, .55*spring+.3, spring-.05):
        kit.boxes(m, [[x, y+.022, z]], [half-.06, .005, .028], [.075, .068, .06], rng, bevel=.002, kind='iron', rough=.6)


def transept_ceiling(rng):
    """A pointed tunnel of boards with ribs over it and carved knots."""
    m, h = kit.Mesh(), .5*STEP
    q, away = gothic.bend(ARM, 8.7, 16)
    q = q+[0., 24.2]
    for i in range(len(q)-1):                 # boards along the tunnel, lighter from the paint they had
        run(m, q[[i, i+1]], [[-h, 0., 0.], [h, 0., 0.]], Y, UP, BOARD*np.exp(rng.normal(.25, .10)), None, 'timber', .85)
    points = [(.0, -.12), (.10, -.12), (.14, -.05), (.14, .05), (.10, .12), (.0, .12)]
    for x in np.array([-1.5, -.5, .5])*STEP/3.:
        path = np.column_stack([np.full(len(q), x), q[:, 0], q[:, 1]])
        run(m, [(-a, b) for a, b in points[::-1]], path, np.column_stack([0*away[:, 0], away]), X, PALE*.72*[1., .93, .82], rng, 'timber', .8, 4)
    for k in (5, 10, 15, 20, 25):
        p, o = q[k], away[k]/np.linalg.norm(away[k])
        n = -(np.array([0., *o]))
        run(m, points, [[-h, *p], [h, *p]], n, np.cross(n, X), PALE*.72*[1., .93, .82], rng, 'timber', .8)
        for x in np.array([-1.5, -.5, .5])*STEP/3.:
            if k in (10, 15, 20):
                gothic.boss(m, np.array([x, *p])+n*.14, .20, GOLD, rng, 6)
    return m


# What stands once, or four times

def crossing_pier(rng):
    m = kit.Mesh()
    core = np.array([[1.62, 0.], [0., 1.62], [-1.62, 0.], [0., -1.62]])
    ring = [(1.55, 0., .30), (-1.55, 0., .30), (0., 1.55, .30), (0., -1.55, .30)]
    ring += [(sx*x, sy*(1.62-x), r) for sx in (-1, 1) for sy in (-1, 1) for x, r in ((.30, .13), (.56, .17), (.81, .13), (1.06, .17), (1.32, .13))]
    line = clustered(core, ring, 180)
    gothic.pier(m, line, [(1.25*z, 1.3*q, k) for z, q, k in BASE]+drums(1.45, 17.1, rng, (.55, .9))[1:-1]+capital(18., .85, .24, .07)+[(18.6, -.05, 0.)], PALE, rng)
    return m


def tower_side(rng, choir=False):
    """One side of the lantern with the arch under it. The room is the crossing."""
    m = kit.Mesh()
    half, spring, high = (4.95, 11.4, 6.6) if choir else (5.85, 18., 7.6)
    w = TOWER+.3
    hole = pointed(w, -.5, half, spring, high, ring=1.6)
    lights = [pointed(w+q*4.8, 38.1, 1.6, 43., 2.4) for q in (-1, 0, 1)]
    face(m, (-w, 0.), (w, 0.), spring-1.1, 46.3, [hole, *lights], rng, course=(.36, .52), block=(.7, 1.4))
    face(m, (w, TOWER-OUTER), (-w, TOWER-OUTER), spring-1.1, 33.5, [hole], rng, course=(.36, .52), block=(.7, 1.4))
    gothic.arch(m, (0., 0., spring), X, Y, half, high, both(gothic.hood(rolls(.92, .92, 7)), OUTER-TOWER), PALE, rng, foot=-1., count=14)
    if choir:
        # below its springing the narrower arch stands on plain walls
        for s in (-1., 1.):
            a, b = sorted((s*half, s*(half+1.2)))
            face(m, (a, 0.), (b, 0.), 0., spring, (), rng)
            face(m, (b, TOWER-OUTER), (a, TOWER-OUTER), 0., spring, (), rng)
            q = (s*half, 0.), (s*half, TOWER-OUTER)
            face(m, *(q if s < 0. else q[::-1]), 0., spring, (), rng)
    for z in (27.4, 36.9):
        string(m, (-w, 0.), (w, 0.), z, rng, .18, .32)
    blind(m, -w+.7, w-.7, 7, rng, 28.6, 34.3)
    for q in (-1, 0, 1):
        gothic.splay(m, (q*4.8, -1.76, 0.), X, Y, Opening(0., 38.6, 1.25, 43., 1.8), 1.76, .35, PALE, rng, .5, 7)
        gothic.arch(m, (q*4.8, 0., 43.), X, Y, 1.6, 2.4, [(.18, -.01), (.18, .06), (.08, .10), (.0, .03), (.0, -.05)], PALE, rng, foot=-4.7, count=7)
    return m


def tower_ceiling(rng):
    m, w = kit.Mesh(), TOWER+.2
    n = 26
    y = -w+(np.arange(n)+.5)*2.*w/n
    kit.beams(m, np.stack([0*y-w, y, 0*y+46.1], 1), np.stack([0*y+w, y, 0*y+46.1], 1), 2.*w/n-.004, .05, BOARD*1.2, rng, cuts=2)
    for x in np.linspace(-w, w, 6)[1:-1]:
        kit.beams(m, [[x, -w, 45.86]], [[x, w, 45.86]], .36, .42, BOARD*.9, rng, cuts=3, edge=.04)
        kit.beams(m, [[-w, x, 45.95]], [[w, x, 45.95]], .22, .26, BOARD, rng, cuts=3, edge=.03)
        for q in np.linspace(-w, w, 6)[1:-1]:
            gothic.boss(m, (x, q, 45.62), .24, GOLD if (x*q > 0.) else RED*1.3, rng, 6, 'plain', .6)
    return m


def west_end(rng):
    """The inside of the west front. Its face looks east."""
    m, w = kit.Mesh(), AISLE
    holes = [Opening(w, 8.3, 4.8, 18., 1.9, 0., 0.), Opening(w, -.1, 2.25, 4.4, 1.8, 0., 0.)]
    holes += [pointed(w+s*12.3, 3.0, 2.2, 9.2, 3.75) for s in (-1., 1.)]
    face(m, (-w, 0.), (w, 0.), 0., 30.4, holes, rng, top=lambda s: np.where(abs(s-w) < NAVE+1.2, 30.4, 15.))
    gothic.splay(m, (0., -.87, 0.), X, Y, Opening(0., 9., 4.4, 18., 1.9), .87, .40, PALE, rng, .7, 15)
    label = [(.24, -.01), (.24, .08), (.12, .14), (.05, .10), (.0, .04), (.0, -.05)]
    high = Opening(0., 8.3, 4.8, 18., 1.9)
    gothic.arch(m, (0., 0., 18.), X, Y, 4.8, high.top-18., label, PALE, rng, foot=-9.7, count=14)
    way = Opening(0., 0., 2.25, 4.4, 1.8)
    gothic.splay(m, (0., -.95, 0.), X, Y, Opening(0., -.05, 1.9, 4.4, 1.8), .95, .35, PALE, rng, 0., 10)
    gothic.arch(m, (0., 0., 4.4), X, Y, 2.25, way.top-4.4, label, PALE, rng, foot=-4.4, count=10)
    planks(m, 0., -.88, 1.92, 4.4, way.top-4.4, rng)
    for s in (-1., 1.):
        gothic.splay(m, (s*12.3, -1.11, 0.), X, Y, Opening(0., 3.4, 1.9, 9.2, 2.), 1.11, .30, PALE, rng, .4, 9)
        gothic.arch(m, (s*12.3, 0., 9.2), X, Y, 2.2, 3.75, label, PALE, rng, foot=-6.2, count=9)
        a, b = sorted((s*8.7, s*15.5))
        bench(m, a, b, rng)
        blind(m, a, b, 6, rng)
        a, b = sorted((s*2.75, s*6.))
        blind(m, a, b, 3, rng)
        a, b = sorted((s*5.3, s*6.2))
    string(m, (-NAVE, 0.), (NAVE, 0.), 7.9, rng, .16, .28)
    for z in (11.4, 14.8):
        for s in (-1., 1.):
            niche(m, s*5.62, z, rng)
    return m


def niche(m, x, z, rng, saint=True):
    """A saint of stone on a corbel under a small canopy."""
    kit.turned(m, (x, .10, z), [(.06, -.34), (.13, -.18), (.22, -.05), (.24, 0.), (0., .0)], PALE*.95, 'limestone', 12, .88)
    if saint:
        figure(m, (x, .12, z), 1.55, rng, PALE*.98)
    c = z+1.85
    kit.turned(m, (x, .10, c), [(.26, 0.), (.28, .06), (.22, .12), (.16, .42), (.05, .95), (.07, 1.0), (0., 1.1)], PALE*.95, 'limestone', 8, .88)


def figure(m, at, tall, rng, tone, kind='limestone', turn=0., arms=True, rough=.88):
    """A standing robed figure of carved stone or wood, as large as asked."""
    at = np.asarray(at, float)
    n, z = 28, np.array([0., .03, .20, .42, .56, .66, .75, .80, .835, .855, .87, .90, .94, .97, .99, 1.])
    r = np.array([.150, .160, .135, .118, .122, .125, .130, .110, .055, .042, .052, .064, .067, .058, .036, .0])
    a = np.arange(n+1)*2.*np.pi/n
    fold = np.interp(z, [0., .5, .72, .80], [.020, .012, .006, 0.])
    deep = np.interp(z, [0., .8, .86, 1.], [.74, .62, .98, 1.])
    seed = rng.uniform(0., 6., 3)
    far = r[:, None]+fold[:, None]*(np.sin(9.*a+seed[0]+3.*z[:, None])+.6*np.sin(5.*a+seed[1]))
    p = np.stack([far*np.cos(a), far*np.sin(a)*deep[:, None], np.broadcast_to(z[:, None], far.shape)], -1)*tall
    p[..., 0] += .018*tall*np.sin(3.2*z)[:, None]
    n_ = kit.unit(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)+1e-9*UP))
    c, s = np.cos(turn), np.sin(turn)
    spin = np.array([[c, -s, 0.], [s, c, 0.], [0., 0., 1.]])
    i, j = (v.ravel() for v in np.meshgrid(np.arange(len(z)-1), np.arange(n), indexing='ij'))
    k = i*(n+1)+j
    f = np.concatenate([np.stack([k, k+1, k+n+2], 1), np.stack([k, k+n+2, k+n+1], 1)])
    m.add(p@spin.T+at, n_@spin.T, p[..., [0, 2]], np.broadcast_to(np.asarray(tone, float), p.shape), kind, f, rough)
    if arms:
        for q in (-1., 1.):
            b = np.array([[q*.125, .02, .755], [q*.150, .055, .62], [q*.035, .115, .60+.05*(q > 0.)]])*tall@spin.T+at
            kit.rods(m, b[:-1], b[1:], np.array([.034, .030])*tall, tone, kind, 9, rough, tip=.85)


def arm_end(rng, north):
    """The end of a transept. North the five tall lights, south the door."""
    m, w = kit.Mesh(), SIDE
    label = [(.17, -.01), (.17, .06), (.08, .10), (.0, .03), (.0, -.05)]
    out = [(s*11., Opening(0., 4.6, .75, 8.6, 2.), .91) for s in (-1., 1.)]
    if north:
        out += [(q*3.05, Opening(0., 4.6, .82, 19.2, 1.6), .91) for q in range(-2, 3)]
        out += [(q*1.9, Opening(0., 24.8, .6, 26.2+2.4*(2-abs(q)), 1.6), 1.03) for q in range(-2, 3)]
    else:
        out += [(q*3.9, Opening(0., 9.4, 1., 16., 1.7), .91) for q in (-1, 0, 1)]
        out += [(0., Opening(0., 23.4, 3.2, 26.6, 1.), .91)]
    holes = []
    for x, o, _ in out:
        q = _wide(o, .22)
        holes.append(pointed(w+x, o.sill-.4, q.half, q.spring, q.top-q.spring))
    if not north:
        holes.append(Opening(w, -.1, 2.05, 4., 1.6, 0., 0.))
    r = .5*(ARM**2+8.7**2)/ARM
    face(m, (-w, 0.), (w, 0.), 0., 33.4, holes, rng, top=lambda s: np.where(abs(s-w) < ARM+.9, 33.4, 13.2))
    for x, o, deep in out:
        gothic.splay(m, (x, -deep, 0.), X, Y, o, deep, .22, PALE, rng, .4, 8)
        q = _wide(o, .22)
        gothic.arch(m, (x, 0., o.spring), X, Y, q.half, q.top-q.spring, label, PALE, rng, foot=o.sill-.4-o.spring, count=8)
    if north:
        for x in (np.arange(6)-2.5)*3.05:         # dark shafts between the lights
            for d in (-.15, .15):
                shaft(m, (x+d, .10), 4.0, 19.4, .075, rng, PURBECK, .36, 10)
        blind(m, -6., 6., 9, rng, 1.0, 3.1)
        string(m, (-w, 0.), (w, 0.), 3.95, rng, .14, .24)
        string(m, (-ARM, 0.), (ARM, 0.), 22.9, rng, .16, .30)
    else:
        gothic.splay(m, (0., -.80, 0.), X, Y, Opening(0., -.05, 1.7, 4., 1.6), .80, .35, PALE, rng, 0., 10)
        way = Opening(0., 0., 2.05, 4., 1.6)
        gothic.arch(m, (0., 0., 4.), X, Y, 2.05, way.top-4., gothic.hood([(.20, .0), (.12, .07), (.0, .03), (.0, -.05)]), PALE, rng, foot=-4., count=10)
        for s in (-1., 1.):
            a, b = sorted((s*2.6, s*6.1))
            blind(m, a, b, 3, rng)
            bench(m, a, b, rng)
        string(m, (-ARM, 0.), (ARM, 0.), 8.2, rng, .14, .24)
        string(m, (-ARM, 0.), (ARM, 0.), 21.9, rng, .16, .30)
    for s in (-1., 1.):
        a, b = sorted((s*8.7, s*14.))
        bench(m, a, b, rng)
    return m


def strainer(rng):
    """Between the aisle of the nave and that of the transept: an arch, and what
    is left of the walls beside it. Local x runs south, the face looks east. It
    is made for the south side."""
    m = kit.Mesh()
    lo, hi, mid = 8., FIRST+STEP, .5*(NAVE+THICK+AISLE)
    face(m, (lo, 0.), (hi, 0.), 0., 13.4, [pointed(mid-lo, -.5, 3.35, 8., 4.4, ring=.9)], rng)
    points = both(gothic.hood(rolls(.45, .60, 4, .06)), 1.4)
    gothic.arch(m, (mid, 0., 8.), X, Y, 3.35, 4.4, points, PALE, rng, foot=-8., count=10)
    face(m, (AISLE, -1.4), (NAVE+THICK, -1.4), 0., 14.8, [pointed(AISLE-mid, -.5, 3.35, 8., 4.4, ring=.9)], rng)
    face(m, (AISLE, -3.4), (AISLE, -1.4), 0., 14.8, (), rng)
    return m


def choir_bay(rng):
    """Archbishop Roger's choir, seen over the screen: round arches, dark below."""
    m, h = kit.Mesh(), 34.5/14.
    holes = [Opening(h, 1., 1.7, 5.6, 1., .22, .8, 'dark'), Opening(h, 9.4, .95, 10.6, 1., .16, .6, 'dark'), Opening(h, 12.7, 1., 16., 1., 0., 0.)]
    face(m, (-h, 0.), (h, 0.), 0., 19.6, holes, rng, course=(.26, .36))
    gothic.splay(m, (0., -.91, 0.), X, Y, Opening(0., 13., .8, 16., 1.), .91, .20, PALE, rng, .3, 7)
    gothic.arch(m, (0., 0., 16.), X, Y, 1., 1., [(.20, -.01), (.20, .08), (.10, .12), (.0, .04), (.0, -.05)], PALE, rng, count=7)
    for z in (8.7, 12.2):
        string(m, (-h, 0.), (h, 0.), z, rng, .12, .22)
    shaft(m, (-h, .06), 0., 18.9, .16, rng)
    kit.beams(m, [[-h, 0., 19.1]], [[-h, CHOIR, 19.1]], .34, .40, BOARD, rng, cuts=2, edge=.03)
    y = (np.arange(10)+.5)*CHOIR/10.
    kit.beams(m, np.stack([0*y-h, y, 0*y+19.42], 1), np.stack([0*y+h, y, 0*y+19.42], 1), CHOIR/10.-.004, .05, BOARD*1.15, rng, cuts=1)
    return m


def choir_lip(rng):
    """What is left of its walls and its ceiling up to the arch of the tower."""
    m = kit.Mesh()
    for s in (-1., 1.):
        a, b = (8.9, s*CHOIR), (9.62, s*CHOIR)
        face(m, *((a, b) if s < 0. else (b, a)), 0., 19.7, (), rng, course=(.26, .36))
    y = (np.arange(20)-9.5)*CHOIR/10.
    kit.beams(m, np.stack([0*y+8.9, y, 0*y+19.42], 1), np.stack([0*y+9.6, y, 0*y+19.42], 1), CHOIR/10.-.004, .05, BOARD*1.15, rng, cuts=1)
    return m


def choir_end(rng):
    m, w = kit.Mesh(), CHOIR
    face(m, (-w, 0.), (w, 0.), 0., 19.6, [Opening(w+q*3.6, 12.2, 1.1, 16.5, 1., 0., 0.) for q in (-1, 0, 1)], rng, course=(.26, .36))
    for q in (-1, 0, 1):
        gothic.splay(m, (q*3.6, -.69, 0.), X, Y, Opening(0., 12.5, .9, 16.5, 1.), .69, .20, PALE, rng, .3, 7)
        gothic.arch(m, (q*3.6, 0., 16.5), X, Y, 1.1, 1.1, [(.22, -.01), (.22, .08), (.10, .13), (.0, .04), (.0, -.05)], PALE, rng, count=7)
    string(m, (-w, 0.), (w, 0.), 11.6, rng, .13, .24)
    return m


# Windows

HEAVY = dict(chapter=.13, aisle=.11, high=.11, west=.13, south=.09, rose=.12, tower=.10)
COLOURS = dict(high=('red', 'blue', 'gold', 'white'), rose=('red', 'blue', 'gold', 'green'))


def frame(kind, o, rng):
    """The stone bars of a window of several lights."""
    m = kit.Mesh()
    stone.bars(m, np.zeros(3), X, -Y, o, rng, PALE*.97, HEAVY[kind], 0., (16, 7))
    if kind == 'west':                          # there they meet in the shape of a heart
        a = np.linspace(0., np.pi, 24)
        r = 2.05
        for s in (-1., 1.):
            q = np.stack([s*r*np.sin(a)*(1.-.18*a/np.pi), 19.0+2.55*(1.-np.cos(a))], 1)
            q[-1, 0] = 0.
            p = np.column_stack([q[:, 0], 0*a, q[:, 1]-.95*np.maximum(a-2.2, 0.)**1.6])
            kit.beams(m, p[:-1], p[1:], .22, .34, PALE*.97, rng, up=Y, cuts=1, edge=.05, wander=0., kind='limestone', caps=False)
    # The same stones are seen from the yard, and there it rains on them.
    v, _ = m.arrays()
    wet = np.clip(.5-1.1*v[:, 4], 0., 1.)*(.72+.45*noise(v[:, :3]*[1., 1., .25], .5, 51))
    v[:, 6:9] += wet[:, None].clip(0., 1.)*(np.array([.355, .325, .255])-v[:, 6:9])
    return m


# The floor

FLAG = 3.0


def flags(rng, long=FLAG, wide=FLAG):
    """Slabs of stone in rows, hollowed and grey from feet, a few of them cracked."""
    m, y = kit.Mesh(), -.5*wide
    rows = rng.uniform(.62, 1.38, 5)
    rows = rows/rows.sum()*wide
    c, half, tone = [], [], []
    for deep in rows:
        cut = np.cumsum(rng.uniform(.5, 1.5, 4 if rng.random() < .6 else 3))
        cut = np.concatenate([[0.], cut/cut[-1]])*long-.5*long
        for a, b in zip(cut[:-1], cut[1:]):
            c.append([.5*(a+b), y+.5*deep, rng.normal(0., .0022)])
            half.append([.5*(b-a)-.004, .5*deep-.004])
        y += deep
    k = len(c)
    c, half = np.array(c), np.array(half)
    # brown and blue-grey stones from more than one quarry, dark with age
    kind = rng.random(k)[:, None]
    tone = kit.paint(np.array([.300, .278, .238]), rng, k, .20, .02)*(kind < .55)+kit.paint(np.array([.232, .236, .232]), rng, k, .20, .02)*(kind >= .55)
    n = 5
    u, v = np.meshgrid(np.linspace(-1., 1., n), np.linspace(-1., 1., n), indexing='ij')
    lean = rng.normal(0., .0016, (k, 2))
    x = c[:, 0, None, None]+u*half[:, 0, None, None]
    yy = c[:, 1, None, None]+v*half[:, 1, None, None]
    edge = np.maximum(abs(u), abs(v)) > .99
    z = c[:, 2, None, None]+lean[:, :1, None]*u+lean[:, 1:, None]*v-.0035*(1.-u*u)*(1.-v*v)-.007*edge
    normal = kit.unit(np.stack([.004*u*np.ones(x.shape)+.16*(abs(u) > .99)*u, .004*v*np.ones(x.shape)+.16*(abs(v) > .99)*v, np.ones(x.shape)], -1))
    q = (np.arange(n-1)[:, None]*n+np.arange(n-1)).ravel()
    f = np.concatenate([np.stack([q, q+n, q+n+1], 1), np.stack([q, q+n+1, q+1], 1)])
    dirt = np.where(edge, .72, 1.)*np.exp(rng.normal(0., .04, x.shape))
    m.add(np.stack([x, yy, z], -1), normal, np.stack([x, yy], -1)+rng.uniform(0., 7., (k, 1, 1, 2)), tone[:, None, None]*dirt[..., None], 'flagstone',
          f[None]+np.arange(k)[:, None, None]*n*n, rng.uniform(.62, .84, k).repeat(n*n))
    kit.flat(m, [[-.5*long, -.5*wide, -.011], [.5*long, -.5*wide, -.011], [.5*long, .5*wide, -.011], [-.5*long, .5*wide, -.011]], [.12, .105, .085], 'lime_mortar')
    return m


SILL, LIP = (3.9, 3.35), .07                   # how wide and deep the stones in the south door are, and how high above the floor


def sill():
    """Where one steps on them."""
    a, b = -END-.05-SILL[1], -END-.05
    return [(-1.62, a), (1.62, a), (1.62, b), (-1.62, b)]


def threshold(rng):
    """The slabs between the leaves of a door, a low step above the yard and the
    floor, so that no grass comes through them."""
    m, (long, wide) = flags(rng, *SILL), SILL
    a, b, y = -.5*long, .5*long, -.5*wide+.004
    kit.flat(m, [[a, y, -.20], [b, y, -.20], [b, y, -.008], [a, y, -.008]], [.170, .156, .130], 'flagstone')
    return m


# Where it all stands

class Inside:
    """Sets the pieces up in the city."""

    def __init__(self, city, origin):
        self.city, self.o = city, np.asarray(origin, float)

    def put(self, name, make, x, y, yaw=0., z=0., scale=1.):
        self.city.prototype(f'Minster {name}', make).append([self.o[0]+x, self.o[1]+y, self.o[2]+z, yaw, scale, 0., 0.])

    def own(self, *words):
        return self.city.own('minster', *words)

    def glaze(self, kind, o, x, y, yaw, salt, order):
        """Fill a window. order names the panels from the springing down: S for a
        saint, L for leaves. O are round pictures and P plates of leaves, which go
        up from the sill. What reaches beyond the opening is within the wall."""
        n, c, d = max(1, o.lights), np.cos(yaw), np.sin(yaw)
        if o.lights:
            self.put(f'bars {kind}', lambda: frame(kind, o, self.own('bars', kind)), x, y, yaw)
            k = salt % dict(aisle=2, high=2).get(kind, 1)
            self.put(f'crown {kind} {k}', lambda: glazing.crown(o, k+len(kind), .010 if o.half < 2.5 else .0125, COLOURS.get(kind, ('red', 'blue', 'green', 'gold'))), x, y, yaw)
        w = 2.*o.half/n
        for i in range(n):
            q = -o.half+(i+.5)*w
            at = x+c*q, y+d*q
            if order in 'OP':
                make, count, name, (wide, tall) = ((glazing.round_picture, glazing.ROUNDS, 'round', glazing.DISC), (glazing.plate, 2, 'plate', glazing.PLATE))[order == 'P']
                z, size, j = o.sill, (w+.02)/wide, 0
                while z < (o.spring if o.lights else o.top)-.02:
                    k = (salt*2+i*3+j) % count if order == 'O' else salt % 2
                    self.put(f'{name} {k}', lambda: make(k), *at, yaw, z, size)
                    z, j = z+tall*size, j+1
                continue
            z, size = o.spring+.01, (w+.01)/glazing.WIDE
            for j, sort in enumerate(order):
                if sort == 'S':
                    k = (salt*5+i*3+j*2+(i+j) % 2) % glazing.SAINTS
                    k += (k+i+j//2+salt) % 2*(1 if k+1 < glazing.SAINTS else -1)       # red and blue by turns
                    z -= glazing.SAINT*size
                    self.put(f'saint {k}', lambda: glazing.saint(k), *at, yaw, z, size)
                else:
                    k = (salt+i+j) % glazing.LEAVES
                    z -= glazing.LEAF*size
                    self.put(f'leaves {k}', lambda: glazing.leaves(k), *at, yaw, z, size)

    def shell(self):
        put, own, up = self.put, self.own, .5*np.pi
        for i in range(8):
            x = WEST+(i+.5)*BAY
            for s in (-1., 1.):
                yaw = 0. if s < 0. else np.pi
                put('nave wall', lambda: nave_wall(own('nave')), x, s*NAVE, yaw)
                self.glaze('high', Opening(0., 19.6, 2.8, 24., 2., lights=5), x, s*(NAVE+1.11), yaw, i*2+(s > 0)*3, 'LSLLL')
                if i < 7:
                    put('aisle wall', lambda: aisle_wall(own('aisle')), x, s*AISLE, yaw)
                    self.glaze('aisle', Opening(0., 3.4, 2., 9.2, 2., lights=3), x, s*(AISLE+1.11), yaw, i+(s > 0)*2, 'SLSL')
                    put('aisle vault', lambda: aisle_vault(own('vault')), x, s*.5*(NAVE+THICK+AISLE), yaw)
                if i or s:
                    put('nave pier', lambda: nave_pier(own('pier')), WEST+i*BAY+(i == 0), s*NAVE, yaw)
            put('nave vault', lambda: nave_vault(own('high vault')), x, 0.)
        put('west end', lambda: west_end(own('west')), WEST+1.6, 0., -up)
        self.glaze('west', Opening(0., 9., 4.4, 18., 1.9, lights=8), WEST+.73, 0., -up, 1, 'SLSLSLS')
        for s in (-1., 1.):
            self.glaze('aisle', Opening(0., 3.4, 2., 9.2, 2., lights=3), WEST+.49, s*12.3, -up, 5+int(s), 'SLSL')
            # between the aisles
            put('strainer '+'sn'[s > 0.], lambda: strainer(own('strainer')) if s < 0. else _mirrored(strainer(own('strainer'))), -SIDE, 0., -up)
            put('aisle end', lambda: tunnel(own('tunnel'), 3.9, 9., 6.0, 2.6), -16.45, s*.5*(NAVE+THICK+AISLE), 0.)
            for e in (-1., 1.):
                put('aisle turn', lambda: tunnel(own('turn'), 3.2, 8.6, 4.6, 1.5), e*.5*(ARM+WALL+SIDE), s*(FIRST-.72), up)
        # the transepts
        for s in (-1., 1.):
            for e in (-1., 1.):           # halves of piers under the first arches and the last ones
                put('nave pier', None, EAST, e*NAVE, 0. if e < 0. else np.pi)
                for k in (0, 3):
                    # the last one stands no deeper in the wall than that is thick
                    put('transept pier', lambda: transept_pier(own('dark pier')), e*ARM, s*min(FIRST+k*STEP, END+.15), up if e > 0. else -up)
            for k in range(3):
                y = s*(FIRST+(k+.5)*STEP)
                for e in (-1., 1.):
                    yaw = up if e > 0. else -up
                    put('transept wall', lambda: transept_wall(own('transept')), e*ARM, y, yaw)
                    if k:
                        put('transept pier', lambda: transept_pier(own('dark pier')), e*ARM, s*(FIRST+k*STEP), yaw)
                    for i in (-1, 0, 1):
                        self.glaze('lancet', Opening(0., 18.6, .7, 22.6, 2.), e*(ARM+1.01), y+i*STEP/3., yaw, k*3+i+int(s+2*e)+4, 'O')
                    if e > 0. or k:
                        shut = e > 0. and k == 0
                        put('transept blank' if shut else 'transept side', lambda: transept_side(own('side', shut), not shut), e*SIDE, y, yaw)
                        for i in (-1, 1):
                            self.glaze('lancet', Opening(0., 3.6, .75, 8.6, 2.), e*(SIDE+.91), y+i*STEP/4., yaw, k*2+(i > 0)+int(s > 0)+int(e+1), 'O')
                    put('side vault', lambda: aisle_vault(own('side vault'), STEP, SIDE-ARM-WALL, 8.6, 4.6), e*.5*(ARM+WALL+SIDE), y, yaw)
                put('transept ceiling', lambda: transept_ceiling(own('ceiling')), 0., y, up)
        put('north end', lambda: arm_end(own('north'), True), 0., END, np.pi)
        put('south end', lambda: arm_end(own('south'), False), 0., -END, 0.)
        for q in range(-2, 3):
            self.glaze('lancet', Opening(0., 4.6, .82, 19.2, 1.6), q*3.05, END+.91, np.pi, q % 2, 'P')
            self.glaze('lancet', Opening(0., 24.8, .6, 26.2+2.4*(2-abs(q)), 1.6), q*1.9, END+.91, np.pi, abs(q)+1, 'P')
        for q in (-1, 0, 1):
            self.glaze('south', Opening(0., 9.4, 1., 16., 1.7, lights=2), q*3.9, -END-.91, 0., q+1, 'O')
        self.glaze('rose', Opening(0., 23.4, 3.2, 26.6, 1., lights=6), 0., -END-.91, 0., 4, 'LSL')
        for e in (-1., 1.):
            for s in (-1., 1.):
                self.glaze('lancet', Opening(0., 4.6, .75, 8.6, 2.), e*11., s*(END+.91), 0. if s < 0. else np.pi, int(s+2*e)+3, 'O' if s < 0. else 'P')
        # the lantern and what carries it
        for k, yaw in enumerate((0., up, np.pi, -up)):
            c, d = np.round(np.cos(yaw)), np.round(np.sin(yaw))
            at = np.array([d, -c])*TOWER
            put('tower side choir' if k == 1 else 'tower side', lambda: tower_side(own('tower', k == 1), k == 1), *at, yaw)
            for q in (-1, 0, 1):
                p = at+np.array([d, -c])*1.76+np.array([c, d])*4.8*q
                self.glaze('tower', Opening(0., 38.6, 1.25, 43., 1.8, lights=2), *p, yaw, k+q+1, 'P')
        for e in (-1., 1.):
            for s in (-1., 1.):
                put('crossing pier', lambda: crossing_pier(own('great pier')), e*7.75, s*7.75)
            put('choir door', lambda: choir_door(own('choir door')), .5*(ARM+WALL+SIDE), e*7.95, 0. if e > 0. else np.pi)
        put('tower ceiling', lambda: tower_ceiling(own('tower ceiling')), 0., 0.)
        # the choir behind it
        for k in range(7):
            x = 9.5+(k+.5)*34.5/7.
            for s in (-1., 1.):
                yaw = 0. if s < 0. else np.pi
                put('choir bay', lambda: choir_bay(own('choir')), x, s*CHOIR, yaw)
                self.glaze('lancet', Opening(0., 13., .8, 16., 1.), x, s*(CHOIR+.91), yaw, k, 'O')
        put('choir lip', lambda: choir_lip(own('choir lip')), 0., 0.)
        put('choir end', lambda: choir_end(own('choir end')), LAST, 0., up)
        # Its aisles and the chapter house are only seen from the yard.
        for k in range(1, 7):
            for s in (-1., 1.):
                self.glaze('lancet', Opening(0., 3., .8, 6., 1.), 9.5+(k+.5)*34.5/7., s*12.51, 0. if s < 0. else np.pi, k+int(s > 0), 'O')
        for k in range(8):
            a = (k+1)*.25*np.pi
            self.glaze('chapter', Opening(0., 5.4, 2.7, 12.6, 1.9, lights=5), 17.+9.25*np.cos(a), 52.+9.25*np.sin(a), a+up, k, 'SLSLSLL')
        for q in (-1, 0, 1):
            self.glaze('lancet', Opening(0., 12.5, .9, 16.5, 1.), LAST+.69, q*3.6, up, q+1, 'O')

    def paving(self):
        rng = self.own('floor')
        spots = [(x, y) for x in np.arange(WEST+1.5+.5*FLAG, -SIDE, FLAG) for y in np.arange(-15., 15.1, FLAG)]
        edge = max(x for x, _ in spots)+FLAG
        spots += [(x, y) for x in np.arange(edge, SIDE+1.5, FLAG) for y in np.arange(-33., 33.1, FLAG)]
        for x, y in spots:
            k = int(rng.integers(7))
            self.put(f'floor {k}', lambda: flags(self.own('flags', k)), x, y, np.pi*rng.integers(2), FLOOR+.0002*rng.random())
        self.put('threshold', lambda: threshold(self.own('threshold')), 0., -END-.05-.5*SILL[1], 0., FLOOR+LIP)

    def rooms(self):
        """The air inside, and the windows as places where its light comes from.
        They share one list, so that they are one room to the game."""
        x, y, z = self.o
        light = []

        def pane(at, along, low, high, half):
            light.append([x+at[0], y+at[1], z+.5*(low+high), half*along[0], half*along[1], .5*(high-low)])

        pane((WEST+.73, 0.), (0., 1.), 9., 24., 4.4)
        for s in (-1., 1.):
            for q in (-1., 1.):
                pane((-45.+q*2.*BAY, s*(NAVE+1.11)), (1., 0.), 19.6, 28., 2.*BAY-1.5)
            pane((-63.4, s*(AISLE+1.11)), (1., 0.), 3.4, 12., 2.*BAY-1.5)
            pane((-31.6, s*(AISLE+1.11)), (1., 0.), 3.4, 12., 1.5*BAY-2.)
            for e in (-1., 1.):
                pane((e*(ARM+1.01), s*21.75), (0., 1.), 18.6, 23.8, 12.)
                pane((e*(SIDE+.91), s*26.), (0., 1.), 3.6, 9.8, 7.4)
        pane((0., END+.91), (1., 0.), 4.6, 31., 6.9)
        pane((0., -END-.91), (1., 0.), 9.4, 18., 4.9)
        pane((0., -END-.91), (1., 0.), 23.4, 29.8, 3.2)
        pane((0., -END-1.4), (1., 0.), 0., 5.8, 1.6)
        pane((0., -TOWER-1.76), (1., 0.), 38.6, 45., 6.)
        pane((-TOWER-1.76, 0.), (0., 1.), 38.6, 45., 6.)
        assert len(light) <= 24
        for lo, hi in (((WEST+1.6, -AISLE, 0.), (-SIDE, AISLE, 31.)), ((-SIDE, -END, 0.), (SIDE, END, 34.)),
                       ((-TOWER, -TOWER, 17.), (TOWER, TOWER, 46.)), ((7., -CHOIR, 0.), (LAST, CHOIR, 19.4))):
            lo, hi = np.array(lo), np.array(hi)
            self.city.interiors.append(dict(center=(self.o+.5*(lo+hi)).tolist(), half=(.5*(hi-lo)).tolist(), angle=0., stops=4.4, openings=light))


def _mirrored(mesh):
    """The same piece for the other side: x turned round."""
    v, f = mesh.arrays()
    v = v.copy()
    v[:, [0, 3]] *= -1.
    out = kit.Mesh()
    out.parts, out.faces, out.count = [v], [f[:, ::-1]], len(v)
    return out


def core():
    """Plain blocks inside its walls and piers. Nobody sees them. The game keeps
    the lens out of whatever stands only once, and the pieces do not."""
    m, tone = kit.Mesh(), np.array([.05, .045, .038])

    def block(a, b, high, low=-.3):
        a, b = np.minimum(a, b), np.maximum(a, b)
        a, b = np.array([*a, low], float), np.array([*b, high], float)
        kit.boxes(m, [.5*(a+b)], .5*(b-a), tone, np.random.default_rng(1), bevel=.001, kind='plain')

    def post(x, y, r, high):
        kit.turned(m, (x, y, -.3), [(r, 0.), (r, high+.3), (0., high+.3)], tone, 'plain', 8)
    for s in (-1., 1.):
        block((WEST+.4, s*(AISLE+.15)), (-SIDE-.2, s*(AISLE+1.4)), 3.1)
        for e in (-1., 1.):
            block((e*(SIDE+.15), s*(AISLE if e < 0. else 9.)), (e*(SIDE+1.2), s*(END+.9)), 3.3)
            block((e*1.95, s*(END+.15)), (e*(SIDE+.8), s*(END+1.1)), 4.3)
            post(e*7.75, s*7.75, 1.0, 17.)
            for k in range(1, 4):
                post(e*(ARM+.5*WALL), s*(FIRST+k*STEP), .48, 7.4)
        for i in range(1, 8):
            post(WEST+i*BAY, s*(NAVE+.5*THICK), .55, 8.8)
    block((-1.95, END+.15), (1.95, END+1.1), 4.3)
    for s in (-1., 1.):
        block((WEST+.5, s*2.7), (WEST+1.35, s*AISLE), 3.1)
    block((WEST+.2, -2.), (WEST+.45, 2.), 3.1)
    block((7.8, -CHOIR), (9., CHOIR), 4.3)
    return m
