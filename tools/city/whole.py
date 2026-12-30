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
from scipy.spatial import cKDTree  # noqa: E402

import backs  # noqa: E402
import bars  # noqa: E402
import bounds  # noqa: E402
import build  # noqa: E402
import church  # noqa: E402
import close  # noqa: E402
import country  # noqa: E402
import dam  # noqa: E402
import earth  # noqa: E402
import fence  # noqa: E402
import footing  # noqa: E402
import front  # noqa: E402
import garden  # noqa: E402
import gate  # noqa: E402
import ground as land  # noqa: E402
import growth  # noqa: E402
import house  # noqa: E402
import kit  # noqa: E402
import landmarks  # noqa: E402
import masons  # noqa: E402
import market  # noqa: E402
import plan  # noqa: E402
import plots  # noqa: E402
import quay  # noqa: E402
import roof  # noqa: E402
import shops  # noqa: E402
import signs  # noqa: E402
import solids  # noqa: E402
import spans  # noqa: E402
import stamford  # noqa: E402
import stone  # noqa: E402
import street  # noqa: E402
import swims  # noqa: E402
import town  # noqa: E402
import wards  # noqa: E402
import water  # noqa: E402
import weather  # noqa: E402
from kit import UP  # noqa: E402
from weather import smooth  # noqa: E402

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

    def lowland(self, x, y):
        return self.ground.fields(x, y), self.ground.colour(x, y)[0]

    def lie(self):
        return earth.Earth(self.rng)

    # houses

    def kind(self, wide, storeys, trade, ends, k):
        """One house of the stock."""
        key = wide, storeys, trade, k
        if key not in self.kinds:
            own = self.lone('stock', *key)
            f, _ = front.choose(own, [q for (w, *_), (_, q) in self.kinds.items() if w == wide], wide, storeys, trade=trade)
            self.stocked(key, f, own, ends)
        return self.kinds[key][0]

    def stocked(self, key, f, own, ends):
        wide, storeys = key[:2]
        h = house.House(wide, own, storeys, int(own.choice(roof.COURSES)), f.coat, jetty=own.uniform(.36, .58),
                        ground=f.heights[0], upper=f.heights[1:], brace=f.brace, every=f.every, fine=True,
                        louvre=own.random() < .3, sides=(ends, ends), parts=f.rows, posts=f.posts,
                        ends_book=self.ends_book, enter=True)
        self.kinds[key] = h, f
        self.prototype(self.title(key), lambda: h.mesh)
        self.solids[self.title(key)] = h.solid()

    def ended(self, key):
        """The same front with end walls that one can stand before, for a house beside
        the mouth of a street."""
        new = *key, 'e'
        if new not in self.kinds:
            self.stocked(new, self.kinds[key][1], self.lone('ended', *key), True)
        return new, self.kinds[new][0]

    @staticmethod
    def title(key):
        wide, storeys, trade, k, *end = key
        return f"Front {10*wide:.0f} {storeys}{'s' if trade else 'h'}{k}{''.join(end)}"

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
        signs.ale(self, h, origin, d, size)
        trades = [shops.fit(self, h, p, origin, d, mesh, row, size) for p in h.shops]
        self.enter(h, origin, d, row, trades, size)
        self.roofed(h.tiles, origin, d, self.look(here), True, size)
        self.lived_in(h, origin, d, size)
        self.footprints.append((*(here+back*.5*h.deep*size), d[0], d[1], .5*wide, .5*h.deep*size))
        self.fronts(h, at, d, size)

    def house(self, mesh, at, d, wide, rng, sides, how, row, gone=False):
        """In the first quarter the houses at corners and round the bar and the
        market are still made by themselves, and those of the Shambles."""
        here = at+d*.5*wide
        w = float(plots.WIDTHS[np.argmin(abs(plots.WIDTHS-wide))])
        special = any(sides) or 'jetty' in how or not plots.LEAST <= wide/w <= plots.MOST
        if gone is True or special or min(np.hypot(*(here-p)) for p in (plan.START, plan.CROSS)) < 21.:
            return super().house(mesh, at, d, wide, rng, sides, how, row, gone)
        storeys = 3 if rng.random() < how.get('three', .12) else 2
        key, h = self.choose(here, w, storeys, how.get('trade', True))
        if gone:
            self.forgone(h, (*at, 0.), d, row, wide/w)
            return
        if any(self.bare):
            key, h = self.ended(key)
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
            back = np.array([-d[1], d[0]])
            rng, how = self.lone('house', *np.round(here, 2)), town.KINDS[it['kind']]
            low = {'edge': .55, 'lane': .16}.get(it['kind'], 0.)
            storeys = 3 if rng.random() < how['three'] else 1 if rng.random() < low else 2
            key, h = self.choose(here, wide, storeys, how['trade'])
            name = it['name'] or 'Lane'
            if any(earth.inside(town.passage(gate), *(here+2.*back)) for gate in town.GATEWAYS):
                # The others choose their fronts and trades as if it stood there.
                # Else one gate would change shops at the other end of the city.
                for p in h.shops:
                    shops.settle(self, p, it['at'], d, name, size)
                print('gives way to a gate:', it['name'], np.round(it['at'], 2))
                continue
            self.copy(key, h, it['at'], d, size, meshes.setdefault((it['row'], name), kit.Mesh()), name)
        for (row, name), mesh in meshes.items():
            self.part(f'Shops of {name} {row}', mesh)
        near = np.array(self.gaps_of_copies)
        print('houses', len(rows), 'of', len(self.kinds), 'kinds; nearest copy', np.quantile(near, [0., .01, .05, .5]).round(1))

    def close(self):
        """The churchyard of the Minster, see close.py."""
        self.yard = close.Yard(self)
        self.yard.build()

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

    def hedged(self, at, way, out, long=26.):
        """A dead hedge goes on from the fence beside a gate until it meets a house
        or has gone so far, bending out into the field. A gate that stands alone in a
        meadow would keep nobody and nothing out."""
        rng = self.lone('hedge', *np.round(at, 1))
        houses = np.array([(f[0], f[1], max(f[4], f[5])) for f in self.footprints])
        turn, s, p = 0., 0., np.array(at, float)
        while s < long:
            turn = np.clip(turn+rng.normal(.015, .05), -.1, .5)
            d = kit.unit(way*np.cos(turn)+out*np.sin(turn))
            q = p+d*1.02
            if (np.hypot(houses[:, 0]-q[0], houses[:, 1]-q[1])-houses[:, 2]).min() < 1.1 or float(self.ground.over(*q[:, None])[0]) < .5:
                break
            k = int(rng.integers(2))
            self.put(f'Dead hedge {k}', lambda: fence.dead_hedge(self.own('dead hedge', k)), q, d)
            p, s = p+d*2.0, s+2.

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
                    self.hedged(c+d*s*max(at-.15, half), d*s, out)
                self.taken.append(land.rectangle(c, d, (half+.6, .12)))
                count += 1
                print('gate', row[0], p)
        print('streets that end at a gate', count)

    def footings(self):
        """What stands on a slope reaches the ground."""
        mesh = kit.Mesh()
        with stone.Coarser(4.):
            built, gone = footing.lay(self, mesh)
        self.part('Footings', mesh, years=1.2)
        print('built on down', len(built), sorted(built, key=lambda q: -q[3])[:8], 'left out over a bank', len(gone))

    # What is woven rod by rod or thatched stalk by stalk, and stands in few places: one
    # shape of each has to do.
    ONCE = 'Stall baskets', 'Stall fruit', 'Stack'

    def thrift(self):
        """Copies of the second shape of a few costly things become copies of the first."""
        for kind in self.ONCE:
            if f'{kind} 0' in self.stock and f'{kind} 1' in self.stock:
                self.patches[f'{kind} 0'].extend(self.patches.pop(f'{kind} 1'))
                del self.stock[f'{kind} 1']
        # The last piece beside a gate across a street may end in the hall of the corner house.
        halls = [np.array(h.shapes([(.1, .1, h.plan.wide-.1, h.plan.deep-.1)])[0]) for h in self.homes]
        near = build.cKDTree([q.mean(0) for q in halls])
        for name, rows in self.patches.items():
            if name.startswith('Paling'):
                rows[:] = [r for r in rows if not any(earth.inside(halls[i], *np.array(r[:2])[:, None])[0] for i in near.query_ball_point(r[:2], 7.))]

    # every tree and bush, as soon as somebody has asked for them
    stems = None

    def bounds(self):
        """Fences where the open ground ends at nothing."""
        def paling_(at, d, long):
            # Many lengths, so that none has to be drawn out and stands higher than the next.
            size = min((.5, .6, .8, 1., 1.3, 1.6, 2.), key=lambda q: abs(np.log(q/long)))
            name = f'Paling {10*size:.0f} {int(size) % 3}'
            self.prototype(name, lambda: paling(self.own(name), size)).append(
                [*at, float(self.land_height(*at[:, None])[0])-.05, float(np.arctan2(d[1], d[0])), long/size, 0., 0.])

        def hedge(at, d, long):
            k = int(self.lone('hedge', *np.round(at, 1)).integers(2))
            self.prototype(f'Dead hedge {k}', lambda: fence.dead_hedge(self.own('dead hedge', k))).append(
                [*at, float(self.land_height(*at[:, None])[0]), float(np.arctan2(d[1], d[0])), long/1.92, 0., 0.])
        _, deep = self.waters()
        boxes = self.ground.barriers(self.closed+self.taken, [q for q, _ in self.floors])
        bounds.close(self, boxes, deep, paling_, hedge)

    # walls and rivers

    def city_wall(self, rng):
        """The walls beside Monk Bar are like all others here, see circuit."""

    def circuit(self):
        """The walls round the city, their towers and their great gates."""
        long, count = 8., 6
        for name, line in dict(town.masonry(), west=plan.WALL_NW, east=plan.WALL_SE).items():
            line = np.array(line, float)
            s = earth.along(line)
            for i, (a, d, n, size) in enumerate(town.pieces(line, long)):
                ends = self.ground.fields(*(a+d*np.linspace(0., n*size*long, n+1)[:, None]).T)
                for j in range(n):
                    p = a+d*(j+.5)*size*long
                    k = (i*7+j) % count
                    # Without a bank it stands on the ground and is not as high.
                    low = name in town.LOW
                    z = .5*(ends[j]+ends[j+1])-6.*(size-1.)-1.9*low
                    # Where the bank goes down to a gate, so do the stones.
                    t = np.linspace(-.5, .5, 17)
                    q = (p+d*(t*size*long)[:, None])[:, None]+np.array([-.7, .7])[:, None]*np.array([-d[1], d[0]])
                    bare = self.ground.height(*q.reshape(-1, 2).T).reshape(-1, 2).min(1)-z-t*(ends[j+1]-ends[j])
                    if low:
                        kind, make = 'Low curtain', lambda: self.aged(self.curtain(0, long, .9), 1.9)
                    elif bare.min() < 2.75*size:
                        kind, make = f'Deep curtain {k % 2}', lambda: self.aged(self.curtain(k % 2, long, -1.), .1)
                    else:
                        kind, make = f'Curtain {k}', lambda: self.aged(self.curtain(k, long))
                    self.prototype(kind, make).append(
                        [*p, z, float(np.arctan2(d[1], d[0])), size, *(d*(ends[j+1]-ends[j])/(size*long))])
            # Nobody had measured from one tower to the next.
            own, t = self.own('towers', name), 30.
            while (t := t+own.uniform(30., 82.)) < s[-1]-20.:
                p = np.array([np.interp(t, s, line[:, k]) for k in (0, 1)])
                d = line[min(np.searchsorted(s, t), len(line)-1)]-line[np.searchsorted(s, t)-1]
                if min(np.hypot(*(p-at)) for at, _, _ in earth.GATES) < 30.:
                    continue
                k = int(own.integers(3))
                self.prototype(f'Wall tower {k}', lambda: self.aged(self.wall_tower(k))).append(
                    [*p, float(self.ground.fields(*p[:, None])[0]), float(np.arctan2(d[1], d[0])), own.uniform(.9, 1.12), 0., 0.])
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
            self.prototype('Postern', lambda: self.aged(self.small_gate(), 0.)).append(
                [*at, z, float(np.arctan2(d[1], d[0])), 1., 0., 0.])

    @staticmethod
    def aged(mesh, floor=3.4):
        """floor is where the bank or the ground lies against these stones."""
        build.weather.age(mesh, lambda x, y: 0.*np.asarray(x)+floor, years=1.4)
        return mesh

    def curtain(self, k, long, low=None):
        mesh = kit.Mesh()
        with stone.Coarser(2. if low is None else 3.2):
            gate.curtain(mesh, self.own('curtain', k), [(-.5*long-.02, 0.), (.5*long+.02, 0.)], None, low=(2.2, 2.8) if low is None else (low, low))
        # Stone at both ends, for where the next piece is thinner.
        foot = 2.2 if low is None else low
        for s in (-1., 1.):
            x = s*(.5*long-.025)
            q = [[x, -.585*s, foot], [x, .585*s, foot], [x, .585*s, gate.WALK+.01], [x, -.585*s, gate.WALK+.01]]
            kit.flat(mesh, q, gate.LIME*.8, 'limestone')
        return mesh

    def wall_tower(self, k):
        """A round tower that stands half out of the wall, open to the city."""
        mesh, rng = kit.Mesh(), self.own('tower', k)
        gate.drum(mesh, np.array([0., .9, 0.]), 3.1, -1.6, 7.6+.4*k, rng, course=(.2, .33), cell=.2)
        gate.crown(mesh, np.array([0., .9, 0.]), 3.1, 7.6+.4*k, .95, 9, rng, .36)
        return mesh

    # the street is as wide before these as their walls are
    GATES = 'Bar below', 'High bar', 'Low bar', 'Postern'

    def site(self):
        self.taken += solids.footprints(self, self.GATES)
        return super().site()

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
        for line, half, speed in ((town.OUSE, town.OUSE_HALF, .42), (town.FOSS, town.FOSS_HALF, .16),
                                  *((q, h, .42 if big else .16) for q, h, big in town.FURTHER)):
            it = water.way.Line(plan.resample(line, 2.))
            it.metres = it.metres*np.linalg.norm(np.diff(it.points, axis=0), axis=1).mean()
            wide = np.interp(it.metres, earth.along(line), half)
            level = town.OUSE_WATER if speed > .3 else np.where(it.metres < town.DAM, town.POOL_WATER, town.FOSS_WATER)
            if line[0][1] < -1100. and speed < .3:
                # The Foss falls into the Ouse.
                level = np.linspace(town.FOSS_WATER, town.OUSE_WATER-.02, len(wide))
            if line is town.FOSS:
                self.dam(it)
            t = np.array([-1., -.93, -.86, -.7, -.35, 0., .35, .7, .86, .93, 1.])
            run, off = np.repeat(it.metres, len(t)), (t*(wide[:, None]+1.6)).ravel()
            z = np.repeat(np.broadcast_to(level, len(wide)), len(t)).astype(float)
            z[np.tile(abs(t) == 1., len(wide))] -= .25
            sheets.append((water.beside(it, run, off), z, water.grid(len(wide), len(t)), water.RIVER,
                           speed*(1.-.8*np.tile(abs(t), len(wide))**4)+.02, (run, off)))
        water.lend(self, self.ground, 'Rivers', sheets)

    def dam(self, river):
        """What holds the pool, where the water falls from one row to the next."""
        k = int(np.searchsorted(river.metres, town.DAM))
        a, b = river.points[k-1:k+1]
        d = build.kit.unit(b-a)
        e = np.array([-d[1], d[0]])
        s = np.arange(-40., 40.1, .5)
        # from one bank to the other, and a little into both
        land_ = self.ground.height(*(.5*(a+b)+s[:, None]*e).T) > town.POOL_WATER+.9
        lo, hi = s[land_ & (s < 0.)].max()-1., s[land_ & (s > 0.)].min()+1.
        mid = .5*(a+b)+.5*(lo+hi)*e
        deep = [town.POOL_WATER-float(self.ground.height(*(mid+u*d)[:, None])[0]) for u in (-3.5, 4.)]
        self.prototype('Dam', lambda: self.settled(dam.make(self.own('dam'), hi-lo, deep))).append(
            [*mid, town.POOL_WATER, float(np.arctan2(e[1], e[0])), 1., 0., 0.])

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
        # The other streets have two loads of stone, and less lies there.
        two = .06, None, .85
        # Of the churchyard only the way to the door is paved.
        green = lambda x, y: close.inside(x, y) & ~g.plan.stones(x, y)
        self.pave(g.fine, lambda x, y: ~old(x, y) & g.within(x, y, 0.) & ~green(x, y), much=.45, kinds=two)
        bare = [np.array(q, float) for q in (*(town.PLACES[name] for name in town.BARE), *swims.places(1.1).values())]
        self.pave(g.wide, lambda x, y: ~g.within(x, y, 0.) & ~self.on_bridge(x, y) & ~green(x, y) & ~np.any([earth.inside(q, x, y) for q in bare], 0),
                  much=.45, kinds=two)

    def furnished(self):
        out = super().furnished()
        for name, kind, wide, line in town.STREETS:
            if kind in ('main', 'street', 'lane'):
                left, right = town.sides(line, wide)
                out += [(name, left, 'R'), (name, right, 'L')]
        return out

    def strands(self):
        """Stones on the slips down to the rivers, thrown there so that nobody sinks in, and
        what grows on the cut banks beside them."""
        rng, g, made = self.own('strands'), self.ground, 0
        cobbles = sorted(n for n in self.stock if n.startswith('Loose cobbles'))
        flat = sorted(n for n in self.stock if n.startswith('Field stones'))
        for river, head, way, bank in swims.SLIPS.values():
            side = np.array([-way[1], way[0]])
            water = float(swims.level(river, swims.run(river, *head[:, None])[1])[0])

            def lay(much, wide, names, size, over=-.45, share=.7, seed=0):
                nonlocal made
                n = int(much*(bank+2.)*(wide[1]-wide[0])*(1 if wide[0] < 0. else 2))
                s, off = rng.uniform(-1., bank+1., n), rng.uniform(*wide, n)*(1. if wide[0] < 0. else rng.choice([-1., 1.], n))
                x, y = (head+s[:, None]*way+off[:, None]*side).T
                patch = weather.noise(np.column_stack([x, y, 0.*x]), 1.5, 661+seed)
                z = g.height(x, y)
                dx, dy = g.slope(x, y, .25)
                on = (patch > np.quantile(patch, 1.-share)) & (z > water+over) & (np.hypot(dx, dy) < 1.9) & ((wide[0] < 0.) | ~g.within(x, y, .1))
                less = np.minimum(1., 1.38/np.maximum(np.hypot(dx, dy), .1))
                for k in np.flatnonzero(on):
                    name = names[int(rng.integers(len(names)))]
                    row = [x[k], y[k], z[k]-.12*(1.-less[k]), rng.uniform(0., 6.28), rng.uniform(*size), dx[k]*less[k], dy[k]*less[k]]
                    (self.patches[name] if name in self.patches else self.borrow(name)).append(row)
                    if name in self.looks:                 # as one of those in the streets
                        self.looks[name].append(self.looks[name][int(rng.integers(len(self.looks[name])))])
                made += int(on.sum())
            half = swims.HALF
            lay(58., (-half, half), cobbles, (.9, 1.6))
            if flat:
                lay(1.2, (-half, half), flat, (.7, 1.1), seed=1)
            lay(3.4, (half+.1, 8.5), [f'Banks | Spent grass {k:02}' for k in (1, 2, 3)], (.5, .9), .25, .72, 2)
            lay(2.2, (half+.1, 8.5), [f'Banks | Sedge {k:02}' for k in (1, 2, 3)], (.7, 1.1), .02, .5, 3)
            lay(.5, (half+.3, 8.5), [f'Banks | Curled dock {k:02}' for k in (1, 2, 3)], (.6, .95), .5, .6, 4)
        print('on the slips', made)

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
        self.strands()
        self.yard.sward()

    def many(self, name, make, at, along, scale=1., lift=0., tilt=True):
        """Set copies of a thing on the ground, all at once."""
        at = np.asarray(at, float).reshape(-1, 2)
        if not len(at):
            return
        along = np.broadcast_to(np.asarray(along, float), at.shape)
        z = self.ground.height(*at.T)+lift
        dx, dy = self.ground.slope(*at.T, .4) if tilt else (0.*z, 0.*z)
        rows = np.column_stack([at, z, np.arctan2(along[:, 1], along[:, 0]), np.broadcast_to(scale, z.shape), np.clip(dx, -1., 1.), np.clip(dy, -1., 1.)])
        self.prototype(name, lambda: self.used(make(), name)).extend(rows.tolist())

    HALLS = 5

    @staticmethod
    def makes():
        """What stands about in yards, each with how it is made."""
        return {'Cask': build.street.cask, 'Logs': build.street.logs, 'Basket': build.street.basket, 'Midden': stamford.midden,
                'Well': market.well, 'Washing': garden.washing, 'Stack': garden.stack, 'Lean-to': garden.lean_to}

    def masons(self):
        masons.build(self)

    def backs(self):
        """Yards, sheds, gardens, orchards and paddocks behind the houses, and the
        courts of the closes, see backs.py."""
        g = self.ground
        sheds = [garden.shed(self.lone('shed', k), k) for k in range(garden.SHEDS)]
        halls = [self.plain(k) for k in range(self.HALLS)]
        gates = dict(self.gates, Minster=[(-216, -151), (-150, -33), (-306, -98)], Abbey=[(-470, 10), (-560, 96)], Castle=[(-41, -758)])
        walls = [(line, 1.6) for line in (landmarks.ABBEY, landmarks.BAILEY+landmarks.BAILEY[:1])]
        walls += [(town.CLOSES[k]+town.CLOSES[k][:1], .8) for k in landmarks.CLOSED]
        walls += [(line, 1.6) for line in town.LOW.values()]
        it = backs.Plan(self.footprints, *backs.maps(g), town.CLOSES, gates, self.taken+[self.prison], walls, [[(q[0], q[1]) for q in rows] for rows in (sheds, halls)],
                        town.TRODDEN)
        g.plan = it
        for k, (_, _, h) in enumerate(sheds):
            self.prototype(f'Shed {k:02}', lambda: h.mesh)
        for q in it.sheds:
            sort, k, d, size = q['sort'], q['kind'], q['along'], q['scale']
            wide, deep, h = (sheds, halls)[sort][k]
            name = f'Shed {k:02}' if sort == backs.SHED else f'House {k:02}'
            ring = q['at']+np.array([[s*.5*wide*size, t*.5*deep*size] for s in (-1, 0, 1) for t in (-1, 1)])@np.array([d, [-d[1], d[0]]])
            z = g.height(*ring.T)
            z = float(.5*z.max()+.5*z.mean())-.1
            o = q['at']-d*.5*wide*size-np.array([-d[1], d[0]])*.5*deep*size
            self.patches[name].append([*o, z, float(np.arctan2(d[1], d[0])), size, 0., 0.])
            boards = float(k >= garden.SHEDS-garden.SHEDS//3) if sort == backs.SHED else 0.
            self.looks.setdefault(name, []).append(self.look(q['at'], 16., boards).number())
            self.lived_in(h, np.array([*o, z]), d, size)
        rows = np.array(it.fences)
        r = backs.dice(np.arange(len(rows)), 501)
        for size in backs.PIECE[backs.PALE]:
            for k in range(3):
                on = (rows[:, 4] == backs.PALE) & (rows[:, 5] == size) & (np.floor(r*3.) == k)
                self.many(f'Paling {10*size:.0f} {k}', lambda: paling(self.own('paling', int(10*size), k), size), rows[on, :2], rows[on, 2:4])
        for k in range(2):
            on = (rows[:, 4] == backs.HURDLE) & (np.floor(r*2.) == k)
            self.many(f'Hurdle {k}', lambda: build.street.hurdle(self.own('hurdle', k)), rows[on, :2], rows[on, 2:4])
            on = (rows[:, 4] == backs.HEDGE) & (np.floor(r*2.) == k)
            self.many(f'Dead hedge {k}', lambda: fence.dead_hedge(self.own('dead hedge', k)), rows[on, :2], rows[on, 2:4])
        beds = np.array(it.beds)
        # Nobody digs a bed into the bank of a river or a mound.
        steep = lambda x, y: np.hypot(*g.slope(x, y, .8))
        tilt = np.max([steep(*(beds[:, :2]+t*(.5*beds[:, 4]*beds[:, 5])[:, None]*beds[:, 2:4]).T) for t in (-1., 0., 1.)], 0)
        beds = beds[tilt < .32]
        i, j = np.nonzero(np.isin(it.use, (backs.BED, backs.YARD, backs.PATH)))
        x, y = (it.lower+(np.stack([i, j], 1)+.5)*backs.STEP).T
        near = np.flatnonzero((it.use[i, j] == backs.BED) | (g.deep(x, y) < 14.))
        near = near[steep(x[near], y[near]) > .34]
        it.use[i[near], j[near]] = backs.GRASS
        what = np.array([garden.CROPS.index(garden.crop(q)) for q in backs.dice(beds[:, 6].astype('i8'), 511)])
        turned = np.where(backs.dice(np.arange(len(beds)), 512) < .5, 1., -1.)[:, None]
        for i, crop in enumerate(garden.CROPS):
            for long in backs.BEDS:
                on = (what == i) & (beds[:, 4] == long)
                self.many(f'Bed {crop} {10*long:.0f}', lambda: garden.bed(self.own('bed', crop, int(10*long)), crop, long), beds[on, :2], beds[on, 2:4]*turned[on],
                          beds[on, 5])
        makes = self.makes()
        for i, (kind, at, d, number) in enumerate(it.things):
            r = float(backs.dice(i, 521))
            if kind == 'Tenter':
                # One walker has all his cloth out, the next one none.
                k = int(np.searchsorted([.30, .62, .78, .91], .75*float(backs.dice(number, 522))+.25*r))
                self.many(f'Tenter {k}', lambda: garden.tenter(self.own('tenter', k), garden.CLOTHS[k]), at, d)
            else:
                k = int(2.*r)
                name = 'Well' if kind == 'Well' else f'{kind} {k}'
                self.many(name, lambda: makes[kind](self.own(name)), at, d, .9+.25*float(backs.dice(i, 523)))
        print('behind the houses: sheds and halls', len(it.sheds), 'fences', len(rows), 'beds', len(beds), 'things', len(it.things), 'trees', len(it.trees))

    @staticmethod
    def fewer(trees):
        """Each of these pairs has one shape. Two copies of it would only take
        room on the card."""
        same = {'oak': 'oak-old', 'elm': 'elm-old', 'scrub': 'sloe', 'holly': 'elder', 'bramble': 'sloe',
                'birch-thin': 'birch', 'ash-wide': 'ash'}
        return [dict(it, species=same.get(it['species'], it['species']), scale=it['scale']*(.5 if it['species'] == 'bramble' else 1.)) for it in trees]

    def growth(self):
        """Grass and weeds wherever nothing else stands, last of all."""
        growth.grow(self)

    def lane_trees(self):
        return self.fewer(super().lane_trees())

    def trees(self):
        if self.stems is None:
            self.stems = self.wood()
        return self.stems

    def wood(self):
        out = self.fewer(super().trees())
        g, it = self.ground, self.ground.plan
        rows = [(p, backs.ORCHARD, n) for p, n in it.trees]+self.banks()+self.roadsides()+self.field_hedges()
        at = np.array([p for p, _, _ in rows])
        kinds = {backs.ORCHARD: (['thorn-open', 'elder', 'hazel', 'elm-young', 'ash-young', 'sloe'], [.44, .16, .14, .12, .06, .08], .68, 1.05),
                 'bank': (['alder', 'sallow', 'willow', 'thorn'], [.40, .42, .08, .10], .55, 1.05),
                 'road': (['sloe', 'hazel', 'thorn-open', 'thorn', 'elder', 'ash-young', 'elm-young'], [.38, .24, .10, .12, .08, .04, .04], .7, 1.1)}
        z = g.height(*at.T)
        for i, ((x, y), sort, _) in enumerate(rows):
            r = [float(backs.dice(i, 531, k)) for k in range(3)]
            names, share, least, most = kinds[sort]
            out.append(dict(species=names[min(int(np.searchsorted(np.cumsum(share), r[0])), len(names)-1)],
                            root=[round(float(x), 3), round(float(y), 3), round(float(z[i])-.05, 3)],
                            angle=round(6.28*r[1]-3.14, 3), scale=round(least+(most-least)*r[2], 3)))
        out += self.yard.trees()
        print('trees', len(out), 'in the plots', len(it.trees), 'by the rivers and roads', len(rows)-len(it.trees))
        return out

    def banks(self):
        """Alders and sallows along the rivers, in clumps, where no one has cut
        them, and wet woodland where the Foss comes from."""
        g, rng, out = self.ground, self.own('banks'), []
        for line, half, much in ((town.OUSE, town.OUSE_HALF, .55), (town.FOSS, town.FOSS_HALF, .62), *((q, h, .75) for q, h, _ in town.FURTHER)):
            line = np.asarray(line, float)
            s = earth.along(line)
            t = np.arange(3., s[-1], 2.6)
            for side in (-1., 1.):
                p = np.stack([np.interp(t, s, line[:, k]) for k in (0, 1)], 1)
                d = build.kit.unit(np.stack([np.interp(t+4., s, line[:, k])-np.interp(t-4., s, line[:, k]) for k in (0, 1)], 1))
                wet = much > .7 and line[0][0] > 200.
                off = np.interp(t, s, np.broadcast_to(half, len(line)))+rng.uniform(-1., 6. if not wet else 26., len(t))
                p = p+side*np.stack([-d[:, 1], d[:, 0]], 1)*off[:, None]
                clump = build.land.noise(np.column_stack([p, 0.*t]), 34., 541)
                on = (rng.random(len(t)) < much*(1. if wet else smooth((clump-.38)/.2))) & (g.away(*p.T) > 8.) & (swims.by(*p.T) > 12.)
                over = g.over(*p.T)
                on &= (over > .35) & (abs(g.wall_side(*p.T)[1]) > 17.) & ((over < 7.) | wet)
                out += [(q, 'bank', 0) for q in p[on] if not self.near_building(q)]
        return out

    def roadsides(self):
        """Hedges on both sides of the roads into the country, with gaps."""
        g, rng, out = self.ground, self.own('roadsides'), []
        for line in town.ROADS:
            line = np.asarray(line, float)
            s = earth.along(line)
            t = np.arange(16., s[-1], 1.7)
            for side in (-1., 1.):
                p = np.stack([np.interp(t, s, line[:, k]) for k in (0, 1)], 1)
                d = build.kit.unit(np.stack([np.interp(t+4., s, line[:, k])-np.interp(t-4., s, line[:, k]) for k in (0, 1)], 1))
                p = p+side*np.stack([-d[:, 1], d[:, 0]], 1)*(5.4+rng.normal(0., .35, len(t)))[:, None]
                gap = build.land.noise(np.column_stack([p, 0.*t]), 46., 551+int(side))
                on = (gap > .40) & (rng.random(len(t)) < .9) & (g.away(*p.T) > 4.) & (g.over(*p.T) > 2.) & (g.wall_side(*p.T)[1] > 26.)
                on &= (g.road(*p.T) > 4.) & (g.plan.at(*p.T) == 0)
                out += [(q, 'road', 0) for q in p[on] if not self.near_building(q)]
        return out

    def outside(self, x, y, least=46., more=-2.):
        """Where fields lie on the map of the city, and more metres round it."""
        g = self.ground
        on = (x > town.LOWER[0]-more) & (x < town.UPPER[0]+more) & (y > town.LOWER[1]-more) & (y < town.UPPER[1]+more)
        on &= g.plan.at(x, y) == 0
        some = np.flatnonzero(on)
        x, y = x[some], y[some]
        ok = (g.wall_side(x, y)[1] > least) & (g.away(x, y) > 6.) & (g.over(x, y) > 5.) & (g.road(x, y) > 6.5)
        if self.lane is not None:
            ok &= ~self.covered(x, y, 0.)
        on[some] = ok
        return on

    def field_hedges(self):
        """Thorn and hazel round some of the furlongs, most of all where beasts
        graze, with an ash or an elm here and there."""
        x, y = (q.ravel() for q in np.meshgrid(np.arange(*[town.LOWER[0], town.UPPER[0]], 1.6), np.arange(town.LOWER[1], town.UPPER[1], 1.6), indexing='ij'))
        f = country.furlongs(x+build.way.YORK[0], y+build.way.YORK[1])
        i, j = np.floor(x/1.6).astype('i8'), np.floor(y/1.6).astype('i8')
        main, _, own = country.lies(f)
        gap = build.land.noise(np.column_stack([x, y, 0.*x]), 52., 561)
        on = (f['edge'] < 1.0) & (backs.dice(i, j, 562) < .52) & (gap > .42) & ((main == 4) | (own*13. % 1. < .16))
        x, y = x[on], y[on]
        on = self.outside(x, y)
        return [(q, 'road', 0) for q in np.column_stack([x, y])[on] if not self.near_building(q)]

    def sheet(self, x, y):
        """The height and the slope of the ground as its coarse sheets draw it."""
        g = self.ground
        (a, b), (c, d) = town.LOWER, town.UPPER
        inner = (x > a+8.) & (x < c-8.) & (y > b+8.) & (y < d-8.)
        dx, dy = g.slope(x, y, 2.)
        z = g.height(x, y)-.08
        u, v = (x[~inner]+1504.)/16., (y[~inner]+1696.)/16.
        i, j = np.floor(u), np.floor(v)
        u, v = u-i, v-j
        at = [g.height(-1504.+16.*(i+k), -1696.+16.*(j+n)) for k, n in ((0, 0), (1, 0), (1, 1), (0, 1))]
        right = u >= v
        dx[~inner] = np.where(right, at[1]-at[0], at[2]-at[3])/16.
        dy[~inner] = np.where(right, at[2]-at[1], at[3]-at[0])/16.
        z[~inner] = at[0]+16.*(dx[~inner]*u+dy[~inner]*v)-.45
        return z, dx, dy

    def furrows(self):
        """Green lines between the strips. The ground has cells of four metres and
        more there, too wide to draw them."""
        long, more = 11.4, 240.
        off = np.array(build.way.YORK[:2], float)
        out = []
        ys = np.arange(town.LOWER[1]-more, town.UPPER[1]+more, 1.)
        for x0 in np.arange(town.LOWER[0]-more, town.UPPER[0]+more, 120.):
            x, y = (q.ravel() for q in np.meshgrid(np.arange(x0, x0+120., 1.), ys, indexing='ij'))
            ask = lambda x, y: country.furlongs(x+off[0], y+off[1])
            f = ask(x, y)
            main = country.lies(f)[0]
            on = (np.minimum(f['across'], 1.-f['across']) < .055) & (f['edge'] > 4.) & (main != 4)
            x, y, f = x[on], y[on], {k: v[on] for k, v in f.items()}
            # which way they run
            h = .25
            east, north = ask(x+h, y), ask(x, y+h)
            whole = lambda q: (q['strip']+q['across'])
            slope = np.stack([whole(east)-whole(f), whole(north)-whole(f)], 1)/h
            size = np.hypot(*slope.T)
            on = (size > .04) & (size < .25) & (east['name'] == f['name']) & (north['name'] == f['name'])
            x, y, slope, size = x[on], y[on], slope[on], size[on]
            f = {k: v[on] for k, v in f.items()}
            miss = np.where(f['across'] < .5, f['across'], f['across']-1.)
            p = np.column_stack([x, y])-slope*(miss/size**2)[:, None]
            d = np.column_stack([-slope[:, 1], slope[:, 0]])/size[:, None]
            d *= np.where(d[:, 0]+.37*d[:, 1] < 0., -1., 1.)[:, None]
            # one piece for each stretch of its line
            lean = np.where(abs(d@[np.cos(country.LEAN), np.sin(country.LEAN)]) > .7, country.LEAN, country.LEAN+.5*np.pi)
            s = (p[:, 0]*np.cos(lean)+p[:, 1]*np.sin(lean))/long
            line = np.rint(f['strip']+np.where(miss < 0., 1., 0.)).astype('i8')
            some = abs(s-np.floor(s)-.5) < .5/long+.02
            key = np.stack([f['name'], line, np.floor(s).astype('i8')], 1)[some]
            _, first = np.unique(key, axis=0, return_index=True)
            # Here and there one of them has been ploughed in.
            # and in some furlongs few of them are green.
            name = f['name'][some][first]
            left = backs.dice(name, line[some][first], 591) < .30+.62*backs.dice(name, 0*name, 593)
            out.append(np.column_stack([p[some][first], d[some][first]])[left])
        out = np.concatenate(out)
        out = out[self.outside(out[:, 0], out[:, 1], 44., more)]
        out = out[self.ground.meadow(out[:, 0], out[:, 1]) < .4]
        for t in (-5., 5.):
            q = out[:, :2]+t*out[:, 2:]
            out = out[(self.ground.road(*q.T) > 3.6) & (self.ground.over(*q.T) > 2.) & (self.ground.lap(*q.T) > 3.)]
        # Where a line ends its last piece runs out.
        tree = cKDTree(out[:, :2])
        on, back = (tree.query(out[:, :2]+t*long*out[:, 2:], distance_upper_bound=2.5)[0] < 2.5 for t in (1., -1.))
        out[on & ~back, 2:] *= -1.
        r = backs.dice(np.arange(len(out)), 592)
        z, dx, dy = self.sheet(*out[:, :2].T)
        rows = np.column_stack([out[:, :2], z, np.arctan2(out[:, 3], out[:, 2]), 0.*z+1., dx, dy])
        for name, some, count, last in (('Furrow', on & back, 4, 0), ('Last furrow', on ^ back, 2, 1), ('Lone furrow', ~on & ~back, 1, 2)):
            for k in range(count):
                here = some & (np.floor(count*r) == k)
                if here.any():
                    self.prototype(f'{name} {k}', lambda: garden.furrow(self.own(name, k), last)).extend(rows[here].tolist())
        print('furrows', len(out))

    def fields(self):
        """Stooks on the stubble that one sees from the walls, and rushes and
        sedges along the rivers."""
        g, rng = self.ground, self.own('fields')
        x, y = (q.ravel() for q in np.meshgrid(np.arange(town.LOWER[0], town.UPPER[0], 1.), np.arange(town.LOWER[1], town.UPPER[1], 1.), indexing='ij'))
        a, b = x+build.way.YORK[0], y+build.way.YORK[1]
        # one row in the middle of each strip, every ten metres or so along it
        lean = country.LEAN
        u, v = a*np.cos(lean)+b*np.sin(lean), b*np.cos(lean)-a*np.sin(lean)
        along = np.minimum(u % 2.6, v % 2.6) < 1.
        x, y, a, b, u, v = (q[along] for q in (x, y, a, b, u, v))
        f = country.furlongs(a, b)
        # Each strip begins where it likes and has sheaves enough for its own distance.
        own = [backs.dice(f['name'], f['strip'].astype('i8'), k) for k in (572, 573)]
        step = 8.5+7.*own[0]
        on = np.minimum((u+90.*own[1]) % step, (v+90.*own[1]) % step) < 1.
        x, y, a, b = x[on], y[on], a[on], b[on]
        f = {k: q[on] for k, q in f.items()}
        _, crop, _ = country.lies(f)
        strip = backs.dice(f['name'], f['strip'].astype('i8'), 571)
        # Some of it has been carted off already, from one end of the strip on.
        led = build.land.noise(np.column_stack([x, y, 0.*x]), 48., 574)
        on = (crop <= 1) & (abs(f['across']-.5) < .10) & (f['edge'] > 5.) & (strip < .50) & (led > .43)
        x, y = x[on], y[on]
        on = self.outside(x, y, 52.) & (g.meadow(x, y) < .3)
        p = np.column_stack([x, y])[on]
        # A row that runs along the strip is thinned to its distance.
        keep, taken = [], {}
        for n, q in enumerate(p):
            key = tuple(np.floor(q/8.).astype(int))
            if all(np.hypot(*(q-r)) > 8. for u in (-1, 0, 1) for v in (-1, 0, 1) for r in taken.get((key[0]+u, key[1]+v), ())):
                taken.setdefault(key, []).append(q)
                keep.append(n)
        p = p[keep]
        p = p+rng.normal(0., .55, p.shape)
        turn = rng.normal(lean, .45, len(p))
        for k in range(3):
            on = np.arange(len(p)) % 3 == k
            self.many(f'Stook {k}', lambda: garden.stook(self.own('stook', k), 3+k % 2), p[on], np.column_stack([np.cos(turn), np.sin(turn)])[on],
                      rng.uniform(.82, 1.16, on.sum()))
        self.furrows()
        made = 0
        for line, half in ((town.OUSE, town.OUSE_HALF), (town.FOSS, town.FOSS_HALF), *((q, h) for q, h, _ in town.FURTHER)):
            line = np.asarray(line, float)
            s = earth.along(line)
            t = np.repeat(np.arange(1., s[-1], .8), 2)
            for side in (-1., 1.):
                q = np.stack([np.interp(t, s, line[:, k]) for k in (0, 1)], 1)
                d = build.kit.unit(np.stack([np.interp(t+4., s, line[:, k])-np.interp(t-4., s, line[:, k]) for k in (0, 1)], 1))
                off = np.interp(t, s, np.broadcast_to(half, len(line)))+rng.uniform(-3.5, 2.5, len(t))
                q = q+side*np.stack([-d[:, 1], d[:, 0]], 1)*off[:, None]
                over = g.over(*q.T)
                much = build.land.noise(np.column_stack([q, 0.*t]), 13., 581)
                on = (over > -.35) & (over < 1.3) & (rng.random(len(t)) < .95*smooth((much-.44)/.16)) & (g.away(*q.T) > 5.) & (swims.by(*q.T) > 9.)
                q, over = q[on], over[on]
                z = g.height(*q.T)
                for name in ('Banks | Rush sprays', 'Banks | Sedge', 'Banks | Curled dock'):
                    mine = backs.dice(np.arange(len(q)), 582+int(side))
                    mine = (mine < .5) if 'Rush' in name else (mine >= .5) & ((mine < .88) | (over < .5)) if 'Sedge' in name else (mine >= .88) & (over >= .5)
                    for k in range(3):
                        some = np.flatnonzero(mine)[k::3]
                        self.borrow(f'{name} {k+1:02}').extend(np.column_stack([q[some], z[some]-.02, rng.uniform(0., 6.28, len(some)), rng.uniform(.8, 1.35, len(some)),
                                                                                0.*some, 0.*some]).tolist())
                        made += len(some)
        print('stooks', len(p), 'rushes and sedges', made)

    def near_building(self, q, room=2.6):
        if not hasattr(self, '_boxes'):
            self._boxes = np.array([(f[0], f[1], np.hypot(f[4], f[5])) for f in self.footprints])
        return bool((np.hypot(self._boxes[:, 0]-q[0], self._boxes[:, 1]-q[1])-self._boxes[:, 2]).min() < room)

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
    def settled(mesh, floor=0.):
        build.weather.age(mesh, lambda x, y: 0.*np.asarray(x)+floor, years=1.2)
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


STEPS = ('rows', 'lady_row', 'churches', 'walls', 'precincts', 'market', 'well', 'kidcote', 'parishes', 'streets', 'close', 'gardens',
         'field_gates', 'great_houses', 'circuit', 'bridges', 'rooms', 'rivers', 'quays', 'markets', 'furniture', 'masons', 'backs', 'paving', 'sward', 'country', 'fields', 'footings', 'thrift', 'bounds', 'growth')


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
