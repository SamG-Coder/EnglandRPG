"""The Minster from without in September 1368, as the masons had it in hand.

Axes as in minster.py: x runs east from the crossing, y north, z up from the
floor. The parts are of very different age, and one sees it on their stones.
docs/history/york.md says what is evidence and what is a guess."""
import copy

import numpy as np

import gothic
import kit
import stone
import weather
from church import Church, HEMP, X, Y, pinnacle
from floor import FINER
from kit import OAK, UP
from minster import blind, shaft
from stone import LIME, Opening
from weather import noise, smooth

WEST, EAST = -81., 77.
LOW = 5.4                         # so high one sees single stones
CRUST = np.array([.074, .066, .054])
PATINA = np.array([.205, .176, .128])       # the grey-brown skin of old limestone
ALGAE = np.array([.092, .104, .050])


class Fabric(Church):
    """Its walls are of large stones far up, and of finer ones at the height of
    the eye where people come near."""

    def __init__(self, rng):
        super().__init__(rng, (.42, .62), (.8, 1.7), LIME, .42, 4.)

    def wall(self, a, b, high, holes=(), low=-.8, top=None, orders=1, near=False):
        if not near:
            return super().wall(a, b, high, holes, low, top, orders)
        a, b = np.asarray(a, float), np.asarray(b, float)
        d = np.append(b-a, 0.)
        long = np.linalg.norm(d)
        d, o = d/long, np.append(a, 0.)
        out = np.cross(d, UP)
        fine = dict(self.cut, course=(.29, .42), block=(.45, 1.05), cell=.62)
        stone.wall(self.mesh, o, d, out, long, LOW, self.rng, holes, start=low, **fine)
        stone.wall(self.mesh, o, d, out, long, high, self.rng, holes, start=LOW, top=top, **self.cut)
        for q in holes:
            stone.frame(self.mesh, o, d, out, q, self.rng, self.cut['tone']*1.04, foot=.64)

    def band(self, a, b, z, points, drip=.8, step=1.4):
        """A moulding along a wall that has its face to the right from a to b."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        long = np.linalg.norm(b-a)
        d = np.append((b-a)/long, 0.)
        n = max(1, int(long/step))
        path = np.append(a, z)+np.linspace(0., long, n+1)[:, None]*d
        gothic.run(self.mesh, points, path, np.cross(d, UP), UP, self.cut['tone'], self.rng, spread=.10)
        self.mesh.ledges.append((path[0], path[-1], .3, drip))

    def plinth(self, a, b):
        self.band(a, b, 0., [(.34, -.8), (.34, .42), (.20, .60), (.20, 1.02), (-.02, 1.26)], .35)

    def string(self, a, b, z, drip=.8):
        self.band(a, b, z, [(-.02, -.13), (.15, -.07), (.17, .02), (-.02, .16)], drip)

    def hood(self, at, out, o):
        """A label over a window that throws the rain off."""
        r = o.ring
        out = np.asarray(out, float)
        along = np.cross(UP, out)
        gothic.arch(self.mesh, np.append(np.asarray(at, float), o.spring), along, out, o.half, o.top-o.spring,
                    [(r+.20, -.02), (r+.17, .16), (r+.06, .13), (r+.02, .0)], self.cut['tone'], self.rng, count=7, spread=.10)
        for s in (-1., 1.):
            q = np.append(np.asarray(at, float), o.sill)+along*s*o.half
            self.mesh.ledges.append((q-along*.25, q+along*.25, .3, 1.1))

    def buttress(self, x, y, side, high, wide=.55, deep=.75, low=-.8):
        super().buttress(x, y, side, high, wide, deep, low)
        out = np.append(np.asarray(side, float), 0.)
        d = np.cross(UP, out)
        foot, tone = np.array([x, y, 0.]), self.cut['tone']
        far = 1.62*deep
        kit.boxes(self.mesh, [foot+out*.5*far+UP*.1], [.5*wide+.17, .5*far+.17, .92], stone.quarried(tone, self.rng, 1), self.rng,
                  np.stack([d, out, UP], 1), .09)
        for z, reach in ((high, .62*deep), (.62*high, far)):         # where the rain leaves its slopes
            q = foot+out*reach+UP*z
            self.mesh.ledges.append((q-d*.5*wide, q+d*.5*wide, .35, 1.))
            self.mesh.ledges.append((q-d*.5*wide-out*reach, q-d*.5*wide, .3, .7))
            self.mesh.ledges.append((q+d*.5*wide-out*reach, q+d*.5*wide, .3, .7))

    def lay(self, a, b, out, high, holes=(), top=None, hooded=True, **more):
        """A wall between two points that shows its face to the side out. holes
        are pairs of a point below the middle and what is opened there. top gives
        the height at places of the plan."""
        a, b, out = np.asarray(a, float), np.asarray(b, float), np.asarray(out, float)
        d = (b-a)/np.linalg.norm(b-a)
        if np.cross(np.append(d, 0.), UP)[:2]@out < 0.:
            a, b, d = b, a, -d
        there = []
        for p, o in holes:
            o = copy.copy(o)
            o.at = float((np.asarray(p, float)-a)@d)
            there.append(o)
            if hooded and o.rise is not None:
                self.hood(p, (*out, 0.), o)
        self.wall(a, b, high, there, top=None if top is None else (lambda s: top(a+np.asarray(s)[..., None]*d)), **more)
        return a, b

    def doorway(self, at, out, half, spring, rise, deep, wide, orders=5):
        """An arch of many rolls that draws together, with a shaft for each."""
        at, out = np.append(np.asarray(at, float), 0.), np.asarray(out, float)
        along, tone = np.cross(UP, out), self.cut['tone']
        o = Opening(0., 0., half, spring, rise)
        label = [(wide+.20, -.02), (wide+.17, .18), (wide+.05, .15)]
        points = np.concatenate([label, gothic.rolls(deep, wide, orders, .07)])
        gothic.arch(self.mesh, at+UP*spring, along, out, half, o.top-spring, points, tone, self.rng, foot=-spring, count=13, spread=.08)
        own = kit.Mesh()
        for k in range(orders-1):
            t = (k+1.)/orders
            for s in (-1., 1.):
                shaft(own, (s*(half+wide*(1.-t)+.02), -deep*t+.05), .30, spring+.02, .075, self.rng, tone*(1. if k % 2 else .8))
        kit.boxes(own, [[s*(half+.5*wide), -.5*deep+.06, .15] for s in (-1., 1.)], [.5*wide, .5*deep, .15], tone, self.rng, bevel=.02)
        self.mesh.join(own.placed(at, along[:2]) if along[0]*out[1]-along[1]*out[0] > 0. else own.placed(at, -along[:2]))
        self.mesh.ledges.append((at-along*(half+wide)+UP*(spring+.6), at+along*(half+wide)+UP*(spring+.6), .3, .6))

    def spout(self, at, out):
        """A beast of stone that spits the water of the gutter clear of the wall."""
        at, out = np.asarray(at, float), np.asarray(out, float)
        tone = self.cut['tone']*.8
        kit.beams(self.mesh, [at-out*.1], [at+out*.75+UP*.10], .26, .30, tone, self.rng, cuts=2, edge=.06, kind='limestone')
        kit.boxes(self.mesh, [at+out*.88+UP*.16], [.17, .20, .17], tone, self.rng, np.stack([np.cross(UP, out), out, UP], 1), .07)
        side = np.cross(UP, out)
        self.mesh.ledges.append((at-side*.5, at+side*.5, .4, 1.4))


def pointed(half, sill, spring, rise, ring=.45, reveal=.8, kind=None, lights=0):
    """Something to open in a wall. The glass of most windows is in minster.py,
    for one sees it from both sides."""
    return Opening(0., sill, half, spring, rise, ring, reveal, kind, lights)


def minster(rng):
    """The nave stands without its western towers, the thirteenth century
    transepts and lantern as they were built, archbishop Roger's low choir is
    still in use, and round the new east end the scaffolds are up."""
    c = Fabric(rng)
    nave(c)
    transepts(c)
    lantern(c)
    choir(c)
    new_end(c)
    chapter_house(c)
    weathered(c.mesh)
    return c


def nave(c):
    n0, n1, stop = WEST, -8.5, -15.6
    bay = (n1-n0)/8.
    # The west front is thicker than its bay, for shafts stand against it inside.
    front = n0-.5
    middle = n0+(np.arange(8)+.5)*bay
    for s in (-1., 1.):
        out, y = (0., s), s*17.3
        near = s < 0.
        # the wall of the aisle ends where the transept begins
        a, b = c.lay((front, y), (stop, y), out, 15.4, [((x, y), pointed(2., 3.4, 9.2, 2.)) for x in middle[:7]], near=near)
        c.plinth(a, b)
        c.string(a, b, 3.12, .5)
        c.string(a, b, 14.95, 1.1)
        y = s*7.8
        a, b = c.lay((front, y), (n1, y), out, 30.5, [((x, y), pointed(2.8, 19.6, 24., 2.)) for x in middle], low=14.)
        c.string(a, b, 19.25)
        c.string(a, b, 30.1, 1.1)
        for i in range(9):
            x = n0+bay*i
            if x < stop:
                c.buttress(x+.25*(i == 0), s*17.3, out, 14., 1.5, 2.3)
                pinnacle(c, x+.25*(i == 0), s*18.6, 14., 24., 1.3)
                c.spout((x+1.3, s*17.3, 14.75), (0., s, 0.))
            pinnacle(c, x, s*8.1, 30., 33.5, .8)
        a, b = (front, s*17.3), (stop, s*17.3)
        stone.battlement(c.mesh, *((a, b) if s < 0. else (b, a)), c.rng, Y*s, 15.4, breast=.9, merlon=.8, wide=1.6, gap=.8, thick=.5)
        q = np.array([[front, s*16.9, 15.5], [n1, s*16.9, 15.5], [n1, s*7.8, 18.6], [front, s*7.8, 18.6]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .68)
        q = np.array([[front, s*7.8, 30.6], [n1, s*7.8, 30.6], [n1, 0., 39.], [front, 0., 39.]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .68)
    west = (-1., 0.)
    door, wide = pointed(1.9, 0., 4.4, 1.8, reveal=1.2), 1.15
    holes = [((front, 0.), pointed(4.4, 9., 18., 1.9, .8, 1.25)), ((front, 0.), around(door, wide-.05))]
    holes += [((front, s*12.3), pointed(1.9, 3.4, 9.2, 2., reveal=1.02)) for s in (-1., 1.)]
    c.lay((front, 17.3), (front, -17.3), west, 39., holes, near=True,
          top=lambda p: np.where(abs(p[..., 1]) < 7.9, 39.-abs(p[..., 1])*1.06, 18.8-(abs(p[..., 1])-7.8)*.341))
    c.doorway((front, 0.), (-1., 0., 0.), 1.9, 4.4, 1.8, .62, wide)
    stone.leaves(c.mesh, (front, 0., 0.), Y, -X, door, c.rng)
    for s in (-1., 1.):
        c.plinth(*((front, y) for y in ((17.3, 3.25) if s > 0. else (-3.25, -17.3))))
        for z, k in ((3.12, .5), (8.35, .9)):
            c.string(*((front, y) for y in ((17.3, 3.3) if s > 0. else (-3.3, -17.3))), z, k)
        stone.coping(c.mesh, (front, s*7.9, 30.6), (front, 0., 39.), .8, .24, c.rng, c.cut['tone'], .9)
        c.buttress(front, s*7.6, west, 27., 1.9, 1.7)
        c.buttress(front, s*16.5, west, 14.5, 1.6, 1.7)
        pinnacle(c, front-.8, s*7.6, 27., 40., 1.7)
        pinnacle(c, front-.8, s*16.5, 14.5, 23., 1.4)
        arcade(c, (front, s*4.9), west, 1.6, 2, 1.3)


def around(o, by):
    """The same opening, wider by so much on all sides."""
    r = o.rise*o.half
    q = copy.copy(o)
    q.half, q.ring, q.reveal, q.kind = o.half+by, .10, .3, None
    q.rise = (r+by)/(o.half+by)
    return q


def arcade(c, at, out, half, count, spring_above, foot=1.26):
    """Small blind arches over the plinth."""
    m = kit.Mesh()
    blind(m, -half, half, count, c.rng, foot, foot+spring_above+.6, c.cut['tone'])
    c.mesh.join(m.placed((*at, 0.), (out[1], -out[0])))


def transepts(c):
    y0, y1 = 8.5, 35.
    for s in (-1., 1.):
        end = (0., s)
        for e in (-1., 1.):
            out, near = (e, 0.), s < 0.
            # no wall where the aisle of the nave opens, no windows where that of the choir lies behind
            first = 17.3 if e < 0. else y0
            lights = y0+.6+(np.arange(2, 6)+.5)*(y1-y0-1.2)/6.
            x = e*15.6
            a, b = c.lay((x, s*first), (x, s*y1), out, 13.5, [((x, s*y), pointed(.75, 3.6, 8.6, 2.)) for y in lights], near=near)
            c.plinth(a, b)
            c.string(a, b, 3.25, .5)
            c.string(a, b, 13.1, 1.1)
            x = e*7.8
            lights = y0+.6+(np.arange(9)+.5)*(y1-y0-1.2)/9.
            a, b = c.lay((x, s*y0), (x, s*y1), out, 27.5, [((x, s*y), pointed(.7, 18.6, 22.6, 2.)) for y in lights], low=13.)
            c.string(a, b, 18.3)
            c.string(a, b, 27.1, 1.1)
            x, forward = e*15.6, s*e > 0.
            q = np.array([[x, s*y0, 13.6], [x, s*y1, 13.6], [e*7.8, s*y1, 17.6], [e*7.8, s*y0, 17.6]])
            c.leaded(q if forward else q[[1, 0, 3, 2]], .68)
            q = np.array([[e*7.9, s*y0, 27.6], [e*7.9, s*y1, 27.6], [0., s*y1, 37.], [0., s*y0, 37.]])
            c.leaded(q if forward else q[[1, 0, 3, 2]], .68)
            for y in np.linspace(y0+1.5, y1-.6, 5)[2 if e < 0. else 1:]:
                c.buttress(x, s*y, out, 12.5, 1.2, 1.2)
                c.spout((x, s*(y-1.2), 12.9), (e, 0., 0.))
            c.buttress(e*7.75, s*y1, end, 25., 1.5, 1.3)
            c.buttress(e*14.95, s*y1, end, 12.5, 1.3, 1.2)
            pinnacle(c, e*8., s*(y1-.4), 27., 36., 2.2)
            pinnacle(c, e*15., s*(y1-.4), 13., 20., 1.8)
            stone.coping(c.mesh, (e*7.9, s*y1, 27.7), (0., s*y1, 37.), .7, .22, c.rng, c.cut['tone'], .9)
        y = s*y1
        holes = [((e*11., y), pointed(.75, 4.6, 8.6, 2.)) for e in (-1., 1.)]
        if s > 0.:
            holes += [((q*3.05, y), pointed(.82, 4.6, 19.2, 1.6, .4)) for q in range(-2, 3)]
            holes += [((q*1.9, y), pointed(.6, 24.8, 26.2+2.4*(2-abs(q)), 1.6, .3, .8)) for q in range(-2, 3)]
        else:
            holes += [((q*3.9, y), pointed(1., 9.4, 16., 1.7)) for q in (-1, 0, 1)]
            holes += [((0., y), pointed(3.2, 23.4, 26.6, 1., .8))]
            holes += [((0., y), around(pointed(1.7, 0., 4., 1.6), 1.05))]
        # beside the gable it goes up with the roofs of the aisles
        a, b = c.lay((-15.6, y), (15.6, y), end, 37., holes, near=s < 0.,
                     top=lambda p: np.where(abs(p[..., 0]) < 8., 37.-abs(p[..., 0])*1.2, 17.8-(abs(p[..., 0])-7.8)*.526))
        if s > 0.:
            c.plinth(a, b)
            c.string(a, b, 4.1, .6)
        else:
            c.doorway((0., y), (0., -1., 0.), 1.7, 4., 1.6, .55, 1.1)
            for x0, x1 in ((-15.6, -2.95), (2.95, 15.6)):
                c.plinth((x0, y), (x1, y))
                c.string((x0, y), (x1, y), 4.1, .6)
            for e in (-1., 1.):
                arcade(c, (e*5.0, y), end, 1.75, 4, 1.35)
                arcade(c, (e*11.35, y), end, 2.7, 6, 1.35)
                # the gable over the door
                path = np.linspace([e*3.35, y, 5.5], [0., y, 9.0], 6)
                gothic.run(c.mesh, [(-.14, -.02), (-.14, .22), (.0, .28), (.14, .22), (.14, -.02)], path, np.cross([0., -1., 0.], path[-1]-path[0])/4.84,
                           -Y, c.cut['tone'], c.rng, spread=.08)
            c.string(a, b, 9.05, .8)
        c.string((-7.7, y), (7.7, y), 22.7 if s < 0. else 23.9, .8) if s < 0. else c.string((7.7, y), (-7.7, y), 23.9, .8)


def lantern(c):
    t = 9.4                                    # round the arches that carry it
    for a, b, out in (((-t, -t), (t, -t), (0., -1.)), ((t, -t), (t, t), (1., 0.)), ((t, t), (-t, t), (0., 1.)), ((-t, t), (-t, -t), (-1., 0.))):
        mid, d = .5*(np.array(a)+b), kit.unit(np.array(b)-a)
        c.lay(a, b, out, 47., [(mid+d*q*4.8, pointed(1.25, 38.6, 43., 1.8, reveal=1.2)) for q in (-1, 0, 1)],
              low=12. if out[0] > 0. else 26.)          # the roof of the choir is lower than the others
        c.string(a, b, 38.1)
        c.string(a, b, 46.6, 1.1)
        q = np.array([[*a, 47.], [*b, 47.], [0., 0., 58.]])
        c.leaded(q*[1.02, 1.02, 1.], .66, True)
    for x in (-t, t):
        for y in (-t, t):
            pinnacle(c, x, y, 26., 52., 2.4)
            # a turret with stairs below it, from the roofs of the aisles up
            e, q = np.sign(x), np.sign(y)
            c.lay((e*10.3, q*7.7), (e*10.3, q*10.3), (e, 0.), 26.3, low=15.3)
            c.lay((e*7.7, q*10.3), (e*10.3, q*10.3), (0., q), 26.3, low=15.3)


def choir(c):
    """That of archbishop Roger, two hundred years old."""
    c0, c1, first = 8.5, 45., 15.6
    middle = c0+1.+(np.arange(7)+.5)*(c1-c0-2.)/7.
    for s in (-1., 1.):
        out, y = (0., s), s*13.
        a, b = c.lay((first, y), (c1, y), out, 9.4, [((x, y), pointed(.8, 3., 6., 1.)) for x in middle[1:]])
        c.plinth(a, b)
        c.string(a, b, 9.0, 1.)
        y = s*6.6
        a, b = c.lay((c0, y), (c1, y), out, 19.5, [((x, y), pointed(.8, 13., 16., 1.)) for x in middle], low=9.)
        c.string(a, b, 19.1, 1.)
        for x in .5*(middle[1:]+middle[:-1])[1:]:
            c.buttress(x, s*13., out, 8., 1.2, .5)
        q = np.array([[first, s*13.3, 9.4], [c1, s*13.3, 9.4], [c1, s*6.6, 12.4], [first, s*6.6, 12.4]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .68)
        q = np.array([[c0, s*6.9, 19.5], [c1, s*6.9, 19.5], [c1, 0., 27.], [c0, 0., 27.]])
        c.leaded(q if s < 0. else q[[1, 0, 3, 2]], .68)
        c.lay((c1, s*13.), (c1, s*6.6), (1., 0.), 12.4, top=lambda p: 9.4+3.*(13.-abs(p[..., 1]))/6.4)
    c.lay((c1, -6.6), (c1, 6.6), (1., 0.), 27., [((c1, q*3.6), pointed(.9, 12.5, 16.5, 1., 1., 1.)) for q in (-1, 0, 1)], low=0., hooded=False,
          top=lambda p: 27.-abs(p[..., 1])*1.13)


def new_end(c):
    """Archbishop Thoresby's work round the old end of the choir, half way up."""
    rng, east, w, head = c.rng, EAST, 17.2, 14.5
    great = Opening(w, 4.2, 4.7, 21., None, .9, 1.4, head=False)
    Church.wall(c, (east, -w), (east, w), 21., [great, Opening(w-11.3, 3.4, 1.9, 9., 2., .5, .8), Opening(w+11.3, 3.4, 1.9, 9., 2., .5, .8)],
                top=lambda s: np.where(abs(s-w) < 8.6, 21.-(abs(s-w) > 6.6)*2.5, head-1.))
    for q in range(-4, 5):
        kit.beams(c.mesh, [[east-.7, q*1.04, 4.2]], [[east-.7, q*1.04, 17.5+(q % 3)*1.1]], .3, .5, LIME*1.1, rng, up=X, cuts=1, wander=0., edge=.08,
                  kind='limestone')
    x0, x1 = 44., east
    middle = x0+.8+(np.arange(4)+.5)*(x1-x0-1.6)/4.
    for s in (-1., 1.):
        a, b = c.lay((x0, s*w), (x1, s*w), (0., s), head, [((x, s*w), pointed(2.1, 3.4, 9.2, 2.)) for x in middle],
                     top=lambda p: 11.+3.5*np.clip((p[..., 0]-x0)/14., 0., 1.))
        c.plinth(a, b)
        c.string(a, b, 3.12)
        c.lay((x0+12., s*7.8), (x1, s*7.8), (0., s), 19., low=0., top=lambda p: 12.+7.*np.clip((p[..., 0]-x0-12.)/20., 0., 1.))
        for i in range(5):
            c.buttress(x0+(x1-x0)*i/4, s*w, (0, s), 9.+.9*i, 1.6, 2.4)
        c.buttress(east, s*w*.98, (1, 0), 13., 1.8, 2.4)
        c.buttress(east, s*7.6, (1, 0), 17., 1.6, 2.2)
    kit.flat(c.mesh, [[44., -w, .3], [east, -w, .3], [east, w, .3], [44., w, .3]], [.3, .27, .21], 'loam', scale=FINER)
    scaffold(c, rng, east, w)


