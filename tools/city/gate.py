"""Monk Bar as it stood before its fourth storey, with barbican and wall.

Local axes: x runs along the city wall to the south east, y points out of the
city, z is up from the paving of the passage."""
import numpy as np

import kit
import stone
from house import OAK
from kit import UP, unit
from stone import LIME, Opening
from street import IRON

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
HALF, DEEP = 4.6, 4.4            # half the width and half the depth of the tower
WAY = 1.9                        # half the width of the passage
SPRING = 2.55
FLOORS = (6.1, 9.7, 13.0)
WALK = 6.0                       # height of the wall walk above the passage
BARBICAN = (4.1, 1.7, 13.4, 5.2)  # half width, wall, length, height


def drum(mesh, centre, radius, low, high, rng, tone=LIME, blocks=16, course=.3, thick=.25):
    """A round turret, course upon course."""
    c = np.asarray(centre, float)
    z = low
    at, half, axes = [], [], []
    while z < high-.02:
        h = min(course*rng.uniform(.9, 1.1), high-z)
        if high-z-h < .1:
            h = high-z
        a = (np.arange(blocks)+rng.uniform(0., 1.))*2*np.pi/blocks
        for q in a:
            r = np.array([np.cos(q), np.sin(q), 0.])
            t = np.cross(UP, r)
            at.append(c+r*(radius-.5*thick)+UP*(z+.5*h))
            half.append((np.tan(np.pi/blocks)*radius-.002, .5*thick, .5*h-.003))
            axes.append(np.stack([t, r, UP], 1))
        z += h
    k = len(at)
    kit.boxes(mesh, at, np.array(half), kit.paint(tone, rng, k, .07, .012), rng, np.array(axes), .012)


def tower(mesh, rng):
    w, d, top = HALF, DEEP, FLOORS[2]
    outer = np.array([w, d, 0.]), -X, Y
    inner = np.array([-w, -d, 0.]), X, -Y
    slit = dict(rise=None, ring=.14, reveal=.35, kind='dark')
    arch = Opening(w, -.4, WAY, SPRING, 1., .62, 1.1)
    front = [arch, Opening(w, 7.2, .62, 8.4, 1.4, .2, .4, 'glass', 2),
             Opening(w-2.55, 7.0, .055, 8.3, **slit), Opening(w+2.55, 7.0, .055, 8.3, **slit),
             Opening(w, 10.5, .42, 11.5, 1.4, .18, .4, 'dark')]
    stone.pierced(mesh, *outer, 2*w, top, rng, front, 2, start=-.6)
    for s in (-2.55, 2.55):
        kit.boxes(mesh, [[s, d-.02, 7.85]], [.26, .03, .055], [.02, .02, .02], rng, kind='plain')
    arch = Opening(w, -.4, WAY, SPRING, 1., .95, 2.1)
    back = [arch, Opening(w-1.6, 7.3, .3, 8.5, 1.4, .16, .4, 'dark'),
            Opening(w+1.6, 7.3, .3, 8.5, 1.4, .16, .4, 'dark'),
            Opening(w, 10.6, .55, 11.5, 1.4, .2, .4, 'glass', 2)]
    stone.pierced(mesh, *inner, 2*w, top, rng, back, 3, start=-.6)
    for o, u, n in ((np.array([w, -d, 0.]), Y, X), (np.array([-w, d, 0.]), -Y, -X)):
        holes = [Opening(d, WALK+.02, .42, WALK+1.55, 1.4, .18, .35, 'dark'),
                 Opening(d, 10.6, .09, 11.6, None, .14, .35, 'dark')]
        stone.pierced(mesh, o, u, n, 2*d, top, rng, holes, start=-.6)
    for z in FLOORS[:2]+(top-.12,):
        for a, b in (((-w, -d), (w, -d)), ((w, -d), (w, d)), ((w, d), (-w, d)), ((-w, d), (-w, -d))):
            stone.coping(mesh, (*a, z), (*b, z), .22, .16, rng)
    for a, b, n in (((-w+.1, -d), (w-.1, -d), -Y), ((w, -d+.1), (w, d-.1), X),
                    ((w-1.2, d), (-w+1.2, d), Y), ((-w, d-.1), (-w, -d+.1), -X)):
        stone.battlement(mesh, a, b, rng, n, top, breast=.85, merlon=.8, wide=1.1, gap=.62)
    for s in (-1., 1.):
        c = np.array([s*(w-.25), d-.25, 0.])
        for i, r in enumerate((.62, .92, 1.2)):
            drum(mesh, c, r, 8.55+i*.32, 8.87+i*.32, rng)
        drum(mesh, c, 1.13, 9.51, 14.2, rng)
        for q in np.arange(6)*np.pi/3+.3:
            r = np.array([np.cos(q), np.sin(q), 0.])
            kit.boxes(mesh, [c+r*1.0+UP*14.6], [.36, .13, .42], LIME, rng,
                      np.stack([np.cross(UP, r), r, UP], 1), .02)
        for z in (10.6, 12.2):
            for q in (.25, .5, .75):
                a = np.pi/2+s*(q-.5)*-2.2
                r = np.array([np.cos(a), np.sin(a), 0.])
                t = np.cross(UP, r)
                ax = np.stack([t, r, UP], 1)
                kit.boxes(mesh, [c+r*1.158+UP*z, c+r*1.158+UP*(z+.05)],
                          [[.03, .015, .42], [.14, .015, .03]], [.02, .02, .02], rng, ax, .002, 'plain')
    kit.flat(mesh, [[-w, -d, top+.05], [w, -d, top+.05], [w, d, top+.05], [-w, d, top+.05]], stone.LEAD,
             'slate')


