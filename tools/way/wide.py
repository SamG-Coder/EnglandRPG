"""What grows on the open land on both sides of the road, beyond its verges.

wood.py and turf.py plant what stands beside the road, so far as he sees single
blades there. Behind that the fields were a flat sheet with a tone. Here the same
mats of turf and the same weeds lie on them as round York: stubble in rows on the
strips that were cut, fat hen, mayweed and thistles on the fallow, tussocks and
colonies of nettle, dock and thistle in the pasture, heather on the moor. What
grew there in those days: docs/history/york.md. tools/city/bare.py shows on a
finished scene what is left."""
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import country  # noqa: E402
import growth  # noqa: E402
import lane  # noqa: E402
import way  # noqa: E402
import weeds  # noqa: E402
from land import INGS, beyond  # noqa: E402
from path import BRIDGE, GAP  # noqa: E402
from weather import noise, smooth  # noqa: E402

BEYOND = 60.             # so far past the land that he can reach it goes on
APART = 3.0              # from the middle of one mat to the next
FAR = 185.               # from here on the fields are those of country.py
# stones and the like, which leave room for grass
LOOSE = 'Field stones', 'Track chalk', 'Chalk spill'
KINDS = 'stubble', 'corn', 'fallow', 'ploughed', 'grass', 'heath', 'none'