def chapter_house(c):
    m = np.array([17., 52.])
    a = np.pi/8+np.arange(9)*np.pi/4
    p = m+10.6*np.stack([np.cos(a), np.sin(a)], 1)
    for i in range(8):
        out = kit.unit(.5*(p[i]+p[i+1])-m)
        c.lay(p[i], p[i+1], out, 21., [(.5*(p[i]+p[i+1]), pointed(2.7, 5.4, 12.6, 1.9, .5, .9))])
        c.plinth(p[i], p[i+1])
        c.string(p[i], p[i+1], 5.0)
        c.string(p[i], p[i+1], 20.6, 1.)
        c.leaded([[*p[i], 21.], [*p[i+1], 21.], [*m, 42.]], .66, True)
        out = kit.unit(p[i]-m)
        c.buttress(*p[i], out, 19., 1.4, 2.6)
        pinnacle(c, *(p[i]+out*1.4), 19., 26., 1.2)


def years(x, y):
    """How long the stones of each part have stood, in hundreds of years."""
    old = np.where(x < -8.4, .62+.18*smooth((x+60.)/50.), 1.05)
    old = np.where((x > 8.) & (abs(y) < 13.8), 1.45, old)
    old = np.where((x > 43.6) & (abs(y) < 22.), np.where((abs(y) < 13.8) & (x < 45.6), 1.45, .10), old)
    return np.where(np.hypot(x-17., y-52.) < 16., .75, old)