def passage(mesh, rng):
    d = DEEP
    for s in (-1., 1.):
        o = np.array([s*WAY, d*s, -.4]) if s > 0. else np.array([s*WAY, -d, -.4])
        u = -Y if s > 0. else Y
        stone.wall(mesh, o, u, -X*s, 2*d, SPRING+.4, rng, foul=.35)
    n = 11
    a = np.linspace(0., np.pi, n+1)
    y = np.linspace(-d, d, 17)
    at, half, axes = [], [], []
    for i in range(n):
        q = .5*(a[i]+a[i+1])
        r = np.array([np.cos(q), 0., np.sin(q)])
        for j in range(16):
            at.append([0., .5*(y[j]+y[j+1]), SPRING]+r*(WAY+.12))
            half.append((WAY*np.pi/n*.53, .5*(y[1]-y[0])-.002, .12))
            axes.append(np.stack([np.cross(Y, r), Y, r], 1))
    k = len(at)
    kit.boxes(mesh, at, np.array(half), kit.paint(LIME*.9, rng, k, .07, .012), rng, np.array(axes), .01)
    bays = [(-d+.8, -.4), (-.4, d-1.2)]
    for y0, y1 in bays:
        mid = .5*(y0+y1)
        ways = [((WAY, y0), (0., mid)), ((WAY, y1), (0., mid)), ((WAY, mid), (0., mid)),
                ((WAY, y0), (0., y0)), ((WAY, y1), (0., y1)), ((WAY*.7, y0), (0., mid))]
        for (px, py), (qx, qy) in ways[:5]:
            q = np.linspace(0., np.pi/2, 11)
            for s in (-1., 1.):
                p = np.stack([s*(WAY-.03)*np.cos(q), py+(qy-py)*np.sin(q)**1.1,
                              SPRING+(WAY-.03)*np.sin(q)], 1)
                kit.beams(mesh, p[:-1], p[1:], .17, .2, LIME, rng, up=UP+Y*.01, cuts=1, wander=0.,
                          edge=.045, kind='ashlar', caps=False)
        drum(mesh, (0., mid, 0.), .2, SPRING+WAY-.22, SPRING+WAY-.02, rng, blocks=10, thick=.2)
    y = d-1.35
    x = np.linspace(-WAY-.1, WAY+.1, 14)
    low = SPRING+.95
    for k in range(len(x)):
        kit.beams(mesh, [[x[k], y, low]], [[x[k], y, SPRING+WAY+1.]], .085, .085, OAK*.85, rng, cuts=2)
        kit.turned(mesh, (x[k], y, low-.24), [(0., 0.), (.045, .2), (.05, .26), (.048, .3)], IRON, 'iron',
                   8, .55)
    z = np.arange(low+.12, SPRING+WAY+1., .29)
    for q in z:
        kit.beams(mesh, [[-WAY-.1, y-.05, q]], [[WAY+.1, y-.05, q]], .085, .07, OAK*.85, rng, cuts=4)
    for s in (-1., 1.):
        n = 8
        y = np.linspace(.35, 2.1, n+1)
        c = .5*(y[1:]+y[:-1])
        # They stand open clear of the ribs.
        high = 3.05
        kit.boxes(mesh, np.stack([np.full(n, s*(WAY-.26)), c, np.full(n, .5*high+.06)], 1),
                  [.035, .5*(y[1]-y[0])-.003, .5*high], kit.paint(OAK*.9, rng, n, .1, .012), rng,
                  bevel=.004, kind='timber', lay=2)
        for q in np.linspace(.4, high-.25, 5):
            kit.boxes(mesh, [[s*(WAY-.32), .5*(y[0]+y[-1]), q]], [.03, .86, .06], OAK*.85, rng, bevel=.005,
                      kind='timber', lay=1)
            nail = np.stack([np.full(n, s*(WAY-.355)), c, np.full(n, q)], 1)
            kit.rods(mesh, nail, nail-X*s*.012, .017, IRON, 'iron', 6, .5, .4)


