"""The great houses of the city besides the Minster: the castle with the king's
tower on its mound, the abbey of St Mary, the friars, the hospital of
St Leonard and the walls round all of them. docs/history/york.md says which of
this is known.

Local axes as in church.py: x runs along a building to its east end, y to the
left hand, z is up from its floor. A piece of a wall has its outside at +y."""
import numpy as np

import church
import gate
import ground as land
import kit
import roof
import stone
from church import X, Y, Church, windows
from kit import OAK, UP
from stone import LEAD, LIME, Opening

# where the water lies against the towers of the rivers, below the land beside them
WATERLINE = -9.
FAR = dict(course=(.30, .46), block=(.55, 1.15), cell=1.2)


def body(rng, tone=LIME):
    """A builder for what one sees over a wall."""
    return Church(rng, (.32, .50), (.6, 1.3), tone, .34, 4.)


def spire(c, middle, half, low, high, sides=8):
    a = np.pi/sides+np.arange(sides+1)*2*np.pi/sides
    p = np.asarray(middle, float)+half/np.cos(np.pi/sides)*np.stack([np.cos(a), np.sin(a)], 1)
    for q, r in zip(p[:-1], p[1:]):
        c.leaded([[*q, low], [*r, low], [*middle, high]], .6, True)


def friars(rng, long=44., wide=11., eaves=9.):
    """A church of preachers: a broad nave for the people of the town, a narrow
    choir for the brothers, and a slender steeple over the passage between."""
    c = body(rng)
    nave, walk = .54*long, 4.4
    h, k = .5*wide, .40*wide
    n = max(3, int(nave/5.))
    big = dict(ring=.3, reveal=.5)
    c.hall(0., nave, -h, h, eaves, windows(nave, n, 2.4, .95, 5.6, 3, **big), windows(nave, n, 3.6, .95, 5.8, 3, **big),
           west=[Opening(h, 4., 1.9, 7.2, 2., .4, .6, 'glass', 5), Opening(h, 0., 1.1, 2.1, 1.6, .36, .6, 'door')])
    a, b = nave+walk, long
    n = max(3, int((b-a)/4.6))
    c.hall(a, b, -k, k, eaves-.8, windows(b-a, n, 2.6, .7, 5.6, 2, **big), windows(b-a, n, 3.6, .7, 5.6, 2, **big),
           east=[Opening(k, 2.8, 1.7, 6.6, 2., .4, .6, 'glass', 5)])
    s = .5*walk
    m = nave+s
    for y in (-1., 1.):
        ends = ((nave, y*k), (a, y*k))
        c.wall(*(ends if y < 0. else ends[::-1]), eaves+4.4, [Opening(s, 0., .8, 1.9, 1.6, .3, .5, 'door')])
    for x, way in ((nave, 1), (a, -1)):
        c.wall((x, way*k), (x, -way*k), eaves+4.4, low=eaves-2.)
    for y in (-1., 1.):
        q = np.array([[nave, y*k, eaves+4.4], [a, y*k, eaves+4.4], [a, y*s, eaves+6.2], [nave, y*s, eaves+6.2]])
        c.leaded(q if y < 0. else q[[1, 0, 3, 2]], .6)
    angle = np.pi/8+np.arange(9)*np.pi/4
    ring = np.array([m, 0.])+s/np.cos(np.pi/8)*np.stack([np.cos(angle), np.sin(angle)], 1)
    side = np.linalg.norm(ring[1]-ring[0])
    for p, q in zip(ring[:-1], ring[1:]):
        c.wall(p, q, eaves+12., [Opening(.5*side, eaves+7.2, .46, eaves+9.6, 2., .2, .35, 'dark')], low=eaves+4.6)
    spire(c, (m, 0.), s+.12, eaves+12., eaves+21.)
    for y in (-1., 1.):
        for x in np.linspace(.4, nave-.4, max(3, int(nave/5.))+1):
            c.buttress(x, y*h, (0, y), .72*eaves, .6, .95)
        for x in np.linspace(a+.4, b-.4, max(3, int((b-a)/4.6))+1):
            c.buttress(x, y*k, (0, y), .66*eaves, .55, .9)
    return c


