"""What a great church is built of: moulded arches, clustered piers, rib vaults
and leaded windows. Everything here is drawn as a section that runs along a line.

A section is a row of points. It is smooth where it bends gently and has an edge
where it does not. Corners that agree in everything are written once at the end,
see kit.once, so nobody has to count them here."""
import numpy as np

import kit
from kit import UP, unit

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])


def section(points, closed=False, crease=.80):
    """Ends of each stretch, their normals to the right of the way, and how far
    along they lie."""
    p = np.asarray(points, float)
    q = np.concatenate([p, p[:1]]) if closed else p
    d = np.diff(q, axis=0)
    long = np.linalg.norm(d, axis=1)
    q, d, long = np.concatenate([q[:-1][long > 1e-7], q[-1:]]), d[long > 1e-7], long[long > 1e-7]
    n = np.stack([d[:, 1], -d[:, 0]], 1)/long[:, None]
    m = len(n)
    before, after = np.roll(n, 1, 0), np.roll(n, -1, 0)
    if not closed:
        before[0], after[-1] = n[0], n[-1]
    soft = lambda o: np.where(((n*o).sum(1) > crease)[:, None], unit(n+o), n)
    far = np.concatenate([[0.], np.cumsum(long)])
    return np.stack([q[:-1], q[1:]], 1), np.stack([soft(before), soft(after)], 1), np.stack([far[:-1], far[1:]], 1)


def run(mesh, points, path, a, b, rgb, rng=None, kind='limestone', rough=.88, group=1, closed=False, spread=.055, shade=None):
    """Draw a section along a path. a and b say where its two numbers point at
    every place of the path. group is how many steps one stone has. shade gives
    the tone at (stretch, end) of the section."""
    p, n, far = section(points, closed)
    path = np.asarray(path, float)
    k, m = len(path)-1, len(p)
    a, b = (np.broadcast_to(np.asarray(v, float), path.shape) for v in (a, b))
    at = path[:, None, None]+p[None, ..., :1]*a[:, None, None]+p[None, ..., 1:]*b[:, None, None]
    ua, ub = unit(a), unit(b)
    out = unit(n[None, ..., :1]*ua[:, None, None]+n[None, ..., 1:]*ub[:, None, None])
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    pick = lambda v: np.stack([v[:-1, :, 0], v[:-1, :, 1], v[1:, :, 1], v[1:, :, 0]], 2)
    q, o = pick(at), pick(out)
    uv = np.stack([np.broadcast_to(np.stack([far[:, 0], far[:, 1], far[:, 1], far[:, 0]], 1), (k, m, 4)),
                   np.broadcast_to(np.stack([s[:-1], s[:-1], s[1:], s[1:]], 1)[:, None], (k, m, 4))], -1).copy()
    rgb = np.asarray(rgb, float)
    if rgb.ndim == 1:
        stones = (k+group-1)//group
        rgb = np.repeat(kit.paint(rgb, rng, stones, spread, .012) if rng is not None else np.tile(rgb, (stones, 1)), group, 0)[:k]
    tone = np.broadcast_to(rgb[:, None, None], q.shape).copy()
    if shade is not None:
        d = np.asarray(shade, float)
        tone *= np.stack([d[:, 0], d[:, 1], d[:, 1], d[:, 0]], 1)[None, ..., None]
    f = np.array([[0, 1, 2], [0, 2, 3]])
    turn = np.cross(q[:, :, 1]-q[:, :, 0], q[:, :, 2]-q[:, :, 0])
    back = (turn*o[:, :, 0]).sum(-1) < 0.
    faces = np.where(back[..., None, None], f[:, ::-1], f)+(np.arange(k*m).reshape(k, m)*4)[..., None, None]
    mesh.add(q, o, uv, tone, kind, faces, rough)


# Arches

def bend(half, high, count=13):
    """A pointed arch over its springing: places (along, up), and the way out of
    the opening at each. As high as half its width it is a round one."""
    r = .5*(half*half+high*high)/half
    a = np.linspace(0., np.arcsin(min(high/r, 1.)), count)
    left = np.stack([r-half-r*np.cos(a), r*np.sin(a)], 1)
    out = np.stack([-np.cos(a), np.sin(a)], 1)
    left[-1, 0] = 0.
    if high > 1.001*half:
        out[-1] = 0., r/high          # both sides of the point meet there
    flip = np.array([-1., 1.])
    return np.concatenate([left, left[-2::-1]*flip]), np.concatenate([out, out[-2::-1]*flip])


