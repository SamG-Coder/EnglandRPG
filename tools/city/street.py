"""What lies on the ground: cobbles, litter, turf, and the things of a street."""
import numpy as np
from scipy.spatial import cKDTree

import kit
from kit import OAK, UP, unit

PEBBLES = np.array([[.205, .178, .142], [.165, .140, .110], [.262, .236, .190], [.120, .113, .104],
                    [.190, .142, .108], [.215, .183, .135], [.150, .149, .146], [.098, .092, .086]])
MUD = np.array([.150, .114, .077])
DUNG = np.array([.165, .125, .060])
STRAW = np.array([.42, .325, .155])
IRON = np.array([.075, .068, .06])


def scatter(period, rng, median=.047, spread=.36, fill=.84):
    """Stones of many sizes that push each other apart on a square without
    a seam: their places and half their widths."""
    r = []
    while sum(np.pi*q*q for q in r) < fill*period*period:
        r.append(float(np.clip(median*np.exp(rng.normal(0., spread)), .026, .092)))
    r = np.array(r)
    p = rng.uniform(0., period, (len(r), 2))
    for turn in range(90):
        far, near = cKDTree(p, boxsize=period).query(p, 10)
        away = p[:, None]-p[near[:, 1:]]
        away -= period*np.round(away/period)
        push = np.maximum(1.05*(r[:, None]+r[near[:, 1:]])-far[:, 1:], 0.)/np.maximum(far[:, 1:], 1e-6)
        share = r[near[:, 1:]]/(r[:, None]+r[near[:, 1:]])
        p = (p+.55*(away*(push*share)[..., None]).sum(1)) % period
    return np.minimum(p, period-1e-6), r


def cobbles(period, rng, cell=.5, dirt=0.):
    """River stones sunk into earth, whose tops feet and wheels have worn
    level. Pieces of cell metres fit together round a square of period metres.
    The earth lies at zero, and what shows is a crown of a centimetre or two.
    dirt says how much earth is left on the stones themselves."""
    q, size = scatter(period, rng)
    x, y = q.T
    k = len(x)
    aspect = rng.uniform(.62, .98, k)
    size = size/np.sqrt(aspect)*1.02
    yaw = rng.uniform(0., np.pi, k)
    crown = np.clip(rng.normal(.0175, .0062, k)+.08*(size-.055), .003, .033)
    around = 11
    a = np.linspace(0., 2*np.pi, around, endpoint=False)
    power = rng.uniform(2., 2.9, k)[:, None]
    round_ = (abs(np.cos(a))**power+abs(np.sin(a))**power)**(-1./power)
    lump = (1.+.07*np.cos(2*a+rng.uniform(0., 6., (k, 1)))+.06*np.cos(3*a+rng.uniform(0., 6., (k, 1)))
            + .03*np.cos(5*a+rng.uniform(0., 6., (k, 1))))
    radial = round_*lump*size[:, None]
    # width, and height as a share of the crown; the foot stands in the earth
    rings = [(1.03, None), (1., -.30), (.95, .16), (.86, .46), (.71, .70), (.51, .87), (.27, .965)]
    ca, sa = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
    p = np.empty((k, len(rings), around, 3))
    lean = rng.normal(0., .045, (k, 2))
    dent = rng.normal(0., .0011, (k, len(rings), around))
    for r, (f, h) in enumerate(rings):
        u, v = radial*f*np.cos(a), radial*f*np.sin(a)*aspect[:, None]
        p[:, r, :, 0] = u*ca-v*sa
        p[:, r, :, 1] = u*sa+v*ca
        p[:, r, :, 2] = -.034 if h is None else h*crown[:, None]+dent[:, r]
        p[:, r, :, 2] += p[:, r, :, 0]*lean[:, :1]+p[:, r, :, 1]*lean[:, 1:]
    top = np.stack([np.zeros(k), np.zeros(k), crown], 1)
    da = np.roll(p, -1, 2)-np.roll(p, 1, 2)
    up = np.concatenate([p[:, 1:], np.broadcast_to(top[:, None, None], (k, 1, around, 3))], 1)
    down = np.concatenate([p[:, :1], p[:, :-1]], 1)
    normal = unit(np.cross(da, up-down))
    index = np.arange(around)
    faces = []
    for r in range(len(rings)-1):
        q, w = r*around+index, r*around+np.roll(index, -1)
        faces += [np.stack([q, w, w+around], 1), np.stack([q, w+around, q+around], 1)]
    q = (len(rings)-1)*around
    faces.append(np.stack([q+index, q+np.roll(index, -1), np.full(around, len(rings)*around)], 1))
    faces = np.concatenate(faces)
    tone = PEBBLES[rng.integers(len(PEBBLES), size=k)]*.45+PEBBLES.mean(0)*.55
    tone = tone*np.exp(rng.normal(0., .10, (k, 1)))
    # the same dirt on all of them
    tone = tone+rng.uniform(.04, .26, (k, 1))*(MUD*1.15-tone)
    out = {}
    n = int(round(period/cell))
    for cx in range(n):
        for cy in range(n):
            ids = np.where((np.floor(x/cell) == cx) & (np.floor(y/cell) == cy))[0]
            m = len(ids)
            mesh = kit.Mesh()
            if not m:
                out[cx, cy] = mesh
                continue
            base = np.stack([x[ids]-(cx+.5)*cell, y[ids]-(cy+.5)*cell, np.zeros(m)], 1)
            v = np.concatenate([p[ids].reshape(m, -1, 3), top[ids][:, None]], 1)
            nn = np.concatenate([normal[ids].reshape(m, -1, 3),
                                 unit(np.stack([-lean[ids, 0], -lean[ids, 1], np.ones(m)], 1))[:, None]], 1)
            # Feet rub the crown clean, and the mud stays round it.
            high = v[..., 2]/crown[ids][:, None]
            foot = .14+.62*dirt*rng.uniform(.6, 1.35, (m, 1))
            clean = np.clip((high-foot)/.42, 0., 1.)
            clean = clean*np.clip(1.+rng.normal(0., .16, clean.shape), .5, 1.2)
            clean = clean*(1.-.62*dirt*rng.uniform(.5, 1.35, (m, 1)))
            mix = np.clip(clean, 0., 1.)[..., None]
            damp = .70+.30*np.clip(high/.45, 0., 1.)
            col = tone[ids][:, None]*mix+(MUD*damp[..., None])*(1.-mix)
            uv = v[..., :2]+.22+kit.cells('lime_mortar', np.arange(m), np.zeros(m))[:, None]
            mesh.add(v+base[:, None], nn, uv, col, 'lime_mortar',
                     faces[None]+np.arange(m)[:, None, None]*v.shape[1], .92-.30*clean)
            out[cx, cy] = mesh
    return out