def lodging(rng, long=26., wide=7.4, eaves=5.6):
    """One side of a cloister: two storeys of stone under tiles."""
    c = body(rng)
    n = int(long/3.7)
    row = lambda skip: [Opening(2.+(i+.5)*(long-4.)/n, z, w, z+t, r, .18, .3, 'glass' if z > 2. else 'dark', g)
                        for i in range(n) for z, w, t, r, g in ((.9, .3, .7, 1.4, 1), (3.5, .42, .8, 1.6, 2)) if i != skip or z > 2.]
    c.hall(0., long, -.5*wide, .5*wide, eaves, row(n//2)+[Opening(2.+(n//2+.5)*(long-4.)/n, 0., .55, 1.5, 1.5, .22, .4, 'door')],
           row(-1), east=[Opening(.5*wide, 3.4, .6, 4.5, 1.7, .2, .35, 'glass', 2)])
    for x in np.linspace(.4, long-.4, n//2+1):
        c.buttress(x, -.5*wide, (0, -1), 3.9, .5, .6)
    # a chimney against its back
    m, y = c.mesh, .5*wide
    for z0, z1, s in ((-.6, eaves+1., .75), (eaves+1., eaves+.5*wide*np.tan(roof.PITCH)+1.3, .42)):
        for a, b in (((-s, 0.), (s, 0.)), ((s, 0.), (s, .8)), ((s, .8), (-s, .8)), ((-s, .8), (-s, 0.))):
            c.wall(np.array([.32*long, y])+a, np.array([.32*long, y])+b, z1, low=z0)
    kit.flat(m, [[.32*long-.42, y, z1], [.32*long+.42, y, z1], [.32*long+.42, y+.8, z1], [.32*long-.42, y+.8, z1]], [.03, .028, .025],
             'plain')
    return c


def infirmary(rng, long=46., nave=7.6, aisle=4.2):
    """The great hall of the sick: a broad nave with a row of beds in each
    aisle, over a vaulted undercroft."""
    c = body(rng)
    n, h = 9, .5*nave
    high, low = 9.6, 6.6
    for s in (-1., 1.):
        y = s*(h+aisle)
        holes = windows(long, n, 3.7, .62, 5.1, 2)+[Opening(1.2+(i+.5)*(long-2.4)/n, .7, .34, 1.3, 1., .2, .4, 'dark') for i in range(n)]
        ends = ((0., y), (long, y))
        c.wall(*(ends if s < 0. else ends[::-1]), low, holes)
        ends = ((0., s*h), (long, s*h))
        c.wall(*(ends if s < 0. else ends[::-1]), high, windows(long, n, 8.45, .34, 8.9, 1), low=6.)
        q = np.array([[0., y+s*.2, low], [long, y+s*.2, low], [long, s*h, 8.2], [0., s*h, 8.2]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]])
        q = np.array([[0., s*(h+.2), high+.05], [long, s*(h+.2), high+.05], [long, 0., high+2.8], [0., 0., high+2.8]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]])
        for i in range(n+1):
            c.buttress(1.2+i*(long-2.4)/n, y, (0, s), 5.4, .6, .9)
    w = h+aisle
    for x, way in ((0., 1.), (long, -1.)):
        c.wall((x, way*w), (x, -way*w), high+2.8,
               [Opening(w, 4.2, 1.7, 7.2, 2., .36, .5, 'glass', 5), Opening(w, 0., .9, 1.9, 1.4, .3, .5, 'door')],
               top=lambda s: np.where(abs(s-w) < h, high+2.8-abs(s-w)*2.8/h, 8.2-(abs(s-w)-h)*1.6/aisle))
    return c


