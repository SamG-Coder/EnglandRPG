"""Build the village where the archers lie in July 1367: FOLDER/camp.json with its
payload and its maps.

    node tools/way/trees.mjs TREEGEN FOLDER/../trees tools/camp/trees.json
    python tools/camp/camp.py FOLDER VILLAGE [STEPS] [FURTHER TREES]

VILLAGE is the prepared village without the ending of its file, which lends its
maps, some grass and its sky. Everything else is made from numbers: village.py has
the plan, and this file sets everything in its place.

docs/history/camp.md says what is known of such a village, and what is ours."""
import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), *(str(HERE.parent/q) for q in ('highlands', 'city', 'way'))]
import adobe  # noqa: E402
import build as city_build  # noqa: E402
import caliza  # noqa: E402
import cerca  # noqa: E402
import eras  # noqa: E402
import furniture as made  # noqa: E402
import harvest  # noqa: E402
import ground as city_ground  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import plain  # noqa: E402
import quarters  # noqa: E402
import rubblework as rubble  # noqa: E402
import santa_maria  # noqa: E402
import street  # noqa: E402
import strone  # noqa: E402
import tackle  # noqa: E402
import tread  # noqa: E402
import turned  # noqa: E402
import urquhart  # noqa: E402
import village  # noqa: E402
import wares  # noqa: E402
import wildwood  # noqa: E402
import wood  # noqa: E402
from path import dice  # noqa: E402
from caliza import FAR, NEAR, OVER  # noqa: E402
from quick import blots, noise  # noqa: E402
from scipy import ndimage  # noqa: E402
from village import HOUSES, PITCH, ROOM, SPOTS, SUNNY, TREES, WALLS  # noqa: E402
from weather import smooth  # noqa: E402
from wildwood import choose, spots  # noqa: E402

wildwood.STEMS.update({'holm-oak': .32, 'holm-oak-old': .50, 'field-elm': .42, 'white-poplar': .34, 'white-poplar-thin': .23, 'almond': .17, 'stone-pine': .36, 'vine': .05})
# At the end of July all that is not a tree is dead and dry, but for the mallow and the fennel.
turned.SHADES.update({'eryngo': (.215, .185, .105), 'brome': (.330, .255, .120), 'feather-grass': (.370, .305, .175), 'mullein': (.190, .175, .115),
                      'fennel': (.170, .165, .062), 'chicory': (.165, .150, .062)})


