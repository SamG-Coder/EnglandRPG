"""Build the pieces of the one road north: FOLDER/<name>/<name>.json with its
payload for each of them.

    python tools/highlands/north_scene.py FOLDER VILLAGE [NAMES] [FURTHER TREES]

VILLAGE is the prepared village without the ending of its file. north.py has the
land, in the metres of the castle. A piece is a window on it: what lies along its
own stretch of the road and as far beyond both ends as anybody sees from there.
Only when it is written does it get a zero of its own, near its middle."""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city'), str(HERE.parent/'way')]
import boulders  # noqa: E402
import build as city_build  # noqa: E402
import crossings  # noqa: E402
import farmland  # noqa: E402
import glen  # noqa: E402
import ground as city_ground  # noqa: E402
import kit  # noqa: E402
import loch  # noqa: E402
import north  # noqa: E402
import ride  # noqa: E402
import roadside  # noqa: E402
import stops  # noqa: E402
import strone  # noqa: E402
import tread  # noqa: E402
import underwood  # noqa: E402
import urquhart  # noqa: E402
import wildwood  # noqa: E402
import wood  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402
from wildwood import choose, spots  # noqa: E402

PITCH = urquhart.PITCH
# So far past a lock a piece goes on, and so far he can walk past it.
MORE, WALKS = 130., 58.
# so far from the road he can go, and between the hedges
WIDE, LANE = 62., 5.1
LAND = ('north', 'stretch', 'glen', 'strone', 'legs', 'heights', 'quick', 'evenly', 'farmland')
LEVELS = [(.125, 0., 8., 0.), (.25, 7.8, 24., .008), (.5, 23., 46., .02), (1., 45., 100., .06), (4., 96., 760., .20), (8., 740., 1500., .40), (16., 1470., 9e9, .7)]
# On the pass he looks at bare hills, and sees the heather on them a kilometre away.
HILLS = [*LEVELS[:4], (2., 96., 300., .11), (4., 290., 760., .20), *LEVELS[5:]]

# what stands in the woods of each country: the shares, the sizes, and how close
TREES = {
    'vale': ({'oak': .46, 'holly': .13, 'thorn': .12, 'hazel': .12, 'birch-gold': .11, 'ash-wide': .06}, .92),
    'wear': ({'oak': .40, 'ash-wide': .14, 'hazel': .20, 'thorn': .14, 'holly': .06, 'birch-gold': .06}, .80),
    'tweed': ({'thorn': .35, 'hazel': .25, 'birch-low': .22, 'ash-wide': .08, 'holly': .10}, .75),
    'tay': ({'birch-gold': .40, 'oak': .26, 'hazel': .16, 'birch-low': .10, 'alder': .05, 'holly': .03}, .85),
    'mounth': ({'birch-low': .55, 'birch-gold': .25, 'pine-young': .08, 'pine': .12}, .75),
    'ness': ({'birch-gold': .34, 'pine': .24, 'birch-low': .20, 'oak': .12, 'hazel': .10}, .85)}
# How the earth gets coarser beside the road: the measure by which LEVELS go is
# so many metres, and so much of each metre more.
FAN = 18., .26
# No plant stands on more than this share of the places where it could.
HOPE = .93


class Seen(glen.Glen):
    """The land as somebody sees it who stands at a place: for what lies on rings round him."""

    def __init__(self, land, at, high):
        self.land, self.at0, self.lens, self.bed = land, at, high+2.5, land.bed
        self.rock = land.rock

    def form(self, x, y):
        return self.land.form(np.asarray(x)+self.at0[0], np.asarray(y)+self.at0[1])

    def lying(self, x, y):
        return self.land.lying(np.asarray(x)+self.at0[0], np.asarray(y)+self.at0[1])

    def wooded(self, x, y, z):
        return self.land.wooded(np.asarray(x)+self.at0[0], np.asarray(y)+self.at0[1], z)


class Beyond(Seen):
    """The same without the woods in which single trees stand."""

    def wooded(self, x, y, z):
        x, y = np.asarray(x)+self.at0[0], np.asarray(y)+self.at0[1]
        return self.land.wooded(x, y, z)*(self.land.beside(x, y, 400.) > 325.)


