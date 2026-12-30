"""The first sheet: the village on the Wold, the way to York and the city.

North is at the top, as on the maps of Britain by Matthew Paris, and the names of
the four sides stand at the edges, as on the map of Inclesmoor. York and the
village are drawn larger than the land between them."""
import numpy as np

import hand
import known
import things as T
from bend import Bend, shaken, slopes
from pen import Sheet, box_of, even, meets, smooth

SIZE = 3000, 1900
SEED = 1368
# pixels for a metre from west to east
SCALE = [(-1960, .52), (-1790, .60), (-1680, .85), (-250, .85), (-60, .90), (340, .95), (560, 1.70), (930, 1.76), (1010, 1.2), (1100, .8)]
FRAME = 92


def net():
    east, north = np.arange(-1960., 1101., 60.), np.arange(-1620., 781., 60.)
    x, s = slopes(SCALE, east)
    x = x-np.interp(-1800., east, x)+FRAME+4
    # the middle of York lies lower on its land than that of the village
    mid = np.interp(east, [-700., 700.], [-440., -290.])
    base = np.interp(east, [-700., 700.], [1000., 985.])
    n = np.zeros((len(north), len(east), 2))
    n[..., 0] = x[None]
    n[..., 1] = base[None]-s[None]*(north[:, None]-mid[None])
    return Bend(east[0], north[0], 60., shaken(n, SEED, 8., 3.2))