def weathered(mesh):
    """What rain, frost, moss and the smoke of the city have done to it. The
    stones are large, so are the marks: bands below every edge that lets water
    fall, a dark crust where it never comes, green towards the north."""
    v, _ = mesh.arrays()
    kinds = v[:, 12].astype(int)
    ids = np.where(np.isin(kinds, kit.STONES))[0]
    p, n, rgb = v[ids, :3].astype(float), v[ids, 3:6].astype(float), v[ids, 6:9].astype(float)
    age = years(p[:, 0], p[:, 1])
    soft = np.minimum(age, 1.)
    wall = np.clip(1.4-2.*abs(n[:, 2]), 0., 1.)
    broad, mid, small = noise(p, 6., 21), noise(p*[1., 1., .6], 1.7, 22), noise(p, .55, 23)
    # Old magnesian limestone is the colour of cream and honey. Single stones
    # have rotted deeper than their neighbours and are darker for it.
    rgb *= 1.+soft[:, None]*(np.array([1.02, .93, .74])-1.)
    single = noise(p*[1., 1., 2.1], .78, 41)
    rgb *= (1.-soft*(.08+.24*smooth(broad*1.6-.35)+.24*smooth(mid*1.7-.45)+.10*small+.30*smooth((single-.60)/.12)))[:, None]
    rgb *= 1.+(soft*(noise(p, 2.6, 42)-.45))[:, None]*np.array([.10, .0, -.24])
    skin = smooth((.42*broad+.34*mid+.24*small-.44)/.17)*(.55+.45*smooth(p[:, 2]/18.))
    rgb += (soft*.62*skin)[:, None]*(PATINA-rgb)
    # bands of dirt that the water draws down the walls
    lines = .40*noise(p*[1., 1., .05], .26, 24)+.60*noise(p*[1., 1., .035], .85, 25)
    lines = smooth((lines-.38)/.22)
    reach = 1.3+7.5*noise(p*[1., 1., 0.], 1.5, 26)**1.5
    wet, crust = np.zeros(len(p)), np.zeros(len(p))
    order = np.argsort(p[:, 0])
    along = p[order, 0]
    for a, b, wide, strength in mesh.ledges:
        a, b = np.asarray(a, float), np.asarray(b, float)
        some = order[np.searchsorted(along, min(a[0], b[0])-wide-.4):np.searchsorted(along, max(a[0], b[0])+wide+.4)]
        q, d = p[some], (b-a)[:2]
        t = np.clip((q[:, :2]-a[:2])@d/max(d@d, 1e-9), 0., 1.)
        below = a[2]+(b-a)[2]*t-q[:, 2]
        on = (below > -.05) & (below < 17.) & (np.hypot(*(q[:, :2]-a[:2]-t[:, None]*d).T) < wide+.4)
        some, below = some[on], below[on]
        wet[some] = np.maximum(wet[some], strength*np.exp(-below/reach[some]))
        crust[some] = np.maximum(crust[some], np.exp(-below/.55))
    dark = np.clip(wall*soft*(1.05*np.minimum(wet, 1.)*lines+.62*crust*(.25+.75*small)), 0., .86)
    rgb += dark[:, None]*(CRUST-rgb)
    under = smooth((-n[:, 2]-.2)/.5)*soft*.72
    rgb += under[:, None]*(CRUST*.7-rgb)
    # green where the sun seldom comes, and up from the wet foot
    north = smooth((n[:, 1]-.3)/.5)*np.exp(-np.maximum(p[:, 2], 0.)/14.)
    foot = np.exp(-np.maximum(p[:, 2], 0.)/1.7)*smooth(noise(p, .9, 27)*1.9-.30)
    green = np.clip(soft*(.58*north*smooth(mid*1.8-.4)+.55*foot), 0., .7)
    rgb += green[:, None]*(ALGAE-rgb)
    splash = smooth(1.2-p[:, 2]/(.35+1.5*noise(p*[1., 1., .3], .6, 28)))
    rgb += (np.minimum(.25+soft, 1.)*.66*splash)[:, None]*(weather.MUD-rgb)
    top = smooth((n[:, 2]-.35)/.4)
    for k, tone in enumerate(weather.LICHEN):
        spots = smooth((noise(p, (.32, .21, .45)[k], 30+k)-(.50, .66, .50)[k])/.16)
        rgb += (soft*spots*(.66*top+.17*smooth(broad*2.-.8)))[:, None]*(tone-rgb)
    v[ids, 6:9] = np.clip(rgb, .004, .95)
    # the lead has gone pale in long runs, and dark where it stays wet
    ids = np.where((kinds == kit.KIND['plain']) & (abs(v[:, 9]-.52) < .025) & (v[:, 5] > .1))[0]
    p = v[ids, :3].astype(float)
    runs = .5*noise(p*[1., 1., .12], .45, 35)+.5*noise(p, 3.2, 36)
    tone = v[ids, 6:9]*(.62+.75*runs)[:, None]
    pale = smooth((noise(p*[1., 1., .10], .28, 37)-.62)/.16)*.42*years(p[:, 0], p[:, 1]).clip(0., 1.)
    v[ids, 6:9] = tone+pale[:, None]*(np.array([.36, .37, .36])-tone)
    return mesh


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
