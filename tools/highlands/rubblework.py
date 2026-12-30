"""Walls of field and quarry stone as the masons of the Highlands laid them:
rough blocks brought to a level now and then, wedged with small pieces and set
in lime. Every stone has a shape of its own."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import evenly  # noqa: E402
import kit  # noqa: E402
import stone  # noqa: E402
import surfaces  # noqa: E402, F401
from kit import UP, unit  # noqa: E402
from quick import noise  # noqa: E402

if kit.KIND['crag'] not in kit.STONES:
    kit.STONES.append(kit.KIND['crag'])          # so that rain and moss find it, see weather.age

# The rock of the shore, sandstone and conglomerate: red-brown, plum and pinkish
# grey, some of it dark, some pale, and grey-green schist out of the burns.
TONES = np.array([[.235, .152, .120], [.200, .142, .134], [.285, .222, .202], [.272, .218, .172], [.212, .194, .180], [.132, .098, .080],
                  [.360, .298, .268], [.205, .195, .152]])
SHARE = np.array([.29, .17, .15, .14, .08, .10, .03, .04])
DRESSED = np.array([.330, .262, .238])           # tooled freestone for arches and corners
MORTAR = np.array([.285, .235, .180])
COURSE, BLOCK = (.11, .32), (.17, .62)           # how high and how long most of them are


def field(s, z, seed):
    """How far the beds and the joints wander at a place of the wall."""
    p = np.stack([np.ravel(s), np.ravel(z), 0.*np.ravel(s)+.37*seed], 1)
    a = .115*(noise(p, .92, 611)-.5)+.060*(noise(p, .34, 612)-.5)
    b = .120*(noise(p, 1.15, 613)-.5)+.052*(noise(p, .38, 614)-.5)
    return a.reshape(np.shape(s)), b.reshape(np.shape(s))


def beds(low, high, rng, course):
    z = [low]
    while z[-1] < high-.02:
        rise = rng.uniform(*course)
        z.append(high if high-z[-1]-rise < .10 else z[-1]+rise)
    return np.array(z)


def spans(length, a, b, openings, top):
    """What is left of a course between two heights."""
    out = [(0., length)]
    if top is not None:
        s = np.linspace(0., length, max(9, int(length/.1)))
        on = np.where(np.asarray(top(s)) > .5*(a+b))[0]
        out = [(s[q[0]], s[q[-1]]) for q in np.split(on, np.where(np.diff(on) > 1)[0]+1) if len(q) > 1]
    for o in openings:
        if o.sill >= b or o.top <= a:
            continue
        at = np.clip([a, .5*(a+b), b], o.sill+1e-3, max(o.top-1e-3, o.sill+1e-3))
        w = float(np.max(o.width(at, o.ring if o.ring >= .05 else 0.)))
        if w <= 0.:
            continue
        cut = []
        for p, q in out:
            if o.at-w > p+.02:
                cut.append((p, min(q, o.at-w)))
            if o.at+w < q-.02:
                cut.append((max(p, o.at+w), q))
        out = sorted({q for q in cut if q[1]-q[0] > .03})
    return out


def laid(length, low, high, rng, openings=(), top=None, course=COURSE, block=BLOCK):
    """The places of the stones: from where to where along and up."""
    z = beds(low, high, rng, course)
    rows, small = [], []
    for a, b in zip(z[:-1], z[1:]):
        rise = b-a
        for p, q in spans(length, a, b, openings, top):
            s = p
            while s < q-1e-3:
                w = rng.uniform(*block)*(.70+1.5*rise)
                w = q-s if q-s-w < .16 else w
                kind = rng.random()
                if rise > .21 and kind < .15:            # two thin ones make up the course
                    c = a+rise*rng.uniform(.34, .66)
                    rows += [(s, s+w, a, c), (s, s+w, c, b)]
                elif rise > .17 and kind < .32 and w > .30:       # one beside two small ones
                    t = s+w*rng.uniform(.58, .74)
                    c = a+rise*rng.uniform(.38, .62)
                    rows += [(s, t, a, b), (t, s+w, a, c), (t, s+w, c, b)]
                else:
                    rows.append((s, s+w, a, b))
                    if kind > .84 and w > .24:           # a sliver under it, to bring it to its level
                        h, t = rng.uniform(.018, .042), rng.uniform(.10, .7)*w
                        small.append((s+t, s+t+rng.uniform(.07, .16), a-.5*h, a+.5*h))
                    if kind > .36:                       # a wedge in the joint after it
                        h = rng.uniform(.03, .08)
                        small.append((s+w-.5*h*rng.uniform(.7, 1.3), s+w+.5*h*rng.uniform(.7, 1.3), *(a+rise*rng.uniform(.0, .8)+np.array([0., h*.8]))))
                s += w
    return np.array(rows).reshape(-1, 4), np.array(small).reshape(-1, 4)


def stones(mesh, shape, box, rng, seed, fine, tones=TONES, share=SHARE, proud=(.000, .020), gap=(.006, .016), kind='crag'):
    """The stones at these places. Fine ones (2) have a face with its own dents, the
    plainer ones (1) are for where nobody stands before them, and the plainest (0),
    without a rim, for what is only seen from afar."""
    k = len(box)
    if not k:
        return
    wide, tall = box[:, 1]-box[:, 0], box[:, 3]-box[:, 2]
    mid = .5*np.stack([box[:, 0]+box[:, 1], box[:, 2]+box[:, 3]], 1)
    half = .5*np.stack([wide, tall], 1)-rng.uniform(*gap, (k, 2))
    half = np.maximum(half, .014)
    # Corners struck off, each by its own measure, and rounded once more.
    cut = np.minimum(rng.lognormal(-2.10, .66, (k, 4, 2)), .85)*half[:, None]
    cut = np.minimum(cut, half.min(1)[:, None, None]*1.15)
    sign = np.array([[1, 1], [-1, 1], [-1, -1], [1, -1]], float)
    # no stone is a rectangle
    corner = sign*half[:, None]*(1.+np.clip(rng.normal(.01, .075, (k, 4, 2)), -.17, .08))
    one, two = corner.copy(), corner.copy()
    one[:, [0, 2], 1] -= (sign*cut)[:, [0, 2], 1]
    two[:, [0, 2], 0] -= (sign*cut)[:, [0, 2], 0]
    one[:, [1, 3], 0] -= (sign*cut)[:, [1, 3], 0]
    two[:, [1, 3], 1] -= (sign*cut)[:, [1, 3], 1]
    ring = np.stack([one, two], 2).reshape(k, 8, 2)
    for r in (.16, .22)[:2 if fine > 1 else 1]:
        ahead = np.roll(ring, -1, 1)
        ring = np.stack([(1.-r)*ring+r*ahead, r*ring+(1.-r)*ahead], 2).reshape(k, -1, 2)
    ring = ring[:, ::2]
    n = ring.shape[1]
    lean = rng.normal(0., .10, (k, 2))*np.minimum(1., .3/np.maximum(wide, tall))[:, None]
    out = rng.uniform(*proud, k)
    small = half.min(1)
    # From the joint over the worn edge onto the face.
    if fine > 1:
        steps = [(1., -.045), (1.-np.minimum(.013/small, .15), None), (1.-np.minimum(.062/small, .50), None)]
    else:
        steps = [(1., -.045), (1.-np.minimum(.022/small, .25), None)] if fine else [(1.-np.minimum(.010/small, .12), None)]
    body, deep = [], []
    for j, (r, d) in enumerate(steps):
        q = ring*(r[:, None, None] if np.ndim(r) else r)
        if d is None:
            d = out[:, None]+(q*lean[:, None]).sum(2)
            if fine > 1:
                d = d-(.008 if j == 1 else 0.)
            d = np.maximum(d, -.010)
        body.append(q)
        deep.append(np.broadcast_to(d, (k, n)))
    body.append(0.*ring[:, :1])
    deep.append(out[:, None])
    q = np.concatenate(body, 1)+mid[:, None]
    d = np.concatenate(deep, 1).astype(float)
    a, b = field(q[..., 0], q[..., 1], seed)
    s, z = q[..., 0]+a, q[..., 1]+b
    face = d > -.0099
    p = np.stack([s.ravel(), z.ravel(), np.zeros(s.size)+.71*seed], 1)
    if fine > 1:
        dent = .024*(noise(p, .13, 615)-.5)+.012*(noise(p, .047, 616)-.5)+.006*(noise(p, .018, 617)-.5)
        d = d+face*dent.reshape(s.shape)
    v = shape.at(s, z, d)
    m = v.shape[1]
    rings = len(steps)
    i, j = np.meshgrid(np.arange(rings-1), np.arange(n), indexing='ij')
    i, j = i.ravel(), j.ravel()
    o, w = i*n+j, i*n+(j+1) % n
    f = np.concatenate([np.stack([o, w, w+n], 1), np.stack([o, w+n, o+n], 1),
                        np.stack([(rings-1)*n+np.arange(n), (rings-1)*n+(np.arange(n)+1) % n, np.full(n, m-1)], 1)])
    if shape.turned:
        f = f[:, ::-1]
    e = np.cross(v[:, f[:, 1]]-v[:, f[:, 0]], v[:, f[:, 2]]-v[:, f[:, 0]])
    normal = np.zeros_like(v)
    for c in range(3):
        np.add.at(normal, (slice(None), f[:, c]), e)
    normal = unit(normal)
    along, front = shape.axes(s)
    normal = np.where((normal*front).sum(-1, keepdims=True) < -.2, front, normal)
    own = tones[rng.choice(len(tones), k, p=share)]*np.exp(rng.normal(0., .13, (k, 1)))*(1.+rng.normal(0., .022, (k, 1))*np.array([1., 0., -1.]))
    rgb = own[:, None]*np.exp(.42*(noise(p, .11, 618)-.5)+.34*(noise(p, .03, 619)-.5)).reshape(*s.shape, 1)
    rgb = rgb*np.where(d < -.008, .72, 1.)[..., None]
    turn, shift = np.where(rng.random(k) < .5, -1., 1.)[:, None], rng.uniform(0., 9., (k, 2))
    # its sides go on outward on the map, as if they were folded down
    far = np.maximum(np.linalg.norm(ring, axis=2, keepdims=True), 1e-6)
    open_ = np.zeros((k, m, 2))
    if fine:
        open_[:, :n] = ring/far*(d[:, n:2*n]-d[:, :n])[..., None]
    uv = np.stack([(s+open_[..., 0])*turn+shift[:, :1], z+open_[..., 1]+shift[:, 1:]], -1)
    mesh.add(v, normal, uv, np.clip(rgb, .01, .9), kind, f[None]+np.arange(k)[:, None, None]*m, .90)


def bedding(mesh, shape, length, low, high, rng, seed, openings=(), top=None, floor=None, cell=.17, tone=MORTAR):
    """The lime between them, thumbed in with stones and worn back unevenly."""
    nx, nz = max(2, int(np.ceil(length/cell)))+1, max(2, int(np.ceil((high-low)/cell)))+1
    s, z = np.meshgrid(np.linspace(0., length, nx), np.linspace(low, high, nz), indexing='ij')
    level = high if top is None else np.minimum(np.asarray(top(s[:, 0])), high)[:, None]
    z = np.minimum(z, level)
    keep = np.ones((nx-1, nz-1), bool)
    cs, cz = .5*(s[1:, 1:]+s[:-1, 1:]), .5*(z[1:, 1:]+z[1:, :-1])
    for o in openings:
        keep &= ~(abs(cs-o.at) < o.width(cz, .5*max(o.ring, .02))-.5*cell)
    keep &= z[1:, 1:]-z[1:, :-1] > 1e-3
    if floor is not None:
        keep &= z[1:, 1:] > floor(cs)-.4
    p = np.stack([s.ravel(), z.ravel(), 0.*s.ravel()+.51*seed], 1)
    # A hundred years of rain have taken it back behind the faces of the stones.
    d = -.017+.020*(noise(p, .60, 621)-.5)+.014*(noise(p, .16, 622)-.5)
    v = shape.at(s, z, np.minimum(d, .001).reshape(s.shape)).reshape(-1, 3)
    front = np.broadcast_to(shape.axes(s)[1], s.shape+(3,)).reshape(-1, 3)
    i, j = np.where(keep)
    q = i*nz+j
    f = np.concatenate([np.stack([q, q+nz, q+nz+1], 1), np.stack([q, q+nz+1, q+1], 1)])
    if shape.turned:
        f = f[:, ::-1]
    rgb = tone*np.exp(.5*(noise(p, .8, 623)-.5)+.45*(noise(p, .12, 624)-.5))[:, None]
    if len(f):
        lean = unit(front+rng.normal(0., .05, front.shape))
        # A new piece of the map every other foot. Where one ends lies behind the stones.
        n = max(1, int(.70/cell))
        use, uv, f = evenly.islands(f, np.tile((i//n)*4096+j//n, 2), np.stack([s.ravel(), z.ravel()], 1), 625+seed, False)
        mesh.add(v[use], lean[use], uv, rgb[use], 'lime_mortar', f, .95)


def face(mesh, shape, length, low, high, rng, openings=(), top=None, floor=None, near=2.2, course=COURSE, block=BLOCK,
         tone=DRESSED, arches=1, rims=2.6, **more):
    """One side of a wall. floor gives the height of the ground at a distance along
    it: what lies deeper in the earth is left out, and so high above it the
    stones are fine."""
    seed = int(rng.integers(1, 900))
    big, small = laid(length, low, high, rng, openings, top, course, block)
    for box, proud in ((big, (.000, .020)), (small, (-.006, .008))):
        if not len(box):
            continue
        ground = np.full(len(box), low) if floor is None else np.asarray(floor(.5*(box[:, 0]+box[:, 1])), float)
        above = box[:, 3] > ground-.16
        high_ = box[:, 2]-ground
        # He can come close to the lowest, and see the rim of those over them.
        how = np.where(high_ < near, 2, np.where(high_ < near+rims, 1, 0))
        how = np.minimum(how, 1) if box is small else how
        # The wedges of a wall that is only seen from afar are not seen at all.
        for k in (2, 1) if box is small else (2, 1, 0):
            stones(mesh, shape, box[above & (how == k)], rng, seed, k, proud=proud, gap=(.002, .008) if box is big else (.000, .003), **more)
    bedding(mesh, shape, length, low, high, rng, seed, openings, top, floor, .17 if near > 0. else .30)
    if isinstance(shape, stone.Flat):
        for o in openings:
            if o.ring >= .05:
                stone.frame(mesh, shape.origin, shape.along, shape.out, o, rng, tone, orders=arches, foot=.26)


class Flat(stone.Flat):
    """A straight wall that may lean back: so much for each metre below a height."""

    def __init__(self, origin, along, out, batter=0., up_to=0.):
        super().__init__(origin, along, out)
        self.batter, self.up_to = batter, up_to

    def at(self, s, z, d):
        return super().at(s, z, d+self.batter*np.maximum(self.up_to-z, 0.))


class Round(stone.Round):
    """The same round a tower. start is where its first metre lies, as an angle."""

    def __init__(self, centre, radius, start=0., batter=0., up_to=0.):
        super().__init__(centre, radius)
        self.start, self.batter, self.up_to = start, batter, up_to

    def axes(self, s):
        a = self.start+s/self.radius
        r = np.stack([np.cos(a), np.sin(a), 0.*a], -1)
        return np.cross(UP, r), r

    def at(self, s, z, d):
        return super().at(s, z, d+self.batter*np.maximum(self.up_to-z, 0.))


def heads(mesh, a, b, wide, level, rng, tones=TONES, thick=(.07, .13), size=(.34, .72), lap=0., kind='crag'):
    """Rough slabs along the head of a wall from a to b, each laid by itself."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    long = np.linalg.norm(b-a)
    d = (b-a)/long
    side = np.array([-d[1], d[0]])
    s = 0.
    at, half, axes = [], [], []
    while s < long-1e-3:
        w = rng.uniform(*size)
        w = long-s if long-s-w < .2 else w
        parts = 1 if wide < .75 else int(np.ceil(wide/.62))
        cut = np.linspace(0., 1., parts+1)
        cut[1:-1] += rng.uniform(-.12, .12, parts-1)
        for p, q in zip(cut[:-1], cut[1:]):
            t = rng.uniform(*thick)
            c = a+d*(s+.5*w)+side*wide*(.5*(p+q)-.5)
            tilt = rng.normal(0., .035, 2)
            x = unit(np.append(d, tilt[0]))
            z = unit(np.cross(x, np.append(side, tilt[1])))
            at.append(np.append(c, level+.5*t+rng.uniform(-.012, .012)))
            half.append((.5*w-.004, .5*wide*(q-p)+lap*.5-.004, .5*t))
            axes.append(np.stack([x, np.cross(z, x), z], 1))
        s += w
    k = len(at)
    rough_slabs(mesh, np.array(at), np.array(half), np.array(axes), tones[rng.integers(len(tones), size=k)]*np.exp(rng.normal(0., .14, (k, 1))), rng, kind)