DRIFT = 1.1                              # metres of wall that a drift lies against


def drift(rng, long=DRIFT):
    """Earth, grit and straw that wind, rain and feet have left against a wall.
    The wall stands along x at y nought and the street lies at negative y."""
    mesh = kit.Mesh()
    nx, ny = 19, 8
    x, t = np.meshgrid(np.linspace(-.5*long, .5*long, nx), np.linspace(0., 1., ny), indexing='ij')
    ends = np.clip((.5*long-abs(x))/.24, 0., 1.)
    ends = ends*ends*(3.-2.*ends)
    a = rng.uniform(0., 6.28, 6)
    way = .5+.24*np.sin(x*4.1+a[0])+.16*np.sin(x*9.7+a[1])+.10*np.sin(x*21.+a[2])
    wide = (.08+.26*np.clip(way, .08, 1.))*(.35+.65*ends)
    high = (.03+.085*np.clip(.5+.35*np.sin(x*5.3+a[3])+.2*np.sin(x*13.+a[4]), .05, 1.))*ends
    y = .07-t*(wide+.07)
    z = high*(1.-t)**1.6-.012*t-.004+rng.normal(0., .0022, x.shape)*(1.-t)
    p = np.stack([x, y, z], -1)
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    n = unit(n*np.sign(n[..., 2:]))
    tone = kit.paint(MUD*1.08, rng, 1, .16, .03)[0]*np.exp(rng.normal(0., .07, x.shape))[..., None]
    i, j = np.meshgrid(np.arange(nx-1), np.arange(ny-1), indexing='ij')
    q = (i*ny+j).ravel()
    mesh.add(p, n, np.stack([x, y], -1)+rng.uniform(0., 5., 2), tone, 'ground',
             np.concatenate([np.stack([q, q+1, q+ny+1], 1), np.stack([q, q+ny+1, q+ny], 1)]), .95)
    k = 60
    s, f = rng.uniform(-.48, .48, k)*long, rng.beta(1.2, 1.6, k)
    c = np.clip(((s/long+.5)*(nx-1)).astype(int), 0, nx-1)
    at = np.stack([s, .05-f*(wide[c, 0]+.09), high[c, 0]*(1.-f)**1.6], 1)
    size = np.clip(.0055*np.exp(rng.normal(0., .6, k)), .003, .024)
    tone = kit.paint(MUD*1.2, rng, k, .24, .03)
    chip = rng.random(k) < .3
    tone[chip] = kit.paint([.26, .23, .185], rng, int(chip.sum()), .3, .04)
    lumps(mesh, at, size, tone, rng)
    k = int(rng.integers(8, 34))
    s, f = rng.normal(0., .19, k)*long, rng.beta(1.2, 1.6, k)
    c = np.clip(((s/long+.5)*(nx-1)).astype(int), 0, nx-1)
    at = np.stack([s, .05-f*(wide[c, 0]+.05), high[c, 0]*(1.-f)**1.6+.005], 1)
    yaw, half = rng.normal(0., .8, k), rng.uniform(.015, .08, k)
    d = np.stack([np.cos(yaw)*half, np.sin(yaw)*half, rng.normal(0., .06, k)*half], 1)
    kit.rods(mesh, at-d, at+d, rng.uniform(.0013, .0024, k), kit.paint(STRAW*.85, rng, k, .3, .05), 'plain', 4, .8)
    return mesh


