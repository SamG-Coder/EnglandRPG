"""Houses of earth, as they stood on the plain of the Duero: walls of mud brick or
of rammed earth under a coat of mud and chopped straw, a foot of field stones below
them, and roofs of curved tiles laid in mud over round poles.

Every wall is a sheet of points that knows how far it stands out at each of them:
where the coat has fallen the bricks are seen, where rain splashes the foot is
eaten away. Lengths are in metres. What is known of it stands in docs/history/camp.md."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import floor  # noqa: E402
import grain  # noqa: E402
import kit  # noqa: E402
from kit import UP, unit  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from surfaces import register  # noqa: E402
import evenly  # noqa: E402
import glen  # noqa: E402
from weather import smooth  # noqa: E402

BRICK, COURSE = .38, .12667                # from one mud brick to the next, and from course to course
LIFT = .85                                 # the height of one board of a wall of rammed earth
MUD, RAMMED, LIME = np.array([.365, .262, .162]), np.array([.350, .245, .148]), np.array([.545, .490, .395])
BARE = np.array([.300, .205, .122])
GREY = np.array([.150, .128, .104])        # wood in the sun for thirty summers
TILE = np.array([.385, .225, .130])
PITCH = np.radians(23.)                    # how steep the roofs are
STEP, WIDE = .335, .215                    # from tile to tile up the slope and along it


# Three maps that only this place has


def coat():
    """Mud with chopped straw, spread with the hand and dried in the sun."""
    rng = np.random.default_rng(1367)
    metres, side = 1.6, 1280
    px = side/metres
    cloud = lambda low, high, lean=(1., 1.): grain.cloud(rng, metres*low, min(metres*high, .49*side), lean, side)
    slow, mid, fine, grit = cloud(.7, 5.), cloud(5., 26.), cloud(40., 160.), cloud(160., 420.)
    hand = np.tanh(1.5*cloud(5., 40., (1., .35)))
    high = .55*mid+.40*hand+.16*fine+.10*grit
    tone = np.exp(.075*slow+.060*mid+.040*hand+.045*fine+.045*grit)[..., None]*np.array([.385, .278, .172])
    # Fine cracks run between fields a hand wide, and most of them have closed again.
    web = np.minimum(abs(cloud(3., 11.)), abs(cloud(3., 11.)))
    crack = np.clip(1.-web/.030, 0., 1.)*np.clip(.35+.8*cloud(1., 5.), 0., 1.)
    high -= .9*crack
    tone *= (1.-.38*crack)[..., None]
    count = int(3600*metres**2)
    at, turn = rng.uniform(0., side, (count, 2)), rng.uniform(0., np.pi, count)
    long, wide = rng.uniform(5., 26., count)*.0005*px, rng.uniform(.45, 1.0, count)*.0011*px
    straw = np.array([[.54, .43, .24], [.46, .35, .19], [.60, .50, .31], [.27, .19, .11]])[rng.choice(4, count, p=[.40, .27, .15, .18])]
    for (y, x), t, l, w, c in zip(at, turn, long, wide, straw):
        r = int(np.ceil(l+w))+1
        g = np.arange(-r, r+1)
        u, v = np.meshgrid(g+int(y)-y, g+int(x)-x, indexing='ij')
        along, across = u*np.sin(t)+v*np.cos(t), u*np.cos(t)-v*np.sin(t)
        on = np.clip(1.2-abs(across)/w, 0., 1.)*np.clip(1.+(l-abs(along))/1.5, 0., 1.)
        q = np.ix_((g+int(y)) % side, (g+int(x)) % side)
        tone[q] += (c-tone[q])*(.80*on)[..., None]
        high[q] += .42*on
    pits = np.clip(cloud(60., 200.)-2.3, 0., 1.)
    tone *= (1.-.45*pits)[..., None]
    record, row = grain.packed(np.clip(tone, .01, .9), floor.normals(high-1.6*pits, metres, .9), np.clip(.93+.02*fine, .7, 1.), metres)
    return record, dict(row, layer='plaster')


def bricks():
    """The wall below it: bricks of mud that were never burnt, and mud between them."""
    rng = np.random.default_rng(1366)
    side, across, up = 1280, 4, 12
    metres = across*BRICK
    px = side/metres
    cloud = lambda low, high, lean=(1., 1.): grain.cloud(rng, metres*low, min(metres*high, .49*side), lean, side)
    v, u = np.meshgrid(np.arange(side)/px, np.arange(side)/px, indexing='ij')
    v = v+.0035*cloud(3., 14.)
    u = u+.0045*cloud(3., 14.)
    row = np.floor(v/COURSE).astype(int) % up
    s = u/BRICK+.5*(row % 2)
    column = np.floor(s).astype(int) % across
    in_u, in_v = (.5-abs(s % 1.-.5))*BRICK, (.5-abs((v/COURSE) % 1.-.5))*COURSE
    far = np.minimum(in_u, in_v)-.0085+.0022*cloud(20., 90.)
    body = np.clip(far/.0075, 0., 1.)
    own = rng.normal(0., 1., (up, across, 3))[row, column]
    fine, grit, mid = cloud(40., 160.), cloud(160., 420.), cloud(8., 34.)
    tone = np.exp(.16*own[..., 0]+.07*mid+.06*fine+.06*grit)[..., None]*np.array([.300, .206, .124])*(1.+own[..., 1:2]*np.array([.035, 0., -.05]))
    joint = np.exp(.08*mid+.07*grit)[..., None]*np.array([.345, .262, .172])
    tone = joint+(tone-joint)*body[..., None]
    tone *= (1.-.30*np.exp(-(far/.004)**2))[..., None]
    high = 5.5*body+.9*own[..., 2]*body+.7*mid*body+.30*fine+.16*grit
    count = 2300
    at, turn = rng.uniform(0., side, (count, 2)), rng.uniform(0., np.pi, count)
    for (y, x), t, l in zip(at, turn, rng.uniform(6., 22., count)*.0005*px):
        r = int(np.ceil(l))+2
        g = np.arange(-r, r+1)
        a, b = np.meshgrid(g+int(y)-y, g+int(x)-x, indexing='ij')
        on = np.clip(1.2-abs(a*np.cos(t)-b*np.sin(t))/(.0008*px), 0., 1.)*np.clip(1.+(l-abs(a*np.sin(t)+b*np.cos(t)))/1.5, 0., 1.)
        q = np.ix_((g+int(y)) % side, (g+int(x)) % side)
        tone[q] += (np.array([.45, .35, .20])-tone[q])*(.62*on)[..., None]
        high[q] += .30*on
    record, row_ = grain.packed(np.clip(tone, .01, .9), floor.normals(high, metres, .9), np.clip(.94+.02*fine, .7, 1.), metres)
    return record, dict(row_, layer='soil')


def dust():
    """Clay and sand ground fine by feet and hooves and dry for weeks: pale, with small
    stones in it, bits of straw, and the scuffs of soles. It takes the place of the
    gravel of the other scenes, which this one has not got."""
    rng = np.random.default_rng(1364)
    metres, side = 2.1, 1536
    px = side/metres
    cloud = lambda low, high, lean=(1., 1.): grain.cloud(rng, metres*low, min(metres*high, .49*side), lean, side)
    slow, mid, fine, grit = cloud(.7, 4.), cloud(5., 30.), cloud(40., 170.), cloud(170., 420.)
    scuff = np.tanh(1.7*cloud(4., 26., (1., .5)))
    high = .9*mid+.55*scuff+.35*fine+.22*grit
    tone = np.exp(.060*slow+.070*mid+.045*scuff+.060*fine+.060*grit)[..., None]*np.array([.470, .365, .248])
    # Crumbs of clay and little stones, most of them no larger than a pea.
    kinds = np.array([(.40, .33, .25), (.30, .22, .145), (.52, .45, .36), (.36, .24, .16), (.24, .19, .145)])
    for k in range(int(1900*metres**2)):
        r = float(np.clip(.0026*np.exp(rng.normal(0., .55)), .0011, .012))
        n = int(np.ceil(1.35*r*px))+1
        cy, cx = rng.integers(0, side, 2)
        g = np.arange(-n, n+1)/px
        x, y = np.meshgrid(g, g)
        a, thin = rng.uniform(0., np.pi), rng.uniform(.55, 1.)
        u, v = (x*np.cos(a)+y*np.sin(a))/r, (y*np.cos(a)-x*np.sin(a))/(r*thin)
        d = np.hypot(u, v)*(1.+.13*np.cos(3.*np.arctan2(v, u)+k))
        on = np.clip((1.-d)*r*thin*px+.5, 0., 1.)
        i, j = np.where(on > .02)
        q = (i+cy-n) % side, (j+cx-n) % side
        w = on[i, j]
        high[q] += 420.*r*np.sqrt(np.clip(1.-d[i, j]**2, 0., 1.))*w
        tone[q] += (kinds[rng.integers(len(kinds))]*np.exp(rng.normal(0., .15))-tone[q])*(.85*w)[:, None]
    # Straw, broken short.
    count = int(420*metres**2)
    for (y, x), t, l, w in zip(rng.uniform(0., side, (count, 2)), rng.uniform(0., np.pi, count), rng.uniform(5., 34., count)*.0005*px, rng.uniform(.5, 1.1, count)*.0011*px):
        r = int(np.ceil(l+w))+1
        g = np.arange(-r, r+1)
        u, v = np.meshgrid(g+int(y)-y, g+int(x)-x, indexing='ij')
        on = np.clip(1.2-abs(u*np.cos(t)-v*np.sin(t))/w, 0., 1.)*np.clip(1.+(l-abs(u*np.sin(t)+v*np.cos(t)))/1.5, 0., 1.)
        q = np.ix_((g+int(y)) % side, (g+int(x)) % side)
        tone[q] += (np.array([.56, .455, .245])*np.exp(rng.normal(0., .2))-tone[q])*(.8*on)[..., None]
        high[q] += .7*on
    record, row = grain.packed(np.clip(tone, .01, .9), floor.normals(high, metres, .75), np.clip(.95+.02*fine, .7, 1.), metres)
    # The ground counts its metres finer than they are, and this map is to lie in its true size.
    return record, dict(row, layer='soil', metres=[metres*glen.FINER]*2)


register('gravel', dust, 2.1)
register('mudcoat', coat, 1.6)
register('mudbrick', bricks, 4*BRICK)


# Walls


class Wall:
    """One face of a wall from a to b, seen from the side that lies to the right of
    somebody who goes from a to b. foot is the height where the ground meets it. top
    is a height, or gives one for each place along it."""

    def __init__(self, a, b, foot, top, seed, sort='coat', worn=.5, step=.022, holes=(), eaves=True, low=.40):
        self.a, self.b = (np.asarray(v, float)[:2] for v in (a, b))
        self.long = float(np.hypot(*(self.b-self.a)))
        d = (self.b-self.a)/self.long
        self.d, self.out = np.append(d, 0.), np.array([d[1], -d[0], 0.])
        self.foot, self.seed, self.sort, self.worn, self.step = foot, seed, sort, worn, step
        self.top = top if callable(top) else (lambda s: np.full(np.shape(s), float(top)))
        self.holes, self.eaves, self.low = list(holes), eaves, low

    def at(self, s, z, off=0.):
        s, z, off = np.broadcast_arrays(np.asarray(s, float), np.asarray(z, float), off)
        return np.append(self.a, 0.)+s[..., None]*self.d+z[..., None]*UP+off[..., None]*self.out

    def field(self, s, z):
        """How far the wall stands out there, and how much of its coat has gone."""
        k = self.seed*37.
        p = np.stack([s+k, z, 0.*s], 1)
        high, under = z-self.foot, self.top(s)-z
        near = np.full(len(s), 9.)
        for s0, s1, z0, z1 in self.holes:
            near = np.minimum(near, np.hypot(np.maximum(np.maximum(s0-s, s-s1), 0.), np.maximum(np.maximum(z0-z, z-z1), 0.)))
        end = np.minimum(s, self.long-s)
        d = .052*(noise(p, 1.7, 51)-.5)+.024*(noise(p, .52, 52)-.5)+.009*(noise(p, .17, 53)-.5)
        splash = np.exp(-(np.maximum(high, 0.)/.26)**2)
        if self.sort == 'rammed':
            board = z/LIFT
            seam = abs(board-np.round(board))*LIFT
            shift = 1.31*(np.floor(board) % 3)
            post = abs((s+shift)/2.1-np.round((s+shift)/2.1))*2.1
            layer = noise(np.stack([.12*s+k, z/.105+.25*(noise(p, 1.1, 54)-.5), 0.*s], 1), 1., 55)
            hole = np.hypot((s+.4*(np.floor(board) % 2)) % 1.05-.52, z-(np.floor(board)+.10)*LIFT)
            rain = smooth((blots(p, 1.5, 56)-.40)/.25)
            d += .018*(layer-.5)-.020*np.exp(-(seam/.018)**2)*(.4+.6*noise(p, .4, 57))-.012*np.exp(-(post/.014)**2)
            d += -.070*smooth((.045-hole)/.018)-.055*rain*smooth((.62-noise(p, .23, 58))/.3)*(.3+.7*splash)
            gone = smooth((.50*blots(p, 1.2, 59)+.35*splash+.10*np.exp(-np.maximum(under, 0.)/.2)-.55)/.05)
            return d-.055*splash*noise(p, .7, 60)-.030*gone, 0.*s-1., gone, layer
        # The coat goes first where rain splashes, below a leaking eave and at the corners.
        much = .52*blots(p, 1.15, 61)+.30*blots(p, .42, 62)+.18*noise(p, .13, 63)
        weak = .30*splash+.13*np.exp(-(np.maximum(under, 0.)/.22)**2)+.10*np.exp(-(end/.22)**2)+.07*np.exp(-(near/.16)**2)
        lost = much+weak-(.86-.34*self.worn)
        gone = smooth(lost/.018)
        row = np.floor(z/COURSE).astype(int)
        t = s/BRICK+.5*(row % 2)
        own = dice(np.floor(t).astype(int)+997*self.seed, row, 64)
        in_u, in_v = (.5-abs(t % 1.-.5))*BRICK, (.5-abs((z/COURSE) % 1.-.5))*COURSE
        body = smooth((np.minimum(in_u, in_v)-.003)/.016)
        eaten = smooth((lost-.10)/.16)
        deep = .021+.013*(1.-body)+.020*(own-.5)*body+eaten*(.030+.040*(own > .72))
        # Beside a place where it has fallen the coat stands off the wall a little.
        lip = .007*np.exp(-((lost+.020)/.018)**2)
        return d-gone*deep+lip*(1.-gone)-.040*splash*noise(p, .7, 65), lost-.009, 0.*s, own

    def lines(self):
        """The net of points: no line of it runs through a hole."""
        z0, z1 = self.foot-self.low, float(np.max(self.top(np.linspace(0., self.long, 50))))
        def cut(low, high, marks):
            marks = np.unique(np.round([low, *(m for m in marks if low+.03 < m < high-.03), high], 4))
            return np.unique(np.concatenate([np.linspace(a, b, max(2, int(np.ceil((b-a)/self.step))+1)) for a, b in zip(marks[:-1], marks[1:])]))
        return cut(0., self.long, [v for h in self.holes for v in h[:2]]), cut(z0, z1, [v for h in self.holes for v in h[2:]])

    def build(self, mesh, back=None):
        """The face. back is how thick the wall is, if its top is to be seen too."""
        su, zu = self.lines()
        s, z = (v.ravel() for v in np.meshgrid(su, zu, indexing='ij'))
        # A sloping top takes the points above it down to itself.
        top = self.top(s)
        z = np.minimum(z, top)
        d, mark, rough, own = self.field(s, z)
        gone = smooth((mark+.009)/.018)
        e = .009
        dx = (self.field(s+e, z)[0]-self.field(s-e, z)[0])/(2.*e)
        dz = (self.field(s, z+e)[0]-self.field(s, z-e)[0])/(2.*e)
        n = unit(self.out-dx[:, None]*self.d-dz[:, None]*UP)
        # Its upper edge and its ends are round.
        end = np.minimum(np.minimum(s, self.long-s), top-z)
        d = d-.030*smooth((.045-end)/.045)**2
        p = self.at(s, z, d)
        tone = self.paint(s, z, gone, rough, own)
        uv = np.stack([s+1.7*self.seed, z], 1)
        m = len(zu)
        i, j = np.meshgrid(np.arange(len(su)-1), np.arange(m-1), indexing='ij')
        q = (i*m+j).ravel()
        mid = np.stack([.5*(su[:-1]+su[1:])[i.ravel()], .5*(zu[:-1]+zu[1:])[j.ravel()]], 1)
        keep = np.ones(len(q), bool)
        for s0, s1, z0, z1 in self.holes:
            keep &= ~((mid[:, 0] > s0) & (mid[:, 0] < s1) & (mid[:, 1] > z0) & (mid[:, 1] < z1))
        flat = (z[q+1]-z[q] > 1e-4) | (z[q+m+1]-z[q+m] > 1e-4)
        q = q[keep & flat]
        coat_ = 'limewash' if self.sort == 'lime' else 'mudcoat'
        f = np.concatenate([np.stack([q, q+m, q+m+1], 1), np.stack([q, q+m+1, q+1], 1)])
        # The triangles are cut along the edge of what has fallen.
        more = np.column_stack([p, n, tone, uv, s, z, mark])
        more, f, pick = evenly.parted(more, f, np.zeros(len(f), int), 13, 1)
        for k, kind in ((0, coat_), (1, 'mudbrick')):
            own = f[pick == k]
            if not len(own):
                continue
            use, own = np.unique(own, return_inverse=True)
            v = more[use]
            mesh.add(v[:, :3], unit(v[:, 3:6]), v[:, 9:11] if kind == 'mudcoat' else v[:, 11:13], v[:, 6:9], kind, own.reshape(-1, 3), .95)
        if back:
            self.crown(mesh, su, back)
        for hole in self.holes:
            self.reveal(mesh, hole)
        return p

    def paint(self, s, z, gone, rough, own):
        p = np.stack([s+self.seed*37., z, 0.*s], 1)
        high, under = z-self.foot, np.maximum(self.top(s)-z, 0.)
        base = {'coat': MUD, 'lime': LIME, 'rammed': RAMMED}[self.sort]*np.exp(.10*(dice(self.seed, 3, 71)-.5))
        cloud = .22*(blots(p, 1.9, 72)-.5)+.16*(blots(p, .5, 73)-.5)
        # Water has run down below the eaves, dust and splashes lie at the foot.
        streak = smooth((noise(p*[1., .10, 1.], .16, 74)-.55)/.2)*np.exp(-under/.7)*self.eaves
        foot = np.exp(-(np.maximum(high, 0.)/.32)**2)
        tone = base*np.exp(cloud-.30*streak)[:, None]
        if self.sort == 'lime':
            # Lime is thin on the mud, and the mud comes through it.
            rubbed = noise(p*[1., .35, 1.], .075, 78)
            thin = smooth((.36*blots(p, .8, 75)+.30*blots(p, .20, 76)+.34*rubbed-.50+.34*foot+.16*np.exp(-under/.30))/.24)
            tone += (MUD*np.exp(cloud)[:, None]-tone)*(.72*thin)[:, None]
        if self.sort == 'rammed':
            tone = tone*np.exp(.30*(own-.5)-.12*rough)[:, None]
        tone += (np.array([.270, .190, .118])-tone)*(.55*foot*(.4+.6*noise(p, .3, 77)))[:, None]
        brick = BARE*np.exp(cloud+.22*(own-.5))[:, None]
        return tone+(brick-tone)*gone[:, None]

    def crown(self, mesh, su, back):
        """The top of a wall that has no roof, washed round by the rain."""
        t = np.linspace(0., 1., 13)
        s, u = (v.ravel() for v in np.meshgrid(su[::2], t, indexing='ij'))
        p = np.stack([s+self.seed*37., back*u, 0.*s], 1)
        z = self.top(s)-.030-.10*abs(2.*u-1.)**2.6+.055*(noise(p, .34, 81)-.5)+.022*(noise(p, .11, 82)-.5)
        q = self.at(s, z, self.field(s, self.top(s)-.01)[0]*(1.-u)-.028*(1.-u)-back*u+.02*u)
        k = len(t)
        g = q.reshape(-1, k, 3)
        n = unit(np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1))).reshape(-1, 3)
        n = np.where(n[:, 2:] < 0., -n, n)
        i, j = (v.ravel() for v in np.meshgrid(np.arange(len(g)-1), np.arange(k-1), indexing='ij'))
        a = i*k+j
        f = np.concatenate([np.stack([a, a+k, a+k+1], 1), np.stack([a, a+k+1, a+1], 1)])
        turned = (np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])*n[f[:, 0]]).sum(1) < 0.
        f[turned] = f[turned][:, ::-1]
        mesh.add(q, n, np.stack([s, back*u], 1), MUD*.92*np.exp(.4*(noise(p, .3, 83)-.5))[:, None], 'mudcoat', f, .95)

    def reveal(self, mesh, hole, deep=.24):
        """The sides of a hole in it, with corners that shoulders have rubbed round."""
        s0, s1, z0, z1 = hole
        tone = (LIME*.86 if self.sort == 'lime' else MUD*.90)
        n = 9
        u = np.linspace(0., 1., n)
        for a, b, out in (((s0, z0), (s0, z1), self.d), ((s1, z0), (s1, z1), -self.d), ((s0, z1), (s1, z1), -UP), ((s0, z0), (s1, z0), UP)):
            k = max(3, int(np.hypot(b[0]-a[0], b[1]-a[1])/.05))
            t = np.linspace(0., 1., k)
            s, z = a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t
            edge = self.field(np.clip(s+(1e-3 if out is self.d else 0.), 0., self.long), z)[0]
            q = self.at(s[:, None]+0.*u, z[:, None]+0.*u, edge[:, None]*(1.-u)-deep*u)
            w = .010*(noise(q.reshape(-1, 3)+self.seed, .12, 84).reshape(k, n)-.5)*np.minimum(u*6., 1.)
            q = q+w[..., None]*out
            i, j = (v.ravel() for v in np.meshgrid(np.arange(k-1), np.arange(n-1), indexing='ij'))
            c = i*n+j
            f = np.concatenate([np.stack([c, c+n, c+n+1], 1), np.stack([c, c+n+1, c+1], 1)])
            p = q.reshape(-1, 3)
            if (np.cross(p[f[0, 1]]-p[f[0, 0]], p[f[0, 2]]-p[f[0, 0]])@out) < 0.:
                f = f[:, ::-1]
            mesh.add(p, np.broadcast_to(out, p.shape), np.stack([np.repeat(t*np.hypot(b[0]-a[0], b[1]-a[1]), n), np.tile(u*deep, k)], 1), tone, 'mudcoat', f, .95)

    def stones(self, mesh, rng, high=.36):
        """Field stones in mud under it, which keep the damp out of the earth."""
        for row, z in enumerate(np.arange(self.foot-.16, self.foot+high-.02, .145)):
            s = -.05+rng.uniform(0., .2)
            while s < self.long:
                wide, tall = rng.uniform(.10, .38), rng.uniform(.09, .175)
                mid = s+.5*wide
                if not any(h[0]-.04 < mid < h[1]+.04 and z+.07 > h[2] for h in self.holes) and mid < self.long:
                    at = self.at(mid, z+.07+rng.uniform(-.015, .015), rng.uniform(-.088, -.060))
                    axes = np.stack([self.d, self.out, UP], 1)@turned(rng, .07)
                    kit.boxes(mesh, at, [.5*wide-.008, .11, .5*tall], kit.paint([.285, .232, .165], rng, 1, .20, .05), rng, axes[None], rng.uniform(.026, .046), 'limestone', .92, small=True)
                s += wide+rng.uniform(.0, .03)


def turned(rng, much):
    """A small turn about all three axes."""
    a = rng.normal(0., much, 3)
    x, y, z = a
    return np.array([[1., -z, y], [z, 1., -x], [-y, x, 1.]])


def bench(rng, long, deep, high):
    """A seat of stones and mud against a wall, coated like the wall and worn where
    people sit. The wall is at positive y, and it stands on zero."""
    mesh, seed = kit.Mesh(), rng.uniform(0., 90., 3)
    n, m = 66, 40
    u = np.sin(np.linspace(-.5*np.pi, .5*np.pi, n))
    v = np.linspace(0., 1., m)
    # Up the front, round the edge and back to the wall.
    front, bend = high+.10-.06, .5*np.pi*.06
    run = v*(front+bend+deep-.06)
    turn = np.clip((run-front)/bend, 0., 1.)*.5*np.pi
    y = -.5*deep+.06*(1.-np.cos(turn))+np.maximum(run-front-bend, 0.)
    z = -.10+np.minimum(run, front)+.06*np.sin(turn)
    look = np.stack([0.*v, -np.cos(turn), np.sin(turn)], 1)
    round_ = (1.-abs(u)**34)**(1./34.)
    x, _ = np.meshgrid(.5*long*u, v, indexing='ij')
    q = np.stack([x, np.broadcast_to(y, x.shape)*(.88+.12*round_[:, None])+.06*(1.-round_[:, None])*deep, np.broadcast_to(z, x.shape)-np.maximum(z, 0.)*.20*(1.-round_[:, None])], -1)
    p = q.reshape(-1, 3)+seed
    sat = np.exp(-(x/(.30*long))**2)*np.clip(look[:, 2], 0., 1.)*np.exp(-((y+.10)/.17)**2)
    lump = (.024*(noise(p, .38, 5)-.5)+.012*(noise(p, .12, 6)-.5)+.005*(noise(p, .045, 7)-.5)).reshape(x.shape)
    q = q+(lump*(1.-.8*sat)-.016*sat)[..., None]*look
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    normal = np.where((normal*look).sum(-1, keepdims=True) < 0., -normal, normal)
    foot = np.exp(-(np.maximum(q[..., 2], 0.)/.10)**2)
    tone = MUD*np.exp(.5*(noise(p, .30, 8).reshape(x.shape)-.5)-.30*foot)[..., None]
    tone = tone+(np.array([.235, .165, .105])-tone)*(.55*sat)[..., None]
    i, j = (w.ravel() for w in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    c = i*m+j
    f = np.concatenate([np.stack([c, c+m, c+m+1], 1), np.stack([c, c+m+1, c+1], 1)])
    w = q.reshape(-1, 3)
    if (np.cross(w[f[20, 1]]-w[f[20, 0]], w[f[20, 2]]-w[f[20, 0]])@normal.reshape(-1, 3)[f[20, 0]]) < 0.:
        f = f[:, ::-1]
    mesh.add(q, normal, np.stack(np.broadcast_arrays(x, run[None]), -1), tone, 'mudcoat', f, .93-.25*sat)
    # Both ends, closed towards the wall.
    for end in (0, -1):
        ring = np.vstack([q[end], q[end][-1]*[1., 1., 0.]-[0., 0., .10]])
        mid = np.array([ring[:, 0].mean(), ring[:, 1].mean()+.05, .5*high])
        k = len(ring)
        side = np.array([1. if end else -1., 0., 0.])
        f = np.stack([np.arange(k), (np.arange(k)+1) % k, np.full(k, k)], 1)
        pts = np.vstack([ring, mid])
        if np.cross(pts[f[5, 1]]-pts[f[5, 0]], pts[f[5, 2]]-pts[f[5, 0]])@side < 0.:
            f = f[:, ::-1]
        mesh.add(pts, np.broadcast_to(side, pts.shape), pts[:, 1:], MUD*.85, 'mudcoat', f, .95)
    return mesh


# Roofs


def shell(mesh, at, lower, upper, long, thick, way, tone, rng, up, over=1.):
    """One curved tile on a slope. way goes up the slope, up stands on it. over is 1
    for a tile that covers and -1 for one that carries the water."""
    side = np.cross(way, up)
    n = 9
    a = np.linspace(-1.44, 1.44, n)
    t = np.array([0., .06, 1.])
    grid = []
    for skin_ in (0., thick):
        r = (lower+(upper-lower)*t)[:, None]-skin_
        x, z = r*np.sin(a), over*(r*np.cos(a))-(lower*.30 if over > 0. else -lower*.95)
        lift = np.array([-.003, 0., 0.])[:, None]*(1.-2.*(skin_ > 0.))
        grid.append(at+(t*long)[:, None, None]*way+x[..., None]*side+(z+lift)[..., None]*up)
    normal = (np.sin(a)[:, None]*side+over*np.cos(a)[:, None]*up)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(2), np.arange(n-1), indexing='ij'))
    c = i*n+j
    f = np.concatenate([np.stack([c, c+1, c+n+1], 1), np.stack([c, c+n+1, c+n], 1)])
    uv = np.stack(np.broadcast_arrays(a[None]*lower, (t*long)[:, None]), -1).reshape(-1, 2)+rng.uniform(0., 3., 2)
    shade = np.broadcast_to(tone, (3*n, 3))*np.repeat([.80, 1., 1.], n)[:, None]
    for q, flip in ((grid[0], 1.), (grid[1], -1.)):
        p, m = q.reshape(-1, 3), np.tile(normal*flip, (3, 1))
        g = f if (np.cross(p[f[0, 1]]-p[f[0, 0]], p[f[0, 2]]-p[f[0, 0]])@m[f[0, 0]]) > 0. else f[:, ::-1]
        mesh.add(p, m, uv, shade*(1. if flip > 0. else .72), 'clay', g, .88)
    # the broken edge that looks down the slope
    e = np.concatenate([grid[0][0], grid[1][0]])
    k = np.arange(n-1)
    g = np.concatenate([np.stack([k, k+n, k+n+1], 1), np.stack([k, k+n+1, k+1], 1)])
    if np.cross(e[g[0, 1]]-e[g[0, 0]], e[g[0, 2]]-e[g[0, 0]])@way > 0.:
        g = g[:, ::-1]
    mesh.add(e, np.broadcast_to(-way, e.shape), np.concatenate([uv[:n], uv[:n]+[0., thick]]), np.asarray(tone)*1.05, 'clay', g, .9)


def burnt(rng):
    """The colour of one tile: no two came from the same place in the kiln, and dust
    and lichen have lain on them for forty years."""
    tone = TILE*np.exp(rng.normal(0., .17))*(1.+rng.normal(0., .06)*np.array([1., 0., -1.]))
    pale = np.array([.400, .330, .225])*np.exp(rng.normal(0., .10))
    return tone+(pale-tone)*np.clip(rng.normal(.38, .24), 0., .9)


def strip(rng, count):
    """A row of tiles from the eave to the ridge: one that carries the water, and one
    beside it that covers the gap. x runs along the eave and y up the slope."""
    mesh = kit.Mesh()
    way, up = np.array([0., np.cos(PITCH), np.sin(PITCH)]), np.array([0., -np.sin(PITCH), np.cos(PITCH)])
    for over in (-1., 1.):
        x = 0. if over < 0. else .5*WIDE
        for k in range(count):
            lean = rng.normal(0., .022)
            own = unit(way+lean*np.array([1., 0., 0.]))
            at = np.array([x+rng.normal(0., .006), 0., 0.])+way*(k*STEP+rng.normal(0., .010)-.02*(over > 0.))+up*((.030 if over > 0. else .012)+.010*rng.random())
            # the lower end lies on the tile below it
            tilt = unit(own-up*.030)
            shell(mesh, at+up*.016, .092 if over > 0. else .078, .076 if over > 0. else .094, .445*rng.uniform(.97, 1.03), .013, tilt, burnt(rng), rng, unit(up-tilt*(up@tilt)), over)
    # Mud under the lowest tiles, which keeps the sparrows out.
    lump = np.array([.5*WIDE, .05, .045])
    kit.boxes(mesh, lump, [.060, .035, .032], MUD*.8, rng, None, .022, 'mudcoat', .95, small=True)
    return mesh


def ridge(rng):
    """One of the tiles that ride on the ridge, bedded in mud. x runs along it."""
    mesh = kit.Mesh()
    shell(mesh, np.array([-.20, 0., .035]), .118, .100, .44, .014, unit(np.array([1., rng.normal(0., .03), .035])), burnt(rng)*1.05, rng, UP, 1.)
    for s in (-1., 1.):
        kit.boxes(mesh, [[0., s*.105, .0]], [.19, .030, .045], MUD*.95, rng, turned(rng, .10)[None], .026, 'mudcoat', .95, small=True)
    return mesh


# Wood


def planks(mesh, wall, hole, rng, leaves=1, deep=.17, tone=GREY, gate=False):
    """A door of rough boards on ledges, or the two leaves of a gate."""
    s0, s1, z0, z1 = hole
    each = (s1-s0)/leaves
    count = max(3, int(round(each/.19)))
    for leaf in range(leaves):
        a = s0+leaf*each
        edge = np.linspace(a+.012, a+each-.012, count+1)+np.append(np.append(0., rng.normal(0., .018, count-1)), 0.)
        for u, v in zip(edge[:-1], edge[1:]):
            mid, high = .5*(u+v), z1-.015-rng.uniform(0., .012)
            off = -deep+rng.normal(0., .003)
            kit.beams(mesh, wall.at(mid, z0+.03+rng.uniform(0., .02), off)[None], wall.at(mid+rng.normal(0., .004), high, off)[None], v-u-.006, .032, kit.paint(tone, rng, 1, .13, .02), rng,
                      up=wall.out, cuts=9, edge=.004, wander=.002, hewn=.0016, checks=3.)
        rail = [z0+.34*(1. if not gate else 1.15), z1-.36] if not gate else [z0+.38, .5*(z0+z1)+.05, z1-.34]
        for z in rail:
            for x in .5*(edge[:-1]+edge[1:]):
                kit.turned(mesh, wall.at(x+rng.normal(0., .006), z+rng.normal(0., .010), -deep+.016), [(.0, .006), (.007, .004), (.010, 0.)], [.052, .046, .042], 'iron', 7, .6)
    if gate:
        # a bar for the hand of whoever draws it shut
        x = .5*(s0+s1)
        for s in (-1., 1.):
            a = np.linspace(0., 2.*np.pi, 11)
            ring = wall.at(x+s*.13+.045*np.sin(a), z0+1.12-.045+.045*np.cos(a), -deep+.028+0.*a)
            kit.rods(mesh, ring[:-1], ring[1:], .0058, [.060, .052, .046], 'iron', 6, .55)


def lintel(mesh, wall, hole, rng, over=.22, high=.13):
    """A beam that was never planed lies over the hole, flush with the coat."""
    s0, s1, _, z1 = hole
    a, b = max(s0-over, .02), min(s1+over, wall.long-.02)
    for off in (.026-.5*high, -.026-1.5*high):
        kit.beams(mesh, wall.at(a, z1+.055, off)[None], wall.at(b, z1+.055+rng.normal(0., .008), off)[None], .125, high, kit.paint(GREY*1.05, rng, 1, .1, .02), rng, up=wall.out,
                  cuts=8, edge=.012, wander=.003, hewn=.005, checks=4.)


def bars(mesh, wall, hole, rng):
    """A small window: two upright sticks, and a shutter that stands ajar behind them."""
    s0, s1, z0, z1 = hole
    for x in np.linspace(s0, s1, 4)[1:-1]:
        kit.rods(mesh, wall.at(x, z0-.02, -.09)[None], wall.at(x+rng.normal(0., .006), z1+.02, -.09)[None], .013, GREY*.95, 'timber', 8, .85, rng=rng)
    dark = wall.at(np.array([s0, s1, s1, s0]), np.array([z0, z0, z1, z1]), -.235)
    kit.flat(mesh, dark, [.012, .010, .008], 'plain', 1.)
    mid = .5*(s0+s1)
    kit.beams(mesh, wall.at(mid-.12, z0+.02, -.20)[None], wall.at(mid-.12, z1-.02, -.20)[None], s1-s0-.20, .022, kit.paint(GREY*.8, rng, 1), rng, up=wall.out, cuts=5, edge=.003, hewn=.0015, checks=2.)


__all__ = ['Wall', 'bench', 'strip', 'ridge', 'planks', 'lintel', 'bars', 'PITCH', 'STEP', 'WIDE', 'MUD', 'GREY']
