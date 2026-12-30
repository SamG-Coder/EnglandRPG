"""The second sheet: the road from York to Loch Ness, stop by stop.

It is drawn as Matthew Paris drew the road from London to Apulia: in strips that
one reads from the bottom to the top and from the left to the right, each stop
with its name below it, and between two of them the days that lie between. The
stops stand in north.json and find their places by themselves."""
import json
from itertools import combinations
from pathlib import Path

import numpy as np

import hand
import things as T
from bend import Bend
from pen import Sheet, box_of, even, smooth
from sheet_country import SIZE

SEED = 1369
SIDE, HEAD, FOOT = 78, 116, 62       # the margins, the upper one with a line of writing
STRIPS = 4
GAP = 84                             # the least room for the road between two stops
BAND = 34                            # width of the coloured bars between them
ROMAN = '', 'j', 'ij', 'iij', 'iiij', 'v', 'vj', 'vij', 'viij', 'ix', 'x'
# How high each drawing is, and whether the road goes through it
HIGH = {'york': 468, 'forest': 250, 'small': 112, 'durham': 300, 'newcastle': 330, 'castle': 150, 'berwick': 340, 'edinburgh': 260, 'sea': 200,
        'perth': 300, 'dunkeld': 190, 'blair': 140, 'mounth': 290, 'ruthven': 160, 'inverness': 185, 'lochness': 555}
THROUGH = 'forest', 'mounth', 'sea'


def read():
    return json.loads(Path(__file__).with_name('north.json').read_text(encoding='utf-8'))['stops']


# the way to which stop each piece of the road north goes along
ROAD = {'vale': 'galtres', 'wear': 'durham', 'tweed': 'berwick', 'tay': 'perth', 'mounth': 'drumochter', 'ness': 'inverness'}