class Drawn:
    """How high the sheets of the ground lie that one sees. Those far from the
    road have large cells and lie lower than the land itself."""

    def __init__(self, parts):
        self.levels = []
        for name, (v, f) in parts:
            if name.startswith('Ground | way ') and name[13:] in ('0.5', '1.0', '4.0') and len(f):
                step = float(name[13:])
                p = np.asarray(v[:, :3], float)
                lower = p[:, :2].min(0)
                c = np.rint((p[:, :2]-lower)/step).astype(int)
                z = np.full(c.max(0)+1, np.nan)
                z[c[:, 0], c[:, 1]] = p[:, 2]
                self.levels.append((step, lower, z))

    def at(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        best = np.full(x.shape, -np.inf)
        for step, lower, z in self.levels:
            u, v = (x-lower[0])/step, (y-lower[1])/step
            i, j = np.floor(u).astype(int), np.floor(v).astype(int)
            on = (i >= 0) & (j >= 0) & (i < z.shape[0]-1) & (j < z.shape[1]-1)
            i, j, fx, fy = i[on], j[on], (u-i)[on], (v-j)[on]
            a, b, c, d = z[i, j], z[i+1, j], z[i+1, j+1], z[i, j+1]
            # the same two triangles as land.sheets makes of a cell
            q = np.where(fx >= fy, a+(b-a)*fx+(c-b)*fy, a+(d-a)*fy+(c-d)*fx)
            best[on] = np.fmax(best[on], q)
        return best


def plane(drawn, x, y, reach):
    """Height and slope of the drawn ground, and how far it strays from a plane
    within reach."""
    t = np.arange(8)*np.pi/4.
    z = np.stack([drawn.at(x+reach*np.cos(a), y+reach*np.sin(a)) for a in t])
    middle = drawn.at(x, y)
    with np.errstate(invalid='ignore'):
        dx, dy = (2.*(z*w[:, None]).mean(0)/reach for w in (np.cos(t), np.sin(t)))
        off = abs(z-middle-reach*(dx*np.cos(t)[:, None]+dy*np.sin(t)[:, None])).max(0)
    return middle, dx, dy, np.where(np.isfinite(off), off, 9.)


def lying(x, y, e=.35):
    """Which way the strips of the far fields run: along them their number and
    the metres across them do not change."""
    f = country.furlongs(x, y)
    turn, best = np.zeros(len(x)), np.full(len(x), np.inf)
    for t in np.arange(12)*np.pi/12.:
        g = country.furlongs(x+e*np.cos(t), y+e*np.sin(t))
        change = abs(g['strip']+g['across']-f['strip']-f['across'])+99.*(g['name'] != f['name'])
        on = change < best
        turn[on], best = t, np.minimum(best, change)
    return turn


class Wide:
    """land, the drawn ground, the map of what stands there and the tufts that
    there are already. found: name of a piece and the rows of its copies."""

    def __init__(self, land, drawn, things, tufts, seed=1368):
        self.land, self.drawn, self.things = land, drawn, things
        self.rng = np.random.default_rng([seed, 97, 5])
        self.off = things.far()
        self.found = {}
        self.many = growth.Map(np.zeros(things.size, bool), things.lower).full.astype('f4')
        c = np.floor((np.asarray(tufts, float).reshape(-1, 2)-things.lower)/growth.STEP).astype(int)
        c = c[((c >= 0) & (c < things.size)).all(1)]
        np.add.at(self.many, (c[:, 0], c[:, 1]), 1.)
        self.many = growth.ndimage.uniform_filter(self.many, 7)*49.

    def some(self, q, on):
        return {k: v[on] for k, v in q.items()}

    def points(self, apart):
        lo, hi = self.things.lower+4., self.things.lower+self.things.size*growth.STEP-4.
        x, y = np.meshgrid(np.arange(lo[0], hi[0], apart), np.arange(lo[1], hi[1], apart), indexing='ij')
        x = x+.5*apart*(np.arange(x.shape[1]) % 2)[None]
        off = self.rng.uniform(-.36, .36, (2, *x.shape))*apart
        return (x+off[0]).ravel(), (y+off[1]).ravel()

    def look(self, x, y):
        """What the ground is like at these places."""
        land = self.land
        off = self.things.at(self.off, x, y)
        on = off > .25
        x, y, off = x[on], y[on], off[on]
        look = land.form(x, y)
        tone, share, _, kind = land.cover(x, y, None, look)
        a = abs(look['far'])
        for t in land.others:
            ids = beyond(t.line.points, x, y, 60.)
            if len(ids):
                a[ids] = np.minimum(a[ids], abs(t.line.near(x[ids], y[ids])[0]))
        dry = look['z'] > land.water(look['run'])-60.*(abs(look['river']) > 40.)+.05
        wild = (kind == 0) & dry & (look['pond'] > 1.3) & (abs(look['river']) > 15.5) & (land.groves(x, y) < .05)
        wild &= (land.wooded(x, y) < .35) & (abs(look['s']-BRIDGE) > 14.)
        q = dict(x=x, y=y, off=off, near=a, share=share, tone=tone, free=look['free'], plough=look['plough'], s=look['s'],
                 many=self.things.at(self.many, x, y), kind=np.full(len(x), KINDS.index('grass')))
        near = a < FAR
        cut = land.reaped(x, y, look['s'])
        field = near & (look['plough'] > .55)
        q['kind'][field] = np.where(cut, 0, 2)[field]
        out = np.flatnonzero(~near)
        if len(out):
            f = country.furlongs(x[out], y[out])
            main, own, *_ = country.lies(f)
            own = np.where((main == 4) | (f['edge'] < 1.6) | (abs(look['river'][out]) < INGS+7.), 4, own)
            q['kind'][out] = own
        q['kind'][land.heath(x, y) > .5] = KINDS.index('heath')
        q['kind'][(look['plough'] > .15) & (look['plough'] <= .55) & near] = KINDS.index('grass')
        return self.some(q, wild)

    def put(self, name, count, size, q, turn=None, mat=0., sink=.01):
        """Copies of one kind. A mat follows the ground and must not hang over it."""
        x, y = q['x'], q['y']
        if not len(x):
            return
        rng = self.rng
        z, dx, dy, off = plane(self.drawn, x, y, max(mat, .5))
        on = off < (.085 if mat else .30)
        if not mat:
            dx, dy = 0.*dx, 0.*dy
        turn = rng.uniform(0., 2.*np.pi, len(x)) if turn is None else turn
        rows = np.column_stack([x, y, z-sink, turn, rng.uniform(*size, len(x)), np.clip(dx, -1.4, 1.4), np.clip(dy, -1.4, 1.4)])
        which = rng.integers(count, size=len(x))
        for i in range(count):
            if (on & (which == i)).any():
                self.found.setdefault(f'{name} {i+1:02}', []).append(rows[on & (which == i)])

    def mat(self, kind, q, turn=None):
        _, count, wide, size = weeds.MATS[kind]
        self.put(f'Sward | {kind}', count, size, q, turn, mat=.5*wide, sink=.004)

    def weed(self, kind, q):
        # Nothing tall stands where wheels and feet go.
        if kind not in ('Waybread', 'Mayweed', 'Clover', 'Dung'):
            q = self.some(q, (q['free'] > 1.) & (q['near'] > 2.7))
        _, count, size = weeds.KINDS[kind]
        self.put(f'Weeds | {kind}', count, size, q)

    def york(self, q):
        """The same places as York's own map counts them, so that the patches of
        weeds and faded grass between both are the same ones."""
        return q['x']-way.YORK[0], q['y']-way.YORK[1]

    def turf(self):
        rng = self.rng
        x, y = self.points(APART)
        q = self.look(x, y)
        thin = np.interp(q['near'], [0., 90., 200., 320.], [1., 1., .75, .5])
        q = self.some(q, (rng.random(len(thin)) < thin) & (q['many'] < 7.) & (q['near'] > 9.))
        corn = self.some(q, (q['kind'] <= 1) & (q['off'] > 1.))
        near = corn['near'] < FAR
        at, d = way.ROAD.at(corn['s'])
        # The strips beside the road run as wood.reaped has them.
        along = np.where(corn['s'] < GAP, .5*np.pi+.10, np.arctan2(d[:, 1], d[:, 0])+.5*np.pi)
        turn = np.where(near, along, 0.)
        if (~near).any():
            turn[~near] = lying(corn['x'][~near], corn['y'][~near])
        self.mat('Stubble', corn, turn+np.pi*(rng.random(len(turn)) < .5)+rng.normal(0., .03, len(turn)))
        idle = self.some(q, (q['kind'] == 2) & (rng.random(len(q['x'])) < .45))
        self.mat('Rough tuft', self.some(idle, rng.random(len(idle['x'])) < .6))
        moor = self.some(q, q['kind'] == KINDS.index('heath'))
        for _ in range(3):
            more = {**moor, 'x': moor['x']+rng.uniform(-1.4, 1.4, len(moor['x'])), 'y': moor['y']+rng.uniform(-1.4, 1.4, len(moor['x']))}
            pick = rng.random(len(more['x']))
            self.put('Heather', 7, (.75, 1.4), self.some(more, pick < .55))
            self.put('Dale | Spent grass', 3, (.6, .95), self.some(more, (pick >= .55) & (pick < .75)))
            self.put('Wayside | Bent', 3, (.7, 1.1), self.some(more, (pick >= .75) & (pick < .90)))
        grass = self.some(q, (q['kind'] == 4) & (q['share'] > .5))
        gx, gy = self.york(grass)
        pale = growth.faded(gx, gy)
        some = noise(np.column_stack([gx, gy, 0.*gx]), 11., 884)
        dry = smooth((grass['tone'][:, 0]/np.maximum(grass['tone'][:, 1], 1e-3)-1.02)/.18)
        long = np.clip(.16+1.5*(some-.5)+.45*pale+.30*dry, 0., .92)
        wide = grass['off'] > 1.6
        # The single tufts beside the road do not end at one line.
        few = self.some(grass, rng.random(len(some)) < np.interp(grass['near'], [55., 75., 150.], [.0, .85, .0])*smooth((some-.30)/.3))
        pick = rng.random(len(few['x']))
        for name, count, size, a, b in (('Dale | Rough chalk', 4, (.75, 1.1), 0., .55), ('Fields | Dale slope', 4, (.75, 1.1), .55, 1.)):
            self.put(name, count, size, self.some(few, (pick >= a) & (pick < b)))
        pick = rng.random(len(long)) < long
        self.mat('Rough', self.some(grass, wide & pick))
        self.mat('Short', self.some(grass, wide & ~pick))
        straw = self.some(grass, wide & (rng.random(len(pale)) < .7*pale))
        self.mat('Straw', straw, .4+rng.normal(0., .35, len(straw['x']))+np.pi*(rng.random(len(straw['x'])) < .5))
        self.mat('Rough tuft', self.some(grass, ~wide))

    def weeds(self):
        rng = self.rng
        x, y = self.points(1.7)
        near = np.min([abs(way.ROAD.near(x, y)[0])], 0)
        on = rng.random(len(x)) < np.interp(near, [40., 210., 330.], [1., .40, .25])
        q = self.look(x[on], y[on])
        green = self.some(q, (q['kind'] == 4) & (q['share'] > .45) & (q['off'] > .6))
        left = np.ones(len(green['x']), bool)
        nettle, dock, thistle = growth.rank(*self.york(green))
        for name, where, keep in (('Nettle', nettle, .85), ('Thistle', thistle, .50), ('Dock', dock, .42), ('Mugwort', nettle, .30)):
            on = left & (rng.random(len(left)) < keep*where)
            left &= ~on
            self.weed(name, self.some(green, on))
        self.weed('Dung', self.some(green, left & (green['near'] > 4.) & (rng.random(len(left)) < .012)))
        gx, gy = self.york(green)
        clover = noise(np.column_stack([gx, gy, 0.*gx]), 6., 903) > .74
        self.weed('Clover', self.some(green, left & clover & (rng.random(len(left)) < .30)))
        crop = self.some(q, q['kind'] < 4)
        idle = crop['kind'] == 2
        pick = rng.random(len(idle))/np.where(idle, 1., .28)
        pick[crop['kind'] == 3] = 9.                                # ploughed: rightly bare
        for name, a, b in (('Fat hen', 0., .070), ('Mayweed', .070, .165), ('Thistle', .165, .20), ('Dock', .20, .215)):
            self.weed(name, self.some(crop, (pick >= a) & (pick < b)))

    def foot(self):
        """At the foot of walls, hedges and fences, where nobody mows or treads."""
        rng = self.rng
        x, y = self.points(.95)
        far = self.things.at(self.off, x, y)
        on = (far > .3) & (far < 1.7) & (rng.random(len(x)) < smooth((1.75-far)/1.))
        q = self.look(x[on], y[on])
        q = self.some(q, (q['free'] > .8) & (q['near'] < 190.) & (q['kind'] != KINDS.index('heath')) & (q['share'] > .25))
        p = np.column_stack([q['x'], q['y'], 0.*q['x']])
        left = np.ones(len(p), bool)
        for kind, size, at, keep, seed in (('Nettle', 5.5, .70, .55, 1), ('Mugwort', 3.4, .83, .50, 2), ('Dock', 3.0, .80, .34, 3), ('Burdock', 4.5, .87, .18, 4),
                                           ('Fat hen', 4.2, .80, .30, 6)):
            on = left & (noise(p, size, 890+seed) > at) & (rng.random(len(left)) < keep)
            left &= ~on
            self.weed(kind, self.some(q, on))
        self.mat('Rough tuft', self.some(q, left & (rng.random(len(left)) < .14)))

    def grow(self):
        self.turf()
        self.weeds()
        self.foot()
        return {name: np.concatenate(rows) for name, rows in sorted(self.found.items())}


def grow(scene, lower, upper):
    """All of it for a scene whose other things stand already. lower and upper
    are the corners of the land that he can reach."""
    lower, upper = np.asarray(lower, float)-BEYOND, np.asarray(upper, float)+BEYOND
    size = np.ceil((upper-lower)/growth.STEP).astype(int)
    things, tufts = growth.Map(np.zeros(size, bool), lower), []
    for name, rows in scene.patches.items():
        rows = np.asarray(rows, float).reshape(-1, 7)
        if not len(rows) or name in ('Horizon', 'Far woods'):
            continue
        if name.startswith(LOOSE):
            continue
        if growth.grassy(name) or name.startswith('Heather'):
            tufts.append(rows[:, :2])
            continue
        v = scene.stock[name].arrays()[0] if name in scene.stock else scene.lent[name][0]
        things.copies(np.asarray(v[:, :3], float), rows)
    for name, (v, f) in scene.parts:
        if not growth.grassy(name) and len(f):
            standing(things, scene.land, np.asarray(v[:, :3], float), np.asarray(f))
    found = Wide(scene.land, Drawn(scene.parts), things, np.concatenate(tufts)).grow()
    for name, rows in found.items():
        make = weeds.make if name.startswith(('Weeds |', 'Sward |')) else lane.piece if name.startswith('Heather') else None
        (scene.prototype(name, lambda: make(name)) if make else scene.borrow(name)).extend(np.round(rows, 4).tolist())
    print('open land', {k: sum(len(v) for n, v in found.items() if n[:-3] == k) for k in sorted({n[:-3] for n in found})})


def standing(things, land, v, f):
    """What of a part that stands there once is near the ground."""
    from bare import spread
    upper = things.lower+things.size*growth.STEP
    some = np.unique(f)
    on = ((v[some, :2] > things.lower) & (v[some, :2] < upper)).all(1)
    some = some[on]
    low = np.zeros(len(v), bool)
    low[some] = v[some, 2] < land.height(v[some, 0], v[some, 1])+1.2
    f = f[low[f].any(1)]
    if len(f):
        things.mark(spread(v[:, :2], f, .4))
