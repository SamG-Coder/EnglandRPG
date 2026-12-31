"""Build Castle Urquhart and its land: FOLDER/urquhart.json with its payload.

    node tools/way/trees.mjs TREEGEN FOLDER/../trees tools/highlands/trees.json
    python tools/highlands/urquhart.py FOLDER VILLAGE [STEPS] [FURTHER TREES] [--winter]

VILLAGE is the prepared village without the ending of its file, which lends its
maps, its grass and its sky. Everything else is made from numbers and from the
real heights in heights.npz."""
import hashlib
import pickle
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city'), str(HERE.parent/'way')]
import build as city_build  # noqa: E402  the builder of York
import castle  # noqa: E402
import evenly  # noqa: E402
import crags  # noqa: E402
import glen  # noqa: E402
import ground as city_ground  # noqa: E402
import indoors  # noqa: E402
import kit  # noqa: E402
import ledges  # noqa: E402
import loch  # noqa: E402
import seams  # noqa: E402
import shores  # noqa: E402
import steading  # noqa: E402
import street  # noqa: E402
import strone  # noqa: E402
import tread  # noqa: E402
import turned  # noqa: E402
import underwood  # noqa: E402
import weather  # noqa: E402
import wildwood  # noqa: E402
import wood  # noqa: E402
import yard  # noqa: E402

if strone.WINTER:
    sys.argv.remove('--winter')
# folders with trees that were made for another place, such as those of the way
TREES = [Path(q) for q in sys.argv[4:]]
PITCH = .25                                   # metres to a cell of the walkable map
# how far he comes: west and south, east and north
WALK = np.array([-704., -232.]), np.array([96., 512.])
# West of the dyke he only comes along the road, which goes on in the wood there.
DYKE, WOOD = -480., 60.


def trodden(ways, x, y, reach=34.):
    """Metres to the next trodden earth."""
    out = np.full(len(x), 99.)
    for way in ways:
        on, off, _ = way.near(x, y, reach)
        out[on] = np.minimum(out[on], abs(off)-way.half)
    return out