class Piece(ride.Leg):
    """One of the six."""
    air = .55

    def __init__(self, folder, name):
        self.name, self.scene = name, north.NAMES.index(name)
        urquhart.Place.__init__(self, folder)
        self.first, self.last = north.LOCKS[self.scene], north.LOCKS[self.scene+1]
        road = self.land.road()
        self.line = road.points[(road.metres > self.first-WALKS) & (road.metres < self.last+WALKS)]
        mid = int(np.searchsorted(road.metres, .5*(self.first+self.last)))
        # All sheets have their cells on one net, so the zero lies on it as well.
        self.zero = np.array([*np.round(road.points[mid]/128.)*128., np.round(road.level[mid])])
        self.stands = urquhart.Place.stands+self.zero

    def lie(self):
        land = north.North(north.NAMES.index(self.name))
        # He can go to the thicket, and finds no lawn before it.
        land.broad = 26., 36.
        return land

    # where he comes

    def past(self, s, more):
        """How far past the stretch, and so much more, a point of the road lies."""
        return np.maximum(np.maximum(self.first-more-s, s-self.last-more), 0.)

    def near(self, x, y):
        far = self.land.beside(x, y, 9e9)
        house, path = self.land.built(x, y)
        out = np.minimum.reduce([far, FAN[0]+FAN[1]*far, np.where(path < 40., path, 9e9), np.where(house < 40., np.maximum(house-1.5, 0.)+3., 9e9)])
        # past its last end it is drawn as coarsely as what lies beside it
        return np.maximum(out, 0.)+.7*self.past(self.land.road().at(x, y)[1], MORE)

    def trodden_far(self, x, y):
        s = self.land.road().at(x, y)[1]
        house, path = self.land.built(x, y)
        # The floor of a house is no turf.
        far = np.where((house < .3) | self.land.spanned(x, y, 3.4), 99., np.minimum(self.land.beside(x, y, WIDE), path))
        return np.where((far < WIDE) & (self.past(s, MORE-20.) <= 0.), far, 99.)

    def box(self, wide, more=MORE):
        """West, east, south and north of what lies so near to the road of this piece."""
        road = self.land.road()
        p = road.points[(road.metres > self.first-more) & (road.metres < self.last+more)]
        return p[:, 0].min()-wide, p[:, 0].max()+wide, p[:, 1].min()-wide, p[:, 1].max()+wide

    def earth(self):
        x, y, _ = self.zero
        box = x-2304., x+2304., y-2304., y+2304.
        # a net that all pieces have alike
        box = tuple(np.round(np.array(box)/128.)*128.)
        jobs = [(f'Ground | {level[0]}', (f'{self.name} ground {level[0]}', level, FAN, MORE), lambda level=level: self.land.sheets([level], box, self.near)) for level in (HILLS if self.name == 'mounth' else LEVELS)]
        seen = Seen(self.land, self.zero[:2], self.zero[2])

        jobs.append(('Mountains', (f'{self.name} mountains', ), lambda: self.moved(seen.mountains(1900., 11200. if self.name != 'ness' else 30000.))))
        with ThreadPoolExecutor(4) as pool:
            made = list(pool.map(lambda job: self.kept(job[1], LAND, job[2]), jobs))
        if self.name == 'mounth':
            made = [self.softer(mesh) if name.startswith('Ground') else mesh for (name, *_), mesh in zip(jobs, made)]
        for (name, *_), mesh in zip(jobs, made):
            (self.beside if name == 'Mountains' else self.part)(name, mesh)
        self.roles['Loch'] = 'water'
        self.beside('Loch', self.kept((f'{self.name} water', ), (*LAND, 'loch'), self.waters))

    def moved(self, mesh):
        """What was made round the zero of the scene, in the metres of the road."""
        v, f = mesh.arrays()
        v[:, :2] += self.zero[:2].astype('f4')
        mesh.parts, mesh.faces = [v], [f]
        return mesh

    def waters(self):
        """The rivers, and the loch or the sea where one is seen."""
        if self.name == 'ness':
            mesh = loch.sheet(self.land.kinds[self.scene].glen)
        elif self.name == 'tweed':
            kind = self.land.kinds[self.scene]
            # Its rivers have sheets of their own.
            mesh = loch.sheet(SimpleNamespace(height=self.land.height), middle=self.zero[:2], level=kind.up-kind.leg.sea, first=600.)
        else:
            mesh = kit.Mesh()
        for river in self.land.burns:
            crossings.water(mesh, river, self.land.height)
        return mesh

    def softer(self, mesh, cell=4., wide=3.5):
        """The spots of heather and grass run into each other the farther away they are."""
        v, f = mesh.arrays()
        d, _ = self.land.road().at(v[:, 0], v[:, 1])
        far = .72*smooth((d-170.)/330.)
        if not far.any():
            return mesh
        lo = v[:, :2].min(0)
        i, j = np.floor((v[:, :2]-lo)/cell).astype(int).T
        shape = i.max()+1, j.max()+1
        total = lambda w: ndimage.gaussian_filter(np.bincount(i*shape[1]+j, w, shape[0]*shape[1]).reshape(shape), wide)
        many = np.maximum(total(np.ones(len(v))), 1e-6)
        v = v.copy()
        for k in (6, 7, 8):
            v[:, k] += far*((total(v[:, k])/many)[i, j]-v[:, k])
        out = kit.Mesh()
        out.parts, out.faces, out.count = [v], [f], len(v)
        return out

    # what grows

    def mixed(self, x, y):
        return north.shares(self.land.road().at(x, y)[1])

    def stand(self, cell, most, salt, much, table, size, sink=.1, off=2.):
        """One kind of growth, from off to most metres beside the road: much says
        how likely a plant stands at a place, where the countries have shares w."""
        x, y, i, j = spots(cell, self.box(most), salt)
        far = self.land.beside(x, y, most+1.)
        house, path = self.land.built(x, y)
        # Nothing stands on the way to a house, and no tree is near it.
        # Beasts keep the grass short round a house.
        room = 9. if size[1] > 1.1 and cell > 3. else 15. if isinstance(table, dict) and {'rush', 'moor-grass'} & set(table) else 2.
        on = (far > off) & (far < most) & (house > room) & (path > min(off, 2.))
        if on.any():
            on[on] = dice(i[on], j[on], salt+2) < HOPE
        x, y, i, j = (v[on] for v in (x, y, i, j))
        if not len(x):
            return (np.empty(0, object), *[np.empty(0)]*5)
        look = self.land.form(x, y)
        w = self.mixed(x, y)
        on = (dice(i, j, salt+2) < much(x, y, look, w)) & (look['bare'] < .4) & (look['snow'] < .3) & (look['stream'] < .3)
        x, y, i, j, w = (v[on] for v in (x, y, i, j, w))
        if isinstance(table, tuple):
            kind = choose(table, tuple(w.T), dice(i, j, salt+3))
        else:
            kind = choose((table, ), (1.+0.*x, ), dice(i, j, salt+3))
        return kind, x, y, size[0]+(size[1]-size[0])*dice(i, j, salt+4), 2.*np.pi*dice(i, j, salt+5), np.full(len(x), -sink)

    def of(self, *names):
        """The share of these countries, out of the shares of all of them."""
        which = [north.NAMES.index(k) for k in names]
        return lambda w: w[:, which].sum(1)

    def woods(self):
        """The woods beyond those in which single trees stand."""
        far = lambda: self.moved(wildwood.canopy(Beyond(self.land, self.zero[:2], self.zero[2]), (0., 0., self.zero[2]+3.), 160.))
        mesh = self.kept((f'{self.name} woods', ), (*LAND, 'wildwood'), far)
        if mesh.count:
            self.beside('Woods beyond', mesh)

    def growth(self):
        rows = [q for q in self.grown() if len(q[0])]
        plants = tuple(np.concatenate(q) for q in zip(*rows))
        self.plants = wood.sized(wildwood.rows(self.land, plants))
        self.tall = tuple(v[np.isin(plants[0], list(wildwood.STEMS))] for v in plants)
        self.woods()
        x0, x1, y0, y1 = self.box(40.)
        copies = wildwood.sward(self.land, self.near, (np.array([x0, y0]), np.array([x1, y1])))
        for name, q in copies.items():
            self.borrow(name).extend(q.tolist())
        print('plants', len(self.plants), 'tufts', sum(map(len, copies.values())), flush=True)
        far, box = self.trodden_far, self.box(WIDE, MORE-20.)
        underwood.verges(self, far, box, self.land.turf)
        for name, rows in underwood.tufts(self.land, far, box).items():
            self.borrow(name).extend(rows.tolist())
        # Leaves and twigs lie as far as the thicket, ferns stand a little less far.
        underwood.lie(self, far, box, WIDE)
        self.plants = self.plants+wood.sized(wildwood.rows(self.land, underwood.plants(self.land, far, box, 43.)))
        print('with the floor of the woods', len(self.plants), 'plants', flush=True)

    def grown(self):
        p = lambda x, y: np.stack([x, y, 0.*x], 1)
        much = np.array([TREES[k][1] for k in north.NAMES])
        tables = tuple(TREES[k][0] for k in north.NAMES)
        wooded = self.land.wooded
        # On the land of the castle its own trees stand, as far as it has any.
        own = lambda x, y, w: np.where(wildwood.single(x, y), 1.-w[:, 5], 1.)
        out = [self.stand(6.4, 340., 2701, lambda x, y, look, w: (w@much)*own(x, y, w)*wooded(x, y, look['z']), tables, (.72, 1.30), off=3.4)]
        out.append(self.stand(3.1, 60., 2711, lambda x, y, look, w: .14*own(x, y, w)*wooded(x, y, look['z']), {'holly': .3, 'hazel': .3, 'thorn': .2, 'sloe': .2}, (.45, .95), off=3.))
        out.append(self.stand(.95, 60., 2721, lambda x, y, look, w: .60*self.land.bracken(x, y, look['z'])*own(x, y, w), {'bracken-dry': .8, 'bracken': .2}, (.5, .95), .03, 1.2))
        if self.name == 'vale':
            out += self.hedges()
        # thorns that sheep and wind have kept low, in thickets
        open_ = self.of('wear', 'tweed')
        bushes = lambda x, y: smooth((blots(p(x, y), 60., 1732)-.50)/.08)*smooth((blots(p(x, y), 13., 1733)-.50)/.10)
        out.append(self.stand(3.6, 260., 2731, lambda x, y, look, w: .50*open_(w)*bushes(x, y), {'sloe': .8, 'thorn-open': .2}, (.30, .74), off=7.))
        # rushes where the water stays
        damp = lambda x, y: smooth((blots(p(x, y), 11., 1752)-.52)/.07)*smooth((blots(p(x, y), 2.8, 1753)-.40)/.12)
        grass = self.of('wear', 'tweed', 'tay')
        out.append(self.stand(.45, 46., 2751, lambda x, y, look, w: .50*damp(x, y)*grass(w), {'rush': 1.}, (.26, .60), .02, .8))
        out.append(self.stand(.95, 46., 2756, lambda x, y, look, w: .30*(1.-damp(x, y))*grass(w)*smooth((blots(p(x, y), 7., 1757)-.44)/.12), {'moor-grass': 1.}, (.34, .78), .02, .8))
        # heather, and the yellow grass between it
        moor = self.of('mounth')
        bare = lambda look: (1.-look['peat'])*(1.-look['rock'])
        ling = lambda x, y, look: self.land.ling(x, y, look['z'])*bare(look)*(1.-smooth(look['wet']))*(1.-wooded(x, y, look['z']))
        heather = {'heather': .5, 'heather-wide': .5}
        if self.name in ('tay', 'mounth', 'ness'):
            out.append(self.stand(.70, 40., 2761, lambda x, y, look, w: .84*moor(w)*ling(x, y, look), heather, (.80, 1.55), .03, .25))
            out.append(self.stand(1.35, 130., 2771, lambda x, y, look, w: .80*moor(w)*ling(x, y, look), heather, (1.2, 2.1), .04, 40.))
            out.append(self.stand(.90, 40., 2781, lambda x, y, look, w: .54*moor(w)*bare(look)*(1.-ling(x, y, look)), {'moor-grass': 1.}, (.45, 1.15), .02, .15))
        if self.name in ('mounth', 'ness'):
            out += self.of_the_castle()
        out += crossings.grown(self)+roadside.grown(self)
        return out

    def hedges(self):
        """Thorn, hazel and sloe on the banks before York, with elms and ashes in them.
        Whoever sits on a horse does not look over them."""
        ends = lambda x, y: self.land.road().at(x, y)[1] < north.HEDGES+8.
        on = lambda x, y, wide: ends(x, y)*np.exp(-((self.land.road().at(x, y)[0]-north.HEDGE)/wide)**2)
        low = {'sloe': .30, 'thorn': .26, 'hazel': .24, 'thicket': .08, 'elder': .06, 'elm-young': .06}
        tall = {'elm-old': .34, 'ash': .26, 'elm-young': .22, 'ash-young': .18}
        out = [self.stand(.82, 9., 2801, lambda x, y, look, w: .92*(on(x, y, 1.05) > .45), low, (.62, 1.15), .05, 2.6),
               self.stand(4.6, 30., 2811, lambda x, y, look, w: .62*ends(x, y)*(self.land.road().at(x, y)[0] > 7.4)*(self.land.road().at(x, y)[0] < 13.), tall, (.70, 1.15), .1, 4.)]
        return out

    def of_the_castle(self):
        """What stands on the land of the castle, tree for tree as it is there."""
        it = self.land.kinds[-1].glen
        out = []
        for least, reach, (kinds, x, y, *rest) in ((3., 340., wildwood.trees(it)), (.5, 60., wildwood.low(it))):
            d, s = self.land.road().at(x, y)
            on = (d < reach) & (d > least+north.Ness.half) & (self.past(s, MORE+reach) <= 0.) & (self.mixed(x, y)[:, 5] > dice(np.rint(8.*x).astype('i8'), np.rint(8.*y).astype('i8'), 2791))
            out.append((kinds[on], x[on], y[on], *(v[on] for v in rest)))
        return out

    # what lies there and what people have made

    def settled(self):
        self.pebbles()
        stops.settle(self, self.first, self.last)
        crossings.settle(self, self.first, self.last)
        roadside.settle(self, self.first, self.last)

    def pebbles(self):
        """Stones that wheels and frost have brought up, most of them beside the road."""
        stony = self.of('mounth')
        for cell, size, salt, of_moor in ((1.1, (.10, .9), 1791, True), (2.3, (.08, .40), 1801, False)):
            x, y, i, j = spots(cell, self.box(46.), salt)
            house, path = self.land.built(x, y)
            off = np.where(house < 1.2, 99., np.minimum(self.land.beside(x, y, 60.), path))
            s = self.land.road().at(x, y)[1]
            on = (off < 46.) & (off > -.35) & (self.past(s, MORE) <= 0.)
            x, y, i, j, off = (v[on] for v in (x, y, i, j, off))
            look, w = self.land.form(x, y), self.mixed(x, y)
            most = stony(w)
            much = most*(.16+.5*look['rock']+.25*np.exp(-np.maximum(off, 0.)/1.2)) if of_moor else (1.-most)*(1.-.65*w[:, 0])*(s[on] > north.HEDGES+30.)*(.10+.35*np.exp(-np.maximum(off, 0.)/1.6))
            on = (dice(i, j, salt+2) < much) & (look['snow'] < .4)
            x, y, i, j, z, off = (v[on] for v in (x, y, i, j, look['z'], off))
            if not len(x):
                continue
            r = size[0]*(size[1]/size[0])**(dice(i, j, salt+3)**2.2)
            r = np.where(off < .3, np.minimum(r, .16), r)
            r = np.where((r > .30) & (off < .75*r+.6), .30, r)
            dx, dy = self.land.slope(x, y, .3)
            for a, b, c, s, k, m, u, v in zip(x, y, z, r, i, j, dx, dy):
                n = int(dice(k, m, salt+4)*boulders.MANY)
                self.prototype(f'Boulder {n:02}', lambda n=n: ride.weathered(boulders.boulder(self.own('boulder', n), n), n)).append(
                    [a, b, c-(.08+.26*float(dice(k, m, salt+6)))*s, 6.28*float(dice(k, m, salt+5)), max(s/boulders.SIZE, .12), float(np.clip(u, -.9, .9)), float(np.clip(v, -.9, .9))])
                if s > .30:
                    self.solid.append(city_ground.rectangle((a, b), (1., 0.), (.7*s, .6*s)))

    def floored(self, z, lo):
        """Lay the floors of the houses into the map of the heights."""
        for ring, low, high in self.levels:
            ring = np.asarray(ring, float)
            (i, j), x, y = self.cells(ring, lo, z.shape[::-1])
            on = strone.signed(ring, x, y) > -.02
            # a piece of a bridge rises from its first side to the third
            a, b = .5*(ring[0]+ring[1]), .5*(ring[2]+ring[3])
            t = np.clip(((x-a[0])*(b-a)[0]+(y-a[1])*(b-a)[1])/((b-a)@(b-a)), 0., 1.) if high != low else 0.*x
            z[j[on], i[on]] = (low+(high-low)*t)[on]

    @staticmethod
    def free(s):
        """How far from the middle of the road he can go after so many metres of it."""
        return LANE+(WIDE-LANE)*smooth((s-north.HEDGES-2.)/40.)

    # the scene, in its own metres

    def site(self):
        self.level()
        x0, x1, y0, y1 = self.box(WIDE+4., WALKS)
        lo = np.floor(np.array([x0, y0]))
        hi = np.ceil(np.array([x1, y1]))
        n = (np.round((hi-lo)/PITCH)+1).astype(int)
        x, y = np.meshgrid(lo[0]+np.arange(n[0])*PITCH, lo[1]+np.arange(n[1])*PITCH)
        d, s = self.land.road().at(x.ravel(), y.ravel())
        out = ((d > np.minimum(self.free(s), roadside.rim(x.ravel(), y.ravel())+.5)) | (self.past(s, WALKS-1.) > 0.)).reshape(x.shape)
        z = np.full(x.shape, self.zero[2])
        some = (d < WIDE+3.).reshape(x.shape)
        z[some] = self.land.height(x[some], y[some])
        z = tread.lifted(self.land, z, lo, PITCH)
        self.floored(z, lo)
        gx, gy = np.gradient(z.T, PITCH)
        shut = (np.hypot(gx, gy) > 1.2)[:-1, :-1] | out.T[:-1, :-1]
        shut |= np.asarray(city_ground.drawn(self.solid, 1, None, lo, hi, PITCH)).T > 0
        shut[:2], shut[-2:], shut[:, :2], shut[:, -2:] = True, True, True, True
        i, j = np.where(shut)
        boxes = np.array(wood.merged(i, j, PITCH))+np.tile(lo, 2)
        kinds, sx, sy, size = self.tall[:4]
        half = .86*size*np.array([wildwood.STEMS[k] for k in kinds]) if len(kinds) else np.zeros(0)
        d, s = self.land.road().at(sx, sy)
        on = (d < WIDE+1.) & (self.past(s, WALKS) <= 0.)
        boxes = np.concatenate([boxes, np.stack([sx-half, sy-half, sx+half, sy+half], 1)[on]])-np.tile(self.zero[:2], 2)
        print('barriers', len(boxes), 'cells', x.size)
        self.planted(self.plants)
        at = self.line[int(2*WALKS)]
        ahead = self.line[int(2*WALKS)+40]
        high = float(self.land.height(*at))-self.zero[2]+1.6
        site = dict(place=self.name, stands=self.stands.tolist(), lower=(lo-self.zero[:2]).tolist(), pitch=PITCH, shape=[int(v) for v in n], clear=self.air,
                    height_mm=np.rint(1000.*(z-self.zero[2])).astype(int).ravel().tolist(), barriers=np.round(boxes, 3).tolist(),
                    smokes=self.shifted(self.smokes), fires=self.shifted(self.fires), interiors=[self.room(q) for q in self.interiors],
                    seats=city_build.rounded([self.seat(q) for q in self.seats]), lamps=self.shifted(self.lamps),
                    plants=[dict(t, root=np.round(np.array(t['root'])-self.zero, 3).tolist()) for t in self.plants],
                    patches={k: np.round(np.array(v, float)-np.array([*self.zero, 0., 0., 0., 0.]), 4).tolist() for k, v in sorted(self.patches.items())})
        # What lies beside the ground of the scene has its place in its corners.
        return site, dict(eye=[*(at-self.zero[:2]).tolist(), high], aim=[*(ahead-self.zero[:2]).tolist(), high])

    def shifted(self, rows):
        """Places with more numbers behind them, in the metres of the scene."""
        return [np.round([*(np.array(q[:3])-self.zero), *q[3:]], 3).tolist() for q in rows]

    def room(self, it):
        return dict(it, center=(np.array(it['center'])-self.zero).tolist(), openings=self.shifted(it['openings']))

    def seat(self, it):
        flat, high = self.zero[:2], self.zero[2]
        out = dict(it, at=np.array(it['at'])-self.zero, feet=np.array(it['feet'])-flat, sword=[np.array(p)-flat for p in it['sword']])
        if 'bed' in it:
            b = it['bed']
            out['bed'] = dict(b, hips=np.array(b['hips'])-self.zero, pillow=b['pillow']-high, heels=[h-high for h in b['heels']])
        return out

    def write(self):
        for v, _ in (it for _, it in self.parts):
            v[:, :3] -= self.zero.astype('f4')
        super().write()
        # north_locks.py asks for it
        (self.folder/'zero.json').write_text(json.dumps(self.zero.tolist()), encoding="utf8")


def main():
    names = sys.argv[3].split(',') if len(sys.argv) > 3 else list(north.NAMES)
    for name in names:
        clock = time.time()
        it = Piece(Path(sys.argv[1])/name, name)
        print(name, 'zero at', it.zero.tolist(), 'from', it.first, 'to', it.last, flush=True)
        for step in ('earth', 'settled', 'growth'):
            getattr(it, step)()
            print(f'{name} {step:8} {time.time()-clock:6.1f} s', flush=True)
        it.write()
        print(f'{name} done {time.time()-clock:.1f} s', flush=True)


if __name__ == '__main__':
    main()
