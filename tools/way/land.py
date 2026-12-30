"""The land that the way goes through: how high it lies, what people, carts,
streams and rain have done to it, and what covers it."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import charts  # noqa: E402
import country  # noqa: E402
import kit  # noqa: E402
import path  # noqa: E402
import relief  # noqa: E402
import way  # noqa: E402
from floor import FINER  # noqa: E402
from path import BRIDGE, GAP, MOOR, SPLASH, STREET, WOODS, dice, wave  # noqa: E402
from weather import noise, smooth  # noqa: E402

A, B = way.A, way.B
# What the ground is made of, dry and damp, and from which metre of the road on.
CHALK, CHALKY = ((.49, .45, .36), (.31, .272, .205)), ((.30, .262, .20), (.165, .135, .092))
CLAY, BROWN = ((.270, .240, .185), (.122, .110, .086)), ((.262, .205, .135), (.120, .088, .056))
GRAVEL, SAND = ((.350, .300, .225), (.190, .155, .110)), ((.440, .370, .255), (.200, .155, .100))
LOAM = ((.205, .165, .115), (.098, .073, .049))
ROCK = [(0., CHALKY), (20., CHALKY), (SPLASH-70., CHALKY), (SPLASH-26., CLAY), (SPLASH+26., CLAY), (SPLASH+64., BROWN),
        (STREET-30., BROWN), (STREET-4., GRAVEL), (BRIDGE+16., GRAVEL), (MOOR+12., SAND), (B[0]+6., SAND), (B[0]+34., LOAM),
        (B[4], LOAM)]
PEAT = np.array([.052, .040, .031])
# where the heights are those that the houses of the street stand on
BUILT = 938., 1075.
# Where the road lies between banks, and how far from its middle they are laid back.
SUNK, LAID = ((0., 168.), (392., SPLASH-18.), (B[0]+20., B[3]+34.)), 9.
INGS = 44.               # so wide is the meadow on both sides of the river


def least(a, b, k):
    """The smaller of two heights with a round corner."""
    t = np.clip(.5+.5*(b-a)/k, 0., 1.)
    return b+(a-b)*t-k*t*(1.-t)


def window(s, a, b, soft=8.):
    """One between two places on a line, and nought before and after them."""
    return smooth((s-a)/soft+.5)*smooth((b-s)/soft+.5)


def beyond(points, x, y, far):
    """Which points lie so near a line that it matters to them."""
    lo, hi = points.min(0)-far, points.max(0)+far
    return np.where((x > lo[0]) & (x < hi[0]) & (y > lo[1]) & (y < hi[1]))[0]


def leaning(z, cells, step):
    """How steep the ground is at each corner, towards the east and the north:
    the mean of the cells round it."""
    a, b, c, d = z[cells]
    count = np.maximum(np.bincount(cells.ravel(), minlength=len(z)), 1)
    mean = lambda v: np.bincount(cells.ravel(), np.tile(v, 4), len(z))/count
    return mean((b+c-a-d)/(2.*step)), mean((c+d-a-b)/(2.*step))


class Land:
    def __init__(self, york=None):
        """york is the ground of the city, whose fields the road joins."""
        if york is None:
            import ground
            york = ground.Ground(np.random.default_rng(1368))
        self.york = york
        self.survey = relief.Survey()
        self.lane = way.Line(way.spline(np.array(way.LANE)+way.VILLAGE[:2], 2.), 2.)
        self.wood = way.Line(way.spline(np.array(way.WOOD)+way.YORK[:2], 2.), 2.)
        self.river = way.Line(way.spline(way.RIVER, 1.))
        self.stream = way.Line(way.spline(way.STREAM, 1.))
        self.bank = way.Line(way.spline(path.BANK, 1.))
        self.bridge = float(self.river.near(*way.ROAD.at(BRIDGE)[0])[1])
        self.deck = way.WATER+3.1
        self.road = path.Track(way.ROAD, path.ROAD, 401)
        self.others = [path.Track(*path.OLD, 411), path.Track(*path.FOOT, 421, 2.5), path.Track(*path.FORD, 431),
                       path.Track(*path.OVER, 451), path.Track(*path.PITS, 441)]
        self.pools, self.puddles, self.roll, self.laid, self.trod = [], np.zeros((0, 6)), None, [], None
        # The stream falls all the way, below the land on both sides of it.
        p, d = self.stream.at(self.stream.metres)
        side = np.stack([-d[:, 1], d[:, 0]], 1)
        run = np.min([self.base(*(p+side*k).T) for k in (-7., -4., 0., 4., 7.)], 0)
        run = ndimage.gaussian_filter1d(run, 5., mode='nearest')-.16
        self.brook = np.minimum.accumulate(run-.004*self.stream.metres)
        # It stands level where the road goes through it, and ends as low as the river.
        m = self.stream.metres
        cross = float(self.stream.near(*way.ROAD.at(SPLASH)[0])[1])
        level = np.interp(cross, m, self.brook)
        self.brook = self.brook+(level-self.brook)*smooth((10.-abs(m-cross))/6.)
        mouth = way.WATER+.03
        self.brook = self.brook+(mouth-self.brook)*smooth((24.-(m[-1]-m))/16.)
        self.brook = np.minimum.accumulate(np.maximum(self.brook, mouth))
        self.cross, self.falls = cross, self.stepped(cross)
        # The road follows the land, less its smaller bumps. On the slope it keeps
        # the steps, and it goes through the stream at the level of its bed.
        s = way.ROAD.metres
        z = self.worked(*way.ROAD.points.T, bare=True)[0]
        even = ndimage.gaussian_filter1d(z, 11., mode='nearest')
        rough = ndimage.gaussian_filter1d(z, 5., mode='nearest')
        level = even+(rough-even)*window(s, GAP, SPLASH-30., 20.)
        level = level-self.road.at(s)['deep']
        ford = float(np.interp(self.stream.near(*way.ROAD.at(SPLASH)[0])[1], self.stream.metres, self.brook))-.12
        # It comes down to the water a little steeper than the land, and leaves it
        # over a low sill, so that the stream does not run down the road.
        near = s-SPLASH
        sill = ford+.075*np.clip(abs(near)-1.7, 0., 3.8)
        sill += np.where(near < 0., .24*np.maximum(-near-5.5, 0.), -.05*np.maximum(near-5.5, 0.))
        level = np.where(abs(near) < 70., least(level, sill, .5*smooth((abs(near)-3.)/8.)+1e-3), level)
        level = np.where(abs(near) < 6., np.maximum(level, sill), level)
        near = abs(s-BRIDGE)
        self.road.level = level+(self.deck-level)*smooth((40.-near)/24.)
        self.level = self.road.level
        for t in self.others:
            z = self.worked(*t.line.points.T, bare=True)[0]
            z = ndimage.gaussian_filter1d(z, t.even, mode='nearest')
            t.level = z-t.at(t.line.metres)['deep']
            # its ends lie on the floor of the road
            m, long = t.line.metres, t.line.metres[-1]
            for at, p in ((0., t.line.points[0]), (long, t.line.points[-1])):
                far, on = way.ROAD.near(*p)
                if abs(far) < 4.:
                    w = smooth((9.-abs(m-at))/8.)
                    t.level = t.level+(np.interp(on, s, self.level)-t.level)*w
        # the way to the ford and the one from it go down into the water
        for t, end in ((self.others[2], -1), (self.others[3], 0)):
            run = float(self.river.near(*t.line.points[end])[1])
            w = smooth((14.-abs(t.line.metres-t.line.metres[end]))/12.)
            t.level = t.level+(self.water(run)-.25-t.level)*w
        # Ponds stand as high as the ground round them lets them.
        turn = np.linspace(0., 2.*np.pi, 24, endpoint=False)
        pools = []
        for k, (px, py, reach, deep) in enumerate((path.POND, path.POOL)):
            u, v = np.cos(turn), np.sin(turn)
            z = self.worked(px+1.1*reach*path.shore(k, u, v)*u, py+1.1*reach*path.shore(k, u, v)*v)[0]
            pools.append((px, py, reach, deep, float(np.percentile(z, 20))-.10))
        px, py, reach, deep = path.SPRING
        self.pools = pools+[(px, py, reach, deep, float(self.brook[0])+.02)]
        # The steeper the road, the shorter a puddle.
        rows = path.puddles()
        fall = abs(np.interp(rows[:, 0]+2., s, self.level)-np.interp(rows[:, 0]-2., s, self.level))/4.
        rows[:, 2] = np.minimum(rows[:, 2], .062/np.maximum(fall, 1e-3))
        rows = rows[rows[:, 2] > .38]
        found = []
        for s0, off, long, wide, deep in rows:
            u, v = np.meshgrid(np.linspace(-1., 1., 9), np.linspace(-1., 1., 7))
            u, v = u[u*u+v*v < 1.], v[u*u+v*v < 1.]
            q, d = way.ROAD.at(s0+long*u)
            q = q+np.stack([-d[:, 1], d[:, 0]], 1)*(off+wide*v)[:, None]
            found.append(float(np.percentile(self.form(*q.T)['z'], 30)))
        self.puddles = np.column_stack([rows, found])
        self.laid = [(a, self.sloped(a, b)) for a, b in SUNK]
        self.trod = self.eased()

    def stepped(self, cross, step=.05, share=.62):
        """The stream as it runs: over each row of stones it drops by a hand, and
        between two of them it falls little. For every step along it: its level,
        its speed in metres a second, half its width, how far its bed lies to
        the left of the line, and how deep it is. rows are the rows of stones."""
        m, rng = self.stream.metres, np.random.default_rng([1368, 525])
        s = np.arange(0., m[-1], step)
        old = np.interp(s, m, self.brook)
        fall = np.maximum(-np.diff(ndimage.gaussian_filter1d(old, 1.4/step, mode='nearest'), append=old[-1]), 0.)
        # Where wheels go through it there are no stones. The road is the widest.
        rows, t, fords = [], 2.5, [(cross, 4.6, 1.75)]
        for other in self.others:
            q, run = self.stream.near(*other.line.points.T)
            k = int(np.argmin(abs(q)))
            if abs(q[k]) < 1.2 and abs(run[k]-cross) > 5.:
                fords.append((float(run[k]), 2.1, 1.15))
        at = np.arange(SPLASH-14., SPLASH+14., .25)
        p, d = way.ROAD.at(at)
        for k in path.STRANDS:
            off = k.off(at)
            if abs(off).max() > 4. and k.used(at).max() > .1:
                q, run = self.stream.near(*(p+off[:, None]*np.stack([-d[:, 1], d[:, 0]], 1)).T)
                fords.append((float(run[np.argmin(abs(q))]), 2.3, 1.2))
        while t < m[-1]-26.:
            steep = fall[int(t/step)]/step
            if all(abs(t-at) > reach for at, reach, _ in fords):
                rows.append(t)
            t += float(np.clip(rng.uniform(.05, .23)/max(share*steep, .012), .75, 6.))
        rows = np.array(rows)
        ends = np.concatenate([[0], np.rint(rows/step).astype(int), [len(s)-1]])
        down, wide = np.zeros(len(s)), int(.11/step)
        lip = np.hanning(2*wide+3)[1:-1]
        for a, b in zip(ends[:-1], ends[1:]):
            whole = fall[a:b].sum()
            last = b == ends[-1]
            drop = 0. if last else min(share*whole, .24)
            down[a:b] += (whole-drop)/max(b-a, 1)
            if not last:
                down[b-wide:b+wide+1] += drop*lip/lip.sum()
        level = old[0]-np.concatenate([[0.], np.cumsum(down)[:-1]])
        self.brook = np.interp(m, s, level)
        k = np.clip(np.searchsorted(rows, s+.12)-1, 0, len(rows)-1)
        after = np.maximum(s-rows[k], -.12)
        quick = 1.05*np.exp(-(after/.17)**2)+.30*np.exp(-np.maximum(after, 0.)/.55)*(after > -.12)
        through, broad = np.zeros(len(s)), np.full(len(s), 1.75)
        for at, reach, wide in fords:
            w = smooth((reach+.6-abs(s-at))/(.52*reach))
            broad = np.where(w > through, wide, broad)
            through = np.maximum(through, w)
        line = np.stack([s, 0*s, 0*s], 1)
        slow = noise(line, 3.7, 526)
        speed = (.36+.22*slow+quick)*(1.-through)+.42*through
        half = (.40+.32*noise(line, 2.9, 521))*(1.-through)+broad*through
        bend = 1.5*(noise(line, 4.6, 527)-.5)*(1.-through)
        deep = (.15+.11*noise(line, 2.3, 523)-.11*np.exp(-(after/.25)**2))*(1.-through)+.12*through
        # The rows of stones lie askew, now to one side and now to the other. Its
        # banks know nothing of them.
        skew = 1.5*(noise(line, 3.1, 528)-.5)*(1.-through)
        even = ndimage.gaussian_filter1d(level, 1.1/step, mode='nearest')
        return dict(s=s, level=level, speed=speed, half=half, bend=bend, deep=deep, rows=rows, skew=skew, even=even,
                    through=through)

    def running(self, run, *names):
        """What stepped() says about places along the stream."""
        return [np.interp(run, self.falls['s'], self.falls[k]) for k in names]

    def surface(self, run, within):
        """How high the water stands, so far from the middle of its bed. A row of
        stones lies askew in the bed, but does not go on beside it: there the
        water already stands as low as the pool below."""
        half, skew = self.running(run, 'half', 'skew')
        askew = run+skew*np.clip(within, -half-.2, half+.2)
        here, below = (np.interp(at, self.falls['s'], self.falls['level']) for at in (askew, askew+.7))
        return here+(below-here)*smooth((abs(within)-half-.15)/.3)

    # the land before anybody walked there

    def base(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        shape, x, y = x.shape, x.ravel(), y.ravel()
        z = self.survey.height(x-way.SURVEY[0], y-way.SURVEY[1])
        # The vale lies flat. It is not so low as in truth, because the way to it
        # is not so long.
        p = np.stack([x, y, 0.*x], 1)
        r = np.hypot(x+500., y-150.)
        near = 1.-smooth((r-900.)/1500.)
        flat = smooth((-95.-x)/190.)*smooth((y+330.+170.*(noise(p, 260., 60)-.5))/210.)*near
        some = flat > 0.
        vale = way.VALE+1.3*(noise(p[some], 170., 61)-.5)+.5*(noise(p[some], 38., 62)-.5)
        z[some] += flat[some]*(vale-z[some])
        # and nothing before it lies lower
        z += near*smooth((60.-x)/120.)*(-least(-z, -(way.VALE+.4), 4.)-z)
        # Close to the village and close to York the land is theirs.
        for line, own in ((self.lane, self._village), (self.wood, self._york)):
            ids = beyond(line.points, x, y, 170.)
            far = abs(line.near(x[ids], y[ids])[0])
            ids, far = ids[far < 160.], far[far < 160.]
            w = smooth((160.-far)/115.)
            z[ids] += w*(own(x[ids], y[ids])-z[ids])
        r = np.hypot(x, y)
        z = np.where(r > 2500., z-relief.drop(r), z)
        return z.reshape(shape)

    def _village(self, x, y):
        return self.survey.height(x-way.VILLAGE[0], y-way.VILLAGE[1])+way.VILLAGE[2]

    def _york(self, x, y):
        return self.york.fields(x-way.YORK[0], y-way.YORK[1])+way.YORK[2]

    def water(self, run):
        """How high the river stands, so many metres along it."""
        up = self.bridge-np.asarray(run, float)
        return way.WATER+.0004*np.maximum(up, 0.)+way.DAMMED*smooth((up-way.WEIR+3.)/3.4)

    # what was done to it, except by those who go along the road

    def worked(self, x, y, bare=False):
        """The height, and what one has to know of the place to cover it. bare
        leaves out what the road does away with."""
        z = self.base(x, y)
        far, s = way.ROAD.near(x, y)
        a = abs(far)
        n = len(x)
        out = dict(far=far, s=s, plough=np.zeros(n), works=np.zeros(n), tread=np.zeros(n), pond=np.full(n, 9.))
        if n == 0:
            return z, out
        p = np.stack([x, y, 0.*x], 1)
        # Strips of the open fields, thrown up by the plough, on both sides of the
        # road over the top and to the right of it below the spring.
        edge = 1.6*(noise(p, 9., 501)-.5)
        r = np.hypot(x-path.BARROW[0], y-path.BARROW[1])
        top = window(s, A[3]+34., GAP-34., 14.)*smooth((a-10.5-edge)/2.6)*smooth((r-path.BARROW[2]-4.)/3.)
        u, v = x-path.POND[0], y-path.POND[1]
        top *= smooth((np.hypot(u, v)-path.POND[2]*path.shore(0, u, v)-3.5)/3.)*smooth((175.-a)/30.)
        low = window(s, SPLASH+58., WOODS-10., 10.)*smooth((-far-9.5-edge)/2.4)*smooth((52.-a)/6.)
        for w, along in ((top, x+.10*(y+150.)+2.6*np.sin((y+150.)/55.)), (low, s+.07*far+1.6*np.sin(far/38.))):
            on = np.where(w > 0.)[0]
            if len(on):
                turn = 2.*np.pi*along[on]/10.
                z[on] += w[on]*(.20*np.cos(turn)+.03*np.cos(3.*turn+1.))*(1.+.6*(noise(p[on], 30., 502)-.5))
                out['plough'][on] = np.maximum(out['plough'][on], w[on])
        # the heads of the strips by the road below, a little higher than both
        head = window(s, SPLASH+52., WOODS-6., 9.)*np.exp(-((far+7.4)/1.6)**2)
        # and worn down where beasts and ploughs come over them
        z += .46*head*np.clip(3.4*(noise(p, 13., 503)-.30), 0., 1.3)
        # the bank of the lord's park on the other side, with its ditch within
        w = window(s, SPLASH+36., WOODS-2., 7.)
        if w.any():
            wild = noise(p, 6., 504)
            z += w*((.62+.45*wild)*np.exp(-((far-8.4)/1.35)**2)-(.45+.3*wild)*np.exp(-((far-11.3)/.85)**2))
            out['works'] = np.maximum(out['works'], w*np.exp(-((far-9.4)/2.6)**2))
        # a mound of the old people, and a pond that beasts have trodden out
        t = r/(path.BARROW[2]*(1.+.16*(noise(p, 7., 505)-.5)))
        on = t < 1.35
        z[on] += path.BARROW[3]*np.clip(1.-t[on]**2, 0., 1.)**1.4-.16*np.exp(-((t[on]-1.12)/.12)**2)
        out['works'] = np.maximum(out['works'], smooth((1.2-t)/.3))
        # The noise lies on a grid. Turned, it leaves no shore along x or y.
        turned = p@np.array([[.83, .56, 0.], [-.56, .83, 0.], [0., 0., 1.]])
        for k, (px, py, reach, deep, level) in enumerate(self.pools):
            loose = .72*noise(turned, 5.5, 507+k)+.28*noise(turned, 1.9, 517+k)
            t = np.hypot(x-px, y-py)/(reach*path.shore(k, x-px, y-py)*(1.+.40*(loose-.5)))
            on = np.where(t < 2.2)[0]
            q = t[on]
            bowl = level+np.where(q < 1., -deep*(1.-q*q), .16*reach*(q-1.)+.5*reach*np.maximum(q-1.5, 0.))
            low = least(z[on], bowl, .10)
            # nowhere does it run over, except where a stream goes out of it
            z[on] = np.where(q > 1., low+np.maximum(level+.07-low, 0.)*smooth((1.75-q)/.35), low)
            out['pond'] = np.minimum(out['pond'], t)
        # the bank and ditch along the edge of the slope, with a gap for the road
        ids = beyond(self.bank.points, x, y, 14.)
        if len(ids):
            d, run = self.bank.near(x[ids], y[ids])
            end = window(run, 4., self.bank.metres[-1]-4., 8.)*(abs(d) < 13.)
            shut = 1. if bare else smooth((a[ids]-2.1-1.2*(noise(p[ids], 2.6, 511)-.3))/2.2)
            wild = noise(p[ids], 8., 512)
            up = (1.18+.5*wild)*np.exp(-((d-.3)/2.0)**2)
            z[ids] += end*(up*shut-(.62+.35*wild)*np.exp(-((d+4.9)/1.35)**2)*(shut if not bare else 0.))
            out['works'][ids] = np.maximum(out['works'][ids], end*np.exp(-((d+1.8)/4.)**2))
        if bare:
            # the road takes no notice of the bank
            ids = np.where(window(s, GAP-14., GAP+14., 4.) > 0.)[0]
            z[ids] = self.base(x[ids], y[ids])
        # Sheep and the slow slide of the turf have made steps in the slope.
        ids = np.where((s > GAP+6.) & (s < SPLASH) & (a < 190.) & (x > -110.))[0]
        if len(ids) and not bare:
            q, e = p[ids], 1.5
            dx = (self.survey_at(q[:, 0]+e, q[:, 1])-self.survey_at(q[:, 0]-e, q[:, 1]))/(2*e)
            dy = (self.survey_at(q[:, 0], q[:, 1]+e)-self.survey_at(q[:, 0], q[:, 1]-e))/(2*e)
            steep = np.hypot(dx, dy)
            high = .42+.34*noise(q, 40., 513)
            t = self.survey_at(q[:, 0], q[:, 1])/high+1.5*(noise(q, 7., 514)-.5)+.5*(noise(q, 1.7, 515)-.5)
            f = t-np.floor(t)
            some = smooth((steep-.27)/.16)*smooth((noise(q, 13., 516)-.30)/.18)*window(s[ids], GAP+16., SPLASH-24., 20.)
            z[ids] += high*some*.62*(smooth((f-.38)/.62)-f)
            out['tread'][ids] = some*smooth((f-.45)/.2)*smooth((1.-f)/.12)
        # level ground for the houses of the street
        for hx, hy, wide, deep, (fx, fy) in path.HOMES:
            u, v = (x-hx)*-fy+(y-hy)*fx, (x-hx)*fx+(y-hy)*fy
            out_ = np.maximum(abs(u)-.5*wide-.8, abs(v)-.5*deep-.8)
            on = np.where(out_ < 3.5)[0]
            if len(on):
                level = float(self.base(np.array([hx]), np.array([hy]))[0])+.25
                z[on] += (level-z[on])*smooth((3.5-out_[on])/3.5)
        return z, out

    def survey_at(self, x, y):
        return self.survey.height(x-way.SURVEY[0], y-way.SURVEY[1])

    def carve(self, t, x, y, z, far, s, look):
        """What carts, feet and rain have made of a road, and people of its
        sides."""
        r = t.at(s)
        left = far > 0.
        k = t.seed
        p = np.stack([x, y, 0.*x], 1)
        slow, mid, fine = noise(p, 4.7, 71)-.5, noise(p, 1.15, 72)-.5, noise(p, .37, 73)-.5
        # Neither its width nor its sides stay the same for long, and left and
        # right have nothing to do with each other.
        side = lambda size, seed: np.where(left, wave(s, size, k+seed), wave(s, size, k+seed+20))
        half = np.where(left, r['left'], r['right'])*(1.+.55*side(9., 1)+.30*side(3.6, 2))
        if t is self.road:
            # The bank begins behind the ditch, else the ditch would cut a wall into it.
            middle, wide = self.ditch(s)
            half = np.where(left, np.maximum(half, window(s, *path.DITCH[:2], 9.)*(middle+1.5*wide)), half)
        worn = smooth((r['deep']-.25)/.45)
        steep = np.where(left, r['steep_left'], r['steep_right'])*(1.+1.0*side(7.5, 3)+.7*worn*(noise(p, 3.4, 78)-.45))
        steep = np.maximum(steep, .22)
        bank = np.where(left, r['bank_left'], r['bank_right'])*np.clip(1.+1.9*side(11., 4), .1, 2.)
        # Earth has slipped from the steep sides here and there, and roots hold
        # it in between.
        slip = worn*(.9*(noise(p, 6.5, 76)-.45)+.5*(noise(p, 2.1, 77)-.5)+.28*(noise(p, .8, 79)-.5))
        floor = np.interp(s, t.line.metres, t.level)+r['tilt']*np.clip(far, -4., 4.)
        over = np.maximum(abs(far)-half-.25*slow-np.maximum(slip, -.25), 0.)
        # the farther from the road, the steeper, so that no cut goes on for ever
        up = steep*over*(1.+.5*slow)+.16*np.maximum(over-1.5, 0.)**2
        if t is self.road:
            # Its foot is as flat as a beast likes it, 1.6 m to both sides.
            foot = np.clip(1.75-abs(far)+over, 0., over)
            up = np.minimum(up, .34*foot+steep*(1.+.5*slow)*(over-foot)+.16*np.maximum(over-1.5, 0.)**2)
        up = up+floor
        down = floor-.55*over
        cut = np.where(over > 0., least(z, up, .22), np.minimum(z, up))
        cut = -least(-cut, -down, .28)
        # the bank stands on the shoulder
        top = (r['deep']+.35)/np.maximum(steep, .3)+.8
        cut = cut+bank*np.exp(-((over-top-.5*slow)/1.05)**2)*(1.+.6*mid)*smooth(over/.8)
        w = smooth((13.-abs(far))/5.) if t is not self.road else smooth((25.-abs(far))/6.)
        if t is self.road:
            room = self.room(s, left)
            w = w*smooth((room-abs(far))/np.minimum(9., .65*room))
        w = w*r['cut']
        inside = smooth((half+.35-abs(far))/.8)
        # Rain has cut runnels into the highest sides.
        high = smooth((np.minimum(z, up)-floor-1.3)/2.)*smooth((over-.5)/1.2)
        fall = np.stack([s+.8*slow, .15*over, 0.*s], 1)
        runs = high*(.8*(noise(fall, 2.9, 83)-.5)+.4*(noise(fall, 1.2, 84)-.5)+.6*slow)
        rough = worn*(.14*mid+.05*fine)*smooth(over/.5)*(1.-inside)+runs*(1.-inside)+inside*(.05*mid+.022*fine+.03*slow)
        if t is self.road:
            rough *= 1.-.75*smooth((2.1-abs(far))/.5)
        new = z+w*(cut-z)+w*rough
        if t is self.road:
            # The turf runs down into the cutting, but for a few small scars.
            for s0, hand, out, long, wide in path.scars():
                on = np.where((abs(s-s0) < 2.*long+.2) & (left == (hand > 0.)) & (over > 0.) & (over < 1.2))[0]
                q = np.hypot((s[on]-s0)/long, (over[on]-out)/wide)+1.2*fine[on]
                q += 1.5*(noise(p[on], .15, 87)-.5)+.8*(noise(p[on], .06, 88)-.5)
                look['scar'][on] = np.maximum(look['scar'][on], smooth((1.36-q)/.80)*smooth((z[on]-floor[on]-.30)/.15))
        # How much of it feet and wheels keep bare.
        trod = r['bare']*smooth((half+.2-abs(far)+.8*mid+.7*slow)/.6)
        look['bare'] = np.maximum(look['bare']*(1.-.8*inside*w), trod)
        look['inside'] = np.maximum(look['inside'], inside*smooth(r['bare']/.3))
        # how deep under the old turf a cut side lies, and how steep it is
        look['under'] = np.maximum(look['under'], np.where(over > .05, w*np.maximum(z-new, 0.), 0.))
        look['half'] = np.where(abs(far)-half < look['free'], half, look['half'])
        look['free'] = np.minimum(look['free'], np.where(r['bare'] > .05, abs(far)-half, abs(far)-.4))
        return new

    def room(self, s, left):
        """How far the ground beside the road belongs to this place on it. Within a bend it
        ends where the same ground is as near to the other side of that, and whatever the
        road does to its sides ends there too, else a wall would stand along that line."""
        if not hasattr(self, 'rooms'):
            at = np.arange(0., way.ROAD.metres[-1], 1.)
            p, d = way.ROAD.at(at)
            reach = np.arange(2., 27., .5)
            self.rooms = [at]
            for hand in (1., -1.):
                q = p[:, None]+hand*reach[:, None]*np.stack([-d[:, 1], d[:, 0]], 1)[:, None]
                there = way.ROAD.near(*q.reshape(-1, 2).T)[1].reshape(len(at), -1)
                lost = abs(there-at[:, None]) > 1.5
                own = np.where(lost.any(1), reach[lost.argmax(1)]-.5, 99.)
                # The strips that two places share stay as they are.
                own[(at < way.A[2]+50.) | (at > way.B[1]-50.)] = 99.
                self.rooms.append(ndimage.minimum_filter1d(own, 5))
        return np.where(left, *(np.interp(s, self.rooms[0], own) for own in self.rooms[1:]))

    def ditch(self, s):
        """How far to the left of the road the middle of the ditch lies, and how
        wide it is."""
        _, _, left, wide, _ = path.DITCH
        return left+.35*wave(s, 7., 351), wide*(1.+.5*wave(s, 5., 353))

    def form(self, x, y):
        """How high the ground lies, and what made it so."""
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        z, look = self.worked(x, y)
        n = len(x)
        look.update(bare=np.zeros(n), inside=np.zeros(n), under=np.zeros(n), rut=np.zeros(n), wet=np.zeros(n),
                    free=np.full(n, 99.), half=np.zeros(n), old=z.copy(), wheel=np.full(n, 99.), stone=np.zeros(n),
                    scar=np.zeros(n), turf=np.ones(n))
        for t in self.others:
            on = beyond(t.line.points, x, y, 13.)
            if len(on):
                far, s = t.line.near(x[on], y[on])
                near = abs(far) < 13.
                on, far, s = on[near], far[near], s[near]
                part = {k: look[k][on] for k in ('bare', 'inside', 'under', 'half', 'free')}
                fade = 1.
                z[on] = z[on]+fade*(self.carve(t, x[on], y[on], z[on], far, s, part)-z[on])
                for k, v in part.items():
                    look[k][on] = v
        far, s = look['far'], look['s']
        on = np.where(abs(far) < 26.)[0]
        if len(on):
            part = {k: look[k][on] for k in ('bare', 'inside', 'under', 'half', 'free', 'scar')}
            z[on] = self.carve(self.road, x[on], y[on], z[on], far[on], s[on], part)
            for k, v in part.items():
                look[k][on] = v
            self.wheels(x, y, z, look, on)
        self.sod(x, y, z, look)
        self.brooks(x, y, z, look)
        d, run = self.river.near(x, y)
        look['river'], look['run'] = d, run
        on = np.where(abs(d) < 50.)[0]
        if len(on):
            low = self.washed(x[on], y[on], z[on], d[on], run[on], look, on)
            # The road stands on a causeway as far as the bridge begins.
            dam = smooth((4.6-abs(far[on]))/2.4)*(abs(s[on]-BRIDGE) > 14.2)*(abs(s[on]-BRIDGE) < 60.)
            z[on] = low+(z[on]-low)*dam
        self.stand(x, y, z, look)
        for start, more in self.laid:
            step, wide = .125, LAID
            on = np.where((abs(far) < wide) & (s > start) & (s < start+step*(more.shape[1]-1)))[0]
            at = [(s[on]-start)/step, (far[on]+wide)/step]
            give, flat = (ndimage.map_coordinates(v, at, order=1, mode='nearest') for v in more)
            # Where much of it has gone, no small step of what was there is left.
            z[on] += give+(flat-z[on]-give)*smooth(abs(give)/.06)
        if self.trod is not None and (on := np.where(abs(far) < 2.6)[0]).size:
            q, step = np.clip(far[on], -1.75, 1.75), .125
            more = ndimage.map_coordinates(self.trod, [s[on]/step, (q+1.75)/step], order=1, mode='nearest')
            z[on] += more*smooth((2.6-abs(far[on]))/.8)
        look['z'] = z
        return look

    def sloped(self, start, end, step=.125):
        """How much the banks of a sunk stretch of the road have to give, so that
        none is steeper than earth and turf can stand. Their tops have come down
        and lie at their feet, more of it there than here. The ground is one
        sheet: a wall would pull its cells and its maps into long pleats."""
        s, far = np.arange(start, end+.001, step), np.arange(-LAID, LAID+.001, step)
        p, d = way.ROAD.at(s)
        q = (p[:, None]+far[None, :, None]*np.stack([-d[:, 1], d[:, 0]], 1)[:, None]).reshape(-1, 2)
        z = self.form(q[:, 0], q[:, 1])['z'].reshape(len(s), len(far))
        q = np.concatenate([q, np.zeros((len(q), 1))], 1)
        angle = 37.+16.*(noise(q, 5.5, 91)-.45)+9.*(noise(q, 1.6, 92)-.5)
        # Chalk stands steeper than the clay of the vale.
        angle += 5.*(np.repeat(s, len(far)) < SPLASH)
        rise = np.tan(np.radians(np.clip(angle, 28., 46.))).reshape(z.shape)*step
        low, high = z.copy(), z.copy()
        for _ in range(int(5.5/step)):
            for i, j in ((0, 1), (1, 0), (1, 1), (1, -1)):
                here = np.s_[:len(s)-i, max(-j, 0):len(far)-max(j, 0)]
                there = np.s_[i:, max(j, 0):len(far)-max(-j, 0)]
                most = .5*np.hypot(i, j)*(rise[here]+rise[there])
                for one, two in ((here, there), (there, here)):
                    low[one] = np.minimum(low[one], low[two]+most)
                    high[one] = np.maximum(high[one], high[two]-most)
        fade = smooth((LAID-abs(far))/1.5)*window(s, start+3., end-3., 6.)[:, None]
        give = (.7*low+.3*high-z)*fade
        return np.stack([give, z+give])

    def eased(self, steep=.40, step=.125):
        """How much the ground has to give near the middle of the road, so that man
        and beast can go there everywhere. Where it rises faster than steep, it is
        drawn halfway up from below and halfway down from above. What is flatter
        stays as it is."""
        s, far = np.arange(0., way.LENGTH, step), np.arange(-1.75, 1.751, step)
        p, d = way.ROAD.at(s)
        q = p[:, None]+far[None, :, None]*np.stack([-d[:, 1], d[:, 0]], 1)[:, None]
        z = self.form(q[..., 0], q[..., 1])['z'].reshape(q.shape[:2])
        a, b = np.meshgrid([-1., 0., 1.], [-1., 0., 1.], indexing='ij')
        reach = steep*step*np.hypot(a, b)
        low, high = z, z
        for _ in range(len(far)):
            low = ndimage.grey_erosion(low, structure=-reach, mode='nearest')
            high = ndimage.grey_dilation(high, structure=-reach, mode='nearest')
        # Not on the bridge, nor between the houses beyond it.
        keep = np.minimum(1.-window(s, *BUILT, 2.), smooth((abs(s-BRIDGE)-17.)/2.))
        return (.5*(low+high)-z)*keep[:, None]

    def sod(self, x, y, z, look):
        """Where the turf ends. It lies on the earth like a thick cloth, so its
        edge is a small step, ragged and rounded, not a change of colour."""
        on = np.where((abs(look['far']) < 26.) | (look['bare'] > .02))[0]
        if not len(on):
            return
        far, s, bare, rut = (look[k][on] for k in ('far', 's', 'bare', 'rut'))
        p = np.stack([x[on], y[on], 0.*far], 1)
        slow, mid = noise(p, 5.6, 83), noise(p, .9, 84)
        # Between the wheels grows a mane of grass.
        mane = np.exp(-((far-.1)/.42)**2)*smooth((slow-.33)/.2)*(abs(far) < 2.)
        keep = 1.-.97*bare*(1.-.80*mane*(rut < .5))
        # The ramps of the ford are trodden bare.
        keep *= 1.-smooth((path.RAMP+3.-abs(s-SPLASH))/3.)*smooth((bare-.3)/.3)
        chalk = self.chalky(x[on], s)*smooth((s-A[3]-6.)/20.)
        keep *= 1.-.55*smooth((mid*.6+slow*.6-.72)/.12)*(1.-.6*chalk)
        keep *= (1.-.9*look['stone'][on])*(1.-look['scar'][on])
        turf = look['turf'][on] = self.left(p, keep)
        hold = 1.-window(s, *BUILT, 2.)
        # Under trees there is no turf to be cut.
        hold *= 1.-.75*np.maximum(window(s, B[0]+38., B[3]+20., 12.), window(s, WOODS-6., STREET-14., 8.))
        thick = (.030+.036*noise(p, 2.3, 544))*(1.-.55*smooth((1.95-abs(far))/.4))
        # On the sand it is thin, and bare peat has none.
        thick *= (1.-.45*self.moor(s, abs(far)))*(1.-.9*self.peat(p, s, abs(far)))
        z[on] += hold*(.018*turf*(1.-turf)-thick*(1.-turf))

    def left(self, p, keep):
        """Where turf still holds, with a ragged edge. keep is how much of it is
        spared there on the whole."""
        keep = keep+.46*(noise(p, .44, 541)-.5)+.32*(noise(p, .16, 542)-.5)+.18*(noise(p, .065, 543)-.5)
        return smooth((keep-.5)/.17+.5)

    def stand(self, x, y, z, look):
        """The hollows in which water stands."""
        far, s = look['far'], look['s']
        for s0, off, long, wide, deep, level in self.puddles:
            on = np.where((abs(s-s0) < 2.4*long) & (abs(far-off) < 2.4*wide))[0]
            if not len(on):
                continue
            q0 = np.hypot((s[on]-s0)/long, (far[on]-off)/wide)
            # Tongues of mud run into it, and it runs into old hoof marks.
            p = np.stack([x[on], y[on], 0.*q0], 1)
            q = q0*(1.+.62*(noise(p, .85, 545)-.5)+.40*(noise(p, .30, 546)-.5))
            bed = level+np.where(q < 1., -deep*(1.-q*q), .22*wide*(q-1.)+1.1*wide*np.maximum(q-1.5, 0.)**2)
            low = least(z[on], bed, .015)
            z[on] = np.where(q > .9, low+np.maximum(level+.012-low, 0.)*smooth((2.3-q)/.5)*smooth((q-.9)/.12), low)
            # Its rim is so flat that a hoof or a stone parts the water.
            z[on] += smooth((.05-abs(z[on]-level))/.03)*(.012*(noise(p, .11, 535)-.5)+.016*(noise(p, .24, 536)-.5))*smooth((2.3-q0)/.6)
            shore = look.setdefault('shore', np.zeros(len(x)))
            shore[on] = np.maximum(shore[on], smooth((.06-abs(z[on]-level))/.03)*(q0 < 2.))
            look['wet'][on] = np.maximum(look['wet'][on], smooth((2.-q)/1.))

    def wheels(self, x, y, z, look, on):
        """Wheel lines, paths, the old stones and the ditch beside them."""
        far, s = look['far'][on], look['s'][on]
        p = np.stack([x[on], y[on], 0.*far], 1)
        mid, fine = noise(p, 1.15, 72)-.5, noise(p, .37, 73)-.5
        earth = smooth((abs(s-BRIDGE)-15.)/3.)
        rut, bare, wheel, low = np.zeros(len(on)), np.zeros(len(on)), np.full(len(on), 99.), np.zeros(len(on))
        for k in path.STRANDS:
            used = k.used(s)
            some = np.where(used > .01)[0]
            if not len(some):
                continue
            used, cut, q = used[some], k.cut(s[some]), far[some]-k.off(s[some])
            d = abs(abs(q)-k.gauge)
            if k.gauge or k.wide < .2:
                # A rut is a hand's breadth or two wide, with crumbled sides.
                line = smooth((.20-d+.10*mid[some]+.10*fine[some]+.05*(noise(p[some], .13, 74)-.5))/.18)
                deep = .36*cut*k.deep*line*(.70+.4*np.clip(mid[some]+.5, 0., 1.))
            else:
                line = np.exp(-(d/k.wide)**2)
                deep = used*k.deep*line*(.55+.9*np.clip(mid[some]+.5, 0., 1.))
            low[some] = np.maximum(low[some], deep)
            rut[some] = np.maximum(rut[some], cut*line)
            wide = k.wide*(1.5+.9*mid[some]+.6*fine[some])+.10
            # Nobody has gone there for a while where grass grows in it again.
            worn = 1.
            if k.lapse:
                worn = smooth((noise(p[some], 17., 700+k.seed)*.7+noise(p[some], 5., 900+k.seed)*.3-k.lapse+.09)/.18)
            bare[some] = np.maximum(bare[some], worn*smooth(2.2*used-.25)*smooth((wide-d)/.16+.5))
            wheel[some] = np.minimum(wheel[some], d+.8*(1.-used))
        # on the moor the paths have worn into a hollow together
        z[on] -= earth*low
        a, b, left, half, high = path.STONES
        d = abs(far-left)
        stone = window(s, a, b, 4.)*smooth((half+.12*mid-d)/.18)*(1.-path.broken(s))
        # Here and there the stones have gone, and water and mud stand in the hole.
        hole = stone*smooth((noise(p, 1.9, 77)*.62+noise(p, 5.2, 78)*.38-.565)/.05)
        z[on] -= .055*hole
        look['wet'][on] = np.maximum(look['wet'][on], .75*hole)
        stone *= 1.-hole
        z[on] += high*window(s, a, b, 6.)*smooth((half+.35-d)/.5)*(1.-.75*path.broken(s))*(1.-.35*(d/half)**2)
        a, b, _, _, deep = path.DITCH
        w = window(s, a, b, 9.)
        middle, wide = self.ditch(s)
        q = (far-middle)/wide
        z[on] -= w*deep*np.exp(-q*q)*(1.+.4*wave(s, 9., 355))
        look['wet'][on] = np.maximum(look['wet'][on], w*np.exp(-q*q))
        look['rut'][on] = np.maximum(look['rut'][on], rut*(1.-stone))
        look['bare'][on] = np.maximum(look['bare'][on], bare*earth)*(1.-.9*w*smooth((1.6-abs(q))/.5))
        look['stone'][on] = stone
        look['wheel'][on] = wheel
        look['free'][on] = np.minimum(look['free'][on], wheel-.22)

    def crossed(self, x, y):
        """Metres from here to the road, to its other wheel lines or to the way
        to the ford, all of which go through the stream."""
        far, s = way.ROAD.near(x, y)
        out = np.where(abs(s-SPLASH) < 30., abs(far), 99.)
        for k in path.STRANDS:
            out = np.minimum(out, np.where((abs(s-SPLASH) < 20.) & (k.used(s) > .1), abs(far-k.off(s))+2.5, 99.))
        return np.minimum(out, abs(self.others[2].line.near(x, y)[0]))

    def brooks(self, x, y, z, look):
        """The stream: a narrow bed, and where the road goes through it a broad
        and shallow one."""
        on = beyond(self.stream.points, x, y, 9.)
        if not len(on):
            return
        d, run = self.stream.near(x[on], y[on])
        near = abs(d) < 9.
        on, d, run = on[near], d[near], run[near]
        if not len(on):
            return
        p = np.stack([x[on], y[on], 0.*d], 1)
        cross, half, bend, even, skew = self.running(run, 'through', 'half', 'bend', 'even', 'skew')
        away = abs(d)
        level = self.surface(run, d-bend)
        deep, = self.running(run+skew*np.clip(d-bend, -half-.2, half+.2), 'deep')
        half = half*(1.+(.10+.65*cross)*(noise(p, 1.9, 522)-.5)+.22*(noise(p, .7, 527)-.5))
        d = d-bend
        over = np.maximum(abs(d)-half, 0.)
        level = level+(even-level)*smooth(over/.5)
        # On the outer side of a bend it has cut a bank as steep as turf holds, on
        # the inner one it leaves a tongue of gravel.
        outer = smooth(d*np.sign(bend)*3.+.5)
        curve = smooth(abs(bend)/.45)*(1.-cross)
        tongue = curve*(1.-outer)
        rise = np.minimum(over, .75)*(.57-.37*tongue)+.60*np.maximum(over-.75, 0.)
        bed = level-deep*smooth(1.-abs(d)/np.maximum(half+.35, .1)*.6)+rise*(1.-.76*np.maximum(smooth((7.-self.crossed(x[on], y[on]))/3.5), cross*smooth((1.5-over)/1.4)))
        bed += (.030*(noise(p, .42, 529)-.5)+.016*(noise(p, .19, 530)-.5))*smooth((.6-over)/.4)*(1.-cross)
        # Beasts and wheels have made its floor a little uneven.
        bed += cross*(.034*(noise(p, 2.1, 525)-.5)+.020*(noise(p, .5, 526)-.5))
        # What it has cut ends in the slope and not at a step.
        z[on] += (least(z[on], bed, .10)-z[on])*smooth((9.-away)/3.5)
        # Stones and earth stay dark as far as it splashes, and the wheels carry
        # some of it along the road.
        rim = .28+.38*noise(p, .9, 528)
        damp = smooth((rim-over)/.22)*smooth((level+.34-z[on])/.12)
        track = look['rut'][on]*smooth((7.5-abs(look['s'][on]-SPLASH))/4.5)*(abs(look['far'][on]) < 3.)
        look['wet'][on] = np.maximum(look['wet'][on], np.maximum(damp, .8*track))
        # The water's edge on the road follows every rut and hoof mark.
        look['shore'] = np.zeros(len(x))
        # Farther off the ground may lie lower than the brook does up there.
        beside = smooth((6.5-self.crossed(x[on], y[on]))/2.)*smooth((2.6-over)/.9)
        z[on] += beside*smooth((.10-abs(z[on]-level))/.06)*(.014*(noise(p, .11, 535)-.5)+.018*(noise(p, .24, 536)-.5))
        look['shore'][on] = beside*smooth((.07-abs(z[on]-level))/.03)
        look['wet'][on] = np.maximum(look['wet'][on], beside*smooth((level+.012+.040*noise(p, .5, 537)-z[on])/.022))
        look['gravel'] = np.zeros(len(x))
        stony = np.maximum(smooth((.16-over)/.2), .9*tongue*smooth((.85-over)/.3))*(1.-.35*cross)
        look['gravel'][on] = stony*smooth((level+.30-z[on])/.1)
        look['brook'] = np.full(len(x), 99.)
        look['brook'][on] = abs(d)

    def washed(self, x, y, z, far, run, look, on):
        """The bed and the banks of the river: to the left of it, where the
        street is, a steep side, to the right a flat one with a bar of gravel."""
        p = np.stack([x, y, 0.*x], 1)
        slow, mid = noise(p, 6.5, 74)-.5, noise(p, 1.3, 75)-.5
        d = abs(far)+2.4*slow+.6*mid
        # On the flat side the bar is broad in one bend and gone in the next.
        bar = noise(np.stack([run/62., 0.*run, 0.*run], 1), 1., 76)*.7+noise(p, 21., 77)*.3
        d = np.where(far > 0., d, d+3.4*(bar-.5)*smooth((abs(run-self.bridge)-20.)/15.))
        level = self.water(run)
        steep = np.interp(d, [0., 6., 11.6, 13.4, 14.2, 15.0, 16.4, 34.], [-1.9, -1.6, -1.0, -.25, .5, 1.6, 2.6, 9.])
        flat = np.interp(d, [0., 5., 9.4, 12.4, 15.4, 20., 27., 38., 50.], [-1.9, -1.2, -.45, .04, .32, .70, 1.35, 2.9, 9.])
        both = np.interp(d, [0., 6., 11.2, 12.6, 13.3, 15.5, 19., 26., 34.], [-1.9, -1.5, -.55, -.05, .35, 1.25, 2.1, 5., 9.])
        bed = np.where(far > 0., steep, flat)
        bed = bed+(both-bed)*smooth((22.-abs(run-self.bridge))/12.)
        up = self.bridge-run
        # The old ford lies on a shelf of rock and gravel just below the weir.
        shelf = smooth((11.5-abs(up-way.WEIR+15.+11.*slow+5.*mid))/9.)
        bed = np.maximum(bed, bed+(np.maximum(bed, -.34+.10*mid)-bed)*shelf)
        sill = up-way.WEIR
        crest = way.WATER+way.DAMMED-.05-np.where(sill < 0., .42*np.maximum(-sill-.2, 0.), .75*np.maximum(sill-.7, 0.))
        out = np.where((abs(sill) < 7.) & (abs(far) < 18.), np.maximum(level+bed, crest+.10*mid), level+bed)
        dry = smooth((bed-.10)/.25)*smooth((bar-.40)/.20)
        # Grass comes down to the flat side as far as floods leave it alone.
        top = np.where(far > 0., 1.1, .34+.62*smooth((bar-.38)/.24)+.5*slow)
        gravel = smooth((top-bed)/.4)*smooth((bed+.8)/.5)*np.where(far > 0., .5, 1.-.90*dry*np.clip(.6+1.6*slow, 0., 1.))
        look.setdefault('gravel', np.zeros(len(look['s'])))
        look['gravel'][on] = np.maximum(gravel, np.maximum(shelf, smooth((4.-abs(sill))/2.))*(abs(far) < 15.))
        look['wet'][on] = np.maximum(look['wet'][on], smooth((level+.06-out)/.10))
        return least(z, out, .3)

    def height(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        return self.form(x, y)['z'].reshape(x.shape)

    def slope(self, x, y, e=.4):
        x, y = np.asarray(x, float), np.asarray(y, float)
        return ((self.height(x+e, y)-self.height(x-e, y))/(2*e), (self.height(x, y+e)-self.height(x, y-e))/(2*e))

    def free(self, x, y):
        """Metres from here to the next spot where people walk or carts go."""
        return self.form(x, y)['free']

    def near(self, x, y):
        """How fine the ground has to be drawn: metres from the middle of the
        road, or as if from there where something else is as narrow."""
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        far, s = way.ROAD.near(x, y)
        d = abs(far)
        on = np.where(d < 32.)[0]
        for k in path.STRANDS:
            used = k.used(s[on])
            q = abs(abs(far[on]-k.off(s[on]))-k.gauge)+np.where(used > .02, 2.4 if k.gauge or k.wide < .2 else 5., 99.)
            d[on] = np.minimum(d[on], q)
        for t in self.others:
            ids = beyond(t.line.points, x, y, 40.)
            if len(ids):
                d[ids] = np.minimum(d[ids], abs(t.line.near(x[ids], y[ids])[0])+1.2)
        for line, more in ((self.stream, 3.), (self.river, 9.8)):
            ids = beyond(line.points, x, y, 40.)
            if len(ids):
                q, run = line.near(x[ids], y[ids])
                if line is self.stream:
                    more = 3.-2.4*smooth((30.-abs(run-self.cross))/6.)
                q = abs(q) if line is self.stream else np.maximum(abs(abs(q)-14.)-2., 0.)
                far_ = np.maximum(abs(far[ids])-60., 0.)*.4
                d[ids] = np.minimum(d[ids], q+more+far_)
        ids = beyond(self.bank.points, x, y, 40.)
        if len(ids):
            q = np.maximum(abs(self.bank.near(x[ids], y[ids])[0]+2.)-5., 0.)
            d[ids] = np.minimum(d[ids], q+4.+np.maximum(abs(far[ids])-24., 0.)*.5)
        # The steps of the slope are seen from everywhere on it.
        slope = window(s, GAP, SPLASH-10., 20.)*(d < 70.)
        d = np.where(slope > 0., np.minimum(d, 5.+np.maximum(abs(far)-26., 0.)), d)
        for px, py, reach, _ in (path.BARROW, path.POND, path.POOL, path.SPRING):
            q = np.maximum(np.hypot(x-px, y-py)-1.25*reach-1., 0.)
            d = np.minimum(d, q+4.5)
        return d

    # what covers it

    def wooded(self, x, y):
        """Where trees shade the ground, from none to all."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x, y, 0.*x], 1)
        edge = 26.*(noise(p, 55., 81)-.5)+9.*(noise(p, 14., 82)-.5)
        s = way.ROAD.near(x, y)[1]
        # the corner of a wood that comes down to the road before the village
        n = np.hypot((x+205.)/62., (y-92.)/60.)
        corner = smooth((1.-n+.018*edge)/.16)
        south = np.hypot((x+212.)/30., (y+4.)/28.)
        corner = np.maximum(corner, smooth((1.-south+.02*edge)/.2))*smooth((s-WOODS+16.)/8.)*smooth((STREET-6.-s)/8.)
        corner *= smooth((abs(self.stream.near(x, y)[0])-3.)/4.)
        # the last wood, round the sunk lane
        q = self.wood.near(x, y)
        middle = np.hypot(x-way.WOOD_AT[0], y-way.WOOD_AT[1])
        last = smooth((way.WOOD_REACH-middle+edge)/8.)*(q[1] > 0.)
        glade = np.hypot((x-way.GLADE[0])/way.GLADE[2], (y-way.GLADE[1])/way.GLADE[3])
        return np.maximum(corner*smooth((glade-1.+.02*edge)/.18), last)

    def groves(self, x, y):
        """The woods far from the road, on the flat land and round the park."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x, y, 0.*x], 1)
        a = np.min([abs(way.ROAD.near(x, y)[0])]+[abs(t.line.near(x, y)[0]) for t in self.others], 0)
        some = noise(p, 210., 95)*.72+noise(p, 60., 96)*.28
        low = smooth((10.-self.base(x, y))/16.)
        york = smooth((np.hypot(x-way.YORK[0], y-way.YORK[1])-420.)/80.)
        return smooth((some-.545)/.035)*smooth((a-215.)/50.)*low*york

    def light(self, x, y):
        """Gaps in the wood, from none to all. There are more of them by the
        road, where people keep the trees apart."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x, y, 0.*x], 1)
        a = abs(way.ROAD.near(x, y)[0])
        return smooth((noise(p, 19., 93)*.75+noise(p, 6., 94)*.25+.10*smooth((26.-a)/18.)-.56)/.10)

    def cover(self, x, y, falls=None, look=None):
        """Tone, share of grass, roughness and kind of the ground: 0 for soil and
        turf, 1 for fallen leaves, 2 for the dark earth of the wood. falls is how
        steep it is there, for whoever knows that already."""
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        look = self.form(x, y) if look is None else look
        # Else what is seen from above as spots would be stripes on a bank.
        p = np.stack([x, y, look['z']], 1)
        slow, mid, fine = noise(p, 5.6, 83), noise(p, .9, 84), noise(p, .27, 85)
        p[:, 2] = 0.
        broad = noise(p, 60., 86)
        far, s = look['far'], look['s']
        a = abs(far)
        bare, rut, wet = look['bare'], look['rut'], look['wet']
        trees = self.wooded(x, y)
        wood = trees*(1.-.75*self.light(x, y))
        close = np.where((a < 60.) & (look['free'] < 6.))[0]
        fall = np.zeros(len(x))
        if falls is None:
            falls = np.zeros(len(x))
            if len(close):
                falls[close] = np.hypot(*self.slope(x[close], y[close], .3))
        # the earth itself, by the metres of the road
        at, kinds = np.array([r[0] for r in ROCK]), np.array([r[1] for r in ROCK])
        mix = lambda k: np.stack([np.interp(s+9.*(slow-.5), at, kinds[:, k, c]) for c in range(3)], 1)
        dry, damp = mix(0), mix(1)
        share_wet = np.clip(.40+.35*rut*(1.-self.chalky(x, s))+.7*(slow-.5)+.5*(mid-.5), 0., 1.)
        soil = dry+(damp-dry)*share_wet[:, None]
        # On the chalk the wheels grind it white, and where a side is cut deep
        # enough the rock itself shows below the soil.
        chalk = self.chalky(x, s)
        white = np.array(CHALK[1])+(np.array(CHALK[0])-CHALK[1])*np.clip(.62+1.1*(mid-.5)+.5*(fine-.5), 0., 1.)[:, None]
        steep = smooth((falls-.62+.4*(mid-.5))/.25)*(look['under'] > .02)
        # The sides of the old cutting have long grown over. Where they are steepest
        # the grass is longer and drier.
        old = smooth((SPLASH-34.-s)/40.)
        hang = old*steep
        steep = steep*(1.-old)
        ground = np.maximum(smooth((rut-.30+.3*(fine-.5))/.35), smooth((mid*.6+slow*.5-.62)/.12)*bare*.8)
        ground = np.maximum(ground, (.20+.5*fine)*look['scar'])
        soil += (white-soil)*(.82*chalk*ground)[:, None]
        # stones and gravel of the river
        gravel = look.get('gravel', 0.*s)
        pale = np.array([.36, .315, .24])*np.exp(.7*(mid-.5)+.6*(fine-.5))[:, None]
        # Slack water leaves silt on them.
        silt = smooth((.45*slow+.35*noise(p, 3.3, 536)+.20*mid-.40)/.16)
        pale += (np.array([.150, .118, .080])*np.exp(.5*(fine-.5))[:, None]-pale)*(.25+.65*silt)[:, None]
        soil += (pale-soil)*gravel[:, None]
        # black peat between the sand of the moor
        peat = self.peat(p, s, a)
        # Wheels carry the sand on across it, so that a rut goes on through the
        # black and only grows darker.
        soil += (PEAT-soil)*(.88*peat*(1.-.62*rut))[:, None]
        wet = np.maximum(wet, .6*peat*(1.-.5*rut)*smooth((noise(p, 3.1, 534)-.46)/.24))
        # In a rut lies what is damp and trodden fine, and it looks up at less sky.
        # But not everywhere, and none where the road comes to its end.
        here = smooth((.55*noise(p, 9., 537)+.45*noise(p, 2.7, 538)-.44)/.2)*window(s, 6., way.ROAD.metres[-1]-6., 10.)
        soil *= (1.-(.24-.14*chalk)*rut*here)[:, None]
        # wet earth is darker
        soil *= (1.-.56*np.clip(wet, 0., 1.)*(1.-.5*gravel))[:, None]
        spent = np.clip(.36+.9*(slow-.5)+.7*(mid-.5)+.8*(broad-.5), 0., 1.)[:, None]
        # The same green as the turf of Wharram Percy, which is .105, .105, .029 in
        # the mean: paler ground makes the same grass look thin.
        grass = np.array([.086, .102, .025])*(1.-spent)+np.array([.142, .121, .040])*spent
        # short grey-green turf where sheep go
        turf = chalk*smooth((s-A[3]-6.)/20.)
        grass += (np.array([.110, .121, .038])*np.exp(.35*(mid-.5)+.5*(slow-.5))[:, None]-grass)*(.7*turf)[:, None]
        grass += (np.array([.146, .136, .050])*np.exp(.5*(mid-.5))[:, None]-grass)*(.45*hang)[:, None]
        heath = self.heath(x, y, s, a, p)
        grass += (np.array([.092, .070, .044])*np.exp(.7*(mid-.5))[:, None]-grass)*(.85*heath)[:, None]
        # The strips of the fields: stubble, fallow, and weeds between.
        plough = look['plough']
        stubble = plough*self.reaped(x, y, s)
        gold = np.array([.330, .262, .140])*np.exp(.35*(fine-.5)+.3*(slow-.5))[:, None]
        grass += (gold-grass)*(.85*stubble)[:, None]
        share = 1.-(1.-look['turf'])*(.985-.10*(fine > .72))
        share *= 1.-.92*steep*np.clip(.55+1.3*(slow-.42), .25, 1.)
        share *= 1.-.45*plough*(1.-stubble)-.10*stubble
        share *= 1.-.9*np.clip(1.4*wet, 0., 1.)
        share *= 1.-.92*gravel
        share *= 1.-.80*peat
        rim = smooth((1.45-look['pond'])/.35)*smooth((noise(p, 2.4, 533)-.25)/.25)
        share *= 1.-.85*rim
        share *= 1.-.9*look['stone']
        # sheep keep the steps bare at their edge
        share *= 1.-.5*look['tread']*smooth((mid-.45)/.2)
        share = np.clip(share, 0., 1.)
        # below the woods far away there is no grass
        dark = np.zeros(len(x))
        off = np.where(a > 150.)[0]
        dark[off] = self.groves(x[off], y[off])
        grass += (np.array([.060, .058, .026])-grass)*dark[:, None]
        # far fields, each with a tone of its own
        away = smooth((a-150.-26.*(broad-.5))/60.)*(1.-wood)*(1.-dark)
        # Nobody ploughs the ings along a river: they are mown for hay.
        away *= smooth((abs(look['river'])-INGS-24.*(slow-.5))/14.)
        off = np.where(away > 0.)[0]
        # Beyond 500 m the cells of the ground are wider than a strip.
        grass[off] += (country.tone(x[off], y[off], smooth((505.-a[off])/50.), 4.)-grass[off])*away[off, None]
        tone = soil*(1.-share[:, None])+grass*share[:, None]
        rough = (.8+.2*share)*(1.-.35*np.clip(wet, 0., 1.)*(1.-share))
        # in the wood
        path_ = np.clip(bare*1.2, 0., 1.)
        leaves = np.array([.190, .134, .080])*np.exp(.55*(slow-.5)+.35*(mid-.5))[:, None]
        moss = smooth((mid*.55+slow*.6-.66)/.10)*.55
        leaves += (np.array([.105, .122, .040])-leaves)*moss[:, None]
        # Feet have trodden it pale on its back, and it is never one colour for long.
        some = noise(p, 2.1, 87)
        earth = np.array([.205, .158, .108])*np.exp(
            .6*(slow-.5)+.6*(mid-.5)+.55*(some-.5)+.7*(fine-.5)+.30*(noise(p, .48, 88)-.5)-.45*rut)[:, None]
        earth *= 1.+np.array([.10, .02, -.12])*(some-.5)[:, None]
        # No leaf stays on a steep bank. There one sees the earth, with moss.
        fall = np.where(a < 16., smooth((falls-.52+.35*(fine-.5))/.22)*(1.-path_), 0.)
        green = smooth((mid*.5+slow*.6-.50)/.14)*.75
        side = np.array([.150, .108, .068])*np.exp(.7*(slow-.5)+.6*(mid-.5)+.3*(fine-.5))[:, None]
        side += (np.array([.082, .104, .030])-side)*green[:, None]
        floor_ = leaves+(earth-leaves)*np.clip(path_+.18*(fine-.5), 0., 1.)[:, None]
        floor_ += (side-floor_)*fall[:, None]
        # The road is the same dark earth all through the wood, the grass of the
        # gaps only stands beside it.
        rest = np.maximum(wood, trees*np.maximum(path_, fall))-.5-.5*(mid-.5)-.3*(fine-.5)
        inner = (rest > 0.) & (look['stone'] < .5)
        # Towards the trees the open ground takes on the colour of their floor.
        under = np.maximum(smooth((rest+.40)/.36), smooth(trees/.4)*path_)[:, None]
        tone += (floor_-tone)*under
        share = share*(1.-.9*smooth((rest+.28)/.26))
        kind = np.where(inner, np.where((path_ > .5) | (fall > .5), 2, 1), 0)
        # On the road two maps lie among each other, so that the grain of neither
        # goes on over all of it.
        kind = np.where((kind == 2) & (path_ > .5) & (.6*some+.4*mid > .5), 0, kind)
        # some grass holds on where there is moss
        share = np.where(kind == 2, .55*fall*smooth((green-.3)/.4)*(path_ < .3), share*(kind == 0))
        tone = np.where(inner[:, None], floor_, tone)
        rough = np.where(inner, .93-.12*path_*rut, rough)
        return tone, share, rough, kind

    def reaped(self, x, y, s):
        """Which strips of the fields carry stubble. The others lie fallow."""
        # A strip ends in a furrow, and some people hold two or three together.
        ridge = np.floor(np.where(s < GAP, x+.10*(y+150.)+2.6*np.sin((y+150.)/55.), s)/10.+.5).astype('i8')
        holds = ridge-(dice(ridge, 0*ridge, 641) < .42)
        holds = holds-((holds != ridge) & (dice(holds, 0*ridge, 641) < .42))
        return dice(holds, 0*ridge, 642) > .34

    def chalky(self, x, s):
        """Whether the rock below is chalk: as far down as the spring."""
        return smooth((s-10.)/14.)*smooth((SPLASH-34.-s)/40.)

    def moor(self, s, a):
        return window(s, MOOR+2., B[0]+34., 22.)*smooth((150.-a)/40.)

    def peat(self, p, s, a):
        """Where the black earth lies bare between the sand of the moor."""
        return self.moor(s, a)*smooth((noise(p, 6.5, 531)*.5+noise(p, 1.6, 532)*.3+noise(p, .45, 535)*.2-.44)/.22)

    def heath(self, x, y, s=None, a=None, p=None):
        """Heather and ling on the moor, from none to all."""
        x, y = np.asarray(x, float), np.asarray(y, float)
        if s is None:
            far, s = way.ROAD.near(x, y)
            a, p = abs(far), np.stack([x, y, 0.*x], 1)
        return self.moor(s, a)*(1.-self.wooded(x, y))*smooth((noise(p, 13., 87)*.6+noise(p, 4., 88)*.4-.36)/.10)

    # the earth as a mesh

    def unrolled(self, x, y, step=(.5, .125), reach=26.):
        """How far each point moves when the ground is unrolled from the middle of
        the road to both sides. Else what is drawn on a bank would be stretched
        from its top to its foot."""
        if self.roll is None:
            s, far = np.arange(0., way.LENGTH, step[0]), np.arange(-reach, reach+.01, step[1])
            p, d = way.ROAD.at(s)
            q = p[:, None]+far[None, :, None]*np.stack([-d[:, 1], d[:, 0]], 1)[:, None]
            z = self.height(q[..., 0], q[..., 1])
            z = ndimage.gaussian_filter(z, (1.2, .9), mode='nearest')
            long = np.sqrt(1.+(np.diff(z, axis=1)/step[1])**2)-1.
            more = np.concatenate([0.*s[:, None], np.cumsum(long, 1)*step[1]], 1)
            more -= more[:, [len(far)//2]]
            self.roll = ndimage.gaussian_filter1d(more, 2.4, axis=0, mode='nearest')
        far, s = way.ROAD.near(x, y)
        more = ndimage.map_coordinates(self.roll, [s/step[0], (np.clip(far, -reach, reach)+reach)/step[1]], order=1, mode='nearest')
        d = way.ROAD.at(s)[1]
        return np.stack([-d[:, 1], d[:, 0]], 1)*more[:, None]

    def sheets(self, levels, box, keep, rng, whole=False):
        """Sheets of earth, finer the nearer the road. A level is the length of a
        cell, from where to where from the road, and how far the sheet lies
        under the finer one. near() leaps in some places, for instance where a
        track ends. There the middle of a small cell and that of a large one do
        not agree, and neither would be laid. If whole is true a cell is laid as
        soon as any of its corners asks for it. The strips that two places share
        have no such leaps and stay as they are."""
        meshes = kit.Mesh()
        x0, x1, y0, y1 = box
        for step, near, far, drop in levels:
            block = max(4., 8.*step)
            bx, by = np.meshgrid(np.arange(x0, x1, block)+.5*block, np.arange(y0, y1, block)+.5*block, indexing='ij')
            low = high = self.near(bx, by)
            for u, v in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)) if whole else ():
                d = self.near(bx+u*block, by+v*block)
                low, high = np.minimum(low, d), np.maximum(high, d)
            on = (low < far+block) & (high > near-block)
            bx, by = bx.ravel()[on], by.ravel()[on]
            n = int(round(block/step))
            c = (np.arange(n)+.5)*step-.5*block
            cx = (bx[:, None, None]+c[None, :, None]+0.*c[None, None]).ravel()
            cy = (by[:, None, None]+c[None, None, :]+0.*c[None, :, None]).ravel()
            low = high = self.near(cx, cy)
            for u, v in ((-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)) if whole and near > 0. else ():
                high = np.maximum(high, self.near(cx+u*step, cy+v*step))
            on = (low < far) & (high >= near) & (cx > x0) & (cx < x1) & (cy > y0) & (cy < y1)
            on[on] = keep(cx[on], cy[on])
            if not on.any():
                continue
            i = np.rint((cx[on]-x0)/step-.5).astype('i8')
            j = np.rint((cy[on]-y0)/step-.5).astype('i8')
            m = int(np.ceil((y1-y0)/step))+3
            corner = np.concatenate([i*m+j, (i+1)*m+j, (i+1)*m+j+1, i*m+j+1])
            ids, back = np.unique(corner, return_inverse=True)
            x, y = x0+ids//m*step, y0+ids % m*step
            look = self.form(x, y)
            z = look['z']
            dx, dy = leaning(z, back.reshape(4, -1), step)
            falls = np.hypot(dx, dy)
            if step < .5:
                z = z+rng.normal(0., .0025, len(z))
                dx, dy = dx+rng.normal(0., .025, len(z)), dy+rng.normal(0., .025, len(z))
            rim = np.bincount(back, minlength=len(ids)) < 4
            if whole and near > 0.:
                z = z-self.sag(cx[on], cy[on], low[on] < near+min(1.1*step, 3.8), back.reshape(4, -1), x, y, z, step, near)
            z = z-drop-rim*{.125: .03, .25: .05, .5: .10, 1.: .45}.get(step, .05*step)
            n = kit.unit(np.stack([-dx, -dy, np.ones_like(dx)], 1))
            tone, share, rough, kind = self.cover(x, y, falls, look)
            tone = tone*np.exp(rng.normal(0., .05, (len(x), 1)))
            a, b, c, d = back.reshape(4, -1)
            f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
            # no stretch of it is like another
            p = np.stack([x, y, 0.*x], 1)
            uv = np.stack([x+.12*noise(p, 2.3, 89)+1.8*noise(p, 31., 90), y+.12*noise(p, 2.3, 91)+1.8*noise(p, 31., 92)], 1)
            if step < 1.:
                uv = FINER*(uv+self.unrolled(x, y))
            pick = np.median(kind[f], 1).astype(int)
            if whole:
                pick = self.settled(f, pick, len(x))
            if step < .2:
                f, pick = self.ragged(meshes, f, pick, back.reshape(4, -1), (x, y, z, n, uv, tone, share, rough, kind), look, step, rng)
            at = np.stack([x, y, z], 1)
            if step < 1.:
                f, same, uv = charts.turned(at, uv, f, FINER, spots=not whole)
                at, n, tone, rough, share = (np.concatenate([v, v[same]]) for v in (at, n, tone, rough, share))
            for k, name in enumerate(('ground', 'litter', 'loam')):
                own = f[pick == k]
                if len(own):
                    q, own = np.unique(own, return_inverse=True)
                    meshes.add(at[q], n[q], uv[q], tone[q], name, own.reshape(-1, 3), rough[q],
                               share[q] if k == 0 else 0.)
        return meshes

    @staticmethod
    def settled(f, pick, corners, least=3):
        """The same kinds without the faces that lie alone among others: one triangle of
        litter in the middle of a path looks like a dropped tile."""
        there = np.stack([np.bincount(f.ravel(), np.repeat(pick == k, 3), corners) for k in range(3)], 1)
        near = there[f].sum(1)
        alone = near[np.arange(len(f)), pick]-3 < least
        return np.where(alone, near.argmax(1), pick)

    def sag(self, cx, cy, some, cells, x, y, z, step, near, parts=4):
        """How much lower the corners of a sheet have to lie where a finer one lies over it.
        In a hollow the large cell would come through that, for it goes straight from
        corner to corner."""
        out, some = np.zeros(len(x)), np.flatnonzero(some)
        if not len(some):
            return out
        t = np.linspace(0., 1., parts+1)
        u, v = (q.ravel() for q in np.meshgrid(t, t, indexing='ij'))
        a, b, c, d = (z[cells[k, some]][:, None] for k in range(4))
        # as its two triangles lie, from the first corner to the third
        flat = np.where(u >= v, a+u*(b-a)+v*(c-b), a+v*(d-a)+u*(c-d))
        own = self.form((cx[some, None]+(u-.5)*step).ravel(), (cy[some, None]+(v-.5)*step).ravel())['z'].reshape(flat.shape)
        over = np.maximum(flat-own, 0.).max(1)
        for k in range(4):
            np.maximum.at(out, cells[k, some], over)
        q = .25*step
        there = np.max([self.near(x+a, y+b) for a in (-q, q) for b in (-q, q)], 0) < near+min(1.1*step, 3.8)
        return np.where(there, 1.7*out, 0.)

    def ragged(self, meshes, f, pick, cells, whole, look, step, rng, parts=3, reach=4.6):
        """Cut the cells finer in which the turf ends, else its edge would be a
        gentle slope. Along their rim the finer corners stay on the old edges."""
        x, y, z, n, uv, tone, share, rough, kind = whole
        turf, a = look['turf'][cells], abs(look['far'][cells]).min(0)
        edge = (turf.min(0) < .80) & (turf.max(0) > .20)
        if 'shore' in look:
            edge |= look['shore'][cells].max(0) > .3
        ids = np.where(edge & (a < reach) & (kind[cells].max(0) == 0) &
                       (look['stone'][cells].max(0) < .3))[0]
        if not len(ids):
            return f, pick
        own = cells[:, ids]
        i, j = (np.rint(v[own[0]]/step).astype('i8') for v in (x, y))
        cut = np.zeros((int(np.ptp(i))+3, int(np.ptp(j))+3), bool)
        i0, j0 = i.min()-1, j.min()-1
        cut[i-i0, j-j0] = True
        u, v = (q.ravel() for q in np.meshgrid(np.arange(parts), np.arange(parts), indexing='ij'))
        corner = lambda du, dv: (((i[:, None]*parts+u+du-(i0-1)*parts) << 32)+(j[:, None]*parts+v+dv-(j0-1)*parts)).ravel()
        key, back = np.unique(np.concatenate([corner(0, 0), corner(1, 0), corner(1, 1), corner(0, 1)]), return_inverse=True)
        gi, gj = (key >> 32)+(i0-1)*parts, (key & 0xffffffff)+(j0-1)*parts
        px, py = gi*step/parts, gj*step/parts
        fine = self.form(px, py)
        pz = fine['z']+rng.normal(0., .0016, len(px))
        dx, dy = leaning(fine['z'], back.reshape(4, -1), step/parts)
        color, cover, dull, _ = self.cover(px, py, np.minimum(np.hypot(dx, dy), .3+.5*np.hypot(dx, dy)), fine)
        normal = kit.unit(np.stack([-dx, -dy, np.ones_like(dx)], 1))
        # what the coarse ground has at the same place
        ci, cj = np.floor_divide(gi, parts), np.floor_divide(gj, parts)
        fu, fv = (gi-ci*parts)/parts, (gj-cj*parts)/parts
        there = lambda p, q: cut[np.clip(p-i0, 0, cut.shape[0]-1), np.clip(q-j0, 0, cut.shape[1]-1)]
        rim = (fu == 0.) & ~(there(ci-1, cj) & there(ci, cj)) | (fv == 0.) & ~(there(ci, cj-1) & there(ci, cj))
        rim |= (fu == 0.) & (fv == 0.) & ~(there(ci-1, cj) & there(ci, cj-1) & there(ci-1, cj-1) & there(ci, cj))
        from scipy.spatial import cKDTree
        used = np.unique(own)
        tree = cKDTree(np.stack([x[used], y[used]], 1))
        lo = used[tree.query(np.stack([px-fu*step, py-fv*step], 1), workers=4)[1]]
        across = used[tree.query(np.stack([px+(fu > 0.)*(1.-fu)*step, py+(fv > 0.)*(1.-fv)*step], 1), workers=4)[1]]
        w = np.where(fu > 0., fu, fv)
        mix = lambda old, new: np.where(rim if old.ndim == 1 else rim[:, None],
                                        (old[lo].T*(1.-w)+old[across].T*w).T, new)
        p = np.stack([px, py, 0.*px], 1)
        chart = np.stack([px+.12*noise(p, 2.3, 89)+1.8*noise(p, 31., 90), py+.12*noise(p, 2.3, 91)+1.8*noise(p, 31., 92)], 1)
        chart = FINER*(chart+self.unrolled(px, py))
        color = color*np.exp(rng.normal(0., .05, (len(px), 1)))
        a, b, c, d = back.reshape(4, -1)
        at, whole = np.stack([px, py, mix(z, pz)], 1), (kit.unit(mix(n, normal)), mix(tone, color), mix(rough, dull), mix(share, cover))
        faces, same, chart = charts.turned(at, chart, np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)]), FINER)
        at, normal, color, dull, cover = (np.concatenate([v, v[same]]) for v in (at, *whole))
        meshes.add(at, normal, chart, color, 'ground', faces, dull, cover)
        keep = np.ones(cells.shape[1], bool)
        keep[ids] = False
        keep = np.concatenate([keep, keep])
        return f[keep], pick[keep]

    def horizon(self):
        """The country beyond, as far as one can see."""
        turn = np.linspace(0., 2.*np.pi, 181)
        ring = np.array([2150., 2600., 3300., 4300., 5600., 7300., 9500., 12500., 16500., 22000., 29000., 39500.])
        a, r = np.meshgrid(turn, ring, indexing='ij')
        x, y = r*np.cos(a), r*np.sin(a)
        z = self.height(x, y)-np.where(r < 2700., 9., 0.)
        e = .25*r
        dx = (self.height(x+e, y)-self.height(x-e, y))/(2*e)
        dy = (self.height(x, y+e)-self.height(x, y-e))/(2*e)
        n = kit.unit(np.stack([-dx, -dy, np.ones_like(dx)], -1))
        i, j = np.meshgrid(np.arange(len(turn)-1), np.arange(len(ring)-1), indexing='ij')
        m = len(ring)
        q = (i*m+j).ravel()
        f = np.concatenate([np.stack([q, q+m, q+m+1], 1), np.stack([q, q+m+1, q+1], 1)])
        rng = np.random.default_rng(5)
        tone = np.array([.105, .104, .050])*np.exp(rng.normal(0., .22, x.shape))[..., None]
        mesh = kit.Mesh()
        mesh.add(np.stack([x, y, z], -1), n, np.stack([x, y], -1), tone, 'ground', f, 1., 1.)
        return mesh
