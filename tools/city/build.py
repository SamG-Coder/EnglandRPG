"""Build the first quarter of York: out/york/york.json with its payload and maps.
whole.py goes on from here and builds the whole city.

    python tools/city/build.py [FOLDER]

Everything is made here from numbers. The materials are the village's own
maps, copied by name, so that both places are made of the same stuff."""
import json
import shutil
import sys
import time
import zlib
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'way')]
import church  # noqa: E402
import doors  # noqa: E402
import fabric  # noqa: E402
import floor  # noqa: E402
import front  # noqa: E402
import gaol  # noqa: E402
import gate  # noqa: E402
import grain  # noqa: E402
import ground as land  # noqa: E402
import house  # noqa: E402
import household  # noqa: E402
import inn  # noqa: E402
import kit  # noqa: E402
import land as way_land  # noqa: E402
import lane  # noqa: E402
import water as lane_water  # noqa: E402
import market  # noqa: E402
import minster  # noqa: E402
import minster_goods  # noqa: E402
import mire  # noqa: E402
import people  # noqa: E402
import plan  # noqa: E402
import roof  # noqa: E402
import solids  # noqa: E402
import shops  # noqa: E402
import signs  # noqa: E402
import stone  # noqa: E402
import setts  # noqa: E402
import street  # noqa: E402
import way  # noqa: E402
import weather  # noqa: E402
import within  # noqa: E402
import wood  # noqa: E402
from kit import UP  # noqa: E402

# The prepared village lends its maps, trees and sky.
VILLAGE = Path(sys.argv[2] if len(sys.argv) > 2 else 'out/holding/village')


class Village:
    """Things that the prepared village lends, corner for corner."""

    def __init__(self):
        head = VILLAGE.with_suffix('.json').read_text(encoding="utf8")
        data = json.JSONDecoder()
        self.count, self.faces = (int(head[head.index(k)+len(k):].split(',')[0].strip(' :'))
                                  for k in ('"vertices"', '"triangles"'))
        rows, _ = data.raw_decode(head, head.index('[', head.index('"parts"')))
        self.rows, self.roles, start = {}, {}, 0
        for row in rows:
            self.rows[row['name']] = start, row['triangles']
            self.roles[row['name']] = row['role']
            start += row['triangles']
        self.light, _ = data.raw_decode(head, head.index('[', head.index('"light"')))

    def part(self, name, last=0):
        """The corners and faces of a part, sixteen numbers to a corner."""
        start, n = self.rows[name] if name else (self.faces-last, last)
        path = VILLAGE.with_suffix('.bin')
        f = np.array(np.memmap(path, '<u4', 'r', offset=self.count*64+12*start, shape=(n, 3)))
        first, end = int(f.min()), int(f.max())+1
        return np.array(np.memmap(path, '<f4', 'r', offset=first*64, shape=(end-first, 16))), f-np.uint32(first)


SIGHT = 95.                      # how far one compares two fronts
MOUTH = 'mouth'                  # why a house is gone


class Numbers:
    """Random numbers that belong to one thing each, whatever is built before it."""

    def __init__(self, seed=1368):
        self.seed = seed

    def lone(self, *words):
        """Random numbers for one place or thing that no other one gets."""
        return np.random.default_rng([self.seed, zlib.crc32(' '.join(map(str, words)).encode())])


