"""The rest of Wharram Percy: the holdings that the prepared village does not have, a
hedge round its land, and the country beyond. One addition in the form that
src/scene/annex.rs reads.

    python tools/way/wharram.py OUT_FOLDER VILLAGE"""
import collections
import json
import re
import sys
import time
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import annex  # noqa: E402
import build as city_build  # noqa: E402
import commons  # noqa: E402
import cot  # noqa: E402
import fence  # noqa: E402
import hem  # noqa: E402
import household  # noqa: E402
import kit  # noqa: E402
import lane  # noqa: E402
import outland  # noqa: E402
import quay  # noqa: E402
import ruins  # noqa: E402
import signs  # noqa: E402
import stamford  # noqa: E402
import street  # noqa: E402
import tofts  # noqa: E402
import way  # noqa: E402
import trods  # noqa: E402
import wares  # noqa: E402
import weeds  # noqa: E402
import within  # noqa: E402
from kit import unit  # noqa: E402
from tofts import ABOVE, CELL, ROUND  # noqa: E402
from weather import noise, smooth  # noqa: E402

OWN = 'Wharram | '               # what the names of its meshes begin with
PITCH = .125                     # of the village's own field of heights
UNSAID = -400.                   # where its ground has nothing to say

# The leaves of the south doors of the tithe barn, which a day in the story shuts. They
# are things of their own (tools/blender/barn_leaves.py), so those of the village go.
LEAVES = [[[-53.4, 124.8, 4.0], [-51.4, 125.55, 7.3]], [[-53.4, 121.35, 4.0], [-51.1, 122.3, 7.3]], [[-43.7, 122.7, 4.0], [-41.4, 123.4, 7.3]], [[-43.7, 125.65, 4.0], [-41.8, 126.55, 7.3]]]
PINS = [[[-53.3, 124.85, 4.3], [-51.7, 125.5, 6.8]], [[-53.0, 121.4, 4.3], [-51.35, 122.25, 6.8]], [[-43.0, 122.75, 4.3], [-41.5, 123.35, 6.6]], [[-43.32, 125.7, 4.3], [-41.9, 126.5, 6.6]]]
GONE = {'North Manor barn | Hung leaves': LEAVES, 'North Manor barn | Straps and bearings': LEAVES, 'North Manor barn | Frame pins': PINS}

# The line where his land ends. It keeps some metres inside the survey that he can walk
# on, so that beyond it there is ground as well. In the west it meets the hedges of the
# road to York on both sides, and four tracks have gates. By day these stand open, for the
# fields outside are his as well, as far as the outer hedge in outland.py.
RING = [(-200.2, 117.2), (-197.4, 109.), (-193., 98.), (-192.6, 84.), (-192.4, 40.), (-192.2, -20.), (-189., -60.), (-185., -90.), (-184., -150.), (-181., -210.), (-172., -262.), (-150., -287.), (-118., -300.), (-88., -309.),
        (-73., -314.), (-52., -318.), (-28., -309.), (-8., -290.), (6., -258.), (16., -222.), (34., -192.), (62., -168.), (98., -147.), (132., -125.),
        (158., -96.), (174., -58.), (183., -14.), (190., 26.), (191., 74.), (182., 112.), (160., 138.), (118., 149.), (60., 154.), (30., 158.), (-30., 158.5),
        (-60., 154.), (-120., 151.), (-168., 147.), (-183., 136.), (-189., 127.), (-194.4, 121.9)]
GATES = (-94.6, 151.), (190.2, 84.), (6.2, 157.6), (-192.4, 58.)
# The lane that serves the north of West Row, and the banks between the crofts behind it.
# Both follow marks in the survey.
NORTHWARDS = (5.6, 72.4), (5.8, 84.), (4.7, 100.), (5.2, 120.), (5.0, 138.), (6.2, 157.)
# They run from the fences of the tofts to the hedge round the land, and one of them to the
# old barn of the manor. Each has a gate in the croft and one where people go along the
# headland, or where the lane goes through.
CROFTS = ((((-41.5, 60.8), (-44., 61.), (-171., 58.), (-180., 61.), (-192.5, 64.5)), ((-97., 59.5), (-184.5, 62.))),
          (((-41.5, 21.2), (-43., 22.), (-171., 19.), (-192.3, 18.)), ((-97., 20.7), (-184.5, 18.4))),
          (((-43.5, -45.), (-62., -44.), (-150., -47.), (-190., -48.)), ((-98., -45.2), (-175., -47.6))),
          (((-62.5, 61.), (-62.5, 80.), (-61.5, 104.), (-52.5, 116.)), ((-62.5, 86.4),)))
NORTH_LANE = 'To the last houses of the west row'
BASIS = 'C, its toft in the row and its plan, made by tools/way/wharram.py. R that a house stood in this row'


