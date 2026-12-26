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
GALLERY = (3.42, 1.0)           # half its length between the turrets, and how far it stands out
BARBICAN = (4.1, 1.7, 13.4, 5.2)  # half width, wall, length, height


def drum(mesh, centre, radius, low, high, rng, tone=LIME, course=(.17, .33), bulge=None, cell=.12, **more):
    """A round turret, course upon course."""
    shape = stone.Round(centre, radius, bulge)
    if bulge is not None:
        course = (low-1., low, high)
        more = dict(more, block=(.3, .62))
    stone.wall(mesh, np.zeros(3), X, Y, 2*np.pi*radius, high, rng, course=course, start=low, tone=tone, shape=shape,
               cell=cell, **more)


def corbel(mesh, centre, radii, low, rise, rng):
    """Rings that carry a turret, each with a roll on its lower edge."""
    c = np.asarray(centre, float)
    for i, r in enumerate(radii):
        z0 = low+i*rise
        inner = radii[i-1] if i else r-.24
        deep = r-inner
        roll = min(.6*rise, deep)

        def bulge(z, z0=z0, deep=deep, roll=roll):
            t = np.clip((np.asarray(z)-z0)/roll, 0., 1.)
            return -deep*(1.-np.sqrt(np.clip(1.-(1.-t)**2, 0., 1.)))
        drum(mesh, c, r, z0, z0+rise, rng, bulge=bulge, cell=.07)
    q = np.stack([radii[0]*np.cos(np.arange(25)*np.pi/12), radii[0]*np.sin(np.arange(25)*np.pi/12),
                  np.full(25, low+.02)], 1)+c
    mesh.ledges += [(a, b, .5, .8) for a, b in zip(q[:-1], q[1:])]


def crown(mesh, centre, radius, low, high, count, rng, thick=.24, within=()):
    """Merlons round the head of a turret, each of some stones that follow it, but
    none where one of the other towers stands (within: middle and radius)."""
    c = np.asarray(centre, float)
    at, half, axes = [], [], []
    for i in range(count):
        for z0, z1, grow in ((low, low+.5*high, 0.), (low+.5*high, low+high, 0.), (low+high, low+high+.1, .04)):
            k = 3 if z0 == low else 2
            a = 2*np.pi*(i+.62*((np.arange(k)+.5)/k-.5))/count+.3
            r = np.stack([np.cos(a), np.sin(a), 0.*a], 1)
            for o, far in within:
                r = r[np.linalg.norm((c+radius*r-o)[:, :2], axis=1) > far]
            at.append(c+r*(radius-.5*thick)+UP*.5*(z0+z1))
            half.append(np.tile([.62*np.pi/count/k*radius*1.02-.002+grow/k, .5*thick+grow, .5*(z1-z0)-.002], (len(r), 1)))
            axes.append(np.stack([np.cross(UP, r), r, np.broadcast_to(UP, r.shape)], 2))
    at, half, axes = (np.concatenate(q) for q in (at, half, axes))
    kit.boxes(mesh, at, half, stone.quarried(LIME, rng, len(at)), rng, axes, .015)
    a = np.linspace(0., 2*np.pi, 25)
    q = c+np.stack([radius*np.cos(a), radius*np.sin(a), np.full(25, low+.02)], 1)
    mesh.ledges += [(u, v, .3, .8) for u, v in zip(q[:-1], q[1:])]
    kit.flat(mesh, c+np.stack([(radius-.02)*np.cos(a[:-1]), (radius-.02)*np.sin(a[:-1]), np.full(24, low-.03)], 1),
             LIME*.8, 'flagstone')


