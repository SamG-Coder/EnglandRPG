"""Roofs of clay tiles, and a few of cleft oak boards.

A roof is laid from strips that run from the eaves to the ridge. The whole city
shares them, so they have only a form. What a single tile looks like is worked
out where it lies (shaders/looks.glsl), from the number of its roof that Look
makes here. In every second course a strip sticks out by half a tile and locks
into the next one."""
from typing import NamedTuple

import numpy as np

import kit
import weather
from kit import OAK, UP

PITCH = np.radians(50.)
GAUGE, TILE = .09, .163
COURSES = (47, 50, 53, 56, 59, 62)
FIRED = np.array([.325, .134, .067])
# The same as in looks.glsl: orange, red, brown red, brown, buff, burnt too
# long, and the grey of old oak.
CLAYS = np.array([[.350, .140, .064], [.285, .105, .060], [.232, .112, .070], [.198, .124, .084],
                  [.385, .232, .132], [.152, .093, .068], [.225, .200, .170]])
WORN = np.array([.172, .142, .108])
BOARDS, COBBLES = 6, 7
X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])


class Look(NamedTuple):
    """What a roof is made of, and what the years have done to it."""
    kind: int
    age: int = 3
    moss: int = 1
    mend: int = 0
    own: int = 1

    def number(self):
        return int(self.kind | self.age << 3 | self.moss << 6 | self.mend << 8 | self.own << 10)

    def tone(self):
        """The colour of the whole from far away."""
        old = .62*self.age/7.
        green = .30*self.moss/3.
        c = CLAYS[self.kind]*(1.-old)+WORN*old
        return c*(1.-green)+np.array([.062, .070, .026])*green


def draw(rng, boards=False):
    kind = BOARDS if boards else int(rng.choice(6, p=[.21, .25, .22, .16, .06, .10]))
    return Look(kind, int(rng.choice(8, p=[.05, .11, .15, .17, .17, .15, .12, .08])),
                int(rng.choice(4, p=[.27, .34, .26, .13])), int(rng.choice(4, p=[.30, .34, .23, .13])),
                int(rng.integers(1, 64)))


def unlike(a, b):
    """How far apart two roofs look, about one for a red and a brown one."""
    far = np.linalg.norm(np.log(a.tone()/b.tone()))*1.3
    return far+.10*abs(a.age-b.age)+.12*abs(a.moss-b.moss)+.10*abs(a.mend-b.mend)+(.6 if a.own != b.own else 0.)


def choose(rng, near, boards=.05):
    """A look that none of the roofs round it has."""
    boards = rng.random() < boards
    best, most = None, -1.
    for _ in range(16):
        it = draw(rng, boards)
        gap = min((unlike(it, other) for other in near), default=9.)
        if gap > most:
            best, most = it, gap
        if gap > 1.25:
            break
    return best


class Strip:
    """Some tiles side by side, from the eaves to the ridge. Its place is the
    lower left corner for somebody who looks at the slope. rise is what it goes
    up for each metre along the house and across it, beyond the pitch."""

    def __init__(self, count, courses, x, y, z, turned, first, last, soot=False):
        self.count, self.courses, self.first, self.last = count, courses, first, last
        self.at, self.turned, self.soot = np.array([x, y, z], float), turned, soot
        self.rise = np.zeros(2)

    def name(self, look, v, near=True):
        what = 'Boards' if look.kind == BOARDS else 'Tiles'
        if not near:
            return f'Far {what.lower()} {self.courses} {self.count} {v}'
        ends = 'L'*self.first+'R'*self.last+'S'*self.soot
        return f'{what} {self.courses} {self.count}{ends} {0 if self.soot else v}'

    def make(self, look, rng, near=True):
        boards = look.kind == BOARDS
        if near:
            return tiling(self.count, self.courses, rng, self.first, self.last, self.soot, boards)
        return sheets(self.count, self.courses, rng, boards)

    def joined(self, mesh, look, rng, start):
        """Put it into the mesh of a house that is copied whole and only seen from
        afar."""
        v, f = sheets(self.count, self.courses, rng, look.kind == BOARDS, start, self.soot).arrays()
        v = v.copy()
        if self.turned:
            v[:, [0, 1, 3, 4]] *= -1.
        v[:, 2] += v[:, :2]@self.rise
        v[:, :3] += self.at
        out = kit.Mesh()
        out.parts, out.faces, out.count = [v], [f], len(v)
        mesh.join(out)


