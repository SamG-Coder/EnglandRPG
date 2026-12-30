"""What lies behind the houses of York, where nobody comes but whom one sees over
the fences, from the walls and from the bars: to each house its own long plot
with a yard, a shed, beds of leeks and colewort and some trees, the larger
gardens and paddocks between the streets, and the courts of the great closes.

Plan divides the ground and knows nothing of meshes: it is drawn and tested by
itself. Everything here is a reasonable reconstruction. That the plots were long
and narrow, that people kept gardens, middens and wells in them and that the
friars had orchards is known; where which fence stood is not."""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree

import town
from weather import noise

STEP = .5                       # metres to a cell of the plan
YARD, BED, GRASS, PATH, ORCHARD, COURT, MEADOW, CHIPS = range(1, 9)
NAMES = 'nothing', 'yard', 'beds', 'grass', 'path', 'orchard', 'court', 'meadow', 'chips of stone'
LONGEST = 25., 48.              # metres that a plot may reach behind the house
PALE, HURDLE, HEDGE = range(3)
PIECE = {PALE: (2., 1., .5), HURDLE: (1.85, ), HEDGE: (2.1, )}
BEDS = 2.4, 3.3, 4.4, 5.8       # how long the beds are of which there are copies
GREEN = GRASS, ORCHARD, MEADOW
WORKS = dict(Minster=((-132., -55.), (18., 21.)), Castle=((-35.5, -844.), (9.5, 12.)))      # where masons work: the middle, and half its size
SHED, HALL = range(2)           # low buildings, and houses of two storeys


def loose(p, size, seed):
    """Noise for what feet have worn bare. It lies on a grid, and that is turned,
    so that no patch ends along x or y."""
    x, y = np.asarray(p, float).T[:2]
    return noise(np.stack([.83*x-.56*y, .56*x+.83*y, 0.*x], 1), size, seed)


def away(p, line):
    """Metres from points to a line of several pieces."""
    out = np.full(len(p), np.inf)
    for a, b in zip(line[:-1], line[1:]):
        t = np.clip((p-a)@(b-a)/((b-a)@(b-a)), 0., 1.)
        out = np.minimum(out, np.hypot(*(p-a-t[:, None]*(b-a)).T))
    return out


def dice(*q):
    """A number from zero to one that belongs to these whole numbers."""
    h = np.zeros(np.broadcast(*q).shape, 'u8')+np.uint64(1368)
    with np.errstate(over='ignore'):
        for v in q:
            h = (h ^ np.asarray(v, 'i8').astype('u8'))*np.uint64(0x9E3779B97F4A7C15)
            h ^= h >> np.uint64(29)
        h = h*np.uint64(0xBF58476D1CE4E5B9)
    return ((h >> np.uint64(20)) & np.uint64(0xffffff)).astype(float)/16777216.