def skirt(rng, wide=.42):
    """Earth, crumbs and straw round the foot of a thing that has long stood
    there. It is flat in the middle and nothing at its edge."""
    mesh = kit.Mesh()
    a = np.linspace(0., 2*np.pi, 25)
    w = rng.uniform(0., 6.28, 4)
    out = 1.+.13*np.sin(2*a+w[0])+.10*np.sin(3*a+w[1])+.05*np.sin(7*a+w[2])
    share, high = np.array([0., .55, .75, .9, 1.05]), np.array([.014, .013, .010, .003, -.012])
    r = share[:, None]*wide*out
    p = np.stack([r*np.cos(a), r*np.sin(a), np.repeat(high[:, None], 25, 1)+rng.normal(0., .0012, (5, 25))], -1)
    p[:, -1] = p[:, 0]
    n = np.repeat(np.array([[[0., 0., 1.]]]), 5, 0)+np.stack([np.cos(a), np.sin(a), 0*a], -1)*np.array(
        [0., .02, .08, .12, .2])[:, None, None]
    tone = kit.paint(MUD, rng, 1, .1, .03)[0]*np.exp(rng.normal(0., .06, r.shape))[..., None]
    i, j = np.meshgrid(np.arange(4), np.arange(24), indexing='ij')
    q = (i*25+j).ravel()
    mesh.add(p, unit(n), p[..., :2]+rng.uniform(0., 5., 2), tone, 'ground',
             np.concatenate([np.stack([q, q+25, q+26], 1), np.stack([q, q+26, q+1], 1)]), .95)
    k = 46
    t, f = rng.uniform(0., 2*np.pi, k), rng.uniform(.6, 1.1, k)*wide
    size = np.clip(.0045*np.exp(rng.normal(0., .55, k)), .002, .016)
    lumps(mesh, np.stack([f*np.cos(t), f*np.sin(t), np.full(k, .006)], 1), size, kit.paint(MUD*1.2, rng, k, .25, .03), rng)
    k = 14
    t, f = rng.uniform(0., 2*np.pi, k), rng.uniform(.65, 1.05, k)*wide
    c = np.stack([f*np.cos(t), f*np.sin(t), np.full(k, .013)], 1)
    yaw, half = rng.uniform(0., 6.28, k), rng.uniform(.015, .07, k)
    d = np.stack([np.cos(yaw)*half, np.sin(yaw)*half, 0*yaw], 1)
    kit.rods(mesh, c-d, c+d, .0017, kit.paint(STRAW*.8, rng, k, .3, .05), 'plain', 4, .8)
    return mesh