def barbican(mesh, rng):
    w, t, long, high = BARBICAN
    y0, y1 = DEEP, DEEP+long
    low = -3.6
    breast = high-1.55
    for s in (-1., 1.):
        o = np.array([s*w, y0 if s > 0. else y1, 0.])
        holes = [Opening(q, 1.35, .05, 2.35, None, .13, .3, 'dark') for q in (3.2, 6.7, 10.2)]
        stone.pierced(mesh, o, Y*s, X*s, long, breast, rng, holes, start=low)
        o = np.array([s*(w-t), y1 if s > 0. else y0, 0.])
        stone.pierced(mesh, o, -Y*s, -X*s, long, breast, rng, holes, start=-.5, foul=.3)
        x = s*(w-.5*t)
        kit.flat(mesh, [[x-.5*t, y0, breast], [x+.5*t, y0, breast], [x+.5*t, y1, breast],
                        [x-.5*t, y1, breast]], LIME*.8, 'flagstone')
        a, b = (s*w, y0), (s*w, y1)
        stone.battlement(mesh, *((a, b) if s > 0. else (b, a)), rng, X*s, breast, breast=.85,
                         merlon=.7, wide=1.1, gap=.6)
    gate = Opening(w, -.4, 1.75, 1.95, 1., .5, .9)
    stone.pierced(mesh, np.array([w, y1, 0.]), -X, Y, 2*w, breast, rng, [gate], 2, start=low)
    gate = Opening(w, -.4, 1.75, 1.95, 1., .4, .75)
    stone.pierced(mesh, np.array([-w, y1-1.6, 0.]), X, -Y, 2*w, breast, rng, [gate], start=-.5)
    for s in (-1., 1.):
        o = np.array([s*1.75, y1 if s > 0. else y1-1.6, -.4])
        stone.wall(mesh, o, -Y*s, -X*s, 1.6, 2.35, rng)
    kit.flat(mesh, [[-w, y1-1.6, breast], [w, y1-1.6, breast], [w, y1, breast], [-w, y1, breast]],
             LIME*.8, 'flagstone')
    stone.battlement(mesh, (w-.9, y1), (-w+.9, y1), rng, Y, breast, breast=.85, merlon=.7, wide=1., gap=.6)
    for s in (-1., 1.):
        c = np.array([s*(w-.15), y1-.15, 0.])
        for i, r in enumerate((.5, .72, .95)):
            drum(mesh, c, r, 2.6+i*.28, 2.88+i*.28, rng, blocks=12)
        drum(mesh, c, .9, 3.44, 5.7, rng, blocks=12)


def curtain(mesh, rng, line, ground, thick=1.2):
    """The city wall along a line of points, from the bar outwards.

    ground(x, y) gives the height of the bank."""
    line = np.asarray(line, float)
    for a, b in zip(line[:-1], line[1:]):
        d = unit(np.append(b-a, 0.))
        out = np.cross(d, UP)*-1.
        if out[1] < 0.:
            out = -out
        # Each piece runs a little into the next, so that no joint gapes.
        if a[0]*a[0]+a[1]*a[1] > 40.:
            a = a-d[:2]*.22
        if b[0]*b[0]+b[1]*b[1] > 40.:
            b = b+d[:2]*.22
        long = np.linalg.norm(b-a)
        side = d if np.dot(np.cross(d, UP), out) > 0. else -d
        p, q = np.append(a, 0.), np.append(b, 0.)
        lo, hi = (p, q) if side is d else (q, p)
        front = lo+out*.5*thick
        stone.wall(mesh, front, side, out, long, WALK, rng, start=2.2)
        stone.wall(mesh, hi-out*.5*thick, -side, -out, long, WALK, rng, start=2.8)
        stone.battlement(mesh, (lo+out*.5*thick)[:2], (hi+out*.5*thick)[:2], rng, out, WALK, thick=.38,
                         breast=.95, merlon=.8, wide=1.7, gap=.65)
        q = [lo-out*.5*thick, hi-out*.5*thick, hi+out*.5*thick, lo+out*.5*thick]
        kit.flat(mesh, np.array(q)+UP*(WALK+.02), LIME*.75, 'flagstone')


def ends(mesh, rng):
    """The short pieces of wall between the bank's dip and the tower."""
    for s in (-1., 1.):
        o = np.array([s*HALF, .6, 0.])
        long = 9.
        u = X*s
        stone.wall(mesh, o if s < 0. else o+u*long, -X, Y, long, 2.4, rng, start=-.6)
        o = np.array([s*HALF, -.6, 0.])
        stone.wall(mesh, o if s > 0. else o+u*long, X, -Y, long, 3., rng, start=-.6)
