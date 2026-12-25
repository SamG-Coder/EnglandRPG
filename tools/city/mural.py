"""Paint on plaster: red and yellow earth, lime white and charcoal.

A Wall knows how the plaster swells and how its chart lies on it, from the
mesh of the building. A Mural draws on it in metres, right and up from the
lower left of the wall as one stands before it, as thin sheets just in front
of the plaster. That costs a few corners and no map, and it serves for lines
and patterns that are seen from afar. Scenes that one goes up to are painted
into a chart instead, see fresco.py. Paint is worn: it has flaked off in
spots, has faded in clouds and has suffered from damp near the floor."""
import numpy as np
from PIL import Image, ImageDraw

from kit import unit
from weather import noise, smooth

RED, YELLOW = np.array([.285, .078, .042]), np.array([.500, .300, .085])
WHITE, BLACK = np.array([.780, .735, .635]), np.array([.045, .038, .034])
GREY, GREEN = np.array([.215, .205, .190]), np.array([.180, .195, .105])
PLASTER = np.array([.710, .652, .539])  # as limewashed in the village
LIFT = .0016                     # of the paint before the plaster


class Wall:
    """The side of a wall that one sees, as heights over a plane.

    origin is its lower left corner, along runs to the right and normal comes
    towards who looks at it. Only what lies within reach of the plane counts.
    looks has for every corner its normal, its place in the chart in metres of
    it, and the tint over that."""

    def __init__(self, corners, faces, origin, along, normal, size, reach=.16, step=.02, looks=None):
        self.origin, self.along, self.normal = (np.asarray(v, float) for v in (origin, along, normal))
        self.up = np.cross(self.normal, self.along)
        self.size, self.step = size, step
        t = self.flat(corners)[faces]
        flat = np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0])
        # a face that lies over the seam of a round wall seems to go all round
        ok = (abs(t[..., 2]) < reach).all(1) & (np.ptp(t[..., 0], axis=1) < 3.) & (t[..., 0].max(1) > 0.) & (t[..., 0].min(1) < size[0])
        ok &= (t[..., 1].max(1) > 0.) & (t[..., 1].min(1) < size[1]) & (abs(flat[:, 2]) > .5*np.linalg.norm(flat, axis=1))
        self.corners, self.faces, self.looks = np.asarray(corners, float), np.asarray(faces)[ok], looks
        self.chart, self.tint = None, np.ones(3)
        if looks is not None:
            ids = np.unique(self.faces)
            flat = np.concatenate([self.flat(self.corners[ids])[:, :2], np.ones((len(ids), 1))], 1)
            fit = np.linalg.lstsq(flat, looks[ids, 3:5], rcond=None)[0]
            # a curved wall can have its chart in pieces
            if abs(flat@fit-looks[ids, 3:5]).max() < .01:
                self.chart = fit
            self.tint = np.median(looks[ids, 5:8], 0)
        n, m = int(size[0]/step)+1, int(size[1]/step)+1
        self.high = np.full((n, m), -np.inf)
        for a in t[ok]:
            lo = np.maximum(np.ceil(a[:, :2].min(0)/step).astype(int), 0)
            hi = np.minimum(np.floor(a[:, :2].max(0)/step).astype(int), [n-1, m-1])
            if (hi < lo).any():
                continue
            x, y = np.meshgrid(np.arange(lo[0], hi[0]+1)*step, np.arange(lo[1], hi[1]+1)*step, indexing='ij')
            e, f = a[1]-a[0], a[2]-a[0]
            area = e[0]*f[1]-e[1]*f[0]
            u = ((x-a[0, 0])*f[1]-(y-a[0, 1])*f[0])/area
            v = (e[0]*(y-a[0, 1])-e[1]*(x-a[0, 0]))/area
            on = (u >= -1e-6) & (v >= -1e-6) & (u+v <= 1.+1e-6)
            part = self.high[lo[0]:hi[0]+1, lo[1]:hi[1]+1]
            z = a[0, 2]+u*e[2]+v*f[2]
            part[on] = np.maximum(part[on], z[on])
        self.solid = np.isfinite(self.high)

    def _at(self, p):
        i = np.clip(np.asarray(p, float)/self.step, 0., np.array(self.high.shape)-1.001)
        c = i.astype(int)
        return c[..., 0], c[..., 1], i-c

    def there(self, p):
        """Whether there is plaster at a point and close round it."""
        i, j, _ = self._at(p)
        ok = self.solid[i, j] & self.solid[i+1, j] & self.solid[i, j+1] & self.solid[i+1, j+1]
        p = np.asarray(p, float)
        return ok & (p >= 0.).all(-1) & (p <= np.array(self.size)).all(-1)

    def point(self, p, lift=LIFT):
        """Places in the building for points of the wall."""
        i, j, f = self._at(p)
        h = np.where(self.solid, self.high, 0.)
        u, v = f[..., 0], f[..., 1]
        z = (h[i, j]*(1.-u)+h[i+1, j]*u)*(1.-v)+(h[i, j+1]*(1.-u)+h[i+1, j+1]*u)*v
        p = np.asarray(p, float)
        return self.set(p, z+lift)

    def set(self, p, z):
        return self.origin+p[..., :1]*self.along+p[..., 1:2]*self.up+z[..., None]*self.normal

    def facing(self, p):
        return np.broadcast_to(self.normal, p.shape[:-1]+(3,))

    def metres(self, p):
        """Where points of the wall lie in the chart of its plaster."""
        if self.chart is None:
            return p
        return np.concatenate([p, np.ones(p.shape[:-1]+(1,))], -1)@self.chart

    def slopes(self, xy):
        """Slopes along the axes of the chart, turned along the wall and up."""
        if self.chart is None:
            return xy
        way = np.linalg.inv(self.chart[:2].T)
        a = unit(way[:, 0])
        b = np.array([-a[1], a[0]])
        b = b*np.sign(b@way[:, 1])
        return xy[..., :1]*a+xy[..., 1:2]*b

    def faces_within(self, lo, hi):
        """The faces of the wall between two points of it, cut along the
        borders: corners, their normals and the faces."""
        rows = np.concatenate([self.corners, self.looks[:, :3]], 1)[self.faces]
        done = []
        for t in rows:
            for axis, border, way in ((0, lo[0], 1.), (0, hi[0], -1.), (1, lo[1], 1.), (1, hi[1], -1.)):
                if not len(t):
                    break
                d = way*(self.flat(t[:, :3])[:, axis]-border)
                out = []
                for k in range(len(t)):
                    j = (k+1) % len(t)
                    if d[k] >= 0.:
                        out.append(t[k])
                    if (d[k] >= 0.) != (d[j] >= 0.):
                        out.append(t[k]+(t[j]-t[k])*d[k]/(d[k]-d[j]))
                t = np.array(out).reshape(-1, 6)
            done += [t[[0, k, k+1]] for k in range(1, len(t)-1)]
        q, back = np.unique(np.round(np.concatenate(done), 5), axis=0, return_inverse=True)
        f = back.reshape(-1, 3)
        f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]
        return q[:, :3], unit(q[:, 3:]), f

    def flat(self, corners):
        """Along the wall, up and out of it."""
        d = np.asarray(corners, float)-self.origin
        return np.stack([d@self.along, d@self.up, d@self.normal], 1)


