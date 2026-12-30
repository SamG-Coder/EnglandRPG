"""The third sheet: Castle Urquhart and its land, as somebody might have drawn it who
had walked it. Little paint, much bare skin, and the hills seen from the side.

North is at the top. The castle is drawn largest, the houses next, and the hills far
off are drawn close together at the edges."""
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter, maximum_filter

import hand
import known
import things as T
from bend import Bend, slopes
from pen import Sheet, box_of, even, smooth
from sheet_country import SIZE, Taken, initial

SEED = 1370
EDGE = 40
# pixels for a metre before all is brought to the size of the sheet: from west to
# east, and from south to north
EAST = [(-9000, .004), (-4000, .02), (-1800, .10), (-900, .28), (-600, .70), (-440, 1.35), (-250, 1.7), (-160, 2.7), (-80, 5.3), (62, 5.5), (105, 1.7), (260, .36), (900, .10),
        (1900, .10), (3600, .045), (9000, .004)]
NORTH = [(-12000, .003), (-5000, .010), (-1500, .045), (-520, .12), (-240, .55), (-130, 1.3), (-88, 4.3), (48, 4.9), (110, 2.8), (190, 1.7), (330, .9), (540, .40), (900, .10),
         (2500, .04), (6000, .012), (12000, .003)]
# how far the net reaches that the game reads, and the size of its cells
LOW, TOP, CELL = (-656., -400.), (480., 720.), 8.


