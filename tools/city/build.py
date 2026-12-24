"""Build York for the game: out/york/york.json with its payload and maps.

    python tools/city/build.py [FOLDER]

Everything is made here from numbers. The materials are the village's own
maps, copied by name, so that both places are made of the same stuff."""
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import church  # noqa: E402
import gate  # noqa: E402
import ground as land  # noqa: E402
import house  # noqa: E402
import kit  # noqa: E402
import market  # noqa: E402
import people  # noqa: E402
import plan  # noqa: E402
import stone  # noqa: E402
import street  # noqa: E402
from kit import UP  # noqa: E402

# The prepared village lends its maps, trees and sky.
VILLAGE = Path(sys.argv[2] if len(sys.argv) > 2 else 'out/holding/village')
TREES = {'elm-young': 1., 'elder': 1., 'thorn-open': 1.}


class City:
    def __init__(self, folder, seed=1368):
        self.folder, self.seed = Path(folder), seed
        self.rng = np.random.default_rng(seed)
        self.parts, self.patches, self.stock = [], {}, {}
        self.taken, self.footprints = [], []
        # what people come for: doors, shop boards, stalls and carts
        self.doors, self.counters, self.stalls, self.carts = [], [], [], []
        self.ground = land.Ground(self.rng)

    def own(self, *words):
        """Random numbers that stay the same when something else changes."""
        return np.random.default_rng([self.seed]+[sum(map(ord, str(w))) for w in words])

    def part(self, name, mesh):
        if mesh.count:
            self.parts.append((name, mesh.arrays()))

    def beside(self, name, mesh):
        """What nobody can come near. The game asks only the other parts
        what a hand, a blade or the lens meets."""
        self.stock[name] = mesh
        self.patches[name] = [[0., 0., 0., 0., 1., 0., 0.]]

    def prototype(self, name, make):
        if name not in self.stock:
            self.stock[name] = make()
            self.patches[name] = []
        return self.patches[name]

    def put(self, name, make, at, along=(1., 0.), scale=1., lift=0., tilt=True, half=None):
        """Set one of a kind of thing on the ground."""
        x, y = at[:2]
        z = float(self.ground.height(x, y)) if len(at) < 3 else at[2]
        dx, dy = self.ground.slope(x, y) if tilt else (0., 0.)
        yaw = float(np.arctan2(along[1], along[0]))
        self.prototype(name, make).append([x, y, z+lift, yaw, scale, float(dx), float(dy)])
        if half is not None:
            self.taken.append(land.rectangle(at, along, half))

    def roofed(self, tiles, origin, along, old=.25):
        """Lay the tile strips of a roof. Strips are shared by the whole city."""
        a = np.asarray(along, float)[:2]
        a = a/np.hypot(*a)
        turn = np.arctan2(a[1], a[0])
        rng = self.own('tiles', *np.round(origin, 1))
        age, wear = (('old', .42), ('red', .14), ('brown', .30))[int(rng.choice(3, p=[.35, .35, .3]))]
        for count, courses, x, y, z, yaw in tiles:
            kinds = 2 if count == 6 else 1
            v = int(rng.integers(kinds))
            name = f'Tiles {age} {count} by {courses} {v}'
            rows = self.prototype(name, lambda: house.tiling(count, courses, self.own(name), wear, age == 'brown'))
            p = np.asarray(origin, float)+[a[0]*x-a[1]*y, a[1]*x+a[0]*y, z]
            rows.append([*p, turn+yaw, 1., 0., 0.])

    def stand(self, h, origin, along, mesh):
        mesh.join(h.mesh.placed(origin, along))
        self.roofed(h.tiles, origin, along)

    # streets

    def rows(self):
        for name, line, side, trim, how in plan.ROWS:
            rng = self.own(name)
            line = np.array(line, float)
            if side == 'L':
                line, trim = line[::-1], trim[::-1]
            mesh = kit.Mesh()
            legs = np.linalg.norm(np.diff(line, axis=0), axis=1)
            for i, (a, b) in enumerate(zip(line[:-1], line[1:])):
                d = (b-a)/legs[i]
                start = trim[0] if i == 0 else 0.
                stop = legs[i]-(trim[1] if i == len(legs)-1 else 0.)
                room = stop-start
                if room < 2.2:
                    continue
                n = max(1, int(round(room/rng.uniform(5.6, 6.9))))
                wide = np.full(n, room/n)
                if n > 1:
                    wide *= 1.+rng.uniform(-.22, .22, n)
                    wide *= room/wide.sum()
                s = start
                for k, w in enumerate(wide):
                    ends = (i == 0 and k == 0, i == len(legs)-1 and k == n-1)
                    self.house(mesh, a+d*s, d, w, rng, ends, how)
                    s += w
            self.part(name, mesh)

    def house(self, mesh, at, d, wide, rng, sides, how):
        back = np.array([-d[1], d[0]])
        mid = at+d*.5*wide-back*.4
        z = float(self.ground.height(*mid))-.16
        coat = rng.choice(['white', 'buff', 'daub', 'ochre', 'rose'], p=[.46, .26, .17, .08, .03])
        storeys = 3 if rng.random() < how.get('three', .12) and wide > 4.2 else 2
        courses = int(rng.choice([50, 56, 62], p=[.34, .42, .24]))
        near = float(self.ground.away(*(mid+back*.4))) < 1.5
        h = house.House(wide, rng, storeys, courses, coat, jetty=how.get('jetty', rng.uniform(.4, .56)),
                        ground=rng.uniform(2.4, 2.62), upper=rng.uniform(2.2, 2.45),
                        brace=rng.choice(['down', 'both', 'up'], p=[.6, .25, .15]),
                        every=rng.uniform(.52, .68), shops=.55, trade=how.get('trade', True), fine=near,
                        stone_foot=storeys == 2 and rng.random() < .07, louvre=rng.random() < .3,
                        sides=sides)
        self.stand(h, (*at, z), d, mesh)
        c = at+d*.5*wide+back*.5*h.deep
        self.footprints.append((*c, d[0], d[1], .5*wide, .5*h.deep))
        self.fronts(h, at, d)

    def fronts(self, h, at, d):
        """Note the doors of a house and what its boards take of the street."""
        out = np.array([d[1], -d[0]])
        self.doors += [(at+d*s, out) for s in h.doors]
        for a, b, deep in h.boards:
            c = at+d*.5*(a+b)+out*.5*deep
            self.taken.append(land.rectangle(c, d, (.5*(b-a), .5*deep)))
            self.counters.append((c+out*.5*deep, out))

    def lady_row(self):
        """Lady Row of 1316: eleven bays, two storeys, jettied to the street."""
        rng = self.own('Lady Row')
        line = np.array(plan.LADY_ROW)[::-1]
        mesh = kit.Mesh()
        legs = np.linalg.norm(np.diff(line, axis=0), axis=1)
        bays = np.maximum(1, np.round(legs/legs.sum()*11.)).astype(int)
        for i, (a, b) in enumerate(zip(line[:-1], line[1:])):
            d = (b-a)/legs[i]
            back = np.array([-d[1], d[0]])
            n, w = bays[i], legs[i]
            post = np.linspace(.11, w-.11, n+1)
            low, high = [], []
            for l, r in zip(post[:-1], post[1:]):
                l, r = l+.12, r-.12
                low.append(dict(type='door', a=l+.03, b=l+.93, lo=0., hi=1.9))
                low.append(dict(type='shop', a=l+1.08, b=r-.04, lo=.84, hi=1.95, open=rng.random() < .6))
                m = .5*(l+r)
                high.append(dict(type='window', a=m-.5, b=m+.5, lo=.82, hi=1.7,
                                 shut=rng.choice(['closed', 'inside', 'open'])))
            h = house.House(w, rng, 2, 56, 'white', .48, 2.35, 2.25, n, 'both', .66,
                            sides=(i == 0, i == len(legs)-1), parts=[low, high])
            z = float(self.ground.height(*(a+d*.5*w-back*.4)))-.12
            self.stand(h, (*a, z), d, mesh)
            self.footprints.append((*(a+d*.5*w+back*.5*h.deep), d[0], d[1], .5*w, .5*h.deep))
            self.fronts(h, a, d)
        self.part('Lady Row', mesh)

    def churches(self):
        rng = self.own('churches')
        made = (('Holy Trinity Goodramgate', church.holy_trinity(rng), plan.TRINITY, (22.5, 3.6, 8.6)),
                ('Saint Sampson', church.parish(rng, 25., 7.4, 3.8), plan.SAMPSON, (25., 4.2, 8.)),
                ('Christ Church', church.parish(rng, 21., 6.8, 3.4), plan.CHRIST, (21., 4., 7.4)),
                ('Saint Maurice', church.parish(rng, 17., 6., 0.), plan.MAURICE, (17., 3.6, 3.6)))
        for name, c, where, (long, left, right) in made:
            d = np.array(where['along'])/np.hypot(*where['along'])
            b = np.array([-d[1], d[0]])
            o = np.array(where['west'])
            z = float(np.max(self.ground.height(*(o+d*np.linspace(0., long, 9)[:, None]).T)))+.05
            mesh = c.mesh.placed((*o, z), d)
            self.roofed(c.tiles, (*o, z), d)
            self.part(name, mesh)
            mid = o+d*.5*long+b*.5*(left-right)
            self.taken.append(land.rectangle(mid, d, (.5*long+.35, .5*(left+right)+.1)))
            self.footprints.append((*mid, d[0], d[1], .5*long, .5*(left+right)))
        c = church.minster(self.own('Minster'))
        self.beside('Minster', c.mesh.placed((*plan.MINSTER, 2.), (1., 0.)))
        self.footprints.append((plan.MINSTER[0], plan.MINSTER[1], 1., 0., 86., 22.))
        self.footprints.append((plan.MINSTER[0], plan.MINSTER[1]+14., 1., 0., 32., 56.))

    def walls(self):
        rng = self.own('Monk Bar')
        mesh = kit.Mesh()
        gate.tower(mesh, rng)
        gate.passage(mesh, rng)
        gate.barbican(mesh, rng)
        gate.ends(mesh, rng)
        self.part('Monk Bar', mesh.placed((0., 0., 0.), plan.ALONG))
        mesh = kit.Mesh()
        gate.curtain(mesh, rng, plan.WALL_NW, plan.OUT)
        gate.curtain(mesh, rng, plan.WALL_SE, plan.OUT)
        self.part('City wall', mesh)
        # low walls hold the bank back from the road inside the bar
        mesh = kit.Mesh()
        for a, b in (((-4.6, -4.4), (-7.2, -9.2)), ((-7.2, -9.2), (-9.6, -13.4)),
                     ((9.4, -13.6), (7.2, -9.2)), ((7.2, -9.2), (4.6, -4.4))):
            self.garth(mesh, plan.bar(*a), plan.bar(*b), 1.15, rng, .42)
        self.part('Bank walls', mesh)

    def garth(self, mesh, a, b, high, rng, thick=.4, tone=stone.LIME*.92):
        """A free wall on sloping ground, in steps."""
        a, b = np.array(a, float), np.array(b, float)
        long = np.linalg.norm(b-a)
        d = (b-a)/long
        n = max(1, int(round(long/3.)))
        out = np.array([d[1], -d[0], 0.])
        for i in range(n):
            p, q = a+d*long*i/n, a+d*long*(i+1)/n
            z = float(np.mean(self.ground.height([p[0], q[0]], [p[1], q[1]])))
            p3, q3 = np.array([*p, z]), np.array([*q, z])
            d3 = np.append(d, 0.)
            stone.wall(mesh, p3+out*.5*thick, d3, out, long/n, high, rng, start=-.6, tone=tone,
                       course=(.16, .26), block=(.22, .5), spread=.1)
            stone.wall(mesh, q3-out*.5*thick, -d3, -out, long/n, high, rng, start=-.6, tone=tone,
                       course=(.16, .26), block=(.22, .5), spread=.1)
            for e, s in ((p3, -1.), (q3, 1.)):
                stone.wall(mesh, e-out*s*.5*thick*-1., -out*s*1. if s > 0 else -out, d3*s, thick, high,
                           rng, start=-.6, tone=tone, course=(.2, .3), block=(.25, .42))
            stone.coping(mesh, p3+UP*high, q3+UP*high, thick+.12, .11, rng, tone)

    def precincts(self):
        """The Minster close wall with its gate, and the churchyards."""
        rng = self.own('close')
        mesh = kit.Mesh()
        a, b = np.array(plan.WEST_2[-1]), np.array(plan.WEST_3[0])
        d = (b-a)/np.linalg.norm(b-a)
        long = np.linalg.norm(b-a)
        out = np.array([d[1], -d[0], 0.])
        if out[:2]@np.array([1., -.6]) < 0.:
            out = -out
        z = float(self.ground.height(*(.5*(a+b))))
        flip = np.dot(np.cross(np.append(d, 0.), UP), out) < 0.
        a3, b3 = (np.array([*b, z]), np.array([*a, z])) if flip else (np.array([*a, z]), np.array([*b, z]))
        d3 = (b3-a3)/long
        way = stone.Opening(.5*long, -.3, 1.55, 1.75, 1.5, .4, .7)
        side = stone.Opening(.5*long+2.9, -.3, .5, 1.45, 1.4, .24, .7)
        high = 3.66
        stone.pierced(mesh, a3+out*.4, d3, out, long, high+1.2, rng, [way, side], 2, start=-.6,
                      top=lambda s: np.where(abs(s-.5*long) < 4.2, high+1.2, high))
        stone.wall(mesh, b3-out*.4, -d3, -out, long, high+1.2, rng, start=-.6,
                   top=lambda s: np.where(abs(s-.5*long) < 4.2, high+1.2, high))
        for s0, s1, h in ((0., .5*long-4.2, high), (.5*long-4.2, .5*long+4.2, high+1.2),
                          (.5*long+4.2, long, high)):
            stone.coping(mesh, a3+d3*s0+UP*h, a3+d3*s1+UP*h, .95, .14, rng)
        face = _face(mesh, rng, a3+out*.05, d3, out, long)
        face.planks(.5*long-1.55, .5*long-.02, .05, 3.7, -.3, .05)
        face.planks(.5*long+.02, .5*long+1.55, .05, 3.7, -.3, .05)
        face.planks(.5*long+2.4, .5*long+3.4, .05, 2.2, -.3, .05)
        for s0 in (.5*long-1.45, .5*long+.12):
            for h in (.5, 1.4, 2.3):
                kit.boxes(mesh, [a3+out*-.215+d3*(s0+.66)+UP*h], [.66, .006, .035], street.IRON, rng,
                          np.stack([d3, out, UP], 1), .003, 'iron', .6)
        self.part('Close gate', mesh)
        mesh = kit.Mesh()
        self.garth(mesh, plan.WEST_3[0], (-104., -76.), high, rng, .8)
        self.garth(mesh, (-104., -76.), (-138., -92.), high, rng, .8)
        self.part('Close wall', mesh)
        mesh = kit.Mesh()
        yard = np.array(plan.TRINITY_YARD)
        for p, q in zip(yard[1:-1], yard[2:]):
            self.garth(mesh, p, q, 1.35, rng)
        self.garth(mesh, yard[-1], (-101.5, -223.4), 1.8, rng)
        for p, q in (((-169.6, -315.), (-172.4, -311.8)), ((-169.6, -315.), (-157.4, -326.6)),
                     ((-202.6, -340.1), (-195.4, -339.1)), ((20.5, 42.), (36.5, 55.8))):
            self.garth(mesh, p, q, 1.5, rng)
        self.part('Churchyard walls', mesh)

    def market(self):
        """The open place with its cross, and the boards along its sides."""
        rng = self.own('market')
        mesh = kit.Mesh()
        c = np.array(plan.CROSS)
        tone = stone.LIME*.72
        z = float(self.ground.height(*c))
        o = np.array([*c, z])
        for i, r in enumerate((1.75, 1.35, .95)):
            gate.drum(mesh, o, r, -.35 if i == 0 else i*.22-.02, .22*(i+1), rng, blocks=16-2*i, course=.6,
                      thick=.6, tone=tone)
        kit.boxes(mesh, [o+UP*.98], [.34, .34, .32], tone, rng, bevel=.05)
        kit.beams(mesh, [o+UP*1.28], [o+UP*4.1], .27, .27, tone, rng, up=[.6, .8, 0.], cuts=4,
                  edge=.06, wander=.001, kind='ashlar', taper=.72)
        kit.boxes(mesh, [o+UP*4.17], [.19, .19, .07], tone, rng, bevel=.03)
        kit.boxes(mesh, [o+UP*4.62, o+UP*4.68], [[.07, .06, .4], [.30, .055, .065]], tone, rng,
                  np.stack([np.append(plan.ALONG, 0.), np.append(plan.OUT, 0.), UP], 1), .02)
        self.part('Market cross', mesh)
        self.taken.append([tuple(c+1.8*np.array([np.cos(a), np.sin(a)])) for a in np.arange(12)*np.pi/6])
        turn = {'u': plan.FIELD_U, '-u': -plan.FIELD_U, 'v': plan.FIELD_V, '-v': -plan.FIELD_V}
        for i, (goods, u, v, side) in enumerate(plan.STALLS):
            out = turn[side]
            at, along = np.array(plan.field(u, v)), np.array([-out[1], out[0]])
            name = f"Stall {goods} {sum(q[0] == goods for q in plan.STALLS[:i]) % 2}"
            self.put(name, lambda: market.stall(goods, self.own(name)), at, along, tilt=False, half=plan.STALL)
            self.stalls.append((goods, at, out))
        for (u, v), way in plan.CARTS:
            along = way[0]*plan.FIELD_U+way[1]*plan.FIELD_V
            at = np.array(plan.field(u, v))
            self.put('Cart', lambda: street.cart(self.own('cart')), at, along)
            # The shafts reach further than the bed.
            along = along/np.hypot(*along)
            self.taken.append(land.rectangle(at+along*.85, along, (2.2, .85)))
            self.carts.append((at, along))
        self.pen(*plan.PEN)

    def pen(self, at, half):
        """Hurdles round a square of straw, where piglets were sold."""
        rng = self.own('pen')
        at = np.array(plan.field(*at))
        for d, e, h, w in ((plan.FIELD_U, plan.FIELD_V, *half), (plan.FIELD_V, plan.FIELD_U, *half[::-1])):
            n = max(1, int(round(2*h/1.8)))
            for side in (-1., 1.):
                for i in range(n):
                    k = int(rng.integers(2))
                    self.put(f'Hurdle {k}', lambda k=k: street.hurdle(self.own('hurdle', k)),
                             at+e*side*w+d*(2*i+1-n)*h/n, d, 2*h/n/1.85)
        self.taken.append(land.rectangle(at, plan.FIELD_U, (half[0]+.06, half[1]+.06)))

    def well(self):
        """A well with its rope and windlass where College Street begins."""
        at = np.array(plan.WELL)
        self.put('Well', lambda: market.well(self.own('well')), at, (.83, .56), tilt=False)
        self.taken.append([tuple(at+.92*np.array([np.cos(a), np.sin(a)])) for a in np.arange(12)*np.pi/6])

    def closings(self):
        """Carts and hurdles that shut the side streets."""
        rng = self.own('closings')
        for i, (mid, d, wide) in enumerate(plan.CLOSED):
            mid, d = np.array(mid, float), np.array(d, float)/np.hypot(*d)
            if wide > 5.:
                self.put('Cart', lambda: street.cart(self.own('cart')), mid+d*.3, d, half=(1.9, .85))
                left = np.array([-.5*wide+.8, .5*wide-.75])
            else:
                left = np.linspace(-.5*wide+.9, .5*wide-.9, max(1, int(np.ceil(wide/1.85))))
            for s in left:
                k = int(rng.integers(2))
                self.put(f'Hurdle {k}', lambda k=k: street.hurdle(self.own('hurdle', k)), mid+d*s, d)
            self.taken.append(land.rectangle(mid, d, (.5*wide+.4, .3)))

    def furniture(self):
        """Casks, baskets, logs and a trough at the walls of the houses."""
        rng = self.own('furniture')
        things = [('Cask', street.cask, (.33, .33), .5), ('Basket', street.basket, (.25, .25), .8),
                  ('Logs', street.logs, (.47, .5), .6), ('Trough', street.trough, (.95, .34), .5)]
        for name, line, side, trim, how in plan.ROWS:
            if name in ('Cranes north', 'Cranes south'):
                continue
            line = np.array(line, float)
            for a, b in zip(line[:-1], line[1:]):
                long = np.linalg.norm(b-a)
                d = (b-a)/long
                out = np.array([d[1], -d[0]])*(1. if side == 'R' else -1.)
                s = rng.uniform(2., 9.)
                while s < long-1.5:
                    k = int(rng.choice(4, p=[.42, .33, .2, .05]))
                    what, make, half, gap = things[k]
                    p = a+d*s+out*(half[1]+.14)
                    i, j = self.ground.cell(*p)
                    shut = any(_inside(p, q, .45) for q in self.taken)
                    if self.ground.open[i, j] and not shut:
                        kind = f'{what} {int(rng.integers(2))}'
                        yaw = rng.uniform(-.08, .08) if k > 1 else rng.uniform(0., 6.)
                        c, t = np.cos(yaw), np.sin(yaw)
                        way = d if k > 1 else np.array([c, t])
                        self.put(kind, lambda: make(self.own(kind)), p, way,
                                 rng.uniform(.9, 1.1), half=half)
                    s += rng.uniform(7., 19.)

    def paving(self):
        """Cobbles on the streets, litter by the walls, turf on the banks."""
        rng = self.own('paving')
        g = self.ground
        period = 6
        stock = street.cobbles(period, self.own('cobbles'))
        n = int(round(1./land.STEP))
        lo = np.floor(land.LOWER).astype(int)
        cover = g.open[:(g.open.shape[0]//n)*n, :(g.open.shape[1]//n)*n]
        yard = g.yard[:cover.shape[0], :cover.shape[1]]
        shape = (cover.shape[0]//n, n, cover.shape[1]//n, n)
        part = (cover & ~yard).reshape(shape).mean((1, 3))
        green = yard.reshape(shape).mean((1, 3))
        i, j = np.where(part > .01)
        x, y = i+lo[0]+.5, j+lo[1]+.5
        _, side = g.wall_side(x, y)
        keep = side < 21.+rng.normal(0., 1.6, len(x))
        z = .25*(g.height(x-.4, y)+g.height(x+.4, y)+g.height(x, y-.4)+g.height(x, y+.4))
        dx, dy = g.slope(x, y, .4)
        z -= g.bury(x, y)
        for k in np.where(keep)[0]:
            key = int(x[k]-.5) % period, int(y[k]-.5) % period
            name = f'Cobbles {key[0]} {key[1]}'
            self.prototype(name, lambda key=key: stock[key]).append(
                [x[k], y[k], z[k], 0., 1., dx[k], dy[k]])
        for k in np.where(rng.random(len(x)) < np.where(part[i, j] < .99, .42, .13))[0]:
            name = f'Litter {int(rng.integers(4))}'
            self.prototype(name, lambda name=name: street.litter(self.own(name))).append(
                [x[k], y[k], z[k]+.006, rng.uniform(0., 6.28), 1., dx[k], dy[k]])
        # turf: the churchyard, the banks near the bar and the road side
        gx, gy = np.meshgrid(np.arange(-80., 72.)+.5, np.arange(-70., 92.)+.5, indexing='ij')
        gx, gy = gx.ravel(), gy.ravel()
        _, side = g.wall_side(gx, gy)
        near = g.away(gx, gy)
        on = (side > -12.8) & (abs(side) > .9) & (near > .35) & (near < 58.) & (side < 60.)
        p = np.stack([gx, gy], 1)
        inside = (abs(p@plan.ALONG) < 4.9) & (p@plan.OUT > -5.) & (p@plan.OUT < 18.)
        on &= ~inside
        i, j = np.where(green > .3)
        gx = np.concatenate([gx[on], i+lo[0]+.5])
        gy = np.concatenate([gy[on], j+lo[1]+.5])
        tx, ty = np.array(plan.TRINITY['west']), np.array(plan.TRINITY['along'])
        q = np.stack([gx, gy], 1)-tx
        e = ty/np.hypot(*ty)
        u, v = q@e, q@np.array([-e[1], e[0]])
        nave = (u > .4) & (u < 22.) & (v > -8.) & (v < 2.7)
        gx, gy = gx[~nave], gy[~nave]
        z = g.height(gx, gy)
        dx, dy = g.slope(gx, gy, .45)
        for k in range(len(gx)):
            if np.hypot(dx[k], dy[k]) > 1.7:
                continue
            name = f'Turf {int(rng.integers(5))}'
            high = .07+.03*(sum(map(ord, name)) % 3)
            self.prototype(name, lambda name=name, high=high: street.turf(self.own(name), 1500, high)).append(
                [gx[k], gy[k], z[k], rng.uniform(0., 6.28), 1.02, dx[k], dy[k]])

    def plain(self, k):
        """One of the houses that are only seen over the roofs of others."""
        rng = self.own('plain', k)
        wide = rng.uniform(5., 8.6)
        h = house.House(wide, rng, 2, int(rng.choice([44, 50, 56])),
                        str(rng.choice(['white', 'buff', 'daub', 'ochre'], p=[.4, .28, .24, .08])),
                        jetty=0. if rng.random() < .5 else .4, fine=False, trade=False,
                        louvre=rng.random() < .25)
        wear = .42 if rng.random() < .5 else .14
        for count, courses, x, y, z, yaw in h.tiles:
            strip = self.stock.get(f"Tiles {'old' if wear > .3 else 'red'} {count} by {courses} 0")
            strip = strip or house.tiling(count, courses, rng, wear)
            h.mesh.join(strip.placed((x, y, z), (np.cos(yaw), np.sin(yaw))))
        self.prototype(f'House {k:02}', lambda: h.mesh)
        return wide, h.deep

    def beyond(self):
        """The rest of the city as roofs, in rows like the streets we know."""
        rng = self.own('beyond')
        kinds = [self.plain(k) for k in range(30)]
        d = np.array([.70, .714])
        b = np.array([-d[1], d[0]])
        spots = np.array([f[:2] for f in self.footprints])
        reach = np.array([max(f[4], f[5]) for f in self.footprints])
        made = 0

        def bend(s, q):
            """How far a street strays from its straight line, and its turn."""
            return (9.*np.sin(s/61.+.013*q)+4.*np.sin(s/23.+.021*q+1.),
                    9./61.*np.cos(s/61.+.013*q)+4./23.*np.cos(s/23.+.021*q+1.))

        # Two rows look at each other over a street, with yards behind them.
        lines, q = [], -350.
        while q < 350.:
            wide, yard = rng.uniform(8.8, 11.), rng.uniform(15., 24.)
            lines += [(q, 1.), (q+wide, -1.)]
            q += wide+yard
        for across, front in lines:
            s = -420.+rng.uniform(0., 8.)
            while s < 420.:
                kind = int(rng.integers(len(kinds)))
                w, deep = kinds[kind]
                off, turn = bend(s+.5*w, across)
                c = np.array([-150., -190.])+d*(s+.5*w)+b*(across+off)
                s += w/np.hypot(1., turn)+.12+(rng.uniform(1., 11.) if rng.random() < .2 else 0.)
                _, side = self.ground.wall_side(*c)
                if side > -17. or c[0] < -440. or c[1] < -520.:
                    continue
                if self.ground.away(*c) < 7.2 or rng.random() < .07:
                    continue
                gap = np.linalg.norm(spots-c, axis=1)-reach
                if gap.min() < 2.4:
                    continue
                if -330. < c[0] < -128. and -112. < c[1] < 30.:
                    continue
                way = (d+b*turn)/np.hypot(1., turn)*-front
                z = float(self.ground.height(*c))-.2
                o = c-way*.5*w-np.array([-way[1], way[0]])*.5*deep
                self.patches[f'House {kind:02}'].append([*o, z, float(np.arctan2(way[1], way[0])), 1., 0., 0.])
                made += 1
        print('houses beyond', made)
        # towers of other parish churches, seen over the roofs
        mesh = kit.Mesh()
        for k, (x, y, a, tower) in enumerate(((-38., -218., (.76, .65), 0.), (-300., -300., (.9, .4), 15.),
                                              (-120., -400., (.8, .6), 17.), (30., -120., (.8, -.6), 0.),
                                              (-58., -330., (.75, .66), 14.), (-215., -112., (1., .05), 13.))):
            c = church.parish(self.own('church', k), 20.+k, 6.6, 3.4, tower, far=True)
            z = float(self.ground.height(x, y))
            mesh.join(c.mesh.placed((x, y, z), a))
            self.roofed(c.tiles, (x, y, z), a)
        self.beside('Churches beyond', mesh)

    def trees(self):
        rng = self.own('trees')
        spots = []
        fixed = [('elm-young', -131., -181.), ('elder', -112., -174.), ('thorn-open', -132., -203.),
                 ('elm-young', 13., 62.), ('elder', 24., 50.), ('elm-young', -24., 38.), ('thorn-open', 40., -8.),
                 ('elder', 32., 2.), ('elm-young', 74., 48.), ('elm-young', 90., 74.), ('thorn-open', 47., 82.),
                 ('elm-young', -122., -100.), ('elm-young', -112., -118.), ('elder', -101., -104.)]
        for name, x, y in fixed:
            spots.append((name, x, y))
        boxes = np.array([(f[0], f[1], max(f[4], f[5])) for f in self.footprints])
        while len(spots) < 44:
            x, y = rng.uniform(-300., 40.), rng.uniform(-420., 0.)
            if self.ground.away(x, y) < 9. or self.ground.wall_side(x, y)[1] > -20.:
                continue
            if (np.hypot(boxes[:, 0]-x, boxes[:, 1]-y)-boxes[:, 2]).min() < 1.5:
                continue
            spots.append((str(rng.choice(['elm-young', 'elder'])), x, y))
        return [dict(species=n, root=[round(float(x), 3), round(float(y), 3),
                                      round(float(self.ground.height(x, y))-.05, 3)],
                     angle=round(float(rng.uniform(-3.1, 3.1)), 3), scale=round(float(rng.uniform(.8, 1.15)), 3))
                for n, x, y in spots]

    def write(self):
        folder = self.folder
        folder.mkdir(parents=True, exist_ok=True)
        table = json.loads(VILLAGE.with_suffix('.surfaces.json').read_text())['maps']
        source = np.memmap(VILLAGE.with_suffix('.maps'), '<u4', 'r')
        used = set()
        for _, (v, _) in self.parts:
            used |= set(np.unique(v[:, 12]).astype(int))
        for mesh in self.stock.values():
            used |= set(np.unique(mesh.arrays()[0][:, 12]).astype(int))
        address, mean, dull, metres, registry = {}, {}, {}, {}, {}
        cursor = 0
        with (folder/'york.maps').open('wb') as out:
            for k in sorted(used):
                name = kit.KINDS[k]
                if name == 'plain':
                    continue
                row = table[name]
                a = row['address']
                w, h = int(source[a]), int(source[a+1])
                record = np.array(source[a:a+2+3*w*h])
                cursor = (cursor+15)//16*16
                out.write(bytes(4*cursor-out.tell()))
                out.write(record.tobytes())
                address[k], metres[k] = cursor, row['metres']
                colour = record[2:2+w*h].view('u1').reshape(-1, 4)[:, :3]/255.
                mean[k] = (((colour+.055)/1.055)**2.4).mean(0)
                dull[k] = record[2+2*w*h:].view('u1').reshape(-1, 4)[:, 1].mean()/255.
                registry[name] = dict(row, address=cursor)
                cursor += len(record)
        (folder/'york.surfaces.json').write_text(json.dumps(dict(maps=registry, parts={}), indent=1))
        light, emitter = _emitter()
        jobs = self.parts+[(name, mesh.arrays()) for name, mesh in sorted(self.stock.items())]
        parts, vertices, triangles = [], 0, 0
        with (folder/'york.bin').open('wb') as out:
            for name, (v, f) in jobs:
                full = np.zeros((len(v), 16), '<f4')
                full[:, :3], full[:, 4:7], full[:, 8:11] = v[:, :3], v[:, 3:6], v[:, 6:9]
                full[:, 3], full[:, 7] = v[:, 9], .04
                full[:, 14] = -1.
                kinds = v[:, 12].astype(int)
                for k in np.unique(kinds):
                    if k not in address:
                        continue
                    ids = kinds == k
                    full[ids, 8:11] = np.clip(v[ids, 6:9]/mean[k], .001, 2.)
                    full[ids, 12:14] = v[ids, 10:12]/metres[k]
                    full[ids, 14] = address[k]
                    full[ids, 3] = np.clip(v[ids, 9]/dull[k], .05, 1.)
                    if kit.KINDS[k] == 'iron':
                        full[ids, 7] = .04
                assert np.isfinite(full).all(), name
                out.write(full.tobytes())
                parts.append(dict(name=name, triangles=len(f), role='surface'))
                vertices += len(v)
                triangles += len(f)
            out.write(emitter[0].tobytes())
            vertices += len(emitter[0])
            triangles += 2
            start = 0
            for name, (v, f) in jobs:
                out.write((f+np.uint32(start)).astype('<u4').tobytes())
                start += len(v)
            out.write((emitter[1]+np.uint32(start)).astype('<u4').tobytes())
        parts.append(dict(name='Emitter', triangles=2, role='emitter'))
        g = self.ground
        boxes = self.boxes = g.barriers(self.taken)
        people.write(self)
        steep = [k for k, v in self.patches.items() if np.abs(np.array(v, float)[:, 5:]).max(initial=0.) > 1.4]
        if steep:
            raise ValueError(f'too steep a place for {steep}')
        pitch = .25
        nx, ny = (np.round((land.UPPER-land.LOWER)/pitch)+1).astype(int)
        y, x = np.meshgrid(land.LOWER[1]+np.arange(ny)*pitch, land.LOWER[0]+np.arange(nx)*pitch,
                           indexing='ij')
        high = np.rint(1000.*(g.height(x, y)+.022-g.bury(x, y))).astype(int)
        sx, sy = plan.START
        i, j = g.cell(sx, sy)
        assert g.clear[i, j]
        eye = [sx, sy, float(g.height(sx, sy))+1.6]
        trees = self.trees()
        (folder/'trees').mkdir(exist_ok=True)
        for name in {t['species'] for t in trees}:
            if not (folder/'trees'/f'{name}.treegen').exists():
                shutil.copy(VILLAGE.parent/'trees'/f'{name}.treegen', folder/'trees')
        site = dict(place='york', lower=[float(q) for q in land.LOWER], pitch=pitch, shape=[int(nx), int(ny)],
                    height_mm=high.ravel().tolist(), barriers=np.round(boxes, 3).tolist(), plants=trees,
                    patches={k: np.round(np.array(v, float), 4).tolist()
                             for k, v in sorted(self.patches.items())})
        data = dict(version=1, eye=eye, aim=[0., 0., 6.], fov=78., light=light, vertices=vertices,
                    triangles=triangles, parts=parts, maps=True, site=site)
        (folder/'york.json').write_text(json.dumps(data))
        placed = {k: len(v) for k, v in self.patches.items()}
        print('triangles', triangles, 'vertices', vertices, 'parts', len(parts), 'copies', sum(placed.values()))
        print('triangles in sight, copies counted',
              sum(m[1][1].shape[0] for m in self.parts)+sum(self.stock[k].triangles()*n for k, n in placed.items()))


def _inside(p, polygon, margin):
    c = np.mean(polygon, 0)
    r = np.max(np.linalg.norm(np.array(polygon)-c, axis=1))
    return np.linalg.norm(p-c) < r+margin


def _face(mesh, rng, origin, u, n, length):
    """A wall face for doors in stonework."""
    class Bare:
        pass
    h = Bare()
    h.mesh, h.rng, h.ground = mesh, rng, 0.
    h.oak = lambda k: kit.paint(house.OAK*.9, rng, k, .1, .012)
    return house.Face(h, origin, u, n, length, 4.)


def _emitter():
    """The village's sky lamp, which every scene has to have."""
    head = VILLAGE.with_suffix('.json').read_text()
    data = json.JSONDecoder()
    at = head.index('"light"')
    light, _ = data.raw_decode(head, head.index('[', at))
    v, t = (int(head[head.index(k)+len(k):].split(',')[0].strip(' :')) for k in ('"vertices"', '"triangles"'))
    faces = np.memmap(VILLAGE.with_suffix('.bin'), '<u4', 'r', offset=v*64)[3*(t-2):3*t]
    first = int(faces.min())
    count = int(faces.max())-first+1
    corners = np.memmap(VILLAGE.with_suffix('.bin'), '<f4', 'r', offset=first*64, shape=(count, 16))
    return light, (np.array(corners), np.array(faces).reshape(-1, 3)-first)


def main():
    clock = time.time()
    city = City(sys.argv[1] if len(sys.argv) > 1 else 'out/york')
    for step in ('rows', 'lady_row', 'churches', 'walls', 'precincts', 'market', 'well', 'closings', 'furniture',
                 'paving', 'beyond'):
        getattr(city, step)()
        print(f'{step:10} {time.time()-clock:6.1f} s', sum(len(p[1][1]) for p in city.parts), flush=True)
    city.part('Ground | York', city.ground.mesh())
    city.write()
    print(f'done {time.time()-clock:.1f} s')
    return city


if __name__ == '__main__':
    main()
