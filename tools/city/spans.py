"""Bridges of stone with a street on them.

Ouse Bridge was built again after 1154, with six arches, and had a chapel,
the council chamber, the prisons and shops on it. The stone bridge over the
Foss is of the early fifteenth century at the latest. docs/history/york.md has
the sources."""
import numpy as np

import kit
import stone
from kit import UP

OAK = np.array([.125, .098, .072])
WALL = .42                       # how thick the walls beside the street are


class Span:
    def __init__(self, name, line, half, rise, arches, ground, built=()):
        """built says where houses stand on it instead of a parapet: the side, 1
        for the left, and from where to where along it."""
        self.name, self.half, self.rise, self.arches, self.built = name, half, rise, arches, built
        a, b = np.array(line, float)
        self.long = float(np.linalg.norm(b-a))
        self.a, self.d = a, (b-a)/self.long
        self.b = np.array([-self.d[1], self.d[0]])
        self.ends = [float(ground.height(*p[:, None])[0])+.02 for p in (a-self.d*1.2, b+self.d*1.2)]
        run = self.a+self.d*np.linspace(0., self.long, 200)[:, None]
        self.water = float(ground.beds(ground.water, *run[100:101].T)[0])
        wet = np.flatnonzero(ground.deep(*run.T) < self.water)*self.long/199.
        self.wet = float(wet[0]), float(wet[-1])
        room = (self.wet[1]-self.wet[0]+1.6)/arches
        self.piers = [self.wet[0]-.8+k*room for k in range(arches+1)]

    def rises(self, s):
        """How high its street lies so many metres along it."""
        t = np.clip(np.asarray(s, float)/self.long, 0., 1.)
        # Beyond its ends it goes down below the stones of the street.
        over = np.maximum(np.maximum(-np.asarray(s, float), np.asarray(s, float)-self.long), 0.)
        return self.ends[0]+(self.ends[1]-self.ends[0])*t+self.rise*np.sin(np.pi*t)**2*(1.+.35*np.sin(np.pi*t)**2)/1.35-.10*over

    def free(self, side):
        """The parts of a side that have a parapet."""
        parts, at = [], 0.
        for a, b in sorted((a, b) for q, a, b in self.built if q == side):
            if a-at > .6:
                parts.append((at, a))
            at = b
        return parts+[(at, self.long)]*(self.long-at > .6)

    def top(self, x, y):
        return self.rises((np.stack([x, y], -1)-self.a)@self.d)

    def mesh(self, rng):
        """Walls pierced by arches on both sides, whose soffits meet in the
        middle, cutwaters against the stream and parapets."""
        m = kit.Mesh()
        lo, hi = self.wet
        room = (hi-lo+1.6)/self.arches
        pier = min(.27*room, 3.4)
        half = .5*(room-pier)
        foot = self.water-3.2
        out = self.half+WALL
        d, b = np.append(self.d, 0.), np.append(self.b, 0.)
        crown = lambda s: float(self.rises(s))
        for side in (1., -1.):
            # from left to right for whoever looks at this face from the water
            way = -d if side > 0. else d
            start = self.a+self.d*(self.long if side > 0. else 0.)+self.b*side*out
            at = lambda s: self.long-s if side > 0. else s
            holes = []
            for k in range(self.arches):
                mid = lo-.8+(k+.5)*room
                # round heads, pressed where the street is too low for them
                high = crown(mid)-.62-self.water
                spring = self.water+max(high-half, .25)
                rise = 1. if high-half > .25 else 1.
                w = min(half, high-.25)
                holes.append(stone.Opening(at(mid), foot, w, spring, rise, .46, out, foot=False))
            origin = np.array([*start, 0.])
            free = self.free(side)

            def line(s):
                s = at(np.asarray(s, float))
                return self.rises(s)-.12+1.14*np.any([(s > a) & (s < b) for a, b in free], 0)
            stone.pierced(m, origin, way, b*side, self.long, float(max(line(np.linspace(0., self.long, 90))))+.02, rng, holes, 1,
                          start=foot, top=line, course=(.24, .40), block=(.35, .9), cell=.2)
            # the inner face of the parapet, and its coping
            for start_, stop in free:
                long = stop-start_
                begin = start_ if side < 0. else stop
                on = lambda s: begin+np.asarray(s, float)*(1. if side < 0. else -1.)
                p = self.a+self.d*begin+self.b*side*self.half
                deck = self.rises(np.linspace(start_, stop, 60))
                stone.wall(m, np.append(p, 0.), d if side < 0. else -d, -b*side, long, float(deck.max())+1.02, rng,
                           start=float(deck.min())-.2, top=lambda s: self.rises(on(s))+1.02, course=(.24, .40), block=(.35, .9), cell=.4)
                s = np.linspace(start_, stop, int(long/1.6)+2)
                for u, v in zip(s[:-1], s[1:]):
                    p, q = (np.append(self.a+self.d*t+self.b*side*(self.half+.5*WALL), self.rises(t)+1.02) for t in (u, v))
                    stone.coping(m, p, q, WALL+.12, .12, rng)
                for s in (start_, stop):
                    self.post(m, rng, s, side)
            for k in range(self.arches+1):
                s = lo-.8+k*room
                if 0. < s < self.long:
                    self.cutwater(m, rng, s, side, out, .5*pier, foot)
        self.deck(m, rng)
        return m

    def post(self, m, rng, s, side):
        """Where a parapet ends there is a thicker stone."""
        c = np.append(self.a+self.d*s+self.b*side*(self.half+.5*WALL), 0.)
        z, r = float(self.rises(s)), .5*WALL+.09
        d, b = np.append(self.d, 0.), np.append(self.b, 0.)
        for u, n in ((d, -b), (b, d), (-d, b), (-b, -d)):
            stone.wall(m, c+n*r-u*r, u, n, 2*r, z+1.24, rng, start=z-.8, course=(.26, .42), block=(.5, .8), cell=.4)
        kit.boxes(m, [c+UP*(z+1.30)], [[r+.06, r+.06, .07]], stone.quarried(stone.LIME, rng, 1), rng, np.stack([d, b, UP], 1), .03)

    def pier(self, m, rng, s, side, deep, half=.75):
        """A pier that goes on under the houses beside the bridge."""
        out = self.half+WALL
        d, b = np.append(self.d, 0.), np.append(self.b, 0.)*side
        o = np.append(self.a+self.d*s, 0.)+b*out
        top, foot = float(self.rises(s))-.55, self.water-3.2
        cut = dict(start=foot, course=(.26, .42), block=(.4, .9), cell=.4)
        for p, n in ((o-d*half, -d), (o+d*half, d)):
            u = np.cross(UP, n)
            stone.wall(m, p if u@b > 0. else p+b*deep, u, n, deep, top, rng, **cut)
        u = np.cross(UP, b)
        stone.wall(m, o+b*deep-u*half, u, b, 2*half, top, rng, **cut)
        kit.flat(m, [o+b*q+d*p+UP*top for q, p in ((0., -half*side), (deep, -half*side), (deep, half*side), (0., half*side))], stone.LIME*.7,
                 'limestone')

    def carried(self, m, rng, side, start, stop, deep):
        """The beams from pier to pier on which those houses stand."""
        out = self.half+WALL
        d, b = np.append(self.d, 0.), np.append(self.b, 0.)*side
        o = np.append(self.a, 0.)
        s = np.arange(start+.2, stop, .55)
        z = self.rises(s)-.42
        a = o+d*s[:, None]+b*(out-.1)+UP*z[:, None]
        kit.beams(m, a, a+b*(deep+.25), .20, .24, kit.paint(OAK, rng, len(s), .14, .03), rng, cuts=4, edge=.015)
        for t in (.12, .5, .95):
            p = o+b*(out+deep*t)
            k = np.linspace(start, stop, 7)
            q = p+d*k[:, None]+UP*(self.rises(k)-.68)[:, None]
            kit.beams(m, q[:-1], q[1:], .28, .30, OAK*.85, rng, cuts=3, edge=.02)
        k = np.linspace(start, stop, 9)
        for u, v in zip(k[:-1], k[1:]):
            q = [o+d*x+b*y+UP*(float(self.rises(x))-.29) for x, y in ((u, out-.1), (u, out+deep+.2), (v, out+deep+.2), (v, out-.1))]
            kit.flat(m, q if side > 0. else q[::-1], OAK*.7, 'timber')

    def cutwater(self, m, rng, s, side, out, half, foot):
        """A pier with a sharp end, that ends in a sloping cap."""
        o = np.append(self.a+self.d*s+self.b*side*out, 0.)
        d, b = np.append(self.d, 0.), np.append(self.b, 0.)*side
        head, far = self.water+1.9, 1.25*half+.5
        tip = o+b*far
        for p, q in ((o-d*half, tip), (tip, o+d*half)):
            way = q-p
            long = float(np.linalg.norm(way))
            n = np.cross(way/long, UP)
            if n@b < 0.:
                p, way, n = q, -way, -n
            stone.wall(m, p, way/long, n, long, head, rng, start=foot, course=(.26, .42), block=(.4, .9), cell=.2)
        cap = UP*(head+.9)
        for p, q in ((o-d*half, tip), (tip, o+d*half)):
            tri = np.array([p+UP*head, q+UP*head, o+cap])
            if np.cross(tri[1]-tri[0], tri[2]-tri[0])[2] < 0.:
                tri = tri[::-1]
            kit.flat(m, tri, stone.LIME*.72, 'limestone')

    def deck(self, m, rng):
        """Worn flags between the walls."""
        s, end = -1.3, self.long+1.3
        while s < end:
            deep = float(rng.uniform(.42, .74))
            e = min(s+deep, end)
            x = -self.half
            while x < self.half-.02:
                w = min(float(rng.uniform(.5, 1.15)), self.half-x)
                if self.half-x-w < .3:
                    w = self.half-x
                z = rng.normal(0., .004, 4)
                q = [np.append(self.a+self.d*u+self.b*v, self.rises(u)+r) for (u, v), r in zip(
                    ((s+.008, x+.008), (e-.008, x+.008), (e-.008, x+w-.008), (s+.008, x+w-.008)), z)]
                kit.flat(m, np.array(q), kit.paint(stone.LIME*.55, rng, 1, .12, .03)[0], 'flagstone')
                x += w
            q = [np.append(self.a+self.d*u+self.b*v, self.rises(u)-.03) for u, v in (
                (s, -self.half), (e, -self.half), (e, self.half), (s, self.half))]
            kit.flat(m, np.array(q), [.11, .09, .07], 'loam')
            s = e
