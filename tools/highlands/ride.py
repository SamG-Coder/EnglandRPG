"""Build the legs of the journey north: FOLDER/<name>.json with its payload for
each of them.

    python tools/highlands/ride.py FOLDER VILLAGE [NAMES] [FURTHER TREES]

VILLAGE is the prepared village without the ending of its file. stretch.py has
the land, and this puts growth, stones and what people have made on it."""
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city'), str(HERE.parent/'way')]
import boulders  # noqa: E402
import ground as city_ground  # noqa: E402
import loch  # noqa: E402
import standing  # noqa: E402
import street  # noqa: E402
import stretch  # noqa: E402
import tread  # noqa: E402
import urquhart  # noqa: E402
import wildwood  # noqa: E402
import wood  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402
from wildwood import choose, spots  # noqa: E402

# how far he can walk about beside the road, west and south, east and north
ROOM = np.array([-34., -96.]), np.array([34., 98.])
LAND = ('stretch', 'glen', 'strone', 'legs', 'heights', 'quick', 'evenly', 'standing')
OAKS = {'oak': .46, 'holly': .13, 'thorn': .12, 'hazel': .12, 'birch-gold': .11, 'ash-wide': .06}


def weathered(mesh, k):
    """A stone that has lain in the open since the ice: grey-brown, with lichen on
    it, and dark with earth below."""
    v, f = mesh.arrays()
    v = v.copy()
    p = v[:, :3]
    grey = v[:, 6:9].mean(1, keepdims=True)
    tone = (.45*v[:, 6:9]+.55*grey*[1.06, 1., .90])*.66
    pale = smooth((noise(p, .085, 950+k)*.6+noise(p, .03, 970+k)*.4-.60)/.05)*smooth((v[:, 5]+.1)/.4)
    tone += (np.array([.235, .240, .205])-tone)*(.62*pale)[:, None]
    high = (p[:, 2]-p[:, 2].min())/np.ptp(p[:, 2])
    v[:, 6:9] = tone*(.45+.55*smooth((high-.22-.25*(noise(p, .09, 990+k)-.5))/.25))[:, None]
    mesh.parts, mesh.faces, mesh.count = [v], [f], len(v)
    return mesh


