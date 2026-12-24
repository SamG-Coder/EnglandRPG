"""Parish churches and the Minster.

Local axes: x runs along the church to the altar, y to its left hand, z is up
from the floor. The altar end is called east, wherever it really points."""
import numpy as np

import house
import kit
import stone
from house import OAK, PITCH
from kit import UP
from stone import LEAD, LIME, Opening

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
HEMP = np.array([.27, .215, .135])


class Church:
    def __init__(self, rng, course=(.18, .34), block=(.26, .66), tone=LIME, quarry=.15, cell=.2):
        self.mesh, self.rng, self.tiles = kit.Mesh(), rng, []
        self.cut = dict(course=course, block=block, tone=tone, cell=cell, spread=.15, joint=(.005, .011))
        self.quarry = quarry

    def wall(self, a, b, high, holes=(), low=-.8, top=None, orders=1):
        """A wall seen from its right hand side going from a to b, reversed:
        the outside lies to the right of the way from a to b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = np.append(b-a, 0.)
        length = np.linalg.norm(d)
        d = d/length
        out = np.cross(d, UP)
        stone.pierced(self.mesh, np.append(a, 0.), d, out, length, high, self.rng, list(holes), orders,
                      start=low, top=top, **self.cut)

    def tiled(self, x0, x1, mid, half, eaves):
        """A steep roof of clay tiles along x."""
        t = np.tan(PITCH)
        over = .18
        courses = int(np.ceil((half+over)/np.cos(PITCH)/house.GAUGE))
        run = courses*house.GAUGE*np.cos(PITCH)
        low = eaves-over*t+.12
        ridge = low+run*t
        a, b = x0-.05, x1+.05
        for s in (1., -1.):
            y = mid-s*run
            q = np.array([[a, y, low], [b, y, low], [b, mid, ridge], [a, mid, ridge]])
            if s < 0.:
                q = q[::-1]
            kit.flat(self.mesh, q-UP*.012, [.16, .12, .085], 'timber')
            kit.flat(self.mesh, q[::-1]-UP*.08, OAK*.8, 'timber')
            x, left = a, b-a
            for count in (6, 3, 1):
                size = count*house.TILE
                while left > size-.03:
                    self.tiles.append((count, courses, x if s > 0. else x+size, y, low,
                                       0. if s > 0. else np.pi))
                    x += size
                    left -= size
        house.crest(self.mesh, a, b, mid, ridge, self.rng, .8)
        return ridge

    def leaded(self, corners, every=.62, hips=False):
        """Cast sheets of lead between rolls that run down the slope. Corners:
        low, low, high, high, or low, low, high for the side of a spire. The
        sheets are as long as two men could lift, and each laps over the next
        one down."""
        rng, c = self.rng, np.asarray(corners, float)
        u = c[1]-c[0]
        long = np.linalg.norm(u)
        u = u/long
        n = kit.unit(np.cross(u, c[-1]-c[0]))
        v = np.cross(n, u)
        s, t = (c-c[0])@u, (c-c[0])@v
        k = max(2, int(round(long/every)))
        edge = np.linspace(0., long, k+1)
        outline = ([0., *s[:1:-1], long], [0., *t[:1:-1], 0.])
        outline[0][0], outline[0][-1] = -1e-6, long+1e-6

        def high(at):
            return np.interp(at, *outline)

        def on(at, up, off):
            return c[0]+at[..., None]*u+up[..., None]*v+off[..., None]*n

        reach = rng.uniform(1.9, 2.5)
        rows = int(np.ceil(t.max()/reach))+1
        i, j = np.meshgrid(np.arange(k), np.arange(rows), indexing='ij')
        i, j = i.ravel(), j.ravel()
        lo = np.maximum((j-.5*(i % 2))*reach+rng.normal(0., .03, len(i)), 0.)
        hi = (j+1-.5*(i % 2))*reach+.10
        some = np.maximum(high(edge[i]), high(edge[i+1])) > lo+.02
        i, lo, hi = i[some], lo[some], hi[some]
        across, up = np.array([0., .15, .5, .85, 1.]), np.array([0., .06, .5, 1.])
        at = edge[i][:, None, None]+(edge[i+1]-edge[i])[:, None, None]*across[None, None]
        w = np.minimum(lo[:, None, None]+(hi-lo)[:, None, None]*up[None, :, None], high(at))
        at = np.broadcast_to(at, w.shape)
        sag = rng.normal(0., .006, len(i))[:, None, None]*np.sin(np.pi*across)*np.sin(np.pi*np.minimum(up+.1, 1.))[:, None]
        off = .003+.013*(1.-up)[None, :, None]+sag
        # a pale bloom with darker runs from the laps and beside the rolls
        tone = (kit.paint(LEAD, rng, k, .06, .02)[i]*np.exp(rng.normal(0., .045, (len(i), 1))))[:, None, None]
        old = np.array([.84, 1., 1.05, .99])[None, :, None, None]*np.array([.34, 1., 1.05, 1., .34])[:, None]
        q = np.arange(3)[:, None]*5+np.arange(4)
        q = q.ravel()
        quad = np.concatenate([np.stack([q, q+1, q+6], 1), np.stack([q, q+6, q+5], 1)])
        tone = np.broadcast_to(tone*old*np.exp(rng.normal(0., .05, w.shape))[..., None], (*w.shape, 3))
        self.mesh.add(on(at, w, off), np.broadcast_to(n, (*w.shape, 3)), np.stack([at, w], -1), tone, 'plain',
                      quad[None]+np.arange(len(i))[:, None, None]*20, .52)
        e = edge[1:-1] if hips else edge
        top = high(e)
        e, top = e[top > .15], top[top > .15]
        zero = np.zeros(len(e))
        kit.rods(self.mesh, on(e, zero, zero+.016), on(e, top, zero+.016), .037,
                 kit.paint(LEAD*1.25, rng, len(e), .08, .02), 'plain', 8, .5)
        if hips:
            for a, b in ((c[0], c[2]), (c[1], c[2])):
                kit.rods(self.mesh, [a+n*.01], [b+n*.01], .055, LEAD*1.05, 'plain', 8, .5)

    def buttress(self, x, y, side, high, wide=.55, deep=.75, low=-.8):
        """side is the way it stands out: (0, 1) and so on."""
        out = np.append(np.asarray(side, float), 0.)
        d = np.cross(UP, out)
        foot = np.array([x, y, 0.])
        for k, (part, reach) in enumerate(((1., .62), (.62, 1.))):
            h = high*part
            lo = low if k else high*.62
            o = foot-d*.5*wide+out*deep*reach
            args = dict(start=lo, **self.cut)
            stone.wall(self.mesh, o, d, out, wide, h, self.rng, **args)
            stone.wall(self.mesh, foot-d*.5*wide, out, -d, deep*reach, h, self.rng, **args)
            stone.wall(self.mesh, o+d*wide, -out, d, deep*reach, h, self.rng, **args)
            back = out*(deep*(reach-.62) if k else deep*reach)
            q = [o+UP*h, o+d*wide+UP*h, o+d*wide-back+UP*(h+.75*np.linalg.norm(back)),
                 o-back+UP*(h+.75*np.linalg.norm(back))]
            kit.flat(self.mesh, q, self.cut['tone']*.92, 'limestone')
            for s, tri in ((-1., [q[0], q[3], q[3]*[1., 1., 0.]+UP*h]),
                           (1., [q[1], q[2]*[1., 1., 0.]+UP*h, q[2]])):
                kit.flat(self.mesh, tri, self.cut['tone'], 'limestone')

    def hall(self, x0, x1, y0, y1, eaves, south=(), north=(), east=(), west=(), roof='tile',
             ends=(True, True)):
        """Four walls with gables and a roof."""
        mid, half = .5*(y0+y1), .5*(y1-y0)
        t = np.tan(PITCH) if roof == 'tile' else .55

        # Where a coping lies on it, the gable stands above the roof.
        up, more = (t+(.37-t*.1)/(half+.1), .37) if roof == 'tile' else (t, 0.)

        def gable(s):
            return eaves+half*t+more-up*abs(s-half)

        self.wall((x0, y0), (x1, y0), eaves, south)
        self.wall((x1, y1), (x0, y1), eaves, north)
        peak = eaves+half*t
        if ends[1]:
            self.wall((x1, y0), (x1, y1), peak+more, east, top=gable)
        if ends[0]:
            self.wall((x0, y1), (x0, y0), peak+more, west, top=gable)
        if roof == 'tile':
            self.tiled(x0+.15, x1-.15, mid, half, eaves)
        else:
            z = eaves+.05
            for s in (1., -1.):
                q = np.array([[x0, mid-s*(half+.15), z], [x1, mid-s*(half+.15), z], [x1, mid, peak+.12],
                              [x0, mid, peak+.12]])
                self.leaded(q if s > 0. else q[[1, 0, 3, 2]])
        for x, on in ((x0, ends[0]), (x1, ends[1])):
            if on and roof == 'tile':
                for s in (1., -1.):
                    a = (x+(.15 if x == x0 else -.15), mid-s*(half+.1), eaves+.05)
                    b = (x+(.15 if x == x0 else -.15), mid, peak+.42)
                    stone.coping(self.mesh, a, b, .38, .13, self.rng, self.cut['tone'], .55)
        return peak


def windows(length, count, sill, half, spring, lights=2, rise=2., margin=1.2, **more):
    """Evenly spaced windows on a wall of some length."""
    step = (length-2*margin)/count
    return [Opening(margin+(i+.5)*step, sill, half, spring, rise, more.get('ring', .2),
                    more.get('reveal', .35), 'glass', lights) for i in range(count)]


def holy_trinity(rng):
    """Holy Trinity, Goodramgate, in 1368: a nave and chancel of two bays each,
    a chapel to the south east and the south aisle of about 1340. The tower
    and the north aisle are of the next century."""
    c = Church(rng)
    nave, all_ = 10.4, 22.5
    y0, y1 = -3.1, 3.1
    c.hall(0., all_, y0, y1, 5.4,
           north=windows(all_, 5, 1.7, .5, 3.1, 2),
           east=[Opening(3.1, 1.6, 1.45, 3.7, 2., .28, .4, 'glass', 4)],
           west=[Opening(3.1, 2.3, .75, 3.9, 2., .24, .4, 'glass', 2),
                 Opening(3.1, 0., .6, 1.25, 1.35, .22, .5, 'door')])
    wide = 3.6
    south = windows(all_-6.6, 4, 1.3, .62, 2.1, 2)
    south[1] = Opening(south[1].at, 0., .6, 1.45, 1.35, .24, .5, 'door')
    c.wall((0., y0-wide), (all_-6.6, y0-wide), 3.3, south)

    def lean(s):
        return 3.3+(5.1-3.3)*s/wide

    c.wall((0., y0), (0., y0-wide), 5.1, [Opening(1.9, 1.4, .5, 2.3, 2., .2, .35, 'glass', 2)],
           top=lambda s: lean(wide-s))
    c.leaded([[0., y0-wide-.2, 3.32], [all_-6.6, y0-wide-.2, 3.32], [all_-6.6, y0, 5.15], [0., y0, 5.15]])
    c.hall(all_-6.6, all_-.9, y0-wide-1.7, y0, 3.7,
           south=windows(5.7, 2, 1.3, .55, 2.4, 2, margin=.6),
           east=[Opening(2.65, 1.3, .9, 2.6, 2., .24, .4, 'glass', 3)],
           ends=(True, True), west=())
    for x in (0.3, all_-.3):
        c.buttress(x, y1, (0, 1), 4.6)
    for x in (all_-4.8, 5.4, 10.4, 15.):
        c.buttress(x, y1, (0, 1), 4.2)
    c.buttress(all_, y1-.3, (1, 0), 4.6)
    c.buttress(all_, y0+.3, (1, 0), 4.6)
    bell(c, .5, 5.4+3.1*np.tan(PITCH)+.2, rng)
    return c


def bell(c, x, z, rng):
    """A small bellcote on the west gable, since there is no tower yet."""
    mesh = c.mesh
    for s in (-.55, .55):
        stone.wall(mesh, (x-.25, s-.18, z), X, -Y, .5, 1.5, rng, tone=LIME)
        stone.wall(mesh, (x+.25, s+.18, z), -X, Y, .5, 1.5, rng, tone=LIME)
        stone.wall(mesh, (x+.25, s-.18, z), Y, X, .36, 1.5, rng, tone=LIME)
        stone.wall(mesh, (x-.25, s+.18, z), -Y, -X, .36, 1.5, rng, tone=LIME)
    stone.coping(mesh, (x, -.95, z+1.5), (x, .95, z+1.5), .62, .16, rng)
    stone.coping(mesh, (x, -.85, z+1.66), (x, 0., z+2.3), .56, .12, rng)
    stone.coping(mesh, (x, .85, z+1.66), (x, 0., z+2.3), .56, .12, rng)
    kit.turned(mesh, (x, 0., z+.45), [(0., .5), (.14, .46), (.19, .3), (.22, .1), (.3, 0.), (.26, 0.),
                                      (.17, .2), (0., .4)], [.26, .16, .06], 'iron', 20, .45)
    kit.beams(mesh, [[x, -.5, z+1.0]], [[x, .5, z+1.0]], .1, .1, OAK, rng)


def parish(rng, long=24., wide=7., aisle=3.6, tower=0., eaves=5.4, far=False):
    """A church of the usual kind, where the form in 1368 is not known."""
    c = Church(rng) if not far else Church(rng, (.35, .5), (.6, 1.2), quarry=.3, cell=4.)
    y0, y1 = -.5*wide, .5*wide
    n = max(2, int(long/4.6))
    c.hall(0., long, y0, y1, eaves, north=windows(long, n, 1.8, .55, 3.2, 2),
           east=[Opening(.5*wide, 1.7, .22*wide, 3.8, 2., .28, .4, 'glass', 4)],
           west=[Opening(.5*wide, 2.6, .8, 4., 2., .24, .4, 'glass', 2),
                 Opening(.5*wide, 0., .7, 1.35, 1.35, .24, .5, 'door')],
           ends=(not tower, True))
    if aisle:
        body = long*.72
        south = windows(body, max(2, n-1), 1.4, .6, 2.2, 2)
        south[0] = Opening(south[0].at, 0., .62, 1.45, 1.35, .24, .5, 'door')
        c.wall((0., y0-aisle), (body, y0-aisle), 3.4, south)
        for a, b, way in (((0., y0), (0., y0-aisle), -1), ((body, y0-aisle), (body, y0), 1)):
            c.wall(a, b, 5.1, [Opening(.5*aisle, 1.4, .5, 2.3, 2., .2, .35, 'glass', 2)],
                   top=(lambda s: 5.1-1.7*s/aisle) if way < 0 else (lambda s: 3.4+1.7*s/aisle))
        c.leaded([[0., y0-aisle-.2, 3.42], [body, y0-aisle-.2, 3.42], [body, y0, 5.15], [0., y0, 5.15]])
    for x in np.linspace(.3, long-.3, n+1):
        c.buttress(x, y1, (0, 1), 4.2)
    if tower:
        s = .5*wide-.1
        for a, b in (((-2*s, -s), (0., -s)), ((0., -s), (0., s)), ((0., s), (-2*s, s)),
                     ((-2*s, s), (-2*s, -s))):
            c.wall(a, b, tower, [Opening(s, tower-3.4, .55, tower-1.9, 1.6, .24, .4, 'dark')])
        for a, b, out in (((-2*s, -s), (0., -s), -Y), ((0., -s), (0., s), X), ((0., s), (-2*s, s), Y),
                          ((-2*s, s), (-2*s, -s), -X)):
            stone.battlement(c.mesh, a, b, rng, out, tower, breast=.6, merlon=.6, wide=.9, gap=.6)
        c.leaded([[-2*s, -s, tower+.05], [0., -s, tower+.05], [0., s, tower+.05], [-2*s, s, tower+.05]])
    else:
        bell(c, .5, eaves+.5*wide*np.tan(PITCH)+.2, rng)
    return c


def pinnacle(c, x, y, low, high, size=.9):
    m = c.mesh
    s = .5*size
    p = np.array([[x-s, y-s], [x+s, y-s], [x+s, y+s], [x-s, y+s]])
    foot = low+.45*(high-low)
    for i in range(4):
        c.wall(p[i], p[(i+1) % 4], foot, low=low)
        a, b = p[i], p[(i+1) % 4]
        kit.flat(m, [[*a, foot], [*b, foot], [x, y, high]], LIME, 'limestone')


def minster(rng):
    """The Minster in September 1368. x runs east from the crossing.

    The nave stands without its western towers, the thirteenth century
    transepts and lantern as they were built, archbishop Roger's low choir is
    still in use, and round the new east end the scaffolds are up."""
    c = Church(rng, (.42, .62), (.8, 1.7), LIME*1.12, .42, 4.)
    big = dict(ring=.45, reveal=.8)
    west, east = -81., 77.
    # nave
    n0, n1 = west, -8.5
    long = n1-n0
    for s in (-1., 1.):
        y = s*17.3
        ends = ((n0, y), (n1, y)) if s < 0. else ((n1, y), (n0, y))
        c.wall(*ends, 15.4, windows(long, 8, 3.4, 2., 9.2, 3, 2., 0., **big))
        y = s*7.8
        ends = ((n0, y), (n1, y)) if s < 0. else ((n1, y), (n0, y))
        c.wall(*ends, 30.5, windows(long, 8, 19.6, 2.8, 25., 5, 2., 0., **big), low=14.)
        for i in range(9):
            x = n0+long*i/8
            c.buttress(x, s*17.3, (0, s), 14., 1.5, 2.3)
            pinnacle(c, x, s*18.6, 14., 24., 1.3)
            pinnacle(c, x, s*8.1, 30., 33.5, .8)
        a, b = (n0, s*17.3), (n1, s*17.3)
        stone.battlement(c.mesh, *((a, b) if s < 0. else (b, a)), rng, Y*s, 15.4, breast=.9, merlon=.8,
                         wide=1.6, gap=.8, thick=.5)
        q = np.array([[n0, s*16.9, 15.5], [n1, s*16.9, 15.5], [n1, s*7.8, 18.6], [n0, s*7.8, 18.6]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .68)
        q = np.array([[n0, s*7.8, 30.6], [n1, s*7.8, 30.6], [n1, 0., 39.], [n0, 0., 39.]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .68)
    c.wall((n0, 17.3), (n0, -17.3), 39., [Opening(17.3, 9., 4.4, 18., 1.9, .8, 1.2, 'glass', 8),
                                          Opening(17.3, 0., 1.9, 4.4, 1.8, .6, 1.2, 'door'),
                                          Opening(5., 3.4, 1.9, 9.2, 2., .45, .8, 'glass', 3),
                                          Opening(29.6, 3.4, 1.9, 9.2, 2., .45, .8, 'glass', 3)],
           top=lambda s: np.where(abs(s-17.3) < 7.9, 39.-abs(s-17.3)*1.06, 15.4))
    # transepts
    for s in (-1., 1.):
        y0, y1 = 8.5, 35.
        for x, e in ((15.6, 1.), (-15.6, -1.)):
            a, b = (x, s*y0), (x, s*y1)
            forward = (s*e) > 0.
            c.wall(*((a, b) if forward else (b, a)), 13.5,
                   windows(y1-y0, 6, 3.6, .75, 8.6, 1, 2., .6, **big))
            a, b = (e*7.8, s*y0), (e*7.8, s*y1)
            c.wall(*((a, b) if forward else (b, a)), 27.5,
                   windows(y1-y0, 9, 18.6, .7, 22.6, 1, 2., .6, **big), low=13.)
            q = np.array([[x, s*y0, 13.6], [x, s*y1, 13.6], [e*7.8, s*y1, 17.6], [e*7.8, s*y0, 17.6]])
            c.leaded(q if forward else q[[1, 0, 3, 2]], .68)
            q = np.array([[e*7.9, s*y0, 27.6], [e*7.9, s*y1, 27.6], [0., s*y1, 37.], [0., s*y0, 37.]])
            c.leaded(q if forward else q[[1, 0, 3, 2]], .68)
            for y in np.linspace(y0+1.5, y1-.6, 5):
                c.buttress(x, s*y, (e, 0), 12.5, 1.2, 1.2)
            pinnacle(c, e*8., s*(y1-.4), 27., 36., 2.2)
            pinnacle(c, e*15., s*(y1-.4), 13., 20., 1.8)
        ends = ((-15.6, -y1), (15.6, -y1)) if s < 0. else ((15.6, y1), (-15.6, y1))
        if s > 0.:
            holes = [Opening(15.6+q*3.05, 4.6, .82, 19.2, 1.6, .4, .8, 'glass', 1) for q in range(-2, 3)]
            holes += [Opening(15.6+q*1.9, 24.8, .6, 26.2+2.4*(2-abs(q)), 1.6, .3, .6, 'glass', 1)
                      for q in range(-2, 3)]
        else:
            holes = [Opening(15.6, 0., 1.7, 4., 1.6, .6, 1., 'door')]
            holes += [Opening(15.6+q*3.9, 9.4, 1., 16., 1.7, .45, .8, 'glass', 2) for q in (-1, 0, 1)]
            holes += [Opening(15.6, 23.4, 3.2, 26.6, 1., .8, .8, 'glass', 6)]
        c.wall(*ends, 37., holes, top=lambda s: np.where(abs(s-15.6) < 8., 37.-abs(s-15.6)*1.2, 13.5))
    # the lantern of the thirteenth century
    t = 8.9
    for a, b in (((-t, -t), (t, -t)), ((t, -t), (t, t)), ((t, t), (-t, t)), ((-t, t), (-t, -t))):
        c.wall(a, b, 47., [Opening(t+q*4.8, 38.6, 1.25, 43., 1.8, .45, .8, 'dark') for q in (-1, 0, 1)],
               low=26.)
        q = np.array([[*a, 47.], [*b, 47.], [0., 0., 58.]])
        c.leaded(q*[1.02, 1.02, 1.], .66, True)
    for x in (-t, t):
        for y in (-t, t):
            pinnacle(c, x, y, 26., 52., 2.4)
    # the choir of archbishop Roger
    c0, c1 = 8.5, 45.
    for s in (-1., 1.):
        ends = ((c0, s*13.), (c1, s*13.))
        c.wall(*(ends if s < 0. else ends[::-1]), 9.4, windows(c1-c0, 7, 3., .8, 6., 1, 1., 1., **big))
        ends = ((c0, s*6.6), (c1, s*6.6))
        c.wall(*(ends if s < 0. else ends[::-1]), 19.5,
               windows(c1-c0, 7, 13., .8, 16., 1, 1., 1., **big), low=9.)
        q = np.array([[c0, s*13.3, 9.4], [c1, s*13.3, 9.4], [c1, s*6.6, 12.4], [c0, s*6.6, 12.4]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .68)
        q = np.array([[c0, s*6.9, 19.5], [c1, s*6.9, 19.5], [c1, 0., 27.], [c0, 0., 27.]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .68)
    c.wall((c1, -6.6), (c1, 6.6), 27., [Opening(6.6+q*3.6, 12.5, .9, 16.5, 1., 1., 1., 'glass', 1)
                                        for q in (-1, 0, 1)], low=0.,
           top=lambda s: 27.-abs(s-6.6)*1.13)
    for a, b, low, high in (((c1, -13.), (c1, -6.6), 9.4, 12.4), ((c1, 6.6), (c1, 13.), 12.4, 9.4)):
        c.wall(a, b, 12.4, top=lambda s, low=low, high=high: low+(high-low)*s/6.4)
    # the new east end, half way up
    w = 17.2
    head = 14.5
    great = Opening(w, 4.2, 4.7, 21., None, .9, 1.4, head=False)
    c.wall((east, -w), (east, w), 21., [great, Opening(w-11.3, 3.4, 1.9, 9., 2., .5, .8),
                                        Opening(w+11.3, 3.4, 1.9, 9., 2., .5, .8)],
           top=lambda s: np.where(abs(s-w) < 8.6, 21.-(abs(s-w) > 6.6)*2.5, head-1.))
    for q in range(-4, 5):
        kit.beams(c.mesh, [[east-.7, q*1.04, 4.2]], [[east-.7, q*1.04, 17.5+(q % 3)*1.1]], .3, .5, LIME*1.1,
                  rng, up=X, cuts=1, wander=0., edge=.08, kind='limestone')
    for s in (-1., 1.):
        x0, x1 = 44., east
        ends = ((x0, s*w), (x1, s*w))
        o = windows(x1-x0, 4, 3.4, 2.1, 9.2, 3, 2., .8, **big)
        for q in o:
            q.kind = None
        c.wall(*(ends if s < 0. else ends[::-1]), head, o,
               top=(lambda s: 11.+3.5*np.clip(s/14., 0., 1.)) if s < 0. else
               (lambda s: 11.+3.5*np.clip((33.-s)/14., 0., 1.)))
        ends = ((x0+12., s*7.8), (x1, s*7.8))
        c.wall(*(ends if s < 0. else ends[::-1]), 19., (), low=0.,
               top=(lambda s: 12.+7.*np.clip(s/20., 0., 1.)) if s < 0. else
               (lambda s: 12.+7.*np.clip((21.-s)/20., 0., 1.)))
        for i in range(5):
            c.buttress(x0+(x1-x0)*i/4, s*w, (0, s), 9.+.9*i, 1.6, 2.4)
        c.buttress(east, s*w*.98, (1, 0), 13., 1.8, 2.4)
        c.buttress(east, s*7.6, (1, 0), 17., 1.6, 2.2)
    kit.flat(c.mesh, [[44., -w, .3], [east, -w, .3], [east, w, .3], [44., w, .3]], [.3, .27, .21], 'earth')
    scaffold(c, rng, east, w)
    # chapter house and its passage
    m = np.array([17., 52.])
    a = np.pi/8+np.arange(9)*np.pi/4
    p = m+10.6*np.stack([np.cos(a), np.sin(a)], 1)
    side = np.linalg.norm(p[1]-p[0])
    for i in range(8):
        c.wall(p[i], p[i+1], 21., [Opening(.5*side, 5.4, 2.7, 12.6, 1.9, .5, .9, 'glass', 5)])
        c.leaded([[*p[i], 21.], [*p[i+1], 21.], [*m, 42.]], .66, True)
        out = p[i]-m
        c.buttress(*p[i], out/np.linalg.norm(out), 19., 1.4, 2.6)
        pinnacle(c, *(p[i]+out/np.linalg.norm(out)*1.4), 19., 26., 1.2)
    return c


def scaffold(c, rng, east, w):
    """Alder poles lashed together, with hurdles to walk on."""
    m = c.mesh
    pole = np.array([.135, .104, .073])

    def bank(a, b, out, top, lifts=1.9):
        a, b = np.asarray(a, float), np.asarray(b, float)
        out = np.append(np.asarray(out, float), 0.)
        long = np.linalg.norm(b-a)
        d = np.append((b-a)/long, 0.)
        n = int(long/2.3)+1
        s = np.linspace(0., long, n)
        foot = np.append(a, 0.)+s[:, None]*d+out*1.7
        high = np.array([top(q/long) for q in s])+rng.uniform(.4, 1.6, n)
        kit.rods(m, foot-UP*.5, foot+UP*high[:, None]+rng.normal(0., .06, (n, 3)), .088, pole, 'bark', 7,
                 tip=.6, rng=rng)
        z = lifts
        while z < high.max():
            on = np.where(high > z+.2)[0]
            if len(on) > 1:
                lo, hi = foot[on[0]]+UP*z-d*.5, foot[on[-1]]+UP*z+d*.5
                kit.rods(m, [lo+out*.09], [hi+out*.09], .070, pole, 'bark', 7, rng=rng)
                kit.rods(m, [lo+out*.09+UP*.95], [hi+out*.09+UP*.95], .055, pole, 'bark', 7, rng=rng)
                q = foot[on]+UP*(z+.06)
                kit.rods(m, q+out*.35, q-out*1.7, .058, pole, 'bark', 7, rng=rng)
                turn = kit.unit(d+UP*rng.uniform(.5, 1.1, (len(on), 1)))
                kit.rods(m, q+out*.03-turn*.10-UP*.05, q+out*.03+turn*.10-UP*.05, .115, HEMP, 'cord', 8, rng=rng)
                count = max(1, int(np.linalg.norm(hi-lo)/2.4))
                t = (np.arange(count)+.5)/count
                p = lo+(hi-lo)*t[:, None]-out*.85+UP*.13
                kit.boxes(m, p, [.5*np.linalg.norm(hi-lo)/count-.03, .62, .02],
                          kit.paint([.28, .22, .14], rng, count, .12, .02), rng,
                          np.stack([d, np.cross(UP, d), UP], 1), .006, 'osier', .9)
            z += lifts
        i = np.arange(0, n-1, 3)
        kit.rods(m, foot[i]+out*.12+UP*.2, foot[i+1]+out*.12+UP*np.minimum(high[i+1], 7.5)[:, None], .045,
                 pole, 'bark', 7, rng=rng)

    bank((east+2.6, -w), (east+2.6, w), (1., 0.), lambda t: 22. if .22 < t < .78 else 14.5)
    for s in (-1., 1.):
        bank((44., s*(w+2.6)), (east, s*(w+2.6)), (0., s), lambda t: 11.5+4.*t)
        bank((56., s*7.6), (east, s*7.6), (0., s), lambda t: 13.+7.*t)
    # the great wheel that lifts the stone stands on the finished bays
    o = np.array([east-9., 0., 19.5])
    for x in (-1.2, 1.2):
        for y in (-1., 1.):
            kit.beams(m, [o+[x*1.6, y*3., 0.]], [o+[x, 0., 5.6]], .26, .26, OAK, rng, cuts=1)
    for x in (-3., 3.):
        kit.beams(m, [o+[x, -7., -.1]], [o+[x, 7., -.1]], .34, .34, OAK, rng, cuts=1)
    ring = np.linspace(0., 2*np.pi, 33)
    r = 2.3
    for x in (-.65, .65):
        p = o+np.stack([np.full(33, x), r*np.cos(ring), 3.+r*np.sin(ring)], 1)
        kit.beams(m, p[:-1], p[1:], .12, .16, OAK, rng, up=X, cuts=1, wander=0., caps=False)
        kit.beams(m, p[:16:4], p[16:32:4], .1, .1, OAK, rng, up=X, cuts=1)
    p = o+np.stack([np.zeros(33), r*np.cos(ring), 3.+r*np.sin(ring)], 1)
    kit.boxes(m, p[:32], [.62, .2, .02], OAK, rng,
              np.stack([np.tile(X, (32, 1)), np.stack([0*ring[:32], -np.sin(ring[:32]),
                                                       np.cos(ring[:32])], 1),
                        np.stack([0*ring[:32], np.cos(ring[:32]), np.sin(ring[:32])], 1)], 2), .005,
              'timber')
    kit.beams(m, [o+[-1., 0., 4.4]], [o+[11.5, 0., 9.5]], .32, .36, OAK, rng, cuts=3)
    kit.rods(m, [o+[11.4, 0., 9.4]], [o+[11.4, 0., -9.]], .03, [.3, .24, .15], 'cord', 7)
    kit.boxes(m, [o+[11.4, 0., -9.4]], [.5, .35, .3], LIME*1.15, rng, bevel=.02)
