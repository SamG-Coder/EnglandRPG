"""The two sunk lanes that belong to two places each. Both places get the same
strip of land from here, corner for corner, so that he can go over from one to
the other where nothing else can be seen."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import fence  # noqa: E402
import floor  # noqa: E402, F401
import grain  # noqa: E402
import kit  # noqa: E402
import path  # noqa: E402
import rubble  # noqa: E402
import street  # noqa: E402
import turf  # noqa: E402
import trods  # noqa: E402
import water  # noqa: E402
import way  # noqa: E402
import wood  # noqa: E402
from weather import noise, smooth  # noqa: E402

# the trees that look over a hedge, with the height of each model in metres
TALL = {'oak': 13.5, 'ash': 16.4, 'elm': 12.2, 'birch': 12.6, 'ash-young': 8.6, 'elm-young': 7.5, 'alder': 11.2,
        'willow': 9.2, 'rowan': 7.3, 'ash-wide': 13.8, 'birch-thin': 10.3, 'oak-old': 12.1, 'elm-old': 13.4}
# the bushes that both the village and the way have
LOW = ('sloe', 'thorn', 'thorn-open', 'thicket', 'hazel', 'elder', 'elm-young')
# the pieces of dead hedge near the two locks, which belong to both sides
LOCKS, PANEL = Path(__file__).with_name('locks.json'), 'Lock hedge'
LEVELS = [(.125, 0., 3.5, 0.), (.25, 3.2, 10., .010), (.5, 9.4, 26., .025)]


class Lane:
    # half the width of the strip, and within which the older ground goes
    HALF, INNER = 26., 23.

    def __init__(self, land, name, stretch, lock, shift):
        self.land, self.name, self.stretch, self.lock, self.shift = land, name, stretch, lock, np.array(shift)

    def holds(self, x, y, half=INNER, less=1.5):
        """Whether the strip covers a point well."""
        far, s = way.ROAD.near(x, y)
        a, b = self.stretch
        return (abs(far) < half) & (s > a+less) & (s < b-less)

    def outline(self, half, less, end=0., pitch=.25):
        """A closed line round what it covers, in the way's own metres, so much
        shorter at both ends and at the last one by end more. It goes round the
        cells of a fine grid, because in a narrow bend a line at one distance
        from the road would cross itself."""
        import cv2
        p = way.ROAD.points
        a, b = self.stretch
        p = p[(way.ROAD.metres > a-1.) & (way.ROAD.metres < b+1.)]
        lo = np.floor(p.min(0)-half-2.)
        n = np.ceil((p.max(0)+half+2.-lo)/pitch).astype(int)
        x, y = np.meshgrid(lo[0]+np.arange(n[0])*pitch, lo[1]+np.arange(n[1])*pitch, indexing='ij')
        far, s = way.ROAD.near(x.ravel(), y.ravel())
        on = (abs(far) < half) & (s >= a+less) & (s <= b-less-end)
        # None of it comes near the ground before the start of the road, which
        # the strip does not cover.
        before = ((s < .02) & (self.ahead(x.ravel(), y.ravel()) < .1)).reshape(n).astype('u1')
        near = cv2.dilate(before, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*int(1.7/pitch)+1,)*2))
        on = on.reshape(n) & (near == 0)
        lines, _ = cv2.findContours(on.astype('u1'), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        line = cv2.approxPolyDP(max(lines, key=cv2.contourArea), .8, True)[:, 0, ::-1]
        return lo+line*pitch

    @staticmethod
    def ahead(x, y):
        """How far in front of the first point of the road a place lies."""
        p, d = way.ROAD.points[0], way.ROAD.way[0]
        return (x-p[0])*d[0]+(y-p[1])*d[1]

    def mesh(self):
        p = way.ROAD.points
        lo, hi = p.min(0)//64*64.-64., p.max(0)//64*64.+128.
        a, b = self.stretch

        def keep(x, y):
            s = way.ROAD.near(x, y)[1]
            # Everything before the start of the road is as near to its first
            # point. There the village has a track of its own.
            return (s >= a) & (s <= b) & ((s > .01) | (self.ahead(x, y) > -.4))
        return self.land.sheets(LEVELS, (lo[0], hi[0], lo[1], hi[1]), keep, np.random.default_rng([1368, ord(self.name)]))

    def beyond(self, reach=95., half=95., over=.12):
        """The ground past its last end, as coarse as one sees it from there. The
        village has a bare field in that place, and somebody on a horse looks
        over the bushes at the end. It lies a little over that field."""
        p, b = way.ROAD.points, self.stretch[1]
        p = p[(way.ROAD.metres > b-20.) & (way.ROAD.metres < b+reach+20.)]
        lo, hi = p.min(0)//16*16.-96., p.max(0)//16*16.+112.

        def keep(x, y):
            far, s = way.ROAD.near(x, y)
            return (s > b-.8) & (s < b+reach) & (abs(far) < half)
        return self.land.sheets([(1., 0., 1e3, -over)], (lo[0], hi[0], lo[1], hi[1]), keep, np.random.default_rng([1368, 1, ord(self.name)]))

    def settled(self, x, y, z, old, under=0.):
        """The heights z of the strip, eased at its start and along its sides onto
        the older ground there, of which they differ by up to a hand. Else he
        sees below its edge. Where the older ground is still in place the strip
        lies so far under it."""
        far, s = way.ROAD.near(x, y)
        far, z = abs(far), np.array(z, float)
        start = np.where(s < 8., 1.6-self.ahead(x, y), -9.)
        side = np.where(s < self.lock[0]-10., far-(self.INNER-.2), -9.)
        on = np.flatnonzero((np.maximum(start, side) > -3.) & (far < self.HALF+1.) & (s < self.stretch[1]))
        there = old.at(np.stack([x[on], y[on]], 1)-self.shift[:2], some=True)[:, 2]+self.shift[2]
        on, there = on[np.isfinite(there)], there[np.isfinite(there)]
        edge = np.maximum(start, side)[on]
        z[on] += (there-z[on])*smooth((edge+3.)/3.)-under*smooth((edge+.05)/.3)
        return z

    def sinks(self, x, y, z, village, reach=95., half=95.):
        """The heights z of the ground beyond, as far as it differs from the older one
        there. At its rim it goes under that, for the hill of the survey lies lower in
        places, and its edge stood against the sky like a board."""
        q = np.stack([x, y], 1)-self.shift[:2]
        old = trods.Old(village, [(q.min(0)-20., q.max(0)+20.)]).at(q, some=True)[:, 2]+self.shift[2]
        far, s = way.ROAD.near(x, y)
        rim = np.maximum((abs(far)-half+50.)/45., (s-self.stretch[1]-reach+50.)/45.)
        return np.where(np.isfinite(old), z+(old-.6-z)*smooth(rim), z)

    def loose(self):
        """The stones, roots and tufts that lie and stand on it, and the cut thorns in its gaps."""
        return {**loose(self.land, self.stretch), **self.panels()}

    def panels(self):
        """Those pieces of dead hedge that both places have here."""
        rows = {}
        for n, (x, y, turn, long) in enumerate(json.loads(LOCKS.read_text(encoding='utf8'))[self.name]):
            z = float(self.land.height(np.array([x]), np.array([y]))[0])
            fall = [float(v[0]) for v in self.land.slope(np.array([x]), np.array([y]), .8)]
            d = np.array([np.cos(turn), np.sin(turn)])
            along = float(np.clip(fall@d, -.8, .8))
            rows.setdefault(f'{PANEL} {n % 4+1}', []).append([x, y, z, turn, long, along*d[0], along*d[1]])
        return {name: np.array(r) for name, r in rows.items()}

    def plants(self, half=HALF):
        """Those rows of wood.grow that stand on it."""
        g = wood.grow(self.land, (self.stretch[0]+.5, self.stretch[1]-.5))
        on = abs(way.ROAD.near(g[1], g[2])[0]) < half
        return [v[on] for v in g]

    def behind(self):
        """The trees of the way beyond the strip, whose crowns look over its
        hedges, and the nearest bushes, which one sees at its end."""
        a, b = self.stretch
        g = wood.grow(self.land, (b-.5, b+110.) if a <= 0. else (a-150., a+.5))
        off, s = way.ROAD.near(g[1], g[2])
        near = s < b+30. if a <= 0. else s > a-75.
        on = (np.isin(g[0], list(TALL)) | np.isin(g[0], LOW if a <= 0. else (*LOW, 'sallow')) & near)
        on &= abs(off) < (75. if a <= 0. else 110.)
        if a <= 0.:
            return [v[on] for v in g]
        far = wood.grow(self.land, (150., a-150.))
        rim = self.skyline(*far[:4])
        return [np.concatenate([v[on], w[rim]]) for v, w in zip(g, far)]

    def skyline(self, kinds, x, y, scale):
        """Which of these trees one sees against the sky from the lock."""
        tall = np.isin(kinds, list(TALL))
        top = self.land.height(x, y)+scale*np.array([TALL.get(k, 0.) for k in kinds])
        seen = np.zeros(len(x), bool)
        for s in np.arange(self.lock[0]-22., self.lock[1]+22., 8.):
            eye = way.ROAD.at(s)[0]
            dx, dy = x-eye[0], y-eye[1]
            up = np.where(tall, (top-self.land.height(*eye)-2.)/np.hypot(dx, dy), -9.)
            k = np.round(np.arctan2(dy, dx)/.006).astype(int)
            k -= k.min()
            most = np.full(k.max()+1, -9.)
            np.maximum.at(most, k, up)
            seen |= tall & (up > most[k]-.010)
        return seen

    def hills(self, step=9., toe=None, foot=None):
        """The edge of the Wolds as York sees it over the hedges: one cover of
        turf and crowns, below the trees that stand against the sky. toe says how
        high they are at the most, for a city that reaches to their feet, and foot
        the height and the colour of its own land where they rise from it."""
        x, y = np.meshgrid(np.arange(-420., 720., step), np.arange(-820., 820., step), indexing='ij')
        shape = x.shape
        x, y = x.ravel(), y.ravel()
        ground = self.land.height(x, y)
        if toe is not None:
            ground = np.minimum(ground, toe(x-self.shift[0], y-self.shift[1])+self.shift[2])
        wood = np.maximum(self.land.wooded(x, y), self.land.groves(x, y))
        p = np.stack([x, y, 0.*x], 1)
        crowns = smooth((ground+46.8)/4.)*wood*(4.+3.*noise(p, 21., 141)+3.*noise(p, 9., 142))
        # Its lowest edge lies in the ground, which is deeper by the city.
        z = ground+crowns-(1.5*(1.-smooth((ground+46.8)/2.)) if toe is None else 9.*(1.-smooth((ground+46.8)/7.)))
        dx, dy = np.gradient(z.reshape(shape), step)
        n = kit.unit(np.stack([-dx.ravel(), -dy.ravel(), np.ones(len(x))], 1))
        grass, _, _, _ = self.land.cover(x, y)
        green = np.array([.030, .046, .018])*np.exp(.8*(noise(p, 9., 143)-.5)+.5*(noise(p, 40., 144)-.5))[:, None]
        tone = grass+(green-grass)*wood[:, None]
        if foot is not None:
            low, own = foot(x-self.shift[0], y-self.shift[1])
            share = 1.-smooth((z-low-self.shift[2]-3.)/9.)
            tone = tone+(own-tone)*share[:, None]
        ids = np.arange(len(x)).reshape(shape)
        a, b, c, d = ids[:-1, :-1].ravel(), ids[1:, :-1].ravel(), ids[1:, 1:].ravel(), ids[:-1, 1:].ravel()
        on = ground[np.stack([a, b, c, d])].max(0) > -46.2
        f = np.concatenate([np.stack([a, b, c], 1)[on], np.stack([a, c, d], 1)[on]])
        q, f = np.unique(f, return_inverse=True)
        mesh = kit.Mesh()
        mesh.add(np.stack([x, y, z], 1)[q]-self.shift, n[q], p[q, :2], tone[q], 'ground', f.reshape(-1, 3), 1., 1.)
        return mesh

    def ditch(self):
        """The water in its ditch."""
        return water.puddles(self.land, *self.stretch)

    def sward(self):
        a, b = self.stretch
        return wood.sward(self.land, (a+.5, b-.5), 24.)

    def fallen(self):
        a, b = self.stretch
        return wood.fallen(self.land, (a+.5, b-.5))


def loose(land, stretch=(0., 1e9)):
    """All small things of which there are many: name, and place, turn, scale
    and slope of each."""
    return {**rubble.lie(land, stretch), **turf.lie(land, stretch)}


def piece(name):
    if name.startswith(PANEL):
        return fence.dead_hedge(np.random.default_rng([1368, 61, int(name[-1])]))
    return (turf if name[:-3] in turf.KINDS else rubble).make(name)


def stones(land):
    """The cobbles of the old causeway, piece by piece: which piece of the
    pattern, and the place, turn, scale and slope of each."""
    a, b, left, half, _ = path.STONES
    p = way.ROAD.points[(way.ROAD.metres > a-4.) & (way.ROAD.metres < b+4.)]
    lo, hi = np.floor((p.min(0)-4.)/.5).astype(int), np.ceil((p.max(0)+4.)/.5).astype(int)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1]), indexing='ij'))
    x, y = (i+.5)*.5, (j+.5)*.5
    on = abs(way.ROAD.near(x, y)[0]-left) < half+.4
    i, j, x, y = (v[on] for v in (i, j, x, y))
    look = land.form(x, y)
    on = look['stone'] > .35
    i, j, x, y, share = (v[on] for v in (i, j, x, y, look['stone']))
    dx, dy = (np.clip(v, -.3, .3) for v in land.slope(x, y, .22))
    # Those at the edge have sunk deeper, and in places the mud lies over them.
    p = np.stack([x, y, 0.*x], 1)
    mud = smooth((noise(p, 2.7, 79)*.6+noise(p, 7., 80)*.4-.40)/.22)
    z = land.height(x, y)-.0125-.012*(1.-np.clip(share, 0., 1.))-.021*mud
    return np.stack([i % 12, j % 12], 1), np.stack([x, y, z, 0.*x, 0.*x+1., dx, dy], 1)


def pave(city, land, shift=(0., 0., 0.)):
    """Lay them in a scene. York has the same pattern in its streets."""
    keys, rows = stones(land)
    stock = []
    for (i, j), row in zip(keys, rows-np.array([*shift, 0., 0., 0., 0.])):
        name = f'Dirty cobbles {i:02} {j:02}'
        if name not in city.stock and not stock:
            stock.append(street.cobbles(6, city.own('cobbles'), .5, .5))
        if name in city.stock or stock[0][i, j].count:
            city.prototype(name, lambda: stock[0][i, j]).append(row.tolist())
            yield name


def lanes(land):
    A, B = way.A, way.B
    return (Lane(land, 'A', (0., A[2]+46.), (A[1], A[2]), way.VILLAGE),
            Lane(land, 'B', (B[1]-46., way.station((85., 97.)+way.YORK[:2])), (B[1], B[2]+16.), way.YORK))


def annex(lane, tones, folder, grid):
    """Write a strip for the prepared village: as one of the places that
    src/scene/annex.rs adds to it. grid is where the village's field of heights
    begins, and its pitch."""
    from build import VILLAGE, Village, dressed  # the builder of York
    mean, dull, metres = tones
    shift = lane.shift
    # The village knows no such stones and tufts, so it gets one of each with
    # the strip.
    loose = lane.loose()
    pieces = [(f'Ground | lane {lane.name}', lane.mesh()), (f'Ground | beyond lane {lane.name}', lane.beyond())]
    strip, here = pieces[0][1].count, sum(mesh.count for _, mesh in pieces)
    pieces += [(name, piece(name)) for name in sorted(loose)]
    count, whole = [mesh.triangles() for _, mesh in pieces], kit.Mesh()
    for _, mesh in pieces:
        whole.join(mesh)
    v, f = whole.arrays()
    # Two maps of the village, and one that comes along.
    names, own = ['ground', 'sward', 'bark'], ['open-chalk']
    # Nobody sees from so far away which earth lies there.
    v[strip:here, 12] = np.where(v[strip:here, 12] == kit.KIND['open-chalk'], v[strip:here, 12], kit.KIND['ground'])
    known = {kit.KIND[name] for name in ('ground', 'bark', 'blades', *own)}
    assert set(np.unique(v[:, 12]).astype(int)) <= known, 'the village knows nothing of this earth'
    v = dressed(v, {kit.KIND['ground']: 0, kit.KIND['bark']: 2, kit.KIND['open-chalk']: 3}, mean, dull, metres)
    lo, hi = lane.outline(lane.HALF, 0.).min(0)-shift[:2]-6., lane.outline(lane.HALF, 0.).max(0)-shift[:2]+6.
    old = trods.Old(VILLAGE, [(lo, hi)])
    v[:strip, 2] = lane.settled(*v[:strip, :3].T.astype(float), old, .025)
    v[strip:here, 2] = lane.sinks(*v[strip:here, :3].T.astype(float), VILLAGE)
    v[:here, :3] -= shift.astype('f4')
    for chart in own:
        (Path(folder)/f'{chart}.maps').write_bytes(grain.OWN[chart]()[0].tobytes())
    table = json.loads(VILLAGE.with_suffix('.surfaces.json').read_text(encoding="utf8"))['maps']
    known, sward = Village().rows, lane.sward()
    assert all(name in known for name in sward) and not any(name in known for name in loose)
    patches = {name: rows-np.array([*shift, 0., 0., 0., 0.]) for name, rows in (*sward.items(), *loose.items())}
    plants = lane.plants()
    kinds, x, y, scale, turn, lift = (np.concatenate(both) for both in zip(plants, lane.behind()))
    assert all((VILLAGE.parent/'trees'/f'{k}.treegen').exists() for k in set(kinds)), 'a tree that the village does not know'
    z = lane.land.height(x, y)+lift
    rows = [dict(species=str(k), root=np.round(np.array([a, b, c])-shift, 3).tolist(), angle=round(float(t), 3),
                 scale=round(float(s), 3)) for k, a, b, c, t, s in zip(kinds, x, y, z, turn, scale)]
    boxes = wood.stops(lane.land, plants, lane.stretch, [lane.stretch[1]-2.])-np.array([*shift[:2], *shift[:2]])
    # Far out the cells of the older ground are wide. Past the strip it goes
    # down below the road as well, where it stood up to half a metre too high.
    end = lane.stretch[1]
    longer = Lane(lane.land, lane.name, (lane.stretch[0], end+95.), lane.lock, shift)
    sunk, bare = longer.outline(lane.INNER, 1.5, 8.)-shift[:2], lane.outline(lane.HALF-.5, .5)-shift[:2]
    past = Lane(lane.land, lane.name, (end, end+95.), lane.lock, shift).outline(94., 0.)-shift[:2]
    lower, pitch = np.array(grid[0]), grid[1]
    lo = np.floor((bare.min(0)-lower)/pitch)*pitch+lower
    # so far the field of the village can grow
    lo[0] = max(lo[0], lower[0]-pitch*(4096-grid[2][0]))
    nx, ny = np.ceil((bare.max(0)-lo)/pitch).astype(int)+1
    gy, gx = np.meshgrid(lo[1]+np.arange(ny)*pitch, lo[0]+np.arange(nx)*pitch, indexing='ij')
    x, y = (gx+shift[0]).ravel(), (gy+shift[1]).ravel()
    high = lane.settled(x, y, lane.land.height(x, y), old).reshape(gx.shape)-shift[2]
    away, s = way.ROAD.near(gx+shift[0], gy+shift[1])
    # beside the strip the village keeps its own ground
    high[(abs(away) > lane.INNER) & (s < end-1.5) | (s < 1.) & (abs(away) > 6.)] = -400.
    name = f'lane-{lane.name.lower()}'
    head = dict(version=1, vertices=len(v), triangles=len(f), maps=[[n, table[n]['sha256']] for n in names], charts=own,
                parts=[dict(name=name, triangles=n, role='surface') for (name, _), n in zip(pieces, count)],
                ground=dict(lower=lo.tolist(), shape=[int(nx), int(ny)],
                            height_mm=np.rint(1000.*high).astype(int).ravel().tolist()),
                barriers=np.round(boxes, 3).tolist(), interiors=[], bare=[np.round(line, 3).tolist() for line in (bare, past)],
                sunk=[np.round(sunk, 3).tolist()], plants=rows,
                patches={k: np.round(r, 4).tolist() for k, r in sorted(patches.items())})
    (Path(folder)/f'{name}.json').write_text(json.dumps(head), encoding="utf8")
    with (Path(folder)/f'{name}.bin').open('wb') as out:
        out.write(v.astype('<f4').tobytes())
        out.write(f.astype('<u4').tobytes())
    print(name, len(v), 'corners', len(f), 'triangles', len(rows), 'plants', sum(map(len, patches.values())), 'patches',
          len(boxes), 'barriers')
