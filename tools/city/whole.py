"""Build the whole of York: the first quarter of build.py, and round it every
street that town.py draws, the walls, the rivers and the bridges.

    python tools/city/whole.py FOLDER VILLAGE

The houses of the first quarter are each made by themselves. Those of the other
streets are copies of a stock of fronts, so that the city has room on the card.
Nobody finds the same front twice in sight."""
import sys
import time
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'way')]
import bars  # noqa: E402
import build  # noqa: E402
import church  # noqa: E402
import earth  # noqa: E402
import front  # noqa: E402
import gate  # noqa: E402
import ground as land  # noqa: E402
import house  # noqa: E402
import kit  # noqa: E402
import landmarks  # noqa: E402
import market  # noqa: E402
import plan  # noqa: E402
import plots  # noqa: E402
import quay  # noqa: E402
import roof  # noqa: E402
import shops  # noqa: E402
import signs  # noqa: E402
import spans  # noqa: E402
import stone  # noqa: E402
import street  # noqa: E402
import swims  # noqa: E402
import town  # noqa: E402
import wards  # noqa: E402
import water  # noqa: E402
import weather  # noqa: E402
from kit import UP  # noqa: E402

# How many fronts of each width the stock has: storeys, shops, whether its ends
# are seen, and how many
FRONTS = ((2, True, False, 8), (3, True, False, 6), (2, False, True, 7), (1, False, True, 4))
FENCES = (2., 1., .5)            # metres of a piece of a garden fence
FREE = 17.                  # metres from the wall in which nothing is built