def arch(mesh, at, along, out, half, high, points, rgb, rng, foot=None, count=13, group=1, **more):
    """A moulded arch. at is the middle between its springings on the face of the
    wall. The section says (out of the opening, out of the wall). With foot it
    goes on down to there on both sides."""
    q, away = bend(half, high, count)
    if foot is not None:
        low = np.linspace(foot, 0., max(2, int(abs(foot)/.42)+1))[:-1]
        jamb = np.stack([np.full(len(low), -half), low], 1)
        side = np.tile([-1., 0.], (len(low), 1))
        flip = np.array([-1., 1.])
        q, away = np.concatenate([jamb, q, jamb[::-1]*flip]), np.concatenate([side, away, side[::-1]*flip])
    along = unit(along)
    path = np.asarray(at, float)+q[:, :1]*along+q[:, 1:]*UP
    run(mesh, points, path, away[:, :1]*along+away[:, 1:]*UP, np.asarray(out, float), rgb, rng, group=group, **more)


def rolls(deep, wide, count, swell=.075, steps=5):
    """Rounds side by side on the slope between a wall and the soffit of an
    arch, from (wide, 0) to (0, -deep)."""
    t = np.linspace(0., 1., count*steps+1)
    n = np.array([-deep, wide])/np.hypot(deep, wide)
    return np.stack([wide*(1.-t), -deep*t], 1)+n*(swell*abs(np.sin(np.pi*count*t))**.75)[:, None]


def both(points, thick):
    """The same section seen from the other face of the wall as well."""
    p = np.asarray(points, float)
    return np.concatenate([p, (p*[1., -1.]-[0., thick])[::-1]])


def hood(points, reach=.13):
    """A label over the arch that throws the rain, or the eye, off."""
    r = points[0][0]
    return np.concatenate([[[r+.16, -.01], [r+.16, .45*reach], [r+.10, reach], [r+.04, .9*reach], [r+.015, .35*reach], [r+.005, .02]], points])


# Piers

def clustered(core, shafts, count=120):
    """The outline of a pier: a core given by its corners and round shafts
    (x, y, radius) on it, all as one line."""
    a = np.arange(count)*2.*np.pi/count
    d = np.stack([np.cos(a), np.sin(a)], 1)
    c = np.asarray(core, float)
    n = np.roll(c, -1, 0)-c
    n = unit(np.stack([n[:, 1], -n[:, 0]], 1))
    if ((c*n).sum(1) < 0.).any():
        n = -n
    with np.errstate(divide='ignore'):
        far = (c*n).sum(1)/np.maximum(d@n.T, 1e-9)
    r = far.min(1)
    for x, y, own in shafts:
        along = d@np.array([x, y])
        q = along**2-(x*x+y*y-own*own)
        r = np.where(q > 0., np.maximum(r, along+np.sqrt(np.maximum(q, 0.))), r)
    return d*r[:, None]


def pier(mesh, line, rows, rgb, rng, middle=(0., 0.), kind='limestone', rough=.88):
    """A pier from rows of (height, how far out of its outline, leaves). Two rows
    with nothing else between them are one stone. leaves is how much carving
    stands out there."""
    p = np.asarray(line, float)
    d = np.roll(p, -1, 0)-np.roll(p, 1, 0)
    n = unit(np.stack([d[:, 1], -d[:, 0]], 1))
    if (n*p).sum() < 0.:
        n = -n
    m = len(p)
    s = np.concatenate([[0.], np.cumsum(np.linalg.norm(np.roll(p, -1, 0)-p, axis=1))])
    low = None
    close = np.arange(m+1) % m
    for z, more, leaves in rows:
        far = np.full(m, more, float)
        if leaves:
            wave = s[:-1]/s[-1]*2.*np.pi
            k = int(round(s[-1]/.17))
            far += leaves*(.5+.5*np.sin(k*wave+3.*z*9.))*(.55+.45*np.sin(2.*k*wave+17.*z))
        q = np.concatenate([p+n*far[:, None], np.full((m, 1), z)], 1)[close]+[*middle, 0.]
        if low is not None:
            up = q-low[0]
            side = np.roll(q[:-1], -1, 0)-np.roll(q[:-1], 1, 0)
            w = unit(np.cross(side[close], up))
            w = np.where(((w[:, :2]*n[close]).sum(1) < -.02)[:, None], -w, w)
            uv = np.stack([np.tile(s, 2), np.repeat([low[1], z], m+1)], 1)
            tone = kit.paint(rgb, rng, 1, .06, .015)[0]*(.82 if leaves or low[2] else 1.)
            i = np.arange(m)
            f = np.concatenate([np.stack([i, i+1, i+m+2], 1), np.stack([i, i+m+2, i+m+1], 1)])
            mesh.add(np.concatenate([low[0], q]), np.concatenate([w, w]), uv, np.tile(tone, (2*m+2, 1)), kind, f, rough)
        low = q, z, leaves


