"""Build the way between the village and York: out/way/way.json with its payload,
and the two sunk lanes for the two places at its ends.

    python tools/way/make.py FOLDER VILLAGE

VILLAGE is the prepared village without the ending of its file. FOLDER/trees
already holds what tools/way/trees.mjs writes. Everything is made from numbers,
from the survey of the real slope and from what the village lends."""

import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent), str(HERE.parent/'city')]
import build as city_build  # noqa: E402  the builder of York
import bridge  # noqa: E402
import charts  # noqa: E402
import fence  # noqa: E402
import floor  # noqa: E402, F401
import gaps  # noqa: E402
import kit  # noqa: E402
import land  # noqa: E402
import lane  # noqa: E402
import path  # noqa: E402
import shores  # noqa: E402
import stamford  # noqa: E402
import street  # noqa: E402
import water  # noqa: E402
import way  # noqa: E402
import wide  # noqa: E402
import wood  # noqa: E402
from weather import noise, smooth  # noqa: E402

# the walkable map: metres to a cell
PITCH = .5
# where the heights of the prepared village begin, metres to a cell, and cells
VILLAGE_FIELD = (-201., -327.), .125, (3185, 3937)


class Way(city_build.City):
    name = 'way'
    clay = None
    stands = -np.array(way.VILLAGE)

    def __init__(self, folder):
        super().__init__(folder)
        self.city = self.ground
        self.ground = self.land = stamford.ground(self.city)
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
            self.part(f'Ground | way {level[0]}', self.land.sheets([level], box, beside, rng, True))
        far = -2304., 2304., -2304., 2304.
        self.part('Ground | way 16', self.land.sheets([(16., 500., 5000., .7)], far, everywhere, rng, True))
        self.beside('Horizon', self.land.horizon())

    def water(self):
        for name, sheets in (('River', [stamford.river(self.land)]), ('Stream', water.brook(self.land)),
                             ('Standing water', water.pools(self.land)+water.puddles(self.land))):
            water.lend(self, self.land, name, sheets)

    def built(self):
        """What people have put beside the road, and the stones of the causeway."""
        self.room = fence.Room(self.land)
        for name, (make, rows) in fence.built(self.room).items():
            self.prototype(name, lambda: make(self.own(name))).extend(rows.tolist())
        s, off, half = path.INTO_FIELD
        for k, side in enumerate((-.5, .5)):
            p, d = way.ROAD.at(s+side*half)
            self.put(f'Hurdle {k}', lambda: street.hurdle(self.own('hurdle', k)), p+off*np.array([-d[1], d[0]]), d)
        for _ in lane.pave(self, self.land):
            pass
        self.beside('Far woods', self.land_woods())

    def land_woods(self, step=3.2, cell=8.):
        """The woods beyond the fields: one cover of round crowns for each, and
        round it real trees, for its edge is what one sees of a wood."""
        lo, hi = np.array([-1300., -1000.]), np.array([700., 1100.])
        x, y = np.meshgrid(np.arange(lo[0], hi[0], step), np.arange(lo[1], hi[1], step), indexing='ij')
        shape = x.shape
        x, y = x.ravel(), y.ravel()
        near = self.land.groves(x, y) > .02
        near = ndimage.binary_dilation(near.reshape(shape), iterations=4).ravel()
        p = np.stack([x, y, 0.*x], 1)
        high, tint = np.full(len(x), -9.), np.zeros(len(x))

        def crowned(k, m):
            return self.land.groves((k+.5+.7*(wood.dice(k, m, 7)-.5))*cell, (m+.5+.7*(wood.dice(k, m, 8)-.5))*cell) > .12+.5*wood.dice(k, m, 10)

        # One crown by itself is a tree without a trunk, so only woods have them.
        k, m = np.meshgrid(np.arange(np.floor(lo[0]/cell)-3, np.ceil(hi[0]/cell)+3).astype(int),
                           np.arange(np.floor(lo[1]/cell)-3, np.ceil(hi[1]/cell)+3).astype(int), indexing='ij')
        some = crowned(k.ravel(), m.ravel()).reshape(k.shape)
        some &= ndimage.uniform_filter(some.astype(float), 3)*9. > 4.5
        k0, m0 = k[0, 0], m[0, 0]
        edge = some & ~ndimage.binary_erosion(some, np.ones((3, 3)))
        a, b = k[edge], m[edge]
        px, py = (a+.5+.7*(wood.dice(a, b, 7)-.5))*cell, (b+.5+.7*(wood.dice(a, b, 8)-.5))*cell
        kinds = wood.choose({'oak': .34, 'ash': .26, 'elm': .12, 'ash-young': .10, 'birch': .08, 'thorn': .10}, wood.dice(a, b, 13))
        # and bushes before them, on the side of the fields
        u, v = 2.*np.pi*wood.dice(a, b, 14), 3.+3.5*wood.dice(a, b, 15)
        bush = wood.choose({'hazel': .4, 'thorn': .3, 'sloe': .3}, wood.dice(a, b, 16))
        self.brims = [np.concatenate(q) for q in (
            (kinds, bush), (px, px+v*np.cos(u)), (py, py+v*np.sin(u)),
            (.80+.45*wood.dice(a, b, 17), .75+.45*wood.dice(a, b, 18)), (2.*np.pi*wood.dice(a, b, 19), u), (0.*px-.12, 0.*px-.12))]
        print('trees round the far woods', len(self.brims[0]))
        some = some & ~edge
        # The crown of a tree in each square: the tallest one is seen.
        i, j = np.floor(x/cell).astype(int), np.floor(y/cell).astype(int)
        for u in (-1, 0, 1):
            for v in (-1, 0, 1):
                k, m = i+u, j+v
                cx, cy = (k+.5+.7*(wood.dice(k, m, 7)-.5))*cell, (m+.5+.7*(wood.dice(k, m, 8)-.5))*cell
                stands = near.copy()
                stands[near] = some[k[near]-k0, m[near]-m0]
                r = cell*(.55+.42*wood.dice(k, m, 9))
                far = np.hypot(x-cx, y-cy)/r
                top = (7.+7.*wood.dice(k, m, 11))*np.sqrt(np.clip(1.-far**2.6, 0., 1.))+1.2*(noise(p, 2.6, 151)-.5)
                own = stands & (far < 1.) & (top > high)
                high[own], tint[own] = top[own], wood.dice(k, m, 12)[own]
        wooded = 1.*(high > 0.)
        ground = np.zeros(len(x))
        ground[near] = self.land.height(x[near], y[near])
        z = ground+np.where(wooded > 0., high, -1.5)
        dx, dy = np.gradient(z.reshape(shape), step)
        n = kit.unit(np.stack([-dx.ravel(), -dy.ravel(), np.ones(len(x))], 1))
        tone = np.array([.040, .052, .020])*np.exp(.9*(tint-.5)+.6*(noise(p, 70., 153)-.5))[:, None]
        ids = np.arange(len(x)).reshape(shape)
        a, b, c, d = ids[:-1, :-1].ravel(), ids[1:, :-1].ravel(), ids[1:, 1:].ravel(), ids[:-1, 1:].ravel()
        on = wooded[np.stack([a, b, c, d])].max(0) > .02
        f = np.concatenate([np.stack([a, b, c], 1)[on], np.stack([a, c, d], 1)[on]])
        q, f = np.unique(f, return_inverse=True)
        mesh = kit.Mesh()
        mesh.add(np.stack([x, y, z], 1)[q], n[q], p[q, :2], tone[q], 'ground', f.reshape(-1, 3), 1., 1.)
        return mesh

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

    def settled(self):
        stamford.build(self)

    def loose(self):
        """Loose stones, roots, heather and short turf."""
        for name, rows in lane.loose(self.land).items():
            self.prototype(name, lambda: lane.piece(name)).extend(rows.tolist())

    def growth(self):
        self.grown = wood.grow(self.land)
        for name, rows in wood.sward(self.land).items():
            self.borrow(name).extend(rows.tolist())
        self.leaves(wood.fallen(self.land))
        wide.grow(self, *self.room.box(8.))

    def trees(self):
        kinds, x, y, scale, turn, lift = (np.concatenate(q) for q in zip(self.grown, self.brims))
        z = self.land.height(x, y)+lift
        rows = [dict(species=str(k), root=[round(float(a), 3), round(float(b), 3), round(float(c), 3)],
                     angle=round(float(t), 3), scale=round(float(s), 3))
                for k, a, b, c, t, s in zip(kinds, x, y, z, turn, scale)]
        return wood.sized(rows)

    def site(self):
        self.level()
        boxes = np.concatenate([wood.stops(self.land, self.grown, closed=(9., way.LENGTH-9.)), stamford.stops(self)])
        lo, hi = self.room.box(8.)
        nx, ny = (np.round((hi-lo)/PITCH)+1).astype(int)
        y, x = np.meshgrid(lo[1]+np.arange(ny)*PITCH, lo[0]+np.arange(nx)*PITCH, indexing='ij')
        z = self.land.height(x, y)
        d, s = way.ROAD.near(x, y)
        on = (abs(s-way.BRIDGE) < bridge.HALF+.3) & (abs(d) < 3.)
        z[on] = self.land.deck
        z = stamford.carried(self, x, y, z)
        trees = self.trees()
        self.planted(trees)
        drowned = shores.drowned(self.land)
        gaps.close(self, lo, PITCH, z, boxes, np.asarray(drowned, float).reshape(-1, 4), trees)
        site = dict(place='way', stands=np.round(self.stands, 3).tolist(), lower=lo.tolist(), pitch=PITCH, shape=[int(nx), int(ny)],
                    height_mm=np.rint(1000.*z).astype(int).ravel().tolist(), barriers=np.round(boxes, 3).tolist(),
                    waters=shores.basins(self.land, lo, hi), deep=np.round(drowned, 3).tolist(),
                    **stamford.living(self), plants=trees, patches={k: np.round(np.array(v, float), 4).tolist()
                                           for k, v in sorted(self.patches.items())})
        at, d = way.ROAD.at(62.)
        return site, dict(eye=[*np.round(at, 3).tolist(), float(self.land.height(*at))+1.6],
                          aim=[*np.round(at+12.*d, 3).tolist(), float(self.land.height(*at))+1.4])

    def planted(self, trees):
        folder = self.folder/'trees'
        folder.mkdir(exist_ok=True)
        for name in sorted({t['species'] for t in trees}):
            there, here = city_build.VILLAGE.parent/'trees', folder/f'{name}.treegen'
            if here.exists():
                continue
            # A tree that was made for an earlier road is taken from there.
            made = [q for q in self.folder.parent.glob(f'way*/trees/{name}.treegen') if q.parent != folder]
            if made:
                shutil.copy(max(made, key=lambda q: q.stat().st_mtime_ns), here)
                continue
            if name == 'bracken-dry':
                turned(folder/'bracken.treegen', here)
            elif name in wood.MIRRORED:
                mirrored(there/f'{wood.MIRRORED[name][0]}.treegen', here, *wood.MIRRORED[name][1:])
            else:
                shutil.copy(there/f'{name}.treegen', folder)


