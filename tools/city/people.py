"""Where people stand and walk in York: assets/life/york-places.json.

The file has the form of assets/life/places.json, which the daily rounds of
the village read. Every spot is measured against the barriers of the scene,
and a way from the bar has to lead to each. The build stops otherwise."""
import heapq
import json
from pathlib import Path

import numpy as np
from scipy import ndimage

import ground
import plan

FILE = Path(__file__).parents[2]/'assets'/'life'/'york-places.json'
SPARE = .35                      # metres from a spot to the nearest barrier
SEAT = .23                       # and from where he stands before he sits down
RING = .85                       # half the width of a circle of talkers
CELL, TIGHT = .25, .25           # as src/ways.rs has them
SEES, SQUARE = 8., 8.            # nobody asks for barriers that are farther away

ABOUT = ('Where people of York are, and the lanes between, in the form of places.json. Made by tools/city/people.py '
         'from the scene, so change it there. Metres east and north of the middle of Monk Bar. Nobody sees the inside '
         'of a house here but that of the inn: the bed, the table and the yard of each lie on its doorstep, and who has '
         'come there is indoors. A place that somebody goes to in order to leave the scene does away. The basis says E for '
         'evidence, R for reconstruction and C for something we decided. docs/history/york.md has the sources.')

GOODS = {
    'bread': 'R, bakers sold in the market. The city kept the assize of bread from 1316',
    'cheese': 'R, butter and cheese belong in the Thursday Market by an order of 1500. C for the place',
    'eggs': 'E, orders on poultry in this market are of the late fourteenth century. C for the place',
    'fruit': 'R, apples, pears and nuts in September. C for the place',
    'roots': 'R, onions, leeks, cabbage and peas from the gardens. C for the place',
    'ale': 'R, the city kept the assize of ale from 1316. C for the place',
    'pots': 'R, pots of the country round York. C for the place',
    'baskets': 'C, baskets, bowls and pails',
    'meat': 'E for butchers from outside in this market in the late fifteenth century, R for 1368. C for the place',
    'candles': 'C, tallow candles, rushes and cord',
    'fish': 'E, sea fish was sold on Foss Bridge in 1253 and river fish at the east end of Ouse Bridge. C for the place',
    'corn': 'E, there was a corn market in Micklegate in the fourteenth century. C for the place',
    'cloth': 'E for country cloth in this market by an order of 1492, R for 1368. C for the place'}