class Round(Wall):
    """The inside of a round wall about an upright axis. Its length runs from
    the angle where it begins against the clock."""

    def __init__(self, corners, faces, middle, radius, start, size, **how):
        self.radius, self.start = radius, start
        super().__init__(corners, faces, middle, (1., 0., 0.), (0., -1., 0.), size, **how)

    def flat(self, corners):
        d = np.asarray(corners, float)-self.origin
        a = self.start-np.arctan2(d[:, 1], d[:, 0])
        return np.stack([np.mod(a+np.pi, 2*np.pi)-np.pi, d[:, 2]/self.radius, 1.-np.hypot(d[:, 0], d[:, 1])/self.radius], 1)*self.radius

    def set(self, p, z):
        a, r = self.start-p[..., 0]/self.radius, self.radius-z
        return self.origin+np.stack([r*np.cos(a), r*np.sin(a), p[..., 1]], -1)

    def facing(self, p):
        a = self.start-p[..., 0]/self.radius
        return np.stack([-np.cos(a), -np.sin(a), 0.*a], -1)


# the corners of a cell and the middles of its sides, for the sixteen ways in
# which a border can cross it, as fans: 0 to 3 are corners, 4 to 7 sides
_FANS = {0: [], 1: [[0, 4, 7]], 2: [[4, 1, 5]], 3: [[0, 1, 5, 7]], 4: [[5, 2, 6]], 5: [[0, 4, 7], [5, 2, 6]], 6: [[4, 1, 2, 6]],
         7: [[0, 1, 2, 6, 7]], 8: [[7, 6, 3]], 9: [[0, 4, 6, 3]], 10: [[4, 1, 5], [7, 6, 3]], 11: [[0, 1, 5, 6, 3]],
         12: [[7, 5, 2, 3]], 13: [[0, 4, 5, 2, 3]], 14: [[4, 1, 2, 3, 7]], 15: [[0, 1, 2, 3]]}