def rough_slabs(mesh, at, half, axes, rgb, rng, kind='crag'):
    """Split stones with broken edges: a flat box whose rim was knocked off by hand."""
    k = len(at)
    if not k:
        return
    a = np.linspace(0., 2.*np.pi, 25)[:-1]
    n = len(a)
    # a rounded oblong, as wide as the stone
    e = .30
    ring = np.stack([np.sign(np.cos(a))*abs(np.cos(a))**e, np.sign(np.sin(a))*abs(np.sin(a))**e], 1)
    out = ring[None]*(1.+.5*np.minimum(rng.normal(0., .055, (k, n, 1)), .02))*half[:, None, :2]
    rows = []
    for r, z in ((.55, -1.), (.94, -1.), (1., -.45), (1., .45), (.94, 1.), (.55, 1.)):
        inset = 1.-(1.-r)*np.minimum(1., .16/np.maximum(half[:, None, :2], .03))*2.
        jag = 1.+rng.normal(0., .016, (k, n, 1)) if abs(z) < 1. else 1.
        rows.append(np.concatenate([out*(inset if r > .6 else r)*jag, np.full((k, n, 1), 1.)*z*half[:, None, 2:]*(1.+rng.normal(0., .06 if abs(z) < 1. else .008, (k, n, 1)))], 2))
    rows += [np.stack([0.*half[:, 0], 0.*half[:, 0], q*half[:, 2]], 1)[:, None] for q in (1., -1.)]
    p = np.concatenate(rows, 1)
    v = np.einsum('kij,kvj->kvi', axes, p)+at[:, None]
    m = v.shape[1]
    i, j = np.meshgrid(np.arange(5), np.arange(n), indexing='ij')
    i, j = i.ravel(), j.ravel()
    o, w = i*n+j, i*n+(j+1) % n
    f = np.concatenate([np.stack([o, w, w+n], 1), np.stack([o, w+n, o+n], 1), np.stack([5*n+np.arange(n), 5*n+(np.arange(n)+1) % n, np.full(n, m-2)], 1),
                        np.stack([(np.arange(n)+1) % n, np.arange(n), np.full(n, m-1)], 1)])
    g = np.cross(v[:, f[:, 1]]-v[:, f[:, 0]], v[:, f[:, 2]]-v[:, f[:, 0]])
    normal = np.zeros_like(v)
    for c in range(3):
        np.add.at(normal, (slice(None), f[:, c]), g)
    q = v.reshape(-1, 3)
    tone = rgb[:, None]*np.exp(.45*(noise(q, .12, 631)-.5)+.35*(noise(q, .035, 632)-.5)).reshape(k, m, 1)
    uv = p[..., :2]+p[..., 2:]*.6+rng.uniform(0., 7., (k, 1, 2))
    mesh.add(v, unit(normal), uv, np.clip(tone, .01, .9), kind, f[None]+np.arange(k)[:, None, None]*m, .9)
