"""Limestone as it was laid in the villages of Torozos: rough blocks of the high plain in
mud, brought to a level now and then, with small wedges in the joints. Walls of houses
and yards, the corners of them, rough slabs on their heads, and lanes laid with flat
stones. Every stone has a shape of its own. Lengths are in metres, and a wall goes from
a to b with its outside on the right hand."""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import Voronoi

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import coat  # noqa: E402
import kit  # noqa: E402
import rubblework as rubble  # noqa: E402
import stone  # noqa: E402
from kit import UP, unit  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

# grey and white stone of the plain, some of it stained by red earth, and how often each comes
TONES = np.array([[.470, .425, .345], [.415, .375, .305], [.545, .500, .415], [.400, .335, .245], [.455, .380, .275], [.345, .310, .255], [.590, .550, .470]])
SHARE = np.array([.24, .20, .15, .15, .13, .08, .05])
DRESSED = np.array([.535, .480, .385])           # squared blocks of the same stone
MUD = np.array([.345, .255, .165])
LIME = np.array([.470, .420, .335])              # mortar of lime and sand in the walls of church and castle
DUST = np.array([.500, .395, .270])
COURSE, BLOCK = (.10, .27), (.15, .50)
# How a wall is made where people talk before it, for somebody who can stand before it, for
# one who sees it over another wall, for one who sees it from afar, and where nobody can.
CLOSE, NEAR, OVER, FAR, HIDDEN = range(-1, 4)
# how finely the edge of the mud is drawn in the first three
GRIT = {CLOSE: .0085, NEAR: .014, OVER: .024}


def right(d):
    return np.array([d[1], -d[0]])


def holes_of(cut):
    """Openings for the stones to stop at, from (left, right, low, high)."""
    return [stone.Opening(.5*(a+b), low, .5*(b-a), high, None, 0., 0.) for a, b, low, high in cut]


