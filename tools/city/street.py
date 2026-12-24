"""What lies on the ground: cobbles, litter, turf, and the things of a street."""
import numpy as np
from scipy.spatial import cKDTree

import kit
from house import OAK
from kit import UP, unit

PEBBLES = np.array([[.225, .195, .155], [.180, .148, .112], [.300, .268, .212], [.128, .118, .105],
                    [.205, .150, .112], [.245, .205, .145]])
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


def cobbles(period, rng, cell=.5):
    """River stones sunk into earth, whose tops feet and wheels have worn
    level. Pieces of cell metres fit together round a square of period metres.
    The earth lies at zero, and what shows is a crown of a centimetre or two."""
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
    tone = PEBBLES[rng.integers(len(PEBBLES), size=k)]*np.exp(rng.normal(0., .20, (k, 1)))
    # the same dirt on all of them
    tone = tone+rng.uniform(.18, .48, (k, 1))*(MUD*1.25-tone)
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
            clean = np.clip((v[..., 2]/crown[ids][:, None]-.25)/.75, 0., 1.)**1.4
            clean = clean*np.clip(1.+rng.normal(0., .16, clean.shape), .5, 1.2)
            mix = np.clip(clean, 0., 1.)[..., None]
            col = tone[ids][:, None]*mix+MUD*(1.-mix)
            uv = v[..., :2]+rng.uniform(0., 2., (m, 1, 2))
            mesh.add(v+base[:, None], nn, uv, col, 'lime_mortar',
                     faces[None]+np.arange(m)[:, None, None]*v.shape[1], .92-.30*clean)
            out[cx, cy] = mesh
    return out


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
    stone = rng.random(count) < .30
    tone[stone] = kit.paint([.24, .215, .175], rng, int(stone.sum()), .28, .04)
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


def cask(rng, high=.82, belly=.31):
    mesh = kit.Mesh()
    count, cuts = 18, 8
    t = np.linspace(0., 1., cuts+1)
    r = belly*(.80+.20*np.sin(np.pi*t))
    a = np.linspace(0., 2*np.pi, count+1)
    tone = kit.paint(OAK*1.05, rng, count, .12, .02)
    for i in range(count):
        b = np.linspace(a[i]+.012, a[i+1]-.012, 3)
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
    kit.flat(mesh, np.stack([belly*.8*np.cos(a[:-1]), belly*.8*np.sin(a[:-1]),
                             np.full(count, high-.03)], 1), OAK, 'timber')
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