def abbey(rng, long=108.):
    """The abbey church of 1271 to 1294, x from its west front."""
    c = Church(rng, (.42, .62), (.8, 1.7), LIME*1.06, .42, 4.)
    big = dict(ring=.45, reveal=.8)
    h, w, low, high, peak = 5.4, 11.4, 9.2, 19.5, 26.
    x0, x1 = 50., 61.                 # the crossing
    for a, b in ((0., x0), (x1, long)):
        n = int(round((b-a)/6.2))
        for s in (-1., 1.):
            for y, top, foot, sill, half, spring, lights in ((s*w, low, -.8, 2.8, 1.35, 5.8, 2), (s*h, high, 8., 12.4, 1.5, 15.8, 3)):
                ends = ((a, y), (b, y))
                c.wall(*(ends if s < 0. else ends[::-1]), top, windows(b-a, n, sill, half, spring, lights, 2., 0., **big), low=foot)
            q = np.array([[a, s*(w+.1), low], [b, s*(w+.1), low], [b, s*h, 11.8], [a, s*h, 11.8]])
            c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .7)
            q = np.array([[a, s*(h+.2), high], [b, s*(h+.2), high], [b, 0., peak], [a, 0., peak]])
            c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .7)
            for i in range(n+1):
                x = a+(b-a)*i/n
                c.buttress(x, s*w, (0, s), 8., 1.1, 1.7)
                church.pinnacle(c, x, s*(w+1.), 8., 13.5, 1.)
    for x, way in ((0., 1.), (long, -1.)):
        c.wall((x, way*w), (x, -way*w), peak, [Opening(w, 7.6, 2.7, 13.5, 2., .5, .9, 'glass', 5), Opening(w, 0., 1.4, 2.9, 1.7, .6, .9, 'door'),
                                               Opening(w-8.2, 3., .9, 5.6, 2., .36, .6, 'glass', 2),
                                               Opening(w+8.2, 3., .9, 5.6, 2., .36, .6, 'glass', 2)],
               top=lambda s: np.where(abs(s-w) < h, peak-abs(s-w)*(peak-high)/h, 11.8-(abs(s-w)-h)*.43))
        for s in (-1., 1.):
            church.pinnacle(c, x+way*.6, s*h, 11., 27., 1.8)
            church.pinnacle(c, x+way*.6, s*w, -.5, 15., 1.8)
    for s in (-1., 1.):
        y0, y1 = h, 25.
        for x, e in ((x1, 1.), (x0, -1.)):
            a, b = (x, s*y0), (x, s*y1)
            c.wall(*((a, b) if s*e > 0. else (b, a)), high, windows(y1-y0, 4, 10.6, .95, 15.4, 2, 2., .6, **big)
                   + windows(y1-y0, 4, 2.8, .95, 6., 2, 2., .6, **big))
            q = np.array([[x+e*.2, s*y0, high], [x+e*.2, s*y1, high], [.5*(x0+x1), s*y1, peak], [.5*(x0+x1), s*y0, peak]])
            c.leaded(q if s*e > 0. else q[[1, 0, 3, 2]], .7)
            church.pinnacle(c, x, s*y1, 14., 27., 1.8)
        ends = ((x0, s*y1), (x1, s*y1))
        half = .5*(x1-x0)
        c.wall(*(ends if s < 0. else ends[::-1]), peak, [Opening(half, 8.4, 2.4, 14.4, 2., .5, .9, 'glass', 5)],
               top=lambda t: peak-abs(t-half)*(peak-high)/half)
    m, t = np.array([.5*(x0+x1), 0.]), 5.7
    for a, b in (((-t, -t), (t, -t)), ((t, -t), (t, t)), ((t, t), (-t, t)), ((-t, t), (-t, -t))):
        c.wall(m+a, m+b, 35., [Opening(t+q*2.7, 28., .8, 31.4, 2., .4, .7, 'dark') for q in (-1, 1)], low=20.)
        church.pinnacle(c, *(m+a), 33., 40., 1.3)
    spire(c, m, t-.5, 35., 57.)
    return c