class City(Numbers):
    # what its files are called
    name = 'york'
    PLAIN = 36                   # kinds of houses that are only seen from afar

    def __init__(self, folder, seed=1368):
        super().__init__(seed)
        self.folder = Path(folder)
        self.rng = np.random.default_rng(seed)
        self.parts, self.patches, self.stock, self.lent = [], {}, {}, {}
        table = json.loads(VILLAGE.with_suffix('.surfaces.json').read_text(encoding="utf8"))['maps']
        kit.METRES.update({name: row['metres'] for name, row in table.items()})
        # how the copies look, and the roofs and fronts that stand already
        self.looks, self.tops, self.faces, self.gaps = {}, [], [], []
        # where the walls of those pieces are that have copies
        self.solids = {}
        self.ends_book = house.Ends()
        # where each open shop is and what is made there
        self.trades = []
        self.signs, self.ales = [], []
        self.village = Village()
        self.taken, self.footprints, self.gates = [], [], {}
        # the ground of houses that nobody can enter, where a street runs under one
        self.closed = []
        # the leaves of the doors that one can go through, and who lives behind them
        self.hung, self.homes, self.lofts, self.entered = [], [], [], []
        # what people come for: doors, shop boards, stalls and carts
        self.doors, self.counters, self.sellers, self.stalls, self.carts = [], [], [], [], []
        # what shines and smokes, and the parts that shine
        self.smokes, self.lamps, self.fires = [], [], []
        # rooms that one can enter: their floors, their light and their seats
        self.floors, self.interiors, self.seats, self.entries, self.inns = [], [], [], [], []
        self.decks = []          # floors behind walls, that only have a level
        # and parts that turn, see src/motion.rs
        self.roles, self.motions = {}, {}
        self.ground = self.lie()
        self.ground.hung, self.ground.homes = self.hung, self.homes
        # the strip of land with the sunk lane, which the way to the village has too
        self.lane = None

    def lie(self):
        return land.Ground(self.rng)

    def own(self, *words):
        """Random numbers that stay the same when something else changes."""
        return np.random.default_rng([self.seed]+[sum(map(ord, str(w))) for w in words])

    def look(self, at, reach=55., boards=.05):
        """What the roof of a house there is made of. Those round it differ."""
        at = np.asarray(at, float)[:2]
        far = [(np.hypot(*(spot-at)), it) for spot, it in self.tops]
        it = roof.choose(self.lone('roof', *np.round(at, 2)), [q for d, q in far if d < reach], boards)
        while it in [q for d, q in far if d < 55.]:
            it = it._replace(own=it.own % 63+1)
        self.tops.append((at, it))
        return it

    def doubles(self, of=None, reach=SIGHT):
        """How many pairs of fronts, or of roofs, are the same and near each other."""
        of = of or self.faces
        spots = np.array([spot for spot, _ in of])
        ways = [getattr(it, 'signs', (it, )) for _, it in of]
        return sum(ways[i][0] in ways[j] for i in range(len(of)) for j in range(i)
                   if np.hypot(*(spots[i]-spots[j])) < reach)

    def part(self, name, mesh, **aged):
        """Something that stands once. With years its stones have weathered."""
        if aged:
            weather.age(mesh, self.ground.height, **aged)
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

    def foot(self, at, wide):
        """Earth that has gathered round what stands there."""
        rng = self.own('foot', *np.round(at, 1))
        n = int(rng.integers(3))
        self.prototype(f'Skirt {n}', lambda: street.skirt(self.own('skirt', n)))
        z = self.ground.height(*at)
        dx, dy = self.ground.slope(*at)
        self.patches[f'Skirt {n}'].append([*at, float(z), rng.uniform(0., 6.28), wide/.42, float(dx), float(dy)])

    def used(self, mesh, name):
        """The dirt of the street on what stands in it."""
        weather.soil(mesh, self.own('dirt', name), .02)
        return mesh

    def put(self, name, make, at, along=(1., 0.), scale=1., lift=0., tilt=True, half=None):
        """Set one of a kind of thing on the ground."""
        x, y = at[:2]
        z = float(self.ground.height(x, y)) if len(at) < 3 else at[2]
        dx, dy = self.ground.slope(x, y) if tilt else (0., 0.)
        yaw = float(np.arctan2(along[1], along[0]))
        self.prototype(name, lambda: self.used(make(), name)).append(
            [x, y, z+lift, yaw, scale, float(dx), float(dy)])
        if half is not None:
            self.taken.append(land.rectangle(at, along, half))

    def roofed(self, strips, origin, along, look, near=True, size=1.):
        """Lay the strips of a roof. The whole city shares them."""
        a = kit.unit(np.asarray(along, float)[:2])
        turn = np.array([[a[0], -a[1]], [a[1], a[0]]])
        yaw = float(np.arctan2(a[1], a[0]))
        rng = self.lone('strips', *np.round(origin, 2))
        used = {}
        for it in strips:
            # the one of its kind that is farthest away on this slope
            key = it.turned, it.count
            v = 1-used[key] if key in used else int(rng.integers(2))
            used[key] = v
            name = it.name(look, v, near)
            rows = self.prototype(name, lambda: it.make(look, self.lone(name), near))
            at = np.append(turn@it.at[:2], it.at[2])*size+np.asarray(origin, float)
            rows.append([*at, yaw+np.pi*it.turned, size, *(turn@it.rise)])
            self.looks.setdefault(name, []).append(look.number())

    def stand(self, h, origin, along, mesh, row=''):
        mesh.join(h.mesh.placed(origin, along))
        trades = [shops.fit(self, h, p, origin, along, mesh, row) for p in h.shops]
        self.enter(h, origin, along, row, trades)
        self.roofed(h.tiles, origin, along, h.look, h.fine)
        self.lived_in(h, origin, along)

    def opens(self, row, at):
        """Whether the doors of the houses there open."""
        return True

    def enter(self, h, origin, along, row, trades=(), size=1.):
        """Note a house with rooms. It is furnished when all houses stand, for some of
        them reach into each other where a row bends."""
        d = kit.unit(np.asarray(along, float)[:2])
        back = np.array([-d[1], d[0]])
        o = np.asarray(origin, float)
        mid = o[:2]+d*.5*h.wide*size+back*.5*h.deep*size
        ground = land.rectangle(mid, d, (.5*h.wide*size, .5*h.deep*size))
        ale = not h.shops and any(np.hypot(*(q-o[:2]-d*.5*h.wide*size)) < .5*h.wide*size+.4 for q in self.ales)
        goes = h.plan is not None and self.opens(row, mid)
        self.entered.append((h, o, d, trades[0] if trades else None, size, ground, ale, goes))

    def rooms(self):
        """Furnish every house that one can go into: its doors, its floors, what stands
        there and how its light falls."""
        box = [np.array(land.rectangle(f[:2], f[2:4], f[4:6])) for f in self.footprints]
        tree = cKDTree(np.array([q.mean(0) for q in box]))
        walls, why = kit.Mesh(), {}
        for h, o, d, trade, size, ground, ale, goes in self.entered:
            it = None
            if goes:
                ground_ = np.array(ground)
                mid = ground_.mean(0)
                turn = np.stack([d, [-d[1], d[0]]])
                lost = []
                for k in tree.query_ball_point(mid, 11.):
                    both = household.common(ground_, box[k])
                    if both is None or np.abs(box[k].mean(0)-mid).max() < .02:
                        continue
                    q = (both-o[:2])@turn.T/size
                    # They all lean on each other by the width of a hand.
                    if np.ptp(q, 0).min() > .16:
                        lost.append(q)
                it = household.Home(self, h, o, d, size, lost)
                # In a very narrow house they would be a ladder against the wall.
                if it.plan.stairs and it.plan.tread*size < within.LADDER:
                    it.box()
                if not it.whole() and it.why != 'stairs' and it.plan.fire:
                    it.cold()
                if not it.whole() and it.plan.stairs:
                    it.box()
                if not it.whole() and it.plan.fire:
                    it.cold()
                    it.box()
                if not it.whole():
                    why[it.why] = why.get(it.why, 0)+1
                    it = None
            tended = ale or bool(h.shops)
            if h.plan:
                doors.hang(self, h, o, d, size, len(self.homes)+1 if it else 0, it is None, tended)
            if it is None:
                self.closed.append(ground)
                continue
            for q in it.lost:
                within.party(walls, h, h.plan, q, it.rng, it.there)
            if it.nook is not None:
                within.party(walls, h, h.plan, it.nook, it.rng, it.there, above=False)
            if it.boxed:
                within.boarded(walls, h, h.plan, it.rng, it.there)
            self.furnish(it, trade, ale)
        self.part('Party walls', walls)
        print('houses with rooms', len(self.homes), 'cut off by a neighbour', why, 'shut in all', len(self.closed))

    def furnish(self, it, trade, ale):
        p, h, high = it.plan, it.h, float(it.origin[2])+within.FLOOR*it.size
        level = self.ground.height
        self.floors += [(q, level) for q in it.shapes((q['a']+.025, -.70, q['b']-.025, 0.) for q in p.doors)]
        self.floors += [(q, high) for q in it.shapes(p.free())]
        w, e = h.wide, h.deep
        walls = [(-.05, 0., within.INNER, e), (p.x1, 0., w+.05, e), (0., p.y1, w, e+.05)]
        edge = [0., *(x for q in p.doors for x in (q['a']+.025, q['b']-.025)), w]
        walls += [(a, -.03, b, within.INNER) for a, b in zip(edge[::2], edge[1::2])]
        self.taken += it.shapes(walls+p.shut())
        for q in it.lost:
            self.taken += it.shapes(household.steps(q, (0., 0., w, e)))
        it.furnish(trade, ale)
        self.taken += it.shapes(it.shut)
        self.interiors.append(it.interior())
        self.homes.append(it)
        if p.stairs and not it.boxed:
            up = household.Chamber(it)
            up.furnish(it.kind)
            self.interiors.append(up.interior())
            self.lofts.append(up.loft())

    def lived_in(self, h, origin, along, size=1.):
        """The rooms behind its windows, and the smoke of its hearth."""
        a = kit.unit(np.asarray(along, float)[:2])
        turn = np.array([[a[0], -a[1], 0.], [a[1], a[0], 0.], [0., 0., 1.]])
        for at, n, half, tall in h.rooms:
            tall_ = float(np.clip(np.round(tall/half*5.)/5., .4, 2.))
            name = f'Room {tall_:.1f}'
            self.roles[name] = 'lit_room'
            n = turn@n
            self.prototype(name, lambda: house.wall_of_a_room(tall_)).append(
                [*(turn@at*size+origin), float(np.arctan2(n[0], -n[1])), size*max(half, tall/tall_), 0., 0.])
        if h.shines:
            # The wall of a chamber is limed, and like the cards it shines in some
            # houses after dark.
            at, half, tall = h.shines
            k = int(self.lone('chamber', *np.round(origin, 1)).integers(2))
            # A copy is drawn at most four times as large, so a wide wall takes several.
            many = int(np.ceil(size*max(half, tall)/4.))
            for i in range(many):
                self.shining(turn@(at+np.array([(2*i+1-many)*half/many, 0., 0.]))*size+origin, a, half/many, tall, k, size)
        rng = self.own('smoke', *np.round(origin, 1))
        if h.smoke and rng.random() < .6:
            self.smokes.append([*(turn@np.array(h.smoke)*size+origin), rng.uniform(.45, 1.)])

    def shining(self, at, along, half, tall, k, size):
        share = float(np.ceil(tall/half*10.)/10.)
        name = f'Chamber wall {share:.1f} {k+1}'
        self.roles[name] = 'lit_room'
        self.prototype(name, lambda: shops.back_wall(share, self.lone(name), .74)).append(
            [*at, float(np.arctan2(along[1], along[0])), size*max(half, tall/share), 0., 0.])

    def hang(self, at, along=(1., 0.)):
        """A lantern whose grip is there. It burns from dusk to dawn."""
        frame, horn = street.lantern()
        self.roles['Lantern horn'] = 'lamp_horn'
        yaw = float(np.arctan2(along[1], along[0]))
        for name, mesh in (('Lantern', frame), ('Lantern horn', horn)):
            self.prototype(name, lambda: mesh).append([*at, yaw, 1., 0., 0.])
        self.lamps.append([*at, yaw])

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
                first, last = plan.INNS.get((name, i), (0, 0))
                stands = start+np.append(0., np.cumsum(wide))
                gone = [False, *(self.yields(a+d*q, d, w) for q, w in zip(stands, wide)), False]
                for k, w in enumerate(wide):
                    ends = (i == 0 and k == 0, i == len(legs)-1 and k == n-1)
                    # beside the mouth of a street one sees their end walls
                    self.bare = gone[k], gone[k+2]
                    if k == first < last:
                        self.inn(a+d*s, d, wide[first:last].sum())
                    # The houses after it stay as they are.
                    self.house(mesh, a+d*s, d, w, rng, ends, how, name, first <= k < last or MOUTH if gone[k+1] else first <= k < last)
                    s += w
                self.bare = False, False
            self.part(name, mesh)

    # so much of the ground of a house may lie in a street
    MOUTH = .2
    # whether another street begins to the left or to the right of the house
    bare = False, False

    def yields(self, at, d, wide, deep=5.):
        """Whether a house would close the mouth of another street. The rows of the
        first quarter are older than some of the streets behind them."""
        back = np.array([-d[1], d[0]])
        x, y = np.meshgrid(np.linspace(.3, wide-.3, 20), np.linspace(.4, deep-.4, 16))
        p = at+x.reshape(-1, 1)*d+y.reshape(-1, 1)*back
        shut = float(np.mean(self.ground.at('open', *p.T))) > self.MOUTH
        if shut:
            print('gives way to a street:', np.round(at, 1))
        return shut

    def house(self, mesh, at, d, wide, rng, sides, how, row, gone=False):
        back = np.array([-d[1], d[0]])
        mid = at+d*.5*wide-back*.4
        z = float(self.ground.height(*mid))-.16
        storeys = 3 if rng.random() < how.get('three', .12) and wide > 4.2 else 2
        if gone and gone != MOUTH:
            return
        near = float(self.ground.away(*(mid+back*.4))) < 1.5
        here = at+d*.5*wide
        # Nobody finds one front twice in one look, nor two roofs alike.
        own = self.lone('front', *np.round(here, 2))
        f, gap = front.choose(own, [q for spot, q in self.faces if np.hypot(*(spot-here)) < SIGHT], wide, storeys,
                              trade=how.get('trade', True))
        self.faces.append((here, f))
        self.gaps.append(gap)
        h = house.House(wide, rng, storeys, int(own.choice(roof.COURSES)), f.coat,
                        jetty=how.get('jetty', own.uniform(.36, .58)), ground=f.heights[0], upper=f.heights[1:],
                        brace=f.brace, every=f.every, fine=near, stone_foot=storeys == 2 and own.random() < .07,
                        louvre=own.random() < .3, sides=tuple(np.logical_or(sides, self.bare).tolist()), parts=f.rows, posts=f.posts, look=self.look(here),
                        ends_book=self.ends_book, here=here, enter=True)
        if gone:
            self.forgone(h, (*at, z), d, row)
            return
        signs.ale(self, h, (*at, z), d)
        self.stand(h, (*at, z), d, mesh, row)
        c = at+d*.5*wide+back*.5*h.deep
        self.footprints.append((*c, d[0], d[1], .5*wide, .5*h.deep))
        self.fronts(h, at, d)

    def forgone(self, h, origin, along, row, size=1.):
        """A house that gives way to a street. All others choose their fronts and
        their trades as if it stood there. Else one street would change shops and
        homes at the other end of the city."""
        for p in h.shops:
            shops.settle(self, p, origin, along, row, size)

    def inn(self, at, d, wide):
        """A house that one can go into."""
        h = inn.Inn(wide, self.own('inn', *np.round(at, 1)), self.look(at+d*.5*wide))
        h.fit_out()
        back = np.array([-d[1], d[0]])
        x, y = np.meshgrid(np.linspace(0., wide, 9), np.linspace(.3, h.deep, 5))
        under = self.ground.height(*(at+x.reshape(-1, 1)*d+y.reshape(-1, 1)*back).T)
        o = np.array([*at, float(under.max())+.05-inn.FLOOR])
        turn, high = float(np.arctan2(d[1], d[0])), float(o[2]+inn.FLOOR)
        spin = np.stack([d, back], 1)
        there = lambda p: (spin@np.array(p[:2], float)+at).tolist()+[float(z+o[2]) for z in p[2:3]]
        level = lambda v: (spin@np.array(v, float)).tolist()
        box = lambda lo, hi: [tuple(there(p)) for p in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
        mesh = kit.Mesh()
        mesh.join(h.mesh.placed(o, d))
        self.roofed(h.tiles, o, d, h.look)
        self.part('Inn', mesh)
        self.smokes.append([*there(h.smoke), 1.])
        self.fires.append([*there(h.fire), high+.095, .28])
        for name, base, p, yaw in h.lent:
            self.lend(name, base, [*there(p), high], turn+yaw)
        for s in h.seats:
            s = dict(s, at=there(s['at']), front=level(s['front']), feet=there(s['feet']),
                     sword=[there(p) for p in s['sword']])
            if 'bed' in s:
                bed = s['bed']
                s['bed'] = dict(hips=there(bed['hips']), head=level(bed['head']), pillow=bed['pillow']+float(o[2]),
                                heels=[z+float(o[2]) for z in bed['heels']])
            self.seats.append(s)
        for r in h.interiors():
            holes = [[*there(q[:3]), *level(q[3:5]), q[5]] for q in r['openings']]
            self.interiors.append(dict(center=there(r['center']), half=r['half'], angle=turn, stops=r['stops'],
                                       openings=holes))
        self.floors += [(box(*q), high) for q in h.free()]
        self.taken += [box(*q) for q in h.shut]
        self.inns.append([[(np.array(there(p)), np.array(level(w))) for p, w in rows] for rows in h.stands()])
        self.entries.append(np.array(there((.5*sum(inn.ENTRY), 0.))))
        self.footprints.append((*(at+d*.5*wide+back*.5*h.deep), d[0], d[1], .5*wide, .5*h.deep))
        grip = np.array(there((inn.ENTRY[1]+.42, -.36, 2.36)))
        end = np.array(there((inn.ENTRY[1]+.42, .02, 2.50)))
        kit.rods(mesh, [grip+UP*.008], [grip+UP*.13], .006, street.IRON, 'iron', 7, .6)
        kit.rods(mesh, [end], [grip+UP*.135], .009, street.IRON, 'iron', 7, .6)
        self.parts[-1] = ('Inn', mesh.arrays())
        self.hang(grip, d)
        for p, way in h.lamps:
            self.hang(there(p), level(way))

    def kidcote(self):
        """The prison of the city, see gaol.py."""
        at, d = np.array(plan.KIDCOTE[0]), np.array(plan.KIDCOTE[1])/np.hypot(*plan.KIDCOTE[1])
        h = gaol.Gaol(self.own('kidcote'))
        spin = np.stack([d, [-d[1], d[0]]], 1)
        flat = lambda p: spin@np.array(p[:2], float)+at
        corners = [flat(p) for p in ((-1., -1.), (gaol.WIDE+1., -1.), (gaol.WIDE+1., gaol.DEEP+1.), (-1., gaol.DEEP+1.))]
        high = float(max(self.ground.height(*p) for p in corners))+.12
        there = lambda p: [*flat(p).tolist(), float(p[2])+high]
        level = lambda v: (spin@np.array(v, float)).tolist()
        box = lambda lo, hi: [tuple(flat(p)) for p in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1]))]
        mesh = kit.Mesh()
        mesh.join(h.mesh.placed([*at, high], d))
        kit.rods(mesh, [there((-.05, 1.05, 2.03))], [there((.34, 1.05, 2.03))], .008, street.IRON, 'iron', 8, .6)
        self.part('Kidcote', mesh)
        self.hang(there((.30, 1.05, 1.90)), d)
        self.floors += [(box(*q), high) for q in h.free()]
        self.taken += [box(*q) for q in h.shut()]
        self.prison = [tuple(p) for p in corners]
        for s in h.seats():
            self.seats.append(dict(s, at=there(s['at']), front=level(s['front']), feet=flat(s['feet']).tolist(),
                                   sword=[flat(p).tolist() for p in s['sword']]))
        for r in h.interiors():
            holes = [[*there(q[:3]), *level(q[3:5]), q[5]] for q in r['openings']]
            self.interiors.append(dict(center=there(r['center']), half=r['half'], angle=float(np.arctan2(d[1], d[0])),
                                       stops=r['stops'], openings=holes))
        self.cell = [(name, flat(p), np.array(level(w))) for name, p, w in h.stands()]

    def lend(self, name, base, at, yaw):
        """A thing of the village, stood up here. base is a point below it there."""
        if name not in self.lent:
            v, f = self.village.part(name)
            v[:, :3] -= np.array([*base, 0.][:3], 'f4')
            self.lent[name] = v, f
            self.roles[name] = self.village.roles[name]
            self.patches[name] = []
        self.patches[name].append([*at, yaw, 1., 0., 0.])

    def fronts(self, h, at, d, size=1.):
        """Note the doors of a house and what its boards take of the street."""
        out = np.array([d[1], -d[0]])
        self.doors += [(at+d*s*size, out) for s in h.doors]
        for a, b, deep in np.array(h.boards).reshape(-1, 3)*size:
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
        look = self.look(line.mean(0), boards=0.)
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
            h = house.House(w, rng, 2, 57, 'white', .48, 2.35, 2.25, n, 'both', .66,
                            sides=(i == 0, i == len(legs)-1), parts=[low, high], look=look,
                            ends_book=self.ends_book, here=.5*(a+b), enter=True)
            z = float(self.ground.height(*(a+d*.5*w-back*.4)))-.12
            self.stand(h, (*a, z), d, mesh, 'Lady Row')
            self.footprints.append((*(a+d*.5*w+back*.5*h.deep), d[0], d[1], .5*w, .5*h.deep))
            self.fronts(h, a, d)
        self.part('Lady Row', mesh)

    # where it stands, its length, the widths of nave and aisle, and what it takes
    christ = plan.CHRIST, (21., 6.8, 3.4), (21., 4., 7.4)

    def churches(self):
        rng = self.own('churches')
        made = (('Holy Trinity Goodramgate', church.holy_trinity(rng), plan.TRINITY, (22.5, 3.6, 8.6)),
                ('Saint Sampson', church.parish(rng, 25., 7.4, 3.8), plan.SAMPSON, (25., 4.2, 8.)),
                ('Christ Church', church.parish(rng, *self.christ[1]), *self.christ[::2]),
                ('Saint Maurice', church.parish(rng, 17., 6., 0.), plan.MAURICE, (17., 3.6, 3.6)))
        for name, c, where, (long, left, right) in made:
            d = np.array(where['along'])/np.hypot(*where['along'])
            b = np.array([-d[1], d[0]])
            o = np.array(where['west'])
            z = float(np.max(self.ground.height(*(o+d*np.linspace(0., long, 9)[:, None]).T)))+.05
            mesh = c.mesh.placed((*o, z), d)
            self.roofed(c.tiles, (*o, z), d, c.look)
            self.part(name, mesh)
            mid = o+d*.5*long+b*.5*(left-right)
            self.taken.append(land.rectangle(mid, d, (.5*long+.35, .5*(left+right)+.1)))
            self.footprints.append((*mid, d[0], d[1], .5*long, .5*(left+right)))
        self.minster()
        self.footprints.append((plan.MINSTER[0], plan.MINSTER[1], 1., 0., 86., 22.))
        self.footprints.append((plan.MINSTER[0], plan.MINSTER[1]-4., 1., 0., 32., 38.))
        self.footprints.append((plan.MINSTER[0]+17., plan.MINSTER[1]+50., 1., 0., 15., 17.5))     # the chapter house

    def minster(self):
        """The cathedral. Its nave and its transepts are open."""
        origin = np.array([*plan.MINSTER, 2.])
        self.part('Minster', fabric.minster(self.own('Minster')).mesh.placed(origin, (1., 0.)))
        inside = minster.Inside(self, origin)
        inside.shell()
        inside.paving()
        inside.rooms()
        shut = minster_goods.piers()+minster_goods.furnish(inside)
        # Stone in the middle of its walls and piers, which nobody sees, keeps the
        # lens out of them.
        self.part('Minster core', minster.core().placed(origin, (1., 0.)))
        there = lambda corners: [tuple(origin[:2]+q) for q in np.asarray(corners, float)]
        self.floors += [(there(q), float(origin[2]+minster.FLOOR)) for q in minster_goods.floors()]
        self.floors.append((there(minster.sill()), float(origin[2]+minster.FLOOR+minster.LIP)))
        self.taken += [there(q) for q in shut]
        self.entries.append(origin[:2]+[0., -minster.END-1.])

    def walls(self):
        rng = self.own('Monk Bar')
        mesh = kit.Mesh()
        gate.tower(mesh, rng)
        gate.gallery(mesh, self.own('gallery'))
        gate.passage(mesh, rng)
        gate.barbican(mesh, rng)
        gate.ends(mesh, rng)
        soot = [(np.append(plan.bar(0., y), z), far, w) for y, z, far, w in
                ((0., 4.6, 2.3, .55), (3.2, 4.3, 1.5, .4), (17., 3.9, 1.1, .3))]
        # one hangs from the boss of the inner vault
        grip = np.array([0., -2., 3.4])
        kit.rods(mesh, [grip+UP*.008], [grip+UP*.86], .008, street.IRON, 'iron', 8, .6)
        self.hang(np.append(plan.bar(*grip[:2]), grip[2]), plan.ALONG)
        self.part('Monk Bar', mesh.placed((0., 0., 0.), plan.ALONG), years=1., soot=soot)
        self.city_wall(rng)
        # low walls hold the bank back from the road inside the bar
        mesh = kit.Mesh()
        for a, b in (((-4.6, -4.4), (-7.2, -9.2)), ((-7.2, -9.2), (-9.6, -13.4)),
                     ((9.4, -13.6), (7.2, -9.2)), ((7.2, -9.2), (4.6, -4.4))):
            self.garth(mesh, plan.bar(*a), plan.bar(*b), 1.15, rng, .42)
        self.part('Bank walls', mesh, years=1.2)

    def city_wall(self, rng):
        mesh = kit.Mesh()
        gate.curtain(mesh, rng, plan.WALL_NW, plan.OUT)
        gate.curtain(mesh, rng, plan.WALL_SE, plan.OUT)
        self.part('City wall', mesh, years=1.45)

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
                stone.wall(mesh, e+out*s*.5*thick, -out*s, d3*s, thick, high,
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
        self.part('Close gate', mesh, years=1.)
        mesh = kit.Mesh()
        self.garth(mesh, plan.WEST_3[0], (-104., -76.), high, rng, .8)
        self.garth(mesh, (-104., -76.), (-138., -92.), high, rng, .8)
        self.part('Close wall', mesh, years=1.3)
        mesh = kit.Mesh()
        yard = np.array(plan.TRINITY_YARD)
        for p, q in zip(yard[1:-1], yard[2:]):
            self.garth(mesh, p, q, 1.35, rng)
        self.garth(mesh, yard[-1], (-101.5, -223.4), 1.8, rng)
        for p, q in (((-169.6, -315.), (-172.4, -311.8)), ((-169.6, -315.), (-157.4, -326.6)),
                     ((-202.6, -340.1), (-195.4, -339.1)), ((20.5, 42.), (36.5, 55.8))):
            self.garth(mesh, p, q, 1.5, rng)
        self.part('Churchyard walls', mesh, years=1.3)

    def market(self):
        """The open place with its cross, and the boards along its sides."""
        rng = self.own('market')
        mesh = kit.Mesh()
        c = np.array(plan.CROSS)
        tone = stone.LIME*.72
        z = float(self.ground.height(*c))
        o = np.array([*c, z])
        for i, r in enumerate((1.75, 1.35, .95)):
            foot, head = -.35 if i == 0 else i*.22-.02, .22*(i+1)
            gate.drum(mesh, o, r, foot, head, rng, course=(foot-1., foot, head), block=(.45, .8), tone=tone,
                      wear=2.5)
            # worn treads, each stone as wide as the step
            a = np.linspace(0., 2*np.pi, 15-3*i)+.2*i
            for u, v in zip(a[:-1], a[1:]):
                q = np.linspace(u+.004, v-.004, 5)
                ring = [[(r-.004)*np.cos(t), (r-.004)*np.sin(t), head] for t in q]
                ring += [[(r-.52)*np.cos(t), (r-.52)*np.sin(t), head+.004] for t in q[::-1]]
                kit.flat(mesh, o+np.array(ring), kit.paint(tone, rng, 1, .07, .012)[0], 'limestone')
        kit.boxes(mesh, [o+UP*.98], [.34, .34, .32], tone, rng, bevel=.05)
        kit.beams(mesh, [o+UP*1.28, o+UP*2.915], [o+UP*2.905, o+UP*4.1], [.27, .235], [.27, .235],
                  kit.paint(tone, rng, 2, .07, .015), rng, up=[.6, .8, 0.], cuts=24, edge=[.052, .046], wander=.0007,
                  kind='limestone', taper=.85, hewn=.0035)
        kit.rods(mesh, [o+UP*2.895], [o+UP*2.925], .104, stone.MORTAR*.8, 'lime_mortar', 12, .9)
        kit.boxes(mesh, [o+UP*4.17], [.19, .19, .07], tone, rng, bevel=.03)
        kit.boxes(mesh, [o+UP*4.62, o+UP*4.68], [[.07, .06, .4], [.30, .055, .065]], tone, rng,
                  np.stack([np.append(plan.ALONG, 0.), np.append(plan.OUT, 0.), UP], 1), .02)
        self.part('Market cross', mesh, years=1.2)
        self.taken.append([tuple(c+1.8*np.array([np.cos(a), np.sin(a)])) for a in np.arange(12)*np.pi/6])
        turn = {'u': plan.FIELD_U, '-u': -plan.FIELD_U, 'v': plan.FIELD_V, '-v': -plan.FIELD_V}
        cloths = []
        for i, (goods, u, v, side) in enumerate(plan.STALLS):
            out = turn[side]
            at, along = np.array(plan.field(u, v)), np.array([-out[1], out[0]])
            name = f"Stall {goods} {sum(q[0] == goods for q in plan.STALLS[:i]) % 2}"
            self.put(name, lambda: market.stall(goods, self.own(name)), at, along, tilt=False, half=plan.STALL)
            own = self.lone('awning', i)
            if goods not in ('roots', 'pots') or own.random() < .5:
                cloths.append(int(own.choice([k for k in range(len(market.CLOTHS)) if k not in cloths[-2:]])))
                self.put(f'Awning {i:02}', lambda: market.awning(own, cloths[-1]), at, along, tilt=False)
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
        # nothing stands before a door that somebody uses
        doors = np.array([np.array(q['at'][:2])+.5*q['wide']*np.array([np.cos(q['yaw']), np.sin(q['yaw'])]) for q in self.hung if not q['barred']]).reshape(-1, 2)
        for name, line, side in self.furnished():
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
                    shut = any(_inside(p, q, .45) for q in self.taken)
                    shut |= any(np.hypot(*(p-q)) < 1.7 for q in self.entries)
                    shut |= bool((np.hypot(*(doors-p).T) < .75+max(half)).any())
                    if self.ground.at('open', *p) and not shut:
                        kind = f'{what} {int(rng.integers(2))}'
                        yaw = rng.uniform(-.08, .08) if k > 1 else rng.uniform(0., 6.)
                        c, t = np.cos(yaw), np.sin(yaw)
                        way = d if k > 1 else np.array([c, t])
                        self.put(kind, lambda: make(self.own(kind)), p, way,
                                 rng.uniform(.9, 1.1), half=half)
                        self.foot(p, 1.25*max(half) if k < 2 else 1.6*min(half))
                    s += rng.uniform(7., 19.)

    def furnished(self):
        return [row[:3] for row in plan.ROWS if row[0] not in ('Cranes north', 'Cranes south')]

    def strew(self, name, count, make, x, y, lift=0., scale=(.8, 1.2), stones=None):
        """Lay some of a kind of thing on the ground, turned at random."""
        rng = self.own('strew', name)
        g = self.ground
        z = g.height(x, y)
        if stones is not None:
            # Else only pieces of it look out between the tops of the paving.
            reach = .053 if name in ('Cow', 'Dung', 'Hoof') else .017
            z = stones.rest(x, y, z, g.look('crown', x, y), reach)
        dx, dy = g.slope(x, y, .2)
        for k in range(len(x)):
            if np.hypot(dx[k], dy[k]) > 1.3:
                continue
            i = int(rng.integers(count))
            self.prototype(f'{name} {i:02}', lambda i=i: make(self.own(name, i))).append(
                [x[k], y[k], z[k]+lift, rng.uniform(0., 6.28), rng.uniform(*scale), dx[k], dy[k]])

    def paving(self):
        self.pave(self.ground)

    def pave(self, it, on=None, cell=.5, much=1., kinds=(.06, .5, .85)):
        """Cobbles sunk in earth, and what lies on a street. it is the map of
        the streets, on says which part of it is meant, and much how much lies
        there."""
        rng = self.own('paving', cell, it.step) if on else self.own('paving')
        g, lower, step = self.ground, it.lower, it.step
        lying = it.street
        if on is not None:
            i, j = np.where(lying)
            lying = np.zeros(lying.shape, bool)
            lying[i, j] = on(lower[0]+(i+.5)*step, lower[1]+(j+.5)*step)
        n = int(round(cell/step))
        shape = lying.shape[0]//n, n, lying.shape[1]//n, n
        part = lying[:shape[0]*n, :shape[2]*n].reshape(shape).mean((1, 3))
        i, j = np.where(part > .3)
        x, y = lower[0]+(i+.5)*cell, lower[1]+(j+.5)*cell

        def inside(p):
            return lying[it.cell(*p.T)] & (p >= lower).all(1) & (p < it.upper).all(1)

        mire.runnels(self, it.runnels, inside)
        frontage = street.Fronts(self)
        stones = setts.lay(self, x, y, cell, frontage, inside, kinds) if len(x) else setts.Tops()
        doors = street.doorways(self)
        street.thresholds(self, inside)
        street.cuttings(self, inside, doors, stones)
        mire.lay(self, it, inside, lambda p: doors.query(p)[0])
        i, j = np.where(lying)
        at = np.stack([lower[0]+(i+.5)*step, lower[1]+(j+.5)*step], 1)
        mud, wall = it.mud[i, j], it.rim[i, j]
        _, side = g.wall_side(*at.T)
        area = much*step**2
        near = (side < 19.) & (it.gap[i, j] > 58)
        lane = land.beside(land.lanes(hasattr(it, 'whole')), *at.T, 4.)[0] < 3.4
        swept = land.kept(*at.T)
        rate = near*area*(1.+1.15*lane)*np.where(swept, .08, 1.)

        def pick(many, clean=False):
            p = at[rng.random(len(at)) < many*rate]
            if clean:
                _, rich = frontage(p)
                p = p[(doors.query(p)[0] > 1.) & (~rich | (rng.random(len(p)) < .26))]
            return p+rng.uniform(-.055, .055, p.shape)

        self.strew('Grit', 6, street.grit, *pick(.21+.70*land.smooth(mud*1.6-.5)).T)
        heaps = land.noise(np.concatenate([at, 0.*at[:, :1]], 1), 2.6, 51)
        straw = .048+1.5*np.exp(-wall/.53)*heaps+.39*land.smooth((heaps-.62)/.1)
        self.strew('Litter', 6, street.litter, *pick(straw, True).T, scale=(.62, .93), stones=stones)
        for name, many in [('Rubble', .31*land.smooth((mud-.4)/.29)*(mud < .91)),
                           ('Kitchen', .14*(wall < .76)), ('Cow', .011*(wall > .7)),
                           ('Pig', .016*(wall > .45)), ('Hoof', .040*(wall > .7))]:
            self.strew(name, 12 if name == 'Kitchen' else 4, lambda own: street.sweepings(own, name),
                       *pick(many, True).T, stones=None if name == 'Rubble' else stones)
        self.strew('Dung', 4, street.dung, *pick(.016*(wall > .8), True).T, scale=(.82, 1.), stones=stones)
        del stones
        # what gathers at the foot of the walls
        dx, dy = np.gradient(ndimage.gaussian_filter(it.near-it.rim, .5))
        i, j = np.where(lying & (it.rim < 1.5*step))
        way = np.stack([dx[i, j], dy[i, j]], 1)
        sharp = np.hypot(*way.T)
        feet = np.stack([lower[0]+(i+.5)*step, lower[1]+(j+.5)*step], 1)
        thick = land.noise(np.concatenate([feet, 0.*feet[:, :1]], 1), 3.1, 52)
        some = (g.wall_side(*feet.T)[1] < 45.) & (sharp > .5*step)
        some &= rng.random(len(feet)) < .62*step*(.35+1.3*thick)*min(1., 1.6*much)
        some &= (doors.query(feet)[0] > 1.35) & ~land.kept(*feet.T)
        way = way[some]/sharp[some][:, None]
        # The way points to the wall. Keep even the tallest heap below
        # a step, and against a solid length of wall clear of boards.
        feet = feet[some]+way*g.look('rim', *feet[some].T)[:, None]
        _, rich = frontage(feet)
        lanes = land.beside(land.lanes(hasattr(it, 'whole')), *feet.T, 4.)[0] < 3.4
        boards = street.boards(self)
        heap = (rng.random(len(feet)) < .063+.13*lanes) & ~rich & (boards.query(feet)[0] > 1.38)
        heap &= it.at('rim', *(feet-way*.69).T) > .49
        heap &= doors.query(feet-way*.16)[0] > 1.15
        heights = g.height(*feet.T)
        # On a slope a level pile must not hang clear at the downhill end.
        if heap.any():
            toe = feet[heap]-way[heap]*.22
            along = np.column_stack([way[heap, 1], -way[heap, 0]])
            tips = g.height(*(toe+.32*along).T), g.height(*(toe-.32*along).T)
            heights[heap] = np.minimum(heights[heap], np.minimum(*tips))
        for p, d, h, full in zip(feet, way, heights, heap):
            n, size = int(rng.integers(8)), rng.uniform(.78, 1.08)
            if not self.leans(it, p, d, .5*street.DRIFT*size):
                continue
            if full:
                name = f'Swept heap {n}'
                made = self.prototype(name, lambda: street.sweepings(self.own(name), 'Heap'))
                p = p-d*.16
                size = .92
            else:
                made = self.prototype(f'Drift {n}', lambda: street.drift(self.own('drift', n)))
            made.append([*p, h, np.arctan2(-d[0], d[1]), size, 0., 0.])

    @staticmethod
    def leans(it, foot, way, half):
        """Whether a wall stands behind all of a drift. It has no back: past the
        end of a fence one would look into it as into a hole."""
        along = np.linspace(-.85, .85, 9)[:, None]*half*np.array([-way[1], way[0]])
        behind = np.asarray(foot)+along+.16*np.asarray(way)
        return not it.open[it.cell(*behind.T)].any()

    def borrow(self, name):
        """A plant of the village with its own materials."""
        if name not in self.lent:
            self.lent[name] = self.village.part(name)
            self.patches[name] = []
        return self.patches[name]

    # what grows: names in the village, how many of each, share and size
    SWARD = {'low': [('Pasture | Close bite', 5, .34, (.8, 1.15)), ('Pasture | Rising', 5, .30, (.75, 1.15)),
                     ('Pasture | Low sprays', 5, .16, (.8, 1.2)), ('Pasture | Combed', 4, .20, (.8, 1.2))],
             'tall': [('Dale | Rough chalk', 4, .36, (.75, 1.1)), ('Fields | Dale slope', 4, .30, (.75, 1.1)),
                      ('Wayside | Bent', 3, .24, (.7, 1.05)), ('Banks | Spent grass', 3, .10, (.38, .62))],
             'edge': [('Bank turf | Tread fringe', 2, .35, (.8, 1.2)), ('Pasture | Stubble', 4, .35, (.8, 1.3)),
                      ('Wayside | Short edge', 2, .22, (.8, 1.2)), ('Wayside | Ribwort', 2, .08, (.8, 1.1))]}

    def sward(self):
        """Grass of the banks, the churchyard and the road side."""
        rng = self.own('sward')
        g = self.ground
        x, y = rng.uniform(-88., 72., 64000), rng.uniform(-78., 92., 64000)
        i, j = np.where(g.yard)
        few = rng.random(len(i)) < 3.2*land.STEP**2
        yard = np.stack([land.LOWER[0]+(i[few]+rng.random(few.sum()))*land.STEP,
                         land.LOWER[1]+(j[few]+rng.random(few.sum()))*land.STEP], 1)
        # no grass grows in the nave of Holy Trinity
        along = np.array(plan.TRINITY['along'])/np.hypot(*plan.TRINITY['along'])
        q = (yard-np.array(plan.TRINITY['west']))@np.array([along, [-along[1], along[0]]]).T
        yard = yard[~((q[:, 0] > .3) & (q[:, 0] < 22.1) & (q[:, 1] > -8.1) & (q[:, 1] < 2.8))]
        x, y = np.concatenate([x, yard[:, 0]]), np.concatenate([y, yard[:, 1]])
        _, side = g.wall_side(x, y)
        near = g.away(x, y)
        p = np.stack([x, y], 1)
        inside = (abs(p@plan.ALONG) < 4.6) & (p@plan.OUT > -5.) & (p@plan.OUT < 18.)
        bank = (side > -12.8) & (side < 60.) & (abs(side) > .8) & ~inside & (near < 58.)
        bank &= rng.random(len(x)) < np.where(near < 22., 1., .55)
        keep = bank | (np.arange(len(x)) >= 64000)
        x, y = x[keep], y[keep]
        _, cover = g.colour(x, y)
        spot = np.stack([x, y, 0.*x], 1)
        tuft = land.noise(spot, 1.7, 61)*.6+land.noise(spot, .55, 62)*.4
        keep = rng.random(len(x)) < cover*1.25-.12
        x, y, cover, tuft = x[keep], y[keep], cover[keep], tuft[keep]
        z = g.height(x, y)
        dx, dy = g.slope(x, y, .3)
        steep = np.hypot(dx, dy)
        for k in np.where(steep < 1.3)[0]:
            kind = 'edge' if cover[k] < .62 else 'tall' if tuft[k] > .565 or rng.random() < .06 else 'low'
            rows = self.SWARD[kind]
            name, count, _, size = rows[int(rng.choice(len(rows), p=[r[2] for r in rows]))]
            self.borrow(f'{name} {int(rng.integers(count))+1:02}').append(
                [x[k], y[k], z[k], rng.uniform(0., 6.28), rng.uniform(*size), dx[k], dy[k]])

    def plain(self, k):
        """One of the houses that are only seen over the roofs of others."""
        rng = self.lone('plain', k)
        wide = rng.uniform(4.6, 9.4)
        f = front.draw(rng, wide, 3 if rng.random() < .12 else 2, trade=False)
        boards = k >= self.PLAIN-3
        look = roof.Look(roof.BOARDS if boards else 1)
        h = house.House(wide, rng, len(f.heights), int(rng.choice([45, 48, 51, 54, 57, 60, 63])), f.coat,
                        jetty=0. if rng.random() < .5 else .4, ground=f.heights[0], upper=f.heights[1:],
                        brace=f.brace, every=f.every, fine=False, louvre=rng.random() < .25, parts=f.rows,
                        posts=f.posts, look=look)
        # The numbers of the tiles go on from strip to strip.
        left, right = 0, 500
        for it in h.tiles:
            right -= it.count*it.turned
            it.joined(h.mesh, look, rng, right if it.turned else left)
            left += it.count*(not it.turned)
        self.prototype(f'House {k:02}', lambda: h.mesh)
        self.solids[f'House {k:02}'] = h.solid()
        return wide, h.deep, h

    def beyond(self):
        """The rest of the city as roofs, in rows like the streets we know."""
        rng = self.own('beyond')
        kinds = [self.plain(k) for k in range(self.PLAIN)]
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
                boards = rng.random() < .04
                kind = int(rng.integers(self.PLAIN-3, self.PLAIN) if boards else rng.integers(self.PLAIN-3))
                size = rng.uniform(.92, 1.08)
                w, deep, h = kinds[kind]
                w, deep = w*size, deep*size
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
                self.patches[f'House {kind:02}'].append([*o, z, float(np.arctan2(way[1], way[0])), size, 0., 0.])
                look = self.look(c, 16., float(boards))
                self.looks.setdefault(f'House {kind:02}', []).append(look.number())
                self.lived_in(h, np.array([*o, z]), way, size)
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
            self.roofed(c.tiles, (x, y, z), a, c.look, False)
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
        spots += self.hedges(boxes)
        return [dict(species=n, root=[round(float(x), 3), round(float(y), 3),
                                      round(float(self.ground.height(x, y))-.05, 3)],
                     angle=round(float(rng.uniform(-3.1, 3.1)), 3), scale=round(float(rng.uniform(.8, 1.15)), 3))
                for n, x, y in spots]

    def hedges(self, boxes):
        """Blackthorn and hazel round the fields outside, with some elms."""
        rng = self.own('hedges')
        start = np.array(plan.ROAD[2])
        d = kit.unit(np.array(plan.ROAD[-1])-start)
        out = []
        for line in plan.HEDGES:
            line = np.array(line)
            for a, b in zip(line[:-1], line[1:]):
                long = np.linalg.norm(b-a)
                for s in np.arange(0., long, 1.05):
                    u, q = a+(b-a)*s/long+rng.normal(0., .16, 2)
                    p = start+d*u+np.array([d[1], -d[0]])*(q+1.6*np.sin(u/19.)+1.3*np.sin(q/15.))
                    if self.ground.wall_side(*p)[1] < 27. or self.ground.away(*p) < 2.5:
                        continue
                    if (np.hypot(boxes[:, 0]-p[0], boxes[:, 1]-p[1])-boxes[:, 2]).min() < 1.:
                        continue
                    if self.lane is not None and self.covered(*p[:, None], 0.)[0]:
                        continue
                    kind = rng.choice(['sloe', 'hazel', 'thorn-open', 'elm-young'], p=[.60, .28, .07, .05])
                    out.append((str(kind), *p))
        return out

    # The soil of York is clay, up to the ridge before the last lane: a
    # direction, where it begins to end and has ended. See shaders/ground.glsl.
    clay = [.65, .76, 104., 122.]
    # where its zero lies, seen from that of the village
    stands = way.YORK-way.VILLAGE

    def clayed(self, x, y):
        if self.clay is None:
            return 1.
        far = np.clip((x*self.clay[0]+y*self.clay[1]-self.clay[2])/(self.clay[3]-self.clay[2]), 0., 1.)
        here = 1.-far*far*(3.-2.*far)
        return 1.+here[:, None]*(np.array([.950, .938, .908])-1.)

    def country(self):
        """The lane beyond the ridge, where he goes over to the way."""
        self.lane = it = lane.lanes(way_land.Land(self.ground))[1]
        mesh = it.mesh()
        for v in mesh.parts:
            v[:, :3] -= it.shift.astype('f4')
            v[:, 2] += self.eased(v[:, 0], v[:, 1], under=.05)
        self.part('Ground | lane B', mesh)

        def here(rows):
            rows = rows-np.array([*it.shift, 0., 0., 0., 0.])
            rows[:, 2] += self.eased(rows[:, 0], rows[:, 1])
            return rows.tolist()
        for name, rows in it.sward().items():
            self.borrow(name).extend(here(rows))
        self.leaves(it.fallen(), it.shift)
        lane_water.lend(self, it.land, 'Ditch', it.ditch(), it.shift)
        # Those of the old causeway keep the colours that they have in the way.
        for name in lane.pave(self, it.land, it.shift):
            self.looks.setdefault(name, []).append(0)
        for name, rows in it.loose().items():
            self.prototype(name, lambda: lane.piece(name)).extend(here(rows))
        self.beside('Wolds', it.hills(toe=self.toe, foot=self.lowland))

    def eased(self, x, y, under=0., reach=7.):
        """By how much the strip rises or falls over its last metres before the city, whose
        ground lies up to a hand higher or lower there. Its edge goes so far under that."""
        it, x, y = self.lane, np.asarray(x, float), np.asarray(y, float)
        s = way.ROAD.near(x+it.shift[0], y+it.shift[1])[1]
        left = it.stretch[1]-s
        out, on = np.zeros(len(x)), np.flatnonzero(left < reach)
        if len(on):
            x, y, left = x[on], y[on], left[on]
            own = it.land.height(x+it.shift[0], y+it.shift[1])-it.shift[2]
            out[on] = (self.ground.height(x, y)+.012-own)*weather.smooth((reach-left)/(reach-1.6))-under*weather.smooth((1.1-left)/.9)
        return out

    # how high the hills beyond the lane are at the most, from where, and the land
    # at their feet
    toe = lowland = None

    # who lives where, for the game. It is written with the scene, not before.
    book = None

    def leaves(self, spots, shift=(0., 0., 0.)):
        """Loose leaves on the floor of a wood."""
        for name, rows in spots.items():
            make = lambda: floor.drift(np.random.default_rng([1368, *map(ord, name[-2:])]))
            self.prototype(name, make).extend((rows-np.array([*shift, 0., 0., 0., 0.])).tolist())

    def covered(self, x, y, less=1.5):
        """Where that strip lies instead of the city's own ground."""
        return self.lane.holds(x+self.lane.shift[0], y+self.lane.shift[1], less=less)

    def lane_trees(self):
        """The wood round the lane."""
        kinds, x, y, scale, turn, lift = (np.concatenate(both) for both in zip(self.lane.plants(75.), self.lane.behind()))
        # they stand as deep in the ground as in the wood itself
        z = self.lane.land.height(x, y)-self.lane.shift[2]
        x, y = x-self.lane.shift[0], y-self.lane.shift[1]
        z = (z if self.toe is None else np.minimum(z, self.toe(x, y)))+lift
        return [dict(species=str(k), root=[round(float(q), 3) for q in p], angle=round(float(t), 3), scale=round(float(s), 3))
                for k, p, t, s in zip(kinds, np.stack([x, y, z], 1), turn, scale)]

    def land_height(self, x, y):
        """The ground of the city, or of the strip where that lies."""
        z = self.ground.height(x, y)
        if self.lane is not None:
            on = self.covered(x, y, 0.)
            z[on] = self.lane.land.height(x[on]+self.lane.shift[0], y[on]+self.lane.shift[1])-self.lane.shift[2]
            z[on] += self.eased(x[on], y[on])
        return z

    def dressed(self, v, *maps):
        """Its corners as the game reads them."""
        return dressed(v, *maps, self.clayed)

    def write(self):
        # what was made for a house that gave way
        for name in [k for k, v in self.patches.items() if not v]:
            for of in (self.patches, self.stock, self.solids, self.looks):
                of.pop(name, None)
        folder, made = self.folder, []
        folder.mkdir(parents=True, exist_ok=True)

        def fresh(end):
            """A file of the scene beside the old one. All of them take its place together at the end, for some checks come late."""
            made.append(folder/f'{self.name}{end}.part')
            return made[-1]
        table = json.loads(VILLAGE.with_suffix('.surfaces.json').read_text(encoding="utf8"))['maps']
        source = np.memmap(VILLAGE.with_suffix('.maps'), '<u4', 'r')
        used = set()
        names = {row['address']: name for name, row in table.items()}
        borrowed = {names[int(a)] for v, _ in self.lent.values() for a in np.unique(v[:, 14]) if a > 0.}
        for _, (v, _) in self.parts:
            used |= set(np.unique(v[:, 12]).astype(int))
        for mesh in self.stock.values():
            used |= set(np.unique(mesh.arrays()[0][:, 12]).astype(int))
        address, mean, dull, metres, registry, moved = {}, {}, {}, {}, {}, {}
        self.tones = mean, dull, metres
        cursor = 0
        # The earth and its grass come first, as the engine wants them.
        order = ['ground', 'sward']+sorted((set(kit.KINDS[k] for k in used)-{'plain', 'ground', 'blades', 'pane'}) | borrowed)
        with fresh('.maps').open('wb') as out:
            for name in order:
                if name in grain.OWN:
                    record, row = grain.OWN[name]()
                    w, h = row['texels']
                else:
                    row = table[name]
                    a = row['address']
                    w, h = int(source[a]), int(source[a+1])
                    record = np.array(source[a:a+2+3*w*h])
                    moved[a] = cursor if name == 'sward' else (cursor+15)//16*16
                if name != 'sward':
                    cursor = (cursor+15)//16*16
                out.write(bytes(4*cursor-out.tell()))
                out.write(record.tobytes())
                colour = record[2:2+w*h].view('u1').reshape(-1, 4)[:, :3]/255.
                k = kit.KIND.get(name, name)
                address[k], metres[k] = cursor, row['metres']
                mean[k] = (((colour+.055)/1.055)**2.4).mean(0)
                dull[k] = record[2+2*w*h:].view('u1').reshape(-1, 4)[:, 1].mean()/255.
                registry[name] = dict(row, address=cursor)
                cursor += len(record)
        assert registry['ground']['address'] == 0 and registry['sward']['address'] == 2+3*2048**2
        fresh('.surfaces.json').write_text(json.dumps(dict(maps=registry, parts={}), indent=1), encoding="utf8")
        doors.moving(self)
        light, emitter = self.village.light, self.village.part(None, 2)
        jobs = self.parts+[(name, mesh.arrays()) for name, mesh in sorted(self.stock.items())]+sorted(self.lent.items())
        before = sum(len(v) for _, (v, _) in jobs)
        jobs = [(name, kit.once(*it)) for name, it in jobs]
        print('corners that were there twice', before-sum(len(v) for _, (v, _) in jobs))
        parts, vertices, triangles = [], 0, 0
        with fresh('.bin').open('wb') as out:
            for name, (v, f) in jobs:
                if name in self.lent:
                    full = v.copy()
                    for a in np.unique(v[:, 14]):
                        if a > 0.:
                            full[v[:, 14] == a, 14] = moved[int(a)]
                    out.write(full.astype('<f4').tobytes())
                    parts.append(dict(name=name, triangles=len(f), role=self.roles.get(name, 'surface')))
                    vertices += len(v)
                    triangles += len(f)
                    continue
                full = self.dressed(v, address, mean, dull, metres)
                out.write(full.tobytes())
                turns = {'motion': self.motions[name]} if name in self.motions else {}
                parts.append(dict(name=name, triangles=len(f), role=self.roles.get(name, 'surface'), **turns))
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
        site, view = self.site()
        if len(site['height_mm']) > 8_000_000:
            # So many numbers are quicker to read from a file of their own.
            high = np.array(site.pop('height_mm'))
            # Two bytes for each do for a city, but not for a hill.
            high.astype('<i2' if abs(high).max() < 2**15 else '<i4').tofile(fresh('.heights'))
        else:
            (folder/f'{self.name}.heights').unlink(missing_ok=True)
        roomy(cursor, folder/'trees', {t['species'] for t in site['plants']})
        data = dict(version=1, **view, fov=78., light=light, vertices=vertices,
                    triangles=triangles, parts=parts, maps=True, site=site)
        fresh('.json').write_text(json.dumps(data), encoding="utf8")
        for path in made:
            path.replace(path.with_suffix(''))
        if self.book is not None:
            people.FILE.write_text(self.book, encoding='utf-8', newline='\n')
        placed = {k: len(v) for k, v in self.patches.items()}
        print('triangles', triangles, 'vertices', vertices, 'parts', len(parts), 'copies', sum(placed.values()))
        print('triangles in sight, copies counted',
              sum(m[1][1].shape[0] for m in self.parts)+sum((self.stock[k].triangles() if k in self.stock else len(self.lent[k][1]))*n
                                                              for k, n in placed.items()))

    def leave_out(self, name, which):
        """Take some of the copies of a piece away again."""
        for all_ in (self.patches, self.looks):
            if name in all_:
                all_[name][:] = [r for r, q in zip(all_[name], which) if not q]

    def level(self):
        """No thing lies on so steep a place that it would be drawn apart. A basket or
        two that has come to stand on a bank is taken away. The program takes no copy
        that is ten times smaller or more than four times larger than its piece."""
        gone = []
        for name, rows in self.patches.items():
            size = np.array(rows, float).reshape(-1, 7)[:, 4]
            if len(size) and not (size.min() >= .1 and size.max() <= 4.):
                raise ValueError(f'{name} is drawn {size.min():.2f} to {size.max():.2f} times as large')
            leans = np.abs(np.array(rows, float).reshape(-1, 7)[:, 5:]).max(1) > 1.4
            if not leans.any():
                continue
            if name in self.solids or leans.sum() > 6 or leans.all() or any(q['leaf'] == name for q in self.hung):
                raise ValueError(f'too steep a place for {name} at {[r[:2] for r, q in zip(rows, leans) if q][:4]}')
            gone += [(name, np.round(r[:2], 1).tolist()) for r, q in zip(rows, leans) if q]
            self.leave_out(name, leans)
        if gone:
            print('taken away from a steep place', gone)

    def planted(self, trees):
        """Bring the files of what grows here."""
        folder = self.folder/'trees'
        folder.mkdir(exist_ok=True)
        for name in {t['species'] for t in trees}:
            if not (folder/f'{name}.treegen').exists():
                there = [VILLAGE.parent/'trees'/f'{name}.treegen', *sorted(self.folder.parent.glob(f'way*/trees/{name}.treegen'), reverse=True)]
                found = next((q for q in there if q.exists()), None)
                if found is None:
                    raise FileNotFoundError(f'no {name}.treegen in {VILLAGE.parent}/trees nor in {self.folder.parent}/way*/trees')
                shutil.copy(found, folder)

    def named(self):
        return plan.named()

    def places(self):
        """Where people stand and walk, and where a seller needs room."""
        return people.write(self)

    def waters(self):
        """Where he can swim: the shores, and the boxes that keep the others out."""
        return [], np.empty((0, 4))

    def passable(self, boxes):
        """What is solid, after something has been carried out of each house where it
        stood in the way on the finished map."""
        for _ in range(5):
            it = boxes()
            bad = household.out_of_reach(self.homes, it)
            print('houses that one can enter', len(self.homes), 'with something out of reach', bad)
            if not any([self.homes[n].clears(miss[0]) for n, miss in bad]):
                break
        # Where something stands before the street door itself nobody goes in.
        blocked = {n+1 for n, miss in bad if 0 in miss}
        for q in self.hung:
            q['barred'] |= q['house'] in blocked
        return it

    def stamp(self, high, xs, ys):
        """The floors of rooms in the map of heights, a hand wider than they are."""
        for corners, level in self.floors+self.decks:
            c = np.mean(corners, 0)
            p = np.array(corners, float)
            if np.sum(p[:, 0]*np.roll(p[:, 1], -1)-np.roll(p[:, 0], -1)*p[:, 1]) < 0.:
                corners = corners[::-1]
            wide = np.array([c+(np.array(q)-c)*(1.+.2/np.linalg.norm(np.array(q)-c)) for q in corners])
            i, j = (slice(*np.searchsorted(v, [wide[:, k].min()-1., wide[:, k].max()+1.])) for k, v in enumerate((xs, ys)))
            y, x = np.meshgrid(ys[j], xs[i], indexing='ij')
            on = np.ones(x.shape, bool)
            for p, q in zip(wide, np.roll(wide, -1, 0)):
                on &= (q[0]-p[0])*(y-p[1])-(q[1]-p[1])*(x-p[0]) >= 0.
            high[j, i][on] = np.rint(1000.*(level(x[on], y[on]) if callable(level) else level))

    def site(self):
        """Where one walks and what stands there, and the first view."""
        g = self.ground
        strip = self.lane.outline(9., 0.)-self.lane.shift[:2]
        waters, deep = self.waters()
        boxes = self.passable(lambda: g.barriers(self.closed+self.taken, [q for q, _ in self.floors]+[list(map(tuple, strip))]))
        self.boxes = np.concatenate([boxes, deep])
        boxes = land.opened(boxes, self.places())
        far = wood.stops(self.lane.land, self.lane.plants(), self.lane.stretch, [self.lane.stretch[0]+2.])
        boxes = np.concatenate([boxes, far-np.tile(self.lane.shift[:2], 2), deep])
        self.level()
        pitch = .25
        upper = np.maximum(g.upper, np.ceil(strip.max(0))+8.)
        nx, ny = (np.round((upper-g.lower)/pitch)+1).astype(int)
        high = np.empty((ny, nx), 'i4')
        xs, ys = g.lower[0]+np.arange(nx)*pitch, g.lower[1]+np.arange(ny)*pitch
        for j in range(0, ny, 200):
            y, x = np.meshgrid(ys[j:j+200], xs, indexing='ij')
            crown = np.where((x < g.upper[0]) & (y < g.upper[1]), np.clip(g.look('crown', x, y)+.004, 0., .018), 0.)
            high[j:j+200] = np.rint(1000.*(self.land_height(x, y)+crown))
        self.stamp(high, xs, ys)
        sx, sy = plan.START
        assert g.at('clear', sx, sy)
        eye = [sx, sy, float(g.height(sx, sy))+1.6]
        trees = wood.sized(self.trees()+self.lane_trees())
        self.planted(trees)
        site = dict(place='york', clay=self.clay, stands=np.round(self.stands, 3).tolist(),
                    lower=[float(q) for q in g.lower], pitch=pitch, shape=[int(nx), int(ny)],
                    smokes=np.round(self.smokes, 3).tolist(), lamps=np.round(self.lamps, 3).tolist(),
                    fires=np.round(self.fires, 3).tolist(), interiors=self.interiors, seats=rounded(self.seats),
                    streets=self.named(),
                    height_mm=high.ravel() if high.size > 8_000_000 else high.ravel().tolist(), barriers=np.round(boxes, 3).tolist(), plants=trees,
                    patches={k: np.round(np.array(v, float), 4).tolist()
                             for k, v in sorted(self.patches.items())},
                    looks=dict(sorted(self.looks.items())), solids=solids.of(self), doors=self.hung, lofts=self.lofts)
        if waters:
            site.update(waters=waters, deep=np.round(deep, 3).tolist())
        return site, dict(eye=eye, aim=[0., 0., 6.])


# So many words of maps the game takes from one place.
MOST = 128*1024*1024


def roomy(words, folder, species):
    """The game takes MOST words of maps from one place, those of its trees
    included, and refuses it if there are more. Say so here already."""
    for name in sorted(species):
        with open(folder/f'{name}.treegen', 'rb') as f:
            size = int.from_bytes(f.read(8)[4:], 'little')
            for material in json.loads(f.read(size))['materials']:
                first = material['maps'][0]
                words = (words+15)//16*16+2+3*first['width']*first['height']
    if words > MOST:
        raise ValueError(f'maps of {words*4/2**20:.0f} MiB, and the game takes {MOST*4/2**20:.0f}')
    print(f'maps {words*4/2**20:.0f} of {MOST*4/2**20:.0f} MiB')


def dressed(v, address, mean, dull, metres, clayed=None):
    """Corners of the kit as the game reads them: where the map of each begins,
    and the tone and roughness that the map itself does not have. clayed says how
    much darker than its map the soil is drawn at each place."""
    full = np.zeros((len(v), 16), '<f4')
    full[:, :3], full[:, 4:7], full[:, 8:11] = v[:, :3], v[:, 3:6], v[:, 6:9]
    full[:, 3], full[:, 7] = v[:, 9], .04
    full[:, 14] = -1.
    kinds = v[:, 12].astype(int)
    for k in np.unique(kinds):
        if kit.KINDS[k] in ('blades', 'pane'):               # these let light through
            full[kinds == k, 15] = v[kinds == k, 13]
        if k not in address:
            continue
        ids = kinds == k
        full[ids, 8:11] = np.clip(v[ids, 6:9]/mean[k], .001, 2.)
        full[ids, 12:14] = v[ids, 10:12]/metres[k]
        full[ids, 14] = address[k]
        full[ids, 3] = np.clip(v[ids, 9]/dull[k], .05, 1.)
        if kit.KINDS[k] == 'linen':                          # one thin sheet of it does so too
            full[ids, 15] = v[ids, 13]
        if kit.KINDS[k] in ('litter', 'loam'):
            full[ids, 7] = .017                              # as dull as the soil
        if kit.KINDS[k] == 'ground':
            cover = v[ids, 13:14]
            soil = mean[k]*(1. if clayed is None else clayed(v[ids, 0], v[ids, 1]))
            both = soil*(1.-cover)+mean['sward']*cover
            full[ids, 8:11] = np.clip(v[ids, 6:9]/both, .001, 2.)
            full[ids, 3], full[ids, 15] = v[ids, 9], -1.-cover[:, 0]
            full[ids, 7] = .021-.012*cover[:, 0]
    assert np.isfinite(full).all()
    return full


def rounded(v):
    """The same with four figures behind the point."""
    if isinstance(v, dict):
        return {k: rounded(q) for k, q in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [rounded(q) for q in v]
    return round(float(v), 4) if isinstance(v, (float, np.floating)) else v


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


def main():
    clock = time.time()
    city = City(sys.argv[1] if len(sys.argv) > 1 else 'out/york')
    for step in ('rows', 'lady_row', 'churches', 'rooms', 'walls', 'precincts', 'market', 'well', 'kidcote', 'closings', 'furniture',
                 'paving', 'sward', 'beyond', 'country'):
        getattr(city, step)()
        print(f'{step:10} {time.time()-clock:6.1f} s', sum(len(p[1][1]) for p in city.parts), flush=True)
    print('fronts', len(city.faces), 'twice within', SIGHT, 'm', city.doubles(), 'least difference',
          round(min(city.gaps), 2), 'roofs', len(city.tops), 'twice', city.doubles(city.tops, 55.))
    city.part('Ground | York', city.ground.mesh(city.covered))
    city.write()
    print(f'done {time.time()-clock:.1f} s')
    return city


if __name__ == '__main__':
    main()