def wheel(mesh, centre, radius, rng):
    c = np.asarray(centre, float)
    n = 12
    a = np.arange(n)*2*np.pi/n
    ray = np.stack([np.cos(a), np.zeros(n), np.sin(a)], 1)
    kit.beams(mesh, c+ray*.09, c+ray*(radius-.06), .05, .035, kit.paint(OAK, rng, n, .1, .01), rng,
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
        kit.beams(mesh, [[-.5*long, s*.44, bed-.06]], [[.5*long+.05, s*.44, bed-.06]], .09, .1, OAK, rng)
        kit.beams(mesh, [[.5*long, s*.40, bed-.06]], [[.5*long+1.75, s*.36, .09]], .07, .075, OAK, rng,
                  bow=[[0., 0., .09]], cuts=6)
        for z in (.18, .42):
            kit.beams(mesh, [[-.5*long, s*.53, bed+z]], [[.5*long, s*.53, bed+z]], .035, .05, OAK, rng)
        x = np.linspace(-.5*long+.05, .5*long-.05, 9)
        kit.rods(mesh, np.stack([x, 0*x+s*.53, 0*x+bed], 1), np.stack([x, 0*x+s*.545, 0*x+bed+.5], 1),
                 .015, OAK, 'timber', 6, rng=rng)
    kit.beams(mesh, [[0., -.5*wide-.2, r]], [[0., .5*wide+.2, r]], .08, .08, OAK, rng)
    n = 7
    y = np.linspace(-.5*wide+.08, .5*wide-.08, n)
    kit.beams(mesh, np.stack([0*y-.5*long, y, 0*y+bed], 1), np.stack([0*y+.5*long, y, 0*y+bed], 1),
              wide/n-.006, .028, kit.paint(OAK, rng, n, .1, .01), rng, cuts=3)
    for x in (-.5*long, .5*long):
        z = np.array([.09, .24, .39])
        kit.beams(mesh, np.stack([0*z+x, 0*z-.5, bed+z], 1), np.stack([0*z+x, 0*z+.5, bed+z], 1), .022,
                  .14, OAK, rng)
    if load:
        for i in range(5):
            sack(mesh, (rng.uniform(-.8, .7), rng.uniform(-.25, .25), bed+.02+.16*(i > 2)), rng)
    return mesh


def sack(mesh, at, rng, size=.30):
    # A full sack that stands, tied at its neck.
    r = size*np.interp(np.linspace(0., 1., 25), [0., .06, .2, .45, .7, .84, .9, .94, 1.],
                       [.35, .60, .70, .68, .56, .30, .13, .14, .24])
    r = np.convolve(np.pad(r, 1, 'edge'), [.25, .5, .25], 'valid')
    z = size*1.9*np.linspace(0., 1., 25)
    yaw = rng.uniform(0., 6.)
    kit.turned(mesh, at, np.stack([r, z], 1), kit.paint([.36, .29, .19], rng, 1, .15, .03)[0], 'linen',
               30, .95, start=yaw)


def table(rng, long=2.2, wide=.8, high=.84, cloth=None):
    """Boards on two trestles, as a stall is set up in the morning."""
    mesh = kit.Mesh()
    n = 4
    y = (np.arange(n)+.5)/n*wide-.5*wide
    kit.beams(mesh, np.stack([0*y-.5*long, y, 0*y+high], 1), np.stack([0*y+.5*long, y, 0*y+high], 1),
              wide/n-.004, .032, kit.paint(OAK*1.15, rng, n, .1, .01), rng, cuts=3)
    for x in (-.32*long, .32*long):
        kit.beams(mesh, [[x, -.5*wide+.03, high-.05]], [[x, .5*wide-.03, high-.05]], .07, .07, OAK, rng)
        for s in (-1., 1.):
            kit.beams(mesh, [[x-.12, s*.27, 0.], [x+.12, s*.27, 0.]],
                      [[x, s*.22, high-.07], [x, s*.22, high-.07]], .05, .045, OAK, rng, cuts=1)
    return mesh


def stall(rng, long=2.4, wide=1.0):
    """A market board under a cloth on four poles."""
    mesh = table(rng, long, wide*.8)
    p = []
    for x in (-.5*long, .5*long):
        for y, h in ((-.62, 2.02), (.55, 2.35)):
            p.append((x, y, h))
    p = np.array(p)
    kit.rods(mesh, p*[1., 1., 0.], p, .024, OAK, 'bark', 8, rng=rng)
    kit.rods(mesh, p[[0, 1]], p[[2, 3]], .02, OAK, 'bark', 8, rng=rng)
    n = 14
    s, t = np.meshgrid(np.linspace(-.04, 1.04, n), np.linspace(-.12, 1.05, n), indexing='ij')
    x = (s-.5)*long
    y = -.62+t*1.17
    z = 2.03+t*.33-.10*np.sin(np.pi*np.clip(t, 0., 1.))-.03*np.cos(np.pi*4*s)*(t < .05)
    z = z-np.maximum(-t, 0.)*1.6
    q = np.stack([x, y, z], -1)
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    i, j = np.meshgrid(np.arange(n-1), np.arange(n-1), indexing='ij')
    w = (i*n+j).ravel()
    f = np.stack([w, w+n, w+n+1, w, w+n+1, w+1], 1).reshape(-1, 3)
    tone = kit.paint([.50, .44, .32], rng, 1, .12, .03)[0]
    mesh.add(q, normal, np.stack([x, y], -1), np.broadcast_to(tone, q.shape), 'linen', f, .95)
    for x in (-.8, -.25, .35, .85):
        kind = rng.integers(3)
        if kind == 0:
            b = basket(rng, .16, .17)
            b.parts = [b.arrays()[0]+np.array([x, 0., .86]+[0.]*11, 'f4')]
            mesh.join(b)
            c = rng.uniform(-.1, .1, (22, 3))*[1., 1., .15]+[x, 0., .985]
            for o in c:
                kit.turned(mesh, o, [(0., 0.), (.026, .012), (.03, .028), (.02, .046), (0., .052)],
                           kit.paint([.35, .16, .05], rng, 1, .3, .2)[0], 'plain', 8, .5)
        elif kind == 1:
            for _ in range(3):
                o = np.array([x+rng.uniform(-.1, .1), rng.uniform(-.2, .2), .857])
                kit.turned(mesh, o, [(0., 0.), (.085, .006), (.10, .035), (.07, .066), (0., .078)],
                           kit.paint([.30, .19, .09], rng, 1, .15, .05)[0], 'earth', 16, .8)
        else:
            kit.boxes(mesh, [[x, 0., .857+.05]], [.2, .15, .05], kit.paint([.24, .12, .09], rng, 1, .5,
                                                                           .3), rng, bevel=.03,
                      kind='linen', rough=.95)
    return mesh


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
