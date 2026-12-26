"""Parish churches and the Minster.

Local axes: x runs along the church to the altar, y to its left hand, z is up
from the floor. The altar end is called east, wherever it really points."""
import numpy as np

import house
import kit
import roof
import stone
from floor import FINER
from kit import OAK, UP
from roof import PITCH
from stone import LEAD, LIME, Opening

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
HEMP = np.array([.27, .215, .135])


class Church:
    def __init__(self, rng, course=(.18, .34), block=(.26, .66), tone=LIME, quarry=.15, cell=.2):
        self.near = cell <= 2.                    # whether one comes close to it
        self.mesh, self.rng, self.tiles = kit.Mesh(not self.near), rng, []
        self.look = roof.Look(2, 5, 2, 1, 1+int(rng.integers(63)))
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
                      start=low, top=top, quarry=self.quarry, **self.cut)

    def tiled(self, x0, x1, mid, half, eaves):
        """A steep roof of clay tiles along x."""
        t = np.tan(PITCH)
        over = .18
        courses = int(np.ceil((half+over)/np.cos(PITCH)/roof.GAUGE))
        run = courses*roof.GAUGE*np.cos(PITCH)
        low = eaves-over*t+.12
        ridge = low+run*t
        counts, knots = roof.cuts(x1-x0, .05, self.rng)
        knots = knots+x0
        self.tiles += roof.lay(counts, knots, mid-run, mid+run, low, courses)
        roof.under(self.mesh, knots, mid-run, mid+run, mid, low, ridge, .8, .08)
        roof.crest(self.mesh, knots[0], knots[-1], mid, ridge, self.rng, self.look)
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
        # corners across and up a sheet, and how dark it is there
        across, up = np.array([0., .15, .5, .85, 1.]), np.array([0., .06, .5, 1.])
        side, foot = np.array([.34, 1., 1.05, 1., .34]), np.array([.84, 1., 1.05, .99])
        if not self.near:
            across, up, side, foot = across[[0, 1, 3, 4]], up[[0, 3]], side[[0, 1, 3, 4]], np.array([.86, 1.04])
        n0, n1 = len(across), len(up)
        at = edge[i][:, None, None]+(edge[i+1]-edge[i])[:, None, None]*across[None, None]
        w = np.minimum(lo[:, None, None]+(hi-lo)[:, None, None]*up[None, :, None], high(at))
        at = np.broadcast_to(at, w.shape)
        sag = rng.normal(0., .006, len(i))[:, None, None]*np.sin(np.pi*across)*np.sin(np.pi*np.minimum(up+.1, 1.))[:, None]
        off = .003+.013*(1.-up)[None, :, None]+sag
        # a pale bloom with darker runs from the laps and beside the rolls
        tone = (kit.paint(LEAD, rng, k, .06, .02)[i]*np.exp(rng.normal(0., .045, (len(i), 1))))[:, None, None]
        old = foot[None, :, None, None]*side[:, None]
        q = (np.arange(n1-1)[:, None]*n0+np.arange(n0-1)).ravel()
        quad = np.concatenate([np.stack([q, q+1, q+n0+1], 1), np.stack([q, q+n0+1, q+n0], 1)])
        tone = np.broadcast_to(tone*old*np.exp(rng.normal(0., .05, w.shape))[..., None], (*w.shape, 3))
        self.mesh.add(on(at, w, off), np.broadcast_to(n, (*w.shape, 3)), np.stack([at, w], -1), tone, 'plain',
                      quad[None]+np.arange(len(i))[:, None, None]*n0*n1, .52)
        e = edge[1:-1] if hips else edge
        top = high(e)
        e, top = e[top > .15], top[top > .15]
        zero = np.zeros(len(e))
        kit.rods(self.mesh, on(e, zero, zero+.016), on(e, top, zero+.016), .037,
                 kit.paint(LEAD*1.25, rng, len(e), .08, .02), 'plain', 8 if self.near else 5, .5)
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