def lumps(mesh, at, size, tone, rng, flat=.6, kind='lime_mortar', rough=.92):
    """Small stones and clods, each of twenty faces."""
    k = len(at)
    g = (1.+5.**.5)/2.
    v = unit(np.array([[-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g], [0, -1, -g],
                       [0, 1, -g], [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1]]))
    f = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2],
                  [10, 7, 6], [7, 1, 8], [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5],
                  [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    p = v[None]*rng.uniform(.68, 1.2, (k, 12, 1))
    a = rng.uniform(0., 2*np.pi, k)
    c, s = np.cos(a)[:, None], np.sin(a)[:, None]
    wide = rng.uniform(.7, 1., (k, 1))
    p = np.stack([p[..., 0]*c-p[..., 1]*wide*s, p[..., 0]*s+p[..., 1]*wide*c, p[..., 2]*flat], -1)
    n = unit(p*[1., 1., 1./flat])
    p = p*np.asarray(size)[:, None, None]+np.asarray(at)[:, None]
    mesh.add(p, n, p[..., :2]+p[..., 2:], np.broadcast_to(kit.rows(tone, k)[:, None], p.shape), kind,
             f[None]+np.arange(k)[:, None, None]*12, rough)


def grit(rng, count=170):
    """What lies loose on trodden earth: crumbs of it, chips and small stones."""
    mesh = kit.Mesh()
    p = np.clip(rng.normal(0., .34, (count, 2)), -.9, .9)
    size = np.clip(.0035*np.exp(rng.normal(0., .62, count)), .002, .019)
    tone = kit.paint(MUD*1.12, rng, count, .2, .02)
    stone = rng.random(count) < .20
    tone[stone] = kit.paint([.19, .165, .13], rng, int(stone.sum()), .28, .04)
    lumps(mesh, np.concatenate([p, (size*.12)[:, None]], 1), size, tone, rng)
    return mesh


def litter(rng, count=150):
    """Straw that has been walked on: bent, broken and half in the earth, dense
    in the middle and thin at the edge."""
    mesh = kit.Mesh()
    k = count
    c = rng.normal(0., .23, (k, 2))*rng.uniform(.6, 1.3, 2)
    yaw = rng.normal(0., .9, k)+rng.uniform(0., np.pi)
    long = np.clip(rng.lognormal(-2.45, .55, k), .02, .24)
    bend = rng.normal(0., .28, k)*(rng.random(k) < .75)
    bend[rng.random(k) < .12] *= 4.
    joints = 4
    t = np.linspace(-.5, .5, joints)
    at = yaw[:, None]+bend[:, None]*t*2.
    step = long[:, None]/(joints-1)
    x = np.cumsum(np.cos(at)*step, 1)
    y = np.cumsum(np.sin(at)*step, 1)
    z = rng.uniform(-.0015, .007, (k, 1))+rng.normal(0., .0022, (k, joints))
    q = np.stack([x-x.mean(1, keepdims=True)+c[:, :1], y-y.mean(1, keepdims=True)+c[:, 1:], z], 2)
    tone = kit.paint(STRAW, rng, k, .26, .05)
    old = rng.random(k) < .4
    tone[old] = tone[old]*.45+MUD*.6
    wide = rng.uniform(.0014, .0026, k)
    for i in range(joints-1):
        kit.rods(mesh, q[:, i], q[:, i+1], wide, tone, 'plain', 4, .8)
    chaff = 90
    p = np.concatenate([rng.normal(0., .26, (chaff, 2)), rng.uniform(.000, .004, (chaff, 1))], 1)
    lumps(mesh, p, rng.uniform(.002, .005, chaff), kit.paint(STRAW*.8, rng, chaff, .3, .05), rng, .3, 'plain')
    return mesh


# outlines as (radius, height) of a pot whose belly is one wide and round
POTS = {'jar': [(.52, 0.), (.60, .05), (.82, .38), (.97, .80), (1., 1.12), (.93, 1.48), (.74, 1.76), (.62, 1.90),
                (.60, 1.98), (.70, 2.08), (.73, 2.14), (.68, 2.17), (.60, 2.10), (.52, 1.90), (.50, 1.60), (0., 1.5)],
        'pan': [(.20, .02), (.55, 0.), (.82, .10), (.97, .34), (1., .62), (.93, .92), (.80, 1.10), (.78, 1.16),
                (.94, 1.27), (.97, 1.32), (.90, 1.34), (.76, 1.22), (.72, 1.0), (.70, .6), (0., .5)],
        'jug': [(.62, 0.), (.66, .05), (.72, .25), (.92, .72), (1., 1.18), (.96, 1.58), (.78, 2.02), (.58, 2.38),
                (.50, 2.72), (.50, 3.10), (.53, 3.36), (.57, 3.44), (.53, 3.48), (.45, 3.40), (.42, 3.0), (0., 2.9)]}
WARES = {'buff': ([.42, .315, .205], .82), 'red': ([.33, .165, .090], .80), 'grey': ([.17, .155, .140], .84),
         'green': ([.105, .125, .045], .24), 'olive': ([.155, .125, .045], .28)}


def pot(mesh, at, size, rng, kind=None, ware=None):
    """A pot from the wheel, a little out of round. size is its widest radius."""
    kind = kind or str(rng.choice(['jar', 'pan', 'jug'], p=[.38, .30, .32]))
    ware = ware or str(rng.choice(['green', 'olive', 'buff'] if kind == 'jug' else ['buff', 'red', 'grey', 'olive'],
                                  p=[.5, .25, .25] if kind == 'jug' else [.4, .28, .2, .12]))
    size = size*(.74 if kind == 'jug' else 1.)
    line = np.array(POTS[kind])*[1., rng.uniform(.9, 1.12)]
    t = np.linspace(0., len(line)-1., 2*len(line)-1)
    fine = np.stack([np.interp(t, np.arange(len(line)), line[:, c]) for c in range(2)], 1)
    # a curve through the corners instead of straight lines between them
    mid = fine[1:-1:2]
    fine[1:-1:2] = mid+.125*(2.*mid-np.roll(mid, 1, 0)-np.roll(mid, -1, 0))*(np.arange(len(mid)) > 0)[:, None]*(
        np.arange(len(mid)) < len(mid)-1)[:, None]
    fine[:, 0] *= 1.+rng.normal(0., .006, len(fine))*(fine[:, 0] > .3)
    tone, rough = WARES[ware]
    body = kit.paint(tone, rng, 1, .16, .05)[0]
    raw = kit.paint(WARES['buff'][0], rng, 1, .1, .04)[0]
    glazed = rough < .5
    to = rng.uniform(.25, .7)*fine[:, 1].max() if glazed else -1.

    def colour(s):
        # Glaze was poured from above and often stops short of the foot.
        return raw if glazed and fine[s, 1] < to*.6 else body*(1.+.06*np.sin(s*2.3))
    start = rng.uniform(0., 6.)
    kit.turned(mesh, at, fine*size, body, 'glaze' if glazed else 'clay', 20, rough, start, tone=colour, soft=True,
               wobble=rng.uniform(0., .018))
    if kind == 'jug':
        a = np.linspace(0., 1., 8)
        far = size*(.52+.62*np.sin(np.pi*a)**.8+.44*a)
        high = size*(3.15-1.95*a)*fine[:, 1].max()/3.48
        way = np.array([np.cos(start), np.sin(start), 0.])
        q = np.asarray(at, float)+far[:, None]*way+high[:, None]*UP
        kit.rods(mesh, q[:-1], q[1:], size*.13, body, 'glaze' if glazed else 'clay', 7, rough)


def dung(rng, fresh=True):
    """What a horse leaves, whole or trodden."""
    mesh = kit.Mesh()
    k = int(rng.integers(9, 15))
    far = .075 if fresh else .16
    p = np.clip(rng.normal(0., far, (k, 2)), -2*far, 2*far)
    size = rng.uniform(.019, .028, k)*(1. if fresh else .8)
    z = np.zeros(k)
    if fresh:
        for i in range(1, k):
            d = np.hypot(*(p[:i]-p[i]).T)
            on = d < .034
            if on.any():
                z[i] = min(z[:i][on].max()+.026, .05)
    at = np.concatenate([p, (z+size*(.55 if fresh else .1))[:, None]], 1)
    lumps(mesh, at, size, kit.paint(DUNG*(1. if fresh else 1.25), rng, k, .12, .05), rng, .8 if fresh else .35,
          'earth')
    m = 60
    p = np.concatenate([rng.normal(0., 1.5*far, (m, 2)), np.full((m, 1), .001)], 1)
    lumps(mesh, p, rng.uniform(.003, .009, m), kit.paint(DUNG*1.3, rng, m, .2, .05), rng, .4, 'earth')
    return mesh


def _end(mesh, z, way, r, rng):
    """The head of a cask, four or five boards let into the staves."""
    edge = np.linspace(-1., 1., int(rng.integers(4, 6))+1)
    edge[1:-1] += rng.uniform(-.06, .06, len(edge)-2)
    for a, b in zip(edge[:-1], edge[1:]):
        x = np.linspace(a+.004, b-.004, 5)*r
        y = np.sqrt(np.maximum(r*r-x*x, 0.))
        p = np.stack([np.append(x, x), np.append(-y, y), np.full(10, z+rng.normal(0., .0008))], 1)
        q = np.arange(4)
        f = np.concatenate([np.stack([q, q+1, q+6], 1), np.stack([q, q+6, q+5], 1)])
        mesh.add(p, np.broadcast_to([0., 0., way], p.shape), p[:, 1::-1]+rng.uniform(0., 3., 2),
                 kit.paint(OAK*.95, rng, 1, .12, .02)[0], 'timber', f if way > 0. else f[:, ::-1], .8)


def cask(rng, high=.82, belly=.31):
    mesh = kit.Mesh()
    count, cuts = 18, 8
    t = np.linspace(0., 1., cuts+1)
    r = belly*(.80+.20*np.sin(np.pi*t))
    a = np.linspace(0., 2*np.pi, count+1)
    tone = kit.paint(OAK*1.05, rng, count, .12, .02)
    for i in range(count):
        b = np.linspace(a[i]+.004, a[i+1]-.004, 3)
        ring = np.stack([np.cos(b), np.sin(b)], 1)
        p = np.empty((3, cuts+1, 3))
        p[..., :2] = ring[:, None]*r[None, :, None]
        p[..., 2] = t*high
        n = np.empty_like(p)
        n[..., :2] = ring[:, None]
        n[..., 2] = 0.
        uv = np.stack(np.broadcast_arrays((b*belly)[:, None], (t*high)[None]), -1)+i*.31
        q = (np.arange(2)[:, None]*(cuts+1)+np.arange(cuts)).ravel()
        m = cuts+1
        f = np.stack([q, q+m, q+m+1, q, q+m+1, q+1], 1).reshape(-1, 3)
        mesh.add(p, n, uv, np.broadcast_to(tone[i], p.shape), 'timber', f, .8)
    for z in (.05, .16, .30, high-.30, high-.16, high-.05):
        s = belly*(.80+.20*np.sin(np.pi*z/high))
        kit.turned(mesh, (0., 0., z-.02), [(s+.001, 0.), (s+.011, .004), (s+.011, .036), (s+.001, .04)],
                   OAK*.9, 'osier', 28)
    ring = np.stack([np.cos(a), np.sin(a)], 1)
    p = np.stack([np.append(ring*(r[0]-.006), np.zeros((count+1, 1))+.004, 1),
                  np.append(ring*(belly-.012), np.zeros((count+1, 1))+.5*high, 1),
                  np.append(ring*(r[0]-.006), np.zeros((count+1, 1))+high-.004, 1)])
    q = (np.arange(2)[:, None]*(count+1)+np.arange(count)).ravel()
    mesh.add(p, np.broadcast_to(np.append(-ring, np.zeros((count+1, 1)), 1), p.shape), p[..., 1:], OAK*.35, 'timber',
             np.concatenate([np.stack([q, q+count+2, q+1], 1), np.stack([q, q+count+1, q+count+2], 1)]), .9)
    for z, way in ((high-.028, 1.), (.028, -1.)):
        _end(mesh, z, way, r[0]-.003, rng)
    return mesh


def basket(rng, high=.34, wide=.24):
    mesh = kit.Mesh()
    a = np.linspace(0., 2*np.pi, 49)
    tone = np.array([.30, .215, .115])
    for i in range(int(high/.017)):
        z = .012+i*.017
        r = wide*(.78+.22*np.sqrt(z/high))+.006*np.cos(12*a+(i % 2)*np.pi)
        p = np.stack([r*np.cos(a), r*np.sin(a), np.full_like(a, z)], 1)
        kit.rods(mesh, p[:-1], p[1:], .0095, kit.paint(tone, rng, 48, .12, .03), 'osier', 5, .8)
    b = np.linspace(0., 2*np.pi, 13)[:-1]
    foot = np.stack([wide*.78*np.cos(b), wide*.78*np.sin(b), np.zeros(12)], 1)
    head = np.stack([wide*np.cos(b), wide*np.sin(b), np.full(12, high+.02)], 1)
    kit.rods(mesh, foot, head, .007, tone, 'osier', 5)
    kit.flat(mesh, np.stack([wide*.8*np.cos(b), wide*.8*np.sin(b), np.full(12, .02)], 1), tone*.6,
             'osier')
    return mesh


def hurdle(rng, long=1.85, high=1.15):
    """Hazel woven between ten stakes."""
    mesh = kit.Mesh()
    n = 10
    x = np.linspace(-.5*long, .5*long, n)
    tone = np.array([.255, .195, .125])
    kit.rods(mesh, np.stack([x, 0*x, 0*x-.12], 1), np.stack([x, 0*x, 0*x+high+.06], 1),
             rng.uniform(.014, .019, n), tone, 'bark', 7, rng=rng)
    s = np.linspace(-.5*long-.03, .5*long+.03, 37)
    for i in range(int(high/.038)):
        z = .04+i*.038
        w = .021*np.cos((s+.5*long)/long*(n-1)*np.pi+(i % 2)*np.pi)
        p = np.stack([s, w, np.full_like(s, z)+rng.normal(0., .003, len(s))], 1)
        kit.rods(mesh, p[:-1], p[1:], rng.uniform(.009, .015), kit.paint(tone, rng, 1, .2, .03)[0],
                 'bark', 5, rng=rng)
    return mesh


def wood(mesh, *way, **how):
    """Timber of things in use, cleft and trimmed by hand."""
    kit.beams(mesh, *way, hewn=.0028, checks=.7, **how)


def wheel(mesh, centre, radius, rng):
    c = np.asarray(centre, float)
    n = 12
    a = np.arange(n)*2*np.pi/n
    ray = np.stack([np.cos(a), np.zeros(n), np.sin(a)], 1)
    wood(mesh, c+ray*.09, c+ray*(radius-.06), .05, .035, kit.paint(OAK, rng, n, .1, .01), rng,
              up=[0., 1., 0.], cuts=1)
    b = np.linspace(0., 2*np.pi, 37)
    ring = np.stack([np.cos(b), np.zeros(37), np.sin(b)], 1)
    for i in range(6):
        t = ring[i*6:i*6+7]*(radius-.045)
        kit.beams(mesh, c+t[:-1], c+t[1:], .075, .09, OAK*1.02, rng, up=[0., 1., 0.], cuts=1,
                  wander=0., caps=False)
    t = ring*(radius+.004)
    kit.beams(mesh, c+t[:-1], c+t[1:], .062, .012, IRON, rng, up=[0., 1., 0.], cuts=1, wander=0.,
              caps=False, kind='iron', rough=.6, edge=.002)
    y = np.array([0., 1., 0.])
    kit.rods(mesh, [c-y*.16], [c+y*.16], .095, OAK*.95, 'timber', 16, rng=rng)
    kit.rods(mesh, [c-y*.165, c+y*.06], [c-y*.13, c+y*.095], .101, IRON, 'iron', 16, .6)


def cart(rng, load=True):
    """A two wheeled cart with its shafts on the ground."""
    mesh = kit.Mesh()
    long, wide, bed, r = 2.5, 1.12, .86, .68
    for s in (-1., 1.):
        wheel(mesh, (0., s*(.5*wide+.14), r), r, rng)
        wood(mesh, [[-.5*long, s*.44, bed-.06]], [[.5*long+.05, s*.44, bed-.06]], .09, .1, OAK, rng)
        wood(mesh, [[.5*long, s*.40, bed-.06]], [[.5*long+1.75, s*.36, .09]], .07, .075, OAK, rng,
                  bow=[[0., 0., .09]], cuts=6)
        for z in (.18, .42):
            wood(mesh, [[-.5*long, s*.53, bed+z]], [[.5*long, s*.53, bed+z]], .035, .05, OAK, rng)
        x = np.linspace(-.5*long+.05, .5*long-.05, 9)
        kit.rods(mesh, np.stack([x, 0*x+s*.53, 0*x+bed], 1), np.stack([x, 0*x+s*.545, 0*x+bed+.5], 1),
                 .015, OAK, 'timber', 6, rng=rng)
    wood(mesh, [[0., -.5*wide-.2, r]], [[0., .5*wide+.2, r]], .08, .08, OAK, rng)
    n = 7
    y = np.linspace(-.5*wide+.08, .5*wide-.08, n)
    wood(mesh, np.stack([0*y-.5*long, y, 0*y+bed], 1), np.stack([0*y+.5*long, y, 0*y+bed], 1),
              wide/n-.006, .028, kit.paint(OAK, rng, n, .1, .01), rng, cuts=3)
    for x in (-.5*long, .5*long):
        z = np.array([.09, .24, .39])
        wood(mesh, np.stack([0*z+x, 0*z-.5, bed+z], 1), np.stack([0*z+x, 0*z+.5, bed+z], 1), .022,
                  .14, OAK, rng)
    if load:
        for x, y in ((-.92, -.22), (-.85, .24), (-.36, .02), (.12, -.24), (.16, .22), (.68, .03)):
            if rng.random() < .9:
                sack(mesh, (x+rng.normal(0., .03), y+rng.normal(0., .02), bed+.015), rng, rng.uniform(.27, .33))
    return mesh


def sack(mesh, at, rng, size=.30):
    """A full sack that stands or leans, tied at its neck. What is in it
    bulges, and the cloth folds where it is drawn together."""
    n, m = 26, 37
    t, a = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 2*np.pi, m), indexing='ij')
    r = np.interp(t, [0., .02, .08, .22, .45, .66, .78, .85, .89, .94, 1.],
                  [0., .40, .62, .72, .70, .60, .42, .20, .12, .19, .30])
    w = rng.uniform(0., 6.28, 9)
    lump = (1.+.09*np.cos(2*a+w[0])+.05*np.cos(3*a+w[1]+2.*t)+.035*np.sin(5*a+w[2]+6.*t)
            + .025*np.sin(9.*t*2.+w[3]+a*2.))
    fold = np.clip((t-.60)/.25, 0., 1.)
    lump += fold*(.11*np.sin(11*a+w[4])+.07*np.sin(17*a+w[5]+4.*t))+.012*np.sin(23*a+w[6]+9.*t)
    lean = rng.normal(0., .10, 2)
    z = 1.75*size*t*(1.-.05*np.cos(a-w[7])*t)-.05*size*np.sin(np.pi*t)
    p = np.stack([size*r*lump*np.cos(a)+lean[0]*z, size*r*lump*np.sin(a)+lean[1]*z, np.maximum(z, 0.)], -1)
    p[:, -1] = p[:, 0]
    normal = unit(np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0)))
    away = p-np.array([0., 0., .8*size])
    normal = normal*np.where((normal*away).sum(-1, keepdims=True) < 0., -1., 1.)
    tone = kit.paint([[.36, .29, .19], [.42, .36, .26], [.28, .22, .15]][rng.integers(3)], rng, 1, .12, .03)[0]
    dirt = 1.-.30*np.exp(-t/.08)-.10*np.clip(np.sin(3.*a+w[8])*np.sin(7.*t+w[3]), 0., 1.)
    i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
    q = (i*m+j).ravel()
    mesh.add(np.asarray(at, float)+p, normal, np.stack([a*size, t*1.75*size], -1)*2.5, tone*dirt[..., None], 'linen',
             np.concatenate([np.stack([q, q+1, q+m+1], 1), np.stack([q, q+m+1, q+m], 1)]), .95)
    ring = np.linspace(0., 2*np.pi, 15)
    for k in range(3):
        o = np.asarray(at, float)+np.array([*(lean*1.55*size), 1.55*size+.011*k])
        e = o+.145*size*np.stack([np.cos(ring), np.sin(ring), 0.*ring], 1)
        kit.rods(mesh, e[:-1], e[1:], .006, [.33, .27, .17], 'cord', 5)