def keep(rng):
    """The king's tower: four round lobes that grow into each other, and a
    porch with a chapel between two of them. y points to its porch. One lobe
    sank and split about 1358 and was mended in the years after it."""
    mesh = kit.Mesh()
    reach, r, high = 5.75, 6.3, 10.2
    lobes = [np.array([reach*np.cos(a), reach*np.sin(a), 0.]) for a in np.pi/4+np.arange(4)*np.pi/2]
    for i, c in enumerate(lobes):
        a = np.pi/4+i*np.pi/2
        new = i == 0
        gate.drum(mesh, c, r, -1.4, high, rng, LIME*(1.16 if new else .96), **FAR)
        gate.crown(mesh, c, r, high, 1.5, 17, rng, .7, [(o, r-.2) for o in lobes if o is not c])
        # stepped foot
        gate.drum(mesh, c, r+.35, -1.6, .9, rng, LIME*(1.1 if new else .92), **FAR)
        for z, much in ((3., 3), (7.2, 3)):
            for k in range(much):
                b = a+(k-.5*(much-1))*.75
                out = np.array([np.cos(b), np.sin(b), 0.])
                kit.boxes(mesh, [c+out*(r+.01)+UP*z, c+out*(r+.012)+UP*z], [[.07, .02, .75], [.26, .02, .07]], [.02, .019, .017], rng,
                          np.stack([np.cross(UP, out), out, UP], 1), .002, 'plain')
    for i in range(1, 4):
        # a turret on corbels where two lobes meet
        a = np.pi/2+i*np.pi/2
        c = np.array([np.cos(a), np.sin(a), 0.])*(reach*1.414+.9)
        gate.drum(mesh, c, 1.35, 4.6, high+1.2, rng, **FAR)
        gate.corbel(mesh, c, (.6, .95, 1.32), 3.4, .42, rng)
        gate.crown(mesh, c, 1.35, high+1.2, .9, 6, rng, .3)
    # the porch, 6.4 m wide
    o, w = reach*np.sqrt(.5)+3.2, 3.2
    front = o+4.4
    cut = dict(start=-1.4, course=(.3, .44), block=(.5, 1.), cell=1.2)
    stone.pierced(mesh, np.array([w, front, 0.]), -X, Y, 2*w, high-.4, rng,
                  [Opening(w, 0., 1.05, 2.3, 1.5, .4, .8, 'door'), Opening(w, 5.6, .55, 7.2, 1.8, .24, .4, 'glass', 2),
                   Opening(w-1.9, 5.6, .32, 7.1, 1.8, .2, .4, 'dark'), Opening(w+1.9, 5.6, .32, 7.1, 1.8, .2, .4, 'dark')], **cut)
    for s in (-1., 1.):
        a = np.array([s*w, front if s > 0. else 0., 0.])
        stone.wall(mesh, np.array([s*w, 0. if s > 0. else front, 0.]), Y*s, X*s, front, high-.4, rng, **cut)
        stone.battlement(mesh, (s*w, front-1.5), (s*w, front), rng, X*s, high-.4, thick=.5, breast=.8, merlon=.7, wide=1.2, gap=.7,
                         course=(.3, .44), cell=1.2)
        del a
    stone.battlement(mesh, (-w, front), (w, front), rng, Y, high-.4, thick=.5, breast=.8, merlon=.7, wide=1.2, gap=.7,
                     course=(.3, .44), cell=1.2)
    s = np.array([[-1., -1.], [1., -1.], [1., 1.], [-1., 1.]])*8.2
    kit.flat(mesh, np.column_stack([s, np.full(4, high-.1)]), LEAD, 'slate')
    kit.flat(mesh, [[-w, 2., high-.45], [w, 2., high-.45], [w, front, high-.45], [-w, front, high-.45]], LEAD, 'slate')
    return mesh


def stair(rng, run, rise):
    """Steps of oak and earth up a mound, from the origin along +y."""
    mesh = kit.Mesh()
    n = int(round(1.5*rise/.19))
    t = (np.arange(n)+.5)/n
    lies = lambda t: rise*t*t*(3.-2.*t)
    p = np.stack([0.*t, run*t, lies(t)], 1)
    kit.beams(mesh, p-[1.1, 0., 0.], p+[1.1, 0., 0.], .22, .2, kit.paint(OAK*.8, rng, n, .12, .02), rng, cuts=3, edge=.012, up=UP)
    for s in (-1.2, 1.2):
        k = np.linspace(0., 1., 13)
        q = np.stack([0.*k+s, run*k, lies(k)], 1)
        kit.beams(mesh, q-UP*.5, q+UP*1.05, .1, .1, kit.paint(OAK*.75, rng, 13, .1, .02), rng, cuts=3, edge=.008)
        kit.beams(mesh, q[:-1]+UP*.95, q[1:]+UP*.95, .08, .07, OAK*.75, rng, cuts=2, edge=.008)
    return mesh


