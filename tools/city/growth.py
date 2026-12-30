"""Grass and weeds wherever the ground of York would lie bare.

bare.py shows on a finished city where nothing but a flat sheet is left. Here
turf grows on it in mats, short where beasts graze, long where they do not, with
faded patches of what has run to seed; and the weeds stand where each of them
likes it: nettles and docks at the foot of walls and fences, waybread and mayweed
beside trodden ways, thistles in the pasture, fat hen on dug and heaped soil,
henbane on old middens. Which weeds there were: docs/history/york.md."""
import numpy as np
from scipy import ndimage

import backs
import town
import verge
import way
import weeds
from backs import dice
from country import furlongs, lies
from weather import noise, smooth

STEP = .5
# What is grass itself or lies flat, and leaves room for more.
GRASS = ('Pasture |', 'Dale |', 'Fields |', 'Wayside |', 'Banks |', 'Bank turf |', 'Turf', 'Dry turf', 'Furrow', 'Last furrow', 'Drift', 'Fallen leaves',
         'Grit', 'Track grit', 'Litter', 'Sward |', 'Weeds |', 'Cartway |', 'Grazing |', 'Eaves |', 'Ground |', 'Emitter', 'Tiles', 'Emission')
WIDE = dict(Burdock=.95, Mugwort=.55, Dock=.50)   # so far from a wall that no leaf reaches through it
NEAR, OPEN = 14., 1.35           # so near to where he walks, and so many tufts on a square metre there
MOST = 540000                             # copies that all of this may take