def tower(mesh, rng):
    w, d, top = HALF, DEEP, FLOORS[2]
    # The four faces have the same beds, and their corners are bonded.
    beds = stone.level_courses(-.6, top+.4, rng)
    cut = dict(start=-.6, course=beds, cell=.12, splashed=.9)
    outer = np.array([w, d, 0.]), -X, Y
    inner = np.array([-w, -d, 0.]), X, -Y
    slit = dict(rise=None, ring=.14, reveal=.35, kind='dark')
    arch = Opening(w, -.4, WAY, SPRING, 1., .62, 1.1)
    front = [arch, Opening(w, 7.2, .62, 8.4, 1.4, .2, .4, 'glass', 2),
             Opening(w-2.55, 7.0, .055, 8.3, **slit), Opening(w+2.55, 7.0, .055, 8.3, **slit),
             Opening(w, 10.5, .42, 11.5, 1.4, .18, .4, 'dark')]
    stone.pierced(mesh, *outer, 2*w, top, rng, front, 2, quoin=(0, 0), **cut)
    for s in (-2.55, 2.55):
        kit.boxes(mesh, [[s, d-.02, 7.85]], [.26, .03, .055], [.02, .02, .02], rng, kind='plain')
    arch = Opening(w, -.4, WAY, SPRING, 1., .95, 2.1)
    back = [arch, Opening(w-1.6, 7.3, .3, 8.5, 1.4, .16, .4, 'dark'),
            Opening(w+1.6, 7.3, .3, 8.5, 1.4, .16, .4, 'dark'),
            Opening(w, 10.6, .55, 11.5, 1.4, .2, .4, 'glass', 2)]
    stone.pierced(mesh, *inner, 2*w, top, rng, back, 3, quoin=(0, 0), **cut)
    for o, u, n in ((np.array([w, -d, 0.]), Y, X), (np.array([-w, d, 0.]), -Y, -X)):
        holes = [Opening(d, WALK+.02, .42, WALK+1.55, 1.4, .18, .35, 'dark'),
                 Opening(d, 10.6, .09, 11.6, None, .14, .35, 'dark')]
        stone.pierced(mesh, o, u, n, 2*d, top, rng, holes, quoin=(1, 1), **cut)
    for z in FLOORS[:2]+(top-.12,):
        for a, b in (((-w, -d), (w, -d)), ((w, -d), (w, d)), ((w, d), (-w, d)), ((-w, d), (-w, -d))):
            stone.coping(mesh, (*a, z), (*b, z), .22, .16, rng)
    for a, b, n in (((-w+.1, -d), (w-.1, -d), -Y), ((w, -d+.1), (w, d-.1), X),
                    ((-w, d-.1), (-w, -d+.1), -X)):
        stone.battlement(mesh, a, b, rng, n, top, breast=.85, merlon=.8, wide=1.1, gap=.62)
    for s in (-1., 1.):
        c = np.array([s*(w-.25), d-.25, 0.])
        corbel(mesh, c, (.62, .92, 1.2), 8.55, .32, rng)
        drum(mesh, c, 1.13, 9.51, 14.2, rng)
        crown(mesh, c, 1.13, 14.2, .8, 6, rng)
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


def gallery(mesh, rng):
    """The great arch between the turrets, which carries a narrow gallery before
    the head of the tower. One can drop things from it through gaps."""
    (g, far), y, top = GALLERY, DEEP, FLOORS[2]
    low = 8.9
    beds = stone.level_courses(low, top+.4, rng)
    arch = Opening(g, low, 2.72, 9.35, 1.12, .34, far, foot=False)
    stone.pierced(mesh, np.array([g, y+far, 0.]), -X, Y, 2*g, top, rng, [arch], 2, start=low, course=beds,
                  cell=.1, quoin=(0, 0))
    # its feet end in corbels on the face of the tower
    for s in (-1., 1.):
        mid = s*.5*(g+2.72)
        for k in range(4):
            deep = far*(1.-.23*(k+.4))
            kit.boxes(mesh, [[mid, y+.5*deep-.05, low-.13-.25*k]], [.5*(g-2.72)+.02, .5*deep+.05, .13],
                      stone.quarried(LIME, rng, 1), rng, bevel=.035)
    stone.coping(mesh, (g-.15, y+far+.02, top-.14), (-g+.15, y+far+.02, top-.14), .26, .17, rng)
    cut = np.linspace(-g, g, 10)
    for k, (a, b) in enumerate(zip(cut[:-1], cut[1:])):
        long = .5*far if k % 2 else far
        kit.boxes(mesh, [[.5*(a+b), y+far-.5*long, top-.02]], [.5*(b-a)-.004, .5*long, .08],
                  stone.quarried(LIME*.85, rng, 1), rng, bevel=.012)
    stone.battlement(mesh, (g-.1, y+far), (-g+.1, y+far), rng, Y, top, breast=.85, merlon=.8, wide=1.1, gap=.62)