def drums(low, high, rng, course=(.44, .66)):
    """Rows for a plain shaft of one stone upon the other."""
    z = [low]
    while z[-1] < high-.9*course[1]:
        z.append(z[-1]+rng.uniform(*course))
    return [(q, 0., 0.) for q in [*z, high]]


BASE = [(0., .20, 0.), (.42, .20, 0.), (.47, .15, 0.), (.80, .15, 0.), (.84, .19, 0.), (.90, .20, 0.), (.95, .16, 0.), (.99, .08, 0.), (1.04, .07, 0.),
        (1.09, .09, 0.), (1.13, .05, 0.), (1.16, 0., 0.)]


def capital(z, tall=.62, reach=.17, leaves=.055):
    """Rows for a bell of leaves that ends under the springing at z."""
    return [(z-tall-.05, 0., 0.), (z-tall-.03, .035, 0.), (z-tall+.01, .035, 0.), (z-tall+.03, .005, 0.),
            *((z-tall+.06+(tall-.24)*t, .015+.7*reach*t**1.6, leaves*np.sin(np.pi*min(1., .25+t))) for t in np.linspace(0., 1., 6)),
            (z-.16, .62*reach, 0.), (z-.13, reach, 0.), (z-.06, reach, 0.), (z-.03, .78*reach, 0.), (z, .72*reach, 0.)]


# Vaults

class Vault:
    """Two pointed tunnels that cross, as wide as long and wide say, and equally
    high. Rises from low by rise."""

    def __init__(self, long, wide, low, rise):
        self.a, self.b, self.low, self.rise = .5*long, .5*wide, low, rise
        self.ra, self.rb = ((h*h+rise*rise)/(2.*h) for h in (self.a, self.b))

    def over(self, far, r):
        far = np.maximum(far, 0.)
        return np.sqrt(np.maximum(2.*r*far-far*far, 0.))

    def height(self, x, y):
        return self.low+np.maximum(self.over(self.a-abs(np.asarray(x, float)), self.ra), self.over(self.b-abs(np.asarray(y, float)), self.rb))

    def groin(self, count):
        """From the corner to the crown, where both tunnels meet."""
        z = self.rise*np.sin(np.linspace(0., .5*np.pi, count))
        back = lambda r: r-np.sqrt(np.maximum(r*r-z*z, 0.))
        return np.stack([self.a-back(self.ra), self.b-back(self.rb), self.low+z], 1)

    def web(self, mesh, rgb, rng, count=26, kind='plaster', more=0.):
        """The skin between the ribs, seen from below. It goes on into the walls
        beside it by some more."""
        t = np.sin(np.linspace(-.5*np.pi, .5*np.pi, count+1))         # closer where it is steep
        x, y = np.meshgrid(self.a*t, np.concatenate([[-self.b-more], self.b*t[1:-1], [self.b+more]]), indexing='ij')
        z = self.height(x, y)
        e = 1e-3
        dx = (self.height(np.clip(x+e, -self.a, self.a), y)-self.height(np.clip(x-e, -self.a, self.a), y))/(2*e)
        dy = (self.height(x, np.clip(y+e, -self.b, self.b))-self.height(x, np.clip(y-e, -self.b, self.b)))/(2*e)*(abs(y) <= self.b)
        n = unit(np.stack([np.clip(dx, -9., 9.), np.clip(dy, -9., 9.), -np.ones(x.shape)], -1))
        m = count+1
        i, j = (v.ravel() for v in np.meshgrid(np.arange(count), np.arange(count), indexing='ij'))
        q = i*m+j
        f = np.concatenate([np.stack([q, q+m+1, q+m], 1), np.stack([q, q+1, q+m+1], 1)])
        tone = np.asarray(rgb)*np.exp(rng.normal(0., .035, (m*m, 1)))
        mesh.add(np.stack([x, y, z], -1), n, np.stack([x, y], -1), tone, kind, f, .93)

    def rib(self, mesh, xy, rgb, rng, wide=.20, deep=.26, count=14, z=None):
        """A moulded rib under the skin along points of the plan."""
        xy = np.asarray(xy, float)
        if len(xy) == 2:         # closer at both ends, for there it is steep
            xy = xy[0]+(xy[1]-xy[0])*(.5-.5*np.cos(np.linspace(0., np.pi, count)))[:, None]
        z = self.height(*xy.T) if z is None else np.asarray(z, float)
        path = np.column_stack([xy, z])
        d = unit(np.gradient(path, axis=0))
        side = unit(np.cross(d, UP))
        down = unit(np.cross(d, side))
        down = np.where(down[:, 2:] > 0., -down, down)
        w = .5*wide
        half = [(w, -.10), (w, .30*deep), (.62*w, .42*deep), (.50*w, .60*deep), (.44*w, .86*deep)]
        points = [*half, (0., deep), *((-a, b) for a, b in half[::-1])]
        run(mesh, points, path, side, down, rgb, rng, group=3, spread=.04)