def face(mesh, a, b, low, high, rng, sight=NEAR, holes=(), top=None, floor=None, tone=MUD, course=COURSE, block=BLOCK, batter=0., tall=1.5, since=-9e9, wall=None, line=None, grit=None):
    """One side of a wall. high is its greatest height, top gives the height along it,
    floor the height of the ground, and below the height called since nobody sees it. wall is
    an adobe.Wall that stands on these stones from the height that line gives along it: it is
    built here too, as far as one comes near it, for its coat and the mud between the stones
    are one. Gives back how far the mud stands out at any place, if it was made so."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    long = float(np.hypot(*(b-a)))
    if long < .05 or high-low < .05:
        return None
    d = (b-a)/long
    out = right(d)
    shape = rubble.Flat(np.append(a, 0.), np.append(d, 0.), np.append(out, 0.), batter, low+2.)
    seed = int(rng.integers(1, 900))
    level = (lambda s: np.full(np.shape(s), low+.3)) if floor is None else floor
    if sight == HIDDEN:
        bed(mesh, shape, long, low, high, seed, holes, top, level, .8, np.asarray(tone)*1.25)
        return None
    coarse = 1. if sight <= NEAR else 1.25 if sight == OVER else 2.7
    s = np.linspace(0., long, 90)
    crest = high if line is None else min(high, float(np.max(line(s)))+.25)
    until = top if line is None else (line if top is None else lambda s: np.minimum(line(s), np.asarray(top(s), float)-.02))
    big, small = rubble.laid(long, low, crest, rng, holes, until, tuple(coarse*v for v in course), tuple(coarse*v for v in block))
    if len(small):
        # No wedge stands out at the end of the wall or into a hole of it.
        on = (small[:, 0] > .012) & (small[:, 1] < long-.012)
        for o in holes:
            w = o.half+o.ring+.012
            on &= (small[:, 1] < o.at-w) | (small[:, 0] > o.at+w) | (small[:, 3] < o.sill) | (small[:, 2] > o.top+o.ring)
        small = small[on]
    there = []
    for box, proud, gap in ((big, (-.002, .020), (.003, .009)), (small, (-.008, .008), (.000, .003))):
        if not len(box):
            continue
        ground = np.asarray(level(.5*(box[:, 0]+box[:, 1])), float)
        above = (box[:, 3] > ground-.14) & (box[:, 3] > since-.1)
        how = np.where(box[:, 2]-ground < tall, 3 if sight == CLOSE else 2, 1) if sight <= NEAR else np.full(len(box), 1 if sight == OVER else 0)
        how = np.minimum(how, 2 if sight == CLOSE else 1) if box is small else how
        for k in (3, 2, 1, 0) if box is big else (2, 1):
            some = box[above & (how == k)]
            # Half of the wedges do for a wall over which nobody bends.
            some = some[::4] if box is small and sight > NEAR else some[::3] if box is small and sight == NEAR else some
            if len(some):
                there.append(blocks(mesh, shape, some, rng, seed, k, proud, gap))
    if sight == FAR:
        bed(mesh, shape, long, low, crest, seed, holes, until, level, .40, tone)
        return None
    there.append(cornered(mesh, a, d, long))
    # Lime was struck off flush with the stones. Mud was left where the hand had put it.
    smear = 9. if tone is LIME or sight == OVER else .165 if sight == CLOSE else .225
    return coat.sheet(mesh, shape, long, low, high, seed, there, tone, grit or GRIT[sight], holes, top, level, line, wall, {CLOSE: .0015, NEAR: .0038}.get(sight, .0050), smear)


def blocks(mesh, shape, box, rng, seed, fine, proud, gap):
    """The stones at these places, each with a shape of its own. The finest (3) are for where
    people talk before them, (2) for where one can stand, (1) for what is seen over a wall
    and (0) for afar. Gives back their outlines and the planes of their faces."""
    k = len(box)
    wide, tall = box[:, 1]-box[:, 0], box[:, 3]-box[:, 2]
    mid = .5*np.stack([box[:, 0]+box[:, 1], box[:, 2]+box[:, 3]], 1)
    half = np.maximum(.5*np.stack([wide, tall], 1)-rng.uniform(*gap, (k, 2)), .014)
    # Corners struck off, each by its own measure, and rounded as the weather does it.
    cut = np.minimum(rng.lognormal(-2.10, .66, (k, 4, 2)), .85)*half[:, None]
    cut = np.minimum(cut, half.min(1)[:, None, None]*1.15)
    sign = np.array([[1, 1], [-1, 1], [-1, -1], [1, -1]], float)
    # no stone is a rectangle
    corner_ = sign*half[:, None]*(1.+np.clip(rng.normal(.01, .075, (k, 4, 2)), -.17, .08))
    one, two = corner_.copy(), corner_.copy()
    one[:, [0, 2], 1] -= (sign*cut)[:, [0, 2], 1]
    two[:, [0, 2], 0] -= (sign*cut)[:, [0, 2], 0]
    one[:, [1, 3], 0] -= (sign*cut)[:, [1, 3], 0]
    two[:, [1, 3], 1] -= (sign*cut)[:, [1, 3], 1]
    ring = np.stack([one, two], 2).reshape(k, 8, 2)
    for r in {3: (.20, .24, .25), 2: (.16, .22), 1: (.16, ), 0: (.16, )}[fine]:
        ahead = np.roll(ring, -1, 1)
        ring = np.stack([(1.-r)*ring+r*ahead, r*ring+(1.-r)*ahead], 2).reshape(k, -1, 2)
    ring = ring[:, ::2]
    if fine == 3:
        # Its rim is a little broken.
        a = np.linspace(0., 2.*np.pi, ring.shape[1], endpoint=False)
        ring = ring*(1.+.020*np.sin(3.*a+rng.uniform(0., 6., (k, 1)))+.014*np.sin(7.*a+rng.uniform(0., 6., (k, 1))))[..., None]
    n = ring.shape[1]
    lean = rng.normal(0., .10, (k, 2))*np.minimum(1., .3/np.maximum(wide, tall))[:, None]
    out, small = rng.uniform(*proud, k), half.min(1)
    # From the joint over the worn edge onto the face.
    steps = {3: [(1., -.045), (1.-np.minimum(.006/small, .10), .016), (1.-np.minimum(.018/small, .24), .006), (1.-np.minimum(.040/small, .42), .0), (.44, .0)],
             2: [(1., -.045), (1.-np.minimum(.013/small, .15), .008), (1.-np.minimum(.062/small, .50), 0.)],
             1: [(1., -.045), (1.-np.minimum(.022/small, .25), 0.)], 0: [(1.-np.minimum(.010/small, .12), 0.)]}[fine]
    body, deep = [], []
    for j, (r, low) in enumerate(steps):
        q = ring*(r[:, None, None] if np.ndim(r) else r)
        e = np.full((k, n), low) if low < 0. else np.maximum(out[:, None]+(q*lean[:, None]).sum(2)-low, -.022 if fine == 3 else -.010)
        body.append(q)
        deep.append(e)
    body.append(0.*ring[:, :1])
    deep.append(out[:, None])
    q = np.concatenate(body, 1)+mid[:, None]
    d = np.concatenate(deep, 1).astype(float)
    u, v = rubble.field(q[..., 0], q[..., 1], seed)
    s, z = q[..., 0]+u, q[..., 1]+v
    p = np.stack([s.ravel(), z.ravel(), np.zeros(s.size)+.71*seed], 1)
    if fine > 1:
        dent = .024*(noise(p, .13, 615)-.5)+.012*(noise(p, .047, 616)-.5)+.006*(noise(p, .018, 617)-.5)
        d = d+(d > -.040)*dent.reshape(s.shape)
    w = shape.at(s, z, d)
    m, rings = w.shape[1], len(steps)
    i, j = (v_.ravel() for v_ in np.meshgrid(np.arange(rings-1), np.arange(n), indexing='ij'))
    o, e = i*n+j, i*n+(j+1) % n
    f = np.concatenate([np.stack([o, e, e+n], 1), np.stack([o, e+n, o+n], 1), np.stack([(rings-1)*n+np.arange(n), (rings-1)*n+(np.arange(n)+1) % n, np.full(n, m-1)], 1)])
    f = f[:, ::-1] if shape.turned else f
    side = np.cross(w[:, f[:, 1]]-w[:, f[:, 0]], w[:, f[:, 2]]-w[:, f[:, 0]])
    normal = np.zeros_like(w)
    for c in range(3):
        np.add.at(normal, (slice(None), f[:, c]), side)
    normal = unit(normal)
    along, front = shape.axes(s)
    normal = np.where((normal*front).sum(-1, keepdims=True) < -.2, front, normal)
    own = TONES[rng.choice(len(TONES), k, p=SHARE)]*np.exp(rng.normal(0., .13, (k, 1)))*(1.+rng.normal(0., .022, (k, 1))*np.array([1., 0., -1.]))
    rgb = own[:, None]*np.exp(.42*(noise(p, .11, 618)-.5)+.34*(noise(p, .03, 619)-.5)).reshape(*s.shape, 1)
    rgb = rgb*np.where(d < -.025, .72, 1.)[..., None]
    turn, shift = np.where(rng.random(k) < .5, -1., 1.)[:, None], rng.uniform(0., 9., (k, 2))
    # its sides go on outward on the map, as if they were folded down
    far = np.maximum(np.linalg.norm(ring, axis=2, keepdims=True), 1e-6)
    open_ = np.zeros((k, m, 2))
    if fine:
        open_[:, :n] = ring/far*(d[:, n:2*n]-d[:, :n])[..., None]
    uv = np.stack([(s+open_[..., 0])*turn+shift[:, :1], z+open_[..., 1]+shift[:, 1:]], -1)
    mesh.add(w, normal, uv, np.clip(rgb, .01, .9), 'crag', f[None]+np.arange(k)[:, None, None]*m, .90)
    return np.stack([s[:, :n], z[:, :n]], -1), np.column_stack([s[:, -1], z[:, -1], out, lean])


def cornered(mesh, a, d, long):
    """The stones of corners that were set before, as far as they show on this side."""
    rings, planes = [], []
    turn = np.linspace(0., 2.*np.pi, 25)[:-1]
    oblong = np.stack([np.sign(np.cos(turn))*abs(np.cos(turn))**.30, np.sign(np.sin(turn))*abs(np.sin(turn))**.30], 1)
    for at, way, reach, low, high, out in getattr(mesh, 'corners', ()):
        q = at-a
        s = float(q@d)
        if abs(float(q@right(d))) > .02 or abs(way@d) < .98 or min(abs(s), abs(s-long)) > .03:
            continue
        s0, s1 = (s-.03, s+reach) if way@d > 0. else (s-reach, s+.03)
        mid, half = np.array([.5*(s0+s1), .5*(low+high)]), np.array([.5*(s1-s0), .5*(high-low)])
        rings.append(mid+oblong*half)
        planes.append((*mid, out, 0., 0.))
    return rings, planes


def bed(mesh, shape, long, low, high, seed, holes, top, floor, cell, tone):
    """The mud between them for a wall that is seen from afar. For others see coat.py."""
    if any(o.rise is not None for o in holes) and cell < .5:
        cell = min(cell, .11)
    s0 = np.linspace(0., long, max(2, int(np.ceil(long/cell)))+1)
    z0 = np.linspace(low, high, max(2, int(np.ceil((high-low)/cell)))+1)
    for o in holes:
        s0 = np.append(s0, [o.at-o.half, o.at+o.half])
        z0 = np.append(z0, [o.spring])
    s0, z0 = np.unique(np.round(s0[(s0 >= 0.) & (s0 <= long)], 4)), np.unique(np.round(z0[(z0 >= low) & (z0 <= high)], 4))
    s, z = np.meshgrid(s0, z0, indexing='ij')
    level = np.full(len(s0), high) if top is None else np.minimum(np.asarray(top(s0), float), high)
    z = np.minimum(z, level[:, None])
    cs, cz = .5*(s0[1:]+s0[:-1])[:, None], .5*(z0[1:]+z0[:-1])[None]
    keep = np.broadcast_to(z0[1:][None] > np.asarray(floor(cs[:, 0]), float)[:, None]-.3, (len(s0)-1, len(z0)-1)).copy()
    for o in holes:
        # Dressed stones stand round a hole with a ring, and it ends behind the middle of them.
        keep &= ~(abs(cs-o.at) < o.width(cz, .5*o.ring)) if o.ring else ~((abs(cs-o.at) < o.half) & (cz > o.sill) & (cz < o.spring))
    keep &= (z[1:, 1:]-z[1:, :-1] > 1e-4) | (z[:-1, 1:]-z[:-1, :-1] > 1e-4)
    p = np.stack([s.ravel()+.51*seed, z.ravel(), 0.*s.ravel()], 1)
    d = np.minimum(-.013+.026*(noise(p, .62, 621)-.5)+.022*(noise(p, .17, 622)-.5), .007)
    v = shape.at(s, z, d.reshape(s.shape)).reshape(-1, 3)
    along, front = shape.axes(s)
    along, front = (np.broadcast_to(q, s.shape+(3,)).reshape(-1, 3) for q in (along, front))
    e = .03
    dx, dz = ((.026*(noise(p+q, .62, 621)-noise(p, .62, 621))+.022*(noise(p+q, .17, 622)-noise(p, .17, 622)))/e for q in ([e, 0., 0.], [0., e, 0.]))
    n = unit(front-dx[:, None]*along-dz[:, None]*UP)
    i, j = np.where(keep)
    m = len(z0)
    q = i*m+j
    f = np.concatenate([np.stack([q, q+m, q+m+1], 1), np.stack([q, q+m+1, q+1], 1)])
    f = f[:, ::-1] if shape.turned else f
    if not len(f):
        return
    rgb = np.asarray(tone)*np.exp(.34*(noise(p, .8, 623)-.5)+.34*(noise(p, .12, 624)-.5))[:, None]
    use, f = np.unique(f, return_inverse=True)
    mesh.add(v[use], n[use], np.stack([s.ravel()+1.3*seed, z.ravel()], 1)[use], rgb[use], 'mudcoat', f.reshape(-1, 3), .95)


def corner(mesh, at, one, two, low, high, rng, sight=NEAR, tones=None, proud=.014, size=(.25, .43), thick=(.15, .21), rise=(.17, .30)):
    """The stones of a corner, larger than the others and laid one this way and the next
    that way. one and two are the ways along both walls, away from the corner. They come
    before the faces of these walls, whose mud has to know where they are."""
    at, one, two = (np.asarray(v, float)[:2] for v in (at, one, two))
    one, two = unit(one), unit(two)
    z, k = low, int(rng.integers(2))
    mid, half, axes = [], [], []
    while z < high-.03:
        h = rng.uniform(*rise)
        h = high-z if high-z-h < .10 else h
        d, e = (one, two) if k % 2 else (two, one)
        long, deep, out = .5*rng.uniform(*size), .5*rng.uniform(*thick), rng.uniform(.4, 1.)*proud
        mid.append(np.append(at-d*out-e*out+d*long+e*deep, z+.5*h))
        mesh.corners = getattr(mesh, 'corners', [])+[(at, d, 2.*long-out, z, z+h, out), (at, e, 2.*deep-out, z, z+h, out)]
        half.append((long, deep, .5*h-.004))
        x = np.append(d, 0.)+UP*rng.normal(0., .012)
        x = unit(x)
        y = unit(np.cross(UP, x))
        axes.append(np.stack([x, y, np.cross(x, y)], 1))
        z += h
        k += 1
    n = len(mid)
    if not n:
        return
    tones = TONES if tones is None else np.atleast_2d(tones)
    rgb = tones[rng.integers(len(tones), size=n)]*np.exp(rng.normal(0., .10, (n, 1)))
    if sight == HIDDEN:
        return
    mid, half, axes = np.array(mid), np.array(half), np.array(axes)
    # Over a man's head plainer ones will do.
    fine = (sight <= NEAR) & (mid[:, 2] < low+2.2)
    if fine.any():
        rubble.rough_slabs(mesh, mid[fine], half[fine], axes[fine], rgb[fine], rng, 'crag')
    if not fine.all():
        kit.boxes(mesh, mid[~fine], half[~fine], rgb[~fine], rng, axes[~fine], .026, 'crag', .92)


def heads(mesh, a, b, wide, level, rng, sight=NEAR, tones=None, thick=(.05, .10), size=(.30, .68), lap=.05):
    """Rough slabs along the head of a wall, which follow its height. level gives it along the wall."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    long = float(np.hypot(*(b-a)))
    d = (b-a)/long
    side = np.array([-d[1], d[0]])
    at, half, axes, s = [], [], [], 0.
    grow = 1. if sight <= NEAR else 1.5
    while s < long-1e-3:
        w = grow*rng.uniform(*size)
        w = long-s if long-s-w < .2 else w
        rows = 1 if wide < .62 else int(np.ceil(wide/(.56*grow)))
        cut = np.linspace(0., 1., rows+1)
        cut[1:-1] += rng.uniform(-.12, .12, rows-1)
        for p, q in zip(cut[:-1], cut[1:]):
            t = rng.uniform(*thick)
            c = a+d*(s+.5*w)+side*wide*(.5*(p+q)-.5)
            rise = float(level(min(s+w, long))-level(s))/w
            x = unit(np.append(d, rise+rng.normal(0., .04)))
            z = unit(np.cross(x, np.append(side, rng.normal(0., .04))))
            at.append(np.append(c, float(level(s+.5*w))+.5*t-.012+rng.uniform(-.010, .012)))
            half.append((.5*w-.004, .5*wide*(q-p)+.5*lap*rng.uniform(.3, 1.)-.004, .5*t))
            axes.append(np.stack([x, np.cross(z, x), z], 1))
        s += w
    n = len(at)
    tones = TONES if tones is None else tones
    rgb = tones[rng.integers(len(tones), size=n)]*np.exp(rng.normal(0., .12, (n, 1)))
    if sight <= NEAR:
        rubble.rough_slabs(mesh, np.array(at), np.array(half), np.array(axes), rgb, rng, 'crag')
    else:
        kit.boxes(mesh, at, half, rgb, rng, np.array(axes), .025, 'crag', .92)