def turned(old, new):
    """The same plant after the first cold nights: its leaves are brown, some of
    them still half green."""
    b = bytearray(old.read_bytes())
    end = 8+int.from_bytes(b[4:8], 'little')
    at = end
    for m in json.loads(b[8:end])['materials']:
        for k, t in enumerate(m['maps']):
            n = t['width']*t['height']
            if m['name'] == 'leaf' and k == 0:
                rgba = np.frombuffer(b, 'u1', 4*n, at).reshape(-1, 4)
                rgb = rgba[:, :3].astype(float)
                light = rgb@[.3, .6, .1]
                light = light/np.average(light, weights=rgba[:, 3]+1e-3)
                u, v = np.arange(n) % t['width'], np.arange(n)//t['width']
                brown = np.clip(.86+.5*(noise(np.stack([u, v, 0*u], 1), 70., 77)-.5), 0., 1.)[:, None]
                rgba[:, :3] = np.clip(rgb*(1.-brown)+brown*light[:, None]*[146., 97., 52.], 0, 255).astype('u1')
            at += 4*n
    new.write_bytes(b)


def mirrored(old, new, wide, high, deep):
    """Another tree out of one: its mirror image, wider and lower."""
    b = bytearray(old.read_bytes())
    end = 8+int.from_bytes(b[4:8], 'little')
    head = json.loads(b[8:end])
    at = end+sum(4*t['width']*t['height'] for m in head['materials'] for t in m['maps'])
    size, low, top = np.array([-wide, high, deep], 'f4'), np.inf, -np.inf
    for part in head['levels'][0]['parts']:
        n, i = part['n'], part['i']
        p, normal = (np.frombuffer(b, '<f4', 3*n, at+12*n*k).reshape(-1, 3) for k in (0, 1))
        p *= size
        normal /= size
        normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
        # seen in a mirror the corners go round the other way
        f = np.frombuffer(b, '<u4', i, at+48*n).reshape(-1, 3)
        f[:, 1:] = f[:, :0:-1].copy()
        low, top = min(low, p[:, 1].min()), max(top, p[:, 1].max())
        at += 48*n+4*i
    head['height'] = float(top)-float(low)
    text = json.dumps(head).encode()
    new.write_bytes(b[:4]+len(text).to_bytes(4, 'little')+text+b[end:])


def main():
    clock = time.time()
    scene = Way(sys.argv[1] if len(sys.argv) > 1 else 'out/way')
    for step in ('earth', 'water', 'crossing', 'built', 'settled', 'loose', 'growth'):
        getattr(scene, step)()
        print(f'{step:10} {time.time()-clock:6.1f} s', sum(len(p[1][1]) for p in scene.parts), flush=True)
    scene.write()
    maps = [k for name, k in kit.KIND.items() if name not in ('plain', 'blades')]
    charts.check(scene.parts, maps, lambda at: abs(way.ROAD.near(*at.T)[0]) < 9.)
    charts.check([(name, mesh.arrays()) for name, mesh in scene.stock.items()], maps)
    lane.annex(scene.lanes[0], scene.tones, scene.folder, VILLAGE_FIELD)
    print(f'done {time.time()-clock:.1f} s')
    return scene


if __name__ == '__main__':
    main()
