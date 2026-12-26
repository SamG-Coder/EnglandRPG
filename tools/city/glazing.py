"""Windows of coloured glass. Each is drawn as the glaziers drew theirs, a
cartoon of the size of the window, and then cut into pieces along its lines.

The cartoon is a picture of numbers, one for each piece of glass. Its outlines
become the leads, and what lies between them flat sheets of one colour. Thin
strokes of dark paint lie on top. All designs are inventions in the manner of
their time; docs/history/york.md says what is known of the real ones."""
import copy

import cv2
import numpy as np
from scipy import ndimage
from scipy.spatial import Delaunay, cKDTree

import kit
from kit import unit
from stone import Opening
from weather import noise

LEAD = np.array([.036, .037, .039])
PAINT = np.array([.020, .015, .011])
# What is left of white light behind old glass.
GLASS = dict(white=[.50, .545, .455], pale=[.565, .575, .475], red=[.47, .014, .008], blue=[.022, .070, .40], gold=[.66, .37, .035], green=[.035, .225, .050],
             murrey=[.20, .055, .085], flesh=[.60, .43, .31], brown=[.24, .12, .045], sky=[.16, .28, .46], olive=[.20, .22, .055])
ROBES = ['green', 'gold', 'murrey', 'white', 'blue', 'red', 'olive']


