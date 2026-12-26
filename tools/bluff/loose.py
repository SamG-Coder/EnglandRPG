"""What lies on the floor of the winter wood: dead oak leaves, small stones,
twigs, dry grass and a fallen branch, all of them real shapes. Each kind comes
in many forms that are laid out over and over, turned and in other sizes."""
import numpy as np

import kit
import spur
from weather import noise, smooth
from wood import dice

if 'blades' not in kit.KIND:
    kit.KIND['blades'] = len(kit.KINDS)
    kit.KINDS.append('blades')

LEAVES, STONES, TWIGS, GRASS, CRUMBS, COBBLES, DAMP = 30, 20, 14, 8, 8, 24, 10
BROWNS = np.array([(.185, .101, .070), (.225, .137, .098), (.150, .080, .058), (.270, .182, .136), (.200, .092, .062), (.112, .066, .050), (.340, .250, .192), (.165, .066, .046)])
GREYS = np.array([(.285, .248, .205), (.225, .194, .160), (.345, .305, .252), (.250, .204, .156), (.175, .150, .124), (.440, .400, .345), (.290, .228, .168)])

# Against the photograph both were too colourful.
BROWNS, GREYS = (q*k+q.mean(1, keepdims=True)*(1.-k) for q, k in ((BROWNS*[1.06, .92, 1.], .86), (GREYS, .62)))


def quads(rows, cols):
    i, j = (q.ravel() for q in np.meshgrid(np.arange(rows-1), np.arange(cols-1), indexing='ij'))
    a = i*cols+j
    return np.concatenate([np.stack([a, a+1, a+cols+1], 1), np.stack([a, a+cols+1, a+cols], 1)])