def ends_of(name):
    """The middles of the first and of the last lock of a piece, in its own metres."""
    locks = json.loads((Path(__file__).parents[2]/'assets'/'life'/'roads.json').read_text(encoding='utf8'))['locks']
    order = ['york', *ROAD, 'urquhart']
    i = order.index(name)
    middle = lambda to: next(q['line'][len(q['line'])//2] for q in locks if (q['from'], q['to']) == (name, to))
    return middle(order[i-1]), middle(order[i+1])


class North:
    def __init__(self):
        self.s = Sheet(*SIZE, SEED)
        self.rng = np.random.default_rng(SEED+1)
        self.stops = read()
        w, h = SIZE
        self.wide = (w-2*SIDE-(STRIPS+1)*BAND)/STRIPS
        self.left = [SIDE+BAND+k*(self.wide+BAND) for k in range(STRIPS)]
        self.floor, self.top = h-FOOT, HEAD
        self.road, self.at, self.ways = [], {}, {}

    def room(self, q):
        """What the name below a drawing needs."""
        return 78 if q['draw'] == 'york' else 48+42*q['name'].count('|')

    def lay(self):
        """Which stop stands in which strip, and how high."""
        need = [HIGH[q['draw']]+self.room(q)+(GAP if i else 10) for i, q in enumerate(self.stops)]
        n = len(need)
        best = None
        for cut in combinations(range(1, n), STRIPS-1):
            c = (0, *cut, n)
            most = max(sum(need[a:b]) for a, b in zip(c, c[1:]))
            if best is None or most < best[0]:
                best = most, c
        room = self.floor-self.top
        assert best[0] <= room, 'the stops need more strips'
        for k, (a, b) in enumerate(zip(best[1], best[1][1:])):
            free = room-sum(need[a:b])
            days = np.array([max(q['days'], 1) for q in self.stops[a:b]], float)
            y = self.floor
            for q, more in zip(self.stops[a:b], .86*free*days/days.sum()):
                q['strip'], q['x'] = k, self.left[k]+self.wide/2
                q['from'] = y
                q['foot'] = y-(GAP+more if q is not self.stops[0] else 10)-self.room(q)
                q['name_y'] = q['foot']+self.room(q)-14
                q['head'] = y = q['foot']-HIGH[q['draw']]

    # what is written

    def write(self, what, text, x, y, high, ink='brown', first=None, turn=0., place=None):
        """Lines one below the other, each with its middle at x, the last one at y."""
        rows = text.split('|')
        boxes = []
        for k, r in enumerate(rows):
            long = hand.width(r, high)
            c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
            up = (len(rows)-1-k)*high*2.05
            boxes.append(hand.write(self.s, r, x-long/2*c-up*s, y+long/2*s-up*c, high, ink, turn, first=first if k == 0 else None))
        q = np.array(boxes)
        box = [int(q[:, 0].min()), int(q[:, 1].min()), int(np.ceil(q[:, 2].max())), int(np.ceil(q[:, 3].max()))]
        self.s.names.append(dict(id=what, text=text.replace('|', ' '), place=place, at=None, box=box))
        return box

    def rails(self, x, y0, y1, text):
        """Two red lines as the road, and the days written between them."""
        s = self.s
        for d in (-18., 18.):
            p = even([(x+d, y0), (x+d, y1)], 12.)
            for k in range(0, len(p)-1, 14):
                s.stroke(p[k:k+15], ink='red', wide=1.35, wobble=.7, press=(1.05, .95))
        if text:
            high = 19.
            long = hand.width(text, high)
            m = .5*(y0+y1)+long/2
            hand.write(s, text, x+high*.5, m, high, 'red', 90.)

    def path(self, points, wide=13.):
        s = self.s
        p = smooth(points, 3.)
        d = np.gradient(p, axis=0)
        d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
        n = np.stack([d[:, 1], -d[:, 0]], 1)*wide/2
        s.clear(np.concatenate([p+n, (p-n)[::-1]]))
        s.wash(np.concatenate([p+n, (p-n)[::-1]]), 'ochre', .30, .8)
        for q in (p+n, p-n):
            for k in range(0, len(q)-2, 30):
                s.stroke(q[k:k+31:3], ink='red', wide=1.25, press=(1.05, .95))

    def across(self, q, y, half, name=None, tilt=8., side=-1):
        """A river from one side of the strip to the other."""
        x0 = self.left[q['strip']]
        x1 = x0+self.wide
        r = self.rng
        p = [(x0+f*(x1-x0), y+tilt*np.sin(f*5.+r.random())+(f-.5)*tilt) for f in np.linspace(0, 1, 7)]
        quiet = []
        if name:
            high = min(20., half*.80)
            long = hand.width(name, high)
            c = x0+(x1-x0)*(.5+.33*side)
            quiet = [[(c-long/2-8, y-half), (c+long/2+8, y-half), (c+long/2+8, y+half), (c-long/2-8, y+half)]]
        b = T.river(self.s, p, half, quiet=quiet)
        if name:
            f = (c-x0)/(x1-x0)
            yy = np.interp(f, np.linspace(0, 1, 7), np.array(p)[:, 1])
            self.write('water-'+name.lower().replace(' ', '-'), name, c, yy+high*.45, high, 'brown', turn=-np.degrees(np.arctan2(tilt, x1-x0)))
        return b

    # what is drawn, each with its foot at y

    def town(self, x, y, wide, church='spire', walls=34., gate=66., rows=3, size=30., red=.95, roof='red', big=None):
        """Houses close together behind a wall that bends towards the reader."""
        s, r = self.s, self.rng
        bend = lambda u: 26.*(1-(2*u-1)**2)
        base = y-24-(walls or 0)
        for k in range(rows):
            up = (rows-1-k)*size*.62
            n = int(wide*(.94-.12*(rows-1-k))/(size*1.12))
            for i in range(n):
                u = (i+.5+.12*r.normal())/n
                c = x+(u-.5)*wide*(.92-.12*(rows-1-k))
                if big and k <= rows-2 and abs(c-x-big[0]) < big[1]:
                    continue
                T.house(s, c, base-up+bend(.5+(u-.5)*.9)+3*r.normal(), size*(1+.07*r.normal()), 'red' if r.random() < red else 'thatch', None, 1.22, 2 if r.random() < .5 else 1)
        if walls:
            line = [(x+(u-.5)*wide, y-24+bend(u)) for u in np.linspace(0, 1, 9)]
            T.wall(s, line, walls, 1., 10., 'ochre', 4)
            for u in (0., .22, .78, 1.):
                T.tower(s, x+(u-.5)*wide, y-20+bend(u), 27., walls+30, 3, slits=2, wash='grey', roof='red' if u in (0., 1.) else None)
            if gate:
                T.bar(s, x, y+4, gate, banner=False)

    def york(self, q):
        s, x, y = self.s, q['x'], q['foot']
        for k in (-1, 1):
            for i in range(7):
                T.tree(s, x+k*(195+i*15+5*self.rng.normal()), y-205-26*(i % 3), 27.)
        T.minster(s, x-14, y-158, 330.)
        self.town(x, y, 520., walls=44., gate=92., rows=3, size=32., big=None)
        return 'Eboracum'

    def forest(self, q):
        s, r, x, y = self.s, self.rng, q['x'], q['foot']
        way = [(x, y), (x+16, y-50), (x-22, y-120), (x+20, y-185), (x, q['head'])]
        self.path(way)
        p = smooth(way, 4.)
        things = []
        w = self.wide*.46
        for yy in np.arange(q['head']+34, y+4, 21.):
            for xx in np.arange(x-w, x+w, 31.):
                a = np.array([xx+7*r.normal()+14*(int(yy/21) % 2), yy+4*r.normal()])
                far = abs(np.interp(a[1]-8, p[::-1, 1], p[::-1, 0])-a[0])
                if far < 27 or abs(a[0]-x) > w or (a[0] > x+44 and q['foot']-142 < a[1] < q['foot']+2 and a[0] < x+242):
                    continue
                things.append((a[1], lambda a=a: T.tree(s, *a, 31+4*r.normal())))
        things.append((q['foot']-92, lambda: T.great_tree(s, x-150, q['foot']-92, 104.)))
        things.append((q['foot']-8, lambda: T.great_tree(s, x-232, q['foot']-8, 92.)))
        for _, go in sorted(things, key=lambda t: t[0]):
            go()
        T.deer(s, x+136, y-2, 44., True)
        self.write('robbers', q['said'], x+142, y-74, 19., 'red')
        return way

    def small(self, q):
        x, y, r = q['x'], q['foot'], self.rng
        for dx, dy, k in ((-104, -20, 30), (-62, -26, 31), (76, -24, 32), (120, -16, 30)):
            T.house(self.s, x+dx, y+dy, k, 'red')
        T.church(self.s, x+4, y-6, 74., 'tower', 'lead')
        for dx, dy, k in ((-118, 0, 31), (-72, -2, 33), (70, -1, 33), (112, 2, 31)):
            T.house(self.s, x+dx, y+dy, k, 'red' if r.random() < .7 else 'thatch')

    def durham(self, q):
        s, x, y = self.s, q['x'], q['foot']
        loop = [(x-self.wide/2, y-150), (x-215, y-128), (x-178, y-60), (x-100, y-16), (x+20, y-10), (x+130, y-34), (x+188, y-100), (x+205, y-190), (x+260, y-222),
                (x+self.wide/2, y-226)]
        T.river(s, loop, 17.)
        T.rock(s, x+4, y-46, 290., 74., 'lime', .5)
        for dx, dy, k in ((-150, -60, 26), (-134, -88, 24), (150, -70, 26), (158, -104, 24), (-166, -112, 25), (168, -140, 23)):
            T.tree(s, x+dx, y+dy, k)
        T.cathedral(s, x+34, y-114, 236.)
        T.tower(s, x-112, y-112, 46., 52., 4, slits=2, wash='grey')
        T.tower(s, x-84, y-106, 24., 38., 3, slits=1)
        T.bridge(s, (x-30, y-12), (x+44, y-10), 20., 3, .14)
        self.write('water-were', q['water'], x-252, y-170, 20., turn=-8.)
        self.write('cuthbert', q['said'], x+264, y-126, 19., 'red')

    def newcastle(self, q):
        s, x, y = self.s, q['x'], q['foot']
        self.across(q, y-34, 27., q['water'], side=-1)
        self.town(x, y-92, 430., walls=34., gate=68., rows=3, size=30.)
        T.mound(s, x-122, y-172, 120., 34.)
        T.tower(s, x-122, y-200, 52., 70., 4, slits=3, wash='grey')
        T.church(s, x+92, y-196, 74., 'spire', 'lead')
        T.bridge(s, (x-54, y-30), (x+58, y-32), 25., 5, .06)
        for dx in (-34., 36.):
            T.house(s, x+dx, y-44, 21., 'red', None, 1.1, 2)

    def castle(self, q):
        s, x, y = self.s, q['x'], q['foot']
        T.mound(s, x, y, 330., 46.)
        T.wall(s, [(x-110, y-30), (x-40, y-22), (x+40, y-22), (x+110, y-30)], 26., 1., 9., 'ochre', 3)
        T.tower(s, x-26, y-46, 52., 82., 4, slits=3, wash='grey')
        T.tower(s, x+24, y-46, 40., 66., 3, slits=2)
        for dx in (-114, 114):
            T.tower(s, x+dx, y-26, 32., 62., 3, slits=2, wash='grey')
        T.bar(s, x, y-16, 46., banner=False)
        for dx in (-190, -168, 186, 206):
            T.tree(s, x+dx, y-4, 28)

    def berwick(self, q):
        s, x, y = self.s, q['x'], q['foot']
        self.across(q, y-44, 32., q['water'], side=-1)
        # the broken bridge: an arch at each bank and stumps between them
        for a, b in (((x+110, y-12), (x+150, y-30)), ((x+196, y-54), (x+236, y-66))):
            T.bridge(s, a, b, 20., 1, .05)
        for f in (.28, .5, .72):
            c = np.array([x+130., y-20.])+f*np.array([86., -40.])
            s.lines([c+(-4, 8), c+(-3, -5)], [c+(4, 8), c+(3, -4)], [c+(-5, -5), c+(5, -6)], wide=1.6)
        T.boat(s, x-6, y-40, 58.)
        self.town(x, y-108, 440., walls=36., gate=70., rows=3, size=30.)
        T.church(s, x-92, y-218, 78., 'spire', 'red')
        T.tower(s, x+132, y-200, 44., 66., 4, slits=2, wash='grey')
        self.write('border', q['said'], x+240, y-256, 20., 'red', first='blue')

    def edinburgh(self, q):
        s, x, y = self.s, q['x'], q['foot']
        T.rock(s, x-66, y-20, 250., 92., 'umber', .5)
        T.wall(s, [(x-170, y-104), (x-66, y-98), (x+40, y-104)], 24., 1., 9., 'ochre', 3)
        T.house(s, x-108, y-124, 42., 'lead', False, 1.4, 2)
        T.tower(s, x-30, y-124, 50., 92., 4, slits=3, wash='grey')
        T.tower(s, x-168, y-108, 30., 54., 3, slits=1)
        T.tower(s, x+36, y-108, 30., 52., 3, slits=1, roof='red')
        for k in range(7):
            T.house(s, x+78+k*27, y-62+k*7, 29., 'red', None, 1.2, 2 if k % 2 else 1)
        T.church(s, x+158, y-6, 64., 'tower', 'lead')
        for k in range(5):
            T.house(s, x+66+k*12-120*(k > 3), y-4, 29., 'red' if k % 2 else 'thatch')
        self.write('scotland', q['said'], x+190, y-190, 27., 'red', first='blue')

    def sea(self, q):
        s, x, y = self.s, q['x'], q['foot']
        x0, x1 = self.left[q['strip']], self.left[q['strip']]+self.wide
        r = self.rng
        a = [(x0+f*(x1-x0), y-28+9*np.sin(f*7)) for f in np.linspace(0, 1, 9)]
        b = [(x0+f*(x1-x0), q['head']+20+9*np.sin(f*6+1)) for f in np.linspace(0, 1, 9)]
        ring = np.concatenate([smooth(a, 3.), smooth(b, 3.)[::-1]])
        s.clear(ring)
        s.wash(ring, 'green', .85, 1.)
        for e in (a, b):
            s.stroke(e, wide=1.9, press=(1., 1.))
        box = (x-262, y-78, x+20, y-42)
        for k, f in enumerate(np.linspace(.11, .89, 11)):
            line = [((1-f)*np.array(p)+f*np.array(u))+(0, 5*np.sin(i*1.7+k)) for i, (p, u) in enumerate(zip(a, b))]
            z = smooth(line, 3.)
            cut = np.flatnonzero(np.diff(((z[:, 0] > box[0]) & (z[:, 0] < box[2]) & (abs(z[:, 1]-.5*(box[1]+box[3])) < 19)).astype(int)))+1
            for run in np.split(z, cut):
                m = run[len(run)//2]
                if len(run) > 8 and not (box[0] < m[0] < box[2] and abs(m[1]-.5*(box[1]+box[3])) < 19):
                    s.stroke(run[::4], wide=1.15 if k % 2 else 1.5, dark=.8)
        self.write('water-forth', q['water'], x-122, y-51, 21.)
        T.boat(s, x+18, y-92, 74., True)
        T.boat(s, x+212, y-122, 52., False, True)
        T.fish(s, x+168, y-58, 40.)
        T.fish(s, x-214, y-104, 36., True)
        return [(x, y), (x-10, y-50), (x+14, y-110), (x, q['head'])]

    def perth(self, q):
        s, x, y = self.s, q['x'], q['foot']
        self.town(x-20, y-92, 400., walls=30., gate=62., rows=2, size=30.)
        T.church(s, x-24, y-176, 96., 'spire', 'lead')
        self.across(q, y-34, 24., q['water'], side=-1)
        T.bridge(s, (x-58, y-28), (x+60, y-30), 24., 5, .07)
        T.church(s, x+34, y-40, 34., 'spire', 'red', cell=False)
        self.write('ponies', q['said'], x+226, y-222, 19., 'red')

    def dunkeld(self, q):
        s, x, y, r = self.s, q['x'], q['foot'], self.rng
        for k in range(11):
            T.hill(s, x-250+k*50+6*r.normal(), y-78+10*(k % 2), 78., 74+14*r.random(), 'lime', .55)
        T.cathedral(s, x+6, y-20, 190., 1)
        for dx, dy in ((-190, -14), (-166, 0), (-214, 4), (-142, -20), (146, -16), (172, 0), (196, -14), (218, 2)):
            T.tree(s, x+dx, y+dy, 33, 'birch' if r.random() < .5 else 'oak')
        for dx in (-112, 118):
            T.house(s, x+dx, y+2, 28., 'thatch')

    def blair(self, q):
        s, x, y, r = self.s, q['x'], q['foot'], self.rng
        for k in range(9):
            T.hill(s, x-236+k*58+6*r.normal(), y-62+8*(k % 2), 88., 58+14*r.random(), 'lime', .5)
        T.tower(s, x-10, y-24, 54., 84., 4, door=True, slits=2, wash='grey')
        T.house(s, x+44, y-20, 38., 'thatch', False, 1.5)
        for dx in (-128, -84, 112, 154):
            b = T.mound(s, x+dx, y, 42., 21., 'lime', .6)
            s.stroke([(x+dx-5, y), (x+dx-4, y-9), (x+dx+1, y-11), (x+dx+6, y)], wide=1.7)

    def mounth(self, q):
        s, x, y, r = self.s, q['x'], q['foot'], self.rng
        top = q['head']
        way = [(x, y), (x+30, y-54), (x-34, y-112), (x+30, y-172), (x-18, y-232), (x, top)]
        p = smooth(way, 4.)
        items = []
        w = self.wide*.47
        for k, yy in enumerate(np.linspace(top+66, y-6, 7)):
            for xx in np.arange(x-w+30, x+w-20, 74.):
                a = (xx+37*(k % 2)+7*r.normal(), yy+4*r.normal())
                far = abs(np.interp(a[1]-20, p[::-1, 1], p[::-1, 0])-a[0])
                if far < 56 or abs(a[0]-x) > w-22 or (a[0] > x+50 and y-118 < a[1] < y+4):
                    continue
                items.append((a[1], a, 92+10*r.normal(), 86+16*r.random()))
        for _, a, wide, high in sorted(items, key=lambda t: t[0]):
            T.hill(s, *a, wide, high, 'umber' if r.random() < .55 else 'grey', .55, True)
            if a[1] < top+150:                          # snow on those that lie highest
                cap = [(a[0]-wide*.13, a[1]-high*.72), (a[0]-wide*.05, a[1]-high*.96), (a[0]+wide*.08, a[1]-high*.90), (a[0]+wide*.16, a[1]-high*.66),
                       (a[0]+wide*.05, a[1]-high*.74)]
                s.wash(cap, 'white', 1., 1.)
        self.path(way, 11.)
        T.deer(s, x+190, y-2, 44., True)
        self.write('passage', q['said'], x+184, y-80, 20., 'red')
        return way

    def ruthven(self, q):
        s, x, y, r = self.s, q['x'], q['foot'], self.rng
        self.across(q, y-22, 14., None)
        T.mound(s, x, y-34, 190., 54.)
        T.wall(s, [(x-66, y-72), (x, y-66), (x+66, y-72)], 20., 1., 9., 'ochre', 2)
        T.tower(s, x+6, y-84, 48., 66., 4, slits=2, wash='grey')
        T.tower(s, x-60, y-74, 28., 48., 3, slits=1)
        for dx in (-232, -206, -180, -152, 142):
            T.tree(s, x+dx, y-46+5*r.normal(), 38, 'fir')
        T.wolf(s, x+214, y-42, 60., True)
        self.write('wolves', q['said'], x+214, y-104, 19., 'red')
        T.bridge(s, (x-26, y-18), (x+28, y-20), 16., 3, .10, 'umber', True)

    def inverness(self, q):
        s, x, y = self.s, q['x'], q['foot']
        T.mound(s, x-104, y-44, 132., 40.)
        T.tower(s, x-104, y-78, 50., 66., 4, slits=2, wash='grey')
        T.church(s, x+34, y-70, 86., 'spire', 'red')
        for dx, dy, k in ((-22, -40, 32), (92, -44, 32), (132, -38, 31), (20, -32, 33), (62, -28, 33), (104, -14, 33), (-60, -10, 33), (-18, -6, 34), (62, 0, 34)):
            T.house(s, x+dx, y+dy, k, 'thatch' if (dx+dy) % 3 else 'red', None, 1.25)
        T.pale(s, [(x-190, y-8), (x-110, y+4), (x+70, y+6), (x+170, y-6)], 16., 6.)

    def lochness(self, q):
        """The loch as one sees it when one comes from Inverness: long and narrow, and
        the castle on its right shore, where a bay comes in."""
        s, x, y, r = self.s, q['x'], q['foot'], self.rng
        top = q['head']
        x0, x1 = self.left[q['strip']]+8, self.left[q['strip']]+self.wide-8
        middle = np.array([(x-8, y-24), (x-12, y-120), (x-48, y-225), (x-86, y-340), (x-104, y-450), (x-140, top+36)], float)
        half = [15., 23., 26., 27., 26., 16.]
        p = smooth(middle, 4.)
        h = np.interp(np.linspace(0, 1, len(p)), np.linspace(0, 1, 6), half)
        shore = lambda yy: (np.interp(-yy, -p[:, 1], p[:, 0]), np.interp(-yy, -p[:, 1], h))
        hills = []
        for yy in np.linspace(top+84, y-26, 11):
            c, w = shore(yy-24)
            for a, b in ((x0+46, c-w-34), (c+w+46, x1-58)):
                for xx in np.arange(a, b, 72.):
                    z = (min(xx+26*r.random(), max(b, a)), yy+7*r.normal())
                    # the castle, its bay and the way to the boats stay open
                    if z[0] > x-30 and y-420 < z[1] < y-150 or z[0] > x-70 and z[1] > y-120 and z[0] < x+70 or r.random() < .16:
                        continue
                    hills.append((z[1], z))
        for _, z in sorted(hills, key=lambda t: t[0]):
            k = 62.+44.*r.random()
            T.hill(s, *z, k, k*(.62+.16*r.random()), 'lime' if r.random() < .6 else 'umber', .5, r.random() < .3)
        d = np.gradient(p, axis=0)
        d /= np.hypot(*d.T)[:, None]
        n = np.stack([-d[:, 1], d[:, 0]], 1)            # to the right
        bay = 74.*np.exp(-((p[:, 1]-y+192.)/19.)**2)    # below the castle
        right, other = p+n*(h+bay)[:, None], p-n*h[:, None]
        ends = [p[0]-d[0]*12., p[-1]+d[-1]*13.]
        ring = np.concatenate([[ends[0]], right[1:-1][::4], [ends[1]], other[::-1][1:-1][::4]])
        k = np.flatnonzero(p[:, 1] < y-272)[0]
        text = p[k:]+np.array([8., 0.])
        long = hand.width(q['water'], 23.)
        T.pool(s, ring, gap=14., quiet=[box_of(p[k:k+int(long/4)+2], 26.)])
        box = hand.write(s, q['water'], 0, 0, 23., along=text)
        s.names.append(dict(id='water-ness', text=q['water'], place=None, at=None, box=[int(v) for v in box]))
        return [(x, y), (x-10, y-40), (x-24, y-116), (x-34, y-176), (x+30, y-206)]

    def urquhart(self, q):
        """The castle on its rock at the water: the old tower, the hall and the gate."""
        s, x, y = self.s, q['x'], q['foot']
        b, c = y-236, x+136
        T.rock(s, c, b, 330., 72., 'umber', .55)
        T.mound(s, c+104, b-58, 112., 36.)
        T.wall(s, [(c-146, b-68), (c-70, b-60), (c+60, b-60), (c+150, b-68)], 26., 1., 10., 'ochre', 3)
        T.tower(s, c+104, b-88, 44., 52., 3, slits=2, wash='grey')
        T.house(s, c-34, b-84, 52., 'lead', True, 1.7, 2)
        T.tower(s, c-126, b-66, 56., 128., 4, slits=3, wash='grey')
        T.bar(s, c+34, b-54, 84., banner=True)
        T.boat(s, x-32, y-128, 44., True)
        for dx, dy in ((158, 34), (176, 52), (138, 50), (120, 66), (160, 72)):
            T.tree(s, c+dx, b+dy, 40, 'fir')
        self.gate = np.array([c+34., b-54.])
        return [c-175, b-211, c+185, b+4]

    def grids(self, move):
        """The way from metres to pixels for each place of the game on this road. Only
        York and Urquhart have a shape here; elsewhere a mark goes along the road."""
        out = {}
        by = {q.get('place'): q for q in self.stops}

        def grid(low, step, count, f):
            east, north = (low[a]+step[a]*np.arange(count[a], dtype=float) for a in (0, 1))
            net = np.array([[f(e, n) for e in east] for n in north])+np.array(move)
            assert Bend(low[0], low[1], 1., net).folds() == 0
            return dict(lower=list(low), step=list(step), count=list(count), points=[[round(float(v), 2) for v in p] for p in net.reshape(-1, 2)])
        q = by['york']
        rise = lambda n: np.interp(n, [-1200., -760., -250., -53., 300.], [6., 40., 130., 230., 440.])
        out['york'] = grid((-1000., -1200.), (100., 100.), (17, 16), lambda e, n: (q['x']+(e+210.)*.34, q['foot']-rise(n)))
        for name in ('galtres', 'border', 'drumochter'):
            q = by[name]
            if name == 'border':                        # the south bank, before the ferry
                way = np.array([(q['x'], q['from']), (q['x'], q['foot']-16)], float)
            else:
                way = smooth(self.ways[q['id']], 2.)
            line = lambda n: np.interp((n+80.)/160., np.linspace(0, 1, len(way)), way[:, 0])
            up = lambda n: way[0, 1]+(way[-1, 1]-way[0, 1])*(n+80.)/160.
            path = lambda n: np.interp(-up(n), -way[:, 1], way[:, 0])
            out[name] = grid((-120., -80.), (20., 20.), (13, 9), lambda e, n: (path(n)+e*1.1, up(n)))
        # The pieces of the one road that can be ridden: whoever goes along one of them
        # goes along the way to a stop of this sheet.
        for name, stop in ROAD.items():
            q, ends = next(q for q in self.stops if q['id'] == stop), ends_of(name)
            # Where the road does not go through the drawing it goes up to it.
            way = smooth(self.ways[stop], 2.) if stop in self.ways else np.array([(q['x'], q['from']), (q['x'], q['foot']-16)], float)
            a, b = (np.array(q) for q in ends)
            along = lambda e, n, a=a, b=b: float(np.clip(((e, n)-a)@(b-a)/((b-a)@(b-a)), -.1, 1.1))
            aside = lambda e, n, a=a, b=b: float(((e-a[0])*(b-a)[1]-(n-a[1])*(b-a)[0])/np.hypot(*(b-a)))
            up = lambda t, way=way: way[0, 1]+(way[-1, 1]-way[0, 1])*t
            path = lambda t, way=way, up=up: np.interp(-up(t), -way[:, 1], way[:, 0])
            low, high = np.floor(np.minimum(a, b)/50.)*50.-100., np.ceil(np.maximum(a, b)/50.)*50.+100.
            count = tuple(int(v) for v in (high-low)/50.+1)
            points = [[round(float(v), 2) for v in (path(along(e, n))+.12*aside(e, n)+move[0], up(along(e, n))+move[1])]
                      for n in low[1]+50.*np.arange(count[1]) for e in low[0]+50.*np.arange(count[0])]
            out[name] = dict(lower=low.tolist(), step=[50., 50.], count=list(count), points=points)
        # one looks to the south west, so that is up, and what is far lies closer together
        turn = np.sqrt(.5)*np.array([[-1., 1.], [1., 1.]])

        def castle(e, n):
            v = turn@np.array([e, n])*1.2
            return self.gate+(0., -20.)+v/(1.+np.hypot(*v)/230.)
        out['urquhart'] = grid((-480., -480.), (60., 60.), (17, 17), castle)
        return out

    def beside(self, q, floor, top):
        """Smaller places left and right of the road, before the stop."""
        for k, b in enumerate(q.get('beside', [])):
            side = b['side']
            x, y = q['x']+side*self.wide*.31, .5*(floor+top)+16
            if b['draw'] == 'castle':
                T.mound(self.s, x, y, 96., 22.)
                T.tower(self.s, x-14, y-18, 30., 44., 3, wash='grey')
                T.tower(self.s, x+17, y-18, 26., 32., 3, slits=1)
            elif b['draw'] == 'church':
                T.house(self.s, x-34, y, 25., 'red')
                T.church(self.s, x+12, y, 50., 'spire', 'red')
            else:
                T.house(self.s, x-30, y-3, 26., 'red')
                T.house(self.s, x+30, y, 26., 'red')
                T.church(self.s, x, y+2, 42., 'tower', 'lead', cell=False)
            self.write(b['id'], b['name'], x, y+36, 19.)

    # the whole

    def bars(self):
        """The strips and the coloured bars between them."""
        s, (w, h) = self.s, SIZE
        t, u = self.top, self.floor
        colours = ('pink', 'ochre'), ('blue', 'ochre'), ('green', 'pink'), ('blue', 'ochre'), ('ochre', 'pink')
        for k in range(STRIPS+1):
            x = SIDE+k*(self.wide+BAND)
            a, b = colours[k]
            m = x+BAND*.52
            s.wash([(x+2, t), (m, t), (m, u), (x+2, u)], a, .62, 1., 40)
            s.wash([(m, t), (x+BAND-2, t), (x+BAND-2, u), (m, u)], b, .72, 1., 40)
            for d, wide in ((0, 1.7), (BAND*.52, 1.1), (BAND, 1.7)):
                p = even([(x+d, t-4), (x+d+.8, u+4)], 60.)
                for i in range(0, len(p)-1, 9):
                    s.stroke(p[i:i+10], wide=wide, press=(1., 1.), wobble=.7)
        for y in (t, u):
            p = even([(SIDE-2, y), (w-SIDE+2, y+.8)], 60.)
            for i in range(0, len(p)-1, 9):
                s.stroke(p[i:i+10], wide=1.7, press=(1., 1.), wobble=.7)

    def draw(self):
        s = self.s
        self.lay()
        part = []
        for i, q in enumerate(self.stops):
            x = q['x']
            before = self.stops[i-1] if i else None
            if before and before['strip'] != q['strip']:
                k0 = .5*(before['km']+q['km'])
                part.append([k0, before['x'], self.top])
                self.road.append(part)
                part = [[k0, x, self.floor]]
                self.rails(before['x'], before['head']+2, self.top+2, None)
            if i:
                n = int(q['days'])
                floor = q['from'] if before['strip'] == q['strip'] else self.floor-2
                self.beside(q, floor, q['name_y']+16)
                self.rails(x, floor, q['name_y']+12, ROMAN[n]+(' dayes' if n > 1 else ' daye'))
            way = getattr(self, q['draw'])(q)
            box = [x-self.wide*.36, q['head'], x+self.wide*.36, q['foot']]
            if q['draw'] == 'lochness':
                box = self.urquhart(q)
            if q['draw'] == 'york':
                self.write('eboracum', way, x+172, q['name_y']-3, 20.)
                way = None
            great = q['draw'] in ('york', 'lochness')
            y = q['name_y']
            high = 36. if q['draw'] == 'york' else 27. if great else 23.
            self.write(q['id'], q['name'], x if q['draw'] != 'york' else x-20, y, high, 'red' if great or i % 2 else 'brown', first='blue', place=q.get('place'))
            mid = .5*(q['head']+q['foot'])
            if way:
                self.ways[q['id']] = way
                z = np.array(way, float)
                t = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(z, axis=0).T))])
                part.append([q['km'], *np.array([np.interp(t[-1]/2, t, z[:, a]) for a in (0, 1)])] if q['draw'] != 'lochness' else [q['km'], *z[-1]])
            else:
                part.append([q['km'], x, mid])
            s.drawn(q['id'], box, place=q.get('place') or q['id'], km=q['km'])
            self.at[q['id']] = part[-1]
        self.road.append(part)
        self.bars()
        words = 'This is the weye fro York into Scotlond, over the Mounth unto Logh Nys.   Rede it upward fro the lifte hond.'
        self.write('words', words, SIZE[0]/2, HEAD-36, 24., 'red', first='blue')
        return s
