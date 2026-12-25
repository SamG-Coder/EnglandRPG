"""The open chalk in the sides of the road: a bank of pale earth in which frost
has left lenses of broken chalk, one above the other as its beds were, single
pieces between them, flints in a row and the torn turf over it. path.FACES says where it is."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import Voronoi, cKDTree

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import charts  # noqa: E402
import grain  # noqa: E402
import kit  # noqa: E402
import path  # noqa: E402
import way  # noqa: E402
from weather import noise, smooth  # noqa: E402

# clean, weathered, and with earth in its pores
CHALK = np.array([[.665, .655, .615], [.505, .495, .455], [.460, .425, .350]])
ALGAE, EARTH = np.array([.235, .250, .165]), np.array([.215, .162, .108])
FLINT, RIND = np.array([.105, .103, .108]), np.array([.50, .475, .42])
METRES = .82                     # what one side of the map covers
ROW, OUT = .1, .03               # metres between two cuts, and between two points of one


def map_():
    """The skin of broken chalk: shallow scars where chips have come off, pits
    and lichen. It has no direction, so that it can lie on every side
    of a piece."""
    rng = np.random.default_rng(1372)
    side = grain.SIDE
    y, x = np.meshgrid(np.arange(side)/side, np.arange(side)/side, indexing='ij')
    high, scar = np.zeros((side, side)), np.zeros((side, side))
    for count, tilt, weight in ((420, .10, 1.), (2600, .13, .45)):
        at = rng.random((count, 2))
        tree = cKDTree(at, boxsize=1.)
        warp = .0035*(420/count)**.5
        q = np.stack([x+warp*grain.cloud(rng, 6, 60), y+warp*grain.cloud(rng, 6, 60)], -1) % 1.
        d, i = tree.query(q.reshape(-1, 2), k=2, workers=4)
        i, d = i.reshape(side, side, 2), d.reshape(side, side, 2)
        away = (q-at[i[..., 0]]+.5) % 1.-.5
        lean = rng.normal(0., tilt, (count, 2))[i[..., 0]]
        level = rng.normal(0., .9, count)[i[..., 0]]
        edge = np.clip((d[..., 1]-d[..., 0])*side/7., 0., 1.)
        high += weight*(1000.*METRES*(away*lean).sum(-1)*edge+level*edge*.55)
        scar += weight*rng.normal(0., 1., count)[i[..., 0]]
    fine, grit = grain.cloud(rng, 40, 190), grain.cloud(rng, 180, 500)
    pits = np.clip(grain.cloud(rng, 50, 150)-1.9, 0., 1.)
    high = high+.13*fine+.06*grit-1.1*pits+.45*grain.cloud(rng, 4, 24)
    step = 1000.*METRES/side
    dx = (np.roll(high, -1, 1)-np.roll(high, 1, 1))/(2.*step)
    dy = (np.roll(high, -1, 0)-np.roll(high, 1, 0))/(2.*step)
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    slow = grain.cloud(rng, 2, 9)
    tone = .60*np.exp(.055*scar+.035*fine+.045*grit+.06*slow-.55*pits)
    warm = .018*slow+.016*grain.cloud(rng, 8, 40)
    colour = tone[..., None]*(1.+warm[..., None]*np.array([.6, .1, -1.4]))
    lichen = np.clip(grain.cloud(rng, 20, 90)-2.1, 0., 1.)[..., None]*np.array([.42, .36, .55])
    record, row = grain.packed(colour*(1.-lichen), n, np.clip(.95-.03*fine, .8, 1.), METRES)
    return record, dict(row, layer='plaster')


if 'open-chalk' not in kit.KIND:
    kit.KIND['open-chalk'] = len(kit.KINDS)
    kit.KINDS.append('open-chalk')
grain.OWN['open-chalk'] = map_


class Face:
    """One open side. Everything on it is worked out in metres along the road,
    metres from its middle, and height."""

    def __init__(self, land, k):
        self.land, self.k = land, k
        a, b, side, most, _ = path.FACES[k]
        self.side, self.rng = side, np.random.default_rng([1368, 88, k])
        self.s = np.arange(a-1.2, b+1.2, ROW)
        self.far = np.arange(.4, 7., OUT)
        x, y = self.plan(self.s[:, None], self.far[None])
        look = land.form(x.ravel(), y.ravel())
        z, rock = look['z'].reshape(x.shape), look['rock'].reshape(x.shape) > .5
        z = ndimage.gaussian_filter(z, (1.4, .8), mode='nearest')
        n = len(self.far)
        some = rock.any(1)
        first = np.where(some, rock.argmax(1), 0)
        last = np.where(some, n-1-rock[:, ::-1].argmax(1), 0)
        row = np.arange(len(self.s))
        even = lambda v, wide: ndimage.gaussian_filter1d(np.interp(row, row[some], v[some]), wide, mode='nearest')
        self.foot, self.top = even(z[row, first], 2.5), even(z[row, last], 2.5)
        self.edge = even(self.far[last], 2.5)
        self.top -= (self.top-self.foot)*(1.-smooth(ndimage.gaussian_filter1d(some.astype(float), 4.)*1.6-.3))
        # how far from the road the ground is at each height
        self.rise = np.arange(-.3, most+1.2, .03)
        table = np.empty((len(row), len(self.rise)))
        for i in row:
            i0, i1 = (first[i], last[i]+2) if some[i] else (n//2, n//2+2)
            up = np.maximum.accumulate(z[i, i0:i1])+1e-5*np.arange(i1-i0)
            table[i] = np.interp(self.foot[i]+self.rise, up, self.far[i0:i1])
        for i in np.where(~some)[0]:
            table[i] = table[row[some][np.argmin(abs(row[some]-i))]]
        self.table = ndimage.gaussian_filter(table, (1.6, 1.2), mode='nearest')

    def plan(self, s, far):
        """East and north of a place beside the road."""
        s, far = np.broadcast_arrays(s, far)
        p, d = way.ROAD.at(s.ravel())
        far = self.side*far.ravel()
        return (p[:, 0]-far*d[:, 1]).reshape(s.shape), (p[:, 1]+far*d[:, 0]).reshape(s.shape)

    def along(self, v, s):
        return np.interp(s, self.s, v)

    def wall(self, s, z):
        """Metres from the middle of the road to the ground at this height."""
        rise = z-self.along(self.foot, s)
        return ndimage.map_coordinates(self.table, [(s-self.s[0])/ROW, (rise-self.rise[0])/.03], order=1, mode='nearest')

    def seeds(self):
        """Where the pieces are, as metres along the road and height. They lie in
        beds, but no joint goes far, since each is shifted in its bed."""
        rng = self.rng
        dip = rng.uniform(.02, .055)*rng.choice([-1., 1.])
        self.lean = lambda s: dip*(s-self.s[0])+.10*(noise(np.stack([s, 0*s, 0*s], 1), 3.4, 701)-.5) \
            + .035*(noise(np.stack([s, 0*s, 0*s], 1), .55, 702)-.5)
        rows, q, top = [], self.foot.min()-.6, self.top.max()+.4
        while q < top:
            t = rng.uniform(.018, .036) if rng.random() < .62 else rng.uniform(.038, .070)
            s = self.s[0]+rng.uniform(0., .3)
            while s < self.s[-1]:
                long = float(np.clip(t*rng.lognormal(.50, .45), .024, .13))
                rows.append((s+long*rng.uniform(.3, .7), q+t*(.5+rng.normal(0., .20)), t))
                s += long
            q += t
        p = np.array(rows)
        z = p[:, 1]+self.lean(p[:, 0])
        near = (z > self.along(self.foot, p[:, 0])-.3) & (z < self.along(self.top, p[:, 0])+.2)
        p, z = p[near], z[near]
        # Fields in which it has fallen to small stuff.
        at = np.stack([p[:, 0], 1.5*z, 0.*z], 1)
        broken = .7*noise(at, .85, 741)+.3*noise(at, .24, 742) > .53
        split = broken & (p[:, 2] > .030)
        more = [p[~split, :2]]
        for _ in range(3):
            more.append(p[split, :2]+rng.normal(0., .44, (int(split.sum()), 2))*p[split, 2:]*[1.25, .8])
        size = np.concatenate([broken[~split], np.ones(3*int(split.sum()), bool)])
        return np.concatenate(more), size

    def rock(self, mesh):
        rng = self.rng
        seeds, small = self.seeds()
        cells = Voronoi(seeds)
        edges = [cells.regions[r] for r in cells.point_region]
        count = np.array([0 if -1 in e else len(e) for e in edges])
        z = seeds[:, 1]+self.lean(seeds[:, 0])
        s = seeds[:, 0]
        up, below = z-self.along(self.foot, s), self.along(self.top, s)-z
        p = np.stack([s, z, 0.*z], 1)
        soil = .10+.24*noise(p*[1., 0., 0.], .9, 703)
        loose = below < soil
        gone = (noise(p, .30, 704) > .79) | (rng.random(len(s)) < .03) | loose & (rng.random(len(s)) < .35+.6*smooth((.10-below)/.10))
        # Pieces stand out and back together, by the joints that go through many of them.
        block = np.floor(s/.23+.9*noise(p, .5, 743)+.35*z)*7.+np.floor(z/.16+.8*noise(p, .4, 744))
        shift = np.modf(abs(np.sin(block*127.1+self.k)*43758.5))[0]
        out = -.010+.022*noise(p, .58, 705)+.018*shift+.030*rng.random(len(s))**1.6
        lean = rng.normal(0., .26, (len(s), 2))
        # What is left of the beds: long thin lenses, denser in their middle.
        q = np.stack([s, 0*s, 0*s], 1)
        bed = noise(np.stack([s*.62, 9.*(z-self.lean(s)), 0.*s], 1), 1., 745)*.72+noise(p, .13, 746)*.28
        dense = smooth((bed-.50)/.16)*(1.-.55*smooth((noise(q, 2.2, 747)-.55)/.2))
        gone |= rng.random(len(s)) > .10+.78*dense
        keep = (count > 2) & (up > -.07) & (below > .03) & ~gone & (s > self.s[0]+.2) & (s < self.s[-1]-.2)
        for k in range(3, count.max()+1):
            for few in (False, True):
                own = np.where(keep & (count == k) & (small == few))[0]
                if len(own):
                    self.pieces(mesh, cells.vertices[np.array([edges[i] for i in own])], own, z, up, below, few, loose, out, lean)

    def pieces(self, mesh, line, own, z, up, below, small, loose, out, lean):
        """Pieces with the same number of sides: a front that is a bit tilted,
        worn at its rim, and sides that go back into the earth. On small ones the
        front itself is round."""
        rng = self.rng
        n, k = line.shape[:2]
        c = line.mean(1, keepdims=True)
        line = np.where((abs(line-c) > .2).any(2, keepdims=True), c+np.clip(line-c, -.2, .2), line)
        turn = np.arctan2(line[..., 1]-c[..., 1], line[..., 0]-c[..., 0])
        line = np.take_along_axis(line, np.argsort(turn, 1)[..., None], 1)
        d = line-c
        r = np.maximum(np.linalg.norm(d, axis=2, keepdims=True), 1e-5)
        shrunk = rng.uniform(.62, 1., n)[:, None, None]
        rim = d*shrunk*(1.-np.minimum(rng.uniform(-.0006, .0016, (n, k, 1)).clip(0.)/r, .3))
        worn = rng.uniform(.14, .42, (n, 1, 1))*rng.uniform(.6, 1.4, (n, k, 1))*r*shrunk
        inner = rim*(1.-worn/r)
        front = lambda q, back: out[own][:, None]+(q*lean[own][:, None]).sum(2)-back
        rings = [(inner, front(inner, 0.)), (rim, front(rim, .62*worn[..., 0])), (rim*.96, np.full((n, k), -.030))]
        if small:
            rings = rings[1:]
        p = []
        for q, o in rings:
            s, h = c[..., 0]+q[..., 0], c[..., 1]+q[..., 1]
            h = h+self.lean(s.ravel()).reshape(n, k)
            x, y = self.plan(s, self.wall(s.ravel(), h.ravel()).reshape(n, k)-o)
            p.append(np.stack([x, y, h], -1))
        p = np.stack(p, 1)
        after = np.roll(p[:, 0], -1, 1)
        face = kit.unit(np.cross(p[:, 0]-p[:, 0].mean(1, keepdims=True), after-p[:, 0].mean(1, keepdims=True)).sum(1))
        x, y = self.plan(np.repeat(c[:, 0, 0], 2), np.tile([1., 0.], n))
        toward = np.stack([x[1::2]-x[::2], y[1::2]-y[::2], np.full(n, .2)], 1)
        flip = (face*toward).sum(1) < 0.
        face[flip] *= -1.
        side = p[:, -2]-p[:, -2].mean(1, keepdims=True)
        side = kit.unit(side-(side*face[:, None]).sum(2, keepdims=True)*face[:, None])
        f0 = np.repeat(face[:, None], k, 1)
        normal = np.stack([kit.unit(f0+.12*side), kit.unit(f0+(.45 if small else .95)*side), kit.unit(side+.25*f0)][small:], 1)
        i = np.arange(k)
        j = (i+1) % k
        f = np.concatenate([np.stack([0*i[2:], i[1:-1], i[2:]], 1)]+[np.concatenate([
            np.stack([a+i, a+k+i, a+k+j], 1), np.stack([a+i, a+k+j, a+j], 1)]) for a in range(0, k*(len(rings)-1), k)])
        f = np.repeat(f[None], n, 0)
        # whichever way round they have come, their fronts look at the road
        wind = np.cross(p[:, 0, 1]-p[:, 0, 0], p[:, 0, 2]-p[:, 0, 0])
        turned = (wind*face).sum(1) < 0.
        f[turned] = f[turned][..., ::-1]
        f = (f+len(rings)*k*np.arange(n)[:, None, None]).reshape(-1, 3)
        # Its map lies on it from in front, turned another way on each, and goes on over the rim.
        a = rng.uniform(0., 2.*np.pi, n)
        spin = np.stack([np.stack([np.cos(a), np.sin(a)], 1), np.stack([-np.sin(a), np.cos(a)], 1)], 1)
        u = kit.unit(np.cross([0., 0., 1.], face))
        axes = np.stack([u, np.cross(face, u)], 2)
        chart = (p-p[:, :1].mean(2, keepdims=True))@axes[:, None]
        chart[:, -1] = chart[:, -2]+kit.unit(chart[:, -2])*np.linalg.norm(p[:, -1]-p[:, -2], axis=2, keepdims=True)
        chart = chart@spin[:, None]+rng.uniform(0., 9., (n, 1, 1, 2))
        tone = self.tones(p, normal, own, up, below, small, loose)
        p, normal, tone = (v.reshape(-1, 3) for v in (p, normal, tone))
        f, same, chart = charts.turned(p, chart.reshape(-1, 2), f, 1.)
        mesh.add(*(np.concatenate([v, v[same]]) for v in (p, normal)), chart, np.concatenate([tone, tone[same]]), 'open-chalk', f, .97)

    def tones(self, p, normal, own, up, below, small, loose):
        """A colour for each corner of each piece."""
        rng = self.rng
        n, m, k = p.shape[:3]
        q = p.reshape(-1, 3)
        # One field of it is much like itself, so its pieces do not look laid.
        worn = np.clip(.30+1.3*(noise(q, .75, 711)-.45)+.5*(noise(q, .16, 712)-.5), 0., 1.).reshape(n, m, k)+rng.uniform(-.16, .16, (n, 1, 1))
        out = CHALK[0]+(CHALK[1]-CHALK[0])*np.clip(worn, 0., 1.)[..., None]
        out = out*np.exp(rng.normal(0., .05, (n, 1, 1, 1)))
        out += (CHALK[2]-out)*(.55*smooth((noise(q, 1.2, 716)-.52)/.2)).reshape(n, m, k)[..., None]
        # Earth has run down from above, and lies on what looks up.
        run = noise(q*[1., 1., .16], .085, 713)*.55+noise(q*[1., 1., .2], .4, 714)*.45
        wash = (smooth((run-.47)/.16).reshape(n, m, k)*(.18+.75*np.exp(-below[own]/.5))[:, None, None]
                + .7*smooth((.22-below[own])/.2)[:, None, None]+.35*np.clip(normal[..., 2]-.35, 0., 1.)+.22*small)
        wash = np.maximum(wash, .5*loose[own][:, None, None])
        wash[:, -2] += .14
        wash[:, -1] = 1.
        out += (EARTH*[1., 1., 1.]-out)*np.clip(wash, 0., np.array([[.82], [.86], [1.]])[small:])[..., None]
        out[:, -1] *= .55
        green = (smooth((noise(q, .7, 715)-.40)/.25)).reshape(n, m, k)*np.exp(-np.maximum(up[own], 0.)/.36)[:, None, None]
        out += (ALGAE-out)*np.clip(.60*green, 0., 1.)[..., None]*np.array([[[1.]], [[1.]], [[.3]]])[small:]
        return np.clip(out, .02, .8)

    def flints(self, mesh):
        """Nodules in one or two rows, where the sea floor once was."""
        rng = self.rng
        for row in range(rng.integers(1, 3)):
            q = rng.uniform(.30, .75)*(self.top-self.foot).max()+np.median(self.foot)
            s = self.s[0]+1.5+np.cumsum(rng.gamma(1.6, .30, 60))
            s = s[s < self.s[-1]-1.5]
            z = q+self.lean(s)+rng.normal(0., .012, len(s))
            on = (z > self.along(self.foot, s)+.05) & (z < self.along(self.top, s)-.22)
            for a, h in zip(s[on], z[on]):
                size = np.array([rng.uniform(.022, .062), rng.uniform(.022, .045), rng.uniform(.014, .030)])
                v, f = LUMP
                p = v*(1.+.30*(noise(v+rng.uniform(0., 50.), .62, 707)-.5)+.22*(noise(v+9., .27, 708)-.5))[:, None]*size
                n = kit.unit(v/size)
                x, y = self.plan(np.array([a]), self.wall(np.array([a]), np.array([h]))-.105)
                _, d = way.ROAD.at(np.array([a]))
                turn = np.array([[d[0, 0], -d[0, 1], 0.], [d[0, 1], d[0, 0], 0.], [0., 0., 1.]])
                rind = smooth((noise(v+a, .5, 709)-.38)/.12)[:, None]
                tone = FLINT*(1.-rind)+RIND*rind
                mesh.add(p@turn.T+[x[0], y[0], h], n@turn.T, p[:, [0, 2]]+a, tone, 'open-chalk', f, .72)

    def torn(self, s):
        """How far the turf hangs over the face, and how far it has sagged. Its
        edge is torn, and here and there a piece of it has come off."""
        q = np.stack([s, 0*s, 0*s], 1)
        over = .012+.050*noise(q, .7, 721)+.040*(noise(q, .16, 722)-.5)+.030*(noise(q, .05, 726)-.5)
        lost = smooth((noise(q, .42, 727)-.56)/.26)*(.05+.09*noise(q, .10, 728))
        sag = .075*smooth((noise(q, 1.1, 729)-.52)/.12)
        return over-lost, sag*(1.-smooth(lost/.03))

    def turf(self, mesh):
        """The torn edge of the turf, the dark soil with its roots below it, and
        how that goes down into the first broken chalk."""
        s = np.arange(self.s[0]+.9, self.s[-1]-.9, .028)
        q = np.stack([s, 0*s, 0*s], 1)
        low = smooth((self.along(self.top-self.foot, s)-.12)/.3)
        over, sag = self.torn(s)
        over, sag = over*low, sag*low
        thick = (.045+.055*noise(q, .5, 723)+.02*(noise(q, .09, 730)-.5))*np.maximum(low, .2)
        edge = self.along(self.edge, s)-.05
        ground = self.land.height(*self.plan(s, edge+.06))
        # metres behind the edge, below the turf, and how much of it is green
        rows = [(edge+.34, .004, 1.), (edge+.17, .012-.2*sag, 1.), (edge+.05-.5*over, .014-.7*sag, 1.), (edge-over+.008, .006-sag, .95),
                (edge-over, -.012-sag, .5), (edge-over+.012, -.45*thick-sag, .06), (edge-over+.020, -thick-sag, 0.)]
        p, cover = [], []
        for far, rise, green in rows:
            x, y = self.plan(s, far)
            z = self.land.height(*self.plan(s, np.maximum(far, edge+.06)))+rise
            p.append(np.stack([x, y, z], 1))
            cover.append(np.full(len(s), green))
        # The soil below leans back on the face and ends within the chalk.
        for down, out in ((.025, .042), (.055, .046), (.09, .044), (.125, .040), (.165, .030), (.21, .018), (.26, 0.), (.34, -.05)):
            z = np.minimum(ground-thick-sag-down*low, p[-1][:, 2]-.004)
            x, y = self.plan(s, np.minimum(self.wall(s, z)-out*low, edge+.03))
            p.append(np.stack([x, y, z], 1))
            cover.append(np.zeros(len(s)))
        p, cover = np.stack(p, 1), np.stack(cover, 1)
        m = p.shape[1]
        d = way.ROAD.at(s)[1]
        aside = np.stack([-d[:, 1], d[:, 0], 0.*s], 1)*self.side
        crumbs = noise(p[:, 5:].reshape(-1, 3), .055, 724)+.6*noise(p[:, 5:].reshape(-1, 3), .021, 725)-.8
        p[:, 5:] -= (.026*crumbs.reshape(len(s), -1, 1)*low[:, None, None])*aside[:, None]
        n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))*self.side
        far = np.concatenate([0.*s[:, None], np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), 1)], 1)
        tone, _, _, _ = self.land.cover(*p[:, 0, :2].T)
        dark = np.array([.118, .084, .054])*np.exp(.7*(noise(p.reshape(-1, 3), .10, 731)-.5)).reshape(len(s), m, 1)
        lower = smooth((np.arange(m)-6.)/5.)[None, :, None]
        dark = dark+(EARTH*[1.05, 1.05, 1.1]-dark)*lower
        tone = tone[:, None]*cover[..., None]+dark*(1.-cover[..., None])
        i, j = np.meshgrid(np.arange(len(s)-1), np.arange(m-1), indexing='ij')
        a = (i*m+j).ravel()
        f = np.concatenate([np.stack([a, a+1, a+m+1], 1), np.stack([a, a+m+1, a+m], 1)])
        if self.side < 0:
            f = f[:, ::-1]
        chart = np.stack([np.repeat(s[:, None], m, 1), far], -1)*2.3
        mesh.add(p, kit.unit(n), chart, tone, 'ground', f, .95, cover)

    def fringe(self):
        """Where grass hangs down from the edge: place, turn, scale, slope."""
        s = np.arange(self.s[0]+1., self.s[-1]-1., .085)
        s = s+self.rng.uniform(-.04, .04, len(s))
        s = s[self.along(self.top-self.foot, s) > .2]
        s = s[noise(np.stack([s, 0*s, 0*s], 1), .5, 725) > .22]
        over, sag = self.torn(s)
        edge = self.along(self.edge, s)-.05
        x, y = self.plan(s, edge-over+.022)
        bx, by = self.plan(s, edge+.06)
        _, d = way.ROAD.at(s)
        # its local x runs along the road, its y away from it
        turn = np.arctan2(d[:, 1], d[:, 0])+(0. if self.side > 0 else np.pi)
        return np.stack([x, y, self.land.height(bx, by)+.002-sag, turn, self.rng.uniform(.65, 1.25, len(s)), 0.*s, 0.*s], 1)


def _lump():
    """A round body with 162 corners."""
    import trimesh
    b = trimesh.creation.icosphere(subdivisions=2, radius=1.)
    return np.asarray(b.vertices), np.asarray(b.faces)


LUMP = _lump()


def make(land, k):
    face, mesh = Face(land, k), kit.Mesh()
    face.rock(mesh)
    face.flints(mesh)
    face.turf(mesh)
    return mesh, face.fringe()
