"""The open chalk in the sides of the road: thin uneven beds that dip a little,
broken by many joints, each a bit in front of or behind the next one, with earth
in the hollows, flints in a row, loose pieces in the soil above and the turf that
hangs over the edge. path.FACES says where it is."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import grain  # noqa: E402
import kit  # noqa: E402
import path  # noqa: E402
import way  # noqa: E402
from weather import noise, smooth  # noqa: E402

# weathered, fresh, stained by iron, and grey
CHALK = np.array([[.56, .515, .415], [.66, .635, .565], [.50, .425, .275], [.415, .395, .345]])
STAIN, ALGAE, EARTH = np.array([.405, .370, .205]), np.array([.205, .225, .110]), np.array([.225, .165, .105])
FLINT, RIND = np.array([.105, .103, .108]), np.array([.50, .475, .42])
METRES = .82                     # what one side of the map covers
S = 5                            # sides of a piece that one can see
ROW, OUT = .1, .03               # metres between two cuts, and between two points of one


def map_():
    """The skin of broken chalk: shallow scars where chips have come off, pits,
    hair cracks and lichen. It has no direction, so that it can lie on every side
    of a piece."""
    rng = np.random.default_rng(1372)
    side = grain.SIDE
    y, x = np.meshgrid(np.arange(side)/side, np.arange(side)/side, indexing='ij')
    high, scar = np.zeros((side, side)), np.zeros((side, side))
    from scipy.spatial import cKDTree
    for count, tilt, weight in ((260, .11, 1.), (1500, .15, .45)):
        at = rng.random((count, 2))
        tree = cKDTree(at, boxsize=1.)
        warp = .010*(260/count)**.5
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
    crack = np.exp(-(grain.cloud(rng, 3, 22)/.022)**2)*np.clip(grain.cloud(rng, 2, 9), 0., 1.)
    high = high+.13*fine+.06*grit-1.1*pits-.55*crack+.45*grain.cloud(rng, 4, 24)
    step = 1000.*METRES/side
    dx = (np.roll(high, -1, 1)-np.roll(high, 1, 1))/(2.*step)
    dy = (np.roll(high, -1, 0)-np.roll(high, 1, 0))/(2.*step)
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    slow = grain.cloud(rng, 2, 9)
    tone = .60*np.exp(.055*scar+.035*fine+.045*grit+.06*slow-.55*pits-.75*crack)
    warm = .035*slow+.03*grain.cloud(rng, 8, 40)
    colour = tone[..., None]*(1.+warm[..., None]*np.array([.6, .1, -1.4]))
    lichen = np.clip(grain.cloud(rng, 20, 90)-2.1, 0., 1.)[..., None]*np.array([.42, .36, .55])
    record, row = grain.packed(colour*(1.-lichen), n, np.clip(.95-.03*fine, .8, 1.), METRES)
    return record, dict(row, layer='plaster')


if 'open_chalk' not in kit.KIND:
    kit.KIND['open_chalk'] = len(kit.KINDS)
    kit.KINDS.append('open_chalk')
grain.OWN['open_chalk'] = map_


def shells(rng, line, low, high, tone, bevel, middle=None, below=True):
    """Pieces of a bed, many at a time. line holds the six corners of each as
    seen from above, from one end behind round the front to the other end behind,
    low and high how high its underside and its upper side lie at each of them.
    middle is how far the front bulges half way up. tone gives a colour for each
    corner below and above. Without below they have no underside."""
    k = len(line)
    rows = 2 if middle is None else 3
    # each side has its own two edges, so that light falls on it as on a flat face
    a, b = line[:, :-1], line[:, 1:]
    along = b-a
    long = np.maximum(np.linalg.norm(along, axis=2), 1e-6)
    cut = np.minimum(bevel[:, None], .3*long)/long
    ends = np.stack([a+along*cut[..., None], b-along*cut[..., None]], 2)
    out = np.stack([along[..., 1], -along[..., 0]], -1)/long[..., None]
    arc = np.concatenate([np.zeros((k, 1)), np.cumsum(long, 1)], 1)
    run = np.stack([arc[:, :-1]+cut*long, arc[:, 1:]-cut*long], 2)
    mix = np.stack([cut, 1.-cut], 2)
    lo = low[:, :-1, None]*(1.-mix)+low[:, 1:, None]*mix
    hi = high[:, :-1, None]*(1.-mix)+high[:, 1:, None]*mix
    bite = np.minimum(bevel[:, None, None], .28*(hi-lo))
    lo, hi = lo+bite, hi-bite
    t = np.linspace(0., 1., rows)
    z = lo[..., None]+(hi-lo)[..., None]*t                                    # k, S, 2, rows
    place = np.repeat(ends[:, :, :, None], rows, 3)
    if middle is not None:
        place[:, :, :, 1] += out[:, :, None]*middle[..., None]
    p = np.concatenate([place, z[..., None]], -1)
    u, v = p[:, :, 1]-p[:, :, 0], p[:, :, :, -1]-p[:, :, :, 0]
    flat = kit.unit(np.cross(u.mean(2), v.mean(2)))
    normal = np.repeat(np.repeat(flat[:, :, None, None], 2, 2), rows, 3)
    if middle is not None:
        bend = np.zeros_like(normal)
        bend[..., 2] = np.array([-1., 0., 1.])*(middle/np.maximum(.5*(hi-lo), .01))[..., None]*.8
        normal = kit.unit(normal+bend)
    shift = rng.uniform(0., 9., (k, 1, 1, 1, 2))
    chart = np.stack([np.repeat(run[..., None], rows, 3), z], -1)+shift
    both = tone[:, :-1, None]*(1.-mix[..., None, None])+tone[:, 1:, None]*mix[..., None, None]   # k, S, 2, (low, high), 3
    shade = both[:, :, :, :1]*(1.-t[:, None])+both[:, :, :, 1:]*t[:, None]
    # the upper and the lower side
    middle_ = line.mean(1, keepdims=True)
    inward = kit.unit(middle_-line)
    rim = line+inward*np.minimum(1.2*bevel[:, None, None], .3*np.linalg.norm(middle_-line, axis=2, keepdims=True))
    caps, face = [], []
    for level, up, col in ((high, 1., 1), (low, -1., 0))[:2 if below else 1]:
        q = np.concatenate([rim, level[..., None]], -1)
        n = kit.unit(np.cross(q[:, -1]-q[:, 0], q[:, 2]-q[:, 0]))
        n = n*np.where(n[:, 2:]*up < 0., -1., 1.)
        ahead = kit.unit(q[:, 4]-q[:, 1])
        aside = np.cross(n, ahead)
        plan = np.stack([(q*ahead[:, None]).sum(2), (q*aside[:, None]).sum(2)], -1)+shift[:, 0, 0]
        n = np.repeat(n[:, None], q.shape[1], 1)
        side = np.stack([arc, level+up*bevel[:, None]*.8], -1)+shift[:, 0, 0]
        caps += [(q, n, side, tone[:, :, col]), (q, n, plan, tone[:, :, col])]
    m = S+1
    n_side = S*2*rows
    at = lambda j, c, r: (j*2+c)*rows+r
    for j in range(S):
        for r in range(rows-1):
            face += [(at(j, 0, r), at(j, 1, r), at(j, 1, r+1)), (at(j, 0, r), at(j, 1, r+1), at(j, 0, r+1))]
            if j < S-1:
                face += [(at(j, 1, r), at(j+1, 0, r), at(j+1, 0, r+1)), (at(j, 1, r), at(j+1, 0, r+1), at(j, 1, r+1))]
        for first, r, turn in ((n_side, rows-1, False), (n_side+2*m, 0, True))[:2 if below else 1]:
            some = [(at(j, 0, r), at(j, 1, r), first+j+1), (at(j, 0, r), first+j+1, first+j)]
            if j < S-1:
                some.append((at(j, 1, r), at(j+1, 0, r), first+j+1))
            face += [q[::-1] for q in some] if turn else some
    for first, turn in ((n_side+m, False), (n_side+3*m, True))[:2 if below else 1]:
        some = [(first+q[0], first+q[1], first+q[2]) for q in ((0, 1, 2), (0, 2, 5), (2, 3, 5), (3, 4, 5))]
        face += [q[::-1] for q in some] if turn else some
    join = lambda i, side, width: np.concatenate([side.reshape(k, -1, width)]+[c[i].reshape(k, -1, width) for c in caps], 1)
    pts, nrm, uv, rgb = join(0, p, 3), join(1, normal, 3), join(2, chart, 2), join(3, shade, 3)
    count = pts.shape[1]
    face = np.array(face)[None]+count*np.arange(k)[:, None, None]
    return pts, nrm, uv, rgb, face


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

    def beds(self):
        """The level at which each bed begins, and how thick it is."""
        rng, out, q = self.rng, [], self.foot.min()-.6
        top = self.top.max()+.4
        while q < top:
            if rng.random() < .55:
                thick = rng.uniform(.021, .052, rng.integers(2, 6))
            else:
                thick = np.array([rng.uniform(.055, .19)])
            for t in thick:
                out.append((q, t))
                q += t
        return np.array(out)

    def blocks(self):
        """The pieces of all beds: where each begins and ends, its bed, whether
        it is loose, and how it lies."""
        rng = self.rng
        dip = rng.uniform(.02, .055)*rng.choice([-1., 1.])
        self.lean = lambda s: dip*(s-self.s[0])+.10*(noise(np.stack([s, 0*s, 0*s], 1), 3.4, 701)-.5) \
            + .020*(noise(np.stack([s, 0*s, 0*s], 1), .55, 702)-.5)
        rows = []
        for i, (q, t) in enumerate(self.beds()):
            back = rng.normal(0., .021)
            s = self.s[0]+rng.uniform(0., .3)
            while s < self.s[-1]:
                long = float(np.clip(t*rng.lognormal(1.05, .5), .045, .48))
                rows.append((s, s+long, q, t, back, i))
                s += long
        r = np.array(rows)
        mid = .5*(r[:, 0]+r[:, 1])
        z = r[:, 2]+.5*r[:, 3]+self.lean(mid)
        up, below = z-self.along(self.foot, mid), self.along(self.top, mid)-z
        soil = .09+.20*noise(np.stack([mid, 0*mid, 0*mid], 1), .9, 703)
        loose = below < soil
        # Above the beds only small pieces are left in the soil.
        few = rng.random(len(r)) < .62*smooth((below-.03)/.10)
        r[loose, 1] = np.minimum(r[loose, 1], r[loose, 0]+rng.uniform(.03, .13, int(loose.sum())))
        r[loose, 3] = np.minimum(r[loose, 3], .055)
        keep = (up > -.16) & (below > .05) & (~loose | few)
        return r[keep], z[keep], up[keep], below[keep], loose[keep]

    def tones(self, bed, z, up, below, loose, s):
        """A colour for each corner of each piece, below and above."""
        rng = self.rng
        n = len(s)
        p = np.stack([s.mean(1), z, 0.*z], 1)
        # One bed is much like itself all along, so its pieces do not look laid.
        kind = np.where(rng.random(n) < .72, rng.choice(4, 4096, p=[.50, .30, .08, .12])[bed % 4096], rng.integers(4, size=n))
        base = CHALK[kind]*np.exp(rng.normal(0., .045, (n, 1)))
        stain = smooth((noise(p, 1.1, 711)*.65+noise(p, .28, 712)*.35-.50)/.13)
        base = base+(STAIN-base)*(.42*stain)[:, None]
        out = np.repeat(np.repeat(base[:, None, None], 6, 1), 2, 2)
        q = np.stack([s.ravel(), np.repeat(z, 6), np.zeros(6*n)], 1)
        run = (noise(q*[1., .16, 1.], .085, 713)*.6+noise(q*[1., .2, 1.], .4, 714)*.4).reshape(n, 6)
        wash = np.clip(smooth((run-.50)/.16)*np.exp(-below/.55)[:, None]+.75*smooth((.22-below)/.2)[:, None], 0., .85)
        wash = np.maximum(wash, .55*loose[:, None])
        out += (EARTH-out)*wash[..., None, None]*[[.8], [1.]]
        green = smooth((noise(p, .7, 715)-.36)/.25)*np.exp(-np.maximum(up, 0.)/.42)
        out += (ALGAE-out)*np.clip(.72*green, 0., 1.)[:, None, None, None]*[[1.], [.75]]
        # dust and moss lie on what looks up
        out[:, :, 1] += (np.array([.33, .285, .195])-out[:, :, 1])*(.38*noise(p, .22, 716))[:, None, None]
        return np.clip(out, .02, .8)

    def rock(self, mesh):
        rng = self.rng
        r, z, up, below, loose = self.blocks()
        n = len(r)
        s0, s1, t = r[:, 0], r[:, 1], r[:, 3]
        mid, long = .5*(s0+s1), s1-s0
        p = np.stack([mid, z, 0.*z], 1)
        gone = (noise(p, .34, 704) > .80) | (rng.random(n) < .035)
        ends = smooth(np.minimum(up+.16, below+.02)/.12)
        out = .080+r[:, 4]+.13*(noise(p, .62, 705)-.5)+.05*(noise(p, .19, 706)-.5)+rng.normal(0., .006, n)
        out = np.where(gone, .012*rng.random(n), out)-.05*loose+.03*ends
        # The front goes in and out in three straight breaks.
        e = np.empty((n, 6))
        gap = rng.uniform(.0004, .0024, (n, 2))
        e[:, 1], e[:, 4] = s0+gap[:, 0], s1-gap[:, 1]
        cuts = np.sort(rng.uniform(.14, .86, (n, 2)), 1)
        e[:, 2:4] = e[:, 1:2]+(e[:, 4]-e[:, 1])[:, None]*cuts
        e[:, 0], e[:, 5] = e[:, 1]+rng.normal(.01, .012, n), e[:, 4]-rng.normal(.01, .012, n)
        jag = np.minimum(.30*long, .045)[:, None]*rng.uniform(-.62, .5, (n, 4))+rng.normal(0., .004, (n, 4))
        # a corner has come off now and then
        chip = rng.random((n, 2)) < .34
        jag[:, 0] -= chip[:, 0]*rng.uniform(.01, .05, n)
        jag[:, 3] -= chip[:, 1]*rng.uniform(.01, .05, n)
        o = np.concatenate([np.full((n, 1), -.17), jag, np.full((n, 1), -.17)], 1)
        turn = rng.normal(0., .05, n)+loose*rng.normal(0., .5, n)+rng.normal(0., .16, n)*smooth((.5-below)/.4)
        du = e-mid[:, None]
        e, o = mid[:, None]+du*np.cos(turn)[:, None]-o*np.sin(turn)[:, None], du*np.sin(turn)[:, None]+o*np.cos(turn)[:, None]
        # Its upper side need not be level with that of its neighbours.
        sag = smooth((.5-below)/.4)
        slope = rng.normal(0., .010, (n, 2))+rng.normal(0., .11, (n, 2))*sag[:, None]+rng.normal(0., .34, (n, 2))*loose[:, None]
        tilt = slope[:, :1]*(e-mid[:, None])+slope[:, 1:]*o
        level = r[:, 2:3]+self.lean(e.ravel()).reshape(n, 6)+tilt
        wedge = rng.normal(0., .10, (n, 6))*np.minimum(t, .06)[:, None]
        low, high = level+.0008, level+t[:, None]-.0008+wedge
        front = self.wall(e.ravel(), np.repeat(z, 6)).reshape(n, 6)-out[:, None]-o
        x, y = self.plan(e, front)
        line = np.stack([x, y], -1)
        if self.side < 0:
            line, low, high, e = line[:, ::-1], low[:, ::-1], high[:, ::-1], e[:, ::-1]
        tone = self.tones(r[:, 5].astype(int), z, up, below, loose, e)
        # Nobody lies on the road, so one sees only the higher ones from below.
        thick, over = t > .05, up > 1.15
        for own, many, below_ in ((~thick & over, False, True), (~thick & ~over, False, False), (thick & over, True, True),
                                  (thick & ~over, True, False)):
            if not own.any():
                continue
            m = int(own.sum())
            bulge = rng.normal(.002, .16, (m, S, 2))*np.minimum(t[own], .09)[:, None, None] if many else None
            *corners, face = shells(rng, line[own], low[own], high[own], tone[own],
                                    rng.uniform(.0018, .0075, m)*np.clip(t[own]/.04, .5, 1.5), bulge, below_)
            mesh.add(*corners, 'open_chalk', face, .97)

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
                mesh.add(p@turn.T+[x[0], y[0], h], n@turn.T, p[:, [0, 2]]+a, tone, 'open_chalk', f, .72)

    def turf(self, mesh):
        """The edge of the turf, which holds together and hangs over."""
        s = np.arange(self.s[0]+.9, self.s[-1]-.9, .04)
        q = np.stack([s, 0*s, 0*s], 1)
        over = .015+.12*smooth((noise(q, .8, 721)-.25)/.5)+.035*(noise(q, .13, 722)-.5)
        over *= smooth((self.along(self.top-self.foot, s)-.2)/.3)
        thick = .045+.035*noise(q, .5, 723)
        edge = self.along(self.edge, s)-.05
        rows = [(.34, .004, 1.), (.15, .016, 1.), (.02, .018, 1.), (-1., .004, 1.), (-1.25, -.35, .55), (-1.05, -.8, 0.), (-.3, -1.05, 0.),
                (.10, -1.3, 0.)]
        p, cover = [], []
        for far, drop, green in rows:
            f = edge+(far if far > 0. else far*over)
            x, y = self.plan(s, f)
            back = edge+np.maximum(far, .06)
            bx, by = self.plan(s, back)
            z = self.land.height(bx, by)+(drop if drop > 0. else drop*thick)
            p.append(np.stack([x, y, z], 1))
            cover.append(np.full(len(s), green))
        p, cover = np.stack(p, 1), np.stack(cover, 1)
        p[:, 1:, 2] += .010*(noise(p[:, 1:].reshape(-1, 3), .11, 724)-.5).reshape(len(s), -1)
        n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))*self.side
        far = np.concatenate([0.*s[:, None], np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), 1)], 1)
        tone, _, _, _ = self.land.cover(*p[:, 0, :2].T)
        tone = tone[:, None]*cover[..., None]+EARTH*.62*(1.-cover[..., None])
        m = len(rows)
        i, j = np.meshgrid(np.arange(len(s)-1), np.arange(m-1), indexing='ij')
        a = (i*m+j).ravel()
        f = np.concatenate([np.stack([a, a+1, a+m+1], 1), np.stack([a, a+m+1, a+m], 1)])
        if self.side < 0:
            f = f[:, ::-1]
        chart = np.stack([np.repeat(s[:, None], m, 1), far], -1)*2.3
        mesh.add(p, kit.unit(n), chart, tone, 'ground', f, .95, cover)

    def fringe(self):
        """Where grass hangs down from the edge: place, turn, scale, slope."""
        s = np.arange(self.s[0]+1., self.s[-1]-1., .17)
        s = s+self.rng.uniform(-.07, .07, len(s))
        s = s[self.along(self.top-self.foot, s) > .25]
        s = s[noise(np.stack([s, 0*s, 0*s], 1), 1.3, 725) > .24]
        q = np.stack([s, 0*s, 0*s], 1)
        over = .015+.12*smooth((noise(q, .8, 721)-.25)/.5)
        x, y = self.plan(s, self.along(self.edge, s)-.05-over+.03)
        bx, by = self.plan(s, self.along(self.edge, s)+.01)
        _, d = way.ROAD.at(s)
        # its local x runs along the road, its y away from it
        turn = np.arctan2(d[:, 1], d[:, 0])+(0. if self.side > 0 else np.pi)
        return np.stack([x, y, self.land.height(bx, by)-.004, turn, self.rng.uniform(.7, 1.25, len(s)), 0.*s, 0.*s], 1)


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