def wave(seed, high, much, size=1.1):
    """A line that goes up and down a little: the head of an old wall, or of the stones in one."""
    def line(s):
        s = np.asarray(s, float)
        p = np.stack([s.ravel()+19.*seed, 0.*s.ravel()+seed, 0.*s.ravel()], 1)
        return high+(much*(noise(p, size, 651)-.5)+.45*much*(noise(p, .34*size, 652)-.5)).reshape(s.shape)
    return line


def run_of(land, a, b, off=.15, step=.25):
    """The height of the ground along a wall, a hand before its face."""
    a, b = np.asarray(a, float)[:2], np.asarray(b, float)[:2]
    long = float(np.hypot(*(b-a)))
    d = (b-a)/long
    s = np.linspace(0., long, max(3, int(long/step)))
    z = land.height(*(a+s[:, None]*d+off*right(d)).T)
    return lambda q: np.interp(q, s, z)


# lanes laid with stones


KINDS_OF_FLAG, ROUND = 20, 56                  # so many different ones, and points round each


def cell_of(net, k, turn, soft):
    """How far it is from the middle of a cell to its edge, in every direction. The smaller soft
    is, the rounder are its corners."""
    ring = net.vertices[[v for v in net.regions[net.point_region[k]] if v >= 0]]
    if len(ring) < 3:
        return None, None
    mid = ring.mean(0)
    ring = ring[np.argsort(np.arctan2(ring[:, 1]-mid[1], ring[:, 0]-mid[0]))]
    side = np.roll(ring, -1, 0)-ring
    out = np.stack([side[:, 1], -side[:, 0]], 1)/np.maximum(np.hypot(*side.T), 1e-9)[:, None]
    ray = np.stack([np.cos(turn), np.sin(turn)], 1)
    far = ((ring-mid)*out).sum(1)[None]/np.maximum(ray@out.T, 1e-3)
    size = np.sqrt(abs((ring[:, 0]*np.roll(ring[:, 1], -1)-np.roll(ring[:, 0], -1)*ring[:, 1]).sum())/(2.*np.pi))
    return mid, -np.log(np.exp(-far*soft/size).sum(1))*size/soft