class Meadow:
    """The ground of the prepared village: heights as he walks on them, and all that a
    corner of its mesh has."""

    def __init__(self, village):
        head = json.loads(village.with_suffix('.json').read_text(encoding='utf8'))
        self.site = head['site']
        self.lower, (nx, ny) = np.array(self.site['lower']), self.site['shape']
        self.field = np.array(self.site['height_mm'], 'i4').reshape(ny, nx)/1000.
        self.upper = self.lower+PITCH*np.array([nx-1, ny-1])
        self.old = trods.Old(village, [((-1500., -1500.), (1500., 1500.))])
        self.trees = np.array([p['root'][:2] for p in self.site['plants']])

    def height(self, x, y):
        """Within the survey from the field, beyond it from the mesh."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        z = ndimage.map_coordinates(self.field, [(y.ravel()-self.lower[1])/PITCH, (x.ravel()-self.lower[0])/PITCH], order=1, mode='nearest')
        out = (x.ravel() < self.lower[0]) | (x.ravel() > self.upper[0]) | (y.ravel() < self.lower[1]) | (y.ravel() > self.upper[1])
        if out.any():
            z[out] = self.old.at(np.stack([x.ravel()[out], y.ravel()[out]], 1))[:, 2]
        return z.reshape(x.shape)

    def slope(self, x, y, e=.45):
        return ((self.height(np.asarray(x)+e, y)-self.height(np.asarray(x)-e, y))/(2*e),
                (self.height(x, np.asarray(y)+e)-self.height(x, np.asarray(y)-e))/(2*e))


class Wharram(city_build.City):
    name = 'wharram'

    def __init__(self, folder, village, lane=None):
        self.said = json.loads(Path(lane).read_text(encoding='utf8'))['ground'] if lane else None
        self.folder, self.seed, self.village = Path(folder), 1368, annex.Village(village)
        self.land = self.ground = Meadow(Path(village))
        kit.METRES.update({name: row['metres'] for name, row in self.village.maps.items()})
        self.parts, self.patches, self.stock, self.looks, self.roles, self.solids = [], {}, {}, {}, {}, {}
        self.taken, self.fields, self.smokes, self.interiors, self.homes, self.lamps, self.seats = [], [], [], [], [], [], []
        self.soil, self.sunk, self.bare, self.lent, self.trees = [], [], [], {}, []
        self.trodden = np.full(self.land.field.shape, -np.inf)

    def village_parts(self):
        """Everything of the finished village that stands there once and is no ground."""
        for name in self.village.rows:
            if not name.startswith('Ground |') and name not in self.land.site['patches']:
                v, f = self.village.part(name)
                if len(f):
                    yield name, v, f

    # what stands in more than one place

    def laid(self, name, make, at, along=(1., 0.), scale=1., z=None, tilt=1.):
        """A copy on the ground. One that lies along a fall leans with it."""
        at = np.asarray(at, float)
        d = unit(np.asarray(along, float))
        dx, dy = self.land.slope(*at[:2], .8)
        t = float(np.clip(dx*d[0]+dy*d[1], -.8, .8))*tilt
        self.prototype(OWN+name, make).append(
            [*at[:2], float(self.land.height(*at[:2])) if z is None else z, float(np.arctan2(d[1], d[0])), scale, t*d[0], t*d[1]])

    def hedge(self, at, along, long=hem.LONG, half=.22, stops=True, z=None):
        k = int(self.lone('hedge', *np.round(at, 1)).integers(4))
        turn = 1. if self.lone('turn', *np.round(at, 1)).random() < .7 else -1.
        self.laid(f'Dead hedge {k+1}', lambda: fence.dead_hedge(self.own('dead hedge', k)), at, np.asarray(along)*turn, long/hem.LONG, z)
        # Two layers of thorns lie into each other, so that no lamb gets through.
        way = np.asarray(along, float)/np.hypot(*along)
        off = np.array([-way[1], way[0]])*self.lone('second', *np.round(at, 1)).uniform(.10, .22)
        self.laid(f'Dead hedge {(k+2) % 4+1}', lambda: fence.dead_hedge(self.own('dead hedge', (k+2) % 4)), np.asarray(at, float)+off, -np.asarray(along)*turn, .86*long/hem.LONG, z)
        if stops:
            self.taken.append(stamford.yards_rect(at, along, (.5*long, half)))

    def hurdle(self, at, along, long, z=None):
        k = int(self.lone('hurdle', *np.round(at, 1)).integers(2))
        self.laid(f'Hurdle {k+1}', lambda: street.hurdle(self.own('hurdle', k)), at, along, long/1.85, z)
        self.taken.append(stamford.yards_rect(at, along, (.5*long, .09)))

    # holdings

    def holdings(self):
        self.held = [tofts.Holding(t, self.land.height, self.land.trees, self.lone('toft', t.name)) for t in tofts.TOFTS]
        fenced = []
        for n, h in enumerate(self.held):
            t = h.toft
            self.surface(h)
            self.bare_house = t.kind == 'bare'
            for f in h.frames:
                if t.empty:
                    self.part(f'{OWN}{t.name}, fallen', ruins.fallen(f.name, self.lone('ruin', t.name)).placed((*f.at, f.z), f.along))
                    self.taken += [[f.there(np.array(p)) for p in q] for q in ruins.walls(f.spec)]
                    self.overgrown(f, self.lone('overgrown', t.name, f.name))
                else:
                    self.raised(f)
            if not t.empty:
                self.lived(h)
                self.kept(h)
            self.fence(h, fenced)

    def overgrown(self, f, rng):
        """Nettles, elder and grass between the walls of a fallen house."""
        found, corner = ruins.overgrown(f.spec, rng)
        for name, q in found:
            _, count, *_, size = (weeds.KINDS if name.startswith('Weeds') else weeds.MATS)[name.split(' | ')[1]]
            full = f'{name} {int(rng.integers(count))+1:02}'
            self.prototype(full, lambda: weeds.make(full)).append([*f.there(q), f.z-.03, float(rng.uniform(0., 6.28)), float(rng.uniform(*size)*(.62 if 'tuft' in name else 1.)), 0., 0.])
        self.grows('elder' if rng.random() < .7 else 'sloe', f.there(corner), rng.uniform(.55, .85), rng, f.z-float(self.land.height(*f.there(corner)))-.05)

    def raised(self, f):
        """A house: a copy of its kind, its walls, and its smoke."""
        name = OWN+f.name
        if name not in self.stock:
            mesh, self.walls_of = cot.shell(f.name)
            self.stock[name], self.patches[name] = wares.righted(mesh), []
            self.solids[name] = cot.solid(f.name, self.walls_of)
            self.shut = getattr(self, 'shut', {}) | {f.name: self.walls_of}
        self.patches[name].append([*f.at, f.z, float(np.arctan2(f.along[1], f.along[0])), 1., 0., 0.])
        for a, b, c, d in self.shut[f.name]:
            self.taken.append([f.there(np.array(p)) for p in ((a, b), (c, b), (c, d), (a, d))])
        if f.spec.vent is not None and not self.bare_house:
            ridge = f.spec.spring+f.spec.pitch*.5*f.deep+.25
            self.smokes.append([*f.there(np.array([f.spec.vent+.5*f.long, .5*f.deep])), f.z+ridge, .55+.08*(len(self.smokes) % 5)])

    def lived(self, h):
        """The household in the house, and what lies in the barn."""
        f, t = h.house, h.toft
        hall = cot.Hall(f.spec)
        it = cot.Home(self, cot.Kept(hall), (*f.at, f.z-within.FLOOR), f.along)
        assert it.joined(it.free), t.name
        k = t.kind
        it.rng = self.lone('household', t.name)
        it.furnish_as(k)
        self.taken += it.shapes([*it.shut, hall.fire])
        self.interiors.append(it.interior())
        self.homes.append(it)
        it.name, it.front = t.name, h.house.doors()[0]
        self.part(f'{OWN}{t.name}, floor', cot.floor(hall, self.lone('floor', t.name)).placed((*f.at, f.z), f.along))
        for f in h.frames[1:]:
            self.part(f'{OWN}{t.name}, {f.name.lower()} floor', cot.trodden(f.spec, self.lone('floor', t.name, f.name)).placed((*f.at, f.z), f.along))
            for name, make, at, along, z, shut in cot.stored(f.spec, self.lone('stored', t.name)):
                way = f.along*along[0]+f.back*along[1]
                self.prototype(OWN+name, lambda: wares.righted(make(self.own(name)))).append(
                    [*f.there(np.array(at)), f.z+z, float(np.arctan2(way[1], way[0])), 1., 0., 0.])
                if shut is not None:
                    self.taken.append(stamford.yards_rect(f.there(np.array(at)), way, shut))
            self.interiors.append(cot.barn_room(f))

    def kept(self, h):
        """What stands about in the yard, and the garden."""
        t, f, rng = h.toft, h.house, self.lone('yard', h.toft.name)
        if t.kind == 'bare':
            return
        high = lambda q: float(self.high(h, *q))
        door = .5*(f.spec.holes['S'][0][1]+f.spec.holes['S'][0][2])+.5*f.long
        front = lambda x, out: f.there(np.array([x, -out]))
        ends = [x for x in (.9, 2., f.long-2., f.long-.9, door-1.9, door+1.9) if abs(x-door) > 1.5 and .7 < x < f.long-.7]
        ends = list(rng.permutation(ends))
        for name, out in (('stack', .30), ('form', .28), ('tub', .42), ('basket', .30), ('cask', .40))[:int(rng.integers(3, 6))]:
            if not ends:
                break
            q = front(float(ends.pop()), out)
            self.stood(name, q, f.along, high(q), rng)
        # The yard of the ale-wife is for her guests.
        block = front(door+rng.choice([-1., 1.])*rng.uniform(2.6, 3.4), rng.uniform(2.4, 3.6) if t.kind != 'ale' else .5)
        self.prototype(OWN+'Chopping block', lambda: ruins.chopping(self.own('chopping'))).append([*block, high(block), rng.uniform(0., 6.28), 1., 0., 0.])
        self.taken.append(stamford.yards_rect(block, (1., 0.), (.24, .24)))
        # the dung lies where the beasts are, or behind the house
        g = h.frames[-1]
        for x, y in ((g.long+1.9, .5*g.deep), (-1.9, .5*g.deep), (.3*g.long, g.deep+1.7), (.7*g.long, g.deep+1.7)):
            q = g.there(np.array([x, y]))
            u, v = t.own(*q)
            if 1.4 < u < t.wide-1.4 and 2.5 < v < t.deep-1.4 and all(o.outside(*q[:, None])[0] > 1.4 for o in h.frames) and h.beside(*(np.array([k]) for k in (u, v)))[0] > 1.5:
                k = int(rng.integers(2))
                self.prototype(f'{OWN}Midden {k+1}', lambda: stamford.midden(self.own('midden', k))).append([*q, high(q)-.04, rng.uniform(0., 6.28), rng.uniform(.8, 1.05), 0., 0.])
                self.taken.append(stamford.yards_rect(q, (1., 0.), (.8, .7)))
                break
        if h.bed is not None:
            self.grown(h, rng, high)
        if t.kind == 'ale':
            self.sells(h, high, rng)

    def sells(self, h, high, rng):
        """The ale-stake on the gable by the lane, and seats, a board and casks for the
        guests."""
        t, f = h.toft, h.house
        ends = [(f.there(np.array([x, .5*f.deep])), way*f.along) for x, way in ((0., -1.), (f.long, 1.))]
        at, out = min(ends, key=lambda e: np.hypot(*(e[0]-t.there(np.array([t.gate, 0.])))))
        k = 1+len(self.patches.get(f'{OWN}Ale-stake 1', []))
        self.prototype(f'{OWN}Ale-stake {k}', lambda: signs.bush(self.own('ale-stake', k), k)).append(
            [*at, f.z+2.72, float(np.arctan2(out[0], -out[1])), 1., 0., 0.])
        if t.drinks is None:
            return
        u, v = t.drinks
        for name, a, b, way in (('long form', 2.2, v-1.6, t.into), ('long form', 2.2, v+1., t.into), ('laid table', t.wide-1.55, v-1.2, t.into),
                                ('form', t.wide-2.2, v-1.2, t.into), ('form', t.wide-.92, v-1.2, t.into), ('casks', t.wide-1.6, v+1.6, -t.into)):
            q = t.there(np.array([a, b]))
            self.stood(name, q, way, high(q), rng)

    def grown(self, h, rng, high):
        """Kale, leeks and onions, a row of beans on sticks, and bare earth where they
        have been lifted."""
        a, b, c, d = h.bed
        rows = int((d-b)/1.55)
        for i in range(rows):
            for off in (-.22, .22):
                kind = str(rng.choice(['Kale', 'Kale', 'Leeks', 'Leeks', 'bare']))
                if kind == 'bare':
                    continue
                s = np.arange(a+.35, c-.3, .42 if kind == 'Kale' else .17)
                s = s[rng.random(len(s)) < .87]
                v = b+1.55*(i+1)+off+rng.normal(0., .04, len(s))
                on = v < d-.2
                for q in h.toft.there(np.stack([s+rng.normal(0., .03, len(s)), v], 1)[on]):
                    k = int(rng.integers(3))
                    self.prototype(f'{OWN}{kind} {k+1}', lambda: stamford.plant(kind, self.own(kind, k))).append(
                        [*q, high(q)-.012, rng.uniform(0., 6.28), rng.uniform(.75, 1.25), 0., 0.])
        # hurdles keep the hens out
        for (u0, v0), (u1, v1), way in (((a-.45, b-.45), (c+.45, b-.45), True), ((a-.45, d+.45), (c+.45, d+.45), False), ((a-.45, b-.45), (a-.45, d+.45), False), ((c+.45, b-.45), (c+.45, d+.45), False)):
            p, q = np.array([u0, v0]), np.array([u1, v1])
            long = np.hypot(*(q-p))
            n = max(1, int(round(long/1.85)))
            gap = int(np.clip((np.clip(h.before()[0], a, c)-u0)/long*n, 0, n-1)) if way else -1
            for k in range(n):
                if k != gap:
                    self.hurdle(h.toft.there(p+(q-p)*(k+.5)/n), h.toft.there(q)-h.toft.there(p), long/n)

    def stood(self, name, at, along, z, rng):
        """A thing of the household outside, with its back to the wall."""
        many, half, deep, _ = household.measures(name)
        k = int(rng.integers(many))
        title = household.titled(name, k)
        make = household.PIECES[name][4] if name in household.PIECES else household.shops.STOCK[name][3]
        self.prototype(title, lambda: wares.righted(make(self.lone(title), k))).append([*at, z, float(np.arctan2(along[1], along[0])), 1., 0., 0.])
        self.taken.append(stamford.yards_rect(at, along, (half, deep)))

    def fence(self, h, fenced):
        """Hurdles by the lane, dead hedges at the sides and behind."""
        t, rng = h.toft, self.lone('fence', h.toft.name)
        corners = [np.array(p, float) for p in ((0., 0.), (t.wide, 0.), (t.wide, t.deep), (0., t.deep))]
        for side in range(4):
            a, b = corners[side], corners[(side+1) % 4]
            long = np.hypot(*(b-a))
            n = int(round(long/1.88))
            for k in range(n):
                p = a+(b-a)*(k+.5)/n
                at = t.there(p)
                if side == 0 and abs(p[0]-h.gate[0]) < 1.55 or side == 2 and abs(p[0]-h.back[0]) < 1.15 and not t.empty:
                    continue
                if any(np.hypot(*(at-q)) < 1.1 for q in fenced) or len(self.land.trees) and np.hypot(*(self.land.trees-at).T).min() < .7:
                    continue
                if t.empty and rng.random() < (.62 if side == 0 else .38):
                    continue
                fenced.append(at)
                (self.hurdle if side == 0 and not t.empty else self.hedge)(at, t.there(b)-t.there(a), long/n, z=self.high(h, *at)-.03)

    def high(self, h, x, y):
        """The new ground of a holding at one point."""
        x, y = np.array([x], float), np.array([y], float)
        old = self.land.old.at(np.stack([x, y], 1))[:, 2]
        z, _, _ = h.ground(x, y, old)
        low = min(f.outside(x, y)[0] for f in h.frames) < ROUND-.4
        return (z if low else np.maximum(z, old))[0]+ABOVE

    def surface(self, h):
        """The ground of a toft once more, a finger above the old one, as far as somebody
        has changed it, and the heights by which he walks there."""
        t = h.toft
        u, v = np.arange(-2.75, t.wide+2.76, CELL), np.arange(-5., t.deep+2.76, CELL)
        n, m = len(u), len(v)
        q = t.there(np.stack(np.meshgrid(u, v, indexing='ij'), -1).reshape(-1, 2))
        row = self.land.old.at(q)
        old = row[:, 2].copy()
        z, worn, dug = h.ground(*q.T, old)
        out = np.min([f.outside(*q.T) for f in h.frames], 0)
        near = out < ROUND+.9
        z = np.where(out < ROUND-.4, z, np.maximum(z, old))
        on = (near | (abs(z-old) > .012) | (worn > .03) | (dug > .03)).reshape(n, m)
        on = ndimage.binary_dilation(on, iterations=1)
        rim = on & ~ndimage.binary_erosion(on, iterations=1)
        rim[[0, -1]] |= on[[0, -1]]
        rim[:, [0, -1]] |= on[:, [0, -1]]
        p = np.column_stack([q, 0.*old])
        soil = np.array([.80, .655, .53])*np.exp(.55*(noise(p, .9, 311)-.5)+.45*(noise(p, .22, 312)-.5)+.3*(noise(p, 4., 313)-.5))[:, None]
        soil += (np.array([.50, .395, .315])*np.exp(.7*(noise(p, .16, 314)-.5))[:, None]-soil)*dug[:, None]
        mud = h.mud(*q.T)*worn
        soil *= (1.-.46*mud)[:, None]
        # The turf of a yard is short and dull.
        row[:, 8:11] += (soil-row[:, 8:11])*worn[:, None]
        row[:, 15] += (-1.02-row[:, 15])*worn
        row[:, 3] += (.88-.40*mud-row[:, 3])*worn
        row[:, 7] += (.018-row[:, 7])*worn
        row[:, 2] = z+np.where(rim.ravel(), -.05, ABOVE+.006*(noise(p, .35, 315)-.5))
        high = z.reshape(n, m)
        du, dv = np.gradient(high, CELL)
        up = -du.reshape(-1, 1)*t.right-dv.reshape(-1, 1)*t.into
        normal = unit(np.column_stack([up, np.ones(len(up))]))
        same = smooth(abs(z-old)/.03)[:, None]
        row[:, 4:7] = unit(unit(row[:, 4:7])*(1.-same)+normal*same)
        row[:, 14] = 0.
        i, j = (k.ravel() for k in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
        k = i*m+j
        cell = on[i, j] & on[i+1, j] & on[i, j+1] & on[i+1, j+1]
        k = k[cell]
        f = np.concatenate([np.stack([k, k+m, k+m+1], 1), np.stack([k, k+m+1, k+1], 1)])
        a, b, c = (row[f[:, k], :2] for k in range(3))
        f[(b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0] < 0.] = f[(b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0] < 0.][:, ::-1]
        ids, f = np.unique(f, return_inverse=True)
        self.soil.append((f'Ground | {OWN}{t.name}', row[ids].astype('f4'), f.reshape(-1, 3)))
        for f_ in h.frames:
            self.sunk.append(np.round(f_.corners(ROUND-.45), 3).tolist())
            self.bare.append(np.round(f_.corners(.75), 3).tolist())
            self.bare.append(np.round([f_.there(np.array(p)) for p in ((-.3, -4.2), (f_.long+.3, -4.2), (f_.long+.3, 0.), (-.3, 0.))], 3).tolist())
        if h.bed is not None:
            a, b, c, d = h.bed
            self.bare.append(np.round(t.there(np.array([(a, b), (c, b), (c, d), (a, d)])), 3).tolist())
        for line in h.lines:
            line = line[::3] if len(line) > 6 else line
            for a, b in zip(line[:-1], line[1:]):
                side = .38*np.array([-(b-a)[1], (b-a)[0]])/max(np.hypot(*(b-a)), 1e-6)
                self.bare.append(np.round(t.there(np.array([a+side, a-side, b-side, b+side])), 3).tolist())
        self.walked(h, q)

    def walked(self, h, q):
        """The same for his feet, on the points of the village's field."""
        lower = self.land.lower
        lo = np.floor((q.min(0)-lower)/PITCH).astype(int)
        nx, ny = np.ceil((q.max(0)-lower)/PITCH).astype(int)-lo+1
        x, y = np.meshgrid(lower[0]+(lo[0]+np.arange(nx))*PITCH, lower[1]+(lo[1]+np.arange(ny))*PITCH)
        x, y = x.ravel(), y.ravel()
        old = self.land.height(x, y)
        z, worn, dug = h.ground(x, y, old)
        u, v = h.toft.own(x, y)
        inside = (u > -2.6) & (u < h.toft.wide+2.6) & (v > -4.8) & (v < h.toft.deep+2.6)
        out = np.min([f.outside(x, y) for f in h.frames], 0)
        z = np.where(out < ROUND-.45, z, np.maximum(z, old))+ABOVE
        for f in h.frames:
            if h.toft.empty:
                continue
            a, b = f.own(x, y)
            floor = f.outside(x, y) < -.05
            for side, y0 in (('S', 0.), ('N', f.deep)):
                for how, s, e, _, _ in f.spec.holes.get(side, ()):
                    if how in ('door', 'pair', 'outer'):
                        floor |= (a > s+.5*f.long-.1) & (a < e+.5*f.long+.1) & (abs(b-y0) < .38)
            z[floor] = f.z
        # Where the old ground is taken away every point has to be told.
        gone = np.zeros(len(x), bool)
        for f in h.frames:
            a, b = f.own(x, y)
            gone |= (abs(a-.5*f.long) < .5*f.long+ROUND-.2) & (abs(b-.5*f.deep) < .5*f.deep+ROUND-.2)
        said = gone | inside & ((abs(z-ABOVE-old) > .006) | (worn > .05) | (out < ROUND))
        # Where two yards lie over each other he stands on the one that is seen.
        there = self.trodden[lo[1]:lo[1]+ny, lo[0]:lo[0]+nx]
        z = np.where(said, np.maximum(z, there.ravel()), z)
        there[said.reshape(ny, nx)] = z[said]
        self.fields.append(dict(lower=(lower+lo*PITCH).tolist(), shape=[int(nx), int(ny)],
                                height_mm=np.rint(1000.*np.where(said, z, UNSAID)).astype(int).tolist()))

    # the hedge round the land

    def ring(self):
        """A low bank with a dead hedge and thorns on it, all the way round."""
        at, d, long = hem.drawn(RING, closed=False)
        self.line = at
        line = np.concatenate([at-d*.25*long, at+d*.25*long])
        order = np.argsort(np.r_[np.arange(len(at)), np.arange(len(at))+.5])
        self.closed = np.array(RING)
        # Each gate stands in the line of the hedge.
        self.gates = [int(np.hypot(*(at-np.array(g)).T).argmin()) for g in GATES]
        gates = at[self.gates]
        fall = np.stack(self.land.slope(*at.T, 1.6), 1)
        side = np.stack([-d[:, 1], d[:, 0]], 1)
        # Outwards is the side away from the village.
        out = side*np.where(hem.inside(self.closed, *(at+side*3.).T), -1., 1.)[:, None]
        rng = self.own('ring')
        trees = self.land.trees
        for i, (p, way) in enumerate(zip(at, d)):
            gate = min(np.hypot(*(p-g)) for g in gates)
            if gate > 2.6:
                self.hedge(p, way, long, half=hem.THICK)
            for _ in range(rng.poisson(.62 if gate > 4. else 0.)):
                q = p+way*rng.uniform(-.9, .9)+out[i]*rng.normal(.35, .55)
                if np.hypot(*(trees-q).T).min() < 1.1:
                    continue
                self.grows(str(rng.choice(['thorn', 'thorn-open', 'sloe', 'hazel', 'elder', 'thicket'], p=[.30, .14, .26, .14, .05, .11])), q, rng.uniform(.62, 1.05), rng)
            if rng.random() < .045 and gate > 7.:
                q = p+out[i]*rng.uniform(1.6, 3.5)
                self.grows(str(rng.choice(['elm-young', 'rowan', 'elm', 'oak', 'elder-old'], p=[.32, .24, .16, .10, .18])), q, rng.uniform(.75, 1.05), rng)
        for i in self.gates:
            self.gate(at[i], d[i], out[i])
            # and the hedge comes up to its posts
            for s in (-1., 1.):
                self.hedge(at[i]+d[i]*s*2.85, d[i], 1.9, half=.6)
        self.bank(at, d)

    def gate(self, at, along, out, z=None, shut=False):
        """A gate in a hedge. An open one has swung away from the village."""
        along = unit(np.asarray(along, float))
        if along[0]*out[1]-along[1]*out[0] < 0.:
            along = -along
        if shut:
            self.laid('Field gate', lambda: quay.field_gate(self.own('field gate')), at, along, z=z, tilt=.8)
            self.taken.append(stamford.yards_rect(at, along, (2.4, .14)))
            return
        swung = 1.75
        self.laid('Open gate', lambda: quay.field_gate(self.own('field gate'), swung=swung), at, along, z=z, tilt=.8)
        leaf = np.cos(swung)*along+np.sin(swung)*np.array([-along[1], along[0]])
        self.taken.append(stamford.yards_rect(at-along*1.72+leaf*1.7, leaf, (1.7, .10)))
        self.taken += [stamford.yards_rect(at+along*s*1.95, along, (.32, .14)) for s in (-1., 1.)]

    def bank(self, at, d):
        """The earth under it."""
        n = len(at)
        off = np.array([-2.5, -1.9, -1.3, -.8, -.35, 0., .35, .8, 1.3, 1.9, 2.5])
        fine = np.linspace(0., n-1., 3*(n-1)+1)
        p = np.stack([np.interp(fine, np.arange(n), at[:, k]) for k in (0, 1)], 1)
        way = unit(np.stack([np.interp(fine, np.arange(n), d[:, k]) for k in (0, 1)], 1))
        side = np.stack([-way[:, 1], way[:, 0]], 1)
        q = (p[:, None]+side[:, None]*off[None, :, None]).reshape(-1, 2)
        row = self.land.old.at(q)
        far = np.tile(off, len(p))
        s = np.column_stack([q, 0.*far])
        ends = np.minimum(np.arange(len(p)), len(p)-1-np.arange(len(p)))/6.
        gate = np.min([np.hypot(*(q-at[g]).T) for g in self.gates], 0)
        much = np.repeat(np.clip(ends, 0., 1.), len(off))*smooth((gate-2.2)/2.)
        high = much*np.exp(-(far/.80)**2)*(.34+.22*(noise(s, 3.1, 321)-.5)+.12*(noise(s, .8, 322)-.5))
        row[:, 2] += high+np.where(abs(far) > 2.2, -.05, ABOVE)
        dull = smooth(high/.2)[:, None]
        row[:, 8:11] *= np.exp(dull*(.7*(noise(s, .6, 323)-.5)+.5*(noise(s, 2.6, 324)-.5))[:, None])*(1.-.12*dull)
        tilt = (2.*far/.80**2*high)[:, None]*np.repeat(side, len(off), 0)
        up = unit(row[:, 4:7])
        row[:, 4:7] = unit(np.column_stack([up[:, :2]/np.maximum(up[:, 2:], .2)+tilt, np.ones(len(up))]))
        row[:, 14] = 0.
        m = len(off)
        i, j = (k.ravel() for k in np.meshgrid(np.arange(len(p)-1), np.arange(m-1), indexing='ij'))
        k = i*m+j
        f = np.concatenate([np.stack([k, k+m, k+m+1], 1), np.stack([k, k+m+1, k+1], 1)])
        a, b, c = (row[f[:, k], :2] for k in range(3))
        turn = (b-a)[:, 0]*(c-a)[:, 1]-(b-a)[:, 1]*(c-a)[:, 0] < 0.
        f[turn] = f[turn][:, ::-1]
        self.soil.append((f'Ground | {OWN}bank', row.astype('f4'), f))

    def grows(self, kind, at, scale, rng, lift=-.10):
        z = float(self.land.height(*at))
        self.trees.append(dict(species=kind, root=[round(float(at[0]), 3), round(float(at[1]), 3), round(z+lift, 3)],
                               angle=round(float(rng.uniform(0., 6.28)), 3), scale=round(float(scale), 3)))

    def lanes(self):
        """The lane to the last houses of West Row, and dead hedges between the crofts,
        with a gap to drive through."""
        line = trods.way.spline(np.array(NORTHWARDS), .25)
        long = .25*len(line)
        v, f, _, _ = trods.strip(self.land.old, line, 1.9, trods.wheels(([0., 10., .7*long, long], [1., .95, .8, .55]), 951), 951)
        self.soil.append((f'Ground | {OWN}north lane', v, f))
        self.bare.append(trods.outline(line, 1.0))
        for line, gates in CROFTS:
            at, d, long = hem.drawn(line, closed=False)
            open_ = [int(np.hypot(*(at-np.array(g)).T).argmin()) for g in gates]
            for p, way in zip(at, d):
                if min(np.hypot(*(p-at[i])) for i in open_) > 2.6 and np.hypot(*(self.land.trees-p).T).min() > .8:
                    self.hedge(p, way, long)
            for i in open_:
                self.gate(at[i], d[i], np.array([-d[i][1], d[i][0]]))
                for s in (-1., 1.):
                    self.hedge(at[i]+d[i]*s*2.75, d[i], 1.7)

    # beyond

    def commons(self):
        """The land between the houses."""
        self.land_use = commons.Commons(self)
        self.land_use.grow()

    def outer(self):
        """The open fields and the dales outside the hedge, see outland.py."""
        from bare import spread
        water = np.concatenate([spread(v[:, :2].astype(float), f, .6) for name, v, f in self.village_parts() if name.startswith(('Pond |', 'Wet bank |'))])
        shift, end = way.VILLAGE[:2], way.A[2]+46.
        first, on = way.ROAD.points[0]-shift, way.ROAD.way[0]

        def village(x, y):
            hedge = hem.beside(self.line, x, y)*np.where(hem.inside(self.closed, x, y), -1., 1.)
            return np.minimum(hedge, hem.beside(water, x, y)-3.5)

        def road(x, y):
            far, s = (v.reshape(x.shape) for v in way.ROAD.near(x.ravel()+shift[0], y.ravel()+shift[1]))
            ahead = (x-first[0])*on[0]+(y-first[1])*on[1]
            return np.where(s < .02, np.maximum(-ahead-.2, abs(far)-lane.Lane.HALF), np.maximum(abs(far)-lane.Lane.HALF, s-end))+.9
        self.waters, self.wide = [], None
        self.beyond = outland.Outland(self, village, road)
        self.beyond.grow()

    def told(self, x, y):
        """Where the lane to York says how high its ground is, at a point and all round it."""
        if self.said is None:
            return np.zeros(np.shape(x), bool)
        nx, ny = self.said['shape']
        there = np.array(self.said['height_mm']).reshape(ny, nx) > -300000
        there = ndimage.binary_erosion(there, np.ones((9, 9), bool))
        i, j = (np.rint((np.asarray(v)-lo)/PITCH).astype(int) for v, lo in zip((x, y), self.said['lower']))
        on = (i >= 0) & (i < nx) & (j >= 0) & (j < ny)
        out = np.zeros(on.shape, bool)
        out[on] = there[j[on], i[on]]
        return out

    def strewn(self):
        """What lies about in the yards: straw and muck, chips by the block, what beasts let
        fall, and small stones where many feet go."""
        for h in self.held:
            t, rng = h.toft, self.lone('strewn', h.toft.name)
            if t.empty or t.kind == 'bare':
                continue
            n = int(6.*t.wide*t.deep)
            u, v = rng.uniform(-1.5, t.wide+1.5, n), rng.uniform(-2., t.deep+1., n)
            q = t.there(np.stack([u, v], 1))
            worn = h.ground(*q.T, np.zeros(n))[1]
            out = np.min([f.outside(*q.T) for f in h.frames], 0)
            free = (worn > .4) & (out > .12) & (self.land_use.at(self.land_use.wall, *q.T) > .3)
            barn = np.min([np.hypot(*(q-d).T) for f in h.frames[1:] for d, _ in f.doors()] or [np.full(n, 99.)], 0)
            wall = np.exp(-((out-.3)/.45)**2)
            heaps = noise(np.column_stack([q, 0.*u]), 1.9, 361)
            blocks = [np.array(r[:2]) for r in self.patches.get(OWN+'Chopping block', ())]
            wood = np.min([np.hypot(*(q-b).T) for b in blocks] or [np.full(n, 99.)], 0)
            dice = rng.random(n)
            for name, many, make, share in (('Litter', 6, street.litter, .07+.32*wall+.55*np.exp(-(barn/2.6)**2)+.30*(heaps > .62)), ('Chips', 3, lambda r: street.sweepings(r, 'Chips'), .9*np.exp(-(wood/.85)**2)),
                                             ('Hoof', 3, lambda r: street.sweepings(r, 'Hoof'), .015+.10*np.exp(-(barn/3.4)**2)), ('Grit', 4, street.grit, .30),
                                             ('Kitchen', 4, lambda r: street.sweepings(r, 'Kitchen'), .05*wall)):
                on = free & (rng.random(n) < share)
                x, y = q[on].T
                z, dx, dy = self.yard_top(h, x, y)
                for a, b, c, d, e, k, s in zip(x, y, z, dx, dy, rng.integers(many, size=on.sum()), rng.uniform(.7, 1.15, on.sum())):
                    self.prototype(f'{OWN}{name} {k+1}', lambda: make(self.own(name, int(k)))).append([a, b, c+.002, float(rng.uniform(0., 6.28)), s, d, e])

    def yard_top(self, h, x, y):
        """The ground of a yard that one sees, and its fall."""
        def at(x, y):
            old = self.land.old.at(np.stack([x, y], 1))[:, 2]
            z = h.ground(x, y, old)[0]
            low = np.min([f.outside(x, y) for f in h.frames], 0) < ROUND-.4
            return np.where(low, z, np.maximum(z, old))+ABOVE
        if not len(x):
            return x, x, x
        e = .15
        return at(x, y), (at(x+e, y)-at(x-e, y))/(2*e), (at(x, y+e)-at(x, y-e))/(2*e)

    def turf(self):
        """Tufts where the prepared village has none: on the lawns at its rim, and beyond
        the hedge as far as one sees single ones."""
        rng = self.own('turf')
        kinds = {'green': (('Pasture | Rising', 5, .20), ('Pasture | Combed', 4, .16), ('Pasture | Low sprays', 5, .22), ('Pasture | Close bite', 5, .26), ('Dale | Rough chalk', 4, .10),
                           ('Wayside | Bent', 3, .06)),
                 'straw': (('Fields | Cut grain', 3, .72), ('Pasture | Stubble', 4, .20), ('Wayside | Scattered blades', 4, .08))}
        from scipy.spatial import cKDTree
        have = cKDTree(np.concatenate([np.array(r, float)[:, :2] for r in self.land.site['patches'].values() if len(r)]))
        lo, hi = np.array([-290., -420.]), np.array([290., 260.])
        p = rng.uniform(lo, hi, (int(.62*np.prod(hi-lo)), 2))
        edge = hem.beside(self.line, *p.T)
        within_ = hem.inside(self.closed, *p.T)
        keep = np.where(within_, 1., np.clip(1.15-edge/95., 0., 1.))
        p, edge, within_ = (q[rng.random(len(p)) < keep] for q in (p, edge, within_))
        # not in the road to York, whose strip has grass of its own
        p = p[~((p[:, 0] < -172.) & (p[:, 1] > 17.) & (p[:, 1] < 149.))]
        few = np.array([len(q) for q in have.query_ball_point(p, 1.6)])
        p = p[few < 1+3*rng.random(len(p))]
        # Nothing grows in the houses, on the beds or where they walk every day.
        free = np.ones(len(p), bool)
        for h in self.held:
            t = h.toft
            near = np.flatnonzero(np.hypot(*(p-t.there(np.array([.5*t.wide, .5*t.deep]))).T) < .6*(t.wide+t.deep))
            for f in h.frames:
                free[near] &= f.outside(*p[near].T) > .30
            _, worn, dug = h.ground(*p[near].T, np.zeros(len(near)))
            free[near] &= (dug < .2) & (worn < .35+.5*rng.random(len(near)))
        p = p[free]
        # Beyond the hedge they stand on the new ground, and on no way and in no water.
        out = self.beyond.at(self.beyond.out, *p.T) > outland.FIRST
        p = p[~out | self.beyond.clear(*p.T, .45) & (self.beyond.at(self.beyond.brook, *p.T) > 2.)]
        out = self.beyond.at(self.beyond.out, *p.T) > outland.FIRST
        row = self.land.old.at(p)
        z, dx, dy = self.beyond.top(*p[out].T)
        row[out, 2], row[out, 4:7] = z-.02, unit(np.column_stack([-dx, -dy, np.ones(len(z))]))
        grass = -1.-row[:, 15]
        yellow = row[:, 8]/np.maximum(row[:, 9], 1e-3)
        clump = noise(np.column_stack([p, 0.*p[:, 0]]), 6., 331)
        for look, on in (('green', (grass > .82) & (yellow < 1.45)), ('straw', (yellow >= 1.45) & (grass > .1))):
            q, r, c = p[on], row[on], clump[on]
            stays = rng.random(len(q)) < np.clip(.35+1.5*(c-.35), .08, 1.)
            q, r = q[stays], r[stays]
            share = np.array([k[2] for k in kinds[look]])
            which = rng.choice(len(share), len(q), p=share/share.sum())
            for k, (name, many, _) in enumerate(kinds[look]):
                here = np.flatnonzero(which == k)
                for i, v in zip(here, rng.integers(many, size=len(here))):
                    up = r[i, 4:7]
                    if up[2] < .64:               # nothing holds on to the wall of a pit
                        continue
                    self.lend(f'{name} {v+1:02}', [*q[i], r[i, 2], rng.uniform(0., 6.28), rng.uniform(.85, 1.2), *(-up[:2]/max(up[2], .2))])
        print('tufts', sum(len(v) for k, v in self.patches.items() if k not in self.stock))

    def lend(self, name, row):
        """One more copy of a mesh that the village has."""
        self.patches.setdefault(name, []).append([float(v) for v in row])

    def country(self):
        """Hedges on the far fields, trees, and houses with smoke."""
        rng = self.own('country')
        far = np.array([p['root'][:2] for p in json.loads((self.village.path.with_suffix('.plants.json')).read_text(encoding="utf8"))])
        near = far[np.hypot(*far.T) < 1500.]
        print('trees that stand out there', len(near))
        # Furlongs and closes: lines of thorn with a tree here and there.
        for a, b in FAR_HEDGES:
            a, b = np.array(a, float), np.array(b, float)
            long = np.hypot(*(b-a))
            s = np.arange(0., long, 1.7)
            bend = 7.*np.sin(s/long*np.pi)*(rng.random()-.5)+2.2*np.sin(s/41.+a[0])
            d = (b-a)/long
            q = a+d*s[:, None]+np.array([-d[1], d[0]])*(bend+rng.normal(0., .35, len(s)))[:, None]
            gaps = noise(np.column_stack([q, 0.*s]), 17., 341) > .30
            for p in q[gaps & ~self.near_land(q)]:
                tall = rng.random() < .055
                self.grows(str(rng.choice(['elm', 'oak', 'elm-young', 'rowan'], p=[.3, .3, .25, .15]) if tall else rng.choice(['thorn', 'sloe', 'hazel', 'thicket', 'thorn-open'], p=[.32, .26, .16, .14, .12])), p,
                           rng.uniform(.8, 1.15), rng)
        for (x, y), wide, many in COPSES:
            q = rng.normal(0., 1., (many, 2))*[wide, .7*wide]
            q = q[np.hypot(*(q/[wide, .7*wide]).T) < 1.9]+[x, y]
            for p in q[~self.near_land(q)]:
                self.grows(str(rng.choice(['oak', 'elm', 'elm-young', 'hazel', 'thorn', 'rowan'], p=[.26, .20, .16, .18, .12, .08])), p, rng.uniform(.8, 1.2), rng)
        # houses of the next places
        for (x, y), turn, kinds in STEADS:
            for k, name in enumerate(kinds):
                q = np.array([x, y])+[(k % 3)*19.+rng.normal(0., 3.), (k//3)*24.+rng.normal(0., 3.)]
                if self.near_land(q[None])[0]:
                    continue
                f = tofts.Frame(name, q, (np.cos(turn+rng.normal(0., .2)), np.sin(turn+rng.normal(0., .2))), 0.)
                f.z = float(self.land.height(*np.array(f.corners()).T).mean())+.15
                self.raised_far(f)
        print('trees and bushes', len(self.trees))

    @staticmethod
    def near_land(q):
        """Which points the new outer land covers."""
        return ((q > outland.LOWER) & (q < outland.UPPER)).all(1)

    def raised_far(self, f):
        self.patches[OWN+f.name].append([*f.at, f.z, float(np.arctan2(f.along[1], f.along[0])), 1., 0., 0.])
        if f.spec.vent is not None:
            self.smokes.append([*f.there(np.array([f.spec.vent+.5*f.long, .5*f.deep])), f.z+f.spec.spring+f.spec.pitch*.5*f.deep+.25, .9])

    # the file

    def stands(self, at, out, many, room=.50, others=(), away=1.9, apart=.95, wide=7.):
        """So many free places near a point, each with so much room round it and so far
        from the next one and from the others, the nearest first."""
        along = np.array([-out[1], out[0]])
        a, b = np.meshgrid(np.arange(.3, 7., .25), np.arange(-wide, wide+.01, .25))
        q = at+a.reshape(-1, 1)*out+b.reshape(-1, 1)*along
        boxes = self.boxes
        near = boxes[(abs(.5*(boxes[:, 0]+boxes[:, 2])-at[0]) < wide+5.+.5*(boxes[:, 2]-boxes[:, 0])) & (abs(.5*(boxes[:, 1]+boxes[:, 3])-at[1]) < wide+5.+.5*(boxes[:, 3]-boxes[:, 1]))]
        d = np.maximum(np.maximum(near[None, :, :2]-q[:, None], q[:, None]-near[None, :, 2:]), 0.)
        q = q[np.hypot(d[..., 0], d[..., 1]).min(1) > room]
        out_ = []
        for p in q[np.argsort(np.hypot(*(q-at-out*.8).T))]:
            if all(np.hypot(*(p-o)) > apart for o in out_) and all(np.hypot(*(p-o)) > away for o in others):
                out_.append(p)
            if len(out_) == many:
                break
        assert len(out_) == many, (at, many, len(out_))
        return out_

    def people(self):
        """Where those who live there sleep, eat and work in the yard, for
        assets/life/places.json. src/parish/rounds.rs sends them there."""
        file = HERE.parents[1]/'assets'/'life'/'places.json'
        text = file.read_text(encoding='utf8')
        folk = json.loads((HERE.parents[1]/'assets'/'story'/'residents.json').read_text(encoding='utf8'))['people']
        lives = collections.Counter(p['house'] for p in folk)
        self.boxes = np.concatenate([stamford.stops(self), np.array(self.land.site['barriers'], float)])
        said = lambda q, way: json.dumps([[round(float(v), 2)+0. for v in q], [round(float(v), 2)+0. for v in unit(np.asarray(way, float))]])
        for it in self.homes:
            spots = [said(q, way) for q, way in it.places(.68)]
            entry = re.search(rf'    {{ "id": "{it.name}".*?}}(?=,?\n)', text, re.S)
            if entry is None or len(spots) < 3:
                continue
            at, out = it.front
            many = lives[it.name]
            drinks = []
            if it.name == 'west-3':
                # Those who drink with the ale-wife stand and sit before her door.
                ring = next(h.toft.there(np.array(h.toft.drinks, float)) for h in self.held if h.toft.name == it.name)
                bench, = self.stands(at+out*.8+np.array([-out[1], out[0]])*2.2, out, 1, .75, [ring], 3.0)
                drinks = [('alehouse', ring), ('ale-bench', bench)]
            yard = [said(q, out) for q in self.stands(at, out, max(3, many), others=[q for _, q in drinks])]
            rows = ',\n      '.join(f'"{what}": [{", ".join(some)}]' for what, some in (('bed', spots[:8]), ('table', spots[:max(6, many)]), ('yard', yard)))
            text = text[:entry.start()]+f'    {{ "id": "{it.name}", "basis": "{BASIS}",\n      {rows} }}'+text[entry.end():]
            for name, q in drinks:
                text = re.sub(rf'("id": "{name}", "at": )\[[^\]]*\]', lambda m: m[1]+json.dumps([round(float(v), 2) for v in q]), text)
        text = self.afield(text)
        lane = json.dumps([list(p) for p in NORTHWARDS[:-1]])
        if NORTH_LANE not in text:
            text = text.replace('    { "name": "On to Malton"', f'    {{ "name": "{NORTH_LANE}", "points": {lane} }},\n    {{ "name": "On to Malton"', 1)
        file.write_text(text, encoding='utf8', newline='\n')

    def afield(self, text):
        """Whoever works in the open fields stands where there is something to do: two or three
        by each stook, and one or two by the heaps of dung on the fallow."""
        for place, near, kind, many, each in (('strips', (-243., -44.), 'Stook', 26, 3), ('fallow', (24., 221.), 'Dung heap', 12, 2)):
            things = np.concatenate([np.array(v, float)[:, :4] for k, v in self.patches.items() if k.startswith(OWN+kind)])
            things = things[np.argsort(np.hypot(*(things[:, :2]-near).T))]
            rng, spots = self.lone('afield', place), []
            for x, y, _, turn in things:
                side = np.cumsum([rng.uniform(0., 6.28), *rng.uniform(1.6, 2.6, each-1)])
                for a in side[:int(rng.integers(each-1, each+1))]:
                    way = np.array([np.cos(a), np.sin(a)])
                    q = np.array([x, y])+way*rng.uniform(.98, 1.15)
                    d = np.maximum(np.maximum(self.boxes[:, :2]-q, q-self.boxes[:, 2:]), 0.)
                    if np.hypot(*d.T).min() > .36 and all(np.hypot(*(q-p)) > 1. for p, _ in spots):
                        spots.append((q, -way))
                if len(spots) >= many:
                    break
            say = lambda v: [round(float(k), 2)+0. for k in v]
            rows = [[say(q), say(w)] for q, w in spots]
            new = f'"at": {rows[0][0]}, "faces": {rows[0][1]}, "others": {json.dumps(rows[1:])}, '
            text, n = re.subn(rf'(\{{ "id": "{place}", )"at": .*?("does")', lambda m: m[1]+new+m[2], text)
            assert n == 1, place
        return text

    def write(self):
        for name in [k for k, v in self.patches.items() if not v]:
            for of in (self.patches, self.stock, self.solids):
                of.pop(name, None)
        meshes = [(name, *mesh) for name, mesh in self.parts]+[(name, *self.stock[name].arrays()) for name in sorted(self.stock)]
        kinds = {kit.KINDS[int(k)] for _, v, _ in meshes for k in np.unique(v[:, 12])}-{'plain', 'blades'}
        # Where the village has no such map the nearest one serves.
        names = ['ground']+sorted({INSTEAD.get(k, k) for k in kinds}-{'ground'})
        looks = {k: (names.index(INSTEAD.get(k, k)), *self.village.surface(INSTEAD.get(k, k))) for k in kinds}
        rows, faces, header, first = [], [], [], 0
        for name, v, f in self.soil:
            rows.append(v.astype('<f4'))
            faces.append(f.astype('<u4')+np.uint32(first))
            header.append(dict(name=name, triangles=len(f), role='surface'))
            first += len(v)
        for name, v, f in meshes:
            full = np.zeros((len(v), 16), '<f4')
            full[:, :3], full[:, 4:7], full[:, 8:11] = v[:, :3], v[:, 3:6], v[:, 6:9]
            full[:, 3], full[:, 7], full[:, 14] = v[:, 9], .04, -1.
            leaf = v[:, 12].astype(int) == kit.KIND['blades']                # lets light through
            full[leaf, 15] = v[leaf, 13]
            for kind, (k, mean, dull, metres) in looks.items():
                ids = v[:, 12].astype(int) == kit.KIND[kind]
                full[ids, 8:11] = np.clip(v[ids, 6:9]/mean, .001, 2.)
                full[ids, 12:14], full[ids, 14] = v[ids, 10:12]/metres, k
                full[ids, 3] = np.clip(v[ids, 9]/dull, .05, 1.)
            rows.append(full)
            faces.append(f.astype('<u4')+np.uint32(first))
            header.append(dict(name=name, triangles=len(f), role=self.roles.get(name, 'surface')))
            first += len(v)
        for name, v, f in self.waters:
            v[:, 14] = len(names)
            rows.append(v)
            faces.append(f.astype('<u4')+np.uint32(first))
            header.append(dict(name=name, triangles=len(f), role='surface'))
            first += len(v)
        names += ['ripples']*bool(self.waters)
        self.ground = self.land
        boxes = stamford.stops(self)
        bad = household.out_of_reach(self.homes, np.concatenate([boxes, np.array(self.land.site['barriers'], float)]))
        print('houses', len(self.homes), 'with something out of reach', bad)
        head = dict(version=1, vertices=first, triangles=sum(map(len, faces)), parts=header, maps=[[n, self.village.maps[n]['sha256']] for n in names], charts=[],
                    ground=self.wide or dict(lower=self.land.lower.tolist(), shape=[1, 1], height_mm=[int(1000*UNSAID)]), fields=self.fields,
                    barriers=np.round(boxes, 3).tolist(), interiors=annex.kept(self.interiors), patches={k: np.round(np.array(v, float), 4).tolist() for k, v in sorted(self.patches.items())},
                    bare=self.bare, sunk=self.sunk, plants=self.trees, lamps=self.lamps, seats=[], fires=[], smokes=np.round(self.smokes, 3).tolist(),
                    solids={k: np.round(v, 3).tolist() for k, v in self.solids.items()}, gone=GONE)
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder/f'{self.name}.json').write_text(json.dumps(head, separators=(',', ':'), allow_nan=False)+'\n', encoding="utf8")
        with (self.folder/f'{self.name}.bin').open('wb') as out:
            for chunk in rows+faces:
                out.write(chunk.tobytes())
        for name, v, _ in sorted(self.soil+meshes, key=lambda q: -len(q[1]))[:14]:
            print(f'{len(v):8} {name}')
        print('corners', first, 'triangles', head['triangles'], 'copies', sum(map(len, self.patches.values())), 'boxes', len(boxes), 'plants', len(self.trees), 'maps', names)


INSTEAD = {'limestone': 'chalk', 'render': 'plaster', 'loam': 'earth', 'litter': 'straw', 'open-chalk': 'chalk'}
# Beyond the hedge: bounds of furlongs, small woods, and other people's houses.
FAR_HEDGES = (((-215., -120.), (-520., -160.)), ((-212., 180.), (-250., 420.)), ((-250., 420.), (40., 470.)), ((60., 190.), (110., 480.)), ((-205., -300.), (-430., -340.)),
              ((-420., -330.), (-520., -160.)), ((-330., -560.), (-120., -500.)), ((-120., -500.), (60., -560.)), ((215., -250.), (420., -190.)), ((420., -190.), (520., 40.)),
              ((230., 40.), (330., 260.)), ((330., 260.), (560., 330.)), ((250., -420.), (470., -480.)), ((-560., 230.), (-420., 470.)), ((130., -420.), (250., -420.)))
COPSES = (((-300., -430.), 34., 60), ((330., -330.), 30., 50), ((300., 160.), 26., 45), ((-110., 330.), 24., 36), ((150., 330.), 28., 44), ((-420., 60.), 30., 40), ((60., -470.), 32., 56))
STEADS = (((250., 390.), .3, ('Low', 'Old', 'Barn', 'Small')), ((-420., -420.), -.4, ('Long', 'Byre', 'Low')), ((470., -330.), .9, ('Old', 'Barn', 'Small', 'Low')))


def main():
    clock = time.time()
    it = Wharram(*sys.argv[1:4])
    print('village', round(time.time()-clock, 1), flush=True)
    for step in ('holdings', 'lanes', 'ring', 'commons', 'outer', 'strewn', 'turf', 'country', 'people'):
        getattr(it, step)()
        print(step, round(time.time()-clock, 1), flush=True)
    it.write()
    print('done', round(time.time()-clock, 1))


if __name__ == '__main__':
    main()