class York(build.City):
    def __init__(self, folder, seed=1368):
        super().__init__(folder, seed)
        self.kinds, self.stood, self.gaps_of_copies = {}, {}, []
        self.spans, self.lithe, self.set, self.afloat = [], {}, {}, []

    # Now that its square is open on all sides Christ Church leaves room there.
    christ = dict(west=(-105.9, -306.4), along=(.77, .64)), (15., 5.2, 2.4), (15., 3.2, 5.6)

    @staticmethod
    def toe(x, y):
        """The hills beyond the lane do not reach into the city. In the south they
        begin farther away, for the city does too."""
        far = np.asarray(x, float)-330.*weather.smooth((-np.asarray(y, float)-150.)/300.)
        high = np.interp(far, [380., 500., 600., 700., 800., 900., 1000.], [0., 12., 40., 68., 95., 115., 240.])
        # Nor do they break off where the map of them ends.
        return np.minimum(high, np.interp(y, [-810., -600., -400., -300.], [0., 60., 130., 240.]))

    def lie(self):
        return earth.Earth(self.rng)

    # houses

    def kind(self, wide, storeys, trade, ends, k):
        """One house of the stock."""
        key = wide, storeys, trade, k
        if key not in self.kinds:
            own = self.lone('stock', *key)
            f, _ = front.choose(own, [q for (w, *_), (_, q) in self.kinds.items() if w == wide], wide, storeys, trade=trade)
            h = house.House(wide, own, storeys, int(own.choice(roof.COURSES)), f.coat, jetty=own.uniform(.36, .58),
                            ground=f.heights[0], upper=f.heights[1:], brace=f.brace, every=f.every, fine=True,
                            louvre=own.random() < .3, sides=(ends, ends), parts=f.rows, posts=f.posts)
            self.kinds[key] = h, f
            self.prototype(self.title(key), lambda: h.mesh)
        return self.kinds[key][0]

    @staticmethod
    def title(key):
        wide, storeys, trade, k = key
        return f"Front {10*wide:.0f} {storeys}{'s' if trade else 'h'}{k}"

    def choose(self, here, wide, storeys, trade):
        """The one of its size whose nearest copy is farthest away. Where all of
        them stand near, the house is one of another height."""
        rng = self.lone('which', *np.round(here, 2))
        fit = [q for q in FRONTS if q[1] == trade or storeys == 1]
        fit.sort(key=lambda q: abs(q[0]-storeys)+.5*(q[1] != trade))
        best, most = None, -1.
        for high, sells, ends, count in fit:
            for k in rng.permutation(count):
                key = wide, high, sells, int(k)
                far = min((np.hypot(*(here-q)) for q in self.stood.get(key, ())), default=1e9)
                if far > most:
                    best, most, seen = key, far, ends
            if most > build.SIGHT:
                break
        self.stood.setdefault(best, []).append(here)
        self.gaps_of_copies.append(most)
        return best, self.kind(*best[:3], seen, best[3])

    def copy(self, key, h, at, d, size, mesh, row, level=None):
        """Set up a house of the stock, and in it what its own household has."""
        back = np.array([-d[1], d[0]])
        wide = key[0]*size
        here = at+d*.5*wide
        foot = (level or self.ground.height)(*(at-back*.35+d*np.linspace(.4, wide-.4, 5)[:, None]).T)
        origin = np.array([*at, float(.6*foot.mean()+.4*foot.max())-.15])
        self.patches[self.title(key)].append([*origin, float(np.arctan2(d[1], d[0])), size, 0., 0.])
        for p in h.shops:
            shops.fit(self, h, p, origin, d, mesh, row, size)
        self.roofed(h.tiles, origin, d, self.look(here), True, size)
        self.lived_in(h, origin, d, size)
        signs.ale(self, h, origin, d, size)
        self.footprints.append((*(here+back*.5*h.deep*size), d[0], d[1], .5*wide, .5*h.deep*size))
        self.fronts(h, at, d, size)

    def house(self, mesh, at, d, wide, rng, sides, how, row, gone=False):
        """In the first quarter the houses at corners and round the bar and the
        market are still made by themselves, and those of the Shambles."""
        here = at+d*.5*wide
        w = float(plots.WIDTHS[np.argmin(abs(plots.WIDTHS-wide))])
        special = any(sides) or 'jetty' in how or not plots.LEAST <= wide/w <= plots.MOST
        if gone or special or min(np.hypot(*(here-p)) for p in (plan.START, plan.CROSS)) < 21.:
            return super().house(mesh, at, d, wide, rng, sides, how, row, gone)
        storeys = 3 if rng.random() < how.get('three', .12) else 2
        key, h = self.choose(here, w, storeys, how.get('trade', True))
        self.copy(key, h, at, d, wide/w, mesh, row)

    def streets(self):
        """The houses of every street that town.py draws."""
        taken = [land.rectangle((x, y), (dx, dy), (a, b)) for x, y, dx, dy, a, b in self.footprints]
        rows, self.fences, _ = plots.rows(self.seed, taken)
        self.first = {k: len(getattr(self, k)) for k in ('doors', 'counters', 'sellers')}
        meshes = {}
        for it in rows:
            d, size = it['along'], it['scale']
            wide = float(it['wide'])
            here = it['at']+d*.5*wide*size
            rng, how = self.lone('house', *np.round(here, 2)), town.KINDS[it['kind']]
            low = {'edge': .55, 'lane': .16}.get(it['kind'], 0.)
            storeys = 3 if rng.random() < how['three'] else 1 if rng.random() < low else 2
            key, h = self.choose(here, wide, storeys, how['trade'])
            name = it['name'] or 'Lane'
            self.copy(key, h, it['at'], d, size, meshes.setdefault((it['row'], name), kit.Mesh()), name)
        for (row, name), mesh in meshes.items():
            self.part(f'Shops of {name} {row}', mesh)
        near = np.array(self.gaps_of_copies)
        print('houses', len(rows), 'of', len(self.kinds), 'kinds; nearest copy', np.quantile(near, [0., .01, .05, .5]).round(1))

    def gardens(self):
        """Fences of boards where a street has no houses."""
        for a, b in self.fences:
            long = float(np.linalg.norm(b-a))
            d = (b-a)/long
            back = np.array([-d[1], d[0]])
            at = 0.
            while at < long-.12:
                size = next((q for q in FENCES if q <= long-at+.13), FENCES[-1])
                p = a+d*(at+.5*size)+back*.22
                if self.walled(p):
                    at += size
                    continue
                k = int(self.lone('fence', *np.round(p, 2)).integers(3))
                name = f'Paling {10*size:.0f} {k}'
                self.put(name, lambda: paling(self.own(name), size), p, d, tilt=False, lift=-.05)
                at += size

    def walled(self, p):
        """Whether a wall of one of the closes stands here in place of a fence."""
        for name in landmarks.CLOSED:
            q = np.array(town.CLOSES[name], float)
            a, d = q, np.roll(q, -1, 0)-q
            t = np.clip(((p-a)*d).sum(1)/(d*d).sum(1), 0., 1.)
            if np.hypot(*(a+d*t[:, None]-p).T).min() < 4.:
                return True
        return False

    def field_gates(self):
        """Where a street goes on into the fields, or ends at a garden."""
        count = 0
        streets = [(plan.resample(np.array(row[3], float), 1.), .5*row[2]) for row in town.STREETS]
        for i, row in enumerate(town.STREETS):
            line = np.array(row[3], float)
            for p, before in ((line[0], line[1]), (line[-1], line[-2])):
                out = (p-before)/np.hypot(*(p-before))
                if any(np.hypot(*(q-p).T).min() < half+3.5 for k, (q, half) in enumerate(streets) if k != i) or any(
                        earth.inside(q, *(p+o)) for q in [*plan.free(), *town.PLACES.values()] for o in out*np.array([[0.], [3.], [-3.]])):
                    continue
                # Beyond it nothing is open.
                if min(float(self.ground.away(*(p+out*(.5*row[2]+far)))) for far in (.8, 1.6, 2.8, 4.)) < .45:
                    continue
                d, c = np.array([out[1], -out[0]]), p-out*.6
                self.put('Field gate', lambda: quay.field_gate(self.own('field gate')), c, d, tilt=False)
                half = .5*row[2]
                for s in (-1., 1.):
                    at = 1.95
                    while at < half:
                        size = next((q for q in FENCES if q <= half-at+.4), FENCES[-1])
                        name = f'Paling {10*size:.0f} {int(size) % 3}'
                        self.put(name, lambda: paling(self.own(name), size), c+d*s*(at+.5*size), d, tilt=False, lift=-.05)
                        at += size
                self.taken.append(land.rectangle(c, d, (half+.6, .12)))
                count += 1
                print('gate', row[0], p)
        print('streets that end at a gate', count)

    # walls and rivers

    def city_wall(self, rng):
        """The walls beside Monk Bar are like all others here, see circuit."""

    def circuit(self):
        """The walls round the city, their towers and their great gates."""
        long, count = 8., 6
        for name, line in dict(town.WALLS, west=plan.WALL_NW, east=plan.WALL_SE).items():
            line = np.array(line, float)
            s = earth.along(line)
            for i, (a, b) in enumerate(zip(line[:-1], line[1:])):
                d = (b-a)/(s[i+1]-s[i])
                n = max(1, int(round((s[i+1]-s[i])/long)))
                size = (s[i+1]-s[i])/n/long
                ends = self.ground.fields(*(a+d*np.linspace(0., s[i+1]-s[i], n+1)[:, None]).T)
                for j in range(n):
                    p = a+d*(j+.5)*size*long
                    k = (i*7+j) % count
                    self.prototype(f'Curtain {k}', lambda: self.aged(self.curtain(k, long))).append(
                        [*p, .5*(ends[j]+ends[j+1])-6.*(size-1.), float(np.arctan2(d[1], d[0])), size,
                         *(d*(ends[j+1]-ends[j])/(size*long))])
            for t in np.arange(52., s[-1]-20., 58.):
                p = np.array([np.interp(t, s, line[:, k]) for k in (0, 1)])
                d = line[min(np.searchsorted(s, t), len(line)-1)]-line[np.searchsorted(s, t)-1]
                if min(np.hypot(*(p-at)) for at, _, _ in earth.GATES) < 30.:
                    continue
                k = int(t) % 2
                self.prototype(f'Wall tower {k}', lambda: self.aged(self.wall_tower(k))).append(
                    [*p, float(self.ground.fields(*p[:, None])[0]), float(np.arctan2(d[1], d[0])), 1., 0., 0.])
        for name, (at, way) in town.BARS.items():
            way = np.array(way)/np.hypot(*way)
            d = np.array([way[1], -way[0]])
            z = float(self.ground.fields(*np.array(at)[:, None])[0])
            for part, make in (('Bar below', bars.below), ('High bar', bars.tall) if name == 'Micklegate Bar' else ('Low bar', bars.low)):
                self.prototype(part, lambda: self.bar(part, make)).append([*at, z, float(np.arctan2(d[1], d[0])), 1., 0., 0.])
            grip = np.array([0., -2., 3.4])
            self.hang(np.append(np.array(at)+way*grip[1], z+grip[2]), d)
            mesh, rng = kit.Mesh(), self.own(name)
            for a, b in (((-4.6, -4.4), (-7.2, -9.2)), ((-7.2, -9.2), (-9.6, -13.4)), ((9.4, -13.6), (7.2, -9.2)),
                         ((7.2, -9.2), (4.6, -4.4))):
                self.garth(mesh, *(np.array(at)+d*q[0]+way*q[1] for q in (a, b)), 1.15, rng, .42)
            self.part(f'Banks of {name}', mesh, years=1.2)
        for name, (at, way) in town.POSTERNS.items():
            way = np.array(way)/np.hypot(*way)
            d = np.array([way[1], -way[0]])
            z = float(self.ground.height(*np.array(at)[:, None])[0])
            self.prototype('Postern', lambda: self.aged(self.small_gate())).append(
                [*at, z, float(np.arctan2(d[1], d[0])), 1., 0., 0.])

    @staticmethod
    def aged(mesh):
        build.weather.age(mesh, lambda x, y: 0.*np.asarray(x)+3.4, years=1.4)
        return mesh

    def curtain(self, k, long):
        mesh = kit.Mesh()
        with stone.Coarser(2.):
            gate.curtain(mesh, self.own('curtain', k), [(-.5*long-.02, 0.), (.5*long+.02, 0.)], None)
        return mesh

    def wall_tower(self, k):
        """A round tower that stands half out of the wall, open to the city."""
        mesh, rng = kit.Mesh(), self.own('tower', k)
        gate.drum(mesh, np.array([0., .9, 0.]), 3.1, -1.6, 7.6+.4*k, rng, course=(.2, .33), cell=.2)
        gate.crown(mesh, np.array([0., .9, 0.]), 3.1, 7.6+.4*k, .95, 9, rng, .36)
        return mesh

    def bar(self, name, make):
        """A part of one of the other great gates."""
        mesh = kit.Mesh()
        with stone.Coarser(2.):
            make(mesh, self.own(name))
        build.weather.age(mesh, lambda x, y: 0.*np.asarray(x), years=1.)
        return mesh

    def small_gate(self):
        """An arch in the wall, with a leaf that stands open."""
        mesh, rng = kit.Mesh(), self.own('postern')
        half, deep, high = 5.6, 1.1, 6.9
        arch = stone.Opening(half, -.4, 1.85, 2.3, 1., .4, deep)
        for o, u, n in (((half, deep, 0.), -gate.X, gate.Y), ((-half, -deep, 0.), gate.X, -gate.Y)):
            stone.pierced(mesh, np.array(o), u, n, 2.*half, high, rng, [arch], 2, start=-1.2)
            stone.battlement(mesh, np.array(o)[:2], (np.array(o)+u*2.*half)[:2], rng, n, high, breast=.8, merlon=.8, wide=1.2, gap=.6)
        for s in (-1., 1.):
            stone.wall(mesh, np.array([s*half, -s*deep, 0.]), gate.Y*s, gate.X*s, 2.*deep, high, rng, start=-1.2)
        kit.flat(mesh, [[-half, -deep, high], [half, -deep, high], [half, deep, high], [-half, deep, high]], stone.LIME*.8, 'flagstone')
        return mesh

    def rivers(self):
        """The Ouse, the Foss and the pool that the castle mills hold back."""
        sheets = []
        for line, half, speed in ((town.OUSE, town.OUSE_HALF, .42), (town.FOSS, town.FOSS_HALF, .16)):
            it = water.way.Line(plan.resample(line, 2.))
            it.metres = it.metres*np.linalg.norm(np.diff(it.points, axis=0), axis=1).mean()
            wide = np.interp(it.metres, earth.along(line), half)
            level = town.OUSE_WATER if line is town.OUSE else np.where(it.metres < town.DAM, town.POOL_WATER, town.FOSS_WATER)
            t = np.array([-1., -.93, -.86, -.7, -.35, 0., .35, .7, .86, .93, 1.])
            run, off = np.repeat(it.metres, len(t)), (t*(wide[:, None]+1.6)).ravel()
            z = np.repeat(np.broadcast_to(level, len(wide)), len(t)).astype(float)
            z[np.tile(abs(t) == 1., len(wide))] -= .25
            sheets.append((water.beside(it, run, off), z, water.grid(len(wide), len(t)), water.RIVER,
                           speed*(1.-.8*np.tile(abs(t), len(wide))**4)+.02, (run, off)))
        water.lend(self, self.ground, 'Rivers', sheets)

    def bridges(self):
        for name, (line, half, rise, arches) in town.BRIDGES.items():
            rng = self.own(name)
            it = spans.Span(name, line, half, rise, arches, self.ground, town.ON_BRIDGE.get(name, ()))
            mesh = it.mesh(rng)
            for side, start, stop in it.built:
                for s in (start+.8, *(s for s in it.piers if start+2.6 < s < stop-2.6), stop-.8):
                    it.pier(mesh, rng, s, side, 5.95)
                it.carried(mesh, rng, side, start, stop, 5.95)
            self.part(name, mesh, years=1.)
            goods = kit.Mesh()
            for side, start, stop in it.built:
                if (name, side, start) == town.CHAPEL[:3]:
                    self.chapel(it, side, start, town.CHAPEL[3])
                    start += town.CHAPEL[3]+.3
                self.over_water(it, side, start, stop, goods, rng)
            if goods.count:
                self.part(f'Shops of {name}', goods)
            self.floors.append((town.band(line, half-.02), it.top))
            self.spans.append(it)

    def over_water(self, it, side, start, stop, mesh, rng):
        """A row of houses beside the street of a bridge."""
        a, b = it.a+it.b*side*it.half, it.b*side*2.4
        self.decks.append(([a+it.d*start, a+it.d*stop, a+it.d*stop+b, a+it.d*start+b], it.top))
        own, scale = plots.fill(rng, stop-start)
        d, s = it.d*side, start if side > 0. else stop
        for wide in own:
            at = it.a+it.d*s+it.b*side*(it.half+.05)
            here = at+d*.5*wide*scale
            key, h = self.choose(here, wide, 2, True)
            self.copy(key, h, at, d, scale, mesh, it.name, it.top)
            s += side*wide*scale

    def chapel(self, it, side, start, long):
        """The chapel of St William at the west end of the bridge."""
        rng, long = self.own('chapel'), long-.8
        c = church.Church(rng, cell=.4)
        o = stone.Opening
        at = [(i+.5)*long/4. for i in range(4)]
        glass = lambda x: o(x, 1.7, .52, 3.2, 2., .26, .4, 'glass', 2)
        c.hall(0., long, -2.7, 2.7, 5., [o(at[0], 0., .62, 1.5, 1.35, .24, .5, 'door'), *map(glass, at[1:])], list(map(glass, at)),
               east=[o(2.7, 1.7, 1.15, 3.5, 2., .28, .4, 'glass', 3)], west=[o(2.7, 2.6, .6, 3.6, 2., .24, .4, 'glass', 2)])
        for x in np.linspace(.3, long-.3, 5):
            c.buttress(x, 2.7, (0, 1), 3.6)
        # Its altar is in the east, which is the way back over the bridge.
        d = -it.d
        o = it.a+it.d*(start+.4+long)+it.b*side*(it.half+.06+2.7)
        z = float(it.rises(np.linspace(start, start+long, 9)).max())+.02
        self.part('Chapel on the bridge', self.settled(c.mesh).placed((*o, z), d))
        # The street falls away beside it, so its walls go farther down.
        foot, b = kit.Mesh(), it.b*side
        a, e = it.a+it.d*(start+.4)+b*(it.half+.05), it.a+it.d*(start+.4+long)+b*(it.half+.05)
        for p, q, n in ((a, e, -b), (a, a+b*5.42, -it.d), (e, e+b*5.42, it.d)):
            n = np.append(n, 0.)
            u = np.cross(UP, n)
            begin = p if u[:2]@(q-p) > 0. else q
            stone.wall(foot, np.append(begin, 0.), u, n, float(np.linalg.norm(q-p)), z+.04, rng, start=z-1.7, course=(.18, .34), block=(.3, .7), cell=.4)
        self.part('Foot of the chapel on the bridge', self.settled(foot))
        self.roofed(c.tiles, (*o, z), d, c.look)
        self.footprints.append((*(o+d*.5*long), d[0], d[1], .5*long, 2.9))

    def quays(self):
        """The walls of the staiths, and boats beside them."""
        g = self.ground
        for name, (a, b) in swims.ENDS.items():
            line = a+(b-a)*np.linspace(.3, 1., 5)[:, None]
            behind = np.array([a[1]-b[1], b[0]-a[0]])/np.linalg.norm(b-a)*.6
            low = float(g.beds(g.water, *np.mean([a, b], 0)[:, None])[0])
            self.part(name, quay.wall(self.own(name), a, b, g.height(*(line+behind).T), low-2.4, oak=False), years=1.2)
        for name, (a, b) in town.QUAYS.items():
            a, b = np.array(a, float), np.array(b, float)
            long = float(np.linalg.norm(b-a))
            d = (b-a)/long
            out = np.array([d[1], -d[0]])
            line = a-out*.5+d*np.linspace(.2, long-.2, int(long/3.)+2)[:, None]
            mid = .5*(a+b)+out*3.
            water_ = float(g.beds(g.water, *mid[:, None])[0])
            rng = self.own(name)
            self.part(name, quay.wall(rng, a, b, g.height(*line.T), water_-2.4), years=1.2)
            large = 'Foss' not in name
            some = (('Keel', .20, 3.05), ('Coble', .40, 1.95), ('Keel', .62, 3.05), ('Coble', .80, 1.9), ('Coble', .90, 4.1)) if large else (
                ('Coble', .28, 1.9), ('Coble', .70, 1.9))
            for k, (kind, t, off) in enumerate(some):
                self.boat(kind, k, a+d*t*long+out*off, d*(-1. if k % 3 == 1 else 1.), water_)
        # some lie under the other bank and on the pool
        for k, (x, y, dx, dy) in enumerate(town.BOATS):
            self.boat('Coble', k, np.array([x, y], float), np.array([dx, dy], float), float(g.beds(g.water, np.array([x]), np.array([y]))[0]))

    def markets(self):
        """Stalls and carts in the other streets, and goods on the staiths."""
        lines = {}
        for name, _, wide, line in town.STREETS:
            lines.setdefault(name, (plan.resample(np.array(line, float), 1.), .5*wide))
        self.boards, self.wains = [], []

        def spot(name, s, side, off):
            p, half = lines[name]
            i = int(round(s))
            n = plan.across(p)[i]*side
            return p[i]+n*off(half), n, half
        for i, (name, goods, s, side) in enumerate(town.STALLS):
            # He who sells has a pace behind him, and no board of a shop there.
            for off in (0., 1., -1., 2., -2., 3., -3., 4., -4., 5., -5.):
                at, n, _ = spot(name, s+off, side, lambda half: min(half-1.9, 4.6))
                out = -n
                along = np.array([-out[1], out[0]])
                feet = [at-out*(plan.STALL[1]+back)+along*k for back in (.42, .62) for k in (-.45, .1, .5)]
                if not any(build._inside(p, q, .50) for p in feet for q in self.taken if np.hypot(*(np.mean(q, 0)-p)) < 12.):
                    break
            else:
                print('no room behind the stall of', goods, 'in', name)
                continue
            self.put(f'Stall {goods} {i % 2}', lambda: market.stall(goods, self.own(f'Stall {goods} {i % 2}')), at, along, tilt=False,
                     half=plan.STALL)
            cloths = [k for k in self.stock if k.startswith('Awning')]
            if goods not in ('roots', 'pots', 'corn'):
                self.put(cloths[(7*i) % len(cloths)], None, at, along, tilt=False)
            self.boards.append((goods, at, out, name))
        for name, s, side in town.CARTS:
            at, n, _ = spot(name, s, side, lambda half: half-1.7)
            along = np.array([n[1], -n[0]])
            self.put('Cart', lambda: street.cart(self.own('cart')), at, along)
            self.taken.append(land.rectangle(at+along*.85, along, (2.2, .85)))
            self.wains.append((at, along, name))
        rng = self.own('staith')
        for name, (a, b) in town.QUAYS.items():
            a, b = np.array(a, float), np.array(b, float)
            long = float(np.linalg.norm(b-a))
            d = (b-a)/long
            out = np.array([d[1], -d[0]])
            for s in np.arange(5., long-4., 9. if long > 40. else 8.):
                for _ in range(int(rng.integers(2, 6))):
                    p = a+d*(s+rng.uniform(-2., 2.))-out*rng.uniform(1.6, 3.6)
                    if any(np.hypot(*(p-np.mean(q, 0))) < .85 for q in self.taken[-40:]):
                        continue
                    k = int(rng.integers(2))
                    if rng.random() < .55:
                        self.put(f'Cask {k}', lambda: street.cask(self.own(f'Cask {k}')), p, (1., 0.), rng.uniform(.9, 1.1), half=(.33, .33))
                    else:
                        self.put(f'Sack {k}', lambda: self.sack(k), p, (np.cos(s), np.sin(s)), rng.uniform(.9, 1.1), half=(.24, .24))

    def sack(self, k):
        mesh = kit.Mesh()
        street.sack(mesh, np.zeros(3), self.own('sack', k), .33)
        return mesh

    def boat(self, kind, k, at, d, level):
        k %= 2
        d = np.asarray(d, float)/np.hypot(*d)
        self.afloat.append((np.asarray(at, float), d, *((6.75, 2.) if kind == 'Keel' else (2.9+.45*k, .93+.08*k))))
        make = {'Keel': lambda rng: quay.boat(rng, 13.5, 4., 1.65, 9, 8.2+.7*k, k == 0),
                'Coble': lambda rng: quay.boat(rng, 5.8+.9*k, 1.85+.15*k, .72)}[kind]
        self.prototype(f'{kind} {k}', lambda: make(self.own(kind, k))).append([*at, level, float(np.arctan2(d[1], d[0])), 1., 0., 0.])

    def parishes(self):
        """The churches of the other parishes."""
        for name, middle, along, long, wide, tower in town.CHURCHES:
            d = np.array(along)/np.hypot(*along)
            b = np.array([-d[1], d[0]])
            nave = min(.60*wide, 8.2)
            long_ = long-(nave if tower else 0.)
            k = int(np.clip(round((long_-16.)/4.), 0, 3)), bool(tower)
            length = 16.+4.*k[0]
            title = f"Church {length:.0f}{'t' if tower else ''}"
            if title not in self.lithe:
                with stone.Coarser(2.):
                    self.lithe[title] = church.parish(self.own(title), length, 7.2, 3.7, 15.4 if tower else 0.)
            c = self.lithe[title]
            size = float(np.clip(long_/length, .9, 1.12))
            west = np.array(middle)-d*.5*(length-(7. if tower else 0.))*size+b*.5*3.7*size
            z = float(np.max(self.ground.fields(*(west+d*np.linspace(0., length*size, 9)[:, None]).T)))+.05
            self.prototype(title, lambda: self.settled(c.mesh)).append([*west, z, float(np.arctan2(d[1], d[0])), size, 0., 0.])
            self.roofed(c.tiles, (*west, z), d, c.look, True, size)
            reach = -7.2 if tower else -.4
            corners = [tuple(west+(d*u+b*v)*size) for u, v in ((reach, -7.5), (length+.4, -7.5), (length+.4, 4.), (reach, 4.))]
            self.taken.append(corners)
            c = np.mean(corners, 0)
            self.footprints.append((*c, d[0], d[1], .5*(length-reach)*size, 5.8*size))

    def great_houses(self):
        landmarks.build(self)

    # what lies and grows there

    def on_bridge(self, x, y):
        return np.any([earth.inside(town.band(line, half+.5), x, y) for line, half, _, _ in town.BRIDGES.values()], 0)

    def paving(self):
        g = self.ground
        old = lambda x, y: g.first.away(x, y) < .1
        self.pave(g.fine, old)
        # The stones of the other streets lie in larger pieces.
        two = .06, None, .85
        self.pave(g.fine, lambda x, y: ~old(x, y) & g.within(x, y, 0.), 1., .45, two)
        bare = [np.array(q, float) for q in (*(town.PLACES[name] for name in town.BARE), *swims.places(1.1).values())]
        self.pave(g.wide, lambda x, y: ~g.within(x, y, 0.) & ~self.on_bridge(x, y) & ~np.any([earth.inside(q, x, y) for q in bare], 0),
                  1., .45, two)

    def furnished(self):
        out = super().furnished()
        for name, kind, wide, line in town.STREETS:
            if kind in ('main', 'street', 'lane'):
                left, right = town.sides(line, wide)
                out += [(name, left, 'R'), (name, right, 'L')]
        return out

    def sward(self):
        """The grass of the first quarter, and that on the banks of the rivers."""
        super().sward()
        rng, g = self.own('banks'), self.ground
        (a, b), (c, d) = town.LOWER, town.UPPER
        found = []
        for _ in range(12):
            x, y = rng.uniform(a, c, 400000), rng.uniform(b, d, 400000)
            deep = g.deep(x, y)
            on = np.flatnonzero(deep < 6.)
            x, y, deep = x[on], y[on], deep[on]
            on = (deep-g.fields(x, y) < .9) & (g.over(x, y) > .55) & (g.away(x, y) > .35)
            on &= ~np.any([earth.inside(q, x, y) for q in earth.QUAYS+earth.HELD], 0)
            found.append(np.stack([x[on], y[on]], 1))
        x, y = np.concatenate(found).T
        _, cover = g.colour(x, y)
        spot = np.stack([x, y, 0.*x], 1)
        tuft = weather.noise(spot, 1.7, 61)*.6+weather.noise(spot, .55, 62)*.4
        keep = rng.random(len(x)) < cover*1.25-.12
        x, y, cover, tuft = x[keep], y[keep], cover[keep], tuft[keep]
        # A tuft leans with the bank as far as `level` allows, and stands a
        # little deeper where the bank is steeper than that.
        z, (dx, dy) = g.height(x, y), g.slope(x, y, .3)
        steep = np.hypot(dx, dy)
        less = np.minimum(1., 1.38/np.maximum(steep, .1))
        z, dx, dy = z-.12*(1.-less), dx*less, dy*less
        made = 0
        for k in np.flatnonzero(steep < 1.9):
            rows = self.SWARD['edge' if cover[k] < .55 else 'tall' if tuft[k] > .5 or rng.random() < .15 else 'low']
            name, count, _, size = rows[int(rng.choice(len(rows), p=[r[2] for r in rows]))]
            self.borrow(f'{name} {int(rng.integers(count))+1:02}').append(
                [x[k], y[k], z[k], rng.uniform(0., 6.28), rng.uniform(*size), dx[k], dy[k]])
            made += 1
        print('tufts on the banks', made)

    def beyond(self):
        """Kitchens, barns and workshops behind the houses, as one sees them over
        the roofs and at the end of a passage."""
        rng = self.own('beyond')
        kinds = [self.plain(k) for k in range(self.PLAIN)]
        spots = np.array([f[:2] for f in self.footprints])
        way = np.array([f[2:4] for f in self.footprints])
        half = np.array([f[4:6] for f in self.footprints])
        closes = plots.Sheet(list(town.CLOSES.values()))
        made, own = 0, []
        for c, d, (a, b) in zip(spots.copy(), way, half):
            if rng.random() < .52 or max(a, b) > 6.:
                continue
            kind = int(rng.integers(self.PLAIN-3, self.PLAIN) if rng.random() < .22 else rng.integers(self.PLAIN-3))
            w, deep, h = kinds[kind]
            size = rng.uniform(.8, .98)
            w, deep = w*size, deep*size
            back = np.array([-d[1], d[0]])
            # Half of them stand with their gable to the house.
            turned = rng.random() < .5
            q = c+back*(b+rng.uniform(1.6, 9.)+.5*(w if turned else deep))+d*rng.uniform(-1.5, 1.5)
            along = back if turned else d
            if self.ground.away(*q) < .5*max(w, deep)+1.2 or self.ground.wall_side(*q)[1] > -FREE or closes.at(q):
                continue
            if self.ground.over(*q) < 2.4:
                continue
            far = np.linalg.norm(np.concatenate([spots, own])-q if own else spots-q, axis=1)
            if (far < .5*np.hypot(w, deep)+2.6).any():
                continue
            own.append(q)
            z = float(self.ground.height(*q))-.2
            o = q-along*.5*w-np.array([-along[1], along[0]])*.5*deep
            self.patches[f'House {kind:02}'].append([*o, z, float(np.arctan2(along[1], along[0])), size, 0., 0.])
            boards = float(kind >= self.PLAIN-3)
            self.looks.setdefault(f'House {kind:02}', []).append(self.look(q, 16., boards).number())
            self.lived_in(h, np.array([*o, z]), along, size)
            made += 1
        print('behind the houses', made)

    @staticmethod
    def fewer(trees):
        """Each of these pairs has one shape. Two copies of it would only take
        room on the card."""
        same = {'oak': 'oak-old', 'elm': 'elm-old', 'scrub': 'sloe'}
        return [dict(it, species=same.get(it['species'], it['species'])) for it in trees]

    def lane_trees(self):
        return self.fewer(super().lane_trees())

    def trees(self):
        out = self.fewer(super().trees())
        rng = self.own('gardens')
        boxes = np.array([(f[0], f[1], max(f[4], f[5])) for f in self.footprints])
        lo, hi = town.LOWER+20., town.UPPER-20.
        for x, y in rng.uniform(lo, hi, (4000, 2)):
            if self.ground.away(x, y) < 8. or self.ground.over(x, y) < 1.5 or abs(self.ground.wall_side(x, y)[1]) < 20.:
                continue
            if (np.hypot(boxes[:, 0]-x, boxes[:, 1]-y)-boxes[:, 2]).min() < 2.6 or rng.random() < .82:
                continue
            out.append(dict(species=str(rng.choice(['elm-young', 'elder', 'thorn-open', 'hazel'], p=[.42, .34, .10, .14])),
                            root=[round(float(x), 3), round(float(y), 3), round(float(self.ground.height(x, y))-.05, 3)],
                            angle=round(float(rng.uniform(-3.1, 3.1)), 3), scale=round(float(rng.uniform(.75, 1.15)), 3)))
        return out

    def waters(self):
        g = self.ground
        g.swims = swims.squares(g, self.afloat)
        return swims.basins(g), swims.deep(g.swims)

    def places(self):
        """The rounds of the first quarter are still those of its people. In the
        other streets the sellers need room too."""
        whole = {k: getattr(self, k) for k in ('doors', 'counters', 'sellers')}
        self.further = self.doors[self.first['doors']:]
        for k, v in whole.items():
            setattr(self, k, v[:self.first[k]])
        new = [whole[k][self.first[k]:] for k in ('doors', 'counters', 'sellers')]
        spots = build.people.write(self, lambda: wards.make(self, *new))
        for k, v in whole.items():
            setattr(self, k, v)
        return np.concatenate([np.asarray(spots, float).reshape(-1, 2), np.array([q[1] for q in self.sellers[self.first['sellers']:]])])

    @staticmethod
    def settled(mesh):
        build.weather.age(mesh, lambda x, y: 0.*np.asarray(x), years=1.2)
        return mesh

    def named(self):
        out = plan.named()
        for name, _, wide, line in town.STREETS:
            if name:
                out += [dict(name=name, line=np.round(side, 2).tolist()) for side in town.sides(line, wide+1.)]
        return out