def cuts(wide, over, rng):
    """How many tiles each strip of a roof has, and where the strips meet."""
    left = max(1, int(round((wide+2.*over)/TILE)))
    x0 = .5*(wide-left*TILE)
    counts = []
    while left:
        fits = [c for c in (4, 5, 6, 7) if left == c or left-c >= 4]
        # Two of one kind do not lie side by side.
        fits = [c for c in fits if c != counts[-1]] or fits if counts else fits
        counts.append(int(rng.choice(fits)) if fits else left)
        left -= counts[-1]
    return counts, x0+TILE*np.concatenate([[0], np.cumsum(counts)])


def lay(counts, knots, front, back, low, courses):
    """The strips of both slopes."""
    out, end = [], len(counts)-1
    for k, c in enumerate(counts):
        out.append(Strip(c, courses, knots[k], front, low, False, k == 0, k == end))
        out.append(Strip(c, courses, knots[k+1], back, low, True, k == end, k == 0))
    return out


def under(mesh, knots, front, back, mid, low, ridge, soffit, beneath=.06):
    """The boards and battens below the tiles."""
    for y0, s in ((front, 1.), (back, -1.)):
        for a, b in zip(knots[:-1], knots[1:]):
            q = np.array([[a, y0, low], [b, y0, low], [b, mid, ridge], [a, mid, ridge]])
            q = q if s > 0. else q[::-1]
            kit.flat(mesh, q-UP*.012, [.16, .12, .085], 'timber')
            kit.flat(mesh, q[::-1]-UP*beneath, OAK*soffit, 'timber', uv=None)
            edge = np.array([[a, y0, low-beneath], [b, y0, low-beneath], [b, y0, low-.012], [a, y0, low-.012]])
            kit.flat(mesh, edge if s > 0. else edge[::-1], OAK, 'timber')


def verge(mesh, edge, n, mid, run, low, ridge, oak, rng):
    """The bargeboards close the actual ends of the strips, even when a
    whole number of tiles leaves rather more overhang on one house."""
    x = edge-.025*n[0]
    a = np.array([[x, mid-run, low-.075], [x, mid+run, low-.075]])
    b = np.array([[x, mid, ridge-.075]]*2)
    kit.beams(mesh, a, b, .175, .061, oak, rng, up=n, cuts=10, edge=.008,
              hewn=.004, checks=1.3, wander=.001)