def high_wall(rng, long, high, thick, parapet=True):
    """A piece of a wall with a walk behind its battlement."""
    mesh = kit.Mesh()
    a, b = np.array([.5*long, 0., 0.]), np.array([-.5*long, 0., 0.])
    cut = dict(course=(.2, .36), block=(.3, .8), cell=.5, spread=.12, joint=(.004, .010))
    more = np.array([.03, 0., 0.])
    stone.wall(mesh, a+more+Y*.5*thick, -X, Y, long+.06, high, rng, start=-1.2, **cut)
    stone.wall(mesh, b-more-Y*.5*thick, X, -Y, long+.06, high, rng, start=-1.2, **cut)
    if parapet:
        stone.battlement(mesh, (a+Y*.5*thick)[:2], (b+Y*.5*thick)[:2], rng, Y, high, thick=.4, breast=.9, merlon=.8, wide=1.6, gap=.7,
                         **{k: v for k, v in cut.items()})
        kit.flat(mesh, [[-.5*long, -.5*thick, high], [.5*long, -.5*thick, high], [.5*long, .5*thick, high], [-.5*long, .5*thick, high]],
                 LIME*.75, 'flagstone')
    else:
        stone.coping(mesh, b-more+UP*high, a+more+UP*high, thick+.16, .16, rng)
    return mesh


def corner(rng, high, thick, parapet=True):
    """What fills the outside where two pieces of a wall meet at an angle."""
    mesh = kit.Mesh()
    radius = .5*thick+.004
    gate.drum(mesh, np.zeros(3), radius, -1.2, high+(1.7 if parapet else .06), rng, course=(.2, .36), block=(.25, .5), cell=.3)
    a = np.linspace(0., 2.*np.pi, 17)
    top = high+(1.7 if parapet else .16)
    ring = np.stack([(radius+.06)*np.cos(a), (radius+.06)*np.sin(a), np.full(17, top)], 1)
    for p, q in zip(ring[:-1], ring[1:]):
        kit.flat(mesh, [p, q, [0., 0., top+.12]], LIME*.85, 'flagstone')
        kit.flat(mesh, [p-UP*.14, q-UP*.14, q, p], LIME*.9, 'limestone')
    return mesh


