"""What lies on the ground: cobbles, litter, turf, and the things of a street."""
import numpy as np
from scipy.spatial import cKDTree

import kit
from house import OAK
from kit import UP, unit

PEBBLES = np.array([[.235, .215, .185], [.20, .165, .125], [.33, .30, .245], [.125, .12, .115],
                    [.215, .15, .115], [.27, .235, .18]])
MUD = np.array([.092, .070, .049])
IRON = np.array([.075, .068, .06])


def cobbles(period, rng, pitch=.118):
    """River cobbles set in mud, in square metres that fit together round a
    square of period metres."""
    n = int(round(period/pitch))
    step = period/n
    # Stones that push each other apart lie close and in no rows.
    k = int(1.04*n*n)
    q = rng.uniform(0., period, (k, 2))
    for turn in range(60):
        far, near = cKDTree(q, boxsize=period).query(q, 7)
        away = q[:, None]-q[near[:, 1:]]
        away -= period*np.round(away/period)
        push = np.maximum(1.06*step-far[:, 1:], 0.)/np.maximum(far[:, 1:], 1e-6)
        q = (q+.42*(away*push[..., None]).sum(1)) % period
    x, y = np.minimum(q, period-1e-6).T
    size = np.clip(rng.lognormal(0., .16, k), .7, 1.42)*step*.55
    aspect = rng.uniform(.68, 1., k)
    yaw = rng.uniform(0., np.pi, k)
    high = size*rng.uniform(.42, .66, k)
    sink = rng.normal(-.013, .005, k)
    around = 12
    a = np.linspace(0., 2*np.pi, around, endpoint=False)
    power = rng.uniform(2.1, 3.1, k)[:, None]
    round_ = (abs(np.cos(a))**power+abs(np.sin(a))**power)**(-1./power)
    lump = 1.+.05*np.cos(2*a+rng.uniform(0., 6., (k, 1)))+.045*np.cos(3*a+rng.uniform(0., 6., (k, 1)))
    radial = round_*lump*size[:, None]
    rings = [(1., -.55), (.993, .12), (.95, .34), (.87, .54), (.75, .715), (.59, .85), (.40, .94), (.2, .985)]
    ca, sa = np.cos(yaw)[:, None], np.sin(yaw)[:, None]
    p = np.empty((k, len(rings), around, 3))
    lean = rng.normal(0., .10, (k, 2))
    for r, (f, h) in enumerate(rings):
        u, v = radial*f*np.cos(a), radial*f*np.sin(a)*aspect[:, None]
        p[:, r, :, 0] = u*ca-v*sa
        p[:, r, :, 1] = u*sa+v*ca
        p[:, r, :, 2] = h*high[:, None]+p[:, r, :, 0]*lean[:, :1]+p[:, r, :, 1]*lean[:, 1:]
    p[..., 2] += sink[:, None, None]
    crown = np.stack([np.zeros(k), np.zeros(k), high+sink], 1)
    da = np.roll(p, -1, 2)-np.roll(p, 1, 2)
    up = np.concatenate([p[:, 1:], np.broadcast_to(crown[:, None, None], (k, 1, around, 3))], 1)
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
    tone = PEBBLES[rng.integers(len(PEBBLES), size=k)]*np.exp(rng.normal(0., .18, (k, 1)))
    out = {}
    for cx in range(period):
        for cy in range(period):
            ids = np.where((np.floor(x) == cx) & (np.floor(y) == cy))[0]
            m = len(ids)
            mesh = kit.Mesh()
            base = np.stack([x[ids]-cx-.5, y[ids]-cy-.5, np.zeros(m)], 1)
            v = np.concatenate([p[ids].reshape(m, -1, 3), crown[ids][:, None]], 1)
            nn = np.concatenate([normal[ids].reshape(m, -1, 3),
                                 unit(np.stack([-lean[ids, 0], -lean[ids, 1], np.ones(m)], 1))[:, None]],
                                1)
            dirt = np.clip((v[..., 2]-sink[ids][:, None])/high[ids][:, None], 0., 1.)
            mix = np.clip(1.25*dirt+.15, 0., 1.)[..., None]
            col = tone[ids][:, None]*mix+MUD*(1.-mix)
            uv = v[..., :2]+rng.uniform(0., 2., (m, 1, 2))
            mesh.add(v+base[:, None], nn, uv, col, 'lime_mortar',
                     faces[None]+np.arange(m)[:, None, None]*v.shape[1], .74)
            out[cx, cy] = mesh
    return out


def litter(rng, count=150):
    """Trodden straw on a square metre."""
    mesh = kit.Mesh()
    k = count
    c = np.stack([rng.uniform(-.5, .5, k), rng.uniform(-.5, .5, k), rng.uniform(.02, .038, k)], 1)
    yaw = rng.uniform(0., np.pi, k)
    long = rng.uniform(.03, .13, k)
    d = np.stack([np.cos(yaw), np.sin(yaw), rng.normal(0., .06, k)], 1)
    kit.rods(mesh, c-d*long[:, None], c+d*long[:, None], rng.uniform(.0012, .0023, k),
             kit.paint([.40, .30, .135], rng, k, .3, .08), 'plain', 4, .8)
    return mesh


def turf(rng, count=1500, high=.10):
    """Short grass on a square metre, blade by blade."""
    mesh = kit.Mesh()
    k = count
    root = np.stack([rng.uniform(-.52, .52, k), rng.uniform(-.52, .52, k), np.full(k, -.015)], 1)
    yaw = rng.uniform(0., 2*np.pi, k)
    long = high*rng.lognormal(0., .33, k)
    lean = rng.uniform(.15, .85, k)
    d = np.stack([np.cos(yaw), np.sin(yaw), np.zeros(k)], 1)
    side = np.stack([-d[:, 1], d[:, 0], np.zeros(k)], 1)*rng.uniform(.0016, .0034, k)[:, None]
    tone = kit.paint([.100, .142, .044], rng, k, .28, .10)
    dry = rng.random(k) < .24
    tone[dry] = kit.paint([.27, .22, .10], rng, int(dry.sum()), .2, .05)
    pts = []
    for t in (0., .45, .8):
        c = root+UP*(long*t*(1.-.25*lean*t))[:, None]+d*(long*lean*t*t)[:, None]
        pts += [c-side*(1.-.6*t), c+side*(1.-.6*t)]
    pts.append(root+UP*(long*(1.-.25*lean))[:, None]+d*(long*lean)[:, None])
    p = np.stack(pts, 1)
    n = unit(UP*.8-d*lean[:, None]*.5+rng.normal(0., .12, (k, 3)))
    f = np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4], [4, 5, 6]])
    shade = np.array([.45, .45, .8, .8, 1., 1., 1.1])[None, :, None]
    mesh.add(p, np.broadcast_to(n[:, None], p.shape), np.zeros((k, 7, 2)),
             tone[:, None]*shade, 'plain', f[None]+np.arange(k)[:, None, None]*7, .72)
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
            b.parts = [b.arrays()[0]+np.array([x, 0., .86]+[0.]*10, 'f4')]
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
