"""Build the way between the village and York: out/way/way.json with its payload,
and the two sunk lanes for the two places at its ends.

    python tools/way/make.py FOLDER VILLAGE

VILLAGE is the prepared village without the ending of its file. FOLDER/trees
already holds what tools/way/trees.mjs writes. Everything is made from numbers,
from the survey of the real slope and from what the village lends."""

import shutil
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city')]
import build as city_build  # noqa: E402  the builder of York
import bridge  # noqa: E402
import floor  # noqa: E402, F401
import kit  # noqa: E402
import land  # noqa: E402
import lane  # noqa: E402
import way  # noqa: E402
import wood  # noqa: E402

RIPPLES = 'Pond | water over the southern bed'
# the walkable map: metres to a cell
PITCH = .5
EDGE = 48.
# where the heights of the prepared village begin, metres to a cell, and cells
VILLAGE_FIELD = (-201., -327.), .125, (3185, 3937)


class Way(city_build.City):
    name = 'way'
    clay = None
    stands = -np.array(way.VILLAGE)

    def __init__(self, folder):
        super().__init__(folder)
        self.city = self.ground
        self.ground = self.land = land.Land(self.city)
        self.lanes = lane.lanes(self.land)

    def earth(self):
        rng = self.own('earth')
        lo, hi = way.ROAD.points.min(0)-1200., way.ROAD.points.max(0)+1200.
        box = lo[0]//64*64., hi[0]//64*64., lo[1]//64*64., hi[1]//64*64.
        levels = [(.125, 0., 3.5, 0.), (.25, 3.2, 10., .010), (.5, 9.4, 34., .025), (1., 32.6, 96., .06),
                  (4., 92., 520., .22)]
        everywhere = lambda x, y: np.ones(len(x), bool)
        beside = lambda x, y: ~np.any([it.holds(x, y) for it in self.lanes], 0)
        for it in self.lanes:
            self.part(f'Ground | lane {it.name}', it.mesh())
        for level in levels:
            self.part(f'Ground | way {level[0]}', self.land.sheets([level], box, beside, rng))
        far = -2304., 2304., -2304., 2304.
        self.part('Ground | way 16', self.land.sheets([(16., 500., 5000., .7)], far, everywhere, rng))
        self.beside('Horizon', self.land.horizon())

    def water(self):
        """The river as one sheet that goes a little under its banks."""
        line = self.land.river
        s = np.arange(0., line.metres[-1], 2.)
        p, d = line.at(s)
        side = np.stack([-d[:, 1], d[:, 0]], 1)
        t = np.array([-15.5, -14., -13., -12., -10., -6., 0., 6., 10., 12., 13., 14., 15.5])
        at = (p[:, None]+side[:, None]*t[None, :, None]).reshape(-1, 2)
        deep = np.clip(way.WATER-self.land.height(*at.T), 0., .3)
        v = np.zeros((len(at), 16), '<f4')
        v[:, :2], v[:, 2], v[:, 6] = at, way.WATER, 1.
        v[:, 7] = (.30-deep)/.40
        # The Derwent carries more earth than the pond under the chalk.
        v[:, 8:11] = [1.75, 1.45, 2.3]
        v[:, 12:14] = at/2.14
        pond, _ = self.village.part(RIPPLES)
        v[:, 14:16] = pond[0, 14:16]
        m = len(t)
        i, j = np.meshgrid(np.arange(len(s)-1), np.arange(m-1), indexing='ij')
        q = (i*m+j).ravel()
        f = np.concatenate([np.stack([q, q+m, q+m+1], 1), np.stack([q, q+m+1, q+1], 1)])
        a, b, c = (v[f[:, k], :3] for k in range(3))
        turn = np.cross(b-a, c-a)[:, 2] < 0.
        f[turn] = f[turn][:, ::-1]
        self.lent['River'] = v, f.astype('<u4')
        self.patches['River'] = [[0., 0., 0., 0., 1., 0., 0.]]

    def crossing(self):
        at, d = way.ROAD.at(way.BRIDGE)
        mesh = bridge.make(self.own('bridge'), way.WATER-self.land.deck, 1., 1.)
        self.part('Bridge', mesh.placed((*at, self.land.deck), d))
        self.part('Ground | bridge', self.trodden(at, d))

    def trodden(self, at, d):
        """The earth that feet and wheels have left in the joints of the boards.
        It carries whoever goes over, since the game asks only the ground."""
        step, half = .25, np.array([bridge.HALF+.2, 1.95])
        reach = np.ceil(np.linalg.norm(half)/step)*step
        middle = np.round(at/step)*step
        c = np.arange(-reach, reach, step)+.5*step
        cx, cy = (v.ravel() for v in np.meshgrid(middle[0]+c, middle[1]+c, indexing='ij'))
        off = np.stack([cx-at[0], cy-at[1]], 1)
        on = (abs(off@d) < half[0]) & (abs(off@[-d[1], d[0]]) < half[1])
        cx, cy = cx[on], cy[on]
        corners = np.concatenate([np.stack([cx+u*step, cy+v*step], 1) for u, v in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5))])
        q, back = np.unique(corners, axis=0, return_inverse=True)
        a, b, c, e = back.reshape(4, -1)
        z = np.maximum(self.land.height(*q.T), self.land.deck-.012)
        mesh = kit.Mesh()
        mesh.add(np.column_stack([q, z]), np.tile([0., 0., 1.], (len(q), 1)), q, np.tile([.115, .092, .070], (len(q), 1)),
                 'ground', np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, e], 1)]), .95, 0.)
        return mesh

    def growth(self):
        self.grown = wood.grow(self.land)
        for name, rows in wood.sward(self.land).items():
            self.borrow(name).extend(rows.tolist())
        self.leaves(wood.fallen(self.land))

    def trees(self):
        kinds, x, y, scale, turn, lift = self.grown
        z = self.land.height(x, y)+lift
        rows = [dict(species=str(k), root=[round(float(a), 3), round(float(b), 3), round(float(c), 3)],
                     angle=round(float(t), 3), scale=round(float(s), 3))
                for k, a, b, c, t, s in zip(kinds, x, y, z, turn, scale)]
        return wood.sized(rows)

    def site(self):
        self.level()
        boxes = wood.stops(self.land, self.grown, closed=(9., way.LENGTH-9.))
        lo = np.floor(way.ROAD.points.min(0)-EDGE)
        hi = np.ceil(way.ROAD.points.max(0)+EDGE)
        nx, ny = (np.round((hi-lo)/PITCH)+1).astype(int)
        y, x = np.meshgrid(lo[1]+np.arange(ny)*PITCH, lo[0]+np.arange(nx)*PITCH, indexing='ij')
        z = self.land.height(x, y)
        d, s = way.ROAD.near(x, y)
        on = (abs(s-way.BRIDGE) < bridge.HALF+.3) & (abs(d) < 3.)
        z[on] = self.land.deck
        trees = self.trees()
        self.planted(trees)
        site = dict(place='way', stands=np.round(self.stands, 3).tolist(), lower=lo.tolist(), pitch=PITCH, shape=[int(nx), int(ny)],
                    height_mm=np.rint(1000.*z).astype(int).ravel().tolist(), barriers=np.round(boxes, 3).tolist(),
                    plants=trees, patches={k: np.round(np.array(v, float), 4).tolist()
                                           for k, v in sorted(self.patches.items())})
        at, d = way.ROAD.at(62.)
        return site, dict(eye=[*np.round(at, 3).tolist(), float(self.land.height(*at))+1.6],
                          aim=[*np.round(at+12.*d, 3).tolist(), float(self.land.height(*at))+1.4])

    def planted(self, trees):
        folder = self.folder/'trees'
        folder.mkdir(exist_ok=True)
        for name in sorted({t['species'] for t in trees}):
            there = city_build.VILLAGE.parent/'trees'/f'{name}.treegen'
            if not (folder/f'{name}.treegen').exists():
                shutil.copy(there, folder)


def main():
    clock = time.time()
    scene = Way(sys.argv[1] if len(sys.argv) > 1 else 'out/way')
    for step in ('earth', 'water', 'crossing', 'growth'):
        getattr(scene, step)()
        print(f'{step:10} {time.time()-clock:6.1f} s', sum(len(p[1][1]) for p in scene.parts), flush=True)
    scene.write()
    lane.annex(scene.lanes[0], scene.tones, scene.folder, VILLAGE_FIELD)
    print(f'done {time.time()-clock:.1f} s')
    return scene


if __name__ == '__main__':
    main()