def outline(field, most=8):
    """Where a field of points is above one half, as triangles in units of its
    grid. Whole cells are gathered into squares of up to most cells."""
    f = np.asarray(field, float)
    n, m = f.shape
    c = np.stack([f[:-1, :-1], f[1:, :-1], f[1:, 1:], f[:-1, 1:]], -1)
    case = ((c > .5)*[1, 2, 4, 8]).sum(-1)
    full = case == 15
    out = []
    size = most
    while size > 1:
        a, b = (n-1)//size*size, (m-1)//size*size
        block = full[:a, :b].reshape(a//size, size, b//size, size).all((1, 3))
        i, j = np.where(block)
        q = np.stack([i, j], 1)*size
        if len(q):
            corner = np.array([[0, 0], [size, 0], [size, size], [0, size]])
            p = q[:, None]+corner
            out.append(np.concatenate([p[:, [0, 1, 2]], p[:, [0, 2, 3]]]).astype(float))
            fill = np.repeat(np.repeat(block, size, 0), size, 1)
            full[:a, :b] &= ~fill
            case[:a, :b][fill] = 0
        size //= 2
    corner = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
    for k, fans in _FANS.items():
        i, j = np.where(case == k)
        if not fans or not len(i):
            continue
        v = c[i, j]
        points = np.empty((len(i), 8, 2))
        points[:, :4] = corner
        for s in range(4):
            a, b = v[:, s], v[:, (s+1) % 4]
            t = np.clip((.5-a)/np.where(abs(b-a) < 1e-9, 1., b-a), 0., 1.)[:, None]
            points[:, 4+s] = corner[s]+t*(corner[(s+1) % 4]-corner[s])
        points += np.stack([i, j], 1)[:, None]
        for fan in fans:
            for s in range(1, len(fan)-1):
                out.append(points[:, [fan[0], fan[s], fan[s+1]]])
    return np.concatenate(out) if out else np.empty((0, 3, 2))


def curve(points, step=.02, closed=False):
    """A soft line through some points, as one draws it with a brush."""
    p = np.asarray(points, float)
    if closed:
        p = np.concatenate([p[-1:], p, p[:2]])
    else:
        p = np.concatenate([2.*p[:1]-p[1:2], p, 2.*p[-1:]-p[-2:-1]])
    out = []
    for a, b, c, d in zip(p[:-3], p[1:-2], p[2:-1], p[3:]):
        k = max(2, int(np.linalg.norm(c-b)/step))
        t = np.linspace(0., 1., k, endpoint=False)[:, None]
        out.append(.5*(2.*b+(c-a)*t+(2.*a-5.*b+4.*c-d)*t**2+(3.*b-a-3.*c+d)*t**3))
    return np.concatenate(out+[p[-2:-1]])


class Mural:
    """Draws on a wall. age is how much of the paint has gone, from nothing to
    one, and low how high the damp has eaten it."""

    def __init__(self, mesh, wall, rng, age=.35, low=.0, scale=1.):
        self.mesh, self.wall, self.rng = mesh, wall, rng
        self.age, self.low, self.layer, self.drawn = age, low, 0, False
        self.seed = rng.uniform(0., 90., 3)
        self.scale, self.at = scale, np.zeros(2)

    def frame(self, at=(0., 0.), scale=1., over=0):
        """From here on draw round this point, in units of so many metres, on
        top of so many layers of what is there. Each area of colour is a layer
        and the lines after it lie on it."""
        self.at, self.scale, self.layer, self.drawn = np.asarray(at, float), scale, over, False
        return self

    def _place(self, p):
        return self.at+np.asarray(p, float)*self.scale

    def lost(self, p):
        """How little paint is left at points of the wall: above one half it is
        gone. Flakes sit in clouds, and the damp comes up from below."""
        q = np.concatenate([p, np.zeros(p.shape[:-1]+(1,))], -1).reshape(-1, 3)+self.seed
        cloud = noise(q, .62, 1)*.55+noise(q, .21, 2)*.45
        flake = noise(q, .085, 3)*.5+noise(q, .034, 4)*.5
        gone = .55*(cloud-.5)+1.05*(flake-.5)+.16+.72*self.age
        if self.low > 0.:
            gone = gone+.55*smooth(1.-p[..., 1].ravel()/self.low)
        return gone.reshape(p.shape[:-1])

    def tone(self, p, rgb, thin):
        """The colour where it has stayed, with the plaster showing through."""
        q = np.concatenate([p, np.zeros(p.shape[:-1]+(1,))], -1).reshape(-1, 3)+self.seed
        a = noise(q, .55, 5).reshape(p.shape[:-1])
        b = noise(q, .16, 6).reshape(p.shape[:-1])
        mix = np.clip(thin+.30*(self.age-.3)+.80*(a-.45)+.60*(b-.5), .04, .93)[..., None]
        return np.asarray(rgb)+(PLASTER-np.asarray(rgb))*mix

    def _add(self, p, rgb, thin, line=False):
        """Triangles on the wall, in metres of it."""
        if not (line and self.drawn):
            self.layer += 1
        self.drawn = line
        p = p[self.wall.there(p).all(1)]
        if not len(p):
            return
        flat = np.round(p.reshape(-1, 2), 5)
        q, back = np.unique(flat, axis=0, return_inverse=True)
        v, n = self.wall.point(q, LIFT+.00016*self.layer), self.wall.facing(q)
        self.mesh.add(v, n, self.wall.metres(q), self.tone(q, rgb, thin), 'limewash', back.reshape(-1, 3), .95)

    def fill(self, shapes, rgb, thin=.25, cell=.015, age=0., soft=False):
        """An area of one colour within one outline or several. An outline that
        lies in another leaves a hole."""
        shapes = shapes if isinstance(shapes, list) else [shapes]
        shapes = [curve(self._place(s), .03, True) if soft else self._place(s) for s in shapes]
        every = np.concatenate(shapes)
        lo, hi = every.min(0)-2*cell, every.max(0)+2*cell
        n, m = np.ceil((hi-lo)/cell).astype(int)+1
        k = 4
        picture = Image.new('L', (int(m*k), int(n*k)), 0)
        for s in shapes:
            one = Image.new('L', picture.size, 0)
            q = (s-lo)/cell*k+.5*k
            ImageDraw.Draw(one).polygon([(float(b), float(a)) for a, b in q], fill=255)
            picture = Image.fromarray(np.asarray(picture) ^ np.asarray(one))
        cover = np.asarray(picture, float).reshape(n, k, m, k).mean((1, 3))/255.
        x, y = np.meshgrid(np.arange(n), np.arange(m), indexing='ij')
        p = lo+np.stack([x, y], -1)*cell
        left = np.clip(.5+(.62-self.lost(p)-age)*2.2, 0., 1.)
        t = outline(np.minimum(cover, left))
        self._add(lo+t*cell, rgb, thin)

    def line(self, points, rgb=BLACK, wide=.010, thin=.12, age=0., soft=True, closed=False, taper=False, step=.03):
        """A stroke of the brush along points. Where paint is lost it breaks."""
        p = self._place(points)
        if soft:
            p = curve(p, step, closed)
        else:
            q = np.concatenate([p, p[:1]]) if closed else p
            p = np.concatenate([np.linspace(a, b, max(2, int(np.linalg.norm(b-a)/(2.2*step))+1))[:-1] for a, b in zip(q[:-1], q[1:])]+[q[-1:]])
        if len(p) < 2:
            return
        run = np.append(0., np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum())
        along = unit(np.gradient(p, axis=0)+1e-12)
        side = np.stack([-along[:, 1], along[:, 0]], 1)
        sway = self.rng.uniform(0., 6.28, 3)
        half = .5*wide*np.clip(1.+.30*np.sin(run*6.+sway[0])+.17*np.sin(run*19.+sway[1])+.10*self.rng.normal(0., 1., len(p)), .4, 1.7)
        if taper:
            half = half*np.clip(np.sin(np.pi*np.linspace(.02, .98, len(p)))*1.6, .15, 1.)
        left = np.clip((.66-self.lost(p)-age)*5., 0., 1.)
        half = half*np.minimum(1., .35+left)
        a, b = p-side*half[:, None], p+side*half[:, None]
        keep = (left[:-1] > .02) & (left[1:] > .02)
        t = np.concatenate([np.stack([a[:-1], a[1:], b[1:]], 1)[keep], np.stack([a[:-1], b[1:], b[:-1]], 1)[keep]])
        self._add(t, rgb, thin, True)

    def disc(self, at, r, rgb, **how):
        a = np.linspace(0., 2*np.pi, max(8, int(60*(r*self.scale)**.5)), endpoint=False)
        self.fill(np.asarray(at)+r*np.stack([np.cos(a), np.sin(a)], 1), rgb, **how)

    def ring(self, at, r, rgb=BLACK, wide=.010, **how):
        a = np.linspace(0., 2*np.pi, 14, endpoint=False)
        self.line(np.asarray(at)+r*np.stack([np.cos(a), np.sin(a)], 1), rgb, wide, closed=True, **how)

    def rose(self, at, r, rgb=RED):
        """Five petals round a point, as painters set one on every stone."""
        turn = self.rng.uniform(0., 6.28)
        for k in range(5):
            a = turn+k*2*np.pi/5
            c = np.asarray(at)+.62*r*np.array([np.cos(a), np.sin(a)])
            b = a+np.linspace(0., 2*np.pi, 7, endpoint=False)
            p = c+.46*r*np.stack([np.cos(b)*1.0, np.sin(b)*.8], 1)
            t = np.stack([np.repeat(c[None], 7, 0), p, np.roll(p, -1, 0)], 1)
            if self.lost(self._place(c)[None])[0] < .62:
                self._add(self._place(t), rgb, .42, True)

    def ruled(self, a, b, rgb=RED, wide=.010, thin=.45):
        """A line along a snapped string: straight enough, but the hand gives
        way, presses unevenly and lifts."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        far = np.linalg.norm(b-a)
        n = max(3, int(far/.055)+1)
        t = np.linspace(0., 1., n)
        side = np.array([-(b-a)[1], (b-a)[0]])/far
        run = t*far
        u, v, w = self.rng.uniform(0., 6.28, 3)
        sway = .0042*np.sin(run*2.6+u)+.0024*np.sin(run*8.3+v)+.0010*np.sin(run*21.+w)
        slip = self.rng.normal(0., .0035, 2)
        p = a+(b-a)*t[:, None]+side*(sway+slip[0]*(1.-t)+slip[1]*t)[:, None]
        self.line(p, rgb, wide*self.rng.uniform(.75, 1.25), soft=False, thin=thin+self.rng.uniform(-.10, .16), step=.03)

    def stones(self, x, y, wide=.46, high=.24, roses=True, gap=.030, rgb=RED, line=.008):
        """Lines of red that make a wall look built of squared stones, double
        in the better work, with a flower on every other stone."""
        rng = self.rng
        rows = int(np.ceil((y[1]-y[0])/high))
        for r in range(rows+1):
            z = y[0]+r*high
            for s in (0., gap):
                if z+s < y[1]:
                    # the string reached so far, then he moved the ladder
                    ends = np.append(np.arange(x[0], x[1]-1.2, rng.uniform(2.1, 3.1)), x[1])
                    for q, e in zip(ends[:-1], ends[1:]):
                        self.ruled((q, z+s), (e+rng.uniform(-.02, .03)*(e < x[1]), z+s), rgb, line)
            if r == rows:
                break
            first = x[0]+(.5*wide if r % 2 else 0.)
            for c, q in enumerate(np.arange(first, x[1], wide)):
                q = q+rng.normal(0., .012)
                for s in (0., gap):
                    if x[0]+.02 < q < x[1]-.02:
                        self.ruled((q+s, z+gap+rng.normal(0., .004)), (q+s+rng.normal(0., .004), min(z+high+rng.normal(0., .004), y[1])), rgb, line)
                if roses and (c+r) % 2 == 0 and q+.75*wide < x[1] and z+high < y[1] and rng.random() < .93:
                    at = np.array([q+.5*(wide+gap)+rng.normal(0., .012), z+.5*(high+gap)+rng.normal(0., .007)])
                    self.line([at-[rng.normal(0., .008), .075], at-[.012, .035], at], rgb, .0055, thin=.45)
                    self.rose(at+[0., .028], rng.uniform(.029, .037), rgb)

    def scroll(self, x, y, high=.20, rgb=RED, leaf=YELLOW, wave=.52):
        """A band with a running vine between two lines."""
        for z in (y, y+high):
            self.ruled((x[0], z), (x[1], z), rgb, .017, .30)
        s = np.arange(x[0], x[1], wave/16.)
        mid = y+.5*high
        turn = s*2.*np.pi/wave
        self.line(np.stack([s, mid+.24*high*np.sin(turn)], 1), rgb, .011, soft=False)
        for k, q in enumerate(np.arange(x[0]+.25*wave, x[1]-.1*wave, .5*wave)):
            way = 1. if k % 2 == 0 else -1.
            c = np.array([q, mid-way*.10*high])
            a = np.linspace(0., 2*np.pi, 9, endpoint=False)
            lobes = 1.+.35*np.cos(3.*a+np.pi*.5*way)
            self.fill(c+.20*high*np.stack([np.cos(a)*lobes, np.sin(a)*lobes], 1), leaf if k % 3 else rgb, cell=.010)
            self.line([(q-.10*wave, mid+way*.23*high), c+[0., way*.1*high]], rgb, .007)

    def cross(self, at, r, rgb=RED):
        """A cross in a circle, where the bishop put oil on the wall when he
        hallowed the church."""
        at = np.asarray(at, float)
        self.ring(at, r, rgb, .016)
        for k in range(4):
            a = k*.5*np.pi
            c, s = np.cos(a), np.sin(a)
            arm = np.array([[.10, .06], [.86, .34], [.95, .0], [.86, -.34], [.10, -.06]])*r
            self.fill(at+np.stack([arm[:, 0]*c-arm[:, 1]*s, arm[:, 0]*s+arm[:, 1]*c], 1), rgb, cell=.010)