class Leg(urquhart.Place):
    """One of them. name is that of the place in the game."""
    air = .45

    def __init__(self, folder, name):
        self.name = name
        super().__init__(folder)
        self.stands = np.array([-700.*stretch.KINDS[name].seed, 3000., 0.])

    def lie(self):
        return stretch.KINDS[self.name]()

    def near(self, x, y):
        far = np.full(len(x), 60.)
        on, off, _ = self.land.road().near(x, y, 60.)
        far[on] = np.minimum(far[on], abs(off)-self.land.road().half-.3)
        lo, hi = ROOM
        room = np.maximum(np.maximum(lo[0]-x, x-hi[0]), np.maximum(lo[1]-70.-y, y-hi[1]-70.))
        return np.maximum(np.minimum(far, 22.+.10*far), 0.)+np.maximum(room, 0.)*.7

    def earth(self):
        box = -2304., 2304., -2304., 2304.
        if self.name == 'galtres':
            # The road is clay: what has fallen as rain stands in the ruts and in the ditch.
            pools, self.land.damp = standing.sheet(self.land, (-13., 13., ROOM[0][1]-40., ROOM[1][1]+40.), lambda look: (look['bare'] > .35) | (look['wet'] > .3))
            self.roles['Standing water'] = 'water'
            self.beside('Standing water', pools)
        levels = [(.0625, 0., .12, 0.), (.125, .05, 12., .003), (.25, 11.8, 27., .008), (.5, 26., 38., .02), (1., 37., 90., .06), (4., 86., 760., .20), (8., 740., 1500., .40), (16., 1470., 9e9, .7)]
        jobs = [(f'Ground | {level[0]}', (f'{self.name} ground {level[0]}', level),
                 lambda level=level: self.land.sheets([level], box, self.near, self.own('earth', *level))) for level in levels]
        jobs.append(('Mountains', (f'{self.name} mountains', ), lambda: self.land.mountains(1900., 11200.)))
        if self.name == 'border':
            # the sea before Berwick
            self.roles['Loch'] = 'water'
            self.beside('Loch', self.kept((f'{self.name} sea', ), (*LAND, 'loch'), lambda: loch.sheet(self.land, level=-self.land.leg.sea, first=600.)))
        for name, key, work in jobs:
            mesh = self.kept(key, LAND, work)
            (self.beside if name == 'Mountains' else self.part)(name, mesh)

    # what grows

    def clear(self, x, y, reach=12.):
        """How far the road is."""
        out = np.full(len(x), reach)
        on, off, _ = self.land.road().near(x, y, reach)
        out[on] = abs(off)-self.land.road().half
        return out

    def stand(self, cell, box, salt, much, table, size, sink=.1, off=2.):
        """One kind of growth: much says how likely a plant stands at a place."""
        x, y, i, j = spots(cell, box, salt)
        look = self.land.form(x, y)
        on = (dice(i, j, salt+2) < much(x, y, look)) & (self.clear(x, y) > off) & (look['bare'] < .4) & (look['snow'] < .3)
        x, y, i, j = (v[on] for v in (x, y, i, j))
        kind = choose((table, ), (1.+0.*x, ), dice(i, j, salt+3))
        return kind, x, y, size[0]+(size[1]-size[0])*dice(i, j, salt+4), 2.*np.pi*dice(i, j, salt+5), np.full(len(x), -sink)

    def growth(self):
        rows = getattr(self, f'grow_{self.name}')()
        plants = tuple(np.concatenate(q) for q in zip(*rows))
        self.plants = wood.sized(wildwood.rows(self.land, plants))
        self.tall = tuple(v[np.isin(plants[0], list(wildwood.STEMS))] for v in plants)
        lo, hi = ROOM
        copies = wildwood.sward(self.land, self.near, (lo-[0., 40.], hi+[0., 40.]))
        for name, q in copies.items():
            self.borrow(name).extend(q.tolist())
        print('plants', len(self.plants), 'tufts', sum(map(len, copies.values())), flush=True)
        self.underfoot(lambda x, y: urquhart.trodden(self.land.ways, x, y), (-36., 36., -150., 150.), self.land.turf)

    def grow_galtres(self):
        wooded = self.land.wooded
        far = wildwood.canopy
        self.beside('Woods beyond', self.kept((f'{self.name} woods', ), (*LAND, 'wildwood'), lambda: far(self.land, (0., 0., 3.), 330.)))
        some = lambda x, y, look: .92*wooded(x, y, look['z'])
        return [self.stand(6.4, (-345., 345., -345., 345.), 1701, lambda x, y, look: some(x, y, look)*(np.hypot(x, y) < 340.), OAKS, (.72, 1.30), off=4.),
                self.stand(3.1, (-60., 60., -170., 170.), 1711, lambda x, y, look: .16*some(x, y, look), {'holly': .3, 'hazel': .3, 'thorn': .2, 'sloe': .2}, (.45, .95), off=3.4),
                self.stand(1.2, (-40., 40., -120., 120.), 1721, lambda x, y, look: .34*smooth((blots(np.stack([x, y, 0.*x], 1), 9., 1722)-.50)/.08), {'bracken-dry': 1.}, (.6, 1.1), .03, 1.4)]

    def grow_border(self):
        p = lambda x, y: np.stack([x, y, 0.*x], 1)
        # Sheep and wind keep the bushes low, and they stand together in thickets.
        bushes = lambda x, y, look: smooth((blots(p(x, y), 60., 1732)-.50)/.08)*smooth((blots(p(x, y), 13., 1733)-.50)/.10)
        # Rushes stand close to each other where the water stays, and none between.
        damp = lambda x, y: smooth((blots(p(x, y), 11., 1752)-.52)/.07)*smooth((blots(p(x, y), 2.8, 1753)-.40)/.12)
        return [self.stand(3.6, (-300., 300., -300., 300.), 1731, lambda x, y, look: .55*bushes(x, y, look), {'sloe': 1.}, (.30, .74), off=8.),
                self.stand(.80, (-70., 70., -160., 160.), 1741, lambda x, y, look: .72*self.land.bracken(x, y, look['z']), {'bracken-dry': .78, 'bracken': .22}, (.5, .95), .03, 1.2),
                self.stand(.40, (-56., 56., -145., 145.), 1751, lambda x, y, look: .66*damp(x, y), {'rush': 1.}, (.26, .60), .02, .8),
                self.stand(.85, (-56., 56., -145., 145.), 1756, lambda x, y, look: .34*(1.-damp(x, y))*smooth((blots(p(x, y), 7., 1757)-.44)/.12), {'moor-grass': 1.}, (.34, .78), .02, .8)]

    def grow_drumochter(self):
        p = lambda x, y: np.stack([x, y, 0.*x], 1)
        ling = lambda x, y, look: self.land.ling(x, y, look['z'])*(1.-look['peat'])*(1.-look['rock'])*(1.-smooth(look['wet']))
        heather = {'heather': .5, 'heather-wide': .5}
        return [self.stand(.62, (-48., 48., -140., 140.), 1761, lambda x, y, look: .86*ling(x, y, look), heather, (.70, 1.45), .03, .25),
                self.stand(1.25, (-130., 130., -220., 220.), 1771, lambda x, y, look: .80*((abs(x) > 47.) | (abs(y) > 139.))*ling(x, y, look), heather, (1.2, 2.1), .04, 1.),
                self.stand(1.15, (-130., 130., -220., 220.), 1785, lambda x, y, look: .62*((abs(x) > 47.) | (abs(y) > 139.))*(1.-look['peat'])*(1.-look['rock'])*(1.-ling(x, y, look)), {'moor-grass': 1.}, (.9, 1.6), .03, 1.),
                self.stand(.78, (-48., 48., -140., 140.), 1781, lambda x, y, look: .56*(1.-look['peat'])*(1.-look['rock'])*(1.-ling(x, y, look)), {'moor-grass': 1.}, (.45, 1.15), .02, .15)]

    # what lies there and what people have made

    def settled(self):
        self.pebbles()
        getattr(self, f'things_{self.name}', lambda: None)()

    def pebbles(self):
        """Stones that wheels and frost have brought up, most of them beside the road."""
        cell, size = (1.1, (.10, .9)) if self.land.stones else (2.3, (.08, .40))
        x, y, i, j = spots(cell, (-46., 46., -140., 140.), 1791)
        look = self.land.form(x, y)
        off = self.clear(x, y, 20.)
        # In the clay of the vale lie few.
        much = (.10+.35*np.exp(-np.maximum(off, 0.)/1.6))*(.35 if self.name == 'galtres' else 1.) if not self.land.stones else (.16+.5*look['rock']+.25*np.exp(-np.maximum(off, 0.)/1.2))
        on = (dice(i, j, 1793) < much) & (off > -.35) & (look['snow'] < .4)
        x, y, i, j, z, off = (v[on] for v in (x, y, i, j, look['z'], off))
        r = size[0]*(size[1]/size[0])**(dice(i, j, 1794)**2.2)
        r = np.where(off < .3, np.minimum(r, .16), r)
        if self.land.stones:
            # Loaded ponies meet on a path 1.7 metres wide: a stone that nobody
            # steps over leaves 1.2 metres on each side of its middle.
            r = np.where((r > .30) & (off < .75*r+.6), .30, r)
        dx, dy = self.land.slope(x, y, .3)
        for a, b, c, s, k, m, u, v in zip(x, y, z, r, i, j, dx, dy):
            n = int(dice(k, m, 1795)*boulders.MANY)
            self.prototype(f'Boulder {n:02}', lambda n=n: weathered(boulders.boulder(self.own('boulder', n), n), n)).append(
                [a, b, c-(.08+.26*float(dice(k, m, 1797)))*s, 6.28*float(dice(k, m, 1796)), max(s/boulders.SIZE, .12), float(np.clip(u, -.9, .9)), float(np.clip(v, -.9, .9))])
            if s > .30:
                self.solid.append(city_ground.rectangle((a, b), (1., 0.), (.7*s, .6*s)))

    def things_border(self):
        """A hurdle across half of the road and a shelter of turf, where men look
        into the carts."""
        road = self.land.road()
        k = int(np.argmin(abs(road.points[:, 1]-24.)))
        at = road.points[k]
        for n in range(3):
            q = at+[2.9+1.75*n, .15*n]
            self.hurdle(q, (1., .05))
            self.solid.append(city_ground.rectangle(q, (1., .05), (.92, .09)))
        for name, make_, q, way, half in (('Cask', street.cask, at+[4.4, 1.6], (1., 0.), (.33, .33)), ('Firewood', None, at+[6.2, 2.0], (1., .1), (.5, .5))):
            if make_ is None:
                self.pile(name, q, way)
            else:
                self.put(name, lambda make_=make_, name=name: make_(self.own(name)), q, way)
            self.solid.append(city_ground.rectangle(q, way, half))

    def site(self):
        self.level()
        lo, hi = ROOM
        n = (np.round((hi-lo)/urquhart.PITCH)+1).astype(int)
        x, y = np.meshgrid(lo[0]+np.arange(n[0])*urquhart.PITCH, lo[1]+np.arange(n[1])*urquhart.PITCH)
        z = self.land.height(x, y)
        gx, gy = np.gradient(z.T, urquhart.PITCH)
        z = tread.lifted(self.land, z, lo, urquhart.PITCH)
        shut = (np.hypot(gx, gy) > 1.2)[:-1, :-1]
        shut |= np.asarray(city_ground.drawn(self.solid, 1, None, lo, hi, urquhart.PITCH)).T > 0
        shut[:2], shut[-2:], shut[:, :2], shut[:, -2:] = True, True, True, True
        i, j = np.where(shut)
        boxes = np.array(wood.merged(i, j, urquhart.PITCH))+np.tile(lo, 2)
        kinds, sx, sy, size = self.tall[:4]
        half = .86*size*np.array([wildwood.STEMS[k] for k in kinds]) if len(kinds) else np.zeros(0)
        on = (sx > lo[0]+1.) & (sx < hi[0]-1.) & (sy > lo[1]+1.) & (sy < hi[1]-1.)
        boxes = np.concatenate([boxes, np.stack([sx-half, sy-half, sx+half, sy+half], 1)[on]])
        self.planted(self.plants)
        at = np.array([float(np.interp(stretch.START, self.land.road().points[:, 1], self.land.road().points[:, 0])), stretch.START])
        eye = [*at.tolist(), float(self.land.height(*at))+1.6]
        site = dict(place=self.name, stands=self.stands.tolist(), lower=lo.tolist(), pitch=urquhart.PITCH, shape=[int(v) for v in n], clear=self.air,
                    height_mm=np.rint(1000.*z).astype(int).ravel().tolist(), barriers=np.round(boxes, 3).tolist(), plants=list(self.plants),
                    patches={k: np.round(np.array(v, float), 4).tolist() for k, v in sorted(self.patches.items())})
        return site, dict(eye=eye, aim=[at[0], at[1]+20., eye[2]])


def main():
    names = sys.argv[3].split(',') if len(sys.argv) > 3 else list(stretch.KINDS)
    for name in names:
        clock = time.time()
        it = Leg(Path(sys.argv[1])/name, name)
        for step in ('earth', 'settled', 'growth'):
            getattr(it, step)()
            print(f'{name} {step:8} {time.time()-clock:6.1f} s', flush=True)
        it.write()
        print(f'{name} done {time.time()-clock:.1f} s', flush=True)


if __name__ == '__main__':
    main()