class Place(city_build.City):
    name = 'urquhart'
    clay = None
    hurdles = 0                   # so many stand already
    keels = ()                    # where a boat lies: middle, way, half its length and width
    # seen from the village: 500 km to the north and west, but the clouds need not know
    stands = np.array([-900., 2400., 0.])

    def lie(self):
        return glen.Glen()

    def __init__(self, folder):
        super().__init__(folder)
        self.land, self.fine, self.high = self.ground, None, None
        self.solid, self.keels, self.piles = [], [], {}
        # floors that lie over the earth: a polygon, and its height at both of its ends
        self.levels = []
        for line in [*getattr(self.land, 'burns', ()), *self.land.ways]:
            line.settle(self.land.height)
        self.castle = castle.Castle(self.low, self.own('castle')) if self.name == 'urquhart' else None

    def dressed(self, v, *maps):
        return loch.dressed(v, super().dressed(v, *maps))

    def low(self, x, y):
        """The height of the ground from the map of it, for whoever asks often."""
        z = self.level_map()
        lo, hi = WALK
        shape, x, y = np.shape(x), np.ravel(x), np.ravel(y)
        on = (x > lo[0]+1.) & (x < hi[0]-1.) & (y > lo[1]+1.) & (y < hi[1]-1.)
        out = np.empty(len(x))
        out[on] = ndimage.map_coordinates(z, [(y[on]-lo[1])/PITCH, (x[on]-lo[0])/PITCH], order=1)
        if not on.all():
            out[~on] = self.land.height(x[~on], y[~on])
        return out.reshape(shape)

    def nearness(self, step=.5, rim=60.):
        """How far each spot is from where somebody comes close to the ground, as
        a map, for the land is asked for it a great many times."""
        lo, hi = WALK[0]-rim, WALK[1]+rim
        x, y = np.meshgrid(*(np.arange(a, b, step)+.5*step for a, b in zip(lo, hi)), indexing='ij')
        shape, x, y = x.shape, x.ravel(), y.ravel()
        out = np.full(len(x), 60.)
        for way in self.land.ways:
            on, off, _ = way.near(x, y, 60.)
            out[on] = np.minimum(out[on], abs(off)-way.half-.4)
        out = np.minimum(out, np.maximum(-self.land.rock.court(x, y), 0.)*.32)
        # The banks of a burn are small and steep.
        for burn in self.land.burns:
            on, off, _ = burn.near(x, y, 6.)
            out[on] = np.minimum(out[on], .45+np.maximum(abs(off)-burn.half-.25, 0.))
        # The line of the water is drawn as finely as a way.
        z = self.land.base(x, y)
        out = np.where((z > -.7) & (z < 1.25), np.minimum(out, 1.6), out)
        # So is the earth on the ledges of the rock.
        if getattr(self.land.rock, 'held', None) is not None:
            out = np.where((self.land.rock.at('held', x, y) > .02) & (self.land.rock.court(x, y) > -90.), np.minimum(out, .45), out)
        out = np.minimum(out, 24.+.12*out)
        out += .7*np.maximum(self.off_road(x, y)-WOOD+20., 0.)
        self.fine = lo, step, np.clip(out, 0., None).reshape(shape).astype('f4')

    def off_road(self, x, y):
        """West of the dyke: how far the road is, up to 200 metres. Nought elsewhere."""
        out = np.zeros(len(x))
        west = np.where(x < DYKE)[0]
        far = self.land.ways[0].tree.query(np.stack([x[west], y[west]], 1), distance_upper_bound=200.)[0]
        out[west] = np.minimum(far, 200.)
        return out

    def pile(self, what, at, way):
        """The next stack of wood or of peat. There are five of each."""
        k = self.piles.get(what, 0)
        self.piles[what] = k+1
        make = yard.wood if what == 'Firewood' else yard.peats
        self.put(f'{what} {k*2 % 5}', lambda: make(self.own(what, k*2 % 5)), at, way)

    def hurdle(self, at, way, size=1.):
        """The next of the hurdles. There are nine, and one comes again only after all others."""
        k = self.hurdles*4 % 9
        self.hurdles += 1
        self.put(f'Hurdle {k}', lambda: street.hurdle(self.own('hurdle', k)), at, way, size)

    def near(self, x, y):
        if self.fine is None:
            self.nearness()
        lo, step, grid = self.fine
        far = np.maximum(np.maximum(WALK[0][0]-x, x-WALK[1][0]), np.maximum(WALK[0][1]-y, y-WALK[1][1]))
        out = np.full(len(x), 31.2)
        on = far < 55.
        at = [(v[on]-a)/step-.5 for v, a in zip((x, y), lo)]
        out[on] = ndimage.map_coordinates(grid, at, order=1, mode='nearest')
        return out+np.maximum(far, 0.)

    def kept(self, name, sources, make):
        """A mesh that takes long to make is kept beside the scene until one of
        the files that say what it is has changed."""
        # The bare rock is the same all the year.
        mark = hashlib.sha256(b''.join((HERE/f'{q}.py').read_bytes() for q in sources)+repr((name, strone.WINTER and name[0] != 'rock')).encode()).hexdigest()[:16]
        file = self.folder/'kept'/f'{name[0]}-{mark}.npz'
        if file.exists():
            it = np.load(file)
            mesh = kit.Mesh()
            mesh.parts, mesh.faces, mesh.count = [it['v']], [it['f']], len(it['v'])
            return mesh
        clock = time.time()
        mesh = make()
        print(f'  {name[0]:16} {time.time()-clock:6.1f} s', mesh.count, 'corners', flush=True)
        file.parent.mkdir(parents=True, exist_ok=True)
        for old in file.parent.glob(f'{name[0]}-*.npz'):
            old.unlink()
        v, f = mesh.arrays()
        np.savez(file, v=v, f=f)
        return mesh

    def earth(self):
        if self.name == 'urquhart':
            self.rock()
        box = -2304., 2304., -2304., 2304.
        levels = [(.125, 0., .7, 0.), (.25, .5, 6., .008), (.5, 5.4, 26., .02), (1., 25., 62., .06), (4., 58., 560., .20), (16., 540., 9e9, .7)]
        self.nearness()
        jobs = [(f'Ground | {level[0]}', (f'ground {level[0]}', level), lambda level=level: self.land.sheets([level], box, self.near))
                for level in levels]
        jobs.append(('Mountains', ('mountains', ), self.land.mountains))
        land = self.LAND
        # numpy lets go of the interpreter, so a few sheets are made side by side.
        with ThreadPoolExecutor(4) as pool:
            made = list(pool.map(lambda job: self.kept(job[1], land, job[2]), jobs))
        for (name, *_), mesh in zip(jobs, made):
            if name == 'Mountains':
                self.beside(name, mesh)
                continue
            if self.name == 'urquhart' and name in ('Ground | 0.125', 'Ground | 0.25'):
                mesh = seams.mended(self.land, next(it[0] for title, it in self.parts if title == 'Rock'), mesh)
            self.part(name, mesh)

    # the files that say how the land lies
    LAND = 'glen', 'strone', 'heights', 'quick', 'farmland', 'crags', 'nets', 'ledges', 'evenly'

    def rock(self):
        """The bare rock comes first, for the earth lies on it."""
        rock = self.land.rock
        land = hashlib.sha256(b''.join(getattr(rock, k).tobytes() for k in ('z', 'steep', 'inside', 'share'))).hexdigest()
        mesh = self.kept(('rock', land), ('crags', 'nets', 'quick'), lambda: crags.sheet(self.land))
        mesh = ledges.settle(rock, mesh, self.land.height)
        self.part('Rock', mesh)

    def water(self):
        self.roles['Loch'] = 'water'
        self.beside('Loch', self.kept(('loch', ), ('loch', *self.LAND), lambda: loch.sheet(self.land)))

    def walls(self):
        """The castle. Its walls take long to lay, so they are kept like the land."""
        files = ('castle', 'rubblework', 'strone', 'glen', 'heights', 'quick', 'surfaces')
        mark = hashlib.sha256(b''.join((HERE/f'{q}.py').read_bytes() for q in files)).hexdigest()[:16]
        file = self.folder/'kept'/f'castle-{mark}.pickle'
        it = self.castle
        if file.exists():
            it.meshes, it.solid, it.floors, it.rails, it.rooms = pickle.loads(file.read_bytes())
        else:
            it.build()

            def aged(name):
                mesh = it.meshes[name]
                mesh.ledges = []
                return mesh if name.endswith('inside') else castle.mellow(weather.age(mesh, self.low, years=.9), self.low)
            with ThreadPoolExecutor(4) as pool:
                it.meshes = dict(zip(it.meshes, pool.map(aged, it.meshes)))
            for room in it.rooms:
                room.castle = room.rng = None
            for old in file.parent.glob('castle-*.pickle'):
                old.unlink()
            file.write_bytes(pickle.dumps((it.meshes, it.solid, it.floors, it.rails, it.rooms)))
        print('castle', sum(m.count for m in it.meshes.values()), 'corners', flush=True)
        for name, mesh in it.meshes.items():
            self.part(name, mesh)
        self.levels += it.floors
        indoors.furnish(self)

    plants, tall = (), None

    def growth(self):
        self.tall = wildwood.trees(self.land)
        small = wildwood.low(self.land)
        self.plants = wood.sized(wildwood.rows(self.land, self.tall)+wildwood.rows(self.land, small))
        print('trees', len(self.tall[0]), 'smaller plants', len(small[0]), flush=True)
        self.beside('Woods beyond', self.kept(('woods', ), ('wildwood', 'glen', 'strone', 'heights', 'quick'), lambda: wildwood.canopy(self.land)))
        copies = wildwood.sward(self.land, self.near, WALK)
        for name, rows in copies.items():
            self.borrow(name).extend(rows.tolist())
        print('tufts', sum(map(len, copies.values())), flush=True)
        ways = self.land.ways[:-3]
        self.underfoot(lambda x, y: np.where(self.land.rock.court(x, y) > -1., 99., trodden(ways, x, y)), (WALK[0][0]+2., 94., -230., 510.))

    def underfoot(self, far, box, reach=4.6):
        """The turf beside the ways and the floor of the woods round them."""
        underwood.verges(self, far, box, reach)
        for name, rows in underwood.tufts(self.land, far, box).items():
            self.borrow(name).extend(rows.tolist())
        underwood.lie(self, far, box)
        self.plants = self.plants+wood.sized(wildwood.rows(self.land, underwood.plants(self.land, far, box)))
        print('with the floor of the woods', len(self.plants), 'plants', flush=True)

    def write(self):
        # One stone does for all of them, and saves its map,
        for v in [it[0] for _, it in self.parts]+[mesh.arrays()[0] for mesh in self.stock.values()]:
            v[v[:, 12] == kit.KIND['limestone'], 12] = kit.KIND['crag']
            # and one map of the soil under trees, for the leaves that lie on it too
            v[v[:, 12] == kit.KIND['loam'], 12] = kit.KIND['litter']
        # Where a map was drawn out it is laid anew.
        self.parts = [(name, it if name == 'Rock' else evenly.evenly(*it)) for name, it in self.parts]
        for mesh in self.stock.values():
            v, f = evenly.evenly(*mesh.arrays())
            mesh.parts, mesh.faces, mesh.count = [v], [f], len(v)
        # and what found no place is left out
        for name in [k for k, rows in self.patches.items() if not len(rows)]:
            del self.patches[name]
            self.stock.pop(name, None)
            self.lent.pop(name, None)
        super().write()

    def planted(self, plants):
        """Bring the files of what grows here."""
        folder = self.folder/'trees'
        folder.mkdir(exist_ok=True)
        for name in sorted({t['species'] for t in plants}):
            here = folder/f'{name}.treegen'
            if not here.exists():
                places = [*(q/'trees' for q in self.folder.parents[:2]), city_build.VILLAGE.parent/'trees', *TREES]
                it = next((q/here.name for q in places if (q/here.name).exists()), None)
                if it is None:
                    raise FileNotFoundError(f'no {here.name} in {", ".join(map(str, places))}')
                turned.shaded(name, it, here) if name in turned.SHADES else shutil.copy(it, here)

    def level_map(self):
        """The heights on which he walks."""
        if self.high is not None:
            return self.high
        lo, hi = WALK
        nx, ny = (np.round((hi-lo)/PITCH)+1).astype(int)

        def make():
            rows = np.array_split(np.arange(ny), 16)
            part = lambda j: self.land.height(*np.meshgrid(lo[0]+np.arange(nx)*PITCH, lo[1]+j*PITCH)).astype('f4')
            with ThreadPoolExecutor(4) as pool:
                return np.concatenate(list(pool.map(part, rows)))
        mark = hashlib.sha256(b''.join((HERE/f'{q}.py').read_bytes() for q in self.LAND)+repr((WALK, PITCH, strone.WINTER)).encode()).hexdigest()[:16]
        file = self.folder/'kept'/f'level-{mark}.npy'
        if not file.exists():
            for old in file.parent.glob('level-*.npy'):
                old.unlink()
            file.parent.mkdir(parents=True, exist_ok=True)
            np.save(file, make())
        self.high = np.load(file)
        return self.high

    def settled(self):
        steading.settle(self)

    def trodden(self):
        """The map of the heights with every floor, step and walk on a wall in it."""
        z = tread.lifted(self.land, self.level_map(), WALK[0], PITCH).copy()
        rock = self.land.rock
        if getattr(rock, 'high', None) is not None:
            # On bare rock he stands on the rock.
            y, x = np.where(np.ones_like(z, bool))
            x, y = WALK[0][0]+x*PITCH, WALK[0][1]+y*PITCH
            on = np.where(rock.court(x, y) > -9e3)[0]
            on = on[rock.at('high', x[on], y[on], 0) > -90.]
            flat = z.ravel()
            flat[on] = np.maximum(flat[on], rock.at('high', x[on], y[on], 0))
        for ring, low, high in self.levels:
            ring = np.asarray(ring, float)
            (i, j), x, y = self.cells(ring, WALK[0], z.shape[::-1])
            on = strone.signed(ring, x, y) > -.02
            # it rises from its first side to the third
            a, b = .5*(ring[0]+ring[1]), .5*(ring[2]+ring[3 % len(ring)]) if len(ring) > 3 else ring[2]
            t = np.clip(((x-a[0])*(b-a)[0]+(y-a[1])*(b-a)[1])/((b-a)@(b-a)), 0., 1.) if high != low else 0.*x
            z[j[on], i[on]] = (low+(high-low)*t)[on]
        return z

    @staticmethod
    def cells(ring, lower, shape):
        """The points of the map round a polygon."""
        lo = np.maximum(np.floor((ring.min(0)-lower)/PITCH).astype(int)-1, 0)
        hi = np.minimum(np.ceil((ring.max(0)-lower)/PITCH).astype(int)+2, np.array(shape)-1)
        i, j = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]), indexing='ij'))
        return (i, j), lower[0]+i*PITCH, lower[1]+j*PITCH

    def stamp(self, shut, rings, value=True, more=0.):
        """Mark the cells whose middle lies in one of these polygons."""
        for ring in rings:
            ring = np.asarray(ring, float)
            (i, j), x, y = self.cells(ring, WALK[0], (shut.shape[0]+1, shut.shape[1]+1))
            # what is thinner than a cell is found by its edge
            q = np.roll(ring, -1, 0)
            wide = abs((ring[:, 0]*q[:, 1]-q[:, 0]*ring[:, 1]).sum())/max(np.linalg.norm(q-ring, axis=1).sum(), 1e-6)
            on = strone.signed(ring, x+.5*PITCH, y+.5*PITCH) > (-.10 if wide < .16 else more)
            shut[i[on], j[on]] = value

    def barriers(self, z):
        """What stops him: walls, banks that are too steep, and the edge of the map."""
        lo, hi = WALK
        z = z.T
        gx, gy = np.diff(z, axis=0)/PITCH, np.diff(z, axis=1)/PITCH
        steep = np.maximum(np.maximum(abs(gx[:, :-1]), abs(gx[:, 1:])), np.maximum(abs(gy[:-1]), abs(gy[1:])))
        shut = steep > 1.25
        # Where walls have a walk on them one stands on the wall, not in it.
        walls = np.zeros_like(shut)
        self.stamp(walls, self.castle.solid)
        self.stamp(walls, [row[0] for row in self.castle.floors], False)
        self.stamp(walls, self.castle.rails+self.solid)
        shut |= walls
        i, j = np.where(np.ones((int((DYKE-lo[0])/PITCH), shut.shape[1]), bool))
        shut[i, j] |= self.off_road(lo[0]+(i+.5)*PITCH, lo[1]+(j+.5)*PITCH) > WOOD
        if self.tall is not None:
            kinds, sx, sy, size = self.tall[:4]
            half = .86*size*np.array([wildwood.STEMS.get(k, .1) for k in kinds])
            on = (abs(sx-.5*(lo[0]+hi[0])) < .5*(hi-lo)[0]-1.) & (abs(sy-.5*(lo[1]+hi[1])) < .5*(hi-lo)[1]-1.)
            stems = np.stack([sx-half, sy-half, sx+half, sy+half], 1)[on]
        else:
            stems = np.empty((0, 4))
        shut[:2], shut[-2:], shut[:, :2], shut[:, -2:] = True, True, True, True
        i, j = np.where(shut)
        boxes = np.concatenate([np.array(wood.merged(i, j, PITCH))+np.tile(lo, 2), stems])
        print('barriers', len(boxes))
        return boxes

    def site(self):
        self.level()
        lo = WALK[0]
        z = self.trodden()
        boxes = self.barriers(z)
        self.planted(self.plants)
        ny, nx = z.shape
        at = np.array([-70., 66.])
        eye = [*at.tolist(), float(self.land.height(*at))+1.6]
        site = dict(place='urquhart', stands=self.stands.tolist(), lower=lo.tolist(), pitch=PITCH, shape=[int(nx), int(ny)], clear=.55, smokes=np.round(self.smokes, 3).tolist(),
                    fires=np.round(self.fires, 3).tolist(), interiors=self.interiors, seats=city_build.rounded(self.seats), lamps=np.round(self.lamps, 3).tolist(),
                    height_mm=np.rint(1000.*z).astype(int).ravel().tolist(), barriers=np.round(boxes, 3).tolist(), plants=list(self.plants),
                    patches={k: np.round(np.array(v, float), 4).tolist() for k, v in sorted(self.patches.items())}, **self.bathing(z.T))
        return site, dict(eye=eye, aim=[0., 0., 17.])

    @staticmethod
    def bathing(z):
        """The loch as far as he can swim in it, and the boxes over what is so deep
        that nobody else goes there."""
        lo = WALK[0]
        wet = z < -.02
        wet[:3], wet[-3:], wet[:, :3], wet[:, -3:] = False, False, False, False
        ring = shores.outline(wet, lo, PITCH, (80., 0.))
        cell = int(round(1./PITCH))
        n = np.array(z.shape)//cell
        most = z[:n[0]*cell, :n[1]*cell].reshape(n[0], cell, n[1], cell).max((1, 3))
        i, j = np.where(most < -shores.DEEP)
        return dict(waters=[dict(outline=np.round(ring, 3).tolist(), levels=[[80., 0., 0.]])], deep=np.round(np.array(wood.merged(i, j, 1.), float)+np.tile(lo, 2), 3).tolist())


STEPS = ('earth', 'water', 'walls', 'settled', 'growth')


def main():
    clock = time.time()
    scene = Place(sys.argv[1] if len(sys.argv) > 1 else 'out/highlands/urquhart')
    for step in sys.argv[3].split(',') if len(sys.argv) > 3 else STEPS:
        getattr(scene, step)()
        print(f'{step:10} {time.time()-clock:6.1f} s', sum(len(p[1][1]) for p in scene.parts), flush=True)
    scene.write()
    print(f'done {time.time()-clock:.1f} s')
    return scene


if __name__ == '__main__':
    main()