def paling(rng, long):
    """A fence of cleft oak boards on two rails, as high as a man can see over
    on his toes."""
    mesh = kit.Mesh()
    n = max(2, int(round(long/.165)))
    x = (np.arange(n)+.5)*long/n-.5*long
    high = 1.86+rng.normal(0., .035, n)
    tone = np.array([.235, .205, .170])
    a = np.stack([x, rng.normal(0., .006, n), np.full(n, -.25)], 1)
    b = np.stack([x+rng.normal(0., .008, n), rng.normal(0., .008, n), high], 1)
    kit.beams(mesh, a, b, long/n*rng.uniform(.99, 1.08, n), .022, kit.paint(tone, rng, n, .16, .03), rng, up=np.array([0., 1., 0.]), cuts=4,
              edge=.004, wander=.004)
    for z in (.45, 1.45):
        kit.beams(mesh, [[-.5*long, .05, z]], [[.5*long, .05, z+rng.normal(0., .01)]], .09, .06, kit.paint(tone*.9, rng, 1), rng,
                  cuts=4, edge=.008)
    if long > 1.5:
        kit.beams(mesh, [[0., .13, -.4]], [[0., .13, 1.7]], .13, .12, kit.paint(tone*.85, rng, 1), rng, cuts=4, edge=.012,
                  up=np.array([0., 1., 0.]))
    return mesh


STEPS = ('rows', 'lady_row', 'churches', 'walls', 'precincts', 'market', 'well', 'kidcote', 'parishes', 'streets', 'gardens',
         'field_gates', 'great_houses', 'circuit', 'bridges', 'rivers', 'quays', 'markets', 'furniture', 'paving', 'sward', 'beyond', 'country')


def main():
    clock = time.time()
    city = York(sys.argv[1] if len(sys.argv) > 1 else 'out/york')
    print(f'ground     {time.time()-clock:6.1f} s', flush=True)
    for step in STEPS:
        getattr(city, step)()
        print(f'{step:10} {time.time()-clock:6.1f} s', sum(len(p[1][1]) for p in city.parts),
              sum(m.triangles() for m in city.stock.values()), sum(map(len, city.patches.values())), flush=True)
    print('fronts', len(city.faces), 'twice within', build.SIGHT, 'm', city.doubles(), 'roofs', len(city.tops))
    city.part('Ground | York', city.ground.mesh(city.covered))
    print(f'earth      {time.time()-clock:6.1f} s', len(city.parts[-1][1][1]), flush=True)
    city.write()
    print(f'done {time.time()-clock:.1f} s')
    return city


if __name__ == '__main__':
    main()