class Cartoon:
    """The drawing for a window. x runs from its middle and z from its sill."""

    def __init__(self, o, pixel, seed):
        self.o, self.pixel, self.rng = o, pixel, np.random.default_rng(seed)
        self.wide, self.tall = o.half, o.top-o.sill
        nx, nz = int(np.ceil(2.*self.wide/pixel))+4, int(np.ceil(self.tall/pixel))+4
        self.x = (np.arange(nx)-.5*(nx-1))*pixel
        self.z = (np.arange(nz)-1.5)*pixel
        self.px, self.pz = np.meshgrid(self.x, self.z)
        self.ids = np.zeros((nz, nx), 'i4')
        self.names, self.strokes, self.cells = ['white'], [], {}
        self.inside = abs(self.px) < o.width(np.clip(self.pz+o.sill, o.sill+1e-3, None))+1.5*pixel
        self.inside &= self.pz < self.tall+pixel
        self.lights = [(-o.half+2.*o.half*i/max(1, o.lights), 2.*o.half/max(1, o.lights)) for i in range(max(1, o.lights))]

    # what goes on it

    def put(self, mask, name, split=0.):
        """A piece of glass, or several of one colour as large as split says."""
        where = np.nonzero(mask & self.inside)
        if not len(where[0]):
            return
        if split:
            p = np.stack([self.px[where], self.pz[where]], 1)
            lo, hi = p.min(0)-split, p.max(0)+split
            u, v = np.meshgrid(np.arange(lo[0], hi[0], split), np.arange(lo[1], hi[1], split*1.15), indexing='ij')
            seeds = np.stack([u.ravel(), v.ravel()], 1)
            seeds += self.rng.uniform(-.42, .42, seeds.shape)*split
            cell = cKDTree(seeds).query(p)[1]
            used, cell = np.unique(cell, return_inverse=True)
            self.ids[where] = len(self.names)+cell
            self.names += [name]*len(used)
        else:
            self.ids[where] = len(self.names)
            self.names.append(name)

    def shape(self, points, name, split=0., clip=None):
        p = np.asarray(points, float)
        q = np.stack([(p[:, 0]-self.x[0])/self.pixel, (p[:, 1]-self.z[0])/self.pixel], 1)
        m = np.zeros(self.ids.shape, 'u1')
        cv2.fillPoly(m, [np.rint(q*16).astype('i4')], 1, shift=4)
        m = m.astype(bool)
        self.put(m if clip is None else m & clip, name, split)

    def disc(self, x, z, r, name, rz=None, split=0., clip=None):
        m = ((self.px-x)/r)**2+((self.pz-z)/(rz or r))**2 < 1.
        self.put(m if clip is None else m & clip, name, split)

    def quarries(self, mask, a, b, names=('white', 'pale'), at=0.):
        """Lozenges, as in most plain windows."""
        i = np.floor((self.px-at)/a+self.pz/b).astype(int)
        j = np.floor((self.px-at)/a-self.pz/b).astype(int)
        where = np.nonzero(mask & self.inside)
        if not len(where[0]):
            return
        key, cell = np.unique(np.stack([i[where], j[where]], 1), axis=0, return_inverse=True)
        self.ids[where] = len(self.names)+cell.reshape(-1)
        self.names += [names[int(k)] for k in self.rng.integers(len(names), size=len(key))]

    def stroke(self, points, wide=.008):
        self.strokes.append((np.asarray(points, float), wide))

    def leaf(self, x, z, size, turn):
        """An oak leaf in dark paint."""
        t = np.linspace(0., 1., 9)
        w = .30*np.sin(np.pi*t)*(1.+.35*np.sin(t*9.5*np.pi))
        c, s = np.cos(turn), np.sin(turn)
        for k in (-1., 0., 1.):
            u, v = t*size, k*w*size
            self.stroke(np.stack([x+c*u-s*v, z+s*u+c*v], 1), .0065)

    # designs

    def border(self, light, low, high, k, wide=.085, step=.24):
        """Pieces of two colours by turns along both sides of a light."""
        a, w = light
        one, two = (('red', 'gold'), ('blue', 'gold'), ('green', 'murrey'), ('blue', 'white'))[k % 4]
        for s in (0, 1):
            lo = a+.035 if s == 0 else a+w-.035-wide
            n = max(1, int(round((high-low)/step)))
            z = np.linspace(low, high, n+1)
            for i in range(n):
                on = (self.px > lo) & (self.px < lo+wide) & (self.pz >= z[i]) & (self.pz < z[i+1])
                self.put(on, one if i % 2 else two)
            edge = lo+wide if s == 0 else lo-.028
            self.put((self.px > edge) & (self.px < edge+.028) & (self.pz >= low) & (self.pz < high), 'pale')

    def grisaille(self, light, low, high, k, a=.155, b=.215):
        """White quarries with leaves in paint and a coloured flower."""
        x, w = light
        c = x+.5*w
        on = (self.px >= x) & (self.px < x+w) & (self.pz >= low) & (self.pz < high)
        self.quarries(on, a, b, at=c)
        n = max(1, int(round((high-low)/.86)))
        for i in range(n):
            z = low+(i+.5)*(high-low)/n
            size = min(.30*w, .20)
            self.disc(c, z, size, ('red', 'blue', 'green')[(k+i) % 3], clip=on)
            for q in np.arange(4)*np.pi/2.+np.pi/4.:
                self.disc(c+.52*size*np.cos(q), z+.52*size*np.sin(q), .34*size, 'gold' if (k+i) % 2 else 'pale', clip=on)
            self.disc(c, z, .26*size, 'gold' if not (k+i) % 2 else 'red', clip=on)
            for q in (.8, 2.34, 3.9, 5.5):
                self.leaf(c+1.15*size*np.cos(q), z+1.15*size*np.sin(q), .17, q)

    def saint(self, x, z, tall, robe, cloak, k, side=1.):
        """A standing figure with a book and a sign of who it is."""
        def at(points, s=side):
            p = np.asarray(points, float)
            return np.stack([x+tall*(s*p[:, 0]+.022*np.sin(4.4*p[:, 1])), z+tall*p[:, 1]], 1)

        def spot(u, v):
            return at([(u, v)])[0]

        self.disc(*spot(0., .905), .112*tall, ('gold', 'pale', 'red', 'green')[k % 4])
        self.shape(at([(.125, .02), (.137, .02), (.149, 1.), (.135, 1.)]), 'gold')
        if k % 3 == 0:
            self.shape(at([(.10, .93), (.185, .93), (.185, .955), (.10, .955)]), 'gold')
        elif k % 3 == 1:
            self.shape(at([(.142, .93), (.20, .97), (.19, 1.04), (.14, 1.05), (.10, 1.0), (.142, 1.02), (.165, .99)]), 'gold')
        else:
            self.shape(at([(.142, .88), (.19, .96), (.142, 1.06), (.095, .96)]), 'green')
        gown = [(-.135, .80), (-.05, .848), (.05, .848), (.135, .80), (.175, .62), (.135, .43), (.150, .22), (.172, .02), (.085, .0), (.0, .022), (-.095, .0),
                (-.172, .02), (-.145, .22), (-.12, .42), (-.165, .62)]
        self.shape(at(gown), robe, .24*tall)
        over = [(-.140, .812), (-.050, .848), (-.018, .74), (.030, .61), (.142, .48), (.156, .31), (.056, .37), (-.040, .27), (-.088, .11), (-.19, .07), (-.182, .30),
                (-.198, .60)]
        self.shape(at(over), cloak, .30*tall)
        self.shape(at([(.050, .848), (.140, .812), (.202, .62), (.186, .50), (.132, .57), (.072, .73)]), cloak)
        self.shape(at([(-.03, .80), (.03, .80), (.024, .87), (-.024, .87)]), 'flesh')
        self.disc(*spot(0., .918), .056*tall, ('brown', 'pale', 'gold')[k % 3], .066*tall)
        self.disc(*spot(.002, .902), .039*tall, 'flesh', .051*tall)
        self.shape(at([(-.100, .57), (-.012, .60), (-.026, .705), (-.112, .675)]), 'white' if robe != 'white' else 'red')
        self.disc(*spot(-.040, .578), .024*tall, 'flesh', .018*tall)
        self.shape(at([(.050, .60), (.105, .625), (.070, .735), (.034, .725)]), robe)
        self.disc(*spot(.050, .755), .019*tall, 'flesh', .031*tall)
        for u in (-.055, .060):
            self.disc(*spot(u, .002), .036*tall, 'brown', .017*tall)
        t = .0040*tall+.0012
        for p in ([(-.11, .70), (-.145, .50), (-.13, .30), (-.15, .10)], [(-.02, .66), (-.07, .48), (-.08, .32)], [(.10, .46), (.03, .42), (-.05, .36)],
                  [(.07, .30), (.085, .15), (.12, .04)], [(.0, .24), (.02, .12), (.0, .03)], [(-.05, .22), (-.05, .10), (-.075, .02)], [(.14, .74), (.165, .62), (.165, .55)],
                  [(-.10, .625), (-.02, .652)], [(-.022, .915), (-.006, .917)], [(.008, .917), (.024, .915)], [(.002, .91), (.007, .893), (-.001, .889)],
                  [(-.012, .876), (.014, .876)], [(-.026, .926), (-.006, .930)], [(.008, .930), (.028, .926)]):
            self.stroke(at(p), t)
        if k % 3 != 1:
            for u in (-.018, .0, .018):
                self.stroke(at([(u, .872), (.7*u, .845)]), t)

    def panel(self, light, low, high, ground, robe, cloak, k):
        """A saint in a painted niche with a gable over it."""
        a, w = light
        c, r = a+.5*w, .5*w-.135
        tall = high-low
        on = (self.px > c-r) & (self.px < c+r) & (self.pz >= low) & (self.pz < high)
        self.put(on, ground, .27)
        post = .11*w
        for s in (-1., 1.):
            lo, hi = sorted((c+s*r, c+s*(r-post)))
            self.shape([(lo, low), (hi, low), (hi, low+.80*tall), (lo, low+.80*tall)], 'pale', .30, on)
            self.shape([(lo, low+.80*tall), (hi, low+.80*tall), (.5*(lo+hi), low+.97*tall)], 'gold', clip=on)
            m = .5*(lo+hi)
            self.stroke([[m, low+.05*tall], [m, low+.76*tall]], .007)
        self.shape([(c-r, low), (c+r, low), (c+r, low+.045*tall), (c-r, low+.045*tall)], 'gold', .22, on)
        e = r-post
        arch = [(c-e, low+.76*tall), (c-e, low+.84*tall), (c, low+tall), (c+e, low+.84*tall), (c+e, low+.76*tall)]
        inner = [(c+.86*e*np.cos(q), low+.765*tall+1.35*e*max(np.sin(q), 0.)*(1.-.18*abs(np.cos(3.*q)))) for q in np.linspace(0., np.pi, 15)]
        self.shape(arch+inner, 'pale', clip=on)
        self.disc(c, low+.945*tall, .055*w, ('red', 'blue')[ground == 'red'], clip=on)
        for s in (-1., 1.):
            self.stroke([[c+s*.93*e, low+.85*tall], [c+s*.06*e, low+.985*tall]], .007)
        self.saint(c, low+.055*tall, .74*tall, robe, cloak, k, 1. if k % 2 else -1.)

    def roundels(self, light, low, high, k, step=1.36):
        """Round pictures one over the other, as a hundred years before."""
        a, w = light
        c, r = a+.5*w, .5*w-.13
        ground = ('blue', 'red')[k % 2]
        on = (self.px > a) & (self.px < a+w) & (self.pz >= low) & (self.pz < high)
        self.put(on, ground, .21)
        n = max(1, int(round((high-low)/step)))
        for i in range(n):
            z, q = low+(i+.5)*(high-low)/n, min(r, .47*(high-low)/n)
            other = ('red', 'blue')[(k+i) % 2]
            for s in (-1., 1.):                       # leaves in the gaps
                y = z+s*.5*(high-low)/n
                self.shape([(c-.55*r, y), (c, y+.16), (c+.55*r, y), (c, y-.16)], 'green', clip=on)
                self.disc(c, y, .07, 'gold', clip=on)
            self.disc(c, z, q, 'white', clip=on)
            t = np.arctan2(self.pz-z, self.px-c)
            ring = ((self.px-c)**2+(self.pz-z)**2 < q*q) & on
            for j in range(12):
                self.put(ring & (np.floor((t+np.pi)/(2.*np.pi)*12.-1e-6) == j), ('white', 'gold')[j % 2])
            self.disc(c, z, .84*q, other, split=.27, clip=on)
            for j, u in enumerate((-.36, .30)):
                m = (k*5+i*3+j) % len(ROBES)
                robe, cloak = ROBES[m], ROBES[(m+2+j) % len(ROBES)]
                robe = 'white' if robe == other else robe
                self.saint(c+u*q, z-.66*q, 1.28*q, robe, 'pale' if cloak == other else cloak, k+i+j, -1. if j else 1.)
            self.shape([(c-.7*q, z-.66*q), (c+.7*q, z-.66*q), (c+.5*q, z-.80*q), (c-.5*q, z-.80*q)], 'green', clip=ring)
        self.border(light, low, high, k, .062, .19)

    def lattice(self, light, low, high, k, step=1.5):
        """Grey green glass with leaves, and thin coloured lines that cross."""
        a, w = light
        c, r = a+.5*w, .5*w
        on = (self.px > a) & (self.px < a+w) & (self.pz >= low) & (self.pz < high)
        self.quarries(on, .237, .30, ('white', 'white', 'pale'), at=c)
        n = max(1, int(round((high-low)/step)))
        for i in range(n):
            z, h = low+(i+.5)*(high-low)/n, .5*(high-low)/n
            u, v = abs(self.px-c)/r, abs(self.pz-z)/h
            for size, name in ((.80, ('red', 'blue')[k % 2]), (.52, ('blue', 'red')[k % 2])):
                self.put(on & (abs(u/.92+v-size) < .036), name, .26)
            self.disc(c, z, .16*w, ('gold', 'green')[i % 2], clip=on)
            self.disc(c, z, .095*w, ('blue', 'red')[(i+k) % 2], clip=on)
            for s in (-1., 1.):
                self.disc(c+s*.46*r, z+.93*h, .075*w, ('red', 'blue')[(i+k) % 2], clip=on)
            for q in np.arange(6)*np.pi/3.+.3:
                self.leaf(c+.12*np.cos(q), z+.17*np.sin(q), .19, q)
            for sx in (-1., 1.):
                for sz in (-1., 1.):
                    self.leaf(c+sx*.62*r, z+sz*.60*h, .16, np.pi/2.+sx*.7*sz)
        self.border(light, low, high, 3 if k % 2 else 0, .055, .21)

    def head(self, k, names=('red', 'blue', 'green', 'gold')):
        """The openings between the bars over the springing."""
        o = self.o
        base = o.spring-o.sill
        if o.rise is None:
            return
        over = self.inside & (self.pz >= base)
        r, w = o.rise*o.half, o.half/max(1, o.lights)
        key = np.zeros(self.ids.shape, 'i8')
        bit = 1
        for x in (np.arange(1, max(1, o.lights))/max(1, o.lights)*2-1)*o.half:
            for s in (-1., 1.):
                key += bit*((self.px-x-s*r)**2+(self.pz-base)**2 < r*r)
                bit *= 2
        for i in range(max(1, o.lights) if o.lights > 1 else 0):
            c = (2*i+1-o.lights)*w
            key += bit*((np.hypot(self.px-c-.333*w, self.pz-base) < 1.333*w) & (np.hypot(self.px-c+.333*w, self.pz-base) < 1.333*w))
            bit *= 2
        for n, q in enumerate(np.unique(key[over])):
            cells, count = ndimage.label(over & (key == q))
            for j in range(1, count+1):
                m = cells == j
                if m.sum() < 60:
                    continue
                z, x = (v.mean() for v in (self.pz[m], self.px[m]))
                far = ndimage.distance_transform_edt(m)*self.pixel
                deep = far.max()
                h = int(k+n*3+j+round(abs(x)*3.))
                self.put(m, 'pale' if deep > .09 else names[h % len(names)], .46)
                if deep > .09:
                    self.put(m & (far > .30*deep), names[h % len(names)], .36)
                    i, l = np.unravel_index(np.argmax(far), far.shape)
                    self.disc(self.x[l], self.z[i], .52*deep, names[(h+1) % len(names)], clip=m)
                    self.disc(self.x[l], self.z[i], .26*deep, 'gold' if names[(h+1) % len(names)] != 'gold' else 'white', clip=m)

    # and how it is made

    def cut(self):
        """Corners of the glass, triangles with their piece, and the leads."""
        ids = self.ids.copy()
        ids[~self.inside] = -1
        _, small = np.unique(ids, return_inverse=True)
        small = small.reshape(ids.shape)
        # crumbs go to whatever lies beside them
        size = np.bincount(small.ravel())
        crumbs = size[small] < max(10, (.030/self.pixel)**2)
        if crumbs.any():
            i, j = ndimage.distance_transform_edt(crumbs, return_distances=False, return_indices=True)
            ids = ids[i, j]
        chains = trace(ids)
        lines = []
        for c in chains:
            shut = (c[0] == c[-1]).all()
            q = cv2.approxPolyDP(c[:, None].astype('f4'), 1.05, False)[:, 0]
            if shut and len(q) < 4:
                q = c[np.linspace(0, len(c)-1, 5).astype(int)].astype('f4')
            lines.append(q)
        lines = settle(lines, .16/self.pixel)
        points, where = np.unique(np.concatenate(lines), axis=0, return_inverse=True)
        tri = Delaunay(points).simplices
        mid = points[tri].mean(1)
        i, j = (np.clip(mid[:, k].astype(int), 0, ids.shape[1-k]-1) for k in (1, 0))
        own = ids[i, j]
        area = np.cross(np.c_[points[tri[:, 1]]-points[tri[:, 0]], np.zeros(len(tri))], np.c_[points[tri[:, 2]]-points[tri[:, 0]], np.zeros(len(tri))])[:, 2]
        some = (own >= 0) & (abs(area) > .05)
        tri, own, area = tri[some], own[some], area[some]
        tri = np.where((area < 0.)[:, None], tri[:, ::-1], tri)
        spot = lambda p: np.stack([self.x[0]+(p[:, 0]-.5)*self.pixel, self.z[0]+(p[:, 1]-.5)*self.pixel], 1)
        leads = []
        for q in lines:
            m = .5*(q[:-1]+q[1:])
            d = q[1:]-q[:-1]
            n = np.stack([-d[:, 1], d[:, 0]], 1)/np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
            side = [ids[tuple(np.clip((m+s*.6*n)[len(m)//2, ::-1].astype(int), 0, np.array(ids.shape)-1))] for s in (-1., 1.)]
            if min(side) >= 0:
                leads.append(spot(q.astype(float)))
        return spot(points.astype(float)), tri, own, leads

    def lay(self, mesh, deep=0., seed=0):
        """The finished glass. x along it, z up, and the room on the side of +y."""
        o, rng = self.o, self.rng
        p, tri, own, leads = self.cut()
        pieces, own = np.unique(own, return_inverse=True)
        tone = np.array([GLASS[self.names[k]] for k in pieces])*np.exp(rng.normal(0., .16, (len(pieces), 1)))*np.exp(rng.normal(0., .05, (len(pieces), 3)))
        middle = np.zeros((len(pieces), 3))
        for k in range(2):
            middle[:, 2*k] = np.bincount(own, p[tri].mean(1)[:, k], len(pieces))/np.bincount(own, minlength=len(pieces))
        # three hundred rains and the smoke of the candles
        tone *= (1.-.42*noise(middle+[seed*3.7, 0., 0.], .8, 71)-.16*noise(middle, .21, 72))[:, None]
        corner, there = np.unique(np.stack([tri.ravel(), np.repeat(own, 3)], 1), axis=0, return_inverse=True)
        at = np.stack([p[corner[:, 0], 0], np.full(len(corner), deep), p[corner[:, 0], 1]+o.sill], 1)
        lean = rng.normal(0., .02, (len(pieces), 2))[corner[:, 1]]
        n = unit(np.stack([lean[:, 0], np.ones(len(corner)), lean[:, 1]], 1))
        mesh.add(at, n, at[:, [0, 2]], np.clip(tone[corner[:, 1]], 0., .95), 'pane', there.reshape(-1, 3)[:, ::-1], .16, .93)
        for lines, rgb, lift in ((leads, LEAD, .0045), ([s for s, _ in self.strokes], PAINT, .0030)):
            for k, q in enumerate(lines):
                self.strip(mesh, q, .011 if lift > .004 else self.strokes[k][1], rgb, deep+lift)
        return mesh

    def strip(self, mesh, q, wide, rgb, y):
        """A band along a line, as seen from the room."""
        if len(q) < 2:
            return
        d = np.diff(q, axis=0)
        n = np.stack([-d[:, 1], d[:, 0]], 1)/np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        shut = np.allclose(q[0], q[-1])
        a = np.concatenate([n[-1:] if shut else n[:1], n])
        b = np.concatenate([n, n[:1] if shut else n[-1:]])
        m = a+b
        m = m/np.maximum((m*m).sum(1), .7)[:, None]*wide          # mitred, but never far out
        s = np.concatenate([q-m, q+m])
        k, c = len(q), np.arange(len(q)-1)
        f = np.concatenate([np.stack([c, c+k, c+k+1], 1), np.stack([c, c+k+1, c+1], 1)])
        p = np.stack([s[:, 0], np.full(2*k, y), s[:, 1]+self.o.sill], 1)
        mesh.add(p, np.tile([0., 1., 0.], (2*k, 1)), s, np.tile(rgb, (2*k, 1)), 'plain', f, .5)


def trace(ids):
    """Lines between the pieces, from one place where three meet to the next, in
    corners of the picture."""
    h, w = ids.shape
    i, j = np.nonzero(ids[1:] != ids[:-1])
    a = np.stack([j, i+1, j+1, i+1], 1)
    i, j = np.nonzero(ids[:, 1:] != ids[:, :-1])
    b = np.stack([j+1, i, j+1, i+1], 1)
    e = np.concatenate([a, b])
    code = lambda x, y: y*(w+1)+x
    u, v = code(e[:, 0], e[:, 1]), code(e[:, 2], e[:, 3])
    near = {}
    for k, (p, q) in enumerate(zip(u.tolist(), v.tolist())):
        near.setdefault(p, []).append((q, k))
        near.setdefault(q, []).append((p, k))
    used = np.zeros(len(e), bool)
    out = []

    def walk(p, q, k):
        line = [p, q]
        used[k] = True
        while len(near[q]) == 2:
            nxt = next(((r, m) for r, m in near[q] if not used[m]), None)
            if nxt is None:
                break
            q, k = nxt
            used[k] = True
            line.append(q)
        c = np.array(line)
        out.append(np.stack([c % (w+1), c//(w+1)], 1))

    for p, all_ in near.items():
        if len(all_) != 2:
            for q, k in all_:
                if not used[k]:
                    walk(p, q, k)
    for p, all_ in near.items():
        for q, k in all_:
            if not used[k]:
                walk(p, q, k)
    return out


def settle(lines, most):
    """Put more points on the lines until every stretch is the side of a triangle."""
    cut = []
    for q in lines:
        long = np.linalg.norm(np.diff(q, axis=0), axis=1)
        rows = [q[:1]]
        for a, b, d in zip(q[:-1], q[1:], long):
            n = max(1, int(np.ceil(d/most)))
            rows.append(a+(b-a)*(np.arange(1, n+1)/n)[:, None])
        cut.append(np.concatenate(rows).astype('f4'))
    for _ in range(7):
        points, there = np.unique(np.concatenate(cut), axis=0, return_inverse=True)
        there = there.reshape(-1)
        t = np.sort(Delaunay(points).simplices, 1)
        n = len(points)
        sides = np.unique(np.concatenate([t[:, 0].astype('i8')*n+t[:, 1], t[:, 1].astype('i8')*n+t[:, 2], t[:, 0].astype('i8')*n+t[:, 2]]))
        k, new, missing = 0, [], 0
        for q in cut:
            i = there[k:k+len(q)].astype('i8')
            k += len(q)
            key = np.minimum(i[:-1], i[1:])*n+np.maximum(i[:-1], i[1:])
            at = np.minimum(np.searchsorted(sides, key), len(sides)-1)
            bad = np.nonzero(sides[at] != key)[0]
            bad = bad[np.linalg.norm(q[bad+1]-q[bad], axis=1) > 1.2]
            missing += len(bad)
            new.append(np.insert(q, bad+1, .5*(q[bad]+q[bad+1]), axis=0) if len(bad) else q)
        cut = new
        if not missing:
            break
    return cut


# Panels. A glazier used one cartoon again and again, and so do we.

SAINTS, LEAVES, ROUNDS = 12, 3, 5
WIDE, SAINT, LEAF = 1.11, 1.77, .74             # metres of a panel, for lights a little over a metre wide
PLATE, DISC = (1.66, 1.5), (1.52, 1.40)


def sheet(wide, tall, pixel, seed):
    c = Cartoon(Opening(0., 0., .5*wide, tall, None), pixel, seed)
    c.inside = (abs(c.px) < .5*wide) & (c.pz > 0.) & (c.pz < tall)
    c.lights = [(-.5*wide, wide)]
    return c


def bar(mesh, wide):
    """The iron that carries the panel."""
    kit.rods(mesh, [[-.5*wide, .022, 0.]], [[.5*wide, .022, 0.]], .012, [.05, .047, .044], 'iron', 5, .7)
    return mesh


def saint(k):
    c = sheet(WIDE, SAINT, .0068, 300+k)
    ground = ('red', 'blue')[k % 2]
    m = (k*3+k//4) % len(ROBES)
    robe, cloak = ROBES[m], ROBES[(m+3+k % 3) % len(ROBES)]
    c.panel(c.lights[0], .0, SAINT, ground, 'white' if robe == ground else robe, 'pale' if cloak == ground else cloak, k)
    c.border(c.lights[0], 0., SAINT, k, .068, .222)
    return bar(c.lay(kit.Mesh(), seed=k), WIDE)


def leaves(k):
    c = sheet(WIDE, LEAF, .0068, 330+k)
    c.grisaille(c.lights[0], 0., LEAF, k, .185, .247)
    c.border(c.lights[0], 0., LEAF, k, .068, .247)
    return bar(c.lay(kit.Mesh(), seed=k), WIDE)


def plate(k):
    c = sheet(*PLATE, .0085, 350+k)
    c.lattice(c.lights[0], 0., PLATE[1], k)
    return bar(c.lay(kit.Mesh(), seed=k), PLATE[0])


def round_picture(k):
    c = sheet(*DISC, .0080, 360+k)
    c.roundels(c.lights[0], 0., DISC[1], k)
    return bar(c.lay(kit.Mesh(), seed=k), DISC[0])


def crown(o, salt, pixel=.010, names=('red', 'blue', 'green', 'gold')):
    """What fills the bars over the springing of a window of several lights."""
    q = copy.copy(o)
    q.sill = o.spring-.02
    c = Cartoon(q, pixel, 380+salt)
    c.head(salt, names)
    return c.lay(kit.Mesh(), seed=salt)