class Camp(urquhart.Place):
    name = 'camp'
    # far from the village and the city, for each place has clouds and air of its own
    stands = np.array([-4000., -9000., 0.])

    def __init__(self, folder):
        super().__init__(folder)
        self.stands = Camp.stands
        # small boxes that are solid just as they are
        self.small = []

    def lie(self):
        return plain.laid(self.reach)

    def reach(self, x, y):
        """Metres from each place to where somebody can come."""
        if not hasattr(self, 'far'):
            self.far = village.reach()
        lo, step, _, far = self.far
        x, y = np.asarray(x, float), np.asarray(y, float)
        return ndimage.map_coordinates(far, [(x.ravel()-lo[0])/step-.5, (y.ravel()-lo[1])/step-.5], order=1, mode='constant', cval=60.).reshape(x.shape)

    def built(self, x, y, step=.25):
        """Whether a house, a wall or a court stands there."""
        if not hasattr(self, 'within'):
            lo, hi = np.array([-92., -66.]), np.array([88., 80.])
            self.within = lo, np.asarray(city_ground.drawn(village.solids().values(), 1, None, lo, hi, step)).T > 0
        lo, full = self.within
        i, j = (np.clip(((np.asarray(v, float)-lo[k])/step).astype(int), 0, full.shape[k]-1) for k, v in enumerate((x, y)))
        return full[i, j]

    def seer(self):
        if not hasattr(self, 'views'):
            self.views = village.Sight(self.land.height)
        return self.views

    def sight(self, a, b, high=2.4):
        """How closely somebody can look at a face from a to b, whose outside is on the right hand:
        CLOSE where people talk, NEAR if he can stand before it, and else by how far off he sees
        the head of it."""
        return self.seen(a, b, high)[0]

    def seen(self, a, b, high=2.4):
        """The same, and the height from which up he sees it."""
        if not hasattr(self, 'known'):
            self.known = {}
        key = (*np.round([*a, *b], 3), round(high, 2))
        if key not in self.known:
            a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
            long = np.hypot(*(b-a))
            d = (b-a)/max(long, 1e-6)
            out = caliza.right(d)
            s = np.linspace(min(.3, .3*long), max(long-.3, .7*long), max(2, int(long/1.6)+1))[:, None]
            p = a+d*s+out*.35
            ground = self.land.height(*p.T)
            shut = np.array([self.seer().behind(q+out*.30, z+.55*high) for q, z in zip(p, ground)])
            if shut.mean() > .7:
                # Another house stands against it, and only a dark gap is seen between them.
                self.known[key] = FAR, -9e9
                return self.known[key]
            p, ground = p[~shut], ground[~shut]
            foot = min(self.seer().of(q, out, z+.45) for q, z in zip(p, ground))
            head = min(self.seer().of(q, out, z+high-.05) for q, z in zip(p, ground))
            # Over a wall one may see its foot as well, but nobody bends down to it there.
            here = min(float(self.reach(*(p+out*more).T).min()) for more in (.25, .65))
            if foot < 3.5 and here < 1.1:
                talk = min(float(np.hypot(*(q-a-d*np.clip((q-a)@d, 0., long)))) for q in np.array(village.TALKS))
                self.known[key] = caliza.CLOSE if talk < 2.6 else NEAR, -9e9
            elif head > 90.:
                # Nobody sees it but a bird.
                self.known[key] = FAR, -9e9
            else:
                since = next((share for share in (.25, .5, .75) if min(self.seer().of(q, out, z+share*high) for q, z in zip(p, ground)) < 90.), .9)
                self.known[key] = OVER if min(head, foot) < 7.5 else FAR, float(ground.min())+(0. if foot < 90. else (since-.25)*high)
        return self.known[key]

    def near(self, x, y):
        """How closely the earth is looked at: how far from where somebody goes a place lies,
        and less than nought where the low sun meets the wheel marks of the street."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        lo, hi = ROOM
        # The next coarser net begins within the walls, where nobody sees it.
        out = np.hypot(np.maximum(np.maximum(lo[0]-x, x-hi[0]), 0.), np.maximum(np.maximum(lo[1]-y, y-hi[1]), 0.))
        far = np.where(out > 28., 30.+.6*(out-28.), np.maximum(self.reach(x, y)-.62, 0.))
        # Within so many metres nobody bends down: behind the walls, and among the floors.
        street_ = np.full(len(x), 60.)
        on, off, _ = self.land.road().near(x, y, 60.)
        street_[on] = np.maximum(abs(off)-3.6, 0.)
        for half, line in self.paths():
            q, off, _ = line.near(x, y, half+3.)
            street_[q] = np.minimum(street_[q], np.maximum(abs(off)-half, 0.))
        plaza = np.maximum(np.maximum(4.-x, x-12.), np.maximum(11.-y, y-25.))
        street_ = np.minimum(street_, np.maximum(plaza, 0.))
        # Beyond the upper gate the road is looked at less than the street.
        street_ = np.maximum(street_, smooth((x-41.)/3.))
        far = np.maximum(far, .25*np.minimum(street_, 1.))
        deep = np.max([np.min([x-x0, x1-x, y-y0, y1-y], 0) for x0, x1, y0, y1 in SUNNY], 0)
        level = np.full(len(x), -9.)
        on, off, _ = self.land.road().near(x, y, 9.)
        level[on] = 2.6-abs(off)
        deep = np.minimum(deep, level)
        # Where one net goes over into the next there is a small step, so it must not come at once.
        deep = np.minimum(deep, self.low_sun(x, y))
        return np.where((deep > 0.) & (far <= 0.), -deep, far) if len(x) else far

    def low_sun(self, x, y, step=.25):
        """How far within the light of the low sun of the story the ground there lies, in metres
        and from a map of it. Outside it is nought."""
        if not hasattr(self, 'glows'):
            self.glows = []
            for x0, x1, y0, y1 in SUNNY:
                gx, gy = np.meshgrid(np.arange(x0, x1, step)+.5*step, np.arange(y0, y1, step)+.5*step, indexing='ij')
                z = self.low_ground(gx.ravel(), gy.ravel())+.06
                on = np.any([self.seer().lit(gx.ravel(), gy.ravel(), z, village.sun(village.DAY, hour)) for hour in village.LOW_SUN], 0).reshape(gx.shape)
                self.glows.append((x0, y0, ndimage.distance_transform_edt(ndimage.binary_dilation(on, iterations=2))*step))
        out = np.zeros(len(x))
        for x0, y0, deep in self.glows:
            at = [(x-x0)/step-.5, (y-y0)/step-.5]
            out = np.maximum(out, ndimage.map_coordinates(deep, at, order=1, mode='constant')-.5*step)
        return np.maximum(out, 0.)

    def paths(self):
        """The lanes as ways, for whoever asks how far one is."""
        if not hasattr(self, 'lines'):
            self.lines = [(half, strone.Way(np.array(line), half, 1., 1)) for half, line in (*village.LANES.values(), *village.PAVED.values())]
        return self.lines

    LAND = ()

    def sheet(self, level, box):
        """A sheet of earth, kept beside the scene until something changes that it follows."""
        own = b''.join((HERE.parent/q).read_bytes() for q in ('camp/plain.py', 'highlands/glen.py', 'highlands/stretch.py', 'highlands/strone.py'))+Path(__file__).read_bytes().split(b'def near')[1].split(b'LAND =')[0]
        mark = hashlib.sha256(own+repr((level, sorted(village.solids().items()), village.FLOORS, village.LANES, village.PAVED, ROOM, SUNNY)).encode()).hexdigest()[:16]
        file = self.folder/'kept'/f'ground-{level[0]}-{mark}.npz'
        mesh = kit.Mesh()
        if file.exists():
            it = np.load(file)
            mesh.parts, mesh.faces, mesh.count = [it['v']], [it['f']], len(it['v'])
            return mesh
        mesh = self.land.sheets([level], box, self.near)
        file.parent.mkdir(parents=True, exist_ok=True)
        for old in file.parent.glob(f'ground-{level[0]}-*.npz'):
            old.unlink()
        v, f = mesh.arrays()
        np.savez(file, v=v, f=f)
        return mesh

    def earth(self):
        box = -2304., 2304., -2304., 2304.
        for level in [(.03125, -99., 0., 0.), (.0625, -.10, .10, .0008), (.125, .04, 1.2, .0018), (.25, 1.05, 9., .005), (.5, 8.6, 24., .02), (1., 23., 62., .06), (4., 58., 300., .20), (8., 288., 740., .40), (16., 720., 9e9, .7)]:
            self.part(f'Ground | {level[0]}', self.sheet(level, box))
        self.beside('Mountains', self.beyond())

    def beyond(self):
        """The plain and its hills as far as one sees."""
        turn, ring = np.linspace(0., 2.*np.pi, 721), np.geomspace(1900., 16000., 100)
        a, r = np.meshgrid(turn, ring, indexing='ij')
        x, y = (r*np.sin(a)).ravel(), (r*np.cos(a)).ravel()
        look = self.land.form(x, y)
        z = look['z']-np.where(r.ravel() < 2000., 10., 0.)
        p = np.stack([x, y, z], 1)
        g = p.reshape(*a.shape, 3)
        n = kit.unit(np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0)).reshape(-1, 3))
        n = np.where(n[:, 2:] < 0., -n, n)
        tone, *_ = self.land.cover(x, y, look, np.hypot(n[:, 0], n[:, 1]))
        m, k = a.shape
        i, j = (v.ravel() for v in np.meshgrid(np.arange(m-1), np.arange(k-1), indexing='ij'))
        s = i*k+j
        f = np.concatenate([np.stack([s, s+k, s+k+1], 1), np.stack([s, s+k+1, s+1], 1)])
        wrong = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])[:, 2] < 0.
        f[wrong] = f[wrong][:, ::-1]
        mesh = kit.Mesh()
        mesh.add(p, n, p[:, :2], tone, 'ground', f, 1., 0.)
        return mesh

    # what is built

    def walls(self):
        for k, (name, h) in enumerate(HOUSES.items()):
            self.kept_part(f'House | {name}', (k, name, h), lambda k=k, name=name, h=h: self.house(name, k+1, h))
            self.roof(name, k+1, h)
        for k, row in enumerate(village.yards()):
            self.kept_part(f'Yard wall | {k+1}', (k, row), lambda k=k, row=row: self.yard(k, *row))
            self.capped(k, *row)
        for name, row in village.RUINS.items():
            self.kept_part(f'Ruin | {name}', (name, row), lambda name=name, row=row: self.ruin(name, *row))
        it = cerca.Masonry(self.land, self.seen, self.own)
        for name, line in village.rings().items():
            self.kept_part(f'Village wall | {name}', (line, village.THICK, village.HIGH), lambda name=name, line=line: self.made(it.ring, name, line, village.THICK, village.HIGH))
        for name, g in village.GATES.items():
            self.kept_part(f'Gate | {name}', g, lambda name=name, g=g: self.made(it.gate, name, g))
        self.kept_part('Castle', village.CASTLE, lambda: self.made(it.castle))
        for k, line in enumerate(self.joined(village.CHURCHYARD)):
            self.kept_part(f'Churchyard | {k+1}', line, lambda line=line, k=k: self.made(it.ring, f'yard {k}', line, .55, 1.02, .30, caliza.MUD))
        for k, line in enumerate(self.joined(village.BALKS)):
            self.kept_part(f'Balk | {k+1}', line, lambda line=line, k=k: self.made(it.ring, f'balk {k}', line, .62, village.BALK, .32, caliza.MUD))
        self.church()
        for k, (name, (half, line)) in enumerate((*village.LANES.items(), *village.PAVED.items())):
            ends, lane = self.BEGIN.get(name, (0., 0.)), name in village.LANES
            for n, *row in caliza.flags(line, half, self.land, self.own('lane', name), k+1, .72 if lane else .95, .40 if lane else .46, ends):
                self.prototype(f'Flat stone {n}', lambda n=n: caliza.flag(n)).append(row)
        self.solid += [ring for ring in village.solids().values()]

    #: How far from both ends of a lane its stones begin.
    BEGIN = {'west lane': (1.4, .2), 'back lane': (.9, .6), 'north lane': (.9, .6), 'church lane': (.3, .5)}

    @staticmethod
    def joined(pieces):
        """Walls that go on where another one ends, as one line."""
        out = []
        for a, b in pieces:
            if out and np.hypot(*(np.array(out[-1][-1])-a)) < .6:
                out[-1].append(b)
            else:
                out.append([a, b])
        return out

    @staticmethod
    def made(make, *words):
        mesh = kit.Mesh()
        make(mesh, *words)
        return mesh

    def kept_part(self, name, row, make):
        """A part that stands once. It is kept beside the scene until the plan of it, the land or
        one of the files that lay stones has changed."""
        if not hasattr(self, 'mark'):
            files = [HERE/f'{q}.py' for q in ('caliza', 'coat', 'adobe', 'cerca', 'plain', 'santa_maria')]+[HERE.parent/'highlands'/f'{q}.py' for q in ('rubblework', 'castle', 'strone')]
            own = Path(__file__).read_text(encoding='utf-8').split('# what is built')[1].split('# what stands and lies there')[0]
            plan = repr(sorted(village.solids().items()))
            self.mark = b''.join(q.read_bytes() for q in files)+own.encode()+plan.encode()
        mark = hashlib.sha256(self.mark+repr((name, row)).encode()).hexdigest()[:16]
        short = name.replace(' | ', '-').replace(' ', '-').lower()
        file = self.folder/'kept'/f'{short}-{mark}.npz'
        if file.exists():
            it = np.load(file)
            self.parts.append((name, (it['v'], it['f'])))
            return
        mesh = caliza.weathered(make(), self.low_ground)
        v, f = mesh.arrays()
        file.parent.mkdir(parents=True, exist_ok=True)
        for old in file.parent.glob(f'{short}-{"?"*16}.npz'):
            old.unlink()
        np.savez(file, v=v, f=f)
        self.parts.append((name, (v, f)))

    def low_ground(self, x, y, step=.5):
        """The height of the ground from a coarse map of it."""
        if not hasattr(self, 'coarse'):
            lo = np.array([-90., -70.])
            n = (np.array([100., 90.])-lo)/step
            gx, gy = np.meshgrid(*(lo[k]+np.arange(int(n[k]))*step for k in (0, 1)), indexing='ij')
            self.coarse = lo, self.land.height(gx, gy)
        lo, z = self.coarse
        return ndimage.map_coordinates(z, [(np.asarray(x, float)-lo[0])/step, (np.asarray(y, float)-lo[1])/step], order=1, mode='nearest')

    def foot(self, a, b):
        t = np.linspace(0., 1., 25)[:, None]
        p = np.asarray(a, float)*(1.-t)+np.asarray(b, float)*t
        return float(self.land.height(p[:, 0], p[:, 1]).min())

    def frame(self, name, seed, h):
        """What the walls and the roof of a house have in common: its corners, the height of its
        ground and of its eave, and how far its ridge hangs through."""
        rng = self.own('house', name)
        ring, ends = village.sides(h.a, h.b, h.deep)
        ground = min(self.foot(p, q) for p, q in zip(ring, ends))
        long = float(np.hypot(*(ring[1]-ring[0])))
        # Nothing here was ever level.
        dip = rng.uniform(.03, .085)
        sag = lambda s: -dip*np.sin(np.pi*np.clip(s/long, 0., 1.))+.018*np.sin(2.3*s+seed)
        return ring, ends, ground, ground+h.eave, long, sag, rng

    def house(self, name, seed, h):
        mesh = kit.Mesh()
        ring, ends, ground, high, long, sag, rng = self.frame(name, seed, h)
        half = .5*h.deep
        # The walls reach up into the brushwood, so that no light is seen over them.
        gable = lambda s: high+np.tan(adobe.PITCH)*(half-abs(s-half))+.020
        front = lambda s: high+sag(s)+.045
        behind = lambda s: high+sag(long-s)+.045
        looks = [self.seen(p, q, h.eave) for p, q in zip(ring, ends)]
        sights = [it[0] for it in looks]
        # A corner has the larger stones.
        for k, p in enumerate(ring):
            sight = min(sights[k], sights[k-1])
            if sight < FAR:
                low = float(self.land.height(*(p-.3*(kit.unit(ring[(k+1) % 4]-p)+kit.unit(ring[k-1]-p)))))-.2
                caliza.corner(mesh, p, ring[(k+1) % 4]-p, ring[k-1]-p, low, high-.03 if h.stone > h.eave else ground+h.stone+rng.uniform(-.05, .16), rng, sight)
        for side, (p, q, top, holes) in enumerate(zip(ring, ends, (front, gable, behind, gable), (h.holes, *h.others))):
            sight = sights[side]
            cut = [(s-.5*w, s+.5*w, ground+max(z0, .04) if z0 else ground-.30, ground+z1) for _, s, w, z0, z1 in holes] if sight <= FAR else []
            line = caliza.wave(seed+.37*side, ground+h.stone, .26)
            whole = h.stone > h.eave
            sort = 'coat' if h.sort == 'lime' and side else h.sort
            wall = adobe.Wall(p, q, ground, top, seed+20*side, sort, min(1., h.worn+.10*(side % 2)), .12, cut, side % 2 == 0, stones=line)
            most = max(high, float(np.max(top(np.linspace(0., wall.long, 9)))))
            wall.roofed = True
            how = dict(tone=adobe.MUD*.92, since=looks[side][1], floor=caliza.run_of(self.land, p, q), holes=caliza.holes_of(cut))
            head = lambda s: top(np.asarray(s, float))-.02
            if sight <= OVER:
                wall.edge = caliza.face(mesh, p, q, ground-.45, most, rng, sight, top=head if whole else top, wall=None if whole else wall, line=None if whole else line, **how)
            else:
                caliza.face(mesh, p, q, ground-.45, most if whole else ground+h.stone+.25, rng, sight, top=head if whole else line, **how)
                if not whole:
                    wall.build(mesh)
            if whole or sight <= OVER:
                for hole in cut:
                    wall.reveal(mesh, hole)
            for (kind, *_), hole in zip(holes, cut):
                if sight <= FAR:
                    self.filled(mesh, wall, kind, hole, ground, rng)
        self.carried(mesh, h, ring, high, sag, long, rng, min(sights) >= FAR)
        return mesh

    def filled(self, mesh, wall, kind, hole, ground, rng):
        """What is in a hole of a wall, and the beam over it."""
        if kind == 'window':
            adobe.bars(mesh, wall, hole, rng)
        else:
            adobe.planks(mesh, wall, (hole[0], hole[1], ground-.05, hole[3]), rng, 2 if kind == 'gate' else 1, gate=kind == 'gate')
            kit.boxes(mesh, wall.at(.5*(hole[0]+hole[1]), ground+.005, -.10), [.5*(hole[1]-hole[0])+.04, .20, .07], kit.paint([.37, .32, .24], rng, 1, .1, .02), rng,
                      kit.heading(wall.d[:2])[None], .035, 'limestone', .92)
        stones = wall.stones is not None and float(np.max(wall.stones(np.array([hole[0], hole[1]])))) > hole[3]-.12
        adobe.lintel(mesh, wall, hole, rng, .20 if kind == 'window' else .28, .09 if kind == 'window' else .15, .050 if stones else .026)

    OVER_EAVE, OVER_GABLE, OVER_GATE = .36, .10, .56

    def eave(self, h, high):
        """How high the lowest tiles lie, how far a slope runs, and how many tiles that is."""
        run = .5*h.deep+self.OVER_EAVE
        return high-self.OVER_EAVE*np.tan(adobe.PITCH)+.115, run, int(np.ceil(run/np.cos(adobe.PITCH)/adobe.STEP))

    def roof(self, name, seed, h):
        """Tiles on both slopes, and the ridge."""
        ring, _, _, high, long, sag, _ = self.frame(name, seed, h)
        rng, side, over = self.own('roof', name), self.OVER_GABLE, self.OVER_EAVE
        low, run, count = self.eave(h, high)
        d = kit.unit(ring[1]-ring[0])
        inward = np.array([-d[1], d[0]])
        n = int(np.ceil((long+2.*side)/adobe.WIDE))
        for face in (0, 1):
            along = d if face == 0 else -d
            start = ring[0]-d*side-inward*over if face == 0 else ring[2]+d*side+inward*over
            yaw = float(np.arctan2(along[1], along[0]))
            last = -1
            for k in range(n):
                s = (k+.5)*adobe.WIDE-side
                at = start+along*(k*adobe.WIDE)
                v = int(rng.integers(6))
                v = (v+1) % 6 if v == last else v
                last = v
                where = s if face == 0 else long-s
                self.tiles(count, v).append([*at, low+float(sag(where))+rng.normal(0., .005), yaw+rng.normal(0., .005), 1., 0., 0.])
        top = low+run*np.tan(adobe.PITCH)
        for k in range(int(long/.36)+1):
            s = -.02+.36*k
            at = ring[0]+d*s+inward*.5*h.deep
            self.crest(int(rng.integers(4))).append([*at, top+float(sag(s))+.028+rng.normal(0., .008), float(np.arctan2(d[1], d[0])), 1., 0., 0.])

    def tiles(self, count, v):
        return self.prototype(f'Tiles {count} {v}', lambda: adobe.strip(self.own('tiles', count, v), count))

    def crest(self, v):
        return self.prototype(f'Ridge {v}', lambda: adobe.ridge(self.own('ridge', v)))

    def carried(self, mesh, h, ring, high, sag, long, rng, far):
        """Under the tiles lies mud on brushwood, and that on round poles."""
        side, over = self.OVER_GABLE, self.OVER_EAVE
        low, run, _ = self.eave(h, high)
        d = kit.unit(ring[1]-ring[0])
        inward = np.array([-d[1], d[0]])
        s = np.linspace(-side, long+side, 13)
        for face in (0, 1):
            t = np.array([0., .5, 1.])
            for lift, tone, kind in ((-.030, adobe.MUD*.7, 'mudcoat'), (-.085, np.array([.115, .088, .060]), 'straw')):
                q = np.empty((len(s), 3, 3))
                base = ring[0] if face == 0 else ring[3]
                into = inward if face == 0 else -inward
                q[..., :2] = base+d*s[:, None, None]+into*(-over+.02+run*t)[None, :, None]
                q[..., 2] = low+lift+run*t*np.tan(adobe.PITCH)+np.array([sag(v) for v in s])[:, None]
                up = 1. if lift > -.05 else -1.
                normal = np.append(-into*np.sin(adobe.PITCH), np.cos(adobe.PITCH))*up
                f = made.grid(len(s), 3)
                p = q.reshape(-1, 3)
                if (np.cross(p[f[0][1]]-p[f[0][0]], p[f[0][2]]-p[f[0][0]])@normal) < 0.:
                    f = np.asarray(f)[:, ::-1]
                mesh.add(q, np.broadcast_to(normal, q.shape), np.stack(np.broadcast_arrays(s[:, None], run*t[None]), -1), np.broadcast_to(tone, q.shape), kind, f, .95)
        for face in (0, 1):
            base, into = (ring[0], inward) if face == 0 else (ring[3], -inward)
            for k in np.arange(.12, long, .54):
                k = k+rng.normal(0., .04)
                z = low-.085-.055+float(sag(k))
                a = np.append(base+d*k-into*(over-.05-rng.uniform(0., .05)), z)
                b = np.append(base+d*k+into*.30, z+(over+.25)*np.tan(adobe.PITCH))
                made.leg(mesh, b, a, .048*rng.uniform(.85, 1.15), kit.paint(adobe.GREY*1.1, rng, 1, .12, .02)[0], rng, swell=.04, tip=.92, around=6 if far else 10)

    def head(self, k, a, b, high, tiled, gate):
        """The head of a wall of a yard: higher over its gate."""
        seed, ground = 60+k, self.foot(a, b)
        line = caliza.wave(seed*.7, ground+high, .05 if tiled else .17, 1.5)
        rise = (lambda s: 0.*np.asarray(s, float)) if not gate else (lambda s: .62*smooth((.5*gate[1]+self.OVER_GATE+.03-abs(np.asarray(s, float)-gate[0]))/.06))
        return seed, ground, lambda s: line(s)+rise(s)

    def yard(self, k, a, b, high, thick, tiled, gate, stones):
        a, b = np.array(a, float), np.array(b, float)
        mesh, rng = kit.Mesh(), self.own('yard', k)
        seed, ground, top = self.head(k, a, b, high, tiled, gate)
        d = kit.unit(b-a)
        inward = np.array([-d[1], d[0]])
        long = float(np.hypot(*(b-a)))
        whole = stones > high
        holes = [(gate[0]-.5*gate[1], gate[0]+.5*gate[1], ground-.30, ground+2.30)] if gate else []
        ends = b+inward*thick, a+inward*thick
        # Both of its ends, whose corners come before all faces.
        for p, q in ((a+inward*thick, a), (b, b+inward*thick)):
            if self.sight(p, q) < FAR:
                n = kit.unit(q-p)
                for c, e in ((p, n), (q, -n)):
                    caliza.corner(mesh, c, e, np.array([-n[1], n[0]]), ground-.2, float(top(0. if p is not b else long))-.04 if whole else ground+stones, rng, self.sight(p, q), thick=(.13, .18), size=(.22, .36))

        def side(p, q, over, under, seed, cut, worn=.5):
            """One of its four faces."""
            sight, since = self.seen(p, q, high)
            s = np.linspace(0., float(np.hypot(*(q-p))), 90)
            most = float(np.max(over(s)))
            wall = adobe.Wall(p, q, ground, over, seed, 'rammed', worn, .12, cut, stones=under)
            how = dict(tone=adobe.MUD*.90, since=since, floor=caliza.run_of(self.land, p, q), holes=caliza.holes_of(cut))
            if sight <= OVER:
                wall.edge = caliza.face(mesh, p, q, ground-.45, most, rng, sight, top=over, wall=None if whole else wall, line=None if whole else under, **how)
            else:
                caliza.face(mesh, p, q, ground-.45, most if whole else ground+stones+.25, rng, sight, top=over if whole else under, **how)
                if not whole:
                    wall.build(mesh)
            if whole or sight <= OVER:
                for hole in cut:
                    wall.reveal(mesh, hole)
            return wall
        line = caliza.wave(seed*.9, ground+stones, .24)
        for k_, (p, q) in enumerate(((a, b), ends)):
            turn = (lambda s: np.asarray(s, float)) if k_ == 0 else (lambda s: long-np.asarray(s, float))
            cut = holes if k_ == 0 else [(long-h[1], long-h[0], h[2], h[3]) for h in holes]
            wall = side(p, q, lambda s, turn=turn: top(turn(s)), lambda s, turn=turn: line(turn(s)), seed+30*k_, cut)
            if k_ == 0:
                if not whole:
                    wall.crown(mesh, np.linspace(0., long, int(long/.022)), thick)
                for hole in holes:
                    adobe.planks(mesh, wall, (hole[0], hole[1], ground-.05, hole[3]), rng, 2, gate=True)
            for hole in cut:
                adobe.lintel(mesh, wall, hole, rng, .34, .17, .050 if whole else .026)
        flat = lambda v: lambda s: np.full(np.shape(s), float(v))
        for p, q, s in ((a+inward*thick, a, 0.), (b, b+inward*thick, long)):
            side(p, q, flat(top(s)), flat(ground+stones), seed+7, [])
        if whole and not tiled:
            sight = min(self.sight(a, b), self.sight(*ends))
            u, v = (gate[0]-.5*gate[1]-self.OVER_GATE, gate[0]+.5*gate[1]+self.OVER_GATE) if gate else (long, long)
            mid = a+inward*.5*thick
            for p, q in ((0., u), (v, long)):
                if q-p > .15:
                    caliza.heads(mesh, mid+d*p, mid+d*q, thick+.03, lambda s, p=p, q=q: float(top(min(max(p+s, p+.02), q-.05)))-.03, rng, sight)
            # Both ends of the higher piece over the gate
            for s, turn in ((u, 1.), (v, -1.)) if gate else ():
                p, q = (a+d*s+inward*thick, a+d*s) if turn > 0. else (a+d*s, a+d*s+inward*thick)
                low, more = float(top(s-turn*.12)), float(top(s+turn*.14))
                caliza.face(mesh, p, q, low-.22, more, rng, sight, (), None, flat(low-.3), adobe.MUD*.90)
        return mesh

    def capped(self, k, a, b, high, thick, tiled, gate, stones):
        """The tiles on the head of a wall."""
        if not tiled and not gate:
            return
        a, b = np.array(a, float), np.array(b, float)
        rng = self.own('cap', k)
        _, _, top = self.head(k, a, b, high, tiled, gate)
        d = kit.unit(b-a)
        inward = np.array([-d[1], d[0]])
        long = float(np.hypot(*(b-a)))
        s0, s1 = (0., long) if not gate or tiled else (gate[0]-.5*gate[1]-self.OVER_GATE, gate[0]+.5*gate[1]+self.OVER_GATE)
        yaw = float(np.arctan2(d[1], d[0]))
        n = int((s1-s0)/adobe.WIDE)
        for face in (0, 1):
            way = yaw if face == 0 else yaw+np.pi
            for j in range(n):
                s = s0+(j if face == 0 else j+1)*adobe.WIDE
                mid = a+d*s+inward*(.5*thick+(-.44 if face == 0 else .44))
                v = int(rng.integers(5))
                self.prototype(f'Cap {v}', lambda v=v: adobe.strip(self.own('cap', v), 1)).append([*mid, float(top(s))-.035+rng.normal(0., .006), way+rng.normal(0., .010), 1., 0., 0.])
        for j in range(int((s1-s0)/.36)+1):
            s = min(s0+.02+.36*j, s1-.30)
            self.crest(int(rng.integers(4))).append([*(a+d*s+inward*.5*thick), float(top(s))+.150+rng.normal(0., .006), yaw, .92, 0., 0.])

    def ruin(self, name, ring, thick, least, most, doors):
        """Walls whose roof and upper half are gone. They stand highest at the corners."""
        mesh, rng, seed = kit.Mesh(), self.own('ruin', name), len(name)*3.1
        ring = np.array(ring, float)
        inner = cerca.offset(ring, -thick, True)
        for i in range(len(ring)):
            a, b, c, e = ring[i], ring[(i+1) % len(ring)], inner[(i+1) % len(ring)], inner[i]
            long = float(np.hypot(*(b-a)))
            s = np.linspace(0., long, int(long/.2)+2)
            ground = np.minimum(self.land.height(*(a+(b-a)*(s/long)[:, None]).T), self.land.height(*(e+(c-e)*(s/long)[:, None]).T))
            p = np.stack([s+17.*seed+40.*i, 0.*s, 0.*s], 1)
            near = np.exp(-(np.minimum(s, long-s)/1.5)**2)
            much = np.clip(.10+.95*(noise(p, 2.6, 701)-.5)+.45*near+.22*(noise(p, .7, 702)-.5)+.30, 0., 1.)
            level = ground+least+(most-least)*much
            top = lambda q, s=s, level=level: np.interp(q, s, level)
            back = float(np.hypot(*(c-e)))
            cut = [(at-.5*wide, at+.5*wide, float(ground.min())-.5, float(ground.min())+9.) for wall, at, wide in doors if wall == i]
            for p_, q_, turn, size in ((a, b, lambda q: np.asarray(q, float), long), (c, e, lambda q, back=back, long=long: long*(1.-np.asarray(q, float)/back), back)):
                holes = [(u, v, z0, z1) for u, v, z0, z1 in cut] if size == long and p_ is a else [((long-v)*back/long, (long-u)*back/long, z0, z1) for u, v, z0, z1 in cut]
                caliza.face(mesh, p_, q_, float(ground.min())-.45, float(level.max())+.02, rng, self.sight(p_, q_), caliza.holes_of(holes), lambda q, turn=turn, top=top: top(turn(q)), caliza.run_of(self.land, p_, q_), adobe.MUD*.86)
            m, n = .5*(a+e), .5*(b+c)
            spans = [0., *(v for u, w, *_ in cut for v in (u, w)), long]
            for u, v in zip(spans[::2], spans[1::2]):
                caliza.heads(mesh, m+(n-m)*u/long, m+(n-m)*v/long, thick-.04, lambda q, u=u, top=top: float(top(u+q))-.06, rng, NEAR, thick=(.05, .17), size=(.16, .40), lap=.0)
            for u, v, *_ in cut:
                for at, back_ in ((u, False), (v, True)):
                    p_, q_ = a+(b-a)*at/long, e+(c-e)*at/long
                    p_, q_ = (q_, p_) if back_ else (p_, q_)
                    caliza.face(mesh, p_, q_, float(ground.min())-.4, float(top(at)), rng, NEAR, (), None, caliza.run_of(self.land, p_, q_), adobe.MUD*.86)
        return mesh

    def church(self):
        c = village.CHURCH
        at, d = np.array(c['at']), np.array(c['along'])
        left = np.array([-d[1], d[0]])
        (long, wide), _ = c['nave'], c['chancel']
        # It stands on its lowest corner, so that no wall hangs in the air.
        s, t = np.meshgrid(np.linspace(0., long+5.6, 9), np.linspace(-.5, .5, 5)*wide)
        z = float(np.median(self.land.height(*(at+d*s.ravel()[:, None]+left*t.ravel()[:, None]).T)))+.02
        strips = santa_maria.build(c, self.own('santa maria'))[1]
        self.kept_part('Church', (c, z), lambda: santa_maria.build(c, self.own('santa maria'))[0].placed((*at, z), d))
        yaw, rng = float(np.arctan2(d[1], d[0])), self.own('tiles of the church')
        last = -1
        for name, count, x, y, high, turn in strips:
            p = [*(at+d*x+left*y), z+high, yaw+turn+rng.normal(0., .004), 1., 0., 0.]
            if name == 'Tiles':
                v = int(rng.integers(6))
                v = (v+1) % 6 if v == last else v
                last = v
                self.tiles(count, v).append(p)
            else:
                self.crest(int(rng.integers(4))).append(p)

    # what stands and lies there

    def settled(self):
        rng = self.own('things')
        put, solid = self.put, self.solid
        # The well where the street is widest, with a trough beside it.
        at = np.array(SPOTS['well'])
        put('Well', lambda: market.well(self.own('well')), at, (.96, .28), tilt=False)
        solid.append([tuple(at+.92*np.array([np.cos(a), np.sin(a)])) for a in np.arange(12)*np.pi/6])
        put('Trough', lambda: street.trough(self.own('trough')), at+[2.3, 1.1], (.25, .97), .9)
        solid.append(city_ground.rectangle(at+[2.3, 1.1], (.25, .97), (.88, .32)))
        # The clerk's cloth before the wall that stands back.
        x, y = SPOTS['clerk']
        put('Shade', lambda: quarters.shade(self.own('shade')), (x, y), (-.02, -1.), tilt=False)
        put('Clerk chest', lambda: made.chest(self.own('clerk chest'), .86, .40, .42), (x+1.35, y+.95), (.1, 1.))
        solid.append(city_ground.rectangle((x+1.35, y+.95), (.1, 1.), (.46, .24)))
        for px in (-1.45, 1.45):
            for py in (-1.65, 1.65):
                solid.append(city_ground.rectangle((x+px, y+py), (1., 0.), (.09, .09)))
        z = float(self.land.height(x-1.40, y-1.62))
        self.hang((x-1.28, y-1.60, z+1.86), (0., 1.))
        # Beds along the walls, their heads all one way or the other.
        dyes = [[.150, .135, .115], [.125, .090, .060], [.235, .200, .150], [.112, .124, .136], [.170, .125, .080], [.190, .175, .150]]
        beds = [(-2.55, -23.65, 1, 'spread'), (-2.45, -21.6, 0, 'slept'), (-2.45, -18.3, 1, 'slept'), (-2.42, -26.0, 0, 'spread'),
                (3.05, -19.9, 0, 'spread'), (2.95, -21.9, 1, 'spread'), (2.75, -23.9, 0, 'bare'), (3.35, -12.8, 1, 'spread'), (3.40, -10.7, 0, 'slept'), (-2.05, -9.0, 1, 'slept'), (-2.0, -6.6, 0, 'bare')]
        for k, (bx, by, turn, state) in enumerate(beds):
            way = np.array([.06*np.sin(k*2.1), 1. if turn else -1.])
            west = bx < 0.
            kind = f'Bed {state} {k % 6}' if state != 'bare' else 'Bed bare'
            dye = dyes[k % len(dyes)]
            # The wall lies to the left of somebody who looks along the bed, or to its right.
            put(kind, lambda dye=dye, state=state, kind=kind: quarters.bed(self.own(kind), dye, state), (bx, by), way if west == bool(turn) else way)
            self.lies(k+1, np.array([bx, by]), way, west)
            put(f'Strewn {k % 3}', lambda k=k: quarters.strewn(self.own('strewn', k % 3)), (bx+(.75 if west else -.75), by), way)
        packs = [(-2.95, -24.8, 0), (-2.98, -22.75, 1), (-2.90, -19.15, 2), (3.45, -20.9, 1), (3.35, -22.9, 0), (3.72, -11.7, 2), (-2.30, -7.8, 0), (-2.35, -10.3, 1), (3.1, -24.9, 2)]
        for k, (px, py, n) in enumerate(packs):
            put(f'Pack {n}', lambda n=n: wares.bundle(self.own('pack', n), ((.44, .28, .20), (.36, .30, .24), (.50, .25, .17))[n], ((.22, .175, .115), (.165, .115, .075), (.27, .225, .155))[n]), (px, py), (np.cos(k), np.sin(k)))
        for k, (px, py) in enumerate(((-2.75, -25.2), (3.3, -19.1), (3.6, -13.9), (-2.2, -5.5))):
            put(f'Blanket roll {k % 2}', lambda k=k: quarters.rolled(self.own('roll', k % 2), dyes[(k*3+1) % 6]), (px, py), (np.cos(2.*k), np.sin(2.*k)))
        self.leaning(rng)
        # A seat of mud and stones is built against the wall beside Adam's bed, and one before the last house.
        for name, a, b, s in (('seat-by-the-bed', *WALLS[0][:2], 7.2), ('seat-by-the-last-house', *HOUSES['last'][:2], 4.75)):
            self.poyo(name, a, b, s)
        # The fire in the middle of it all, and what is cooked there.
        fx, fy = SPOTS['fire']
        put('Hearth', lambda: quarters.hearth(self.own('hearth')), (fx, fy), (1., 0.))
        z = float(self.land.height(fx, fy))
        put('Pot', lambda: quarters.pot(self.own('pot')), (fx+.17, fy+.10), (1., .3), lift=.085)
        self.fires.append([fx-.05, fy-.04, z+.085, .30])
        self.smokes.append([fx, fy, z+.6, .25])
        solid.append([(fx+.55*np.cos(a), fy+.55*np.sin(a)) for a in np.arange(10)*np.pi/5])
        put('Faggot', lambda: quarters.faggot(self.own('faggot')), (fx+1.35, fy+.75), (.8, .6))
        put('Faggot 2', lambda: quarters.faggot(self.own('faggot', 2)), (fx+1.55, fy+.25), (.4, .9))
        # What they sit on, at the fire and round the place where two of them fight for sport.
        bx, by = SPOTS['bout']
        for k, q in enumerate(((fx-.95, fy+.75), (fx+1.05, fy-.85), (bx-2.75, by-2.5), (bx+3.35, by+1.9), (bx+3.10, by+3.2), (bx-2.9, by+3.5))):
            put(f'Block {k % 3}', lambda k=k: tackle.block(self.own('block', k % 3), (.36, .30, .42)[k % 3], (.16, .19, .15)[k % 3]), q, (np.cos(k), np.sin(k)))
            self.small.append([q[0]-.08, q[1]-.08, q[0]+.08, q[1]+.08])
            look = np.array([fx, fy] if k < 2 else [bx, by])-q
            self.sits(f'seat-on-a-block-{k+1}', f'Block {k % 3}', np.array(q)-.02*kit.unit(look), look, (.36, .30, .42)[k % 3], .13)
        put('Bench', lambda: made.form(self.own('bench'), 1.75, .42, .27), (bx-3.82, by-.1), (-.05, 1.))
        self.small.append([bx-3.95, by-1.0, bx-3.80, by+.80])
        for n, along in ((1, -.42), (2, .42)):
            self.sits(f'seat-on-the-bench-{n}', 'Bench', np.array([bx-3.82-.05*along, by-.1+along]), np.array([1., .05]), .42, .10)
        put('Cask', lambda: street.cask(self.own('cask')), (3.45, -8.9), (1., 0.), .86)
        for k, (cx, cy) in enumerate(((3.55, -14.6), (3.3, -17.0), (-2.5, -15.0))):
            put(f'Bags {k % 2}', lambda k=k: wares.bundle(self.own('bags', k % 2), ((.62, .40, .30), (.46, .36, .34))[k % 2], ((.17, .125, .080), (.25, .20, .14))[k % 2]), (cx, cy), (np.cos(2.*k+.6), np.sin(2.*k+.6)))
        solid.append(city_ground.rectangle((3.45, -8.9), (1., 0.), (.30, .30)))
        put('Bowl', lambda: self.dish(), (fx-.62, fy+.42), (1., 0.))
        put('Bowl', lambda: self.dish(), (fx-.20, fy-.80), (0., 1.))
        self.clutter(rng)
        self.lanes_(rng)
        self.floors_(rng)
        self.sherds(rng)

    def clutter(self, rng):
        """What belongs to the houses: water jars, firewood, baskets, a ladder and a broom."""
        for k, (x, y, size) in enumerate(((5.75, 15.7, .150), (6.05, 15.25, .128), (5.45, 15.35, .112), (8.3, 17.9, .140), (-2.62, -12.0, .135), (-2.60, -11.55, .110), (-3.35, -2.55, .140), (4.2, 5.7, .150), (4.2, 5.2, .118),
                                                  (-2.95, 16.9, .130), (.2, 29.9, .145), (.42, 30.3, .115), (11.1, 14.8, .150), (-6.6, -39.6, .14), (2.2, -30.6, .13))):
            self.put(f'Jar {k % 4}', lambda k=k: quarters.jar(self.own('jar', k % 4), .13), (x, y), (np.cos(1.7*k), np.sin(1.7*k)), size/.13)
        for k, (x, y, way) in enumerate(((-3.45, 11.6, (0., 1.)), (6.15, .5, (0., 1.)), (11.1, 18.95, (.03, 1.)), (3.0, -28.5, (-.05, 1.)))):
            self.put(f'Billets {k % 2}', lambda k=k: made.billets(self.own('billets', k % 2)), (x, y), way)
            self.solid.append(city_ground.rectangle((x, y), way, (.52, .30)))
        for k, (x, y) in enumerate(((-2.95, 18.3), (4.1, 9.5), (11.0, 17.3), (3.55, -15.0))):
            self.put(f'Basket {k % 2}', lambda k=k: street.basket(self.own('basket', k % 2)), (x, y), (np.cos(k), np.sin(k)))
        for k, (x, y, side) in enumerate(((-3.86, 7.9, 1.), (4.38, 8.7, -1.))):
            z = float(self.land.height(x+side*.6, y))
            self.prototype('Ladder', lambda: made.ladder(self.own('ladder'), (0., -.62, 0.), (0., -.06, 2.75)))
            self.patches['Ladder'].append([x, y, z, float(np.arctan2(0., -side)+.5*np.pi)*1., 1., 0., 0.])
        # What they have washed hangs between two poles near the well, and cloaks hang on pegs in the wall.
        self.put('Washing', lambda: quarters.washing(self.own('washing')), (8.7, 13.9), (.20, .98), tilt=False)
        for k, (x, y, along) in enumerate(((-3.27, -22.9, 1.), (-3.05, -15.0, 1.), (4.08, -12.2, -1.), (3.70, -19.0, -1.))):
            z = float(self.land.height(x, y))+1.62
            self.prototype(f'Cloak {k % 3}', lambda k=k: self.cloak(k % 3))
            self.patches[f'Cloak {k % 3}'].append([x, y, z, along*.5*np.pi, 1., 0., 0.])
        for x, y, side in ((-3.18, -20.95, 1.), (-3.16, -20.80, 1.), (3.80, -21.2, -1.)):
            z = float(self.land.height(x+side*.3, y))
            self.prototype('Crutch', lambda: quarters.leant(quarters.crutch(self.own('crutch')), (0., 0., 0.), (0., -.26, 1.2)))
            self.patches['Crutch'].append([x+side*.30, y, z, float(np.arctan2(0., -side)+.5*np.pi), 1., 0., 0.])
        fx, fy = SPOTS['fire']
        for x, y, a in ((fx-.48, fy+.40, .4), (fx-.08, fy-.88, 2.1)):
            self.put('Spoon', lambda: wares.spoon(self.own('spoon')), (x, y), (np.cos(a), np.sin(a)), lift=.012)
        # Horses stood here yesterday, and nobody has swept.
        for k, (x, y) in enumerate(((1.7, -5.8), (-.6, 8.9), (2.1, 9.8), (.8, 21.2), (3.4, 26.3), (8.8, 35.4), (14.2, 38.6), (.2, -26.4), (-3.4, -33.4), (-7.6, 5.4), (4.7, 21.9), (6.0, 31.7))):
            self.put(f'Dung {k % 3}', lambda k=k: street.dung(self.own('dung', k % 3), False), (x, y), (np.cos(3.*k), np.sin(3.*k)), .72+.05*(k % 5))
        for x, y in ((-1.2, 25.9), (4.15, 11.2)):
            self.put('Straw heap', lambda: quarters.strewn(self.own('straw heap'), 1.1, .9), (x, y), (1., .3))

    def cloak(self, n):
        """One on its peg. The wall is behind it at positive y."""
        rng = self.own('cloak', n)
        mesh = quarters.cloak(rng, ([.120, .105, .088], [.155, .098, .058], [.104, .110, .114])[n], (1.06, 1.14, .98)[n], (3.4, 4.2, 3.8)[n])
        made.leg(mesh, [0., .07, -.01], [0., -.075, .018], .011, adobe.GREY, rng, around=8)
        return mesh

    def lies(self, n, middle, way, west, long=1.86):
        """Somebody can lie on this straw: his head is where the bundle is."""
        way = kit.unit(way)
        front = np.array([-way[1], way[0]])
        front = front if (front[0] > 0.) == west else -front
        z = float(self.land.height(*middle))+.155
        hips, at = middle+way*.05, middle+way*.05+front*.30
        flat = lambda q: [round(float(v), 4) for v in q]
        self.seats.append(dict(id=f'camp-bed-{n}', house='camp', part=f'Straw {n}', sort='bed', at=[*flat(at), round(z, 4)], front=flat(front), edge=.12, feet=flat(at+front*.36),
                               sword=[flat(at+front*.50+way*.40), flat(at+front*.95+way*.90)], bed=dict(hips=[*flat(hips), round(z+.012, 4)], head=flat(-way), pillow=round(z+.085, 4), heels=[round(z-.045, 4), round(z-.050, 4)])))

    def poyo(self, name, a, b, s, long=1.30, deep=.44, high=.43, places=1):
        """A low bench before a wall, and where one or two sit on it."""
        a, b = np.array(a, float), np.array(b, float)
        d = kit.unit(b-a)
        out = np.array([d[1], -d[0]])
        at = a+d*s+out*(.5*deep-.07)
        hips = at+out*(.5*deep-.15)
        # So high above the ground where his feet stand, and not above what lies along the wall.
        z = float(self.land.height(*(hips+out*.37)))
        self.part(f'Bench | {name}', caliza.weathered(adobe.bench(self.own(name), long, deep, high).placed((*at, z), d), self.low_ground, .6))
        # He has to come close enough to sit down, so only the half at the wall is solid.
        for t in np.linspace(-.5*long+.08, .5*long-.08, 8):
            q = at+d*t-out*.12
            self.small.append([*(q-.08), *(q+.08)])
        if places == 1:
            self.sits(name, f'Bench | {name}', hips, out, high-.012, .15)
        for k in range(places if places > 1 else 0):
            self.sits(f'seat-{name}-{k+1}', f'Bench | {name}', hips+d*(.92*(k-.5*(places-1))), out, high-.012, .15)

    def sits(self, name, part, hips, out, high, edge):
        """One place for one person: high is measured from where his feet stand."""
        out = kit.unit(np.asarray(out, float))
        side, feet = np.array([-out[1], out[0]]), hips+out*.37
        z = float(self.land.height(*feet))
        flat = lambda q: [round(float(v), 4) for v in q]
        self.seats.append(dict(id=f'camp-{name}', house='camp', part=part, sort='stool', at=[*flat(hips), round(z+high, 4)], front=flat(out), edge=edge,
                               feet=flat(feet), sword=[flat(hips+out*.46+side*.42), flat(hips+out*1.05+side*.92)]))

    @staticmethod
    def dish():
        mesh = kit.Mesh()
        kit.turned(mesh, (0., 0., 0.), [(0., 0.), (.045, 0.), (.050, .008), (.078, .030), (.084, .050), (.081, .052), (.074, .034), (.04, .014), (0., .012)], [.24, .165, .095], 'timber', 28, .6, soft=True)
        return mesh

    def leaning(self, rng):
        """Bows in their bags and arrows in theirs, leant against the walls."""
        stacks = [(-3.41, -25.15, 1.), (3.97, -17.55, -1.)]
        for k in range(11):
            x, y, out = stacks[0 if k < 7 else 1]
            y += .115*(k if k < 7 else k-7)
            z = float(self.land.height(x+out*.42, y))
            foot = np.array([x+out*rng.uniform(.34, .56), y+rng.normal(0., .06), z])
            head = np.array([x+out*.055, y+rng.normal(0., .10), z+1.86])
            n = k % 4
            name = f'Bow bag {n}'
            # All of them lean by the same angle, and the turn makes the rest.
            self.prototype(name, lambda n=n: quarters.leant(quarters.bow_bag(self.own('bow', n), 2 if n == 3 else 1), (0., 0., 0.), (0., -.40, 1.86)))
            way = head[:2]-foot[:2]
            self.patches[name].append([*foot, float(np.arctan2(way[1], way[0])+.5*np.pi), 1., 0., 0.])
        for k, (x, y, out) in enumerate(((-3.39, -24.20, 1.), (-3.39, -23.95, 1.), (3.99, -16.95, -1.), (3.99, -16.7, -1.))):
            z = float(self.land.height(x+out*.2, y))
            name = f'Arrow bag {k % 2}'
            self.prototype(name, lambda k=k: quarters.leant(tackle.arrows(self.own('arrows', k % 2)), (0., 0., 0.), (0., -.20, .74)))
            self.patches[name].append([x+out*.24, y, z, float(np.arctan2(0., -out)+.5*np.pi), 1., 0., 0.])

    def lanes_(self, rng):
        """What stands in the lanes, in the houses without a roof and beside the church."""
        for k, (x, y, way) in enumerate(((-17.55, -33.9, (.85, .52)), (-3.2, 40.7, (.72, .69)), (29.3, 43.9, (.97, .25)), (-14.55, 24.6, (.66, .75)), (15.0, 24.9, (-.58, -.81)))):
            self.put(f'Billets {k % 2}', lambda k=k: made.billets(self.own('billets', k % 2)), (x, y), way)
            self.solid.append(city_ground.rectangle((x, y), way, (.52, .30)))
        for k, (x, y, way) in enumerate(((-16.35, -34.9, (.3, .95)), (-16.0, -35.5, (.5, .86)), (-11.9, -23.2, (.9, .4)), (-5.3, 40.1, (.6, .8)), (22.4, 27.7, (.98, .2)))):
            self.put(f'Faggot {2+k % 3}', lambda k=k: quarters.faggot(self.own('faggot', 2+k % 3)), (x, y), way)
        for k, (x, y, size) in enumerate(((-16.05, -9.2, .145), (-17.35, 1.2, .135), (-16.0, -20.6, .15), (-16.3, -20.2, .11), (-13.3, -33.2, .14), (-18.2, 17.0, .145), (-18.4, 16.6, .118), (-12.9, 32.0, .14),
                                                  (12.0, 22.0, .13), (23.6, 44.6, .15), (24.0, 44.5, .118), (26.6, 44.9, .125), (13.9, 41.7, .14), (-11.0, -43.4, .135))):
            self.put(f'Jar {k % 4}', lambda k=k: quarters.jar(self.own('jar', k % 4), .13), (x, y), (np.cos(1.7*k), np.sin(1.7*k)), size/.13)
        for k, (x, y) in enumerate(((-16.95, -1.4), (-14.6, -32.2), (-17.0, 20.3), (21.9, 44.2), (16.6, 27.6))):
            self.put(f'Basket {k % 2}', lambda k=k: street.basket(self.own('basket', k % 2)), (x, y), (np.cos(k), np.sin(k)))
        for x, y, side in ((-14.55, -18.5, -1.), (-19.02, 4.5, 1.)):
            z = float(self.land.height(x+side*.6, y))
            self.prototype('Ladder', lambda: made.ladder(self.own('ladder'), (0., -.62, 0.), (0., -.06, 2.75)))
            self.patches['Ladder'].append([x, y, z, float(np.arctan2(0., -side)+.5*np.pi), 1., 0., 0.])
        for k, (x, y) in enumerate(((-16.9, -12.6), (-15.3, -27.3), (-13.4, 30.5), (-18.0, 11.2), (-12.6, -37.3), (15.1, 34.6), (26.0, 41.2), (33.2, 42.9), (-10.1, 6.6), (43.6, 46.0), (47.1, 46.0))):
            self.put(f'Dung {k % 3}', lambda k=k: street.dung(self.own('dung', k % 3), False), (x, y), (np.cos(3.*k), np.sin(3.*k)), .72+.05*(k % 5))
        for k, (x, y) in enumerate(((-16.4, -24.4), (-14.9, -7.6), (-17.9, 21.6), (20.5, 43.4), (33.6, 45.6))):
            self.put(f'Strewn {k % 3}', lambda k=k: quarters.strewn(self.own('strewn', k % 3)), (x, y), (np.cos(k), np.sin(k)))
        # Corn was kept in pits under the earth. Their mouths are shut with slabs.
        for k, (x, y, size) in enumerate(((-13.45, -22.9, 1.), (-18.6, -28.4, 1.08), (17.3, 30.9, .96))):
            self.put(f'Pit {k}', lambda k=k: self.pit(k), (x, y), (np.cos(2.3*k), np.sin(2.3*k)), size)
        # Benches of stones and mud, where people sit in the evening.
        nave, _, _ = village.church()
        for name, a, b, s in (('by-the-church', nave[2], nave[3], 8.0), ('in-the-back-lane', *HOUSES['at the cross'][:2], 5.1), ('by-the-upper-gate', *HOUSES['upper gate'][:2], 3.3)):
            self.poyo(name, a, b, s, long=1.9, places=2)
        self.graves()
        self.fallen(rng)
        self.oven()
        self.behind()

    def behind(self):
        """What lies in the yards where nobody can go. One looks over their walls."""
        x, y, i, j = spots(2.7, (-44., 40., -56., 56.), 3501)
        look = self.land.form(x, y)
        on = ~self.built(x, y) & (self.land.inside(x, y) > 2.6) & (look['foot'] > 1.05) & (self.reach(x, y) > 1.3) & (dice(i, j, 3503) < .62)
        # Most of it lies near a wall.
        on &= dice(i, j, 3504) < .25+.85*np.exp(-(look['foot']-1.)/1.6)
        for a, b, k, m in zip(x[on], y[on], i[on], j[on]):
            q, n, turn = float(dice(k, m, 3505)), int(dice(k, m, 3506)*60), 6.28*float(dice(k, m, 3507))
            way = np.cos(turn), np.sin(turn)
            if q < .26:
                self.put(f'Strewn {n % 3}', lambda: quarters.strewn(self.own('strewn', n % 3)), (a, b), way)
            elif q < .42:
                self.put(f'Faggot {2+n % 3}', lambda: quarters.faggot(self.own('faggot', 2+n % 3)), (a, b), way)
            elif q < .55:
                self.put(f'Billets {n % 2}', lambda: made.billets(self.own('billets', n % 2)), (a, b), way)
            elif q < .68:
                self.put(f'Jar {n % 4}', lambda: quarters.jar(self.own('jar', n % 4), .13), (a, b), way, .9+.25*(n % 3)/2.)
            elif q < .76:
                self.put(f'Basket {n % 2}', lambda: street.basket(self.own('basket', n % 2)), (a, b), way)
            elif q < .88:
                self.put(f'Dung {n % 3}', lambda: street.dung(self.own('dung', n % 3), False), (a, b), way, .9)
            elif q < .95:
                self.put('Straw 1', lambda: eras.straw(self.own('straw', 1), 2.3, 1.6, 1.7), (a, b), way, .34+.20*float(dice(k, m, 3508)), lift=-.02, tilt=False)
            else:
                self.put(f'Pit {n % 3}', lambda: self.pit(n % 3), (a, b), way)

    def pit(self, k):
        """Two or three broad slabs over the mouth of a pit, and the earth that was trodden against them."""
        rng, mesh = self.own('pit', k), kit.Mesh()
        mid = [[-.27, .03, .012], [.33, -.02, .018], [.02, .40, .055]][:3-k % 2]
        half = np.array([[.36, .47, .045], [.31, .44, .05], [.34, .20, .045]])[:len(mid)]
        axes = np.array([kit.heading((np.cos(a), np.sin(a)))@adobe.turned(rng, .03) for a in rng.normal(0., .12, len(mid))])
        rubble.rough_slabs(mesh, np.array(mid), half, axes, caliza.TONES[[0, 2, 4]][:len(mid)]*.9, rng, 'crag')
        for a in np.linspace(0., 2.*np.pi, 15)[:-1]:
            r = rng.uniform(.62, .74)
            kit.boxes(mesh, [[r*np.cos(a), r*np.sin(a), .0]], [rng.uniform(.06, .13), rng.uniform(.05, .09), rng.uniform(.03, .06)], caliza.TONES[int(rng.integers(6))]*.86, rng, kit.heading((-np.sin(a), np.cos(a)))[None], .026, 'crag', .92, small=True)
        return mesh

    def graves(self):
        """Long stones on the earth beside the church, which look to the east as it does."""
        c = village.CHURCH
        at, d = np.array(c['at']), np.array(c['along'])
        left = np.array([-d[1], d[0]])
        for k, (s, t) in enumerate(((9.2, 5.1), (11.4, 4.9), (11.9, 6.3), (14.3, 5.0), (2.6, 5.2), (16.4, 3.6), (17.2, -1.2), (14.9, 6.6))):
            def slab(k=k):
                rng, mesh = self.own('grave', k), kit.Mesh()
                axes = (np.eye(3)@adobe.turned(rng, .035))[None]
                rubble.rough_slabs(mesh, np.array([[0., 0., .030]]), np.array([[rng.uniform(.72, .92), rng.uniform(.25, .33), .075]]), axes, caliza.TONES[[k % 6]]*.92, rng, 'crag')
                if k % 2:
                    rubble.rough_slabs(mesh, np.array([[-1.02, 0., .16]]), np.array([[.24, .19, .055]]), np.stack([kit.UP, [0., 1., 0.], [-1., 0., 0.]], 1)[None]@adobe.turned(rng, .07), caliza.TONES[[(k+2) % 6]]*.94, rng, 'crag')
                return mesh
            self.put(f'Grave {k}', slab, at+d*s+left*t, d+left*(.05*np.sin(3.*k)))

    def fallen(self, rng):
        """What came down from walls without a roof: stones, broken tiles, and the poles that carried them."""
        for name, (ring, thick, _, _, doors) in village.RUINS.items():
            inner = cerca.offset(np.array(ring, float), -thick, True)
            lo, hi = np.min(ring, 0)-.9, np.max(ring, 0)+.9
            count = int(2.1*np.prod(hi-lo))
            p = rng.uniform(lo, hi, (count, 2))
            into, out = strone.signed(inner, *p.T), -strone.signed(np.array(ring), *p.T)
            doorway = np.min([np.hypot(*(p-(np.array(ring[i])+kit.unit(np.array(ring[(i+1) % 4])-ring[i])*at)).T) for i, at, _ in doors], 0)
            much = np.where(into > 0., .16+.95*np.exp(-into/.55), np.where(out > 0., .45*np.exp(-out/.35), 0.))*(doorway > .95)*(self.reach(*p.T)+into < 9.)
            for (x, y), q in zip(p, rng.random(count) < much):
                if q:
                    n = int(rng.integers(12))
                    self.put(f'Fallen stone {n}', lambda n=n: self.stone(n), (x, y), (np.cos(x*7.), np.sin(x*7.)), rng.uniform(.6, 1.35), lift=-.012)
            mid = inner.mean(0)
            for k in range(3):
                x, y = mid+(inner[k]-mid)*rng.uniform(.35, .62)
                self.put(f'Broken tiles {k}', lambda k=k: self.broken(k), (x, y), (np.cos(2.*k), np.sin(2.*k)))
            long = [(.66, .2), (.52, 1.0), (.70, -.35)]
            for k, (share, turn) in enumerate(long):
                at = mid+(inner[(k+1) % 4]-mid)*.30
                a = np.arctan2(*(inner[1]-inner[0])[::-1])+turn
                self.put(f'Fallen pole {k}', lambda k=k, share=share: self.pole(k, 4.2*share), at, (np.cos(a), np.sin(a)))

    def stone(self, n):
        rng, mesh = self.own('fallen', n), kit.Mesh()
        half = np.array([rng.uniform(.07, .19), rng.uniform(.06, .13), rng.uniform(.045, .085)])
        axes = (np.eye(3)@adobe.turned(rng, .22))[None]
        rubble.rough_slabs(mesh, np.array([[0., 0., .55*half[2]]]), half[None], axes, caliza.TONES[[n % len(caliza.TONES)]]*rng.uniform(.85, 1.), rng, 'crag')
        return mesh

    def broken(self, k):
        """Tiles of a roof that came down, whole ones and halves."""
        rng, mesh = self.own('broken', k), kit.Mesh()
        for i in range(17):
            r, a, turn = .62*np.sqrt(rng.random()), rng.uniform(0., 6.28), rng.uniform(0., 6.28)
            way = kit.unit(np.array([np.cos(turn), np.sin(turn), rng.normal(0., .16)]))
            up = kit.unit(np.cross(way, np.cross(kit.UP, way))+rng.normal(0., .16, 3))
            up = kit.unit(up-way*(up@way))
            adobe.shell(mesh, np.array([r*np.cos(a), r*np.sin(a), .030+.085*(1.-r/.62)*rng.random()]), .085, .080, rng.uniform(.10, .30) if i % 3 else .44, .013, way, adobe.burnt(rng)*.94, rng, up, 1. if rng.random() < .6 else -1.)
        for _ in range(26):
            r, a = .85*np.sqrt(rng.random()), rng.uniform(0., 6.28)
            kit.boxes(mesh, [[r*np.cos(a), r*np.sin(a), .006]], [rng.uniform(.015, .05), rng.uniform(.012, .035), .0065], adobe.burnt(rng), rng, (kit.heading((np.cos(3.*a), np.sin(3.*a)))@adobe.turned(rng, .2))[None], .003, 'clay', .92, small=True)
        return mesh

    def pole(self, k, long):
        """A round pole of a roof, grey and split, which lies with one end on the stones."""
        rng, mesh = self.own('fallen pole', k), kit.Mesh()
        made.leg(mesh, [-.5*long, 0., .05], [.5*long, rng.normal(0., .05), .10+.16*(k % 2)], .050, adobe.GREY*1.05, rng, swell=.05, tip=.82, around=14)
        return mesh

    def oven(self):
        """The oven of a house, as such ones are dug up: flat stones set upright and lined with
        clay that fire has turned red, closed towards the wall and open before it."""
        ring, thick, *_ = village.RUINS['oven']
        inner = cerca.offset(np.array(ring, float), -thick, True)
        corner = inner[3]
        u, w = kit.unit(inner[0]-corner), kit.unit(inner[2]-corner)

        def make():
            rng, mesh = self.own('oven'), kit.Mesh()
            # x goes from the closed end to the mouth
            t = np.linspace(-2.25, 2.25, 11)
            at = np.stack([.62-.60*np.cos(t)*np.where(abs(t) < 1.57, 1., 1.35), .46*np.sin(np.clip(t, -1.57, 1.57))*(1.-.10*np.maximum(abs(t)-1.57, 0.))], 1)
            way = kit.unit(np.gradient(at, axis=0))
            for p, d in zip(at, way):
                high, wide = rng.uniform(.19, .27), .5*np.hypot(*(at[1]-at[0]))*rng.uniform(.98, 1.16)
                x, out = np.append(d, 0.), np.array([d[1], -d[0], 0.])
                axes = np.stack([x, kit.unit(kit.UP+out*rng.normal(.06, .04)), np.zeros(3)], 1)
                axes[:, 2] = np.cross(axes[:, 0], axes[:, 1])
                rubble.rough_slabs(mesh, np.array([[*p, high-.05]]), np.array([[wide, high, rng.uniform(.045, .065)]]), axes[None], caliza.TONES[[int(rng.integers(6))]]*.95, rng, 'crag')
            # the clay within, red below and black where the fire was
            n = 40
            a = np.linspace(0., 2.*np.pi, n+1)[:-1]
            r = np.array([0., .35, .7, .93, 1.])
            z = np.array([.035, .037, .05, .13, .33])
            q = np.stack([.66+.60*r[:, None]*np.cos(a), .40*r[:, None]*np.sin(a), z[:, None]+.02*(noise(np.stack([np.tile(np.cos(a), 5), np.tile(np.sin(a), 5), np.repeat(r, n)], 1)*.7, .2, 9).reshape(5, n)-.5)], -1)
            q[-1, :, 2] -= .24*np.clip(np.cos(a)-.55, 0., 1.)/.45
            normal = kit.unit(np.stack([-r[:, None]*np.cos(a), -r[:, None]*np.sin(a), 1.25-1.1*r[:, None]+0.*a], -1))
            tone = np.array([.050, .042, .037])+(np.array([.330, .150, .080])-np.array([.050, .042, .037]))*np.clip((r[:, None, None]-.45)/.5, 0., 1.)*np.ones((1, n, 1))
            i, j = (v.ravel() for v in np.meshgrid(np.arange(4), np.arange(n), indexing='ij'))
            o, e = i*n+j, i*n+(j+1) % n
            mesh.add(q, normal, q[..., :2], tone, 'mudcoat', np.concatenate([np.stack([o, e+n, e], 1), np.stack([o, o+n, e+n], 1)]), .96)
            from wares import righted
            return righted(mesh)
        at = corner+u*.10+w*.62
        self.put('Oven', make, at, u, tilt=False)
        mid = at+u*.62
        self.solid.append(city_ground.rectangle(mid, u, (.66, .50)))

    def floors_(self, rng):
        """The corn, the straw and the tools on the threshing floors."""
        for k, (name, ((x, y), wide, state)) in enumerate(village.FLOORS.items()):
            z = float(self.land.height(x, y))
            near = float(self.reach(x, y)) < 1.
            turn = .9*k+.3
            if state == 'spread':
                self.put(f'Corn {k % 2}', lambda k=k: eras.spread(self.own('corn', k % 2)), (x, y), (np.cos(turn), np.sin(turn)), tilt=False)
                heaps = [(1.36, 1.05, 0), (1.42, 1.62, 1)]
            else:
                heaps = [(.50, .55, 1), (.62, -.20, 0), (1.34, 2.4, 0)]
                self.put('Grain', lambda: eras.grain(self.own('grain')), (x-.36*wide, y-.10*wide), (1., 0.), tilt=False)
                self.solid.append([(x-.36*wide+.75*np.cos(a), y-.10*wide+.75*np.sin(a)) for a in np.arange(10)*np.pi/5])
            # The wind blows from the west, and the straw flies to the other side.
            for far, a, n in heaps:
                at = np.array([x+far*wide*np.cos(a)*(.62 if state == 'heaped' else .92), y+far*wide*np.sin(a)*(.62 if state == 'heaped' else .92)])
                size = (1., .84)[n] if far < 1.3 else 1.12
                way = np.array([-np.sin(a), np.cos(a)])
                self.put(f'Straw {n}', lambda n=n: eras.straw(self.own('straw', n), (2.7, 2.3)[n], (1.7, 1.6)[n], (2.05, 1.7)[n]), at, way, size, tilt=False, lift=-.02)
                self.solid.append([tuple(at+way*(.80*(2.7, 2.3)[n]*size*np.cos(b))+np.array([-way[1], way[0]])*(.80*(1.7, 1.6)[n]*size*np.sin(b))) for b in np.arange(14)*np.pi/7])
                if near and far < 1.3:
                    side = np.array([-way[1], way[0]])*(1. if n else -1.)
                    self.put(f'Fork in the straw {n}', lambda n=n: eras.stuck(eras.fork(self.own('stuck', n)), (.24, -.2)[n], .30), at+side*.45+way*.3, way, 1., (1.55, 1.28)[n]*size-.05, False)
            # Sheaves that wait, in a stack of their own.
            a = 2.55+.4*k if state == 'spread' else 3.9
            at = np.array([x+(wide+2.2)*np.cos(a), y+(wide+2.2)*np.sin(a)])
            z = float(self.land.height(*at))
            own = self.own('rick', k)
            for which, u, v, w, t, size in harvest.rick(own):
                name_ = f'Sheaf that lies {which}'
                self.prototype(name_, lambda which=which: harvest.lain(which)).append([at[0]+u, at[1]+v, z+w-.10, t, size, 0., 0.])
            self.prototype('Filling', lambda: harvest.pile('Filling')).append([*at, z-.10, turn, 1., 0., 0.])
            self.solid.append([tuple(at+1.75*np.array([np.cos(b), np.sin(b)])) for b in np.arange(14)*np.pi/7])
        self.work()

    def work(self):
        """What those who thresh left where they stopped."""
        (x, y), wide, _ = village.FLOORS['north']
        for k, (u, v, a) in enumerate(((-4.9, -2.9, .5), (-4.6, -3.3, .9), (3.2, -5.6, 2.2), (.9, 4.6, 4.0))):
            self.put(f'Fork {k % 3}', lambda k=k: eras.fork(self.own('fork', k % 3)), (x+u, y+v), (np.cos(a), np.sin(a)), lift=.012 if np.hypot(u, v) > 5.9 else .17, tilt=False)
        # The board is stood against the stack, with its stones to the evening sun.
        a = 2.55
        at = np.array([x+(wide+2.2)*np.cos(a), y+(wide+2.2)*np.sin(a)])
        side = kit.unit(np.array([.25, -1.]))

        def leant():
            mesh = eras.board(self.own('board'))
            v, _ = mesh.arrays()
            v = v.copy()
            c, s = np.cos(.20), np.sin(.20)
            for q in (1, 4):
                y_, z_ = v[:, q].copy(), v[:, q+1].copy()
                v[:, q], v[:, q+1] = c*y_+s*z_, c*z_-s*y_
            mesh.parts[0] = v.astype('f4')
            return mesh
        # Its stones look away from the stack.
        foot = at+side*2.30
        self.put('Threshing board', leant, foot, (-side[1], side[0]), lift=.01, tilt=False)
        self.solid.append(city_ground.rectangle(foot-side*.15, (-side[1], side[0]), (.52, .20)))
        (x, y), wide, _ = village.FLOORS['south']
        self.put('Shovel', lambda: eras.shovel(self.own('shovel')), (x-.36*wide+.5, y-.10*wide-1.5), (.35, .94), lift=.004, tilt=False)
        self.put('Fork 1', lambda: eras.fork(self.own('fork', 1)), (x-2.0, y+3.6), (.9, .42), lift=.010, tilt=False)
        for k, (u, v) in enumerate(((-4.1, -2.9), (-4.6, -2.5), (-4.75, -3.15))):
            def full(k=k):
                mesh = kit.Mesh()
                street.sack(mesh, (0., 0., 0.), self.own('sack', k), (.33, .31, .35)[k])
                return mesh
            self.put(f'Sack {k}', full, (x+u, y+v), (np.cos(2.*k), np.sin(2.*k)), tilt=False)
            self.solid.append(city_ground.rectangle((x+u, y+v), (1., 0.), (.16, .16)))
        self.put('Fork 2', lambda: eras.fork(self.own('fork', 2)), (x-3.4, y+1.4), (-.3, .95), lift=.010, tilt=False)
        self.put('Jar 1', lambda: quarters.jar(self.own('jar', 1), .13), (x-5.0, y-1.9), (1., 0.), 1.1)
        # Two blocks to sit on at its rim.
        for k, q in enumerate(((x-1.8, y+7.0), (x-.6, y+7.15))):
            n = k % 2
            self.put(f'Block {n}', lambda n=n: tackle.block(self.own('block', n), (.36, .30, .42)[n], (.16, .19, .15)[n]), q, (np.cos(k), np.sin(k)))
            self.small.append([q[0]-.08, q[1]-.08, q[0]+.08, q[1]+.08])
            look = kit.unit(np.array([-.25, -.97]))
            self.sits(f'seat-at-the-floor-{k+1}', f'Block {n}', np.array(q)-.02*look, look, (.36, .30)[n], .13)
        # Two hurdles shut the road, so that nothing comes in among the corn by night.
        (x, y), way, half = village.BAR
        d = kit.unit(np.array(way, float))
        for s in (-1.9, 0., 1.9):
            self.hurdle(np.array([x, y])+d*s, d)

    def sherds(self, rng):
        """Bits of tile and stone at the foot of the walls, and pebbles in the dust."""
        x, y, i, j = spots(.75, (*(float(q[0]) for q in ROOM), *(float(q[1]) for q in ROOM)), 3301)
        look = self.land.form(x, y)
        foot = look['foot']
        on = (foot > .06) & (dice(i, j, 3303) < .10+.52*np.exp(-foot/.55)) & (self.land.inside(x, y) > -2.) & (self.reach(x, y) < 1.)
        for a, b, c, k, m in zip(x[on], y[on], look['z'][on], i[on], j[on]):
            n = int(dice(k, m, 3304)*9)
            size = .5+1.3*float(dice(k, m, 3305))**2
            self.prototype(f'Sherd {n}', lambda n=n: self.sherd(n)).append([a, b, c-.004, 6.28*float(dice(k, m, 3306)), size, 0., 0.])

    def sherd(self, n):
        rng, mesh = self.own('sherd', n), kit.Mesh()
        for _ in range(int(rng.integers(2, 5))):
            at = rng.normal(0., .09, 2)
            if n % 3 == 0:
                size, tone, kind = np.array([rng.uniform(.018, .045), rng.uniform(.014, .03), .0062]), adobe.burnt(rng), 'clay'
            else:
                size, tone, kind = np.array([rng.uniform(.010, .032), rng.uniform(.009, .024), rng.uniform(.006, .015)]), kit.paint([.42, .36, .27], rng, 1, .2, .05)[0], 'limestone'
            a = rng.uniform(0., 6.28)
            axes = kit.heading((np.cos(a), np.sin(a)))@adobe.turned(rng, .22)
            kit.boxes(mesh, [[*at, .35*size[2]]], size, tone, rng, axes[None], float(size.min()*.45), kind, .95, small=True)
        return mesh

    # what grows

    def growth(self):
        land = self.land
        box = (-34., 66., -54., 72.)
        rows = []

        def add(kinds, x, y, size, turn, sink=.02):
            rows.append((np.asarray(kinds, object), np.asarray(x, float), np.asarray(y, float), np.asarray(size, float), np.asarray(turn, float), np.full(len(x), -sink)))
        kinds, x, y, size, turn = zip(*TREES)
        add(kinds, x, y, size, turn, .08)
        # Weeds where nobody treads: at the foot of the walls and in the corners.
        x, y, i, j = spots(.62, box, 3401)
        look = land.form(x, y)
        foot, deep = look['foot'], land.inside(x, y)
        patch = smooth((.6*blots(plain.flat(x, y), 4.6, 3402)+.4*blots(plain.flat(x, y), 1.4, 3403)-.52)/.06)
        beds = np.min([np.hypot(x-q[0], (y-q[1])*.8) for q in ((-2.5, -23.), (-2.5, -20.5), (3., -21.5), (3.4, -11.8), (-2.1, -8.), SPOTS['clerk'], SPOTS['well'])], 0)
        road = np.full(len(x), 9.)
        on, off, _ = land.road().near(x, y, 9.)
        road[on] = abs(off)
        for half, line in self.paths():
            on, off, _ = line.near(x, y, 4.)
            road[on] = np.minimum(road[on], abs(off)+1.75)
        much = patch*np.where(foot < .55, .62, .14)*(foot > .10)*(beds > 1.7)*(road > 2.7)*np.where(foot < .75, 1., .10)
        # Where a house was given up everything has come up that bites and pricks.
        wild = np.max([strone.signed(cerca.offset(np.array(ring, float), -thick, True), x, y) for ring, thick, *_ in village.RUINS.values()], 0)
        path = np.min([np.hypot(x-q[0], y-q[1]) for q in ((-20.4, 9.3), (-22., 9.9), (-16.3, -28.), (-17.8, -28.2), (-19.0, -29.9))], 0)
        much = np.where(wild > .12, np.maximum(much, .46*smooth((path-.9)/.8)*(.35+.65*patch)), much)
        grave = np.array(village.CHURCH['at'])
        much = np.where((np.hypot(x-grave[0]-9., y-grave[1]-5.) < 9.) & (road > 2.7), np.maximum(much, .10+.22*patch), much)
        on = (dice(i, j, 3404) < much) & ~self.built(x, y)
        kind = choose(({'mallow': .30, 'brome': .70}, {'mallow': .38, 'brome': .34, 'feather-grass': .28}), (1.*(wild <= .12), 1.*(wild > .12)), dice(i, j, 3405))
        add(kind[on], x[on], y[on], .62+.62*dice(i, j, 3406)[on], 6.28*dice(i, j, 3407)[on])
        # Dry grass, thick where the earth is not trodden.
        for cell, most, salt in ((.24, 9., 3411), (.42, 30., 3421)):
            x, y, i, j = spots(cell, (-96., 100., -80., 100.) if most > 10. else box, salt)
            look = land.form(x, y)
            far = self.near(x, y)
            grass = smooth((.52-look['bare'])/.30)*(look['foot'] > .07)*smooth((blots(plain.flat(x, y), 2.3, 3412)-.30)/.3)*(far < most)*((far >= 9.) if most > 10. else 1.)*(1.-.75*look['plough'])*(look['floor'] < .1)
            # Nobody sees what grows at the foot of the wall behind the village.
            on = ~self.built(x, y) & (dice(i, j, salt+2) < (.85 if most < 10. else .62)*grass) & ((land.inside(x, y) > -.5) | ((x > 33.) & (y > 16.)))
            kind = np.where(dice(i, j, salt+3) < .72, 'brome', 'feather-grass')
            add(kind[on], x[on], y[on], .45+.60*dice(i, j, salt+4)[on], 6.28*dice(i, j, salt+5)[on], .01)
        # Holm oaks stand alone in the fields, as they do there to this day.
        x, y, i, j = spots(34., (-420., 420., -420., 420.), 3431)
        far = np.hypot(x, y)
        # None stands where the evening sun comes in.
        off = -strone.signed(plain.TONGUE, x, y)
        on = (dice(i, j, 3432) < .15+.30*smooth((off-150.)/90.)) & (off > 34.) & (self.water(x, y) > 14.) & (abs(np.arctan2(y-2., .4-x)-.32) > .16)
        add(np.where(dice(i, j, 3433)[on] < .5, 'holm-oak', 'holm-oak-old'), x[on], y[on], .75+.45*dice(i, j, 3434)[on], 6.28*dice(i, j, 3435)[on], .10)
        # Poplars and elms follow the brook, now close and now with a gap for whoever fetches water.
        x, y, i, j = spots(5.2, (-200., 200., -190., 190.), 3441)
        far = self.water(x, y)
        on = (far > 2.2) & (far < 9.5) & (dice(i, j, 3442) < .68*smooth((blots(plain.flat(x, y), 27., 3443)-.30)/.10)) & (abs(np.arctan2(y-2., .4-x)-.32) > .16)
        kind = choose(({'white-poplar': .42, 'white-poplar-thin': .33, 'field-elm': .25}, ), (1.+0.*x, ), dice(i, j, 3444))
        add(kind[on], x[on], y[on], .66+.46*dice(i, j, 3445)[on], 6.28*dice(i, j, 3446)[on], .10)
        plants = tuple(np.concatenate(q) for q in zip(*rows))
        self.plants = wood.sized(wildwood.rows(land, plants))
        self.tall = tuple(v[np.isin(plants[0], list(wildwood.STEMS))] for v in plants)
        print('plants', len(self.plants), {k: int((plants[0] == k).sum()) for k in sorted(set(plants[0]))}, flush=True)

    def water(self, x, y):
        """Metres to the middle of the brook."""
        far, _ = self.land.brook.tree.query(np.stack([x, y], 1))
        return far

    # how he walks there

    def site(self):
        self.level()
        lo, hi = ROOM
        n = (np.round((hi-lo)/PITCH)+1).astype(int)
        x, y = np.meshgrid(lo[0]+np.arange(n[0])*PITCH, lo[1]+np.arange(n[1])*PITCH)
        z = tread.lifted(self.land, self.land.height(x, y), lo, PITCH)
        shut = np.asarray(city_ground.drawn(self.solid, 1, None, lo, hi, PITCH)).T > 0
        shut[:2], shut[-2:], shut[:, :2], shut[:, -2:] = True, True, True, True
        i, j = np.where(shut)
        boxes = np.array(wood.merged(i, j, PITCH))+np.tile(lo, 2)
        kinds, sx, sy, size = self.tall[:4]
        half = .86*size*np.array([wildwood.STEMS[k] for k in kinds])
        on = (sx > lo[0]+1.) & (sx < hi[0]-1.) & (sy > lo[1]+1.) & (sy < hi[1]-1.)
        boxes = np.concatenate([boxes, np.stack([sx-half, sy-half, sx+half, sy+half], 1)[on], np.array(self.small)])
        for q in self.seats:
            x_, y_ = q['feet']
            far = np.hypot(np.maximum(np.maximum(boxes[:, 0]-x_, x_-boxes[:, 2]), 0.), np.maximum(np.maximum(boxes[:, 1]-y_, y_-boxes[:, 3]), 0.)).min()
            if far < .23:
                print('nobody can stand before', q['id'], round(float(far), 2))
        self.planted(self.plants)
        eye = [.4, -16., float(self.land.height(.4, -16.))+1.6]
        spots_ = {k: [*v, round(float(self.land.height(*v)), 3)] for k, v in SPOTS.items()}
        (self.folder/'spots.json').write_text(json.dumps(dict(spots_, seats=self.seats), indent=1), encoding='utf-8')
        site = dict(place=PLACE, stands=self.stands.tolist(), lower=lo.tolist(), pitch=PITCH, shape=[int(v) for v in n], clear=.35,
                    fires=np.round(self.fires, 3).tolist(), smokes=np.round(self.smokes, 3).tolist(), lamps=np.round(self.lamps, 3).tolist(), seats=city_build.rounded(self.seats),
                    height_mm=np.rint(1000.*z).astype(int).ravel().tolist(), barriers=np.round(boxes, 3).tolist(), plants=list(self.plants),
                    patches={k: np.round(np.array(v, float), 4).tolist() for k, v in sorted(self.patches.items())})
        return site, dict(eye=eye, aim=[.6, 6., eye[2]])


#: The name of the place in the game.
PLACE = 'camp'
STEPS = ('earth', 'walls', 'settled', 'growth')


def main():
    global PLACE
    if '--as' in sys.argv:
        # for a game that does not know the place yet
        k = sys.argv.index('--as')
        PLACE = sys.argv[k+1]
        del sys.argv[k:k+2]
    clock = time.time()
    scene = Camp(sys.argv[1])
    for step in STEPS:
        getattr(scene, step)()
        print(f'{step:8} {time.time()-clock:6.1f} s', sum(len(p[1][1]) for p in scene.parts), flush=True)
    scene.write()
    print(f'done {time.time()-clock:.1f} s')
    return scene


if __name__ == '__main__':
    main()