def pier(rng, high, thick):
    """A square pillar round the open end of a wall, which goes on along x."""
    mesh = kit.Mesh()
    a, b, top = .45, .5*thick+.09, high+1.75
    cut = dict(start=-1.2, course=(.2, .36), block=(.25, .55), cell=.3)
    for o, u, n, long in (((a, b), -gate.X, gate.Y, 2.*a), ((-a, b), -gate.Y, -gate.X, 2.*b), ((-a, -b), gate.X, -gate.Y, 2.*a), ((a, -b), gate.Y, gate.X, 2.*b)):
        stone.wall(mesh, np.array([*o, 0.]), u, n, long, top, rng, **cut)
    c = [np.array([s*(a+.07), t*(b+.07), top]) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    for p, q in zip(c, c[1:]+c[:1]):
        kit.flat(mesh, [p, q, [0., 0., top+.34]], LIME*.85, 'flagstone')
        kit.flat(mesh, [p-UP*.14, q-UP*.14, q, p], LIME*.9, 'limestone')
    kit.flat(mesh, [p-UP*.14 for p in c[::-1]], LIME*.7, 'limestone')
    return mesh


def round_tower(rng, radius, high, merlons=11, low=-1.6):
    mesh = kit.Mesh()
    if low < -1.6:
        # its foot, of larger stones
        gate.drum(mesh, np.zeros(3), radius+.03, low, -1.6, rng, course=(.5, .75), block=(.9, 1.6), cell=1.2)
    gate.drum(mesh, np.zeros(3), radius, -1.6, high, rng, course=(.22, .38), block=(.35, .85), cell=.6)
    gate.crown(mesh, np.zeros(3), radius, high, 1.05, merlons, rng, .45)
    for k in range(4):
        a = np.pi/2+(k-1.5)*.7
        out = np.array([np.cos(a), np.sin(a), 0.])
        for z in (.38*high, .74*high):
            kit.boxes(mesh, [out*(radius+.01)+UP*z], [[.05, .02, .6]], [.02, .019, .017], rng,
                      np.stack([np.cross(UP, out), out, UP], 1), .002, 'plain')
    return mesh


def two_towers(rng, half=5.8, radius=3.9, high=11.5):
    """The gate of the castle, open by day, between two round towers."""
    mesh = kit.Mesh()
    for s in (-1., 1.):
        c = np.array([s*half, .6, 0.])
        gate.drum(mesh, c, radius, -1.6, high, rng, course=(.22, .38), block=(.35, .85), cell=.6)
        gate.crown(mesh, c, radius, high, 1.05, 10, rng, .45)
        for z in (3.6, 8.2):
            kit.boxes(mesh, [c+Y*(radius+.01)+UP*z], [[.05, .02, .6]], [.02, .019, .017], rng, bevel=.002, kind='plain')
    w = half-1.
    cut = dict(start=-1.2, course=(.22, .38), block=(.35, .85), cell=.6)
    stone.pierced(mesh, np.array([w, 1.6, 0.]), -X, Y, 2*w, high-1.2, rng,
                  [Opening(w, -.3, 1.8, 2.6, 1.4, .5, 2.05), Opening(w, 6.2, .5, 7.5, 1.7, .22, .4, 'glass', 2)], 2, **cut)
    stone.pierced(mesh, np.array([-w, -2.4, 0.]), X, -Y, 2*w, high-1.2, rng, [Opening(w, -.3, 1.8, 2.6, 1.4, .5, 2.05)], 1, **cut)
    stone.battlement(mesh, (w, 1.6), (-w, 1.6), rng, Y, high-1.2, thick=.45, breast=.8, merlon=.8, wide=1.3, gap=.7, course=(.22, .38),
                     cell=.6)
    kit.flat(mesh, [[-w, -2.4, high-1.25], [w, -2.4, high-1.25], [w, 1.6, high-1.25], [-w, 1.6, high-1.25]], LEAD, 'slate')
    return mesh


def gatehouse(rng):
    """The gate of a precinct, with a room over it. y points to the street."""
    c = Church(rng, (.2, .34), (.3, .75), cell=.5)
    c.hall(-3.3, 3.3, -2.6, 2.6, 5.2, [Opening(3.3, -.3, 1.4, 2.4, 1.5, .4, .7, 'door')],
           [Opening(3.3, -.3, 1.4, 2.2, 1.5, .4, .9, 'door'), Opening(3.3-2.2, -.3, .48, 1.5, 1.5, .22, .6, 'door'),
            Opening(3.3, 3.75, .5, 4.35, 1.5, .2, .35, 'glass', 2)])
    for x in (-3.1, 3.1):
        c.buttress(x, 2.6, (0, 1), 3.9, .6, .6)
    return c


# The walls of the castle with the sun, the place of the king's tower and the
# way its porch looks.
BAILEY = [(-62, -763), (-20, -753), (1, -800), (4, -893), (-55, -899), (-140, -873), (-152, -806), (-124, -778)]
KEEP, PORCH = (-93., -771.), (.55, -.83)
ABBEY = [(-797, -190), (-764, -115), (-717, -63), (-667, -12), (-626, 33), (-573, 98), (-566, 100), (-529, 67), (-494, 41), (-464, 17),
         (-450, 7)]

# What stands in the closes: the kind, the middle and the way to its east end.
def cloister(p, d):
    """A friars' church and to the right of it three houses round a court."""
    p, d = np.array(p, float), np.array(d)/np.hypot(*d)
    right = np.array([d[1], -d[0]])
    return (('friars', tuple(p), tuple(d)), ('lodging', tuple(p+right*29.), tuple(d)),
            ('lodging', tuple(p+right*19.6-d*16.8), tuple(right)), ('lodging', tuple(p+right*19.6+d*16.8), tuple(-right)))


STAND = (
    *cloister((-201, -704), (.95, .30)), *cloister((72, -434), (.99, -.10)), *cloister((-706, -468), (.80, .60)),
    ('friars', (-468, -309), (.80, -.60)), ('lodging', (-760, -560), (.62, .78)),
    ('lodging', (-478, -331), (.80, -.60)), ('lodging', (-492, -290), (.60, .80)),
    ('lodging', (-700, -722), (.94, .34)), ('lodging', (-676, -748), (.94, .34)), ('lodging', (-660, -722), (.34, -.94)),
    ('infirmary', (-478, -158), (.60, .80)), ('lodging', (-446, -196), (.80, -.60)), ('lodging', (-436, -110), (.60, .80)),
    ('lodging', (-468, -88), (.60, .80)), ('parish', (-452, -140), (.80, -.60)),
    ('lodging', (-20, -842), (.03, -1.)), ('infirmary', (-86, -864), (.95, -.30)), ('lodging', (-133, -838), (.10, -1.)),
    ('parish', (-72, -828), (.95, -.30)),
    ('lodging', (-640, -10), (.70, .71)), ('lodging', (-655, -118), (.86, .51)), ('lodging', (-630, -130), (.86, .51)),
)
CLOSED = ('Franciscans', 'Carmelites', 'Dominicans', 'Augustinians', 'Hospital', 'Holy Trinity')


def build(city):
    """Set them all up."""
    g = city.ground
    title = lambda *q: ' '.join(map(str, q))
    turn = lambda d: float(np.arctan2(d[1], d[0]))

    def level(p, d, long, wide):
        s, t = np.meshgrid(np.linspace(-.5, .5, 7)*long, np.linspace(-.5, .5, 3)*wide)
        q = np.asarray(p, float)+s.reshape(-1, 1)*d+t.reshape(-1, 1)*np.array([-d[1], d[0]])
        z = g.fields(*q.T)
        return float(.3*z.mean()+.7*z.max())

    def stand(name, make, long, wide, p, d):
        """A building by its middle. Each has two forms of the same kind."""
        d = np.asarray(d, float)/np.hypot(*d)
        k = city.set.setdefault(name, []).__len__() % 2
        city.set[name].append(p)
        key = title(name.capitalize(), k)
        if key not in city.lithe:
            with stone.Coarser(1.5):
                city.lithe[key] = make(city.own(key))
        c = city.lithe[key]
        west = np.asarray(p, float)-d*.5*long
        z = level(p, d, long, wide)+.05
        city.prototype(key, lambda: city.settled(c.mesh)).append([*west, z, turn(d), 1., 0., 0.])
        city.roofed(c.tiles, (*west, z), d, c.look, True)
        city.footprints.append((*p, d[0], d[1], .5*long+.5, .5*wide+.8))
        city.taken.append(land.rectangle(p, d, (.5*long+.5, .5*wide+.75)))

    kinds = dict(friars=(friars, 44., 11.), lodging=(lodging, 26., 7.4), infirmary=(infirmary, 46., 16.),
                 parish=(lambda rng: church.parish(rng, 20., 7.2, 0.), 20., 7.2))
    for name, p, d in STAND:
        stand(name, *kinds[name], p, d)
    stand('abbey', abbey, 108., 23., (-615., -62.), (.858, .513))

    def line(points, name, long, make, skip=(), kinds=4):
        """Copies of a piece of wall along a line that has its outside on the
        left."""
        for a, b in zip(points[:-1], points[1:]):
            a, b = np.array(a, float), np.array(b, float)
            far = np.linalg.norm(b-a)
            n = max(1, int(round(far/long)))
            d, size = (b-a)/far, far/n/long
            z = g.fields(*(a+d*np.linspace(0., far, n+1)[:, None]).T)
            for j in range(n):
                p = a+d*(j+.5)*far/n
                if any(np.hypot(*(p-q)) < r for q, r in skip) or g.away(*p) < .6:
                    continue
                k = (j+int(abs(a[0]))) % kinds
                key = title(name, k)
                city.prototype(key, lambda: city.settled(make(city.own(key)))).append(
                    [*p, .5*(z[j]+z[j+1]), turn(d), size, *(d*(z[j+1]-z[j])/(size*long))])

    def corners(points, name, high, thick, parapet=True, closed=False, towers=()):
        points = [np.array(q, float) for q in points]
        rows = zip(points[-2:-1]+points[:-1] if closed else points[:-2], points[:-1] if closed else points[1:-1], points[1:] if closed else points[2:])
        for a, b, c in rows:
            d, e = (b-a)/np.hypot(*(b-a)), (c-b)/np.hypot(*(c-b))
            if d@e > .9995 or any(np.hypot(*(b-q)) < 1. for q in towers) or g.away(*b) < .6:
                continue
            k = f'{name} corner'
            one(k, lambda rng: corner(rng, high, thick, parapet), b, d)

    def one(name, make, p, d, up=0., size=1., floor=0.):
        p = np.asarray(p, float)
        city.prototype(name, lambda: city.settled(make(city.own(name)), floor)).append(
            [*p, float(g.fields(*p[:, None])[0])+up, turn(np.asarray(d, float)), size, 0., 0.])

    # the castle
    out = np.array(PORCH)/np.hypot(*PORCH)
    d = np.array([out[1], -out[0]])
    one('King\'s tower', keep, KEEP, d)
    foot = np.array(KEEP)+out*29.2
    z = [float(g.fields(*q[:, None])[0]) for q in (foot, np.array(KEEP)+out*14.6)]
    one('Stair of the mound', lambda rng: stair(rng, 14.6, z[1]-z[0]), foot, -d, .05)
    gate_at = .5*(np.array(BAILEY[0])+BAILEY[1])
    d = np.array(BAILEY[1], float)-BAILEY[0]
    one('Castle gate', two_towers, gate_at, d/np.hypot(*d))
    # its ends climb the mound
    line([(-79.5, -767.5), *BAILEY, (-106.5, -774.)], 'Castle wall', 8., lambda rng: high_wall(rng, 8., 7.4, 1.7), [(gate_at, 7.)])
    for p, q, r in zip(BAILEY[:-2], BAILEY[1:-1], BAILEY[2:]):
        d = (np.array(r, float)-q)/np.hypot(*(np.array(r)-q))+(np.array(q, float)-p)/np.hypot(*(np.array(q)-p))
        one('Castle tower', lambda rng: round_tower(rng, 4.2, 10.4), q, d)
    corners([(-79.5, -767.5), *BAILEY, (-106.5, -774.)], 'Castle wall', 7.4, 1.7, towers=BAILEY[1:-1])
    # the abbey
    corners(ABBEY, 'Abbey wall', 4.1, 1.1, towers=ABBEY[2:-4])
    line(ABBEY, 'Abbey wall', 6., lambda rng: high_wall(rng, 6., 4.1, 1.1))
    for p, q in ((ABBEY[0], ABBEY[1]), (ABBEY[-1], ABBEY[-2])):
        # and what closes it where it ends
        one('Abbey wall end', lambda rng: pier(rng, 4.1, 1.1), p, np.subtract(q, p)/np.hypot(*np.subtract(q, p)))
    for q in ABBEY[2:-4]+[(-511, 54), (-479, 29)]:
        one('Abbey tower', lambda rng: round_tower(rng, 2.7, 6.6, 8), q, (-1., -1.))
    # the towers on both banks from which a chain closed the river, with their feet in it
    from town import CLOSES, END_TOWERS, RIVER_TOWERS
    for p in RIVER_TOWERS:
        one('River tower', lambda rng: round_tower(rng, 4.4, 9.6, low=WATERLINE-2.), p, (.8, .6), floor=WATERLINE)
    # and smaller ones like them where a wall ends
    for p in END_TOWERS:
        one('River tower', None, p, (.8, .6), .7, .74)
    # the other precincts
    spots = np.array([q[:2] for q in city.footprints])
    half = np.array([q[5] for q in city.footprints])
    for name in CLOSED:
        q = np.array(CLOSES[name], float)
        area = np.sum(q[:, 0]*np.roll(q[:, 1], -1)-np.roll(q[:, 0], -1)*q[:, 1])
        q = q if area < 0. else q[::-1]          # with the sun
        q = np.concatenate([q, q[:1]])
        best = None
        for a, b in zip(q[:-1], q[1:]):
            far = np.linalg.norm(b-a)
            for s in np.arange(5., far-5., 1.5):
                p = a+(b-a)*s/far
                near = float(g.away(*p))+2.*max(0., 4.6-float((np.hypot(*(spots-p).T)-half).min()))
                if best is None or near < best[0]:
                    best = near, p, (b-a)/far
        _, p, d = best
        city.gates[name] = [p]
        key = 'Precinct gate'
        if key not in city.lithe:
            city.lithe[key] = gatehouse(city.own(key))
        c = city.lithe[key]
        z = level(p, d, 7., 5.)
        city.prototype(key, lambda: city.settled(c.mesh)).append([*p, z, turn(d), 1., 0., 0.])
        city.roofed(c.tiles, (*p, z), d, c.look, True)
        print(name, 'gate', p.round(1), 'to the street', round(best[0], 1))
        line(q, 'Precinct wall', 5., lambda rng: high_wall(rng, 5., 2.7, .55, False), [(p, 3.4)])
        corners(q, 'Precinct wall', 2.7, .55, False, True)