def table(rng, long=2.2, wide=.8, high=.84, cloth=None):
    """Boards on two trestles, as a stall is set up in the morning."""
    mesh = kit.Mesh()
    n = 4
    y = (np.arange(n)+.5)/n*wide-.5*wide
    wood(mesh, np.stack([0*y-.5*long, y, 0*y+high], 1), np.stack([0*y+.5*long, y, 0*y+high], 1),
              wide/n-.004, .032, kit.paint(OAK*1.15, rng, n, .1, .01), rng, cuts=3)
    for x in (-.32*long, .32*long):
        wood(mesh, [[x, -.5*wide+.03, high-.05]], [[x, .5*wide-.03, high-.05]], .07, .07, OAK, rng)
        for s in (-1., 1.):
            wood(mesh, [[x-.12, s*.27, 0.], [x+.12, s*.27, 0.]],
                      [[x, s*.22, high-.07], [x, s*.22, high-.07]], .05, .045, OAK, rng, cuts=1)
    return mesh


def lantern():
    """A lantern of tinned iron with panes of horn, below its grip at zero.
    The frame and the horn, whose measures the light of the game knows."""
    tin = np.array([.20, .19, .17])
    frame, horn = kit.Mesh(), kit.Mesh()
    kit.turned(frame, (0., 0., -.335), [(0., 0.), (.066, 0.), (.068, .008), (.062, .018), (0., .02)], tin, 'iron', 20, .6)
    kit.turned(frame, (0., 0., -.133), [(.064, 0.), (.066, .006), (.040, .045), (.022, .075), (.020, .092), (0., .095)],
               tin, 'iron', 20, .6)
    a = np.arange(6)*np.pi/3
    p = np.stack([.0575*np.cos(a), .0575*np.sin(a), 0*a], 1)
    kit.rods(frame, p-UP*.318, p-UP*.130, .0032, tin, 'iron', 6, .6)
    a = np.linspace(-.5*np.pi, 1.5*np.pi, 17)
    ring = np.stack([.026*np.cos(a), 0*a, .026*np.sin(a)-.014], 1)
    kit.rods(frame, ring[:-1], ring[1:], .003, IRON, 'iron', 6, .6)
    kit.turned(horn, (0., 0., -.317), [(.055, 0.), (.0555, .184)], [.42, .30, .15], 'plain', 24, .4, soft=True)
    return frame, horn


