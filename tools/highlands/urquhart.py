"""Build Castle Urquhart and its land: FOLDER/urquhart.json with its payload.

    node tools/way/trees.mjs TREEGEN FOLDER/../trees tools/highlands/trees.json
    python tools/highlands/urquhart.py FOLDER VILLAGE [STEPS] [FURTHER TREES]

VILLAGE is the prepared village without the ending of its file, which lends its
maps, its grass and its sky. Everything else is made from numbers and from the
real heights in heights.npz."""
import hashlib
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
import glen  # noqa: E402
import ground as city_ground  # noqa: E402
import kit  # noqa: E402
import loch  # noqa: E402
import steading  # noqa: E402
import strone  # noqa: E402
import weather  # noqa: E402
import wildwood  # noqa: E402
import wood  # noqa: E402

# folders with trees that were made for another place, such as those of the way
TREES = [Path(q) for q in sys.argv[4:]]
PITCH = .25                                   # metres to a cell of the walkable map
# how far he comes: west and south, east and north
WALK = np.array([-480., -232.]), np.array([96., 512.])


class Place(city_build.City):
    name = 'urquhart'
    clay = None
    # seen from the village: 500 km to the north and west, but the clouds need not know
    stands = np.array([-900., 2400., 0.])

    def lie(self):
        return glen.Glen()

    def __init__(self, folder):
        super().__init__(folder)
        self.land, self.fine, self.high = self.ground, None, None
        self.solid = []
        for way in self.land.ways:
            way.settle(self.land.height)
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
        out = np.minimum(out, np.maximum(-self.land.rock.court(x, y), 0.)*.45)
        self.fine = lo, step, np.clip(np.minimum(out, 24.+.12*out), 0., None).reshape(shape).astype('f4')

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
        mark = hashlib.sha256(b''.join((HERE/f'{q}.py').read_bytes() for q in sources)+repr(name).encode()).hexdigest()[:16]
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
        box = -2304., 2304., -2304., 2304.
        levels = [(.125, 0., 1.1, 0.), (.25, .9, 7., .008), (.5, 6.4, 26., .02), (1., 25., 80., .06), (4., 76., 560., .20), (16., 540., 9e9, .7)]
        land = ('glen', 'strone', 'heights', 'quick')
        self.nearness()
        jobs = [(f'Ground | {level[0]}', (f'ground {level[0]}', level), lambda level=level: self.land.sheets([level], box, self.near, self.own('earth', *level)))
                for level in levels]
        jobs.append(('Mountains', ('mountains', ), self.land.mountains))
        # numpy lets go of the interpreter, so a few sheets are made side by side.
        with ThreadPoolExecutor(4) as pool:
            made = list(pool.map(lambda job: self.kept(job[1], land, job[2]), jobs))
        for (name, *_), mesh in zip(jobs, made):
            if name == 'Mountains':
                self.beside(name, mesh)
            else:
                self.part(name, mesh)

    def water(self):
        self.roles['Loch'] = 'water'
        self.beside('Loch', self.kept(('loch', ), ('loch', 'glen', 'strone', 'heights', 'quick'), lambda: loch.sheet(self.land)))

    def walls(self):
        it = self.castle
        it.build()
        print('castle', sum(m.count for m in it.meshes.values()), 'corners', flush=True)

        def aged(mesh):
            mesh.ledges = []
            return weather.age(mesh, self.low, years=.9)
        with ThreadPoolExecutor(4) as pool:
            for name, mesh in zip(it.meshes, pool.map(aged, it.meshes.values())):
                self.part(name, mesh)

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

    def planted(self, plants):
        """Bring the files of what grows here."""
        folder = self.folder/'trees'
        folder.mkdir(exist_ok=True)
        for name in sorted({t['species'] for t in plants}):
            here = folder/f'{name}.treegen'
            if not here.exists():
                places = [self.folder.parent/'trees', city_build.VILLAGE.parent/'trees', *TREES]
                shutil.copy(next(q/here.name for q in places if (q/here.name).exists()), here)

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
        mark = hashlib.sha256(b''.join((HERE/f'{q}.py').read_bytes() for q in ('glen', 'strone', 'heights', 'quick'))+repr((WALK, PITCH)).encode()).hexdigest()[:16]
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

    def barriers(self, z):
        """What stops him: walls, water too deep to stand in, banks that are too
        steep, and the edge of the map."""
        lo, hi = WALK
        z = z.T
        gx, gy = np.gradient(z, PITCH)
        shut = ((np.hypot(gx, gy) > 1.15) | (z < -.45))[:-1, :-1]
        solid = np.asarray(city_ground.drawn(self.castle.solid+self.solid, 1, None, lo, hi, PITCH)).T > 0
        shut |= solid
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
        z = self.level_map()
        boxes = self.barriers(z)
        self.planted(self.plants)
        ny, nx = z.shape
        at = np.array([-70., 66.])
        eye = [*at.tolist(), float(self.land.height(*at))+1.6]
        site = dict(place='urquhart', stands=self.stands.tolist(), lower=lo.tolist(), pitch=PITCH, shape=[int(nx), int(ny)], clear=.55, smokes=np.round(self.smokes, 3).tolist(),
                    height_mm=np.rint(1000.*z).astype(int).ravel().tolist(), barriers=np.round(boxes, 3).tolist(), plants=list(self.plants),
                    patches={k: np.round(np.array(v, float), 4).tolist() for k, v in sorted(self.patches.items())})
        return site, dict(eye=eye, aim=[0., 0., 17.])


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