def scattered(rng, nx, ny):
    """A net of cells of about one metre, each of them a little different."""
    i, j = (v.ravel() for v in np.meshgrid(np.arange(nx), np.arange(ny), indexing='ij'))
    own = rng.uniform(-.34, .34, (len(i), 2))
    return Voronoi(np.stack([(i+.5*(j % 2)+own[:, 0])*1.12, j+own[:, 1]], 1)), i, j


def flag_lines():
    """The outlines of the different stones, as metres from the middle of each in every
    direction. They are worn round, and no line on them is straight."""
    rng, turn = np.random.default_rng(1355), np.linspace(0., 2.*np.pi, ROUND, endpoint=False)
    net, i, j = scattered(rng, 22, 22)
    out = []
    for k in np.where((i > 2) & (i < 19) & (j > 2) & (j < 19))[0]:
        _, r = cell_of(net, k, turn, rng.uniform(4.5, 7.5))
        r = r*(1.+sum(rng.normal(0., .030/n**.8)*np.sin(n*turn+rng.uniform(0., 6.3)) for n in range(2, 12)))
        if r.min()/r.mean() > .70 and r.max()/r.mean() < 1.30:
            out.append(r/np.sqrt((r*r).mean()))
        if len(out) == KINDS_OF_FLAG:
            break
    return np.array(out)