def tiling(count, courses, rng, first=False, last=False, sooty=False, boards=False, start=0):
    """A strip on its slope. sooty ones lie below a smoke louvre. start is the
    number of its first cell in the chart."""
    mesh = kit.Mesh()
    c, s = np.cos(PITCH), np.sin(PITCH)
    slope, normal = np.array([0., c, s]), np.array([0., -s, c])
    rows, gauge = (courses//2, 2.*GAUGE) if boards else (courses, GAUGE)
    lap, thick = (.075, .012) if boards else (.035, .0155)
    x, wide, i, j = [], [], [], []
    for row in range(rows):
        shift = .5*TILE*(row % 2)
        if boards:
            k = max(2, int(round(count*TILE/.135)))
            share = np.cumsum(rng.uniform(.6, 1.5, k))
            line = np.concatenate([[0.], share/share[-1]])*count*TILE+shift
        else:
            line = np.arange(count+1)*TILE+shift
        if row % 2 and last:
            line[-1] = count*TILE
        if row % 2 and first:
            line = np.concatenate([[0.], line])
        x.append(line[:-1])
        wide.append(np.diff(line)-(.006 if boards else .004))
        i.append(np.arange(len(line)-1))
        j.append(np.full(len(line)-1, row))
    x, wide, i, j = (np.concatenate(q) for q in (x, wide, i, j))
    keep = wide > .02
    x, wide, i, j = x[keep], wide[keep], i[keep], j[keep]
    k = len(x)
    d, seen = j*gauge, gauge+lap
    a = rng.normal(0., .0046, k)
    slipped = rng.random(k) < .012
    a[slipped] -= rng.uniform(.012, .035, slipped.sum())
    yaw = rng.normal(0., .013, k)
    lift = thick*2.4+np.abs(rng.normal(0., .0046, k))
    dark = np.exp(rng.normal(0., .03, k))
    if sooty:
        below = (courses*GAUGE-d)/(.55+.5*rng.random(k))
        off = (x+.5*wide-.5*count*TILE)/.33
        w = np.clip(.86*np.exp(-below*below-off*off)+rng.normal(0., .05, k), 0., .9)
        dark = dark*(1.-w)+w*(weather.SOOT[0]/FIRED[0])
    tone = dark[:, None]*(OAK if boards else FIRED)
    kind = 'timber' if boards else 'clay'
    lo = d-.01+a
    camber = rng.normal(.0010, .0014, k) if boards else rng.normal(.0036, .0019, k)
    cols = []
    for f, h in ((0., 0.), (.5, 1.), (1., 0.)):
        px = x+f*wide
        for q, e in ((lo, lift), (lo+seen, lift-thick*seen/gauge*.98)):
            p = np.zeros((k, 3))
            p[:, 0] = px-yaw*(q-lo)
            cols.append(p+(q+yaw*(px-x))[:, None]*slope+(e+h*camber)[:, None]*normal)
    lip = [cols[t]-normal*thick for t in (0, 2, 4)]
    top = np.stack(cols, 1)
    bend = 4.*camber/wide
    n = np.stack([kit.unit(normal+f*bend[:, None]*X) for f in (-1., -1., 0., 0., 1., 1.)], 1)
    high = (rows-1-j)*(2 if boards else 1)
    cell = kit.cells(kind, start+i, high)
    uv = np.stack([cell+np.stack([f*wide, np.full(k, g*seen)], 1) for f in (0., .5, 1.) for g in (0., 1.)], 1)
    t = np.array([[0, 2, 3], [0, 3, 1], [2, 4, 5], [2, 5, 3]])
    col = np.broadcast_to(tone[:, None], top.shape)
    # Dirt and shade gather under the lip of the next course.
    shade = np.array([1.08, .46]*3)[None, :, None]*np.exp(rng.normal(0., .05, (k, 6, 1)))
    number = np.arange(k)[:, None, None]
    mesh.add(top, n, uv, col*shade, kind, t[None]+number*6, .9)
    front = np.stack([*lip, cols[0], cols[2], cols[4]], 1)
    t = np.array([[0, 1, 4], [0, 4, 3], [1, 2, 5], [1, 5, 4]])
    mesh.add(front, np.broadcast_to(-slope, front.shape), uv, col*.92, kind, t[None]+number*6, .9)
    return mesh


def sheets(count, courses, rng, boards=False, start=0, sooty=False):
    """The same strip for a roof that nobody comes near to: each course is one
    sheet, and the shader cuts it into tiles."""
    mesh = kit.Mesh()
    c, s = np.cos(PITCH), np.sin(PITCH)
    slope, normal = np.array([0., c, s]), np.array([0., -s, c])
    k, gauge = (courses//2, 2.*GAUGE) if boards else (courses, GAUGE)
    lap, thick = (.075, .012) if boards else (.035, .0155)
    j = np.arange(k)
    lo, seen = j*gauge-.01+rng.normal(0., .004, k), gauge+lap
    lift = thick*2.4+np.abs(rng.normal(0., .004, (k, 2)))
    wide, kind = count*TILE, 'timber' if boards else 'clay'
    top = np.zeros((k, 4, 3))
    for q, (x, up) in enumerate(((0., 0.), (wide, 0.), (wide, 1.), (0., 1.))):
        side = 1 if x else 0
        top[:, q] = (lo+up*seen)[:, None]*slope+(lift[:, side]-up*thick*seen/gauge*.98)[:, None]*normal
        top[:, q, 0] = x
    # One cell of the chart for each tile, half of one on in every second course.
    metre = np.asarray(kit.METRES[kind])
    first = start+.5*(j % 2)
    high = (k-1-j)*(2 if boards else 1)
    u = kit.LOOKS+kit.CELL*np.stack([first, first+count, first+count, first], 1)
    v = kit.LOOKS+kit.CELL*high[:, None]+np.array([.02, .02, .02+seen/metre[1], .02+seen/metre[1]])
    uv = np.stack([u*metre[0], v*metre[1]], -1)
    dark = np.exp(rng.normal(0., .03, k))
    if sooty:
        dark = dark*(1.-.6*np.exp(-((k-1-j)*gauge/.8)**2))
    tone = dark[:, None, None]*(OAK if boards else FIRED)
    shade = np.array([1.06, 1.06, .52, .52])[None, :, None]
    quad = np.array([[0, 1, 2], [0, 2, 3]])[None]+j[:, None, None]*4
    mesh.add(top, np.broadcast_to(normal, top.shape), uv, tone*shade, kind, quad, .9)
    lip = np.stack([top[:, 0]-normal*thick, top[:, 1]-normal*thick, top[:, 1], top[:, 0]], 1)
    mesh.add(lip, np.broadcast_to(-slope, lip.shape), uv, np.broadcast_to(tone*.9, lip.shape), kind, quad, .9)
    return mesh


def crest(mesh, a, b, y, z, rng, look=Look(1)):
    """What covers the ridge along x: bent tiles a foot long, on a bed of mortar
    that shows at their joints and squeezes out below them, or two boards."""
    if look.kind == BOARDS:
        k = max(1, int(round((b-a)/2.6)))
        cut = np.linspace(a, b, k+1)
        for s in (-1., 1.):
            p = np.stack([cut[:-1], np.full(k, y+s*.075), np.full(k, z+.055-.075*np.tan(PITCH)*.8+.03)], 1)
            q = p.copy()
            q[:, 0] = cut[1:]
            kit.beams(mesh, p, q, .19, .024, kit.paint(look.tone(), rng, k, .14, .01), rng,
                      up=kit.unit(np.array([0., s*.72, .69])), cuts=6, hewn=.003, checks=1.)
        # the end of the ridge tree between them
        for x in (a+.03, b-.03):
            kit.boxes(mesh, [[x, y, z-.015]], [.03, .075, .075], OAK*.8, rng, kind='timber')
        return
    k = max(2, int(round((b-a)/.335)))
    cut = np.linspace(a, b, k+1)
    side = np.array([-.118, -.088, -.046, 0., .046, .088, .118])
    drop = np.array([.137, .078, .024, 0., .024, .078, .137])*np.tan(PITCH)/1.19
    bend = np.arctan(np.gradient(drop, side))
    n = np.stack([0.*bend, np.sin(bend), np.cos(bend)], 1)

    def shell(x0, x1, grow, up, rgb, kind, rough):
        m = len(x0)
        p = np.zeros((m, 2, 7, 3))
        p[..., 0] = np.stack([x0, x1], 1)[..., None]
        p[..., 1] = y+side*grow[:, None, None]+rng.normal(0., .004, (m, 2, 1))
        p[..., 2] = z+.052+up[..., None]-drop*grow[:, None, None]
        q = np.arange(6)
        quad = np.concatenate([np.stack([q, q+7, q+8], 1), np.stack([q, q+8, q+1], 1)])
        mesh.add(p.reshape(m, 14, 3), np.broadcast_to(np.concatenate([n, n]), (m, 14, 3)),
                 np.stack([p[..., 0], np.broadcast_to(side*1.4, p.shape[:3])], -1).reshape(m, 14, 2)+rng.uniform(0., 3., (m, 1, 2)),
                 np.broadcast_to(rgb[:, None], (m, 14, 3)), kind, quad[None]+np.arange(m)[:, None, None]*14, rough)
        return p

    up = rng.normal(0., .0045, (k, 2))
    fired = kit.paint(CLAYS[look.kind]*.45+look.tone()*.62, rng, k, .13, .05)
    new = rng.random(k) < .02+.05*look.mend
    fired[new] = kit.paint(CLAYS[(look.kind+1+look.own % 4) % BOARDS], rng, int(new.sum()), .15, .05)
    p = shell(cut[:-1]+.004, cut[1:]-.004, np.ones(k), up, fired, 'clay', .9)
    for e, sign in ((0, -1.), (1, 1.)):
        rim = np.concatenate([p[:, e], p[:, e]-n*.017], 1)
        q = np.arange(6)
        quad = np.concatenate([np.stack([q, q+1, q+8], 1), np.stack([q, q+8, q+7], 1)])
        quad = quad if sign < 0. else quad[:, ::-1]
        mesh.add(rim, np.broadcast_to([sign, 0., 0.], rim.shape), rim[..., :2], np.broadcast_to(fired[:, None]*.8, rim.shape),
                 'clay', quad[None]+np.arange(k)[:, None, None]*14, .95)
    lime = kit.paint([.33, .30, .25], rng, k+1, .16, .03)
    x = cut+rng.normal(0., .003, k+1)
    shell(x-.012, x+.012, np.full(k+1, .965)+rng.normal(0., .012, k+1), np.full((k+1, 2), -.004), lime, 'lime_mortar', .95)
    for s in (-1., 1.):
        q = np.linspace(a, b, 3*k+1)
        lip = .013+np.abs(rng.normal(0., .010, len(q)))
        inner = np.stack([q, np.full(len(q), y+s*.108), np.full(len(q), z+.052-drop[0]+.012)], 1)
        outer = np.stack([q, y+s*(.118+lip), z+.046-drop[0]-lip*np.tan(PITCH)], 1)
        i = np.arange(3*k)
        m = len(q)
        quad = np.concatenate([np.stack([i, i+m, i+m+1], 1), np.stack([i, i+m+1, i+1], 1)])
        mesh.add(np.concatenate([inner, outer]), np.broadcast_to(kit.unit(np.array([0., s*.6, .8])), (2*m, 3)),
                 np.concatenate([inner, outer])[:, :2], np.array([.30, .27, .225])*np.exp(rng.normal(0., .10, (2*m, 1))),
                 'lime_mortar', quad if s < 0. else quad[:, ::-1], .95)