def passage(mesh, rng):
    d = DEEP
    for s in (-1., 1.):
        o = np.array([s*WAY, d*s, -.4]) if s > 0. else np.array([s*WAY, -d, -.4])
        u = -Y if s > 0. else Y
        stone.wall(mesh, o, u, -X*s, 2*d, SPRING+.4, rng, cell=.12, splashed=1., wear=1.5)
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
    kit.boxes(mesh, at, np.array(half), stone.quarried(LIME*.95, rng, k), rng, np.array(axes), .01)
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
                          edge=.045, kind='limestone', caps=False)
        drum(mesh, (0., mid, 0.), .2, SPRING+WAY-.22, SPRING+WAY-.02, rng)
        kit.flat(mesh, [[.2*np.cos(q), mid+.2*np.sin(q), SPRING+WAY-.21] for q in -np.arange(16)*np.pi/8],
                 LIME*.9, 'limestone')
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
    beds = stone.level_courses(low, breast+.4, rng)
    cut = dict(course=beds, cell=.12, splashed=.9)
    for s in (-1., 1.):
        o = np.array([s*w, y0 if s > 0. else y1, 0.])
        holes = [Opening(q, 1.35, .05, 2.35, None, .13, .3, 'dark') for q in (3.2, 6.7, 10.2)]
        stone.pierced(mesh, o, Y*s, X*s, long, breast, rng, holes, start=low, quoin=(1, 1), **cut)
        o = np.array([s*(w-t), y1 if s > 0. else y0, 0.])
        stone.pierced(mesh, o, -Y*s, -X*s, long, breast, rng, holes, start=-.5, **cut)
        x = s*(w-.5*t)
        kit.flat(mesh, [[x-.5*t, y0, breast], [x+.5*t, y0, breast], [x+.5*t, y1, breast],
                        [x-.5*t, y1, breast]], LIME*.8, 'flagstone')
        a, b = (s*w, y0), (s*w, y1)
        stone.battlement(mesh, *((a, b) if s > 0. else (b, a)), rng, X*s, breast, breast=.85,
                         merlon=.7, wide=1.1, gap=.6)
    gate = Opening(w, -.4, 1.75, 1.95, 1., .5, .9)
    stone.pierced(mesh, np.array([w, y1, 0.]), -X, Y, 2*w, breast, rng, [gate], 2, start=low, quoin=(0, 0), **cut)
    gate = Opening(w, -.4, 1.75, 1.95, 1., .4, .75)
    stone.pierced(mesh, np.array([-w, y1-1.6, 0.]), X, -Y, 2*w, breast, rng, [gate], start=-.5, **cut)
    for s in (-1., 1.):
        o = np.array([s*1.75, y1 if s > 0. else y1-1.6, -.4])
        stone.wall(mesh, o, -Y*s, -X*s, 1.6, 2.35, rng, cell=.1, wear=2.2)
    kit.flat(mesh, [[-w, y1-1.6, breast], [w, y1-1.6, breast], [w, y1, breast], [-w, y1, breast]],
             LIME*.8, 'flagstone')
    stone.battlement(mesh, (w-.9, y1), (-w+.9, y1), rng, Y, breast, breast=.85, merlon=.7, wide=1., gap=.6)
    for s in (-1., 1.):
        c = np.array([s*(w-.15), y1-.15, 0.])
        corbel(mesh, c, (.5, .72, .95), 2.6, .28, rng)
        drum(mesh, c, .9, 3.44, 5., rng)
        crown(mesh, c, .9, 5., .65, 5, rng)


def curtain(mesh, rng, line, ground, thick=1.2, low=(2.2, 2.8)):
    """The city wall along a line of points, from the bar outwards.

    ground(x, y) gives the height of the bank. low is where its stones begin,
    outside and inside."""
    line = np.asarray(line, float)
    rough = dict(course=(.14, .30), block=(.16, .52), spread=.13, joint=(.004, .012), bevel=.016, wear=2.)
    cell = .16
    if low[0] < 2.:
        rough, cell = dict(rough, course=(.26, .42), block=(.4, .95)), .4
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
        stone.wall(mesh, front, side, out, long, WALK, rng, start=low[0], cell=cell, **rough)
        stone.wall(mesh, hi-out*.5*thick, -side, -out, long, WALK, rng, start=low[1], cell=cell, **rough)
        stone.battlement(mesh, (lo+out*.5*thick)[:2], (hi+out*.5*thick)[:2], rng, out, WALK, thick=.38,
                         breast=.95, merlon=.8, wide=1.7, gap=.65, **rough)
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