def flag(k):
    """One flat stone of a lane, half a metre wide: a little hollow where feet go, uneven, with
    soft edges over which the dust lies. Its middle is level with nought."""
    rng, mesh, r = np.random.default_rng([1355, k]), kit.Mesh(), .25*flag_lines()[k]
    turn = np.linspace(0., 2.*np.pi, ROUND, endpoint=False)
    rows = [(1.03, -.050), (1.01, -.024), (.985, -.0125), (.95, -.0055), (.90, .0002), (.82, .0038), (.68, .0044), (.45, .0022), (.20, .0004)]
    x = np.stack([np.append((r*m*np.cos(turn)), []) for m, _ in rows])
    y = np.stack([r*m*np.sin(turn) for m, _ in rows])
    z = np.array([h for _, h in rows])[:, None]+0.*x
    share = np.array([m for m, _ in rows])[:, None]+0.*x
    p = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()+3.1*k], 1)
    z += ((.0075*(noise(p, .17, 666)-.5)+.0040*(noise(p, .060, 667)-.5)).reshape(x.shape))*np.clip((1.02-share)/.06, 0., 1.)
    # Here and there a piece has broken off its rim.
    for _ in range(int(rng.integers(0, 3))):
        a, wide = rng.uniform(0., 2.*np.pi), rng.uniform(.10, .22)
        off = np.exp(-((np.angle(np.exp(1j*(turn-a))))/wide)**2)[None]
        z -= .013*off*np.clip((share-.84)/.12, 0., 1.)
    q = np.concatenate([np.stack([x, y, z], -1).reshape(-1, 3), [[0., 0., float(z[-1].mean())]]])
    m, n = len(rows), ROUND
    i, j = (v.ravel() for v in np.meshgrid(np.arange(m-1), np.arange(n), indexing='ij'))
    o, w, last = i*n+j, i*n+(j+1) % n, (m-1)*n
    f = np.concatenate([np.stack([o, w, w+n], 1), np.stack([o, w+n, o+n], 1), np.stack([last+np.arange(n), last+(np.arange(n)+1) % n, np.full(n, m*n)], 1)])
    e = np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])
    normal = np.zeros_like(q)
    for c in range(3):
        np.add.at(normal, f[:, c], e)
    p = np.vstack([p, [[0., 0., 3.1*k]]])
    own = TONES[rng.choice(len(TONES), p=SHARE)]*np.exp(rng.normal(0., .08))
    tone = own*np.exp(.30*(noise(p, .09, 668)-.5)+.22*(noise(p, .035, 669)-.5))[:, None]
    # Dust lies on the rim and in every hollow, and feet keep the rest clean.
    rim = np.append(share.ravel(), 0.)
    much = np.clip(.30+1.1*smooth((rim-.80)/.19)+.9*(noise(p, .11, 670)-.5)-45.*(q[:, 2]-.003)*(rim < .9), .12, .96)
    tone = tone+(DUST*.97-tone)*much[:, None]
    mesh.add(q, unit(normal), q[:, :2]+rng.uniform(0., 9., 2), np.clip(tone, .01, .9), 'crag', f, .84+.10*much)
    return mesh