class Plan:
    """The ground behind the houses, a cell for every half metre.

    houses are the rows of City.footprints. away, side and over are maps with the
    same cells: metres to the open street, out of the walls, and above a river.
    closes are the polygons of the great precincts and gates their entrances.
    taken is ground on which something stands, walls are lines of masonry with
    their thickness, trodden are ways as town.TRODDEN has them, and kinds say how wide and deep the sheds and the houses
    are of which there are copies."""

    def __init__(self, houses, away, side, over, closes=None, gates=None, taken=(), walls=(), kinds=(((5., 3.4), ), ((6., 5.), )),
                 trodden=()):
        self.lower = np.asarray(town.LOWER, float)
        self.size = away.shape
        self.houses = np.asarray(houses, float)
        self.away, self.side, self.over = away, side, over
        self.use = np.zeros(self.size, 'u1')
        self.owner = np.zeros(self.size, 'i4')
        self.fences, self.beds, self.things, self.sheds, self.trees = [], [], [], [], []
        self.marked = np.zeros(self.size, bool)
        self.paved = np.zeros(self.size, bool)
        self.kinds = [np.asarray(q, float).reshape(-1, 2) for q in kinds]
        self.used = [np.zeros(len(q), int) for q in self.kinds]
        self.built = self.drawn([_box(q[:2], q[2:4], q[4:6]) for q in self.houses]+[q for q in taken if len(q) > 2])
        bank = abs(side) < town.BANK+1.5
        # Outside of them the ditch is broader.
        self.shut = (away < .55) | self.built | bank | ((side > 0.) & (side < 25.)) | (over < 1.3)
        walls = self.drawn([town.band(np.asarray(line, float), thick) for line, thick in walls])
        self.shut |= walls
        self.solid = self.built | walls
        for k, (half, line) in enumerate(trodden):
            self.trodden(line, half, k)
        self.closes = {k: self.drawn([v]) for k, v in (closes or {}).items()}
        every = np.any(list(self.closes.values()), 0) if self.closes else np.zeros(self.size, bool)
        self.churchyards(every)
        self.plots(every)
        self.between(every)
        for name, inside in self.closes.items():
            self.court(name, inside, np.asarray((gates or {}).get(name, ())).reshape(-1, 2))
        if 'Minster' in self.closes:
            import close             # which asks this file what there is
            close.ground(self)
        # What stands on the ground does not change it below its edges.
        far, near = ndimage.distance_transform_edt(self.use == 0, return_indices=True)
        rim = self.built & (self.use == 0) & (far*STEP < 1.8)
        self.use[rim] = self.use[near[0][rim], near[1][rim]]
        # The sheets of the ground cannot draw bare specks and seams. They would
        # come and go with the size of its cells, so grass grows there.
        bare = (self.use > 0) & ~np.isin(self.use, GREEN)
        self.broad = ndimage.binary_opening(bare, np.ones((3, 3)))
        self.seen = np.where(bare & ~self.broad, GRASS, self.use)

    # the map

    def cell(self, p):
        i = np.floor((np.asarray(p, float)-self.lower)/STEP).astype(int)
        return np.clip(i[..., 0], 0, self.size[0]-1), np.clip(i[..., 1], 0, self.size[1]-1)

    def drawn(self, polygons):
        image = Image.new('1', self.size)
        pen = ImageDraw.Draw(image)
        for q in polygons:
            pen.polygon([tuple((np.asarray(p, float)-self.lower)/STEP-.5) for p in q], fill=1)
        return np.asarray(image).T.copy()

    def trodden(self, line, half, seed):
        """A way that people take where no street is. Nothing stands on it."""
        line = np.asarray(line, float)
        s = np.append(0., np.cumsum(np.hypot(*np.diff(line, axis=0).T)))
        t = np.arange(0., s[-1], .3)
        p = np.stack([np.interp(t, s, line[:, k]) for k in (0, 1)], 1)
        d = np.stack([np.interp(t+3., s, line[:, k])-np.interp(t-3., s, line[:, k]) for k in (0, 1)], 1)
        d /= np.hypot(*d.T)[:, None]
        # It is as wide as people need, here more and there less.
        wide = half*(.75+.6*noise(np.column_stack([p, 0.*t]), 7., 435))
        way = np.zeros(self.size, bool)
        for u in np.arange(-1., 1.01, .1):
            way[self.cell(p+(u*wide+.45*np.sin(t/4.3+seed))[:, None]*np.stack([-d[:, 1], d[:, 0]], 1))] = True
        way &= ~self.solid & (self.away >= .55) & (self.over > .4) & (self.owner == 0)
        self.use[way], self.owner[way], self.shut[way] = PATH, 3000000+seed, True

    def _there(self, grid, q):
        inside = ((q > self.lower) & (q < self.lower+STEP*np.array(self.size))).all(-1)
        return np.where(inside, grid[self.cell(q)], 0)

    def at(self, x, y):
        """What the ground is used for at a point, with ragged edges."""
        p = np.stack([x, y, 0.*x], 1)
        return self._there(self.seen, np.stack([x+1.1*(noise(p, 1.7, 401)-.5), y+1.1*(noise(p, 1.7, 402)-.5)], 1))

    def parcels(self, p):
        """The number of the plot in which a point lies."""
        return self._there(self.owner, p[:, :2])

    def stones(self, x, y):
        """Where the ways of the churchyard are paved."""
        return self._there(self.paved, np.stack([x, y], -1)) > 0

    def fine(self, x, y, reach=1.6):
        """Where the ground needs a finer sheet than under grass."""
        if not hasattr(self, 'detail'):
            self.detail = ndimage.distance_transform_edt(~self.broad) < reach/STEP
        return self._there(self.detail, np.stack([x, y], -1)) > 0

    def free(self, q, reach):
        """Whether nothing stands within so many metres of a point."""
        a = np.arange(8)*.25*np.pi
        ring = np.asarray(q, float)+np.concatenate([[[0., 0.]], reach*np.stack([np.cos(a), np.sin(a)], 1)])
        return not self.shut[self.cell(ring)].any()

    def build(self, sort, middle, along, wide, deep, scale, number, room=.5):
        """Put up a building of one of the kinds if its ground is free. Its front
        is on the right of along."""
        s, t = (q.ravel() for q in np.meshgrid(np.linspace(-1., 1., max(3, int(wide*scale/.45))), np.linspace(-1., 1., max(3, int(deep*scale/.45))),
                                               indexing='ij'))
        d = np.asarray(along, float)
        e = np.array([-d[1], d[0]])
        ring = np.asarray(middle, float)+s[:, None]*d*(.5*wide*scale+room)+t[:, None]*e*(.5*deep*scale+room)
        if self.shut[self.cell(ring)].any():
            return False
        i, j = self.cell(np.asarray(middle, float)+s[:, None]*d*.5*wide*scale+t[:, None]*e*.5*deep*scale)
        self.built[i, j] = self.shut[i, j] = True
        self.sheds.append(dict(sort=sort, kind=number, at=np.asarray(middle, float), along=d, scale=scale))
        self.used[sort][number] += 1
        return True

    def pick(self, sort, room, r):
        """One of the kinds that is not wider than the room, seldom used ones first."""
        k = np.flatnonzero(self.kinds[sort][:, 0] <= room)
        if not len(k):
            return None
        k = k[np.argsort(self.used[sort][k], kind='stable')][:max(1, len(k)//2)]
        return int(k[int(r*len(k))])

    def churchyards(self, closes):
        """Round each parish church grass over the graves, a fence and a tree."""
        for i, (x, y, dx, dy, a, b) in enumerate(self.houses):
            if b < 4.5 or a < 5. or a > 40. or closes[self.cell((x, y))]:
                continue
            c, d = np.array([x, y]), np.array([dx, dy])
            e = np.array([-dy, dx])
            u, v = a+4.+3.*float(dice(i, 441)), b+4.5+3.5*float(dice(i, 442))
            yard = self.drawn([_box(c, d, (u, v))]) & ~self.shut & (self.owner == 0) & (self.away > .9)
            # On the other side of a street there is none.
            parts, _ = ndimage.label(yard | self.drawn([_box(c, d, (a, b))]))
            yard &= parts == parts[self.cell(c)]
            self.use[yard], self.owner[yard] = MEADOW, 2000000+i
            for way, off, long in ((d, -v*e-u*d, 2.*u), (d, v*e-u*d, 2.*u), (e, -u*d-v*e, 2.*v), (e, u*d-v*e, 2.*v)):
                self.line(c+off, way, long, 600000+i, (1., 0., 0.))
            for k in range(3):
                q = c+d*u*(1.7*float(dice(i, 443, k))-.85)+e*(v-1.6)*(1. if k % 2 else -1.)
                if self.free(q, 1.6) and yard[self.cell(q)]:
                    self.trees.append((q, i*7+k))

    # the plots of the houses

    def plots(self, closes):
        """Every house gets the ground behind it as far as the next one reaches."""
        h = self.houses
        c, d, a, b = h[:, :2], h[:, 2:4], h[:, 4], h[:, 5]
        back = np.stack([-d[:, 1], d[:, 0]], 1)
        front = c-back*(b+1.)[:, None]
        # Churches and what stands alone have none.
        on = (a < 5.) & (b < 4.6) & (self.away[self.cell(front)] < 1.2) & ~self._water(front)
        n = np.flatnonzero(on)
        self.rows = n
        most = LONGEST[0]+(LONGEST[1]-LONGEST[0])*noise(np.column_stack([c, 0.*a]), 70., 411)
        deep = np.zeros(len(h))
        live = on.copy()
        u = np.linspace(-1., 1., 17)
        shut = self.shut | closes
        for t in np.arange(0., LONGEST[1], STEP):
            ids = np.flatnonzero(live & (t < most))
            if not len(ids):
                break
            p = c[ids, None]+back[ids, None]*(b[ids]+.3+t)[:, None, None]+d[ids, None]*(a[ids, None]*u)[..., None]
            cell = self.cell(p)
            # What stands right behind a house may be its own corner.
            bad = shut[cell] & (t > .6) | (self.owner[cell] > 0) & (self.owner[cell] != ids[:, None]+1)
            stop = bad.mean(1) > .22
            live[ids[stop]] = False
            ids, cell, bad = ids[~stop], (cell[0][~stop], cell[1][~stop]), bad[~stop]
            deep[ids] = t+STEP
            free = ~shut[cell] & (self.owner[cell] == 0)
            self.owner[cell[0][free], cell[1][free]] = np.broadcast_to(ids[:, None]+1, free.shape)[free]
        self.deep = deep
        self.long = deep
        # whose right side is whose left one
        right, left = c+d*a[:, None], c-d*a[:, None]
        tree = cKDTree(left[n])
        gap, k = tree.query(right[n])
        beside = np.full(len(h), -1)
        ok = (gap < 1.2) & ((d[n]*d[n[k]]).sum(1) > .5) & (n[k] != n)
        beside[n[ok]] = n[k[ok]]
        taken = np.zeros(len(h), bool)
        taken[beside[beside >= 0]] = True
        for i in n:
            if deep[i] < 2.5:
                continue
            self.furnish(i, c[i], d[i], back[i], a[i], b[i], deep[i])
        # Fences come last, so that each of them knows what lies on both sides.
        for i in n:
            if beside[i] < 0:
                self.line(right[i]+back[i]*(b[i]+.1), back[i], deep[i], i)
            elif dice(i, 421) > .30:
                j = beside[i]
                way = back[i]+back[j]
                self.line(right[i]+back[i]*(b[i]+.1), way/np.hypot(*way), max(deep[i], deep[j]), i)
            if not taken[i]:
                self.line(left[i]+back[i]*(b[i]+.1), back[i], deep[i], i+100000)
        for i in n:
            if deep[i] > 3.:
                self.line(left[i]+back[i]*(b[i]+.3+deep[i]), d[i], 2.*a[i], i+200000)

    def _water(self, p):
        return self.away[self.cell(p)] < 0.

    def paint(self, o, d, e, u, v, kind, only=None):
        """Use the rectangle from u[0] to u[1] along d and v along e from o."""
        s = np.arange(u[0], u[1], .35)
        t = np.arange(v[0], v[1], .35)
        if not len(s) or not len(t):
            return
        s, t = (q.ravel() for q in np.meshgrid(s, t, indexing='ij'))
        i, j = self.cell(o+s[:, None]*d+t[:, None]*e)
        free = ~self.shut[i, j]
        if only is not None:
            free &= only[i, j]
        self.use[i[free], j[free]] = kind

    def furnish(self, i, c, d, back, a, b, deep):
        """Yard, shed, beds and trees of one plot, from the house backwards."""
        o = c+back*(b+.3)
        r = lambda k: float(dice(i, k))
        hand = 1. if r(1) < .5 else -1.
        yard = min(deep, 5.+4.5*r(2))
        # a kitchen or workshop along one side, with its gable to the house
        shed = False
        if deep > 8. and r(3) < .52:
            start = 1.1+2.6*r(4)
            size = .86+.18*r(6)
            k = self.pick(SHED, min(deep-start-.5, 8.2)/size, r(5))
            if k is not None:
                wide, thick = self.kinds[SHED][k]
                at = o+back*(start+.5*wide*size)+d*hand*(a-.5*thick*size-.35)
                shed = self.build(SHED, at, -back*hand, wide, thick, size, k, .15)
            if shed:
                yard = min(deep, max(yard, start+wide*size+.6))
        self.paint(o, d, back, (-a, a), (0., deep), GRASS)
        self.paint(o, d, back, (-a, a), (0., yard), YARD)
        way = -hand
        rest = deep-yard
        if rest > 3.5:
            self.paint(o, d, back, tuple(sorted((way*(a-.25), way*(a-1.25)))), (yard-.5, deep-(2.5 if rest > 9. else 0.)), PATH)
        # the middle of the ground beside the path
        wide = 2.*a-2.0
        if rest > 3.5 and wide > 2.2 and r(8) < .84:
            # Everybody has his own measure, and here and there lies nothing.
            step, bare = 1.55+.40*r(14), .04+.26*r(15)**2
            many = int(min((rest-1.)/step, 3.+9.*r(9)))
            size = min(BEDS, key=lambda q: abs(q-wide))
            for k in range(many):
                t = yard+.9+step*k
                if dice(i, 31, k) < bare:
                    continue
                p = o+d*(-way*.62)+back*t
                self.bed(p, d, size, float(np.clip(wide/size, .84, 1.12)), int(i)*8+k//3)
            self.paint(o, d, back, tuple(sorted((-way*(a-.2), way*(a-1.2)))), (yard+.1, yard+.6+step*many), BED)
            yard += .6+step*many
            rest = deep-yard
        if rest > 5.:
            self.paint(o, d, back, (-a, a), (yard, deep), ORCHARD)
            for k in range(int(rest*a/34.)+1):
                q = o+back*(yard+1.8+(rest-3.)*dice(i, 41, k))+d*(a-1.4)*(2.*dice(i, 42, k)-1.)
                if self.free(q, 1.):
                    self.trees.append((q, i*7+k))
        # what stands and lies in the yard
        side = d*way*(a-.9)
        t = .9+.8*r(11)
        for kind, much, room in (('Cask', .24, .8), ('Logs', .34, 1.2), ('Midden', .30, 1.7), ('Basket', .12, .7), ('Lean-to', .22, 2.2), ('Well', .055, 1.7)):
            if t+room > min(deep, 9.):
                break
            if dice(i, 51, len(kind)) < much:
                at = o+back*(t+.5*room)+(side*(.72 if room > 1.5 else 1.) if shed or kind != 'Well' else 0.*side)
                if self.free(at, .5*room-.2):
                    # A roof on posts leans towards the fence.
                    self.things.append((kind, at, back*-way if kind == 'Lean-to' else back if dice(i, 52) < .5 else d, i))
                    t += room+.4
        if rest > 5. and r(12) < .16:
            at = o+back*(yard+.45*rest)
            if self.free(at, 1.5):
                self.things.append(('Stack' if r(13) < .4 else 'Washing', at, d if 2.*a > 5.2 else back, i))

    def bed(self, p, d, size, scale, sort):
        """A bed, if all of its ground is free. None is quite like its neighbour."""
        i, j = self.cell(p)
        r = [float(dice(int(i), int(j), k))-.5 for k in (71, 72, 73, 74)]
        d = d+.05*r[0]*np.array([-d[1], d[0]])
        d = d/np.hypot(*d)
        e = np.array([-d[1], d[0]])
        p, scale = p+.34*r[1]*d+.12*r[2]*e, scale*(1.+.11*r[3])
        q = p+np.array([[s*.5*size*scale, t] for s in (-1., -.3, .3, 1.) for t in (-.55, .55)])@np.stack([d, e])
        i, j = self.cell(q)
        if (self.shut[i, j]).any():
            return False
        self.beds.append((*p, *d, size, scale, sort))
        return True

    # fences

    def line(self, start, way, long, number, kinds=(.42, .36, .22), check=True):
        """A fence from a point on, piece by piece, where the ground is free and
        no other one stands."""
        r = dice(number, 61)
        kind = PALE if r < kinds[0] else HURDLE if r < kinds[0]+kinds[1] else HEDGE
        s, own = 0., []
        across = np.array([-way[1], way[0]])
        while s < long-.35:
            size = next((q for q in PIECE[kind] if q <= long-s+.3), PIECE[kind][-1])
            t = np.linspace(.12, .88, max(2, int(size/.4)))*size
            p = start+way*(s+t)[:, None]+across*.10*np.sin(1.3*(s+t)+number)[:, None]
            i, j = self.cell(p)
            s += size
            if check and (self.shut[i, j]).any() or self.marked[i, j].mean() > .34:
                continue
            m = start+way*(s-.5*size)+across*.10*np.sin(1.3*(s-.5*size)+number)
            self.fences.append((*m, *way, kind, size, number))
            own.append((i, j))
        # Only now, else each piece would be in the way of the next one.
        for i, j in own:
            for u in (-1, 0, 1):
                for v in (-1, 0, 1):
                    self.marked[np.clip(i+u, 0, self.size[0]-1), np.clip(j+v, 0, self.size[1]-1)] = True

    # the ground between the streets

    def between(self, closes):
        """Larger gardens, orchards and paddocks where no plot reaches."""
        rest = ~self.shut & (self.owner == 0) & ~closes & (self.away > 1.2) & (self.side < 0.)
        rest = ndimage.binary_opening(rest, np.ones((5, 5)))
        self.cloth = True
        self.divide(rest, 71, (700., 2100.), (.30, .27, .33))

    def divide(self, mask, salt, areas, shares):
        """Cut a piece of land with fences into parts with a use of their own."""
        coarse = mask[:self.size[0]//2*2, :self.size[1]//2*2].reshape(self.size[0]//2, 2, self.size[1]//2, 2).all((1, 3))
        label, count = ndimage.label(coarse)
        i, j = np.nonzero(coarse)
        p = self.lower+(np.stack([i, j], 1)+.5)*2.*STEP
        order = np.argsort(label[i, j], kind='stable')
        ends = np.searchsorted(label[i, j][order], np.arange(1, count+2))
        self.last = salt*1000
        for k in range(count):
            own = p[order[ends[k]:ends[k+1]]]
            if len(own) > 45:
                self.cut(own, mask, areas, shares, 0)

    def cut(self, p, mask, areas, shares, depth):
        self.last += 1
        number = self.last
        r = lambda k: float(dice(number, k))
        c = p.mean(0)
        w, v = np.linalg.eigh(np.cov((p-c).T))
        d = v[:, 1]                          # the longer way
        s = (p-c)@d
        if len(p) < areas[0]+(areas[1]-areas[0])*r(1) or np.ptp(s) < 24.:
            return self.parcel(p, d, number, shares)
        turn = .16*(r(2)-.5)
        d = np.array([d[0]*np.cos(turn)-d[1]*np.sin(turn), d[0]*np.sin(turn)+d[1]*np.cos(turn)])
        e = np.array([-d[1], d[0]])
        s, t = (p-c)@d, (p-c)@e
        at = np.quantile(s, .5+.22*(r(3)-.5))
        there = t[abs(s-at) < 1.1]
        if len(there):
            lo, hi = there.min()-.5, there.max()+.5
            o = c+d*at
            self.line(o+e*lo, e, hi-lo, number+300000, (.18, .30, .52))
            if depth < 2:
                self.paint(o, d, e, (.7, 1.9), (lo, hi), PATH, mask)
        for own in (p[s < at], p[s >= at]):
            if len(own) > 20:
                self.cut(own, mask, areas, shares, depth+1)

    def parcel(self, p, d, number, shares):
        """One of the larger gardens."""
        r = float(dice(number, 5))
        e = np.array([-d[1], d[0]])
        i, j = self.cell(p)
        cells = np.zeros(self.size, bool)
        for u in (-1, 0):
            for v in (-1, 0):
                cells[i+u, j+v] = True
        cells &= ~self.shut & (self.use != PATH)
        kind = BED if r < shares[0] else ORCHARD if r < shares[0]+shares[1] else GRASS
        self.use[cells & (self.use == 0)] = kind if kind != BED else GRASS
        self.owner[cells & (self.owner == 0)] = 1000000+number
        c = p.mean(0)
        s, t = (p-c)@d, (p-c)@e
        inner = ndimage.binary_erosion(cells, iterations=2)
        if kind == BED:
            # in quarters, with ways between them
            m, end = -1, s.min()+.6
            while end < s.max()-3.:
                m += 1
                # each row of them is as long, as close and as full as its owner wants it
                size = BEDS[1+int(3.*dice(number, 84, m))]
                step, empty = 1.55+.45*dice(number, 85, m), .06+.40*dice(number, 86, m)**2
                u, end = end+.5*size, end+size+.7+1.3*dice(number, 87, m)**2
                for k, v in enumerate(np.arange(t.min()+1.1+1.2*dice(number, 88, m), t.max()-1., step)):
                    q = c+d*u+e*v
                    ring = q+np.array([[a*.5*size, b] for a in (-1., 0., 1.) for b in (-.7, .7)])@np.stack([d, e])
                    if not inner[self.cell(ring)].all() or dice(number, 81, m, k//5) < empty:
                        continue
                    if self.bed(q, d, size, 1., number*64+(m*5+k//(3+m % 3)) % 64):
                        self.paint(q, d, e, (-.5*size-.45, .5*size+.45), (-.8, .8), BED, cells)
        elif kind == ORCHARD:
            for m, u in enumerate(np.arange(s.min()+2.5, s.max()-1., 6.2)):
                for k, v in enumerate(np.arange(t.min()+2.5, t.max()-1., 6.2)):
                    q = c+d*(u+3.2*(dice(number, 91, m, k)-.5))+e*(v+3.2*(dice(number, 92, m, k)-.5))
                    if inner[self.cell(q)] and dice(number, 93, m, k) < .74:
                        self.trees.append((q, number*31+m*7+k))
        elif self.cloth and len(p) > 260 and dice(number, 6) < .14:
            # frames on which the walkers stretch their cloth
            for k, v in enumerate(np.arange(t.min()+4., t.max()-3., 3.4)):
                for u in np.arange(s.min()+5., s.max()-4., 5.):
                    q = c+d*u+e*v
                    if inner[self.cell(q+d*np.array([[-2.4], [0.], [2.4]]))].all():
                        self.things.append(('Tenter', q, d, number))
        elif dice(number, 7) < .5:
            q = p[int(dice(number, 8)*len(p))]
            if inner[self.cell(q)]:
                self.trees.append((q, number*31))

    # the closes

    def court(self, name, inside, gates):
        """Trodden ground round the houses of a close, ways to its gate, and
        gardens in what is left of it."""
        if name != 'Castle':
            self.along(name, inside)
        own = inside & ~self.shut
        if name == 'Castle':
            # The land takes all of its yard for a street.
            own = self.drawn([town.PLACES['Castle']]) & ~self.solid
        if not own.any():
            return
        houses = inside & self.built
        far, near = ndimage.distance_transform_edt(~houses, return_indices=True) if houses.any() else (np.full(self.size, 1e6), None)
        reach = 9. if name in ('Minster', 'Castle') else 5.5
        i, j = np.nonzero(own & (far*STEP < reach))
        p = self.lower+(np.stack([i, j], 1)+.5)*STEP
        wild = .62*loose(p, 6., 431)+.38*loose(p, 1.9, 432)
        some = far[i, j]*STEP < reach*(.55+.75*wild)
        self.use[i[some], j[some]] = COURT
        if name == 'Minster':
            # A great church does not fill the box that stands for it. What lies
            # between its buttresses goes on from outside.
            deep = ndimage.distance_transform_edt(houses)*STEP
            self.use[houses & (self.use == 0)] = MEADOW
            i, j = np.nonzero((deep > 0.) & (deep < 7.5))
            p = self.lower+(np.stack([i, j], 1)+.5)*STEP
            wild = .62*loose(p, 6., 431)+.38*loose(p, 1.9, 432)
            some = wild > .49
            self.use[i[some], j[some]] = COURT
        if name in WORKS:
            # white from the work of the masons, thinner towards its edge
            c, half = np.array(WORKS[name], float)
            some = np.hypot(*((p-c)/half).T)+.4*(wild-.5) < .95
            self.use[i[some], j[some]] = CHIPS
            q = np.argwhere(own & (self.use != COURT))
            at = self.lower+(q+.5)*STEP
            wild = loose(at, 6., 431)
            q = q[np.hypot(*((at-c)/half).T)+.4*(wild-.5) < .95]
            self.use[q[:, 0], q[:, 1]] = CHIPS
        parts, count = ndimage.label(houses)
        middles = np.array(ndimage.center_of_mass(houses, parts, np.arange(1, count+1))).reshape(-1, 2)
        sizes = ndimage.sum(houses, parts, np.arange(1, count+1))*STEP*STEP
        middles = self.lower+(middles[sizes > 50.]+.5)*STEP
        for g in gates:
            for k in np.argsort(np.hypot(*(middles-g).T))[:4]:
                self.track(g, middles[k], 1.25, own, 97*k+len(name))
        if name == 'Castle':
            i, j = np.nonzero(own & (self.use == 0))
            p = self.lower+(np.stack([i, j], 1)+.5)*STEP
            wild = .72*loose(p, 11., 433)+.28*loose(p, 3.1, 434)
            self.use[i, j] = np.where(wild > .47, GRASS, COURT)
            self.beside_the_way()
            return
        # a path across its green, and an old one that people take instead
        left = own & (self.use == 0)
        left = ndimage.binary_opening(left, np.ones((5, 5)))
        if name in ('Minster', 'Old Baile'):
            self.use[own & (self.use == 0)] = MEADOW
            i, j = np.nonzero(left)
            for k in range(int(len(i)*STEP*STEP/900.)):
                m = int(dice(k, 95, len(name))*len(i))
                self.trees.append((self.lower+(np.array([i[m], j[m]])+.5)*STEP, k*13+len(name)))
            return
        self.cloth = False
        self.divide(left, 80+sum(map(ord, name)) % 900, (900., 2600.), (.34, .36, .24))
        self.use[own & (self.use == 0)] = GRASS

    def beside_the_way(self):
        """The ground before the castle is much wider than the way that people take over it.
        On both sides of that the grass comes back."""
        own = self.drawn([town.PLACES[name] for name in ('Castle Green', 'Way to the castle')]) & ~self.solid & (self.use == 0)
        i, j = np.nonzero(own)
        p = self.lower+(np.stack([i, j], 1)+.5)*STEP
        far = np.min([away(p, np.array(line, float)) for line in town.TROD], 0)
        wild = .66*loose(p, 5., 435)+.34*loose(p, 1.7, 436)
        self.use[i, j] = np.where(far < 1.5+2.6*wild, 0, np.where(wild > .40, GRASS, COURT))

    def along(self, name, inside):
        """Barns, stables, brewhouses and lodgings along the inside of its wall."""
        q = np.asarray(town.CLOSES[name], float)
        turned = np.sum(q[:, 0]*np.roll(q[:, 1], -1)-np.roll(q[:, 0], -1)*q[:, 1]) < 0.
        big = dict(Minster=.8, Abbey=.6, Hospital=.4).get(name, .2)
        salt = len(name)*31+ord(name[0])
        for m, (a, b) in enumerate(zip(q, np.roll(q, -1, 0))):
            long = np.hypot(*(b-a))
            d = (b-a)/long
            within = np.array([-d[1], d[0]])*(-1. if turned else 1.)
            s, k = 3.+5.*float(dice(salt, m)), 0
            while s < long-6.:
                k += 1
                r = [float(dice(salt, m, k, i)) for i in range(5)]
                s += 1.5+(7. if name == 'Old Baile' else 3.2)*(1./max(.09, r[0])**.55-1.)
                sort = HALL if r[1] < big else SHED
                size = .95+.2*r[2]
                n = self.pick(sort, (long-s-1.)/size, r[3])
                if n is None:
                    break
                wide, deep = self.kinds[sort][n]
                at = a+d*(s+.5*wide*size)+within*(.5*deep*size+(2.3+2.8*r[4] if name != 'Minster' else 4.+5.*r[4]))
                # its front looks into the close
                lean = d+within*.11*(float(dice(salt, m, k, 5))-.5)
                lean = lean/np.hypot(*lean)
                if inside[self.cell(at)] and self.build(sort, at, lean if turned else -lean, wide, deep, size, n):
                    s += wide*size

    def track(self, a, b, half, mask, seed):
        """A way that people have trodden from one point to another."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        long = np.hypot(*(b-a))
        if long < 2.:
            return
        d = (b-a)/long
        e = np.array([-d[1], d[0]])
        s = np.arange(0., long, .3)
        bow = (.05+.05*float(dice(seed, 3)))*long*np.sin(np.pi*s/long)*(1. if seed % 2 else -1.)
        for t in np.arange(-half, half, .3):
            i, j = self.cell(a+d*s[:, None]+e*(bow+t+.4*np.sin(s/3.1+seed))[:, None])
            on = mask[i, j]
            self.use[i[on], j[on]] = PATH


def _box(c, d, half):
    c, d = np.asarray(c, float), np.asarray(d, float)
    e = np.array([-d[1], d[0]])
    return [tuple(c+d*s*half[0]+e*t*half[1]) for s, t in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def maps(ground):
    """The three maps that a Plan needs, out of the ground of the city."""
    n = np.round((town.UPPER-town.LOWER)/STEP).astype(int)
    xs, ys = (town.LOWER[k]+(np.arange(n[k])+.5)*STEP for k in (0, 1))
    away = np.empty(n, 'f4')
    for i in range(0, n[0], 256):
        x, y = np.meshgrid(xs[i:i+256], ys, indexing='ij')
        away[i:i+256] = ground.away(x.ravel(), y.ravel()).reshape(x.shape)
    m = n//4+1
    x, y = np.meshgrid(xs[0]+np.arange(m[0])*4.*STEP, ys[0]+np.arange(m[1])*4.*STEP, indexing='ij')
    at = np.meshgrid(np.arange(n[0])/4., np.arange(n[1])/4., indexing='ij')
    fine = lambda f: ndimage.map_coordinates(f(x.ravel(), y.ravel()).reshape(x.shape), at, order=1, mode='nearest').astype('f4')
    return away, fine(lambda x, y: ground.wall_side(x, y)[1]), fine(ground.over)