class Glen:
    def __init__(self):
        self.s = Sheet(*SIZE, SEED)
        self.rng = np.random.default_rng(SEED+1)
        self.taken = Taken(SIZE)
        self.known = known.castle()
        self.later, self.last = [], []
        (w, h), g = SIZE, EDGE
        self.knots = []
        for knots, long in ((EAST, w), (NORTH, h)):
            ends = np.array([k for k, _ in knots], float)[[0, -1]]
            a, b = slopes(knots, ends)[0]
            fine = np.arange(ends[0], ends[1]+1., 2.)
            self.knots.append((fine, g+(slopes(knots, fine)[0]-a)/(b-a)*(long-2*g)))
        rng = np.random.default_rng(SEED+2)
        self.wave = [gaussian_filter(rng.normal(size=(40, 60)), k) for k in (5., 5., 2.2, 2.2)]
        self.wave = [q/q.std()*5. for q in self.wave]
        n = [np.arange(a, b+.5*CELL, CELL) for a, b in zip(LOW, TOP)]
        e, m = np.meshgrid(*n)
        self.net = Bend(*LOW, CELL, self.far(np.stack([e.ravel(), m.ravel()], 1)).reshape(*e.shape, 2))

    def even(self, points):
        """Where a point would lie if the hand did not shake."""
        p = np.asarray(points, float).reshape(-1, 2)
        (e, x), (n, y) = self.knots
        return np.stack([np.interp(p[:, 0], e, x), SIZE[1]-np.interp(p[:, 1], n, y)], 1)

    def far(self, points):
        """Where he put it. The farther off a shore is, the less he knew of its shape."""
        from scipy.ndimage import map_coordinates
        p, q = np.asarray(points, float).reshape(-1, 2), self.even(points)
        at = [q[:, 1]/SIZE[1]*39, q[:, 0]/SIZE[0]*59]
        a, b, c, d = (map_coordinates(w, at, order=3, mode='nearest') for w in self.wave)
        off = np.maximum(np.maximum(np.array(LOW)-p, p-np.array(TOP)), 0.).max(1)
        much = 1.-np.exp(-off/420.)
        return q+np.stack([a*(1+4.2*much)+c*2.4*much, b*(1+4.2*much)+d*2.4*much], 1)

    def at(self, points):
        """From metres to the sheet: by the net where the game has land."""
        p = np.asarray(points, float)
        q = p.reshape(-1, 2)
        near = ((q > np.array(LOW)) & (q < np.array(TOP))).all(1)
        return np.where(near[:, None], self.net(q), self.far(q)).reshape(p.shape)

    def land_of(self, x, y):
        """The metres that belong to pixels, without the small faults of the hand."""
        (e, u), (n, v) = self.knots
        return np.interp(x, u, e), np.interp(SIZE[1]-np.asarray(y), v, n)

    def grids(self, move):
        return {'urquhart': self.net.grid(np.zeros(2), LOW, TOP, move)}

    def put(self, y, draw, what=None, at=None):
        def go():
            b = draw()
            if what:
                self.s.drawn(what, b, place='urquhart', at=[float(v) for v in at])
        self.later.append((y, len(self.later), go))

    def name(self, what, text, where, high=19., ink='brown', first=None, turn=0., at=None, over=False):
        rows = text.split('|')
        x, y = where
        long = max(hand.width(r, high) for r in rows)
        c, s_ = np.cos(np.radians(turn)), np.sin(np.radians(turn))
        up = (len(rows)-1)*high*2.05
        ring = [(x+a*c-b*s_, y-a*s_-b*c) for a, b in ((-long/2-5, -high*.55), (long/2+5, -high*.55), (long/2+5, up+high*1.75), (-long/2-5, up+high*1.75))]
        if not over:
            self.taken.ring(ring)
        else:
            self.quiet.append(ring)

        def draw():
            boxes = []
            for k, r in enumerate(rows):
                w = hand.width(r, high)
                d = (len(rows)-1-k)*high*2.05
                boxes.append(hand.write(self.s, r, x-w/2*c-d*s_, y+w/2*s_-d*c, high, ink, turn, first=first if k == 0 else None))
            q = np.array(boxes)
            self.s.names.append(dict(id=what, text=text.replace('|', ' '), place='urquhart', at=at,
                                     box=[int(q[:, 0].min()), int(q[:, 1].min()), int(np.ceil(q[:, 2].max())), int(np.ceil(q[:, 3].max()))]))
        self.last.append(draw)

    # the land

    def water(self):
        """Loch Ness from the shore of the game to the far one."""
        from skimage.measure import find_contours
        step = 5.
        x, y = np.meshgrid(np.arange(-40., SIZE[0]+41., step), np.arange(-40., SIZE[1]+41., step))
        e, n = self.land_of(x, y)
        # far off as the survey has the shore, near by as the land of the game lies
        img = Image.new('L', x.shape[::-1])
        shore = max(self.known['land'].relief.shores, key=len)
        ImageDraw.Draw(img).polygon([tuple(q) for q in ((self.even(shore)+40.)/step).tolist()], fill=1)
        wet = np.array(img) > 0
        near = (e > -700.) & (e < 640.) & (n > -600.) & (n < 820.)
        wet[near] = self.known['land'].height(e[near], n[near]) < 0.
        wet = gaussian_filter(wet.astype(float), .9)
        rings = sorted(find_contours(np.pad(wet, 1), .5), key=len)[::-1]
        self.lochs = []
        for ring in rings[:1]:
            p = np.stack([(ring[:, 1]-1)*step-40., (ring[:, 0]-1)*step-40.], 1)
            p = p+self.far(np.stack(self.land_of(*p.T), 1))-self.even(np.stack(self.land_of(*p.T), 1))
            self.lochs.append(p)
        s, rng = self.s, self.rng
        self.wet = wet, step
        p = self.lochs[0]
        s.wash(p, 'green', .17, .8)
        # darker along the shore, as if the brush had begun there
        inside = [q for q in even(p, 3.)]
        q = np.array(inside)
        for k in range(0, len(q)-1, 40):
            a = q[k:k+44]
            d = np.gradient(a, axis=0)
            d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
            m = np.stack([-d[:, 1], d[:, 0]], 1)
            if T.inside([a[len(a)//2]+m[len(a)//2]*12.], p)[0]:
                m = -m
            wide = 19.+9.*rng.random()
            s.wash(np.concatenate([a, (a-m*wide)[::-1]]), 'green', .60, 1.8)
        f = [q for q in np.split(p, np.flatnonzero((p[1:, 0] < -20) | (p[1:, 0] > SIZE[0]+20) | (p[1:, 1] < -20) | (p[1:, 1] > SIZE[1]+20))+1) if len(q) > 12]
        for line in f:
            z = even(line, 2.)
            for k in range(0, len(z)-3, 60):
                s.stroke(z[k:k+62:3], wide=1.8, press=(1.05, .95), wobble=.6)
        # waves, few of them
        for yy in np.arange(30., SIZE[1]-20., 27.):
            xx = np.arange(20., SIZE[0]-20., 2.)
            z = np.stack([xx, yy+3.2*np.sin(xx/9.+rng.random()*6)+2.*np.sin(xx/41.)], 1)
            ok = T.inside(z[::6], p).repeat(6)[:len(z)] & T.inside(z[::6]+(0, 14), p).repeat(6)[:len(z)]
            for r in self.quiet:
                ok &= ~T.inside(z, r)
            for run in np.split(np.arange(len(z)), np.flatnonzero(np.diff(ok.astype(int)))+1):
                if not ok[run[0]]:
                    continue
                k = run[0]+int(25*rng.random())
                while k < run[-1]-12:
                    m = int(16+40*rng.random())
                    if rng.random() < .62:
                        s.stroke(z[k:min(k+m, run[-1])][::3], wide=1.05, dark=.62)
                    k += m+int(10+30*rng.random())
        self.taken.ring(p)

    def hills(self):
        """The hills beyond the land that he walked: as high as the land is there, the
        true summits first."""
        s, rng = self.s, self.rng
        relief = self.known['land'].relief
        out = []
        a = np.arange(-11500., 11500., 160.)
        e, n = np.meshgrid(a, a)
        z = relief.height(e, n)
        for k in np.argwhere((z == maximum_filter(z, 9)) & (z > 150.)):
            out.append((*self.at((e[tuple(k)], n[tuple(k)])), z[tuple(k)]+200.))
        for y in np.arange(EDGE+70., SIZE[1]-EDGE-30., 58.):
            for x in np.arange(EDGE+60., SIZE[0]-EDGE-50., 88.):
                q = np.array([x+26.*rng.normal(), y+12.*rng.normal()])
                e, n = (float(v) for v in self.land_of(*q))
                out.append((*q, float(relief.height(np.array([e]), np.array([n]))[0])))
        out.sort(key=lambda q: -q[2])
        # they come in groups, with bare skin between them
        group = gaussian_filter(rng.normal(size=(20, 30)), 1.1)
        group /= group.std()
        for x, y, z in out:
            e, n = (float(v) for v in self.land_of(x, y))
            if z < 60. or -540. < e < 160. and -300. < n < 640. or rng.random() < .15 or \
                    e < 1500. and group[int(np.clip(y/SIZE[1], 0., .99)*20), int(np.clip(x/SIZE[0], 0., .99)*30)]+.5*rng.normal() < -.45:
                continue
            z = min(z, 560.)
            k = (50.+.17*z)*(.62+.72*rng.random())
            b = [x-k*.50, y-k*.32, x+k*.50, y+k*.40]
            if not (EDGE+12 < b[0] and b[2] < SIZE[0]-EDGE-12 and EDGE+22 < b[1] and b[3] < SIZE[1]-EDGE-16) or not self.taken.free(b, .015, .30):
                continue
            self.taken.box(b, -k*.04, True)
            rock = z > 330. or rng.random() < .20
            paint = 'umber' if z > 260. else 'lime'
            self.put(y+k*.42, lambda x=x, y=y, k=k, rock=rock, paint=paint: T.hill(s, x, y+k*.42, k*(1.08+.1*rng.normal()), k*(.78+.09*rng.normal()), paint, .30, rock))

    def wood(self):
        """The woods of the game, one tree for many."""
        s, rng = self.s, self.rng
        kinds, p = self.known['trees']
        q = self.at(p)
        for i in rng.permutation(len(q)):
            x, y = q[i]+3.*rng.normal(size=2)
            k = 27.+4.*rng.normal()
            b = [x-k*.42, y-k*1.12, x+k*.42, y]
            if not (EDGE+20 < b[0] and b[2] < SIZE[0]-EDGE-20 and EDGE+30 < b[1] and b[3] < SIZE[1]-EDGE-20) or not self.taken.free(b, .0, .0):
                continue
            e, n = p[i]
            if rng.random() > .60 or e < -620. or n > 640. or n < -430.:
                continue
            self.taken.box(b, -k*.10)
            kind = 'fir' if kinds[i].startswith('pine') else 'birch' if kinds[i].startswith(('birch', 'rowan', 'hazel')) else 'oak'
            paint = 'green' if rng.random() < .45 else None
            self.put(y, lambda x=x, y=y, k=k, kind=kind, paint=paint: T.tree(s, x, y, k, kind, paint) if kind != 'fir' or paint else T.tree(s, x, y, k, 'fir', 'lime'))

    def ways(self):
        s, plan = self.s, self.known['plan']
        wide = (13., 9., 7., 8., 8., 7.)
        for (points, *_), w in zip(plan.WAYS[:6], wide):
            z = smooth(self.at(points), 2.)
            main = w > 12.
            d = np.gradient(z, axis=0)
            d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
            n = np.stack([d[:, 1], -d[:, 0]], 1)*w/2
            s.clear(np.concatenate([z+n, (z-n)[::-1]]))
            for q in (z+n, z-n):
                k = 0
                while k < len(q)-4:
                    m = int(26+40*self.rng.random())
                    s.stroke(q[k:k+m+1:4], wide=1.25 if main else 1.05, dark=.95 if main else .7, press=(1., .85))
                    k += m+(0 if main else int(4+9*self.rng.random()))
            if main:
                for k in range(0, len(z)-1, 60):
                    s.stroke(z[k:k+61:3], ink='red', wide=1.3, wobble=.8)
            self.taken.line(z, w+4)
        # the way over the hills that the road goes on to
        e, n = plan.WAYS[0][0][0]
        z = self.at(np.array([(e, n), (e-120., n+10.), (e-420., n-60.), (e-900., n+40.), (e-1500., n-80.)]))
        z = smooth(z, 2.)
        for k in range(0, len(z)-1, 60):
            s.stroke(z[k:k+61:3], ink='red', wide=1.3, wobble=.8)
        for off in (-6., 6.):
            for k in range(0, len(z)-1, 46):
                s.stroke(z[k:k+36:4]+(0, off), wide=1.1, dark=.7)
        self.taken.line(z, 18)

    def land(self):
        """Burns, fields, dyke and what people have put on the land."""
        s, rng, plan, v = self.s, self.rng, self.known['plan'], self.known['spots']
        for points, half, *_ in plan.BURNS:
            z = self.at(points)
            T.river(s, z, 3.6, waves=False, much=.7)
            self.taken.line(z, 12)
        for (at, half, way, _) in plan.FIELDS:
            u = np.array(way)/np.hypot(*way)
            w = np.array([-u[1], u[0]])
            f = lambda a, b: self.at(np.array(at)+u*a*half[0]*1.35+w*b*half[1]*1.45)
            ring = np.array([f(a, b) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            s.wash(ring, 'ochre', .42, 1.6)
            rows = 7
            for b in np.linspace(-1, 1, rows):
                s.stroke([f(a, b) for a in np.linspace(-1, 1, 5)], wide=1.1, dark=.6, wobble=.8)
            for _ in range(5):
                q = f(rng.uniform(-.8, .8), rng.uniform(-.8, .8))
                s.lines([q+(-3, 4), q+(2, -5)], [q+(3, 4), q+(-2, -5)], [q+(0, 4), q+(0, -6)], wide=1.1, dark=.85)
            self.taken.ring(ring)
        z = self.at(plan.MARCH)
        gate = self.at(plan.MARCH_GATE)
        line = smooth(z, 2.)
        far = np.hypot(*(line-gate).T)
        cut = np.flatnonzero(np.diff((far > 15.).astype(int)))+1
        for run in np.split(line, cut):
            if len(run) > 20:
                self.put(run[:, 1].min(), lambda run=run: T.dyke(s, run[::4], 8.))
        self.taken.line(line, 16)

        def hurdle():
            for y in (-13., 12.):
                s.lines([gate+(-3, y), gate+(-3, y-13)], [gate+(3, y), gate+(3, y-13)], wide=1.7)
            s.lines([gate+(-3, -20), gate+(-15, -12)], [gate+(-3, -15), gate+(-15, -7)], [gate+(-15, -14), gate+(-15, -4)], wide=1.4)
            return [gate[0]-17, gate[1]-28, gate[0]+8, gate[1]+14]
        self.put(gate[1]+13, hurdle, 'march-gate', plan.MARCH_GATE)
        # the houses, with a plot of kale beside some of them
        names = {k: plan.WHO.get(k, f'croft-{k+1}') for k in range(len(plan.HOMES))}
        for k, (at, long, deep, _) in enumerate(plan.HOMES):
            q = self.at(at)+(0, 11)
            size = 33. if long < 15 else 40.
            self.taken.box([q[0]-size*.74, q[1]-size, q[0]+size*.74, q[1]+1])
            self.put(q[1], lambda q=q, size=size, long=long: T.house(s, q[0], q[1], size, 'turf', None, 1.42 if long < 15 else 1.7, 1, rng.random() < .6), 'house-'+names[k], at)
        for (e, n), long, deep, _ in plan.HUTS:
            q = self.at((e, n))+(0, 8)
            self.taken.box([q[0]-18, q[1]-20, q[0]+18, q[1]+1])

            def hut(q=q):
                b = T.mound(s, q[0], q[1], 34., 18., 'umber', .55)
                s.stroke([(q[0]-4, q[1]), (q[0]-3, q[1]-8), (q[0]+1, q[1]-9), (q[0]+5, q[1])], wide=1.7)
                return b
            self.put(q[1], hut, 'shieling' if (e, n) == plan.HUTS[0][0] else None, (e, n))
        c = self.at(v['kale'])+(-34, 4)
        ring = [(c[0]-27, c[1]-17), (c[0]+27, c[1]-19), (c[0]+29, c[1]+15), (c[0]-26, c[1]+17)]
        self.taken.box(box_of(ring, 4))

        def kale():
            for y in (-9., 1., 11.):
                for x in np.arange(-19., 22., 9.):
                    T.grass(s, c[0]+x+rng.normal(), c[1]+y+rng.normal(), 7., 3)
            return T.pale(s, ring+ring[:1], 8., 6.)
        self.put(c[1]+17, kale, 'kale', v['kale'])
        q = self.at(v['peats'])+(-6, 8)
        self.taken.box([q[0]-44, q[1]-22, q[0]+22, q[1]+2])
        self.put(q[1], lambda q=q: T.box_of([T.peats(s, q[0]-24, q[1]-5, 30.)[:2], T.peats(s, q[0]+6, q[1], 26.)[2:]]), 'peats', v['peats'])
        for what, draw, size, spots in (('cattle-low', T.cow, 31., ((30, 32), (74, 22))), ('cattle-high', T.cow, 31., ((-96, 8), (-54, 22), (-116, 34))),
                                        ('ponies-by-road', T.pony, 34., ((-74, 26), (-34, 36)))):
            q = self.at(v[what])
            for i, (dx, dy) in enumerate(spots):
                x, y = q+(dx, dy)
                self.taken.box([x-24, y-28, x+24, y+2])
                self.put(y, lambda x=x, y=y, i=i, draw=draw, size=size: draw(s, x, y, size, i % 2 == 0), what if i == 0 else None, v[what])
        # the well where the ways of the houses meet
        q = self.at(v['well-talk'])+(18, 6)
        self.taken.box([q[0]-13, q[1]-12, q[0]+13, q[1]+12])

        def well():
            t = np.linspace(0, 2*np.pi, 12)
            for r, w in ((11., 1.7), (7., 1.2)):
                ring = np.stack([q[0]+r*np.cos(t), q[1]+r*.72*np.sin(t)], 1)
                if r > 10:
                    s.clear(ring)
                    s.wash(ring, 'green', .9)
                s.stroke(ring, wide=w, press=(1., 1.))
            return [q[0]-12, q[1]-10, q[0]+12, q[1]+10]
        self.put(q[1]+8, well, 'well', v['well-talk'])

    # the castle

    def castle(self):
        s, rng, plan, v, at = self.s, self.rng, self.known['plan'], self.known['spots'], self.at
        ring = at(plan.OUTLINE)
        middle = ring.mean(0)
        lip, inner = (at(np.array(q)[:, :2]) for q in (plan.LIP, plan.INNER))
        court = smooth(np.concatenate([ring, ring[:1]]), 3.)
        # the rock down to the water, and the ditch on the side of the land
        shore = at([p for p in plan.SHORE if p[0] > -30. and p[1] < 58.])
        line = even(shore, 4.)
        away = line-middle
        away /= np.hypot(*away.T)[:, None]
        for off, size in ((-4., 27.), (14., 25.), (29., 19.)):
            T.lumps(s, line+away*off, size, 'umber', .48)
        ditch = np.concatenate([smooth(lip, 3.), smooth(inner[1:12], 3.)[::-1]])
        s.clear(ditch)
        s.wash(ditch, 'umber', .50, 1.6)
        for line, down in ((smooth(lip, 3.), 1.), (smooth(inner[1:12], 3.), -1.)):
            s.stroke(line[::4], wide=1.8)
            d = np.gradient(line, axis=0)
            d /= np.maximum(np.hypot(*d.T), 1e-6)[:, None]
            n = np.stack([d[:, 1], -d[:, 0]], 1)
            if n[len(n)//2]@(middle-lip.mean(0)) < 0:
                n = -n
            for i in range(2, len(line)-2, 4):
                k = (9.+9.*rng.random())*down
                s.stroke([line[i], line[i]+n[i]*k], wide=1.05, dark=.7, press=(1.1, .4), wobble=.3)
        self.taken.ring(ditch)
        self.taken.ring(court)
        self.taken.line(shore, 76)
        s.clear(court)
        # the mound with its wall
        c = at(np.array(plan.MOTTE)).mean(0)
        foot = at((-34., -79.))[1]
        self.put(foot-6, lambda: T.mound(s, c[0], foot-6, 178., 104., 'lime', .42))
        self.put(foot-5, lambda: T.wall(s, smooth([(c[0]-52, foot-92), (c[0]-20, foot-79), (c[0]+20, foot-79), (c[0]+52, foot-92)], 3.), 27., 1., 9., 'ochre', 3), 'mound', (-34., -52.))
        self.put(foot-4, lambda: T.tower(s, c[0]-46, foot-88, 26., 44., 3, slits=1))
        # walls, each piece where it stands
        z = np.concatenate([ring, ring[:1]])
        for a, b in zip(z[:-1], z[1:]):
            if np.hypot(*(b-a)) < 9.:
                continue
            m = .5*(a+b)
            d = b-a
            out = 1. if np.array([d[1], -d[0]])@(m-middle) > 0 else -1.
            back = m[1] < middle[1]
            self.put(max(a[1], b[1]) if not back else min(a[1], b[1])-60., lambda a=a, b=b, out=out: T.wall(s, even([a, b], 3.), 12., out, 7.5, 'ochre', 2))
        for e, n, w, h, roof in ((-45., -76., 26., 46., None), (-9., -76., 22., 38., None), (4., -73., 24., 44., None), (15.5, -57., 25., 46., None), (8., -46., 20., 36., None),
                                 (39.5, -21., 24., 46., None), (53.5, 5., 22., 40., None), (20., 32., 21., 38., None), (-26., -27., 24., 42., None)):
            q = at((e, n))
            self.put(q[1]+5, lambda q=q, w=w, h=h, roof=roof: T.tower(s, q[0], q[1]+5, w, h, 3, slits=1, wash='grey', roof=roof))
        # what stands within them
        q = at((43., -9.))
        self.put(q[1]+17, lambda q=q: T.house(s, q[0]-4, q[1]+17, 60., 'lead', False, 1.72, 2, True), 'hall', (43., -9.))
        q1 = at((22., -18.))
        self.put(q1[1]+8, lambda: T.house(s, q1[0]-14, q1[1]+8, 42., 'lead', True, 1.4, 1, True), 'kitchen', (22., -18.))
        q2 = at((19., 7.))
        self.put(q2[1]+7, lambda: [T.mound(s, q2[0], q2[1]+12, 92., 22., 'lime', .35), T.church(s, q2[0], q2[1]+1, 54., 'spire', 'lead', cell=False)][1], 'chapel', (19., 7.))
        q3 = at((3., -41.))
        self.put(q3[1]+7, lambda: T.house(s, q3[0]-8, q3[1]+7, 27., 'thatch', False, 1.3), 'smithy', (2.9, -40.6))
        q4 = at((-13., -58.))
        self.put(q4[1]+3, lambda: T.house(s, q4[0]+8, q4[1]+3, 29., 'turf', True, 1.4), 'hut', (-12.6, -58.4))
        q5 = at((5., -62.))
        self.put(q5[1]+9, lambda: T.house(s, q5[0]+8, q5[1]+9, 38., 'lead', False, 1.4, 2), 'lodging', (5.6, -62.))
        q6 = at((45.5, 37.))
        self.put(q6[1]+14, lambda: [T.tower(s, q6[0], q6[1]+14, 84., 196., 5, slits=3, wash='grey'), T.tower(s, q6[0], q6[1]-182, 46., 26., 4, slits=0), T.tower(
            s, q6[0], q6[1]+14, 84., 60., 1, slits=0, door=True)][0], 'great-tower', (45.5, 37.))
        # the bridge over the ditch, the timber tower and the gate
        way = at(np.array(plan.ROAD_IN)[:, :2])
        a, b = way[0], way[-1]

        def bridge():
            u = (b-a)/np.hypot(*(b-a))
            x = T.bridge(s, a-u*6, b, 24., 4, .03)
            m = way[1]+(4, -4)
            T.tower(s, m[0], m[1], 30., 50., 3, slits=1, wash='umber')
            s.stroke([m+(8, -44), way[2]+(9, -8)], wide=1.5)
            s.stroke([m+(14, -44), way[2]+(16, -6)], wide=1.5)
            return T.box_of([x[:2], x[2:], m+(-20, -56)])
        self.taken.line([a, b], 34)
        self.put(b[1]+16, bridge, 'drawbridge', (-20.9, 12.9))
        g = at((0., 0.))
        self.put(g[1]+24, lambda: T.bar(s, g[0]+6, g[1]+24, 128., True), 'gate', (0., 0.))
        # the water gate, the way down to the landing, and the boats
        w = at((4.6, -28.5))
        self.put(w[1]+6, lambda: T.tower(s, w[0]-2, w[1]+4, 26., 34., 3, slits=0, door=True), 'water-gate', (4.6, -28.5))
        z = smooth(at(plan.WAYS[2][0])[4:], 2.)
        self.put(z[:, 1].max()+4, lambda: [s.stroke(z[::4]+(0, d), wide=1.2, dark=.8) for d in (-4, 4)])
        for k, (p, afloat) in enumerate(self.known['boats']):
            q = at(p)
            if k > 1:
                q = q+((92, 30) if afloat else (52, 44))
            size = 56. if afloat else 42.
            self.taken.box([q[0]-size*.7, q[1]-size*.5, q[0]+size*.7, q[1]+4])
            self.put(q[1]+6, lambda q=q, size=size, afloat=afloat, k=k: T.boat(s, q[0], q[1]+6, size, False, k % 2 == 0), 'landing' if afloat else 'bay' if k == 0 else None, p)

    def on_the_loch(self):
        s = self.s
        for (e, n), size, sail, flip in (((330., 420.), 84., True, False), ((420., -170.), 62., False, True)):
            q = self.at((e, n))
            self.taken.box([q[0]-size*.7, q[1]-size, q[0]+size*.7, q[1]+6])
            self.put(q[1], lambda q=q, size=size, sail=sail, flip=flip: T.boat(s, q[0], q[1], size, sail, flip))
        # the way of the boats to Inverness
        p = smooth(self.at(np.array([(60., 300.), (170., 420.), (420., 640.), (900., 1000.), (1700., 2300.), (2600., 4600.)])), 3.)
        for k in range(0, len(p)-5, 9):
            if p[k, 1] > EDGE+40:
                s.stroke(p[k:k+5], ink='red', wide=1.5, wobble=0.)

    def shingle(self):
        """Pebbles on the beach of the bay."""
        rng = self.rng
        for _ in range(230):
            e, n = rng.uniform(-60, 2), rng.uniform(66, 150)
            z = float(self.known['land'].height(np.array([e]), np.array([n]))[0])
            if .1 < z < 1.5:
                q = self.at((e, n))
                self.s.dot(*q, 1.+rng.random(), 'brown', .7)

    def names(self):
        a = lambda e, n, x=0., y=0.: self.at((float(e), float(n)))+(x, y)
        N = self.name
        N('castle', 'The Castel of Urchard', a(-4., -108., 60, 88), 38., 'red', 'blue', at=(0., 0.), over=True)
        N('tower', 'the grete|tour', a(45.5, 37., 122, -106), 21., at=(45.5, 37.), over=True)
        N('nether', 'the nether|court', a(56., 14., 148, -26), 20., at=(20., 14.), over=True)
        N('hall', 'the halle', a(56., -9., 120, 24), 21., at=(43., -9.), over=True)
        N('gate', 'the yate', a(0., 0., -62, -122), 21., at=(0., 0.))
        N('bridge', 'the drawe|brigge', a(-36., 20., -122, 36), 20., at=(-20.9, 12.9))
        N('upper', 'the over court', a(16., -76., 110, 38), 20., at=(-6., -58.), over=True)
        N('mound', 'the mote', a(-34., -79., 8, -34), 20., at=(-34., -52.), over=True)
        N('ditch', 'the dych', a(-66., -40., -78, 0), 20., at=(-53., -50.))
        N('landing', 'the londyng', a(37., -42., 210, 42), 21., at=(36., -40.), over=True)
        N('bay', 'the baye for|the botes', a(-16., 100., 116, -46), 21., at=(-17.5, 93.), over=True)
        N('loch', 'Logh Nys', self.at((330., -60.)), 50., 'red', 'blue', over=True)
        N('town', 'the toun of|the tenauntes', a(-150., 66., 14, -8), 23., 'red', at=(-146., 112.))
        N('well', 'the welle', a(-104., 101., -52, 26), 19., at=(-104.5, 101.))
        N('kale', 'the kale yerd', a(-176., 46., -92, 44), 19., at=(-148., 40.75))
        N('peats', 'petes', a(-176., 46., -26, -30), 19., at=(-176., 46.))
        N('fields', 'otes and bere', a(-122., 244., -152, -8), 19., at=(-152., 214.))
        N('dyke', 'the dyk of turf|and stone', a(-466., 60., 110, 0), 19., at=(-464., 8.))
        N('march-gate', 'the yate in|the dyk', a(-466., 385., 176, 78), 19., at=(-466., 384.8))
        N('sheles', 'the sheles', a(-418., 188., 92, 18), 19., at=(-418., 188.))
        N('burn', 'the burn', a(-262., 219., -26, -16), 19., at=(-262., 219.))
        N('smith', 'the smyth', a(-133., -22., -114, 8), 19., at=(-133., -22.))
        N('wood', 'the wode', a(-300., -90.), 26., at=(-300., -90.))
        N('to-mounth', 'the weye to Invernys|and to the Mounth', a(-1000., 384., -74, -58), 21., 'red', at=(-480., 384.))
        N('to-inverness', 'to Invernys|bi water', a(620., 1000., 150, 40), 22., 'red', over=True)

    def words(self):
        s = self.s
        lines = ['This is the castel of Urchard', 'and the lond aboute, as a man', 'may go it in a day.  The kyng of', 'Scottes hath it in his hond.']
        x, y, high = 158., SIZE[1]*.665, 21.
        for k, t in enumerate(lines):
            self.taken.box([x-20, y+k*45-44, x+hand.width(t, high)+(70 if k < 2 else 10), y+k*45+22])

        def go(x=x, y=y):
            b = [initial(s, 'T', x, y+46, 66.)]
            for k, t in enumerate(lines):
                b.append(hand.write(s, t[1:] if k == 0 else t, x+(60 if k < 2 else 0), y+k*45, high, 'red' if k == 0 else 'brown'))
            q = np.array(b)
            s.names.append(dict(id='words', text=' '.join(lines), place=None, at=None, box=[int(q[:, 0].min()), int(q[:, 1].min()), int(q[:, 2].max()), int(q[:, 3].max())]))
        self.last.append(go)
        for text, x, y in (('North', SIZE[0]*.40, 40.), ('South', SIZE[0]*.52, SIZE[1]-8.), ('West', 58., SIZE[1]*.45), ('Est', SIZE[0]-46., SIZE[1]*.42)):
            self.name(text.lower(), text, (x, y), 23., over=text == 'Est')

    def draw(self):
        self.quiet = []
        self.names()
        self.words()
        self.water()
        self.ways()
        self.castle()
        self.land()
        self.on_the_loch()
        self.shingle()
        self.hills()
        self.wood()
        for _, _, go in sorted(self.later, key=lambda q: q[:2]):
            go()
        for go in self.last:
            go()
        return self.s