def trough(rng):
    mesh = kit.Mesh()
    for s in (-1., 1.):
        kit.boxes(mesh, [[0., s*.27, .27], [s*.85, 0., .27]], [[.95, .07, .27], [.10, .2, .27]],
                  [.36, .33, .27], rng, bevel=.025)
    kit.boxes(mesh, [[0., 0., .06]], [.9, .25, .06], [.3, .28, .23], rng)
    kit.flat(mesh, [[-.78, -.2, .42], [.78, -.2, .42], [.78, .2, .42], [-.78, .2, .42]],
             [.02, .025, .022], 'plain', .06)
    return mesh


def logs(rng, long=.9, count=26):
    mesh = kit.Mesh()
    row, z, x = 7, .07, 0
    at = []
    for r in range(5):
        for i in range(row-r):
            at.append(((i-.5*(row-r-1))*.135, z+r*.118))
    at = np.array(at)[:count]
    k = len(at)
    a = np.stack([np.full(k, -.5*long)+rng.normal(0., .03, k), at[:, 0], at[:, 1]], 1)
    b = a+np.stack([np.full(k, long), rng.normal(0., .01, k), rng.normal(0., .008, k)], 1)
    kit.rods(mesh, a, b, rng.uniform(.05, .068, k), kit.paint([.19, .15, .10], rng, k, .15, .02), 'bark',
             9, rng=rng)
    return mesh