class Map:
    """Which cells of half a metre something stands on."""

    def __init__(self, solid, lower=town.LOWER):
        self.lower, self.full = np.asarray(lower, float), np.array(solid, bool)
        self.size = np.array(self.full.shape)

    def mark(self, p):
        c = np.floor((np.asarray(p)-self.lower)/STEP).astype(int)
        c = c[((c >= 0) & (c < self.size)).all(1)]
        self.full[c[:, 0], c[:, 1]] = True

    def copies(self, v, rows, high=1.1):
        """Copies of one thing, by what of it is near the ground."""
        low = v[:, 2].min()
        if low > .9:
            return
        own = v[v[:, 2] < low+high, :2]
        if np.ptp(own, 0).max() < .3:
            own = own[:1]
        else:                        # fill it in, with a point on every quarter of a metre
            a, b = own.min(0), own.max(0)
            n = np.maximum(np.ceil((b-a)/.4).astype(int), 1)
            c = np.unique(np.minimum(((own-a)/(b-a+1e-9)*n).astype(int), n-1), axis=0)
            cells = np.zeros(n, bool)
            cells[tuple(c.T)] = True
            cells = ndimage.binary_fill_holes(ndimage.binary_closing(np.pad(cells, 3), np.ones((3, 3)), iterations=2))[3:-3, 3:-3]
            own = a+(np.argwhere(cells)+.5)*(b-a)/n
        rows = np.asarray(rows, float).reshape(-1, 7)
        for r in np.array_split(rows, max(1, len(rows)*len(own)//2_000_000)):
            cs, sn = np.cos(r[:, 3])*r[:, 4], np.sin(r[:, 3])*r[:, 4]
            x = r[:, 0, None]+cs[:, None]*own[:, 0]-sn[:, None]*own[:, 1]
            y = r[:, 1, None]+sn[:, None]*own[:, 0]+cs[:, None]*own[:, 1]
            self.mark(np.stack([x.ravel(), y.ravel()], 1))

    def far(self):
        """Metres to the next thing."""
        return ndimage.distance_transform_edt(~self.full)*STEP

    def at(self, grid, x, y):
        c = np.floor((np.stack([x, y], -1)-self.lower)/STEP).astype(int)
        c = np.clip(c, 0, self.size-1)
        return grid[c[..., 0], c[..., 1]]


def grassy(name):
    return name.startswith(GRASS)


# Where the turf has run to seed, and where weeds stand in it. Ground and plants
# ask the same, so that one also sees it from far above.
FADED, RANK = np.array([1.40, 1.24, 1.22]), np.array([.66, .80, .70])


def faded(x, y):
    """Long patches of straw-coloured grass, from none to all."""
    c, s = np.cos(.4), np.sin(.4)
    p = np.column_stack([.42*(c*x+s*y), c*y-s*x, 0.*x])
    return smooth((.74*noise(p, 6., 882)+.26*noise(p, 1.7, 886)-.55)/.24)


def rank(x, y):
    """Colonies of nettles, docks and thistles in the pasture, as three shares."""
    p = np.column_stack([x, y, 0.*x])
    return [smooth((noise(p, size, seed)-at)/.05) for size, seed, at in ((8., 913, .90), (6., 912, .865), (7., 911, .845))]


def tinted(tone, x, y, much):
    """The colour of turf with these patches in it. much says how much of the
    ground is turf at each place."""
    straw = faded(x, y)*much
    nettle, dock, thistle = rank(x, y)
    dark = np.maximum(nettle, .35*np.maximum(dock, thistle))*much
    tone = tone*(1.+(FADED-1.)*straw[:, None])
    return tone*(1.+(RANK-1.)*(.8*dark)[:, None])


class Growth:
    """ground with its plan, the map of what stands, and the tufts and the trees
    that are there already. found: name of a piece and the rows of its copies."""

    def __init__(self, ground, things, tufts, trees, middens, seed=1368, lane=None, fences=()):
        self.lane, self.fences = lane, fences
        self.g, self.things, self.rng = ground, things, np.random.default_rng([seed, 98])
        self.off = things.far()
        self.found = {}
        self.many = np.zeros(things.size, 'f4')
        c = np.floor((np.asarray(tufts, float).reshape(-1, 2)-things.lower)/STEP).astype(int)
        c = c[((c >= 0) & (c < things.size)).all(1)]
        np.add.at(self.many, (c[:, 0], c[:, 1]), 1.)
        self.many = ndimage.uniform_filter(self.many, 7)*49.         # tufts in 3.5 m by 3.5 m
        self.trees = self.near(trees)
        self.middens = self.near(middens)

    def near(self, p):
        grid = np.ones(self.things.size, bool)
        c = np.floor((np.asarray(p, float).reshape(-1, 2)-self.things.lower)/STEP).astype(int)
        c = c[((c >= 0) & (c < self.things.size)).all(1)]
        grid[c[:, 0], c[:, 1]] = False
        return ndimage.distance_transform_edt(grid)*STEP if len(c) else np.full(self.things.size, 1e3)

    # the kinds of ground

    def points(self, apart):
        """Places all over the city, about so far from each other."""
        (a, b), (c, d) = town.LOWER, town.UPPER
        x, y = np.meshgrid(np.arange(a+3., c-3., apart), np.arange(b+3., d-3., apart), indexing='ij')
        x = x+.5*apart*(np.arange(x.shape[1]) % 2)[None]
        off = self.rng.uniform(-.36, .36, (2, *x.shape))*apart
        return self.look((x+off[0]).ravel(), (y+off[1]).ravel())

    def look(self, x, y):
        """What the ground is like at these places, as far as it is quickly told."""
        on = (self.things.at(self.off, x, y) > .2) & (x < town.UPPER[0]-2.)
        x, y = x[on], y[on]
        g = self.g
        q = dict(x=x, y=y, off=self.things.at(self.off, x, y), near=g.away(x, y), side=g.wall_side(x, y)[1], use=g.plan.at(x, y))
        on = (g.over(x, y) > 1.3) & ~g.plan.stones(x, y)
        return {k: v[on] for k, v in q.items()}

    def some(self, q, on):
        return {k: v[on] for k, v in q.items()}

    def cover(self, q):
        out = self.g.colour(q['x'], q['y'])[1]
        if self.lane is not None:
            # There the strip that the way to the village shares lies on top.
            x, y = q['x']+self.lane.shift[0], q['y']+self.lane.shift[1]
            on = self.lane.holds(x, y)
            if on.any():
                out[on] = self.lane.land.cover(x[on], y[on])[1]
        return out

    def field(self, q):
        """What grows in the open fields: 0 stubble, 1 spring corn, 2 fallow,
        3 ploughed, 4 grass; and which way their strips run."""
        a, b = q['x']+OFF[0], q['y']+OFF[1]
        f = furlongs(a, b)
        kind = lies(f)[1]
        kind = np.where(lies(f)[0] == 4, 4, kind)
        kind = np.where((self.g.meadow(q['x'], q['y']) > .4) | (q['side'] < 44.) | (f['edge'] < 1.6), 4, kind)
        # Across the strips the number of the strip changes.
        e = .35
        turn = np.zeros(len(a))
        for k in range(8):
            t = k*np.pi/8.
            more = furlongs(a+e*np.cos(t), b+e*np.sin(t))
            change = abs((more['strip']+more['across'])-(f['strip']+f['across']))
            if k == 0:
                best = change
            on = change < best
            turn[on], best = t, np.minimum(best, change)
        return kind, turn, f['edge']

    # planting

    def put(self, group, kind, q, turn=None, tilt=True, sink=0.):
        n = len(q['x'])
        if not n:
            return
        if group == 'Weeds' and kind not in ('Waybread', 'Mayweed', 'Clover', 'Dung'):
            # Nothing tall stands where wheels go.
            cart = abs(way.ROAD.near(q['x']+way.YORK[0], q['y']+way.YORK[1])[0])
            q = self.some(q, (self.g.road(q['x'], q['y']) > 2.7) & (self.g.lap(q['x'], q['y']) > 1.3) & ((cart > 7.) | (self.cover(q) > .45)))
            return self.set(group, kind, q, turn, tilt, sink) if len(q['x']) else None
        self.set(group, kind, q, turn, tilt, sink)

    def set(self, group, kind, q, turn, tilt, sink):
        n = len(q['x'])
        table = weeds.KINDS if group == 'Weeds' else weeds.MATS
        _, count, *_, size = table[kind]
        x, y, rng, g = q['x'], q['y'], self.rng, self.g
        dx, dy = g.slope(x, y, .8 if group == 'Weeds' else 1.6)
        z = g.drawn(x, y)-sink
        turn = rng.uniform(0., 2.*np.pi, n) if turn is None else turn
        if not tilt:
            dx, dy = 0.*dx, 0.*dy
        rows = np.column_stack([x, y, z, turn, rng.uniform(*size, n), np.clip(dx, -1.4, 1.4), np.clip(dy, -1.4, 1.4)])
        which = rng.integers(count, size=n)
        for i in range(count):
            if (which == i).any():
                self.found.setdefault(f'{group} | {kind} {i+1:02}', []).append(rows[which == i])

    def plane(self, q, reach):
        """How far the ground strays from a plane within reach."""
        g, t = self.g, np.arange(8)*np.pi/4.
        z = np.stack([g.height(q['x']+reach*np.cos(a), q['y']+reach*np.sin(a)) for a in t])
        middle = g.height(q['x'], q['y'])
        dx, dy = (2.*(z*w[:, None]).mean(0)/reach for w in (np.cos(t), np.sin(t)))
        return np.maximum(abs(z-middle-reach*(dx*np.cos(t)[:, None]+dy*np.sin(t)[:, None])).max(0), 0.*middle), np.hypot(dx, dy)

    def patchy(self, q, size, share, seed, long=None):
        """A share of the places, in patches about so large."""
        p = np.column_stack([q['x'], q['y']])
        if long is not None:                 # drawn out along one way
            c, s = np.cos(long), np.sin(long)
            p = p@np.array([[.42*c, -s], [.42*s, c]])
        value = noise(np.column_stack([p, 0.*p[:, 0]]), size, seed)
        return value > np.quantile(value, 1.-share) if len(value) else np.zeros(0, bool)

    def turf(self):
        """Mats where there is grass and nothing else, single tufts where a mat has
        no room or would hang over an edge."""
        rng, g = self.rng, self.g
        q = self.points(3.0)
        # far from every way fewer do
        thin = np.interp(q['near'], [0., 45., 130., 260.], [1., 1., .55, .40])
        q = self.some(q, rng.random(len(q['x'])) < thin)
        q = self.some(q, self.things.at(self.many, q['x'], q['y']) < 7.)
        kind, turn, edge = np.full(len(q['x']), 4), np.zeros(len(q['x'])), np.full(len(q['x']), 99.)
        out = np.flatnonzero(q['use'] == 0)
        kind[out], turn[out], edge[out] = self.field(self.some(q, out))
        # stubble in rows
        on = (kind <= 1) & (edge > 2.4) & (q['near'] > 4.) & (g.road(q['x'], q['y']) > 4.5) & (g.lap(q['x'], q['y']) > 3.)
        corn = self.some(q, on)
        flat = self.plane(corn, 1.8)[0] < .05
        self.put('Sward', 'Stubble', self.some(corn, flat), turn[on][flat])
        q = self.some(q, (kind == 4) | ((kind == 2) & (rng.random(len(kind)) < .45)))
        # A mat needs grass all round its middle.
        ring = [(0., 0.)]+[(1.35*np.cos(a), 1.35*np.sin(a)) for a in np.arange(4)*np.pi/2.]
        cover = np.stack([g.colour(q['x']+a, q['y']+b)[1] for a, b in ring])
        far, steep = self.plane(q, 1.7)
        broad = (cover.min(0) > .55) & (q['off'] > 1.3) & (far < .075) & (steep < 1.1)
        long = np.maximum(self.long(q), .9*faded(q['x'], q['y']))
        pick = rng.random(len(long))
        self.put('Sward', 'Rough', self.some(q, broad & (pick < long)))
        self.put('Sward', 'Short', self.some(q, broad & (pick >= long)))
        # patches that have run to seed
        pale = faded(q['x'], q['y'])
        on = broad & (far < .06) & (rng.random(len(pale)) < .85*pale)
        s = self.some(q, on)
        self.put('Sward', 'Straw', s, .4+rng.normal(0., .35, len(s['x']))+np.pi*(rng.random(len(s['x'])) < .5))
        # tufts for what is left
        rest = self.some(q, ~broad & (steep < 1.3) & (rng.random(len(steep)) < np.interp(q['near'], [10., 60., 150.], [.95, .62, .40])))
        n = 2
        a, r = rng.uniform(0., 2.*np.pi, (n, len(rest['x']))), 1.4*np.sqrt(rng.random((n, len(rest['x']))))
        t = self.look((rest['x']+r*np.cos(a)).ravel(), (rest['y']+r*np.sin(a)).ravel())
        cover = self.cover(t)
        t = self.some(t, (rng.random(len(cover)) < cover*1.1-.18) & (t['off'] > .35))
        pick = rng.random(len(t['x'])) < np.maximum(self.long(t), .75*smooth((1.5-t['off'])/1.1))
        self.put('Sward', 'Rough tuft', self.some(t, pick))
        self.put('Sward', 'Short tuft', self.some(t, ~pick))

    def long(self, q):
        """The share of the turf that nobody grazes or mows."""
        x, y, g = q['x'], q['y'], self.g
        p = np.column_stack([x, y, 0.*x])
        own = dice(g.plan.parcels(p), 883)
        some = noise(p, 11., 884)
        out = .10+.55*own**2*np.isin(q['use'], backs.GREEN)
        out = np.where(q['use'] == backs.COURT, .10, out)
        out = np.where(q['use'] == 0, .16+.30*g.meadow(x, y), out)
        bank = smooth((44.-abs(q['side']))/8.)*(q['use'] == 0)
        out = out+(.66-out)*bank
        return np.clip(out+1.5*(some-.5)+.5*smooth((2.6-q['off'])/1.6), 0., .95)

    def weeds(self):
        rng, g = self.rng, self.g
        # at the foot of whatever stands there
        q = self.points(.95)
        foot = self.some(q, (q['off'] > .3) & (q['off'] < 1.7) & (q['near'] > .5) & ~np.isin(q['use'], (backs.BED, backs.PATH)))
        foot = self.some(foot, foot['near'] < 150.)
        close = rng.random(len(foot['x'])) < smooth((1.75-foot['off'])/1.0)
        foot = self.some(foot, close)
        left = np.ones(len(foot['x']), bool)
        for kind, size, share, keep, seed in (('Nettle', 5.5, .24, .60, 1), ('Mugwort', 3.4, .08, .55, 2), ('Dock', 3.0, .10, .36, 3), ('Burdock', 4.5, .045, .18, 4),
                                              ('Mallow', 4.0, .050, .30, 5), ('Fat hen', 4.2, .10, .50, 6)):
            on = left & self.patchy(foot, size, share, 890+seed) & (rng.random(len(left)) < keep) & (foot['off'] > WIDE.get(kind, 0.))
            left &= ~on
            self.put('Weeds', kind, self.some(foot, on), tilt=False, sink=.01)
        grass = self.some(foot, left & (rng.random(len(left)) < .17))
        self.put('Sward', 'Rough tuft', self.some(grass, self.cover(grass) > .15))
        self.fence_feet()
        # by middens
        heap = self.things.at(self.middens, q['x'], q['y'])
        by = self.some(q, (heap < 2.8) & (q['off'] > .15) & (q['near'] > .4) & (q['use'] != backs.BED))
        pick = rng.random(len(by['x']))
        for kind, a, b in (('Nettle', 0., .13), ('Henbane', .13, .22), ('Fat hen', .22, .36), ('Dock', .36, .41)):
            self.put('Weeds', kind, self.some(by, (pick >= a) & (pick < b)), tilt=False, sink=.01)
        # beside trodden ways: neither bare nor green
        q = self.points(1.5)
        q = self.some(q, (q['near'] < 60.) & (q['off'] > .35) & (q['use'] != backs.BED))
        cover = self.cover(q)
        trodden = self.some(q, (cover > .06) & (cover < .66))
        on = self.patchy(trodden, 4., .34, 901) & (rng.random(len(trodden['x'])) < .62)
        self.put('Weeds', 'Waybread', self.some(trodden, on))
        on = ~on & self.patchy(trodden, 5., .13, 902) & (rng.random(len(on)) < .55) & (trodden['near'] > .4)
        self.put('Weeds', 'Mayweed', self.some(trodden, on))
        # in the grass
        green = self.some(q, (cover > .7) & (q['off'] > .8))
        self.put('Weeds', 'Clover', self.some(green, self.patchy(green, 6., .22, 903) & (rng.random(len(green['x'])) < .30)))
        self.pasture()

    def fence_feet(self):
        """A narrow strip along the fences of the back lanes, where no foot and no wheel
        comes. fences: the two ends of each face, and which way it looks."""
        rng, g = self.rng, self.g
        if not len(self.fences):
            return
        a, b, out = (np.asarray(self.fences, float)[:, i] for i in range(3))
        count = np.maximum(1, (np.hypot(*(b-a).T)/.30).astype(int))
        i = np.repeat(np.arange(len(a)), count)
        t = (np.concatenate([np.arange(n) for n in count])+rng.random(len(i)))/count[i]
        # In a lane it is a hand wide. On open ground single tufts go on farther out.
        off = rng.uniform(.05, .22, len(i))
        more = rng.random(len(i)) < .35
        off[more] = .22+1.3*rng.random(more.sum())**1.7
        x, y = (a[i]+t[:, None]*(b-a)[i]+off[:, None]*out[i]).T
        # Whether there is room enough on that side.
        far = [g.away(*(a[i]+t[:, None]*(b-a)[i]+q*out[i]).T) for q in (2.6, 4.2)]
        on = (g.away(x, y) < .5) & (g.over(x, y) > 1.3) & ~g.plan.stones(x, y) & (~more | (np.maximum(*far) < .1))
        q = dict(x=x[on], y=y[on])
        left = np.ones(on.sum(), bool)
        for group, kind, size, share, keep, seed in (('Weeds', 'Nettle', 4.5, .20, .40, 11), ('Weeds', 'Waybread', 3.0, .34, .50, 12), ('Weeds', 'Mayweed', 3.5, .16, .40, 13),
                                                     ('Sward', 'Rough tuft', 2.6, .52, .62, 14)):
            on = left & self.patchy(q, size, share, 930+seed) & (rng.random(len(left)) < keep)
            left &= ~on
            self.put(group, kind, self.some(q, on), tilt=False, sink=.01)

    def pasture(self):
        """Thistles and docks in colonies, and dung, over all the pastures."""
        rng = self.rng
        q = self.points(1.7)
        q = self.some(q, (q['near'] < 210.) & (q['off'] > .9) & (q['near'] > .6) & (rng.random(len(q['x'])) < np.interp(q['near'], [40., 210.], [1., .35])))
        q = self.some(q, np.isin(q['use'], (0, *backs.GREEN)))
        q = self.some(q, self.cover(q) > .45)
        kind = np.full(len(q['x']), 4)
        out = np.flatnonzero(q['use'] == 0)
        kind[out] = self.field(self.some(q, out))[0]
        green = self.some(q, kind == 4)
        left = np.ones(len(green['x']), bool)
        nettle, dock, thistle = rank(green['x'], green['y'])
        for name, where, keep in (('Nettle', nettle, .85), ('Thistle', thistle, .50), ('Dock', dock, .42), ('Mugwort', nettle, .30)):
            on = left & (rng.random(len(left)) < keep*where)
            left &= ~on
            self.put('Weeds', name, self.some(green, on), tilt=False, sink=.01)
        self.put('Weeds', 'Dung', self.some(green, left & (green['near'] > 4.) & (rng.random(len(left)) < .012)))
        # on the fallow and between the stubble
        crop = self.some(q, (kind < 4))
        idle = kind[kind < 4] == 2
        pick = rng.random(len(idle))/np.where(idle, 1., .28)
        for name, a, b in (('Fat hen', 0., .055), ('Mayweed', .055, .13), ('Thistle', .13, .16), ('Dock', .16, .17)):
            self.put('Weeds', name, self.some(crop, (pick >= a) & (pick < b)), tilt=False, sink=.01)

    def verge(self):
        """The same grass beside trodden ground as in the village, see verge.py,
        and wherever he can walk or comes near to at least as much as stands
        there in the open."""
        rng, g = self.rng, self.g

        def near(x, y):
            use = g.plan.at(x, y)
            return ((g.away(x, y) < 4.) | np.isin(use, (backs.PATH, backs.COURT)) | (g.road(x, y) < 7.) | (g.lap(x, y) < 4.5)) & (g.over(x, y) > 1.)

        def bare(x, y):
            return self.cover(dict(x=x, y=y)) < .42

        ground = verge.Trodden(town.LOWER, town.UPPER, near, bare, .5)
        x, y = (lo+(np.arange(n)+.5)*ground.step for lo, n in zip(ground.lower, ground.far.shape))
        by = np.stack([g.away(np.full(len(y), a), y) for a in x]) < NEAR
        i, j = np.nonzero((ground.far > 0.) & ((ground.far < verge.REACH) | by))
        x, y = (lo+(k+rng.random(len(k)))*ground.step for lo, k in zip(ground.lower, (i, j)))

        def much(x, y):
            return np.maximum(verge.much(ground.at(x, y)), np.where(g.away(x, y) < NEAR, OPEN, 0.))

        p = np.column_stack([x, y, 0.*x])
        loose = .62+.76*smooth((noise(p, 6., 332)*.6+noise(p, 1.6, 333)*.4-.30)/.36)
        on = rng.random(len(x)) < ground.step**2*much(x, y)*loose
        q = self.look(x[on], y[on])
        there = self.things.at(self.many, q['x'], q['y'])/12.25
        on = rng.random(len(there)) < np.clip(self.cover(q)*1.3-.12, 0., 1.)*np.clip(1.-.6*there/much(q['x'], q['y']), 0., 1.)
        on &= (q['off'] > .25) & (q['use'] != backs.BED)
        q = self.some(q, on)
        far = ground.at(q['x'], q['y'])
        dx, dy = g.slope(q['x'], q['y'], .3)
        flat = np.hypot(dx, dy) < 1.3
        names = verge.pick(far, rng.random(len(far)), rng.random(len(far)))
        rows = np.column_stack([q['x'], q['y'], g.drawn(q['x'], q['y'])-.004, rng.uniform(0., 2.*np.pi, len(far)), rng.uniform(*verge.SIZE, len(far)), dx, dy])
        for name in sorted(set(names[flat])):
            self.found.setdefault(name, []).append(rows[flat & (names == name)])

    def beyond(self):
        """Along the road out of Walmgate Bar, which leaves the map after thirty
        metres, the verge goes on for as far as he sees single tufts."""
        rng, g = self.rng, self.g
        a, b, c, d = g.BEFORE
        n = int((b-a)*(d-c)*3.2)
        x, y = rng.uniform(a+1., b, n), rng.uniform(c, d, n)
        road = g.road(x, y)
        far = road-2.2+1.1*(noise(np.column_stack([x, y, 0.*x]), 3.2, 476)-.5)
        loose = .5+smooth((noise(np.column_stack([x, y, 0.*x]), 6., 332)-.3)/.36)
        much = np.where(far > 0., verge.much(np.minimum(far, 8.9)), 0.)*loose*(1.-smooth((x-a-34.)/36.))*(1.-smooth((road-9.)/5.))
        on = rng.random(n)*3.2 < much*np.clip(self.cover(dict(x=x, y=y))*1.3-.12, 0., 1.)
        x, y, far = x[on], y[on], far[on]
        names = verge.pick(far, rng.random(len(far)), rng.random(len(far)))
        dx, dy = g.slope(x, y, .3)
        rows = np.column_stack([x, y, g.drawn(x, y)-.004, rng.uniform(0., 2.*np.pi, len(far)), rng.uniform(*verge.SIZE, len(far)), dx, dy])
        for name in sorted(set(names)):
            self.found.setdefault(name, []).append(rows[names == name])

    def grow(self):
        self.verge()
        self.beyond()
        self.turf()
        self.weeds()
        out = {name: np.concatenate(rows) for name, rows in sorted(self.found.items())}
        # More copies would not fit into the game. What stands far from every way
        # goes first.
        worth = {name: np.interp(self.g.away(rows[:, 0], rows[:, 1]), [15., 70., 220.], [1., .60, .28]) for name, rows in out.items()}
        every = np.concatenate(list(worth.values()))
        low, high = 0., 40.
        for _ in range(40):
            much = .5*(low+high)
            low, high = (much, high) if np.minimum(1., much*every).sum() < MOST else (low, much)
        return {name: rows[self.rng.random(len(rows)) < low*worth[name]] for name, rows in out.items()}


OFF = (0., 0.)


def grow(city):
    """All of it for a city whose other things stand already."""
    global OFF
    import build
    OFF = build.way.YORK[:2]
    g = city.ground
    things = Map(g.plan.solid | (abs(g.plan.side) < 1.3))
    tufts, middens, fences = [], [], []
    for name, rows in city.patches.items():
        rows = np.asarray(rows, float).reshape(-1, 7)
        if not len(rows):
            continue
        if grassy(name):
            tufts.append(rows[:, :2])
            continue
        if name.startswith('Midden'):
            middens.append(rows[:, :2])
        v = city.stock[name].arrays()[0] if name in city.stock else city.lent[name][0]
        things.copies(v[:, :3], rows)
        if name.startswith(('Boards', 'Paling')):
            fences.append(faces(v[:, :3], rows))
    for name, (v, f) in city.parts:
        if not grassy(name) and len(v):
            solid(things, g, np.asarray(v[:, :3]), f)
    trees = np.array([t['root'][:2] for t in city.planted_trees()]) if hasattr(city, 'planted_trees') else np.zeros((0, 2))
    it = Growth(g, things, np.concatenate(tufts), trees, np.concatenate(middens) if middens else np.zeros((0, 2)),
                lane=getattr(city, 'lane', None), fences=np.concatenate(fences) if fences else ())
    found = it.grow()
    for name, rows in found.items():
        own = name.startswith(('Weeds |', 'Sward |'))
        (city.prototype(name, lambda: weeds.make(name)) if own else city.borrow(name)).extend(np.round(rows, 4).tolist())
    print('grass and weeds', {k: sum(len(v) for n, v in found.items() if n[:-3] == k) for k in sorted({n[:-3] for n in found})})


def faces(v, rows):
    """Both long sides of every copy of a fence: from where to where, and which way it looks."""
    (a, y0), (b, y1) = v[:, :2].min(0), v[:, :2].max(0)
    x, y, _, yaw, size = np.asarray(rows, float)[:, :5].T
    along, over = np.stack([np.cos(yaw), np.sin(yaw)], 1), np.stack([-np.sin(yaw), np.cos(yaw)], 1)
    at = lambda u, w: np.stack([x, y], 1)+size[:, None]*(u*along+w*over)
    return np.concatenate([np.stack([at(a, w), at(b, w), side*over], 1) for w, side in ((y0, -1.), (y1, 1.))])


def solid(things, ground, v, f):
    """What of a part that stands there once is near the ground."""
    from bare import spread
    some = np.unique(f)
    p = v[some]
    on = (p[:, 0] > town.LOWER[0]) & (p[:, 0] < town.UPPER[0]) & (p[:, 1] > town.LOWER[1]) & (p[:, 1] < town.UPPER[1])
    low = np.zeros(len(v), bool)
    low[some[on]] = p[on, 2] < ground.height(p[on, 0], p[on, 1])+1.2
    f = f[low[f].any(1)]
    if len(f):
        things.mark(spread(v[:, :2].astype(float), f, .4))