class Floor:
    """The free ground, as the game will see it."""

    def __init__(self, boxes, lower=None, upper=None):
        lo, hi = ground.LOWER if lower is None else lower, ground.UPPER if upper is None else upper
        boxes = np.asarray(boxes, float)
        reach = .7
        self.boxes = boxes[(boxes[:, :2] < hi+reach).all(1) & (boxes[:, 2:] > lo-reach).all(1)]
        nx, ny = ((hi-lo)/CELL).astype(int)
        near = np.full((nx, ny), 9., 'f4')
        for x0, y0, x1, y1 in self.boxes:
            i0, j0 = np.maximum(((np.array([x0, y0])-reach-lo)/CELL).astype(int), 0)
            i1, j1 = np.minimum(((np.array([x1, y1])+reach-lo)/CELL).astype(int)+1, [nx, ny])
            x, y = lo[0]+(np.arange(i0, i1)+.5)*CELL, lo[1]+(np.arange(j0, j1)+.5)*CELL
            dx = np.maximum(np.maximum(x0-x, x-x1), 0.)
            dy = np.maximum(np.maximum(y0-y, y-y1), 0.)
            near[i0:i1, j0:j1] = np.minimum(near[i0:i1, j0:j1], np.hypot(dx[:, None], dy[None]))
        self.lo = lo
        ways, _ = ndimage.label(near >= TIGHT, np.ones((3, 3)))
        self.ways, self.near = np.where(near >= TIGHT, ways, 0), near
        self.main = self.way(plan.START)
        # which boxes lie within SEES of each square of so many metres
        self.square = {}
        for k, (a, b) in enumerate(zip(((self.boxes[:, :2]-SEES)//SQUARE).astype(int), ((self.boxes[:, 2:]+SEES)//SQUARE).astype(int))):
            for i in range(a[0], b[0]+1):
                for j in range(a[1], b[1]+1):
                    self.square.setdefault((i, j), []).append(k)
        self.square = {at: self.boxes[k] for at, k in self.square.items()}

    def way(self, p):
        """The piece of open ground from which one gets to a point."""
        i, j = ((np.asarray(p, float)-self.lo)/CELL).astype(int)
        best = (9., 0)
        for a in range(i-3, i+4):
            for b in range(j-3, j+4):
                if 0 <= a < self.ways.shape[0] and 0 <= b < self.ways.shape[1] and self.ways[a, b]:
                    far = np.hypot(*(self.lo+(np.array([a, b])+.5)*CELL-p))
                    best = min(best, (far, int(self.ways[a, b])))
        return best[1]

    def spare(self, p):
        """Metres from a point to the nearest barrier, or SEES if none is nearer."""
        p = np.asarray(p, float)
        boxes = self.square.get(tuple((p//SQUARE).astype(int)))
        if boxes is None:
            return SEES
        d = np.maximum(np.maximum(boxes[:, :2]-p, p-boxes[:, 2:]), 0.)
        return min(float(np.hypot(*d.T).min()), SEES)

    def good(self, p, more=0.):
        return self.spare(p) >= SPARE+more and self.way(p) == self.main

    def near_to(self, p, far):
        """Whether there is room so near to this point."""
        i, j = ((np.asarray(p, float)-self.lo)/CELL).astype(int)
        n = int(far/CELL)
        a, b = max(i-n, 0), max(j-n, 0)
        return bool(((self.near[a:i+n, b:j+n] >= SPARE+.2) & (self.ways[a:i+n, b:j+n] == self.main)).any())

    def settle(self, p, out, far=.7, more=.03):
        """The first free point from here along a direction."""
        for s in np.arange(0., far, .05):
            q = np.asarray(p, float)+np.asarray(out)*s
            if self.good(q, more):
                return q
        return None

    def around(self, p, more, far=4.):
        """The free point nearest to this one, with more room round it."""
        for r in np.arange(0., far, .25):
            n = max(1, int(r*12))
            for a in np.arange(n)*2*np.pi/n:
                q = np.asarray(p, float)+r*np.array([np.cos(a), np.sin(a)])
                if self.good(q, more):
                    return q
        raise ValueError(f'no room near {p}')

    def route(self, a, b, room=.45, wide=4.):
        """The shortest way between two points that lie near each other."""
        lo = np.maximum(((np.minimum(a, b)-wide-self.lo)/CELL).astype(int), 0)
        hi = ((np.maximum(a, b)+wide-self.lo)/CELL).astype(int)
        open_ = self.near[lo[0]:hi[0], lo[1]:hi[1]] >= room
        start, end = (tuple(((np.asarray(p)-self.lo)/CELL).astype(int)-lo) for p in (a, b))
        far, back, heap = {start: 0.}, {}, [(0., start)]
        while heap:
            d, c = heapq.heappop(heap)
            if c == end:
                break
            for i, j in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                n = c[0]+i, c[1]+j
                inside = 0 <= n[0] < open_.shape[0] and 0 <= n[1] < open_.shape[1]
                if inside and (open_[n] or n == end) and d+np.hypot(i, j) < far.get(n, 1e9)-1e-9:
                    far[n], back[n] = d+np.hypot(i, j), c
                    heapq.heappush(heap, (far[n], n))
        if end not in back:
            if wide < 9.:
                return self.route(a, b, room, 16.)
            raise ValueError(f'no lane from {a} to {b}')
        cells = [end]
        while cells[-1] in back:
            cells.append(back[cells[-1]])
        return [self.lo+(np.array(c)+lo+.5)*CELL for c in cells[::-1]]


def sides(floor, mid, keep=1.05, least=2.2):
    """A lane along each side of a street, or one where it is narrow."""
    out = plan.across(mid)
    span = []
    for p, n in zip(mid, out):
        row = []
        for s in (-1., 1.):
            r = 0.
            while r < 7. and floor.spare(p+s*r*n) > .3:
                r += .1
            row.append(s*max(r+.3-keep, 0.))
        span.append(row)
    span = np.array(span)
    lines = []
    for k, pick in ((0, np.max), (1, np.min)):
        v = span[:, k]
        v = np.array([pick(v[max(i-1, 0):i+2]) for i in range(len(v))])
        v = np.convolve(np.pad(v, 1, 'edge'), [.25, .5, .25], 'valid')
        lines.append(mid+v[:, None]*out)
    if np.median(np.linalg.norm(lines[0]-lines[1], axis=1)) < least:
        return [mid, mid]
    return lines


def spots_of(place):
    """All the points that a place gives to the first who come."""
    at, faces = np.array(place['at']), np.array(place['faces'], float)
    stops = [at]+[np.array(q) for q, _ in place.get('then', [])]
    if 'ring' in place:
        f = faces/np.hypot(*faces)
        a = np.arange(5)*.381966*2*np.pi
        w = np.stack([np.cos(a)*f[0]-np.sin(a)*f[1], np.sin(a)*f[0]+np.cos(a)*f[1]], 1)
        return list(at-w*place['ring'])
    if 'next' in place:
        return [q+k*np.array(place['next']) for q in stops for k in range(place.get('row', 2))]
    return stops+[np.array(q) for q, _ in place.get('others', [])]


def clean(v):
    if isinstance(v, dict):
        return {k: clean(q) for k, q in v.items()}
    if isinstance(v, (list, tuple, np.ndarray)):
        return [clean(q) for q in v]
    if isinstance(v, (float, np.floating)):
        return round(float(v), 2)+0.
    return v


class Book:
    def __init__(self, floor):
        self.floor, self.places, self.houses, self.lanes = floor, [], [], []

    def lane(self, name, points):
        """A lane goes round what stands in its way."""
        f = self.floor
        points = [f.around(p, .12) for p in points]
        out = [points[0]]
        for a, b in zip(points[:-1], points[1:]):
            if min(f.spare(p) for p in plan.resample([a, b], .25)) < SPARE:
                out += f.route(a, b)[3:-3:4]
            out.append(b)
        self.lanes.append(dict(name=name, points=clean(out)))

    def put(self, id_, at, faces, does, basis, **more):
        self.places.append(clean(dict(id=id_, at=at, faces=faces, does=does, **more, basis=basis)))

    def several(self, id_, spots, does, basis, least=1):
        """A place for as many as find room, each with his own point."""
        good = [(p, f) for p, f in spots if p is not None and self.floor.good(p, .01)]
        if len(good) < least:
            return False
        more = dict(others=[[p, f] for p, f in good[1:]]) if len(good) > 1 else {}
        self.put(id_, *good[0], does, basis, **more)
        return True

    def ring(self, id_, at, basis, wide=RING):
        # Later comers stand farther out (rounds.rs), so there has to be room for them too.
        for more in (1.32*wide, 1.17*wide, wide+.02):
            try:
                at = self.floor.around(at, more)
                break
            except ValueError:
                if more < 1.1*wide:
                    raise
        self.put(id_, at, (0., 1.), 'rest', basis, ring=wide)

    def walk(self, id_, stops, every, does, basis, near=2.):
        """A round from stop to stop, each with room for two."""
        good = [self.floor.around(p, .12, near) for p in stops]
        mid, line = np.mean(good, 0), []
        for i, p in enumerate(good):
            to = good[(i+1) % len(good)]-p
            n = np.array([-to[1], to[0]])/max(np.hypot(*to), 1e-6)
            line.append([p, n if (mid-p)@n < 0. else -n])
        beside = self.beside(good)
        more = {} if beside is None else dict(next=beside)
        self.put(id_, *line[0], does, basis, every=every, then=line[1:], **more)


    def beside(self, stops):
        """Where a second one walks, with room at every stop."""
        steps = [np.array([np.cos(a), np.sin(a)])*.75 for a in np.arange(16)*np.pi/8]
        return next((v for v in steps if all(self.floor.good(p+v, .01) for p in stops)), None)


def lanes(book):
    f, at = book.floor, plan.field
    west = plan.WEST[1:]+plan.WEST_2+plan.WEST_3+plan.LADY_ROW+plan.WEST_4
    east = plan.EAST+plan.EAST_2+plan.EAST_3
    good = sides(f, plan.middle(east, west))
    girdler = sides(f, plan.middle(plan.GIRDLER_N, plan.GIRDLER_S))
    # They go as far as before the lane into the wood was there.
    road = np.array(plan.ROAD[:6])
    wide = np.minimum(np.array(plan.ROAD_HALF[:6])-1.6, 2.2)[:, None]
    for k, name in ((1, 'west'), (0, 'east')):
        # To the left of the way out of the city lies the west of the road.
        s = 1. if k else -1.
        way = [np.array([62., 71.2])+plan.across(road)[-1]*s*1.8]+list((road+plan.across(road)*s*wide)[4:0:-1])
        way += [plan.bar(-.8*s, y) for y in (17.2, 12., 5., 0., -4.6)]
        # Goodramgate is measured from the bar, so its left is the east.
        book.lane(f'By the road through Monk Bar, {name} side', way+[good[1-k][0]])
        book.lane(f'Goodramgate, {name} side', good[1-k])
        book.lane(f'Girdlergate, {name} side', [good[1-k][-1]]+list(girdler[1-k]))
    book.lane('The lane of the cranes to the market',
              [girdler[0][-1], (-176.5, -306.3), *plan.middle(plan.CRANES_N, plan.CRANES_S), at(24.6, 14.3)])
    for name, line in (
            ('Round the free field', ((24.4, 14.3), (24.4, 1.), (12., -.5), (1., .4), (-.2, 11.4), (1.6, 20.5),
                                      (1.2, 27.4), (13., 28.2), (24.4, 27.4), (24.4, 14.3))),
            ('Across the market', ((24.6, 14.3), (12.7, 13.2), (0., 12.), (-5.8, 11.4), (-9.6, 11.5), (-14.2, 11.6))),
            ('From Silver Street through the field', ((26.2, -5.4), (24.2, 1.), (15., 11.), (3.5, 24.), (.8, 28.))),
            ('Between the rows of stalls', ((-14.4, -.4), (-14.2, 11.6), (-14.2, 24.), (-14.4, 28.9), (-22.6, 29.6))),
            ('Behind the stalls of the south east', ((26.2, -5.4), (12.6, -5.8), (.4, -5.6), (-8., -4.9),
                                                     (-15.6, -4.2), (-15.4, -.4), (-21.6, .6))),
            ('Before the houses of the north west', ((-14.4, 28.9), (-4.6, 29.6), (1.2, 27.9), (13., 28.4),
                                                     (25.6, 29.), (28.6, 30.6)))):
        book.lane(name, [at(*q) for q in line])
    for name, one, other in (
            ('Petergate', plan.PETERGATE_N, plan.PETERGATE_S), ('Colliergate', plan.COLLIERGATE, plan.KINGS_COURT),
            ('Swinegate', plan.SWINEGATE_N, plan.SWINEGATE_S+plan.SWINEGATE_S2),
            ('Silver Street', plan.SILVER_N, plan.SILVER_S), ('Feasegate', plan.FEASE_E, plan.FEASE_W),
            ('Davygate', plan.DAVY_N, plan.DAVY_S), ('Finkle Street', plan.FINKLE_W, plan.FINKLE_E),
            ('Ogleforth', plan.OGLE_N, plan.OGLE_S), ('Aldwark', plan.ALDWARK_N, plan.ALDWARK_S)):
        line = [p for p in plan.middle(one, other, 4.) if f.good(p)]
        if len(line) > 1:
            book.lane(name, line)


def stall(book, ward, goods, n, at, out, far=.4, more=.03):
    """Who sells at a stall, and who stands before it."""
    f = book.floor
    along = np.array([-out[1], out[0]])
    deep = plan.STALL[1]
    sells = (-.45, .5) if n % 2 else (.1,)
    back = [(f.settle(at-out*(deep+.42)+along*s, -out, far, more), out) for s in sells]
    front = [(f.settle(at+out*(deep+.5)+along*s, out, far, more), -out) for s in (-1., -.32, .36, 1.04)]
    return (book.several(f'{ward}stall-{goods}-{n}', back, 'work', GOODS[goods]) and
            book.several(f'{ward}buy-{goods}-{n}', front, 'rest', 'R, people who buy or look. C for the place', 3))


def wagon(book, id_, at, along):
    """Who loads and unloads a cart."""
    f, side = book.floor, np.array([-along[1], along[0]])
    spots = [(f.settle(at-along*1.7+side*s, -along, 1.), along) for s in (-.5, .5)]
    spots += [(f.settle(at+side*s, side*s, 1.2), -side*s) for s in (-1., 1.)]
    return book.several(id_, spots, 'work', 'R, goods came on carts. C for the place', 2)


def market(book, city):
    f = book.floor
    count = {}
    for goods, at, out in city.stalls:
        n = count[goods] = count.get(goods, 0)+1
        if not stall(book, '', goods, n, at, out):
            raise ValueError(f'no room at the stall of {goods} at {at}')
    for i, (at, along) in enumerate(city.carts, 1):
        wagon(book, f'wagon-{i}', at, along)
    at, half = np.array(plan.field(*plan.PEN[0])), plan.PEN[1]
    book.several('pen', [(f.settle(at+plan.FIELD_V*(half[1]+.5)+plan.FIELD_U*s, plan.FIELD_V, .5), -plan.FIELD_V)
                         for s in (-1.1, -.3, .5, 1.3)], 'work',
                 'R, pigs belong in this market by an order of 1500. C for the place')
    c = np.array(plan.CROSS)
    ways = [np.array([np.cos(a), np.sin(a)]) for a in np.radians([20., 95., 165., 235., 305.])]
    book.several('cross', [(f.settle(c+w*2.3, w), w) for w in ways], 'rest',
                 'C, the steps of the cross, where one waits for others')
    for i, q in enumerate(((5.5, 6.), (18.5, 7.), (6.5, 20.), (18.5, 21.5), (12.5, 13.5)), 1):
        book.ring(f'market-talk-{i}', plan.field(*q), 'C, people who talk in the open place')
    stops = [c+ways[0]*3.6]+[plan.field(*q) for q in ((.6, 3.5), (13., -.2), (24., 9.), (13., 28.3), (-5.2, 23.8),
                                                     (-14.2, 19.), (-14.3, 6.5))]
    book.walk('market-keeper', stops, 5, 'work',
              'E, the market had keepers in the late fourteenth century. C for the way')


def found(boxes, a, b, cell=.25, tight=.25):
    """Whether the game's own search finds a way between two points a few steps apart: from cell
    to cell, as far as the middle of each keeps clear of everything, see src/ways.rs."""
    a, b, boxes = np.asarray(a, float), np.asarray(b, float), np.asarray(boxes, float)
    lo, hi = np.floor(np.minimum(a, b)-6.), np.ceil(np.maximum(a, b)+6.)
    x, y = np.meshgrid(np.arange(lo[0], hi[0], cell)+.5*cell, np.arange(lo[1], hi[1], cell)+.5*cell, indexing='ij')
    free = np.ones(x.shape, bool)
    for x0, y0, x1, y1 in boxes[(boxes[:, 0] < hi[0]+1.) & (boxes[:, 2] > lo[0]-1.) & (boxes[:, 1] < hi[1]+1.) & (boxes[:, 3] > lo[1]-1.)]:
        free &= np.hypot(np.maximum(np.maximum(x0-x, x-x1), 0.), np.maximum(np.maximum(y0-y, y-y1), 0.)) >= tight
    ways, _ = ndimage.label(free)
    near = [set(ways[(np.hypot(x-p[0], y-p[1]) < .45) & free].tolist()) for p in (a, b)]
    return bool(near[0] & near[1])


MOST = 12                        # so many spots are named in one hall


def indoors(book, city, at, least=2):
    """The spots in the hall of the house whose door is there, if one can go in."""
    for home in getattr(city, 'homes', ()):
        doors = [home.there((.5*(p['a']+p['b']), 0.)) for p in home.plan.doors]
        if min(np.hypot(*(q-at)) for q in doors) < 1.2:
            # Nobody sleeps so close to another that they touch.
            rows = [[p, way] for p, way in home.places(.92, .34) if book.floor.good(p, .03)][:MOST]
            if len(rows) < least or not found(city.boxes, rows[0][0], home.there((.5*(home.plan.doors[0]['a']+home.plan.doors[0]['b']), -.9))):
                return None
            return clean(rows)
    return None


def and_before_the_door(floor, hall, yard):
    """The spots of a hall, and for whoever finds it full those on the doorstep, in rows into
    the street."""
    out = list(hall)
    for row in range(3):
        for p, way in yard:
            q = np.asarray(p, float)+.95*row*np.asarray(way, float)
            if len(out) < MOST and floor.good(q, .02) and all(np.hypot(*(q-o)) > .9 for o, _ in out[len(hall):]):
                out.append(clean([q, [-way[0], -way[1]]]))
    return out


def streets(book, city):
    f = book.floor
    lines = [np.array(q['points']) for q in book.lanes if q['name'] not in ('Ogleforth', 'Aldwark')]
    near = np.concatenate([plan.resample(q, 1.) for q in lines])
    chosen = []
    doors = sorted((float(np.linalg.norm(near-at, axis=1).min()), tuple(at), tuple(out)) for at, out in city.doors)
    for far, at, out in doors:
        at, out = np.array(at), np.array(out)
        # Nobody lives in the last house on the road, beyond where they walk.
        if far > 4. or at.sum() > 134. or any(np.hypot(*(at-q[0])) < 13. for q in chosen):
            continue
        along = np.array([-out[1], out[0]])
        spots = [f.settle(at+out*.45+along*s, out, .8) for s in (0., .75, -.75, 1.5, -1.5)]
        spots = [p for p in spots if p is not None]
        if len(spots) >= 3 and np.hypot(*(spots[0]-at)) < 1.1:
            chosen.append((at, out, spots))
    chosen.sort(key=lambda q: np.hypot(*q[0]))
    if len(chosen) > 24:
        chosen = [chosen[i] for i in np.linspace(0, len(chosen)-1, 24).round().astype(int)]
    for i, (at, out, spots) in enumerate(chosen, 1):
        hall, step = indoors(book, city, at), [[p, out] for p in spots]
        rows = and_before_the_door(f, hall, step) if hall else [[p, -out] for p in spots]
        book.houses.append(clean(dict(id=f'york-{i}', bed=rows, table=rows, yard=[[p, out] for p in spots],
                                      basis='C, one of the doors. Its yard is the doorstep, and so are the bed and the table where nobody can go in')))
    shops = []
    for at, out in city.counters:
        if np.linalg.norm(near-at, axis=1).min() > 4. or any(np.hypot(*(at-q)) < 6. for q in shops):
            continue
        along = np.array([-out[1], out[0]])
        spots = [(f.settle(at+out*.4+along*s, out, .4), -out) for s in (-.4, .4, 1.15)]
        if book.several(f'shop-{len(shops)+1}', spots, 'rest',
                        'R, shops had boards that fold down. C for this one', 2):
            shops.append(at)
            # he who sells there, on the floor of the house
            front, place, look, trade = min(city.sellers, key=lambda q: np.hypot(*(q[0]-at)))
            if np.hypot(*(front-at)) < 1.2:
                book.put(f'sells-{len(shops)}', place, look, 'work', 'C, the free floor behind the board',
                         sells=trade)
    for id_, at, why in (
            ('talk-bar', plan.bar(-3.4, -12.5), 'inside the bar'), ('talk-aldwark', (-13.5, -47.), 'at Aldwark'),
            ('talk-close', (-70.5, -91.), 'before the gate of the close'), ('talk-row', (-93., -196.), 'before Lady Row'),
            ('talk-trinity', (-119., -183.), 'in the churchyard'), ('talk-kings', (-114., -274.), 'by Christ Church'),
            ('talk-petergate', (-128., -268.), 'at the corner of Petergate'),
            ('talk-swinegate', (-166., -308.), 'at the corner of Swinegate'),
            ('talk-road', (18., 28.), 'on the road before the bar')):
        book.ring(id_, at, f'C, people who talk {why}')
    c = np.array(plan.WELL)
    ways = [np.array([np.cos(a), np.sin(a)]) for a in np.radians([-120., -65., -10., 45., 170.])]
    book.several('well', [(f.settle(c+w*1.35, w, .5), -w) for w in ways], 'work', 'C, a well in the street', 2)
    out = plan.OUT
    book.several('bar-porter', [(f.around(plan.bar(x, y), .02, 1.), side)
                                for x, y, side in ((-1.45, 19.6, out), (1.5, 19.4, out), (-2.6, -6.3, -out))],
                 'watch', 'R, the bars were kept and shut at night')
    book.put('bar-toll', f.around(plan.bar(-.9, 11.), .02, 1.), out, 'work', 'C, one asks what is on the carts')

    def pick(name, n):
        line = next(q for q in book.lanes if q['name'] == name)['points']
        return [line[i] for i in np.linspace(2, len(line)-3, n).round().astype(int)]
    west, east = 'Goodramgate, west side', 'Goodramgate, east side'
    book.walk('street-round', pick(west, 7)+pick(east, 6)[::-1], 6, 'work',
              'C, a hawker who goes down the street and up again')
    book.walk('street-watch', [plan.bar(0., -8.)]+pick(west, 6)+[(-150., -290.)]+pick(east, 5)[::-1], 7, 'watch',
              'R, a watch went through the city at night. C for the way')
    homes = [np.array(h['yard'][0][0]) for h in book.houses]
    homes = sorted((q for q in homes if np.hypot(*(q-c)) > 12.), key=lambda q: np.hypot(*(q-c)))[:4]
    book.walk('water-round', [c+ways[2]*1.9]+homes, 9, 'work',
              'R, water was carried to the houses. C for the way')
    book.walk('stroll', [plan.bar(-3., -12.), (-70., -90.), (-114.5, -253.), (-160., -300.), plan.field(4., 9.),
                         plan.field(20., 24.), (-160., -302.), (-122.5, -265.), (-60., -80.)], 8, 'rest',
              'C, somebody who goes to the market and back to look')


def inns(book, city):
    """The host by his ale, guests by the fire and some before the door."""
    more = 'C for the place. Its floor is at a height of its own'
    for n, (host, hall, door) in enumerate(city.inns, 1):
        tail = '' if n == 1 else f'-{n}'
        good = (book.several('inn-host'+tail, host, 'work', f'R, hostelers sold ale and beds. {more}') and
                book.several('inn-hall'+tail, hall, 'rest', f'R, guests by the hearth. {more}', 2) and
                book.several('inn-door'+tail, [(book.floor.settle(p, w, .5), w) for p, w in door], 'rest',
                             'C, people before the door of the inn', 2))
        if not good:
            raise ValueError('no room in the inn')


def law(book, city):
    """Whoever keeps the peace, and the prison. docs/history/york.md"""
    f, c, out = book.floor, np.array(plan.CROSS), np.array(plan.OUT)
    book.several('guard-bar', [(f.around(plan.bar(x, y), .02, 1.), side)
                               for x, y, side in ((2.75, -7.4, -out), (-3.3, -8.6, -out))],
                 'watch', 'R, the wards had serjeants in the later fourteenth century. C for the place', 2)
    ways = [np.array([np.cos(a), np.sin(a)]) for a in np.radians([58., 5.])]
    book.several('guard-market', [(f.around(c+w*4.4, .10, 1.5), w) for w in ways], 'watch',
                 'R, the serjeants kept order in the market. C for the place', 2)
    lane = lambda name: next(q for q in book.lanes if q['name'] == name)['points']
    line = lane('Goodramgate, west side')
    west = [line[i] for i in np.linspace(3, len(line)-4, 6).round().astype(int)]
    line = lane('Goodramgate, east side')
    east = [line[i] for i in np.linspace(3, len(line)-4, 4).round().astype(int)]
    book.walk('guard-round', west+[(-160., -300.), plan.field(20., 12.), plan.field(4., 11.), (-160., -302.)]+east[::-1], 5,
              'watch', 'R, the serjeants went about their wards. C for the way')
    book.several('cell-door', [(f.around(c+np.array([5.6, -3.2]), .10, 2.), np.array([.67, .74]))], 'rest',
                 'C, where whoever has sat in the kidcote is let go')
    for name, at, way in city.cell:
        book.put(name, at, way, 'rest', 'E for the kidcote, the prison of the city on Ouse Bridge. C for this room')


def edges(book, doors=()):
    """Where a street is shut people leave the scene and come into it. Where it
    is open they go into the houses there, whose doors are given."""
    names = ['ogleforth', 'aldwark', 'petergate', 'colliergate', 'kings-court', 'patrick-pool', 'swinegate',
             'silver-street', 'feasegate', 'davygate', 'finkle-street']
    for name, (mid, d, _) in zip(names, plan.CLOSED):
        mid, d = np.array(mid, float), np.array(d, float)/np.hypot(*d)
        n = np.array([-d[1], d[0]])
        spots = [(mid+n*s*r+d*t, -n*s) for s in (-1., 1.) for r in (1.3, 2.4) for t in (0., .8, -.8)]
        if len(doors):
            near = sorted(doors, key=lambda it: np.hypot(*(it[0]-mid)))[:8]
            spots = [(at+out*r, -out) for at, out in near for r in (.42, .55)]
        why = 'C, they go into the houses there' if len(doors) else 'C, here the scene ends. The street goes on'
        if not book.several(f'to-{name}', spots, 'away', why):
            print('nobody can come from', name)
    # The road out to Heworth is open. Its people go no farther than the last houses.
    side, away = np.array([[1., -1.], [1., 1.]])*np.sqrt(.5)
    book.several('to-heworth', [((60.7, 70.7)+side*t, away) for t in (0., .8, -.8)], 'away',
                 'C, here the scene ends. The road goes on')


def check(book, seats=()):
    """What is wrong with the lanes and the spots, line by line."""
    f, bad = book.floor, []
    for row in book.lanes:
        tight = min(f.spare(p) for p in plan.resample(row['points'], .5))
        if tight <= 0.:
            bad.append(f"the lane {row['name']} runs into something ({tight:.2f} m)")
    # The shops are closed boxes to this map, so shops.py has looked after the places of those who sell.
    rows = [(p['id'], q) for p in book.places if 'sells' not in p for q in spots_of(p)]
    rows += [(h['id'], np.array(q)) for h in book.houses for k in ('bed', 'yard') for q, _ in h[k]]
    # Nobody walks into the cell or out of it, nor to its bench from the street.
    cell = lambda id_: id_.startswith(('cell', 'kidcote')) and id_ != 'cell-door'
    for id_, q in rows:
        if f.spare(q) < SPARE:
            bad.append(f'{id_} at {np.round(q, 2)} has only {f.spare(q):.2f} m')
        if f.way(q) != f.main and not cell(id_):
            bad.append(f'no way from the bar to {id_} at {np.round(q, 2)}')
    for s in seats:
        if f.spare(s['feet']) < SEAT or f.way(s['feet']) != f.main and not cell(s['id']):
            bad.append(f"nobody gets to {s['id']}, which has {f.spare(s['feet']):.2f} m")
    u, v = (np.linspace(0., s, 30) for s in plan.FIELD_SIZE)
    at = lambda a, b: min(np.hypot(a-q[0], b-q[1]) for q in (plan.PILLORY, plan.BLOCK))
    shut = sum(f.spare(plan.field(a, b)) <= 0. for a in u for b in v)
    close = [p['id'] for p in book.places for q in spots_of(p)
             if at(*np.array([(q-plan.FIELD)@plan.FIELD_U, (q-plan.FIELD)@plan.FIELD_V])) < 1.6]
    if close:
        bad.append(f'{close} stand too near the pillory')
    if shut:
        bad.append(f'{shut} points of the free field are taken')
    behind = [p for p in book.places if 'sells' in p]
    bad += [f"{p['id']} and {q['id']} sell in one place" for i, p in enumerate(behind) for q in behind[:i] if np.hypot(*np.subtract(p['at'], q['at'])) < .5]
    day = [p for p in book.places if p['does'] in ('work', 'rest') and 'every' not in p]
    print('places', len(book.places), 'houses', len(book.houses), 'lanes', len(book.lanes), 'spots by day',
          sum(len(spots_of(p)) for p in day), 'least room', round(min(f.spare(q) for _, q in rows), 2))
    return bad


FIXED = 'cell', 'kidcote', 'inn', 'seat'  # these go with what is built there
APART = 9.                       # metres between two shops at which somebody buys


def before(floor, at, out):
    """Where people stand before the board of a shop, and what they have before them."""
    side = np.array([-out[1], out[0]])
    return [(floor.settle(at+out*.4+side*s, out, .4), -out) for s in (-.4, .4, 1.15)]


def shops_again(floor, places, sellers, counters):
    """The rows of all who sell and of those who buy from them, when the fronts have been
    built anew. A step farther on behind the same board is the same shop. If the shop is
    gone, both rows go to the nearest one where nobody buys yet."""
    rows = {row['id']: row for row in places}
    fronts, places_, looks = (np.array([it[k] for it in sellers], float) for k in range(3))
    new, used, gone = {}, [], []
    for row in places:
        if 'sells' in row:
            far = np.hypot(*(places_-row['at']).T)
            k = int(far.argmin())
            if far[k] < .8:
                new[row['id']] = dict(row, sells=sellers[k][3])
            elif far[k] < 2.:
                new[row['id']] = clean(dict(row, at=places_[k], faces=looks[k], sells=sellers[k][3]))
            else:
                gone.append(row)
                continue
            used.append(fronts[k])
    for row in gone:
        for k in np.argsort(np.hypot(*(places_-row['at']).T)):
            if all(np.hypot(*(fronts[k]-q)) > APART for q in used):
                edge = min(counters, key=lambda c: np.hypot(*(np.array(c[0])-fronts[k])))
                spots = [q for q in before(floor, *edge) if q[0] is not None and floor.good(q[0], .01)]
                if len(spots) > 1:
                    new[row['id']] = clean(dict(row, at=places_[k], faces=looks[k], sells=sellers[k][3]))
                    buys = row['id'].replace('sells', 'shop')
                    if buys in rows:
                        new[buys] = clean(dict(rows[buys], at=spots[0][0], faces=spots[0][1], others=[list(q) for q in spots[1:]]))
                    used.append(fronts[k])
                    break
    return new


def stay(book, old, doors=None, sellers=None, city=None, counters=()):
    """Whoever is known in York stays where he is known. old holds the houses and
    places of the file as it was. A new wall or a barrel in some street would else
    give half of the city other houses and trades, and what a player has done to
    them would be told of strangers. Only who stands in something now steps aside,
    and what is new comes behind all others."""
    f, moved, lost = book.floor, [], []
    fresh = {row['id']: row for row in book.places}
    again = shops_again(f, old['places'], sellers, counters) if sellers else {}

    def aside(q, more=0.):
        q = np.array(q, float)
        if f.good(q, more):
            return q
        moved.append(q)
        return f.around(q, more+.03, 6.)

    def same(row):
        id_ = row['id']
        if id_.startswith(FIXED):
            return fresh.get(id_)
        if id_ in again:
            return again[id_]
        if 'sells' in row:
            # He stands behind his board, which is a closed box to this map.
            return row if sellers is None else fresh.get(id_)
        if all(f.good(q) for q in spots_of(row)):
            return row
        if 'next' in row and 'then' in row:      # a round for two
            stops = [aside(q, .09) for q in (row['at'], *(q for q, _ in row['then']))]
            two = book.beside(stops)
            out = {k: v for k, v in row.items() if k != 'next'} | dict(at=stops[0], then=[[q, way] for q, (_, way) in zip(stops[1:], row['then'])])
            return clean(out if two is None else out | dict(next=two))
        if 'next' in row:
            return fresh.get(id_)
        out = dict(row, at=aside(row['at'], row['ring']+.02 if 'ring' in row else 0.))
        for key in ('then', 'others'):
            if key in row:
                out[key] = [[aside(q), *rest] for q, *rest in row[key]]
        return clean(out)

    places = []
    for row in old['places']:
        try:
            it = same(row)
        except ValueError:
            it = fresh.get(row['id'])
        if it is None:
            lost.append(row['id'])
        else:
            places.append(it)
    known = {row['id'] for row in old['places']}
    book.places = places+[row for row in book.places if row['id'] not in known]

    left, houses = list(book.houses), []
    for row in old['houses']:
        # A house is known by its doorstep.
        at = np.array(row['yard'][0][0], float)
        hall = indoors(book, city, at) if city is not None else None
        if hall:
            hall = and_before_the_door(f, hall, row['yard'])
            row = dict(row, bed=hall, table=hall)
        elif city is not None and np.hypot(*np.subtract(row['bed'][0][0], row['yard'][0][0])) > .05:
            step = and_before_the_door(f, [], row['yard'])
            row = dict(row, bed=step, table=step)
        door = doors is None or min(np.hypot(*(np.array(q[0])-at)) for q in doors) < 1.7
        if not (door and all(f.good(q) for k in ('bed', 'yard') for q, _ in row[k])):
            if not left:
                lost.append(row['id'])
                continue
            # the next house that nobody has
            free = [q for q in left if all(np.hypot(*(np.array(q['yard'][0][0])-o['yard'][0][0])) > 3. for o in old['houses'] if o is not row)] or left
            near = min(free, key=lambda q: np.hypot(*(np.array(q['yard'][0][0])-at)))
            left.remove(near)
            row = dict(near, id=row['id'])
            moved.append(at)
        houses.append(row)
    known = {row['id'] for row in old['houses']}
    book.houses = houses+[row for row in book.houses if row['id'] not in known]
    print('of', len(old['places'])+len(old['houses']), 'known places', len(moved), 'spots step aside, gone', lost)


def write(city, wards=None):
    """Leave the text of the file to the city, which writes it when the scene is
    done, and give back where somebody sells in a house. wards makes the book of
    the other quarters."""
    known = json.loads(FILE.read_text(encoding='utf8')) if FILE.exists() and not getattr(city, 'forget', False) else None
    book = Book(Floor(city.boxes))
    lanes(book)
    market(book, city)
    streets(book, city)
    inns(book, city)
    law(book, city)
    edges(book, getattr(city, 'further', ()))
    more = wards() if wards is not None else None
    if known is not None and more is None and any(row['id'].startswith('minster-') for row in known['places']):
        raise SystemExit(f'{FILE.name} knows the whole city, which whole.py builds')
    if known is not None and more is not None:
        # The ids of the other quarters begin with their names.
        out = tuple(f'{name}-' for name in more.wards)
        for it, own in ((book, False), (more, True)):
            old = {key: [row for row in known[key] if row['id'].startswith(out) == own] for key in ('places', 'houses')}
            stay(it, old, *((more.doors, more.sellers, city, more.counters) if own else (None, None, city)))
    bad = check(book, city.seats)
    if more is not None:
        bad += check(more)
        for key in ('lanes', 'houses', 'places'):
            getattr(book, key).extend(getattr(more, key))
    if bad:
        raise ValueError('\n'.join(bad))
    text = ['{', '  "about": '+json.dumps(ABOUT)+',']
    for key, rows in (('lanes', book.lanes), ('houses', book.houses), ('places', book.places)):
        text += [f'  "{key}": [', ',\n'.join('    '+json.dumps(q) for q in rows), '  ]'+(',' if key != 'places' else '')]
    city.book = '\n'.join(text+['}', ''])
    return [p['at'] for p in book.places if 'sells' in p]