def flags(line, half, land, rng, seed, much=.80, size=.40, ends=(0., 0.)):
    """Where flat stones lie along the middle of a lane: which one, and x, y, z, turn, size and
    how it leans. Each place gets the one that fills it best. much is how many of them still lie
    there, ends how far from both ends of the line they begin."""
    from scipy.interpolate import PchipInterpolator
    p = np.asarray(line, float)
    run = np.concatenate([[0.], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    way, long = PchipInterpolator(run, p), run[-1]
    turn = np.linspace(0., 2.*np.pi, ROUND, endpoint=False)
    nx, ny = int(long/(1.12*size))+5, int(2.*half/size)+6
    net, i, j = scattered(rng, nx, ny)
    lines = flag_lines()
    at = net.points*size-[2.*1.12*size, .5*(ny-1)*size]
    q = np.column_stack([at, 0.*at[:, 0]])+[11.*seed, 0., 0.]
    wide = half*(.84+.5*(noise(q, 2.6, 661)-.5))
    lost = .62*blots(q, 1.9, 662)+.38*noise(q, .5, 663)
    s, t = at.T
    on = (s > ends[0]+1.5*(noise(q, .8, 664)-.5)) & (s < long-ends[1]+1.5*(noise(q, .8, 665)-.5)) & (abs(t) < wide) & (lost < .36+.5*much)
    out, last = [], -1
    rolled = np.stack([np.roll(lines, k, 1) for k in range(ROUND)], 1)     # stone, turn, direction
    for k in np.where(on)[0]:
        mid, r = cell_of(net, k, turn, 11.)
        if mid is None:
            continue
        mid, r = mid*size-[2.*1.12*size, .5*(ny-1)*size], np.minimum(r*size, .46)-rng.uniform(.006, .016)
        fit = np.quantile(r[None, None]/rolled, .07, 2)
        fit[last] *= .8
        best = np.argsort(fit.max(1))[::-1][:4]
        n = int(best[rng.integers(4)])
        last = n
        a = int(fit[n].argmax())
        u = float(np.clip(mid[0], 0., long))
        d = unit(way(u, 1))
        xy = way(u)+d*(mid[0]-u)+np.array([-d[1], d[0]])*mid[1]
        gx, gy = land.slope(*xy)
        out.append((n, *map(float, xy), float(land.height(*xy))+rng.uniform(-.0015, .0075), float(np.arctan2(d[1], d[0])+turn[a]), float(fit[n, a])/.25, float(gx)+rng.normal(0., .016), float(gy)+rng.normal(0., .016)))
    return out


def weathered(mesh, ground, old=1., foot=DUST):
    """What sun and dust do to a wall of pale stone as a whole: broad patches, dark runs under
    the heads, grey and yellow lichen where it is never touched, and dust at its foot."""
    v, _ = mesh.arrays()
    kinds = [kit.KIND[k] for k in ('crag', 'limestone', 'lime_mortar', 'mudcoat')]
    on = np.isin(v[:, 12].astype(int), kinds)
    p = v[on, :3].astype(float)
    if not len(p):
        return mesh
    long = np.column_stack([p[:, 0], p[:, 1], 1.5*p[:, 2]])
    patch = .5*noise(long, 6.1, 671)+.3*noise(long, 2.4, 672)+.2*noise(long, .9, 673)
    tone = v[on, 6:9].astype(float)
    tone *= (1.+old*.34*(patch-.52))[:, None]*(1.+old*.10*(noise(long, 7., 674)[:, None]-.5)*np.array([1., .1, -1.]))
    run = np.column_stack([p[:, 0], p[:, 1], .07*p[:, 2]])
    up = p[:, 2]-ground(p[:, 0], p[:, 1])
    wet = smooth((.6*noise(run, .9, 675)+.4*noise(run, .30, 676)-.56)/.12)
    tone *= (1.-.26*old*wet*smooth((up-1.)/2.5))[:, None]
    for k, (grey, size, edge) in enumerate((((.255, .250, .215), .085, .63), ((.480, .400, .190), .060, .74))):
        spots = smooth((noise(p, size, 680+k)-edge)/.07)*smooth((noise(long, 1.3, 683+k)-.48)/.14)*smooth((up-.5)/.8)
        tone += (np.array(grey)-tone)*(.45*old*spots)[:, None]
    low = np.exp(-(np.maximum(up, 0.)/.30)**2)*(.35+.65*noise(p, .4, 677))
    tone += (foot*.92-tone)*(.55*low)[:, None]
    v[on, 6:9] = np.clip(tone, .012, .9)
    return mesh


__all__ = ['CLOSE', 'face', 'corner', 'heads', 'flags', 'wave', 'weathered', 'holes_of', 'run_of', 'NEAR', 'OVER', 'FAR', 'HIDDEN', 'TONES']