def boss(mesh, at, size, rgb, rng, petals=7, kind='latten', rough=.45):
    """A round of leaves where ribs meet, seen from below."""
    n, m = 4*petals, 6
    a, t = np.meshgrid(np.arange(n+1)*2.*np.pi/n, np.linspace(0., 1., m), indexing='ij')
    r = size*np.sin(.5*np.pi*t**.8)*(1.+.16*np.cos(petals*a)*t)
    z = -.62*size*np.cos(.5*np.pi*t)-.10*size*np.cos(petals*a+1.)*np.sin(np.pi*t)
    q = np.stack([r*np.cos(a), r*np.sin(a), z], -1)
    w = unit(np.stack([r*np.cos(a), r*np.sin(a), 1.3*z-.02], -1))
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n), np.arange(m-1), indexing='ij'))
    k = i*m+j
    f = np.concatenate([np.stack([k, k+m, k+m+1], 1), np.stack([k, k+m+1, k+1], 1)])
    tone = np.asarray(rgb)*(.62+.38*(.5-.5*np.cos(petals*a+1.)))[..., None]
    mesh.add(q+np.asarray(at, float), w, q[..., :2], np.broadcast_to(tone, q.shape), kind, f, rough)


# Windows

def splay(mesh, at, along, out, o, deep, grow, rgb, rng, down=.55, count=11):
    """The slanting sides between the glass and the inner face of a wall. out
    points into the room, deep is how far that is."""
    along, out = unit(along), unit(out)
    high = o.top-o.spring
    q, away = bend(o.half, high, count) if o.rise is not None else (np.array([[-o.half, 0.], [o.half, 0.]]), np.array([[-1., 1.], [1., 1.]]))
    flip = np.array([-1., 1.])
    low = np.linspace(o.sill-down-o.spring, 0., max(2, int((o.spring-o.sill+down)/.55)+1))[:-1]
    jamb = np.stack([np.full(len(low), -o.half), low], 1)
    side = np.tile([-1., 0.], (len(low), 1))
    q, away = np.concatenate([jamb, q, jamb[::-1]*flip]), np.concatenate([side, away, side[::-1]*flip])
    path = np.asarray(at, float)+q[:, :1]*along+(q[:, 1:]+o.spring)*UP
    a = away[:, :1]*along+away[:, 1:]*UP
    run(mesh, [(grow, deep), (0., -.02)], path, a, out, rgb, rng, spread=.05)
    # and the sill, which falls towards the room
    x0, x1 = o.half, o.half+grow
    c = np.asarray(at, float)
    p = [c+along*x+UP*(o.sill-h)+out*d for x, h, d in ((-x0, 0., -.02), (x0, 0., -.02), (x1, down, deep), (-x1, down, deep))]
    kit.flat(mesh, np.array(p)[::1 if np.dot(np.cross(along, out), UP) > 0. else -1], np.asarray(rgb)*.96, 'limestone')