def leaf(rng, long, rows=25, cols=9, tone=None):
    """A dead leaf of an oak: lobes, a midrib with side veins to the lobes, and
    curled as it dried. Its foot is at nought and it lies along x."""
    lobes = rng.integers(3, 6)
    v = np.linspace(0., 1., rows)
    u = np.linspace(-1., 1., cols)
    # wide beyond the middle, thin at the stalk
    body = np.sin(np.pi*np.clip(v, 0., 1.)**rng.uniform(1.05, 1.45))**.72
    deep = rng.uniform(.16, .52)
    wave = lambda side: .5+.5*np.cos(2.*np.pi*(lobes*(v*.94-.02)+.5*side+rng.uniform(-.05, .05)))
    half = long*rng.uniform(.25, .34)
    left, right = (body*(1.-deep*wave(rng.uniform(-.12, .12))) for _ in range(2))
    wide = np.where(u[None] < 0., left[:, None], right[:, None])*half+.0010
    x = v[:, None]*long+abs(u)[None]*wide*.38*(1.-v[:, None])       # the lobes point forwards
    y = u[None]*wide
    # stalk
    stalk = v < .10
    y[stalk] = u[None]*.0011
    # dried: rolled along or across, cupped, twisted
    bend, cup, twist = rng.normal(.5, 1.0), rng.normal(.9, 1.1), rng.normal(0., .55)
    crimp = rng.uniform(.3, 1.6)
    a = bend*(v-.4)
    along = np.cumsum(np.cos(a))/rows*long
    up = np.cumsum(np.sin(a))/rows*long
    c = cup*abs(u)[None]
    yy = np.sign(y)*wide*np.where(abs(c) > 1e-3, np.sin(c*abs(u))/np.maximum(abs(cup)*abs(u), 1e-3)*np.sign(cup), abs(u)[None])
    yy[:, cols//2] = 0.
    lift = wide*np.where(abs(cup) > 1e-3, (1.-np.cos(c*abs(u)))/max(abs(cup), 1e-3)*np.sign(cup), 0.)
    ripple = crimp*.045*wide*np.sin(2.*np.pi*lobes*v[:, None]+rng.uniform(0., 6.)+2.*np.sign(u)[None])*abs(u)[None]
    vein = abs(((v[:, None]-.32*abs(u)[None])*lobes+.5) % 1.-.5)
    z = up[:, None]+lift+ripple+.0008*np.exp(-(vein/.13)**2)*(abs(u)[None] < .95)
    th = twist*(v[:, None]-.3)
    x = along[:, None]+(x-v[:, None]*long)
    y, z = yy*np.cos(th)-(z-up[:, None])*np.sin(th), up[:, None]+yy*np.sin(th)+(z-up[:, None])*np.cos(th)
    p = np.stack([x, y, z], -1)
    n = kit.unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
    n = np.where(n[..., 2:] < 0., -n, n)
    tone = (BROWNS[rng.integers(len(BROWNS))] if tone is None else np.asarray(tone))*np.exp(rng.normal(0., .18))
    rib = np.exp(-(u[None]/.10)**2)
    side = np.exp(-(vein/.10)**2)*(1.-abs(u)[None])
    blotch = noise(np.stack([v[:, None]+0.*u, .6*u[None]+0.*v[:, None], 0.*z], -1).reshape(-1, 3), .16, int(rng.integers(1 << 20))).reshape(z.shape)
    shade = (1.+.45*rib+.25*side)*np.exp(.75*(blotch-.5))*(1.-.26*abs(u)[None]**3)
    rgb = np.clip(tone*shade[..., None], .01, .8)
    return p.reshape(-1, 3), n.reshape(-1, 3), rgb.reshape(-1, 3), quads(rows, cols)


def turned(p, n, yaw, lean, roll):
    cy, sy, cl, sl, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(lean), np.sin(lean), np.cos(roll), np.sin(roll)
    m = np.array([[cy, -sy, 0.], [sy, cy, 0.], [0., 0., 1.]])@np.array([[cl, 0., sl], [0., 1., 0.], [-sl, 0., cl]])@np.array([[1., 0., 0.], [0., cr, -sr], [0., sr, cr]])
    return p@m.T, n@m.T


def leaves(k):
    """A patch as wide as an arm is long, with leaves over leaves."""
    rng = np.random.default_rng([4711, k])
    mesh = kit.Mesh()
    many = int(rng.integers(26, 40)) if k < LEAVES-6 else int(rng.integers(3, 7))
    for m in range(many):
        long = float(np.clip(rng.normal(.100, .025), .050, .155))
        p, n, rgb, f = leaf(rng, long)
        p = p-[.5*long, 0., 0.]
        p, n = turned(p, n, rng.uniform(0., 2.*np.pi), rng.normal(0., .22), rng.normal(0., .30)+(np.pi if rng.random() < .4 else 0.))
        n = np.where(n[:, 2:] < -.0, n, n)
        low = np.percentile(p[:, 2], 12)
        at = np.r_[rng.normal(0., .20, 2), .002+.022*rng.random()**1.5*(m/many)-low]
        mesh.add(p+at, n, np.zeros((len(p), 2)), rgb, 'blades', f, .74, .30)
    return mesh


def crumbs(k):
    """What feet and frost make of leaves: torn bits as wide as a finger."""
    rng = np.random.default_rng([4757, k])
    mesh = kit.Mesh()
    for _ in range(int(rng.integers(80, 110))):
        long, wide = rng.uniform(.008, .034), rng.uniform(.006, .018)
        u, v = np.meshgrid(np.linspace(-.5, .5, 3), np.linspace(-.5, .5, 4), indexing='ij')
        # torn, so that no side is straight
        x = u*long*(1.+rng.normal(0., .20, u.shape))+rng.normal(0., .0012, u.shape)
        y = v*wide*(1.+rng.normal(0., .20, u.shape))+rng.normal(0., .0012, u.shape)
        z = rng.normal(0., 9.)*x*x+rng.normal(0., 14.)*y*y+rng.normal(0., .0006, u.shape)
        p = np.stack([x, y, z], -1)
        n = kit.unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
        n = np.where(n[..., 2:] < 0., -n, n)
        p, n = turned(p.reshape(-1, 3), n.reshape(-1, 3), rng.uniform(0., 6.28), rng.normal(0., .25), rng.normal(0., .25))
        tone = BROWNS[rng.integers(len(BROWNS))]*np.exp(rng.normal(0., .30))
        at = np.r_[rng.normal(0., .13, 2), .0015+.004*rng.random()-np.percentile(p[:, 2], 20)]
        mesh.add(p+at, n, np.zeros((len(p), 2)), np.clip(tone*np.exp(rng.normal(0., .08, (len(p), 1))), .01, .8), 'blades', quads(3, 4), .80, .22)
    return mesh


def sphere(cuts):
    import trimesh
    s = trimesh.creation.icosphere(subdivisions=cuts)
    return np.array(s.vertices), np.array(s.faces)


BALLS = {c: sphere(c) for c in (1, 2, 3, 4)}


def chip(rng, size, cuts):
    """A small stone as a frost or a hammer leaves it: broken planes that meet
    at worn edges, longer than it is wide and rather flat."""
    v, f = BALLS[cuts]
    many = int(rng.integers(7, 12))
    # Six of them close it on every side.
    box = np.concatenate([np.eye(3), -np.eye(3)])
    side = kit.unit(np.r_[rng.normal(size=(many, 3))*[1., 1., .55], box]+rng.normal(0., .12, (many+6, 3)))
    away = np.r_[rng.uniform(.55, 1., many), rng.uniform(.75, 1.05, 6)]
    # The nearest plane in every direction, softly, so that no edge is a knife.
    near = np.maximum(v@side.T, 1.e-3)/away
    p = v/((near**14).sum(1)**(1./14.))[:, None]
    p = p*[1., rng.uniform(.50, .88), rng.uniform(.26, .58)]
    p = p+kit.unit(p)*(.050*(noise(p*1., .40, int(rng.integers(1 << 20)))-.5))[:, None]
    p = p*.5*size/np.abs(p[:, 0]).max()
    a, b, c = (p[f[:, k]] for k in range(3))
    face = np.cross(b-a, c-a)
    n = np.zeros_like(p)
    for k in range(3):
        np.add.at(n, f[:, k], face)
    return p, kit.unit(n), f


def stones(k, wet=False):
    """Small stones side by side, a few larger ones among them, half in the
    ground."""
    rng = np.random.default_rng([4712, k])
    mesh = kit.Mesh()
    laid = []
    for m in range(int(rng.integers(300, 380))):
        size = float(np.clip(0.0125*np.exp(rng.normal(0., .46)), .006, .048))
        for _ in range(12):
            at = rng.normal(0., .155, 2)
            if all(np.hypot(*(at-q)) > .36*(size+w) for q, w in laid):
                break
        else:
            continue
        laid.append((at, size))
        cuts = 3 if size > .022 else 2 if size > .010 else 1
        p, n, f = chip(rng, size, cuts)
        p, n = turned(p, n, rng.uniform(0., 2.*np.pi), rng.normal(0., .18), rng.normal(0., .18))
        tone = GREYS[rng.integers(len(GREYS))]*np.exp(rng.normal(0., .20))
        speck = np.exp(.45*(noise(p+[m, 0., 0.], .006, 77+k)-.5))[:, None]
        # earth clings to its foot
        foot = smooth((.12*size-p[:, 2])/(.25*size))[:, None]
        rgb = tone*speck*(1.-.55*foot)+np.array([.075, .060, .046])*.45*foot
        p = p+[*at, float(-p[:, 2].min())*.55-.0015]
        chart = np.column_stack([p[:, 0]+.37*p[:, 2], p[:, 1]+.53*p[:, 2]])+.0137*m
        mesh.add(p, n, chart, np.clip(rgb*(.50 if wet else 1.), .008, .8), 'chip', f, .36 if wet else .82)
    return mesh


def cobble(k, wet=False):
    """One stone that the river has rolled, a hand long. It is laid in other
    sizes, see rolled."""
    rng = np.random.default_rng([4716, k])
    mesh = kit.Mesh()
    v, f = BALLS[4]
    seed = int(rng.integers(1 << 20))
    # Rolled round, but none of them quite even. Here and there a chip has gone,
    # and its edge is worn as well.
    p = v*(1.+.34*(noise(v, 1.05, seed)-.5)+.10*(noise(v, .42, seed+1)-.5)+.018*(noise(v, .09, seed+2)-.5))[:, None]
    for _ in range(int(rng.integers(0, 3))):
        d = kit.unit(rng.normal(size=3))
        out = p@d-rng.uniform(.68, .86)
        p = p-np.where(out > 0., out-.10*np.tanh(out/.10), 0.)[:, None]*d
    p = p*[1., rng.uniform(.62, .94), rng.uniform(.36, .66)]
    p = p*.05/abs(p[:, 0]).max()
    n = np.zeros_like(p)
    face = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
    for c in range(3):
        np.add.at(n, f[:, c], face)
    p, n = turned(p, kit.unit(n), rng.uniform(0., 2.*np.pi), rng.normal(0., .16), rng.normal(0., .16))
    tone = GREYS[k % len(GREYS)]*np.array([1., .74, .88, 1.12, .62, .8, 1.])[k*3 % 7]*np.exp(rng.normal(-.10, .12))
    grain = np.exp(.45*(noise(p, .008, 97+k)-.5)+.50*(noise(p, .035, 98+k)-.5))[:, None]
    if k % 4 == 1:                                   # a vein of quartz goes through some of them
        d = kit.unit(rng.normal(size=3))
        vein = np.exp(-((p@d-.008+.006*(noise(p, .02, seed+3)-.5))/.0016)**2)[:, None]
        grain = grain*(1.+1.1*vein)
    foot = smooth((-.004-p[:, 2])/.012)[:, None]
    p = p-[0., 0., float(p[:, 2].min())*(1.-rng.uniform(.18, .42))]
    rgb = tone*grain*(1.-.35*foot)
    chart = np.column_stack([p[:, 0]+.37*p[:, 2], p[:, 1]+.53*p[:, 2]])+.0137*k
    # Water fills its pores, so it is darker and shines.
    mesh.add(p, n, chart, np.clip(rgb*(.50 if wet else 1.), .008, .8), 'chip', f, .34 if wet else .80)
    return mesh


def rolled():
    """Where the rolled stones lie: the large ones first, and none in another."""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(4718)
    n = 60000
    x, y = rng.uniform(-44., 44., n), rng.uniform(24., 62., n)
    up = spur.height(x, y)-spur.LEVEL
    p = np.stack([x, y, 0.*x], 1)
    lies = spur.shingle(x, y, up+spur.LEVEL)*(up > -.85)*np.clip(2.*noise(p, 2.4, 994)+.7*noise(p, .8, 993)-.75, 0., 1.)
    on = rng.random(n) < lies
    x, y, up = x[on], y[on], up[on]
    size = np.clip(.072*np.exp(rng.normal(0., .52, len(x))), .034, .30)
    order = np.argsort(-size)
    x, y, up, size = x[order], y[order], up[order], size[order]
    at = np.stack([x, y], 1)
    keep = np.ones(len(x), bool)
    pairs = cKDTree(at).query_pairs(.30, output_type='ndarray')
    pairs = pairs[np.lexsort((pairs[:, 1], pairs[:, 0]))]
    close = np.hypot(*(at[pairs[:, 0]]-at[pairs[:, 1]]).T) < .44*(size[pairs[:, 0]]+size[pairs[:, 1]])
    for a, b in pairs[close]:
        if keep[a]:
            keep[b] = False
    x, y, up, size = x[keep], y[keep], up[keep], size[keep]
    dx, dy = spur.slope(x, y, .10)
    rows = np.stack([x, y, spur.height(x, y)-.004, rng.uniform(0., 2.*np.pi, len(x)), size/.1, dx, dy], 1)
    which, damp = rng.integers(COBBLES, size=len(x)), up < .075+.03*rng.normal(size=len(x))
    return {f'{name} {k+1:02}': rows[(which == k) & own] for name, own in (('Cobble', ~damp), ('Washed', damp)) for k in range(COBBLES)}


def tube(mesh, line, thin, rgb, rng, kind='crust', around=8, rough=.88, knots=.12, cover=0.):
    """A crooked round thing along a line, closed at its ends."""
    p = np.asarray(line, float)
    r = np.asarray(thin, float)
    t = kit.unit(np.gradient(p, axis=0))
    u = kit.unit(np.cross(t, np.where(abs(t[:, 2:]) > .9, [[1., 0., 0.]], [[0., 0., 1.]])))
    w = np.cross(t, u)
    a = np.linspace(0., 2.*np.pi, around+1)
    R = r[:, None]*(1.+knots*np.sin(3.*a+2.*np.arange(len(p))[:, None])*rng.uniform(.3, 1.))
    R[:, -1] = R[:, 0]
    ring = np.cos(a)[None, :, None]*u[:, None]+np.sin(a)[None, :, None]*w[:, None]
    q = p[:, None]+ring*R[..., None]
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    uv = np.stack(np.broadcast_arrays(a[None]*np.median(r), s[:, None]), -1)+rng.uniform(0., 2., 2)
    tone = np.broadcast_to(np.asarray(rgb, float), (len(p), 3))[:, None]*np.exp(rng.normal(0., .10, (len(p), around+1, 1)))
    f = quads(len(p), around+1)
    mesh.add(q, ring, uv, np.clip(tone, .004, .8), kind, f[:, ::-1], rough, cover)
    for e, d, order in ((0, -1., 1), (-1, 1., -1)):
        c = np.concatenate([p[e][None], q[e, :-1]])
        k = np.arange(around)
        g = np.stack([0*k, 1+k, 1+(k+1) % around], 1)
        mesh.add(c, np.broadcast_to(d*t[e], c.shape), c[:, :2], np.broadcast_to(np.array([.26, .20, .14]), c.shape), kind, g[:, ::order], rough)


def twig(rng, long, thick):
    m = int(np.clip(long/.022, 5, 16))
    way = np.cumsum(np.r_[0., rng.normal(0., .13, m-1)])
    step = long/(m-1)
    p = np.stack([np.cumsum(np.cos(way))*step, np.cumsum(np.sin(way))*step, .3*thick+.012*long*np.abs(np.sin(np.linspace(0., 3., m)+rng.uniform(0, 6)))], 1)
    return p-p.mean(0)*[1., 1., 0.], np.linspace(thick, .45*thick, m)


def twigs(k):
    rng = np.random.default_rng([4713, k])
    mesh = kit.Mesh()
    for _ in range(int(rng.integers(3, 9)) if k < TWIGS-3 else 1):
        big = k >= TWIGS-3
        long, thick = (rng.uniform(.5, 1.1), rng.uniform(.007, .013)) if big else (rng.uniform(.07, .34), rng.uniform(.0011, .0038))
        p, r = twig(rng, long, thick)
        a = rng.uniform(0., 2.*np.pi)
        spin = np.array([[np.cos(a), -np.sin(a), 0.], [np.sin(a), np.cos(a), 0.], [0., 0., 1.]])
        at = np.r_[rng.normal(0., .20, 2) if not big else (0., 0.), .004]
        # The map of the bark takes more than half of it.
        tone = 2.3*np.array([(.120, .088, .062), (.165, .126, .090), (.082, .060, .043)][rng.integers(3)])
        tube(mesh, p@spin.T+at, r, tone, rng, around=7 if big else 5)
        for _ in range(rng.integers(0, 4) if long > .15 else 0):
            j = rng.integers(1, len(p)-1)
            q, w = twig(rng, long*rng.uniform(.15, .4), r[j]*.6)
            b = a+np.arctan2(*(p[j]-p[j-1])[[1, 0]])+rng.choice([-1, 1])*rng.uniform(.4, 1.)
            s = np.array([[np.cos(b), -np.sin(b), 0.], [np.sin(b), np.cos(b), 0.], [0., 0., 1.]])
            tube(mesh, (q-q[0]*[1., 1., 0.])@s.T+(p[j]@spin.T)*[1., 1., 1.]+at, w, tone, rng, around=5)
    return mesh


def grass(k):
    """A tuft of the summer's grass, dry and laid over."""
    rng = np.random.default_rng([4714, k])
    mesh = kit.Mesh()
    n = int(rng.integers(45, 90))
    rows = 7
    root = rng.normal(0., .020, (n, 2))
    a = np.arctan2(root[:, 1], root[:, 0])+rng.normal(0., .8, n)
    long, wide = rng.uniform(.05, .20, n), rng.uniform(.0012, .0027, n)
    fall = rng.uniform(.7, 2.5, n)
    s = np.linspace(0., 1., rows)
    lean = .15+fall[:, None]*s[None]
    out = np.cumsum(np.sin(lean), 1)/rows*long[:, None]
    up = np.maximum(np.cumsum(np.cos(lean), 1)/rows*long[:, None], .003+.004*s)
    mid = np.stack([root[:, :1]+np.cos(a)[:, None]*out, root[:, 1:]+np.sin(a)[:, None]*out, up], -1)
    side = np.stack([-np.sin(a), np.cos(a), 0.*a], -1)
    w = wide[:, None]*(1.-s[None]**2.2)+.0002
    p = np.stack([mid-side[:, None]*w[..., None], mid+side[:, None]*w[..., None]], 2)
    nn = kit.unit(np.cross(np.gradient(mid, axis=1), side[:, None]))
    nn = np.where(nn[..., 2:] < 0., -nn, nn)
    tone = np.array([(.36, .28, .165), (.30, .225, .125), (.22, .20, .10), (.42, .345, .22)])[rng.integers(4, size=n)]*np.exp(rng.normal(0., .15, (n, 1)))
    rgb = tone[:, None, None]*(.55+.5*s)[None, :, None, None]
    f = quads(rows, 2)
    mesh.add(p.reshape(-1, 3), np.repeat(nn[:, :, None], 2, 2).reshape(-1, 3), np.zeros((n*rows*2, 2)),
             np.broadcast_to(rgb, (n, rows, 2, 3)).reshape(-1, 3), 'blades', (f[None]+2*rows*np.arange(n)[:, None, None]).reshape(-1, 3), .80, .30)
    return mesh


def branch(mesh):
    """The pale fallen branch on the right, from the photograph: its bark has
    gone and the wood is grey."""
    import view
    rng = np.random.default_rng(4715)
    rows = [(1392, 984, 7), (1430, 1003, 15), (1480, 1030, 17), (1535, 1062, 19), (1575, 1082, 21), (1608, 1100, 22), (1632, 1116, 20), (1652, 1131, 13)]
    p = np.array([spur.foot(x, y) for x, y, _ in rows])
    from trunks import curve
    r = np.array([.5*w*q[1]/view.FOCAL for (_, _, w), q in zip(rows, p)])
    p[:, 2] = spur.height(p[:, 0], p[:, 1])+.9*r+[0., .02, .012, .004, .010, .020, .008, 0.]
    _, c = curve(np.column_stack([p, r]), 90)
    c[:, :3] += rng.normal(0., .0022, (90, 3))
    # Half rotten: eaten away here and there, and earth and moss in the hollows.
    c[:, 3] *= .80*(1.+.16*(noise(c[:, :3], .07, 89)-.5)+.5*(noise(c[:, :3], .3, 90)-.5))
    rot = smooth((noise(c[:, :3], .075, 91)-.46)/.16)[:, None]
    tone = np.array([.36, .31, .25])*np.exp(.9*(noise(c[:, :3]*[1., 1., 0.], .12, 88)-.5))[:, None]
    tone = tone*(1.-.72*rot)+np.array([.060, .048, .034])*.72*rot
    tube(mesh, c[:, :3], c[:, 3], tone, rng, 'crust', 26, .90, .05)
    for at, a, long in ((22, .9, .34), (38, -1.0, .42), (52, .8, .22), (66, -.7, .5)):
        q, w = twig(rng, long, c[at, 3]*.5)
        d = c[at+1, :3]-c[at-1, :3]
        b = np.arctan2(d[1], d[0])+a+np.pi
        s = np.array([[np.cos(b), -np.sin(b), 0.], [np.sin(b), np.cos(b), 0.], [0., 0., 1.]])
        q = (q-q[0]*[1., 1., 0.])@s.T+c[at, :3]*[1., 1., 0.]
        q[:, 2] = np.linspace(c[at, 2], 0., len(q))*0.+np.maximum(spur.height(q[:, 0], q[:, 1])+w+.004, c[at, 2]-np.linspace(0., .06, len(q)))
        tube(mesh, q, w, np.array([.42, .36, .29]), rng, 'crust', 7, .86)


def driftwood(mesh):
    """What the river has left on its shore when it stood higher: two trunks
    without bark and some boughs, grey and washed smooth."""
    rng = np.random.default_rng(4717)
    for x, along, long, thick, lift in ((3.4, .16, 5.6, .15, .62), (-9.5, -.22, 3.7, .095, .50), (15.6, .35, 2.6, .055, .34), (.6, -.5, 1.9, .036, .22),
                                        (-3.9, .7, 1.4, .030, .30), (19.8, -.1, 4.4, .12, .66), (-17.5, .25, 5.1, .13, .58), (8.2, .9, 1.1, .024, .20)):
        # So high above the water it came to lie.
        y = np.arange(30., 60., .02)
        at = np.array([x, y[np.argmax(spur.height(x+0.*y, y) < spur.LEVEL+lift)]])
        m = int(40+12*long)
        s = np.linspace(-.5, .5, m)
        bend = along+.22*np.sin(3.1*s+x)+.10*np.sin(9.*s+2.*x)
        line = np.cumsum(np.stack([np.cos(bend), np.sin(bend)], 1), 0)*long/m
        line = line-line.mean(0)+at
        r = thick*(1.-.45*(s+.5))*(1.+.20*(noise(np.stack([6.*s, 0.*s+x, 0.*s], 1), .8, 991)-.5))
        r[-6:] *= np.linspace(1., .35, 6)
        # A trunk is stiff. It lies on the two places that carry it, and a little sunk in.
        under = spur.height(*line.T)
        a = np.polyfit(s, under, 1)
        flat = np.polyval(a, s)
        z = flat+(under-flat).max()*.55+.72*r if thick > .05 else under+.8*r
        rot = noise(np.stack([20.*s, 0.*s+x, 0.*s], 1), 1.3, 992)
        tone = np.array([.215, .188, .158])*np.exp(1.1*(rot-.5)+.5*(noise(np.stack([90.*s, 0.*s+x, 0.*s], 1), 1.1, 993)-.5))[:, None]
        tube(mesh, np.column_stack([line, z]), r, tone, rng, 'crust', 22 if thick > .05 else 12, .88, .07)
        for _ in range(int(rng.integers(1, 4))):
            j = int(rng.integers(m//5, m*4//5))
            q, w = twig(rng, rng.uniform(3., 8.)*r[j], r[j]*rng.uniform(.25, .5))
            up = np.array([*(rng.normal(0., .5)*(line[j+1]-line[j-1])/np.hypot(*(line[j+1]-line[j-1]))), .8])+[*(.6*rng.choice([-1., 1.])*np.array([-np.sin(bend[j]), np.cos(bend[j])])), 0.]
            up = up/np.linalg.norm(up)
            stub = np.array([*line[j], z[j]])+np.linalg.norm(q-q[0], axis=1)[:, None]*up
            tube(mesh, stub, w, tone[j], rng, 'crust', 8, .88)


def spots(cell, box, salt, want):
    """One spot in every cell where want says so: x, y and its numbers."""
    x0, x1, y0, y1 = box
    i, j = (q.ravel() for q in np.meshgrid(np.arange(int(np.floor(x0/cell)), int(np.ceil(x1/cell))),
                                           np.arange(int(np.floor(y0/cell)), int(np.ceil(y1/cell))), indexing='ij'))
    x, y = (i+dice(i, j, salt))*cell, (j+dice(i, j, salt+1))*cell
    on = dice(i, j, salt+2) < want(x, y)
    return x[on], y[on], i[on], j[on]


def lay(name, forms, x, y, i, j, salt, low, high, lift=0., first=0, steep=1.35):
    dx, dy = spur.slope(x, y, .10)
    rows = np.stack([x, y, spur.height(x, y)+lift, 2.*np.pi*dice(i, j, salt), low+(high-low)*dice(i, j, salt+1), dx, dy], 1)
    which = first+(dice(i, j, salt+2)*forms).astype(int)
    flat = np.hypot(dx, dy) < steep
    return {f'{name} {k+1:02}': rows[flat & (which == k)] for k in range(first, first+forms)}


def covered(x, y):
    """How thick the leaves lie, from nought to one."""
    p = np.stack([x, y, 0.*x], 1)
    drift = noise(p, 1.5, 961)
    on = np.maximum(np.maximum(spur.path(x, y), .88*spur.trodden(x, y)), .985*spur.shingle(x, y))
    return np.clip((1.-on)*(.80+.60*(drift-.35)), 0., 1.)


def all_of_it():
    """Where everything lies: for every form its places."""
    out = {}

    def add(rows):
        for k, v in rows.items():
            if len(v):
                out.setdefault(k, []).append(v)
    # Leaves: over each other near by, thinner where nobody can tell.
    for n, (cell, reach, much, size) in enumerate(((.225, 7.5, .95, .74), (.33, 16., .9, .80), (.62, 34., .85, 1.05))):
        inner = (0., 7.5, 16.)[n]

        def want(x, y):
            r = np.hypot(x, y-2.5)
            return np.where((r < reach) & (r >= inner), much*covered(x, y), 0.)
        x, y, i, j = spots(cell, (-reach, reach, 2.5-reach, 2.5+reach), 5100+50*n, want)
        add(lay('Leaves', LEAVES-6, x, y, i, j, 5110+50*n, .85*size, 1.15*size, .002))
    # their crumbs, on the soil between them and among the stones
    x, y, i, j = spots(.19, (-7., 7., -5., 9.), 5350, lambda x, y: .95-.62*spur.path(x, y))
    add(lay('Crumbs', CRUMBS, x, y, i, j, 5360, .85, 1.2, .001))
    # a few single ones on the stones
    x, y, i, j = spots(.34, (-6., 6., -8., 9.), 5300, lambda x, y: .42*spur.path(x, y)*(noise(np.stack([x, y, 0.*x], 1), .8, 962) > .42))
    add(lay('Leaves', 6, x, y, i, j, 5310, .62, .85, .003, LEAVES-6))
    # Stones on the path, close by each other; a few everywhere.
    for n, (cell, box, much) in enumerate(((.21, (-6., 6., -3., 9.), 1.), (.33, (-14., 14., -30., -3.), .9))):
        x, y, i, j = spots(cell, box, 5400+50*n, lambda x, y: much*np.clip(1.25*spur.path(x, y)-.12, 0., 1.)+.035*(spur.path(x, y) < .1))
        add(lay('Stones', STONES, x, y, i, j, 5410+50*n, .80, 1.18, -.001))
    for n, (cell, reach) in enumerate(((.55, 9.), (1.1, 26.))):
        x, y, i, j = spots(cell, (-reach, reach, 2.-reach, 2.+reach), 5500+50*n, lambda x, y: .62-.30*spur.path(x, y))
        add(lay('Twigs', TWIGS, x, y, i, j, 5510+50*n, .8, 1.25, .008))
    # Dry grass where the stones end and the leaves have not yet won.
    x, y, i, j = spots(.26, (-8., 8., -9., 9.), 5600,
                       lambda x, y: .55*np.exp(-((spur.path(x, y)-.45)/.30)**2)*(noise(np.stack([x, y, 0.*x], 1), .7, 963) > .56))
    add(lay('Grass', GRASS, x, y, i, j, 5610, .22, .50, -.004))
    # Along the way down to the river the ground is as close to the eye.
    lo, hi = spur.WAY.box
    band = (lo[0]-3.5, hi[0]+3.5, 5., 53.)

    def beside(x, y):
        p = spur.WAY.points[::2, :2]
        return np.concatenate([np.hypot(x[k:k+20000, None]-p[:, 0], y[k:k+20000, None]-p[:, 1]).min(1) for k in range(0, max(len(x), 1), 20000)])
    first = lambda x, y, r: np.hypot(x, y-2.5) >= r
    x, y, i, j = spots(.34, band, 5700, lambda x, y: np.where((beside(x, y) < 4.6) & first(x, y, 7.5), .9*covered(x, y), 0.))
    add(lay('Leaves', LEAVES-6, x, y, i, j, 5710, .72, 1.02, .002))
    x, y, i, j = spots(.62, (-40., 40., 5., 56.), 5750, lambda x, y: np.where(first(x, y, 34.) | (abs(x) > 34.), .85*covered(x, y), 0.))
    add(lay('Leaves', LEAVES-6, x, y, i, j, 5760, .9, 1.2, .002))
    way = lambda x, y: spur.trodden(x, y)*(1.-spur.shingle(x, y))
    x, y, i, j = spots(.22, band, 5800, lambda x, y: .85*way(x, y))
    add(lay('Crumbs', CRUMBS, x, y, i, j, 5810, .85, 1.25, .001))
    x, y, i, j = spots(.40, band, 5850, lambda x, y: .42*way(x, y))
    add(lay('Leaves', 6, x, y, i, j, 5860, .62, .9, .003, LEAVES-6))
    x, y, i, j = spots(.42, band, 5900, lambda x, y: .34*way(x, y))
    add(lay('Stones', STONES, x, y, i, j, 5910, .8, 1.15, -.003))
    x, y, i, j = spots(.8, band, 5950, lambda x, y: .4*(beside(x, y) < 4.)*(1.-.7*way(x, y)))
    add(lay('Twigs', TWIGS, x, y, i, j, 5960, .8, 1.3, .008))

    # The shore: washed gravel, rolled stones on it and under the first water, and
    # a line of leaves and sticks where the waves have left them.
    def beach(x, y, deep):
        up = spur.height(x, y)-spur.LEVEL
        return spur.shingle(x, y, up+spur.LEVEL)*(up > -deep)
    for name, forms, low, high in (('Stones', STONES, .07, 9.), ('Damp', DAMP, -9., .07)):
        level = lambda x, y: spur.height(x, y)-spur.LEVEL
        dry = lambda x, y: (level(x, y) >= low) & (level(x, y) < high)
        x, y, i, j = spots(.25, (-14., 24., 40., 60.), 6000, lambda x, y: .92*dry(x, y)*beach(x, y, .75))
        add(lay(name, forms, x, y, i, j, 6010, .95, 1.6, -.002))
        x, y, i, j = spots(.42, (-44., 44., 24., 60.), 6050, lambda x, y: .8*((x < -14.) | (x > 24.))*dry(x, y)*beach(x, y, .5))
        add(lay(name, forms, x, y, i, j, 6060, 1.3, 2.1, -.002))
    add(rolled())

    def strand(x, y):
        up = spur.height(x, y)-spur.LEVEL-.10*(noise(np.stack([x, y, 0.*x], 1), 2.2, 995)-.5)
        return np.exp(-((up-.27)/.055)**2)+.7*np.exp(-((up-.62)/.09)**2)
    x, y, i, j = spots(.30, (-44., 44., 24., 58.), 6150, lambda x, y: .62*strand(x, y))
    add(lay('Leaves', LEAVES, x, y, i, j, 6160, .6, .9, .004))
    x, y, i, j = spots(.42, (-44., 44., 24., 58.), 6200, lambda x, y: .75*strand(x, y))
    add(lay('Twigs', TWIGS, x, y, i, j, 6210, .8, 1.4, .010))
    x, y, i, j = spots(.45, (-44., 44., 24., 58.), 6250, lambda x, y: .5*np.exp(-((spur.height(x, y)-spur.LEVEL-1.0)/.22)**2)*(noise(np.stack([x, y, 0.*x], 1), 1.6, 996) > .45))
    add(lay('Grass', GRASS, x, y, i, j, 6260, .6, 1.5, -.006))
    return {k: np.concatenate(v) for k, v in out.items()}


MAKE = {'Leaves': (leaves, LEAVES), 'Stones': (stones, STONES), 'Twigs': (twigs, TWIGS), 'Grass': (grass, GRASS), 'Crumbs': (crumbs, CRUMBS), 'Cobble': (cobble, COBBLES),
        'Damp': (lambda k: stones(k, True), DAMP), 'Washed': (lambda k: cobble(k, True), COBBLES)}


def form(name):
    kind, k = name.split()
    return MAKE[kind][0](int(k)-1)