class Taken:
    """What is covered already. Nothing may touch a name, a street or a wall, but a
    house may hide a part of the one behind it."""

    def __init__(self, size):
        from PIL import Image, ImageDraw
        self.imgs = [Image.new('L', (size[0]//2, size[1]//2)) for _ in range(2)]
        self.draws = [ImageDraw.Draw(q) for q in self.imgs]
        self.maps = [None, None]

    def ring(self, points, soft=False):
        self.draws[soft].polygon([(float(a)/2, float(b)/2) for a, b in points], fill=255)
        self.maps[soft] = None

    def box(self, b, grow=0., soft=False):
        x0, y0, x1, y1 = b[0]-grow, b[1]-grow, b[2]+grow, b[3]+grow
        self.ring([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], soft)

    def line(self, points, wide):
        self.draws[0].line([(float(a)/2, float(b)/2) for a, b in points], fill=255, width=max(1, int(wide/2)), joint='curve')
        self.maps[0] = None

    def share(self, points):
        """How much of a ring is covered already."""
        from PIL import Image, ImageDraw
        img = Image.new('L', self.imgs[0].size)
        ImageDraw.Draw(img).polygon([(float(a)/2, float(b)/2) for a, b in points], fill=255)
        m = np.asarray(img) > 0
        return float((np.asarray(self.imgs[0]) > 0)[m].mean()) if m.any() else 1.

    def free(self, b, much=0., behind=0.):
        x0, y0, x1, y1 = (int(v/2) for v in b)
        for k, most in ((0, much), (1, behind)):
            if self.maps[k] is None:
                self.maps[k] = np.asarray(self.imgs[k]) > 0
            m = self.maps[k]
            if x0 < 0 or y0 < 0 or x1 >= m.shape[1] or y1 >= m.shape[0] or m[y0:y1+1, x0:x1+1].mean() > most:
                return False
        return True


def rows(line, half, size, rng, close=.70):
    """Places for houses along both sides of a street: the middle of the foot."""
    p = even(line, 1.)
    out = []
    w, h = size*1.35, size
    for s in (-1., 1.):
        at = 4.+6.*rng.random()
        while at < len(p)-4:
            i = int(at)
            d = p[min(i+5, len(p)-1)]-p[max(i-5, 0)]
            d = d/max(np.hypot(*d), 1e-6)
            n = s*np.array([d[1], -d[0]])
            off = half+1.+.5*(abs(n[0])*w+abs(n[1])*h)
            c = p[i]+n*off
            out.append((c[0], c[1]+h/2))
            at += (abs(d[0])*w+abs(d[1])*h*close)*(1.+.05*rng.normal())
    return out


class Country:
    def __init__(self, quick=False):
        self.s = Sheet(*SIZE, SEED)
        self.at = net()
        self.rng = np.random.default_rng(SEED+1)
        self.taken = Taken(SIZE)
        self.later = []                      # what is painted from north to south at the end
        self.village, self.york = known.village(), known.york()
        self.quick = quick

    def grids(self, move):
        """The way from metres to pixels, for each place of the game."""
        reach = {'wharram': ((-430., -560.), (300., 420.)), 'way': ((-760., -600.), (780., 640.)), 'york': ((-1240., -1500.), (620., 660.))}
        return {k: self.at.grid(np.array(known.SHIFT[k]), *v, move) for k, v in reach.items()}

    # names

    def name(self, what, text, where, high, at=None, turn=0., ink='brown', first=None, scroll=False, place='way', centre=True, lines=1.35, dark=1., over=False):
        """Keep room for a name and write it when all else is done."""
        rows_ = text.split('|')
        long = max(hand.width(r, high) for r in rows_)
        x, y = where
        tall = high*(1.75+lines*1.55*(len(rows_)-1))
        c, s_ = np.cos(np.radians(turn)), np.sin(np.radians(turn))
        o = np.array([-long/2 if centre else 0., 0.])
        ring = [(x+(o[0]+a)*c-b*s_, y-(o[0]+a)*s_-b*c) for a, b in ((-4, -high*.55-(len(rows_)-1)*lines*1.55*high), (long+4, -high*.55-(len(rows_)-1)*lines*1.55*high), (long+4, high*1.75), (-4, high*1.75))]
        pad = 12 if scroll else 2
        b = box_of(ring, pad)
        if over:
            self.quiet.append(ring)
        elif turn:
            self.taken.ring(ring)
        else:
            self.taken.box(b)
        self.s.names.append(dict(id=what, text=text.replace('|', ' '), place=place, at=None if at is None else [float(v) for v in at], box=None))
        me = self.s.names[-1]

        def draw():
            boxes = []
            for k, r in enumerate(rows_):
                w = hand.width(r, high)
                dx = (long-w)/2 if centre else 0.
                down = k*lines*1.55*high
                px, py = x+(o[0]+dx)*c+down*s_, y-(o[0]+dx)*s_+down*c
                boxes.append(hand.write(self.s, r, px, py, high, ink, turn, first=first if k == 0 else None, dark=dark))
            q = np.array(boxes)
            me['box'] = [int(q[:, 0].min()), int(q[:, 1].min()), int(np.ceil(q[:, 2].max())), int(np.ceil(q[:, 3].max()))]
            if scroll:
                T.scroll(self.s, [me['box'][0]-8, me['box'][1]-6, me['box'][2]+8, me['box'][3]+6])
                me['box'] = [me['box'][0]-14, me['box'][1]-12, me['box'][2]+14, me['box'][3]+12]
        self.last.append(draw)

    def put(self, y, draw, what=None, at=None, place='way', **more):
        """Something that stands upright: whatever is nearer hides it."""
        def go():
            b = draw()
            if what:
                self.s.drawn(what, b, place=place, at=[float(v) for v in at], **more)
        self.later.append((y, len(self.later), go))

    # the land

    def frame(self):
        s, (w, h), f = self.s, SIZE, FRAME
        for d, wide in ((0, 1.7), (-7, 1.1), (-26, 1.1), (-32, 1.6)):
            a, b = f+d, f+d-2
            for line in ([(a, b), (w-a, b+1)], [(w-a, b), (w-a+1, h-a)], [(w-a, h-a), (a, h-a+1)], [(a, h-a), (a-1, b)]):
                p = even(line, 60.)
                for k in range(0, len(p)-1, 9):
                    s.stroke(p[k:k+10], wide=wide, press=(1., 1.), wobble=.7)
        g = f-26
        s.wash([(g, g), (w-g, g), (w-g, f-7), (g, f-7)], 'ochre', .55, 1.2, 40)
        s.wash([(g, h-f+7), (w-g, h-f+7), (w-g, h-g), (g, h-g)], 'ochre', .55, 1.2, 40)
        s.wash([(g, f-7), (f-7, f-7), (f-7, h-f+7), (g, h-f+7)], 'pink', .55, 1.2, 40)
        s.wash([(w-f+7, f-7), (w-g, f-7), (w-g, h-f+7), (w-f+7, h-f+7)], 'pink', .55, 1.2, 40)

    def sides(self):
        w, h = SIZE
        m = FRAME-19
        for text, x, y, turn in (('North', w/2, m, 0.), ('South', w/2, h-m, 0.), ('West', m, h/2, 90.), ('Est', w-m, h/2, -90.)):
            high = 24.
            long = hand.width(text, high)
            c, s_ = np.cos(np.radians(turn)), np.sin(np.radians(turn))
            ring = [(x+a*c-b*s_, y-a*s_-b*c) for a, b in ((-long/2-20, -26), (long/2+20, -26), (long/2+20, 30), (-long/2-20, 30))]
            self.s.clear(ring)
            for a in (-long/2-20, long/2+20):
                self.s.lines([(x+a*c+26*s_, y-a*s_+26*c), (x+a*c-30*s_, y-a*s_-30*c)], wide=1.4)
            ox, oy = -long/2, -high*.62
            hand.write(self.s, text, x+ox*c-oy*s_, y-ox*s_-oy*c, high, 'red', turn, first='blue')

    def water(self):
        s, y = self.s, self.york
        ends = [(q, h) for q, h, _ in y['further']]
        ouse = np.concatenate([ends[0][0][::-1], y['ouse'][0][1:-1], ends[1][0]])
        half = np.concatenate([np.array(ends[0][1])[::-1], y['ouse'][1][1:-1], ends[1][1]])
        foss = np.concatenate([ends[2][0][::-1][:-1], y['foss'][0], ends[3][0][1:]])
        fhalf = np.concatenate([np.array(ends[2][1], float)[::-1][:-1], y['foss'][1], ends[3][1][1:]])
        river = known.way.RIVER
        derwent = np.array(river[:9]+[(-318., 14.), (-318., -50.), (-280., -140.), (-196., -262.), (-116., -400.), (-86., -560.), (-20., -720.), (20., -880.),
                                      (-10., -1060.), (30., -1240.), (70., -1500.)])
        stream = np.array([(-34., -138.)]+known.way.STREAM)
        from scipy.interpolate import interp1d
        for line, h, waves in ((stream, 3.2, False), (derwent, 15., True), (foss, fhalf, True), (ouse, half, True)):
            h = np.broadcast_to(h, len(line)).astype(float)
            p = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(line, axis=0).T))])
            t = np.linspace(0, p[-1], max(12, int(p[-1]/14)))
            q = np.stack([np.interp(t, p, line[:, k]) for k in (0, 1)], 1)
            k = np.array([self.at.scale(v) for v in q])
            z = self.at(q)
            ok = (z[:, 0] > FRAME-60) & (z[:, 0] < SIZE[0]-FRAME+60) & (z[:, 1] > FRAME-60) & (z[:, 1] < SIZE[1]-FRAME+60)
            z, hh = z[ok], (np.interp(t, p, h)*k)[ok]
            body = T.river(s, z, np.maximum(hh, 2.6), waves=waves, quiet=self.quiet)
            self.taken.ring(body)
            self.taken.line(z, 2*hh.max() if waves is False else 6)
        self.ouse, self.foss, self.derwent = self.at(ouse), self.at(foss), self.at(derwent)
        # the spring, a round head as on the Gough Map
        a = self.at(np.array(stream[0]))
        t = np.linspace(0, 2*np.pi, 12)
        ring = np.stack([a[0]+9*np.cos(t), a[1]+9*np.sin(t)], 1)
        s.clear(ring)
        s.wash(ring, 'green', 1.)
        s.stroke(ring, wide=1.5)
        self.s.drawn('spring', box_of(ring, 2), place='way', at=known.ways.SPRING[:2])
        # the pond of the village and the one that beasts have trodden out
        pond = self.at(self.village['pond'][::3])
        b = T.pool(s, pond, gap=8.)
        self.s.drawn('pond', b, place='wharram', at=[-60., -330.])
        self.taken.ring(pond)
        for name, (x, y_, r, _) in (('mere', known.ways.POND), ('moor-pool', known.ways.POOL)):
            c = self.at((x, y_))
            t = np.linspace(0, 2*np.pi, 9)[:-1]
            ring = np.stack([c[0]+r*1.25*np.cos(t), c[1]+r*.85*np.sin(t)], 1)
            b = T.pool(s, ring, gap=6., reserve=False)
            self.taken.box(b)
            self.s.drawn(name, b, place='way', at=[x, y_])

    def lane(self, line, wide, paint='ochre', much=.30, edge=True, dark=.8, broken=.0):
        """A road: the bare skin with a thin line on either side."""
        s = self.s
        p = smooth(line, 2.)
        d = np.gradient(p, axis=0)
        d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
        n = np.stack([d[:, 1], -d[:, 0]], 1)*wide/2
        ring = np.concatenate([p+n, (p-n)[::-1]])
        s.clear(ring)
        if much:
            s.wash(ring, paint, much, .8)
        if edge:
            for q in (p+n, p-n):
                k = 0
                while k < len(q)-4:
                    m = int(30+40*self.rng.random())
                    s.stroke(q[k:k+m+1:4], wide=1.15, dark=dark, press=(1., .85))
                    k += m+(int(3+8*self.rng.random()) if self.rng.random() < broken else 0)
        self.taken.line(p, wide+3)

    def fields(self):
        """The open fields as the game has them, furlong by furlong."""
        s, rng = self.s, self.rng
        step = 6.
        x, y = np.meshgrid(np.arange(FRAME+6, SIZE[0]-FRAME-6, step), np.arange(FRAME+6, SIZE[1]-FRAME-6, step))
        f = self.at.back(np.stack([x.ravel(), y.ravel()], 1))
        east, north = f[:, 0].reshape(x.shape), f[:, 1].reshape(x.shape)
        from scipy.ndimage import gaussian_filter, label
        zone = self.open(east, north)
        # what is written or built there already, and a little room that is not even
        self.taken.free([0, 0, 1, 1])
        busy = np.maximum(*(np.asarray(q, 'f4')/255. for q in self.taken.imgs))[(y/2).astype(int), (x/2).astype(int)]
        near = gaussian_filter(busy, 1.5)+.05*gaussian_filter(rng.normal(size=x.shape), 1.5)*3.
        zone &= near < .10
        k = known.strips(east, north)
        pieces = []
        for name in np.unique(k['name'][zone]):
            # the same number may come again far away, so each piece counts by itself
            lot, many = label((k['name'] == name) & zone & (k['edge'] > 5.))
            pieces += [lot == q for q in range(1, many+1)]
        for m in pieces:
            if m.sum() < 45:
                continue
            i, j = np.nonzero(m)
            kind, own = int(k['kind'][i[0], j[0]]), float(k['own'][i[0], j[0]])
            # many are left out, and of some only a part is drawn
            if (own*13.7) % 1. < (.44 if kind != 4 else .60):
                continue
            some = (own*31.3) % 1. < .34
            bare, line_ = (own*5.9) % 1. < .22, .36+.24*rng.random()
            paint, much = {0: ('ochre', .52), 1: ('ochre', .34), 2: ('lime', .40), 3: ('umber', .40), 4: ('lime', .55)}[kind]
            much *= .8+.4*rng.random()
            strip = k['strip']
            bits = []
            for t in np.unique(strip[m]):
                lot, many = label(m & (strip == t))
                bits += [(t, lot == g) for g in range(1, many+1)]
            if some:
                cut = sorted(t for t, _ in bits)[len(bits)//2]
                bits = [q for q in bits if (q[0] <= cut) == (own < .5)]
            for t, bit in bits:
                q = np.stack([x[bit], y[bit]], 1)
                if len(q) < 8:
                    continue
                c = q.mean(0)
                u = np.linalg.svd(q-c, full_matrices=False)[2][0]
                a, b = (q-c)@u, (q-c)@np.array([-u[1], u[0]])
                if np.ptp(a) < 30:
                    continue
                cut = np.linspace(a.min(), a.max(), max(4, int(np.ptp(a)/26)))
                rows_ = [(p0, b[(a >= p0-14) & (a <= p0+14)]) for p0 in cut]
                rows_ = [(p0, w) for p0, w in rows_ if len(w)]
                if len(rows_) < 3:
                    continue
                back = lambda p0, w: c+u*p0+np.array([-u[1], u[0]])*w
                low = np.array([back(p0, w.min()-1.5) for p0, w in rows_])
                top = np.array([back(p0, w.max()+1.5) for p0, w in rows_])
                if not bare and kind != 4 and rng.random() < .8:
                    s.wash(np.concatenate([low, top[::-1]]), paint, much*(.7+.6*rng.random()), 1.)
                s.stroke(low, wide=1.05, dark=line_, wobble=.7, press=(1., .75))
                if t == strip[m].max():
                    s.stroke(top, wide=1.05, dark=line_, wobble=.7, press=(1., .75))
                if kind in (0, 1) and rng.random() < .30:      # sheaves that still stand
                    for g in range(int(2+3*rng.random())):
                        p0, w = rows_[int(rng.integers(len(rows_)))]
                        q0 = back(p0+8*rng.normal(), w.mean())
                        s.lines([q0+(-2.5, 3), q0+(1.5, -4)], [q0+(2.5, 3), q0+(-1.5, -4)], [q0+(0, 3), q0+(0, -5)], wide=1., dark=.75)

    def open(self, east, north):
        """Where fields lie: not in York, on the slope, on the moor or in a wood."""
        zone = np.isfinite(east)
        york = np.hypot((east+1000.)/840., (north+430.)/700.) < 1.
        zone &= ~york & (east < 985.)
        zone &= ~((east < -480.) & (north > 205.-.0*east))                     # Galtres
        zone &= ~((east > -520.) & (east < -300.) & (north > 20.) & (north < 330.))      # moor and last wood
        zone &= ~((east > -10.) & (east < 236.) & (north > -330.) & (north < 330.))      # the steep edge of the Wold
        zone &= ~((east > 505.) & (north > -560.) & (north < -20.) & (east < 960.))      # the village itself
        v = lambda e0, e1, n0, n1: (east > e0+730.) & (east < e1+730.) & (north > n0-209.) & (north < n1-209.)
        zone |= np.isfinite(east) & (v(-262., -150., -40., 70.) | v(-60., 60., 172., 420.) | v(60., 200., 118., 420.))    # the strips round it
        return zone

    def york_(self):
        s, y, rng = self.s, self.york, self.rng
        at = self.at
        for q, w in ((r, 8.) for r in y['roads']):
            z = at(q)
            ok = (z[:, 0] > FRAME) & (z[:, 0] < SIZE[0]-FRAME) & (z[:, 1] > FRAME) & (z[:, 1] < SIZE[1]-FRAME)
            z = np.concatenate([z[ok], z[len(z[ok]):len(z[ok])+1]]) if ok[0] else z[ok]
            if len(z) > 1:
                self.lane(self.within(z), w, much=.30, dark=.6, broken=.6)
        order = {'edge': 0, 'yard': 0, 'lane': 1, 'street': 2, 'main': 3}
        ways = sorted(y['streets'], key=lambda q: order[q[1]])
        widths = {'edge': 6., 'yard': 6., 'lane': 6.5, 'street': 9.5, 'main': 13.}
        for _, kind, wide, line in ways:
            z = smooth(at(line), 3.)
            w = widths[kind]+(3. if wide > 12. else 0.)
            s.wash(np.concatenate(self.sides_of(z, w)), 'ochre', .62 if kind in ('main', 'street') else .42, .9)
            self.taken.line(z, w)
        self.ways = ways, widths

    def sides_of(self, p, wide):
        d = np.gradient(p, axis=0)
        d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
        n = np.stack([d[:, 1], -d[:, 0]], 1)*wide/2
        return p+n, (p-n)[::-1]

    def within(self, z):
        w, h = SIZE
        f = FRAME+3
        p = even(z, 4.)
        ok = (p[:, 0] > f) & (p[:, 0] < w-f) & (p[:, 1] > f) & (p[:, 1] < h-f)
        return p[ok][::6]

    def walls(self):
        s, y = self.s, self.york
        middle = self.at(known.here('york', (-250., -400.)))
        for name, line in y['walls'].items():
            z = smooth(self.at(line), 4.)
            d = z[-1]-z[0]
            c = z[len(z)//2]
            left = np.array([d[1], -d[0]])
            core = self.at(known.here('york', (-600., -640.))) if name in ('Micklegate', 'Skeldergate', 'North Street', 'Lendal') else \
                self.at(known.here('york', (330., -780.))) if name.startswith(('Walmgate', 'Fisher')) else middle
            out = 1. if left@(c-core) > 0 else -1.
            p = even(z, 1.)
            dd = np.gradient(p, axis=0)
            dd /= np.maximum(np.hypot(*dd.T), 1e-6)[:, None]
            n = out*np.stack([dd[:, 1], -dd[:, 0]], 1)
            self.taken.ring(np.concatenate([p-n*2, (p+n*17)[::-1]]))
            self.put(z[:, 1].min()-400., lambda z=z, out=out: T.wall(s, z, 10., out), 'wall-'+name.lower().replace(' ', '-'), line[len(line)//2]-np.array(known.SHIFT['york']), 'york')
            # small towers along it
            for f in np.arange(70., len(p)-50., 118.):
                i = int(f+12*self.rng.normal())
                a = p[i]+n[i]*8
                b = [a[0]-9, a[1]-22, a[0]+9, a[1]+6]
                self.taken.box(b)
                self.put(a[1]+6, lambda a=a: T.tower(s, a[0], a[1]+6, 15., 25., 3, slits=1))
        for q in y['towers']:
            a = self.at(q)
            self.taken.box([a[0]-11, a[1]-34, a[0]+11, a[1]+4])
            self.put(a[1]+4, lambda a=a: T.tower(s, a[0], a[1]+4, 19., 34., 3, slits=1, roof='red'))
        for name, q in y['posterns'].items():
            a = self.at(q)
            self.taken.box([a[0]-12, a[1]-28, a[0]+12, a[1]+6])
            self.put(a[1]+6, lambda a=a: T.tower(s, a[0], a[1]+6, 20., 26., 3, slits=0, door=True), 'postern-'+name.lower().replace(' ', '-'), q-np.array(known.SHIFT['york']), 'york')
        for name, q in y['bars'].items():
            a = self.at(q)
            k = 60. if name != 'Monk Bar' else 66.
            b = [a[0]-k*.48, a[1]-k*1.02, a[0]+k*.48, a[1]+k*.20]
            self.taken.box(b)
            self.put(a[1]+k*.18, lambda a=a, k=k: T.bar(s, a[0], a[1]+k*.18, k, banner=False), name.lower().replace(' ', '-'), q-np.array(known.SHIFT['york']), 'york')

    def city(self):
        s, y, rng = self.s, self.york, self.rng
        back = np.array(known.SHIFT['york'])
        # what stands alone
        a = self.at(y['minster'])
        k = 205.
        self.taken.box([a[0]-k*.58, a[1]-k*.55, a[0]+k*.60, a[1]+k*.22])
        self.put(a[1]+k*.14, lambda: T.minster(s, a[0], a[1]+k*.14, k), 'minster', y['minster']-back, 'york')
        c = self.at(y['keep'])
        self.taken.box([c[0]-52, c[1]-66, c[0]+52, c[1]+22])

        def keep():
            b = T.mound(s, c[0], c[1]+20, 100., 42.)
            b2 = T.tower(s, c[0], c[1]-20, 44., 40., 4, slits=3, wash='grey')
            for d in (-20., 20.):
                T.tower(s, c[0]+d, c[1]-16, 17., 48., 3, slits=1)
            return [b[0], b2[1]-10, b[2], b[3]]
        self.put(c[1]+20, keep, 'castle', y['keep']-back, 'york')
        bailey = self.at(y['closes']['Castle'])
        ring = np.array([bailey[i] for i in (1, 2, 3, 4, 5, 6)])
        z = smooth(ring, 3.)
        self.taken.ring(np.concatenate([z, z[::-1]+(0, 1)]))
        p = even(z, 1.)
        self.taken.line(p, 20)
        self.put(z[:, 1].min()-300., lambda: T.wall(s, z, 8., -1. if self.turns(z) else 1.))
        for f, w, h in ((.10, 20, 38), (.42, 20, 36), (.60, 20, 36), (.82, 20, 36)):
            q = p[int(f*(len(p)-1))]
            self.taken.box([q[0]-12, q[1]-h, q[0]+12, q[1]+4])
            self.put(q[1]+4, lambda q=q, w=w, h=h: T.tower(s, q[0], q[1]+4, w, h, 3, slits=1))
        # the abbey before the walls and the friars
        q = self.at(y['closes']['Abbey'].mean(0))+(-44, 26)
        self.taken.box([q[0]-56, q[1]-96, q[0]+56, q[1]+4])
        self.put(q[1], lambda q=q: T.church(s, q[0], q[1], 84., 'spire', 'lead'), 'abbey', y['closes']['Abbey'].mean(0)-back, 'york')
        w = self.at(np.concatenate([y['closes']['Abbey'][[4, 3, 2, 1, 0]]]))
        self.taken.line(w, 14)
        self.put(w[:, 1].min()-200, lambda: T.wall(s, smooth(w, 4.), 7., -1. if self.turns(w) else 1.))
        for name in ('Franciscans', 'Carmelites', 'Dominicans', 'Augustinians', 'Holy Trinity', 'Hospital'):
            q0 = y['closes'][name].mean(0)
            q = self.at(q0)+(0, 14)
            self.taken.box([q[0]-28, q[1]-46, q[0]+28, q[1]+3])
            self.put(q[1], lambda q=q, n=name: T.church(s, q[0], q[1], 41., 'spire' if n != 'Hospital' else 'tower', 'lead' if n in ('Dominicans', 'Hospital') else 'red'),
                     name.lower().replace(' ', '-'), q0-back, 'york')
        # the parish churches
        for name, q0, high in y['churches']:
            q = self.at(q0)+{'St Maurice': (46, 4), 'St Michael le Belfrey': (-14, 14)}.get(name, (0, 12))
            b = [q[0]-23, q[1]-(32 if high else 42), q[0]+23, q[1]+2]
            self.taken.box(b)
            self.put(q[1], lambda q=q, high=high, name=name: T.church(s, q[0], q[1], 34., 'tower' if high else 'spire', 'red' if len(name) % 3 else 'lead', len(name) % 2 == 0, high < 1. or len(name) % 2),
                     name.lower().replace(' ', '-'), q0-back, 'york')
        # the market with its cross
        m = self.at(y['market'])

        def market():
            b = T.box_of([(m[0]-10, m[1]-34), (m[0]+10, m[1]+3)])
            s.lines([(m[0]-10, m[1]+2), (m[0]+10, m[1]+2)], [(m[0]-7, m[1]-2), (m[0]+7, m[1]-2)], [(m[0]-4, m[1]-6), (m[0]+4, m[1]-6)], wide=1.5)
            s.lines([(m[0], m[1]-6), (m[0], m[1]-34)], [(m[0]-7, m[1]-26), (m[0]+7, m[1]-26)], wide=2.)
            return b
        self.taken.box([m[0]-20, m[1]-34, m[0]+20, m[1]+8])
        self.put(m[1], market, 'thursday-market', y['market']-back, 'york')

    def turns(self, z):
        """Whether a ring runs round against the sun on the sheet."""
        a, b = z, np.roll(z, -1, 0)
        return (a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]).sum() < 0

    def houses(self):
        s, rng = self.s, self.rng
        ways, widths = self.ways
        for _, kind, wide, line in ways[::-1]:
            size = {'main': 25., 'street': 23., 'lane': 21., 'edge': 20., 'yard': 20.}[kind]
            share = {'main': 1., 'street': .95, 'lane': .62, 'edge': .22, 'yard': 0.}[kind]
            z = smooth(self.at(line), 3.)
            # more than once along the street, so that gaps are filled
            for x, y in [q for _ in range(3) for q in rows(z, .5*widths[kind], size, rng)]:
                b = [x-size*.62, y-size*.95, x+size*.62, y]
                low = [b[0], y-size*.62, b[2], y]
                if rng.random() > share or not self.taken.free(b, .16, .40 if kind == 'main' else .30) or not self.taken.free(low, .10, .14):
                    continue
                self.taken.box(low, -1., True)
                k = size*(1.+.06*rng.normal())
                tall = 2 if rng.random() < {'main': .75, 'street': .45}.get(kind, .1) else 1
                self.put(y, lambda x=x, y=y, k=k, tall=tall: T.house(s, x, y, k, 'red' if rng.random() < .93 else 'thatch', None, 1.22, tall))
        # gardens behind them
        inner = self.at(known.here('york', town_ring()))
        x0, y0, x1, y1 = box_of(inner)
        for _ in range(900):
            q = (x0+(x1-x0)*rng.random(), y0+(y1-y0)*rng.random())
            b = [q[0]-8, q[1]-13, q[0]+8, q[1]]
            if T.inside([q], inner)[0] and self.taken.free(b):
                self.taken.box(b, 3.)
                if rng.random() < .55:
                    self.put(q[1], lambda q=q: T.tree(s, q[0], q[1], 14.+3*rng.random(), dark=.75))
                else:
                    self.put(q[1], lambda q=q: T.grass(s, q[0], q[1], 7.))

    def bridges(self):
        s, y = self.s, self.york
        back = np.array(known.SHIFT['york'])
        (line, arches) = y['bridges']['Ouse Bridge']
        a, b = self.at(line)

        def ouse():
            u = (b-a)/np.hypot(*(b-a))
            p, q = a-u*10, b+u*10
            box = T.bridge(s, p, q, 17., 5, .07)
            for f in (.10, .26, .74):
                c = q+(p-q)*f
                h = T.house(s, c[0], c[1]-9, 18., 'red', False, 1.1, 2)
                box = [min(box[0], h[0]), min(box[1], h[1]), max(box[2], h[2]), max(box[3], h[3])]
            c = q+(p-q)*.88
            T.church(s, c[0]+2, c[1]-9, 24., 'spire', 'lead', cell=False)
            return box
        self.taken.line([a, b], 40)
        self.put(max(a[1], b[1])+8, ouse, 'ouse-bridge', line.mean(0)-back, 'york')
        (line, arches) = y['bridges']['Foss Bridge']
        c, d = self.at(line)
        self.taken.line([c, d], 24)

        def foss():
            u = (d-c)/np.hypot(*(d-c))
            return T.bridge(s, c-u*9, d+u*9, 13., 3, .10)
        self.put(max(c[1], d[1])+4, foss, 'foss-bridge', line.mean(0)-back, 'york')
        for k, q in enumerate(y['boats'][[0, 1, 2, 6]]):
            z = self.at(q)
            self.put(z[1]+9, lambda z=z, k=k: T.boat(s, z[0], z[1]+8, 27., k == 1, k % 2 == 0))
        z = self.at(np.array([-1900., 300.]))

    # the way

    def way_(self):
        s, rng, at = self.s, self.rng, self.at
        road = known.road()
        line = at(np.concatenate([[known.here('wharram', (-183., 101.))], road]))
        self.lane(line, 14., much=.36, dark=1.)
        p = smooth(line, 3.)
        for i in range(0, len(p)-1, 60):
            s.stroke(p[i:i+61:3], ink='red', wide=1.3, wobble=.8, press=(1.05, .95))
        # and the ways that go elsewhere
        self.lane(self.within(at(np.array([(540., -92.), (556., 0.), (580., 110.), (566., 240.), (596., 420.), (588., 700.)]))), 9., much=.30, dark=.7, broken=.5)
        # the edge of the Wold, a few hills together and bare skin between them
        spots = []
        for n in np.arange(-318., 345., 74.):
            for e, share in ((52., .75), (116., 1.), (184., .85)):
                if rng.random() < share:
                    spots.append(at((e+18*rng.normal()+.08*n, n+20*rng.normal())))
        self.hills(spots)
        b = known.ways.BARROW
        q = at(b[:2])
        self.taken.box([q[0]-20, q[1]-15, q[0]+20, q[1]+3])
        self.put(q[1], lambda q=q: T.mound(s, q[0], q[1]+3, 36., 17.), 'barrow', b[:2])
        # the park of the lord with its pale
        pale = known.way.ROAD
        a = np.linspace(known.way.SPLASH+16, known.way.WOODS-4, 14)
        p, d = pale.at(a)
        line = at(p+np.stack([d[:, 1], -d[:, 0]], 1)*-15.)
        self.taken.line(line, 14)
        self.put(line[:, 1].max(), lambda: T.pale(s, line), 'park', p[7]+np.array([d[7][1], -d[7][0]])*-15.)
        for e, n, k in ((-168, -36, 34), (-126, -52, 31), (-204, -14, 32), (-178, -72, 33), (-232, -34, 30), (-222, -66, 31)):
            q = at((e, n))
            box = [q[0]-k*.42, q[1]-k*1.1, q[0]+k*.42, q[1]]
            if self.taken.free(box, .03):
                self.taken.box(box)
                self.put(q[1], lambda q=q, k=k: T.tree(s, q[0], q[1], k))
        # trees where the game has them
        for q0 in (known.woods() if not self.quick else np.stack([rng.uniform(-620, -460, 60), rng.uniform(90, 260, 60)], 1)):
            q = at(q0+5*rng.normal(size=2))
            k = 25.+4*rng.normal()
            box = [q[0]-k*.42, q[1]-k*1.15, q[0]+k*.42, q[1]]
            if self.taken.free(box, .0):
                self.taken.box(box, -k*.17)
                kind = 'birch' if rng.random() < .15 else 'oak'
                self.put(q[1], lambda q=q, k=k, kind=kind: T.tree(s, q[0], q[1], k, kind))
        # the moor: ling and birches
        for _ in range(170):
            q0 = (rng.uniform(-505, -322), rng.uniform(40, 300))
            q = at(q0)
            box = [q[0]-7, q[1]-9, q[0]+7, q[1]+1]
            if self.taken.free(box):
                self.taken.box(box, 2)
                if rng.random() < .10:
                    self.put(q[1], lambda q=q: T.tree(s, q[0], q[1], 24., 'birch'))
                else:
                    self.put(q[1], lambda q=q: T.grass(s, q[0], q[1], 8.))
                    if rng.random() < .6:
                        s.wash([(q[0]-9, q[1]), (q[0], q[1]-5), (q[0]+9, q[1]), (q[0], q[1]+3)], 'umber' if rng.random() < .5 else 'pink', .35, 1.5)

    def stamford(self):
        s, rng, at = self.s, self.rng, self.at
        b = known.bridge()
        a0 = np.array(known.way.ROAD.at(known.way.BRIDGE)[0])
        c = at(a0)

        def bridge():
            return T.bridge(s, c+(-30, 5), c+(30, 1), 17., 4, .12, 'umber', True)
        self.taken.box([c[0]-32, c[1]-20, c[0]+32, c[1]+18])
        self.put(c[1]+18, bridge, 'stamford-bridge', a0)
        for name, (dx, dy), k, roof in (('Smith', (16, 8), 24, 'thatch'), ('Ferryman', (6, 22), 24, 'thatch'), ('Reeve', (6, 8), 24, 'thatch'), ('Ale house', (24, 0), 26, 'thatch'),
                                        ('Widow', (26, -10), 23, 'thatch'), ('Franklin', (34, -2), 26, 'red')):
            q = at(b[name])+(dx, dy)
            self.taken.box([q[0]-k*.7, q[1]-k, q[0]+k*.7, q[1]])
            self.put(q[1], lambda q=q, k=k, roof=roof, n=name: T.house(s, q[0], q[1], k, roof, None, 1.35, 2 if roof == 'red' else 1, n == 'Ale house'),
                     'stamford-'+name.lower().replace(' ', '-'), b[name])
        q = at(b['Chapel'])+(6, -10)
        self.taken.box([q[0]-24, q[1]-36, q[0]+24, q[1]])
        self.put(q[1], lambda: T.church(s, q[0], q[1], 34., 'spire', 'red', cell=False), 'stamford-chapel', b['Chapel'])
        m = at(b['Mill'])+(20, 8)
        self.taken.box([m[0]-32, m[1]-32, m[0]+24, m[1]+8])

        def mill():
            h = T.house(s, m[0], m[1], 30., 'thatch', False, 1.4)
            w = T.wheel(s, m[0]-24, m[1]-5, 11.)
            return [w[0], h[1], h[2], max(h[3], w[3])]
        self.put(m[1], mill, 'stamford-mill', b['Mill'])
        # the weir above the bridge
        w = at(np.array([[-268., 262.], [-300., 226.]]))
        self.put(w[1][1]+3, lambda: T.pale(s, w, 7., 4.5), 'stamford-weir', (-284., 244.))

    def wharram(self):
        s, rng, at, v = self.s, self.rng, self.at, self.village
        back = np.array(known.SHIFT['wharram'])
        big = {'From the pond past the church up to the houses', 'Past the houses and west to the manor', 'On to Malton', 'Along the north row to the mill',
               'Down the east side of the green', 'Along the east row'}
        for name, line in v['lanes'].items():
            if name in big:
                self.lane(at(line), 12., much=.34, dark=.9, broken=.35)
            elif name in ('To the western strips',):
                self.lane(at(line), 6., much=.25, dark=.6, broken=.8)
        green = at(known.here('wharram', [(4, 8), (5, 30), (16, 55), (24, 28), (26, 0), (18, -33), (5, -38), (4, -12)]))
        s.wash(green, 'lime', .75, 2.)
        self.crofts()
        for h, q0 in v['houses'].items():
            if h == 'north-manor':
                continue
            q = at(q0)
            k = 30.
            west = h.startswith(('west', 'church', 'south-1'))
            q = q+(-10 if west else 6, 11)
            self.taken.box([q[0]-k*.72, q[1]-k, q[0]+k*.72, q[1]])
            self.put(q[1], lambda q=q, k=k, h=h: T.house(s, q[0], q[1], k*(1+.05*rng.normal()), 'thatch', None, 1.38, 1, h in ('west-4', 'west-6', 'north-1')),
                     'house-'+h, q0-back, 'wharram')
        c = at(v['spots']['church'])+(2, 20)
        self.taken.box([c[0]-52, c[1]-76, c[0]+52, c[1]+3])
        self.put(c[1], lambda: T.church(s, c[0], c[1], 78., 'tower', 'lead'), 'church', v['spots']['church']-back, 'wharram')
        yard = [(c[0]-66, c[1]-22), (c[0]-62, c[1]+10), (c[0]+58, c[1]+14), (c[0]+64, c[1]-18)]
        self.put(c[1]+12, lambda: T.pale(s, yard, 6., 5.))
        self.taken.box([c[0]-68, c[1]-24, c[0]+66, c[1]+15])
        m = at(v['spots']['tithe-barn'])
        self.taken.box([m[0]-40, m[1]-40, m[0]+48, m[1]+8])

        def manor():
            a = T.house(s, m[0]-14, m[1]-6, 38., 'thatch', False, 1.5)
            b = T.house(s, m[0]+28, m[1]+8, 34., 'red', True, 1.4, 2)
            return [a[0], a[1], b[2], b[3]]
        self.put(m[1]+8, manor, 'manor', v['spots']['tithe-barn']-back, 'wharram')
        q = at(v['spots']['mill'])+(-16, 2)
        self.taken.box([q[0]-34, q[1]-34, q[0]+34, q[1]+8])

        def mill():
            h = T.house(s, q[0], q[1], 32., 'thatch', False, 1.35)
            w = T.wheel(s, q[0]+27, q[1]-6, 12.)
            return [h[0], h[1], w[2], max(h[3], w[3])]
        self.put(q[1], mill, 'mill', v['spots']['mill']-back, 'wharram')
        o = at(v['spots']['common-oven'])+(12, 8)
        self.taken.box([o[0]-12, o[1]-14, o[0]+12, o[1]+1])

        def oven():
            b = T.mound(s, o[0], o[1], 22., 13., 'umber', .5)
            s.stroke([(o[0]-4, o[1]), (o[0]-3, o[1]-5), (o[0]+1, o[1]-6), (o[0]+4, o[1])], wide=1.6)
            return b
        self.put(o[1], oven, 'oven', v['spots']['common-oven']-back, 'wharram')
        t = at(known.here('wharram', (4.5, -72.)))+(18, 10)
        self.taken.box([t[0]-20, t[1]-26, t[0]+20, t[1]])
        self.put(t[1], lambda: T.house(s, t[0], t[1], 26., 'thatch', True, 1.5), 'stable', [4.5, -72.], 'wharram')
        for k in range(9):
            q0 = at(known.here('wharram', (-250.+34*(k % 5)+8*rng.normal(), -190.+26*(k//5)+7*rng.normal())))
            b = [q0[0]-12, q0[1]-17, q0[0]+12, q0[1]]
            if self.taken.free(b):
                self.taken.box(b)
                self.put(q0[1], lambda q0=q0, k=k: T.sheep(s, q0[0], q0[1], 18., k % 3 == 0))

    def crofts(self):
        """The long plots behind the two rows, as the banks in the grass show them."""
        s, rng, at, v = self.s, self.rng, self.at, self.village
        f = lambda *p: at(known.here('wharram', p))
        west = [-68., -50.5, -32.5, -13., 5., 24., 46., 64.]
        def plot(line):
            for a in np.array_split(even(line, 3.), max(1, int(len(even(line, 3.))/12))):
                if len(a) > 2 and self.taken.free(box_of(a), .10):
                    s.stroke(a[::2], wide=1.1, dark=.55)
        for n in west:
            line = f((-26.+3*rng.normal(), n), (-48., n+2*rng.normal()), (-72.+5*rng.normal(), n+3*rng.normal()))
            plot(line)
        plot(f((-71, -68), (-73, -30), (-70, 20), (-72, 64)))
        for n in (98., 117., 136., 156.):
            plot(f((-22, n), (-40, n+1)) if n > 140 else f((6, n), (30, n+1), (52., n)))
        for e, n, u in ((47, 84, 0), (67, 86, 0), (88, 88, 0), (112, 92, 0), (128, 100, 0)):
            plot(f((e, n), (e-3, n+22), (e-4, n+44)))
        for e, n in ((48, -36), (76, -14), (108, 8), (146, 26), (176, 46)):
            plot(f((e, n), (e+12, n-20), (e+26, n-40)))
        for _ in range(70):
            q0 = (rng.uniform(-66, -34), rng.uniform(-64, 62)) if rng.random() < .6 else (rng.uniform(42, 122), rng.uniform(96, 128))
            q = f(q0)[0]
            b = [q[0]-8, q[1]-9, q[0]+8, q[1]+1]
            if self.taken.free(b):
                self.taken.box(b, 1.)
                if rng.random() < .22:
                    self.taken.box([q[0]-8, q[1]-20, q[0]+8, q[1]])
                    self.put(q[1], lambda q=q: T.tree(s, q[0], q[1], 19.))
                else:                                   # rows of cabbages and leeks
                    self.put(q[1], lambda q=q: T.grass(s, q[0], q[1], 6., 3))
        # both sides of the dale that goes on to the south
        self.hills([f((e+12*rng.normal(), n+9*rng.normal()))[0] for e, n in (
            (-236, -396), (-176, -430), (-146, -376), (-226, -470), (-150, -486), (8, -388), (66, -420), (130, -382), (22, -470), (106, -474), (168, -440))])

    def hills(self, spots):
        """Groups of hills: a large one, and smaller ones that lean on it."""
        s, rng = self.s, self.rng
        for c in spots:
            big = 58.+30.*rng.random()**1.5
            group = [(c[0], c[1], big)]
            for _ in range(int(1+4.2*rng.random())):
                k = big*(.38+.38*rng.random())
                a = 1. if rng.random() < .5 else -1.
                group.append((c[0]+a*(.30+.52*rng.random())*big, c[1]+(.30*rng.random()-.10)*big, k))
            for x, y, k in group:
                b = [x-k*.46, y-k*.66, x+k*.46, y]
                if self.taken.free(b, .03, .45) and FRAME+8 < b[0] and b[2] < SIZE[0]-FRAME-8 and b[3] < SIZE[1]-FRAME-8:
                    self.taken.box(b, -k*.08, True)
                    self.put(y, lambda x=x, y=y, k=k: T.hill(s, x, y, k*(1.02+.12*rng.normal()), k*(.74+.10*rng.normal()), 'lime' if rng.random() < .7 else 'green', .50))
        self.mounds = True

    def forest(self):
        """The king's forest of Galtres above the city."""
        s, rng, at = self.s, self.rng, self.at
        q = at(np.array([-1130., 520.]))
        for x, y, k in ((q[0]-250, q[1]+42, 74.), (q[0]+330, q[1]+20, 80.)):
            self.taken.box([x-k*.5, y-k*1.08, x+k*.5, y+2])
            self.put(y, lambda x=x, y=y, k=k: T.great_tree(s, x, y, k))
        d = (q[0]-120, q[1]+46)
        self.taken.box([d[0]-42, d[1]-66, d[0]+40, d[1]+2])
        self.put(d[1], lambda: T.deer(s, d[0], d[1], 44.), 'galtres', self.at.back(np.array([d[0], d[1]-30.])))
        pts = []
        for y in np.arange(FRAME+34, 560., 17.):
            for x in np.arange(FRAME+18, 1560., 25.):
                pts.append((x+6*rng.normal()+8*(int(y/17) % 2), y+4*rng.normal()))
        for (x, y), (e, n) in zip(pts, self.at.back(np.array(pts))):
            edge = 330.+60*np.sin(e/140.)+90.*(e > -760)*(e+760)/300.
            if n < edge or e > -440 or rng.random() < .10+.35*(n < edge+40):
                continue
            k = 23.+4*rng.normal()
            b = [x-k*.40, y-k*1.12, x+k*.40, y]
            if self.taken.free(b):
                self.taken.box(b, -k*.15)
                self.put(y, lambda x=x, y=y, k=k: T.tree(s, x, y, k, 'oak' if rng.random() < .9 else 'birch'))

    def scatter(self):
        """Single trees and tufts where the land is still bare."""
        s, rng = self.s, self.rng
        for _ in range(1500):
            x, y = rng.uniform(FRAME+16, SIZE[0]-FRAME-16), rng.uniform(FRAME+34, SIZE[1]-FRAME-6)
            if rng.random() < .16:
                k = 22.+5*rng.random()
                b = [x-k*.45, y-k*1.2, x+k*.45, y]
                if self.taken.free([b[0]-26, b[1]-20, b[2]+26, b[3]+16]):
                    self.taken.box(b, 10.)
                    self.put(y, lambda x=x, y=y, k=k: T.tree(s, x, y, k))
            else:
                b = [x-9, y-9, x+9, y+1]
                if self.taken.free([b[0]-16, b[1]-12, b[2]+16, b[3]+10]):
                    self.taken.box(b, 12.)
                    self.put(y, lambda x=x, y=y: T.grass(s, x, y, 7.+2*rng.random(), 3+int(2*rng.random())))

    def names(self):
        y = lambda p: self.at(known.here('york', p))
        w = lambda p: self.at(known.here('wharram', p))
        N = self.name
        q = self.at(np.array([-1062., 292.]))
        N('york', 'York', q, 50., (-229., -53.), ink='red', first='blue', place='york')
        N('eboracum', 'Eboracum', (q[0]+14, q[1]+46), 19., (-229., -53.), place='york')
        q = y((-229., -53.))
        N('minster', 'the Mynster', (q[0]+50, q[1]+60), 20., (-229., -53.), ink='red', place='york')
        q = y((0., 0.))
        N('monk-bar', 'Monkbarre', (q[0]+112, q[1]+8), 21., (0., 0.), place='york')
        q = y((-427.5, -5.))
        N('bootham-bar', 'Bouthum|barre', (q[0]-104, q[1]-18), 20., (-427.5, -5.), place='york')
        q = y((-809., -762.))
        N('micklegate-bar', 'Mikelgate|barre', (q[0]-68, q[1]+58), 21., (-809., -762.), place='york')
        q = y((501., -839.5))
        N('walmgate-bar', 'Walmegate|barre', (q[0]+112, q[1]-18), 21., (501., -839.5), place='york')
        q = y((-93., -771.))
        N('castle', 'the Castel', (q[0]-2, q[1]+46), 20., (-93., -771.), ink='red', place='york')
        q = y((-347., -591.))
        N('ouse-bridge', 'Ouse brigge', (q[0]-66, q[1]+50), 18., (-347., -591.), place='york')
        q = y((-620., -110.))
        N('abbey', 'Seynt Marie|abbay', (q[0]-190, q[1]-44), 20., (-600., -80.), place='york')
        N('ouse', 'the water of Ouse', y((-826., -208.)), 21., (-826., -200.), turn=-24., place='york', over=True)
        N('foss', 'the Fosse', y((370., -314.)), 23., (380., -300.), turn=-63., place='york', over=True)
        N('galtres', 'The forest of Galtres', self.at(np.array([-1370., 560.])), 27., (-1130., 520.), ink='red', scroll=True)
        # the way
        N('stamford-bridge', 'Staynford brigge', self.at(np.array([-62., 268.])), 23., (-298., 121.), ink='red', first='blue')
        N('derwent', 'the water of Derwent', self.at(np.array([-124., -300.])), 20., (-298., 121.), turn=-54.)
        N('moor', 'the More', self.at(np.array([-405., 250.])), 20., (-400., 165.))
        N('park', 'the lordes|park', self.at(np.array([-168., -78.])), 19., (-150., -30.))
        N('spring', 'the welle', self.at(np.array([-26., -176.])), 19., (-52.9, -112.1))
        N('wold', 'Yorkwold', self.at(np.array([330., 250.])), 36., (300., -150.), ink='red', scroll=True)
        N('barrow', 'the howe', self.at(np.array([318., -90.])), 19., (290., -138.5))
        N('wharram', 'Wharrom Percy', w((-20., 212.)), 34., (2.5, 9.7), ink='red', first='blue', place='wharram')
        q = w((-46., -222.))
        N('church', 'the kirke of|Seynt Martyn', (q[0]-158, q[1]+4), 20., (-45.7, -218.6), place='wharram')
        q = w((187., 81.5))
        N('mill', 'the mylne', (q[0]-10, q[1]-46), 19., (187., 81.5), place='wharram')
        N('pond', 'the mere', w((6., -346.)), 19., (-60., -330.), place='wharram')
        N('manor', 'the lordes|graunge', w((-122., 150.)), 19., (-47.4, 124.), place='wharram')
        N('green', 'the grene', w((72., 29.)), 18., (13., 22.), place='wharram')
        self.elsewhere()

    def elsewhere(self):
        """Where the other roads go."""
        N, a = self.name, self.at
        N('to-the-north', 'to Thriske|and Scotlond', a(np.array([-1640., 246.])), 19., (-1558., 360.), ink='red')
        N('to-tadcaster', 'to Tadcastre', a(np.array([-1580., -1130.])), 19., (-1654., -932.), ink='red')
        N('to-hull', 'to Hull', a(np.array([330., -1010.])), 19., (268., -960.), ink='red')
        N('to-malton', 'to Malton', a(np.array([575., 110.]))+(84, 0), 19., (538., -95.), ink='red')
        N('miles', 'xviij', a(np.array([-566., 230.])), 19., (-560., 185.), ink='red', turn=18.)

    def streets(self):
        """Names along the great streets of York, where there is most room for them."""
        q = self.at(self.york['market'])
        self.name('street-thursday-market', 'Thoresday|market', (q[0]-70, q[1]+2), 18., (-236., -349.), place='york')
        for what, text, high, line in (
                ('petergate', 'Petergate', 18., [(-421, -11), (-379, -50), (-306, -109), (-254, -144)]),
                ('stonegate', 'Stanegate', 18., [(-377, -267), (-356, -241), (-279, -170), (-254, -144)]),
                ('coney-street', 'Conyngstrete', 18., [(-496, -235), (-456, -268), (-407, -303), (-379, -371), (-347, -428), (-291, -494)]),
                ('goodramgate', 'Gotheramgate', 18., [(-112, -252), (-88, -180), (-78, -110), (-40, -70), (-12, -34)]),
                ('micklegate', 'Mikelgate', 18., [(-722, -668), (-622, -607), (-583, -597), (-495, -609), (-417, -607)]),
                ('walmgate', 'Walmegate', 18., [(60, -587), (158, -646), (325, -730), (475, -825)]),
                ('fossgate', 'Fossegate', 18., [(-46, -422), (-13, -482), (31, -550)]),
                ('skeldergate', 'Skeldergate', 18., [(-430, -623), (-366, -747), (-334, -805), (-277, -905)]),
                ('pavement', 'Pauement', 18., [(-148, -500), (-80, -444), (-50, -424)])):
            p = even(self.at(known.here('york', line)), 4.)
            long, best = hand.width(text, high), None
            m = int(long/4)
            for i in range(0, max(1, len(p)-m//2), 5):
                a, b = p[i], p[min(i+m, len(p)-1)]
                d = b-a
                if np.hypot(*d) < 10:
                    continue
                d = d/np.hypot(*d)*(1. if d[0] > 0 else -1.)
                turn = -np.degrees(np.arctan2(d[1], d[0]))
                down = np.array([-d[1], d[0]])
                for off in (-14., high+21., -19., high+27.):
                    q = .5*(a+b)+down*off
                    ring = [q+d*u+down*v for u, v in ((-long/2-3, -high*1.75), (long/2+3, -high*1.75), (long/2+3, high*.55), (-long/2-3, high*.55))]
                    cost = self.taken.share(ring)+.0003*abs(i-(len(p)-m)/2)+.0005*abs(off)
                    if best is None or cost < best[0]:
                        best = cost, q, turn
            if best[0] > .10:                           # rather no name than one that nobody can read
                continue
            at = tuple(np.array(line)[len(line)//2].astype(float))
            self.name('street-'+what, text, best[1], high, at, best[2], place='york')

    def words(self):
        """The block of writing in the free corner."""
        lines = ['Here is the weye fro Wharrom Percy on the Wold', 'to the citee of York bi Staynford brigge,', 'and all that lith ther aboute.  He that rideth',
                 'cometh to Monkbarre bifore noon.']
        x, y = self.at(np.array([140., -770.]))
        self.block = []
        high = 20.
        for k, t in enumerate(lines):
            self.taken.box([x-10, y+k*high*2.25-34, x+hand.width(t, high)+16, y+k*high*2.25+14])

        def go():
            b = [hand.write(self.s, t, x+(46 if k < 2 else 0), y+k*high*2.25, high, 'brown') for k, t in enumerate(lines[:0])]
            for k, t in enumerate(lines):
                first = k == 0
                b.append(hand.write(self.s, t[1:] if first else t, x+(58 if k < 2 else 0), y+k*high*2.25, high, 'red' if first else 'brown'))
            b.append(initial(self.s, 'H', x+4, y+high*2.25+4, 62.))
            q = np.array(b)
            self.s.names.append(dict(id='words', text=' '.join(lines), place='way', at=None, box=[int(q[:, 0].min()), int(q[:, 1].min()), int(q[:, 2].max()), int(q[:, 3].max())]))
        self.last.append(go)

    def draw(self):
        self.last, self.quiet = [], []
        self.names()
        self.words()
        self.water()
        self.york_()
        self.walls()
        self.city()
        self.bridges()
        self.streets()
        self.stamford()
        self.wharram()
        self.way_()
        self.houses()
        self.fields()
        self.forest()
        self.scatter()
        for _, _, go in sorted(self.later, key=lambda q: q[:2]):
            go()
        for go in self.last:
            go()
        self.frame()
        self.sides()
        return self.s


def town_ring():
    return [(-420, 2), (-240, 200), (-104, 97), (0, 0), (108, -101), (250, -160), (380, -300), (467, -543), (506, -840), (460, -912), (258, -967), (112, -960),
            (20, -900), (-250, -960), (-388, -1060), (-520, -965), (-800, -765), (-910, -680), (-820, -500), (-610, -330), (-540, -240), (-500, -90)]


def initial(sheet, sign, x, y, high, ink='blue', other='red'):
    """A large first letter in one colour with thin work of the pen in the other."""
    wide, strokes = hand.LARGE[sign]
    out = []
    k = high/1.5
    for p in hand.parts(strokes):
        q = np.stack([x+p[:, 0]*k, y-p[:, 1]*k], 1)
        sheet.stroke(q, high*.17, ink, wobble=.3, press=(1.05, .95), thin=.30)
        out.append(q)
    p = np.concatenate(out)
    x0, y0, x1, y1 = box_of(p, 7.)
    rng = sheet.rng
    for d in (0., 4.):
        sheet.stroke([(x0-d, y0-8-d), (x0-d-1, .5*(y0+y1)), (x0-d, y1+14+d), (x0-d-9, y1+30), (x0-d-3, y1+36)], ink=other, wide=1.1)
    sheet.stroke([(x0-4, y0-12), (.5*(x0+x1), y0-9), (x1+6, y0-12), (x1+22, y0-22), (x1+14, y0-28)], ink=other, wide=1.1)
    for a in np.linspace(y0+6, y1-4, 6):
        sheet.stroke([(x0-5, a), (x0-12, a-4), (x0-13, a+3), (x0-7, a+4)], ink=other, wide=1.)
    return [x0-14, y0-28, x1+24, y1+38]
