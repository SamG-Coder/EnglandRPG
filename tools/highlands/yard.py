"""What stands about a house in autumn: oats in stooks, wood, hay and peat, and the
great hearth of the castle's kitchen."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
import rubblework as rubble  # noqa: E402
import underwood  # noqa: E402
from kit import UP, unit  # noqa: E402
from quick import noise  # noqa: E402
from weather import smooth  # noqa: E402

STRAW = np.array([.420, .318, .150])
HAY = np.array([[.230, .195, .098], [.180, .165, .078], [.275, .225, .120], [.140, .120, .065]])
PEAT = np.array([[.052, .036, .026], [.068, .046, .032], [.040, .029, .023], [.080, .058, .040]])


def ribbons(mesh, q, wide, tone, kind='plain', rough=.85):
    """Stalks as narrow bands along lines of points, a little hollow, so that they
    catch the light like something round."""
    k, n = q.shape[:2]
    along = unit(np.gradient(q, axis=1))
    side = np.cross(along, unit(q-q.mean((0, 1))*[1., 1., 0.]))
    side = unit(np.where(np.linalg.norm(side, axis=2, keepdims=True) < 1e-3, [1., 0., 0.], side))
    out = np.cross(side, along)
    c = np.array([-1., 0., 1.])[None, None, :, None]
    w = np.broadcast_to(np.asarray(wide, float).reshape(-1, 1) if np.ndim(wide) < 2 else wide, (k, n))[..., None, None]
    p = q[:, :, None]+side[:, :, None]*c*w*.5+out[:, :, None]*(1.-abs(c))*w*.35
    normal = unit(out[:, :, None]+.8*side[:, :, None]*c)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(2), indexing='ij'))
    s = i*3+j
    f = np.concatenate([np.stack([s, s+1, s+4], 1), np.stack([s, s+4, s+3], 1)])
    uv = np.stack([np.broadcast_to(c[..., 0]*.004, p.shape[:3]), np.broadcast_to(np.linspace(0., 1., n)[None, :, None], p.shape[:3])], -1)
    mesh.add(p, normal, uv, np.broadcast_to(tone, p.shape) if np.ndim(tone) == 4 else np.broadcast_to(np.asarray(tone)[:, None, None], p.shape), kind,
             f[None]+np.arange(k)[:, None, None]*3*n, rough)


def sheaf(mesh, foot, top, rng):
    """An armful of oats, tied with a band of its own straw, the ears uppermost."""
    axis = unit(top-foot)
    u = unit(np.cross(axis, [.2, 1., .1]))
    v = np.cross(axis, u)
    long = np.linalg.norm(top-foot)
    shape = lambda s: np.interp(s, [0., .25, .52, .60, .80, 1.], [.155, .120, .082, .080, .125, .185])
    # what is within, so that no light comes through
    a, s = np.meshgrid(np.linspace(0., 2.*np.pi, 29), np.linspace(0., .97, 15), indexing='ij')
    lump = 1.+.16*(noise(np.column_stack([np.cos(a.ravel())*2., np.sin(a.ravel())*2., s.ravel()*3.])+foot*7., .5, 1901)-.5).reshape(a.shape)
    r = shape(s)*.90*lump
    p = foot+axis*(s*long)[..., None]+(np.cos(a)[..., None]*u+np.sin(a)[..., None]*v)*r[..., None]
    n = unit(np.cos(a)[..., None]*u+np.sin(a)[..., None]*v)
    i, j = (q.ravel() for q in np.meshgrid(np.arange(28), np.arange(14), indexing='ij'))
    w = i*15+j
    mesh.add(p, n, np.stack([a*.13, s*long], -1), np.broadcast_to(STRAW*.42, p.shape), 'straw', np.concatenate([np.stack([w, w+15, w+16], 1), np.stack([w, w+16, w+1], 1)]), .95)
    k = 520
    a = 2.399963*np.arange(k)+rng.normal(0., .3, k)
    t = np.linspace(0., 1., 7)
    far = long*rng.uniform(.86, 1.10, k)
    out = np.cos(a)[:, None]*u+np.sin(a)[:, None]*v
    r = shape(t)[None]*rng.uniform(.88, 1.10, (k, 1))+rng.normal(0., .006, (k, 7))
    q = foot+axis*(far[:, None]*t)[..., None]+out[:, None]*r[..., None]
    q[:, -1] += rng.normal(0., .018, (k, 3))
    tone = STRAW*np.exp(rng.normal(0., .24, (k, 1)))*(1.+rng.normal(0., .05, (k, 1))*np.array([1., 0., -1.]))
    shade = np.array([.62, .84, .92, .90, 1., 1.05, 1.08])[None, :, None, None]
    ribbons(mesh, q, rng.uniform(.0038, .0062, k), np.minimum(tone[:, None, None]*shade, .60))
    # the ears of oats hang open and to one side
    m = 260
    pick = rng.integers(k, size=m)
    root = q[pick, -1]-axis*rng.uniform(0., .16, m)[:, None]
    d = unit(out[pick]+rng.normal(0., .5, (m, 3))+axis*.5)
    s = np.linspace(0., 1., 4)
    drop = rng.uniform(.03, .08, m)
    e = root[:, None]+d[:, None]*(drop[:, None]*s)[..., None]-UP*(drop[:, None]*.7*s**2)[..., None]
    ribbons(mesh, e, np.outer(rng.uniform(.007, .012, m), [.25, 1., .9, .15]), np.minimum(tone[pick]*1.18, .62))
    # the band
    b = np.linspace(0., 2.*np.pi, 22)
    ring = foot+axis*.57*long+(np.cos(b)[:, None]*u+np.sin(b)[:, None]*v)*.096
    for turn in (0., 2.1, 4.2):
        w = ring+(np.sin(b*9.+turn)[:, None]*axis+np.cos(b*9.+turn)[:, None]*unit(ring-foot-axis*.57*long))*.006
        kit.rods(mesh, w[:-1], w[1:], .0055, STRAW*.80, 'plain', 6, .9)


def stook(rng, pairs=3):
    """Sheaves that lean head to head in two rows and dry."""
    mesh = kit.Mesh()
    for k in range(2*pairs):
        side = 1. if k % 2 else -1.
        foot = np.array([(k//2-.5*(pairs-1))*.34+rng.normal(0., .03), side*rng.uniform(.30, .40), -.03])
        sheaf(mesh, foot, np.array([foot[0]*.92+rng.normal(0., .03), side*rng.uniform(.03, .07), rng.uniform(1.02, 1.16)]), rng)
    return mesh


STUBBLE = .40                              # half the width of a piece of a cut field


def stubble(rng):
    """What the sickle has left of the oats: straws a hand high in rough lines, cut
    askew, with loose ones lying between them and a few weeds coming up."""
    mesh = kit.Mesh()
    x, y = [], []
    for row in np.arange(-STUBBLE+.08, STUBBLE, .16):
        for c in np.arange(-STUBBLE, STUBBLE, .052):
            many = rng.poisson(3.6)
            x += (c+rng.normal(0., .014, many)).tolist()
            y += (row+rng.normal(0., .020, many)).tolist()
    k = len(x)
    root = np.column_stack([x, y, np.full(k, -.03)])
    high = rng.uniform(.07, .16, k)+.03
    s = np.linspace(0., 1., 4)
    tip = np.column_stack([rng.normal(0., .025, (k, 2)), high])
    q = root[:, None]+tip[:, None]*s[None, :, None]
    q[..., :2] += rng.normal(0., .004, (k, 1, 2))*(s*s)[None, :, None]
    ribbons(mesh, q, rng.uniform(.0035, .0055, k), STRAW*np.exp(rng.normal(-.18, .24, (k, 1))))
    n = 46
    a, long = rng.uniform(0., 6.28, n), rng.uniform(.06, .26, n)
    at = np.column_stack([rng.uniform(-STUBBLE, STUBBLE, (n, 2)), rng.uniform(.004, .030, n)])
    way = np.column_stack([np.cos(a), np.sin(a), rng.normal(0., .06, n)])
    q = at[:, None]+way[:, None]*(long[:, None]*(np.linspace(-.5, .5, 4)))[..., None]
    q[..., 2] = np.maximum(q[..., 2], .003)
    ribbons(mesh, q, rng.uniform(.0035, .0055, n), STRAW*np.exp(rng.normal(-.05, .22, (n, 1))))
    return mesh


def wood(rng, long=.9, rows=5, wide=7):
    """Branches and split logs stacked to dry, none as thick as the next one."""
    mesh = kit.Mesh()
    z = np.zeros(wide)+.01
    for r in range(rows):
        x = -.5*(wide-r)*.135
        while x < .5*(wide-r)*.135-.03:
            size = rng.uniform(.036, .078)
            slot = int(np.clip((x+size)/.135+.5*wide, 0, wide-1))
            at, own = x+size, long*rng.uniform(.78, 1.06)
            low = z[slot]+size*.96
            t = np.linspace(-.5, .5, 9)
            bow = rng.normal(0., .016, 2)
            path = np.stack([t*own+rng.normal(0., .025), at+bow[0]*np.cos(np.pi*t)+rng.normal(0., .012)*t, low+bow[1]*np.cos(np.pi*t)+rng.normal(0., .010)*t], 1)
            radius = size*(1.+.10*np.sin(7.*t+rng.uniform(0., 6.)))*np.linspace(1.04, .94, 9)
            if rng.random() < .55:
                underwood.tube(mesh, path, radius, float(rng.integers(1, 90)), .15, 20, np.array([.165, .135, .100])*np.exp(rng.normal(0., .18)), caps=False)
                for end, way in ((0, -1.), (-1, 1.)):
                    cut(mesh, path[end], np.array([way, rng.normal(0., .08), rng.normal(0., .08)]), radius[end], rng)
            else:
                split(mesh, path, size*1.12, rng)
            z[slot] = low+size*.80
            x += 2.05*size
    return mesh


def cut(mesh, at, way, radius, rng):
    """The end of a log, with its rings and a crack in it."""
    way = unit(way)
    u = unit(np.cross(way, [0., .2, 1.]))
    v = np.cross(way, u)
    a, r = np.meshgrid(np.linspace(0., 2.*np.pi, 25), np.array([0., .35, .7, .93, 1.02]), indexing='ij')
    wander = 1.+.05*np.sin(3.*a+rng.uniform(0., 6.))
    p = at+(np.cos(a)[..., None]*u+np.sin(a)[..., None]*v)*(radius*r*wander)[..., None]+way*(.006*np.sin(2.*a+1.)*r-.012*(r > 1.))[..., None]
    tone = np.array([.330, .245, .150])*np.exp(rng.normal(0., .20))*np.array([.72, .9, 1., 1.02, .42])[None, :, None]
    i, j = (q.ravel() for q in np.meshgrid(np.arange(24), np.arange(4), indexing='ij'))
    w = i*5+j
    f = np.concatenate([np.stack([w, w+1, w+6], 1), np.stack([w, w+6, w+5], 1)])
    q = p.reshape(-1, 3)
    g = np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])
    f[(g@way) < 0.] = f[(g@way) < 0.][:, ::-1]
    mesh.add(p, np.broadcast_to(way, p.shape), np.stack([np.cos(a)*r*radius, np.sin(a)*r*radius], -1)+rng.uniform(0., 1., 2), np.broadcast_to(tone, p.shape), 'endgrain', f, .88)


def split(mesh, path, size, rng):
    """A log that the axe has opened: bark on its round side and torn wood on the others."""
    n = len(path)
    t = np.linspace(0., 1., n)
    a = np.concatenate([np.linspace(-.85, .85, 9), [2.05, np.pi, 4.23]])+rng.uniform(0., 6.28)
    far = np.concatenate([np.full(9, 1.), [.62, .52, .62]])*rng.uniform(.92, 1.06, 12)
    k = len(a)
    a, far = np.append(a, a[0]+2.*np.pi), np.append(far, far[0])
    ring = np.stack([0.*a, np.cos(a)*far, np.sin(a)*far], 1)*size
    p = path[:, None]+ring[None]*(1.+.06*np.sin(5.*t)[:, None, None])
    p = p+(noise(p.reshape(-1, 3)*[.25, 1., 1.], .035, 1911)-.5).reshape(n, k+1, 1)*unit(ring+1e-9)[None]*.010
    for own, kind, tone in ((range(0, 8), 'bark', np.array([.150, .125, .095])), (range(8, k), 'timber', np.array([.345, .255, .155]))):
        for j in own:
            q = p[:, [j, j+1]]
            normal = unit(np.cross(q[-1, 0]-q[0, 0], q[0, 1]-q[0, 0]))
            if normal@(q.mean((0, 1))-path.mean(0)) < 0.:
                normal = -normal
            w = np.arange(n-1)*2
            f = np.concatenate([np.stack([w, w+2, w+3], 1), np.stack([w, w+3, w+1], 1)])
            v = q.reshape(-1, 3)
            g = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])@normal
            f[g < 0.] = f[g < 0.][:, ::-1]
            m = np.broadcast_to(normal, (len(v), 3)) if kind == 'timber' else unit(v-np.repeat(path, 2, 0))
            mesh.add(v, m, np.stack([np.tile([j*.3*size, (j+1)*.3*size], n), np.repeat(t*1., 2)], 1)+j*.37, np.tile(tone*np.exp(rng.normal(0., .10)), (len(v), 1)), kind, f, .9)
    for end, way in ((0, -1.), (-1, 1.)):
        q = np.concatenate([path[end][None], p[end]])
        f = np.stack([np.zeros(k, int), np.arange(1, k+1), np.arange(2, k+2)], 1)
        g = np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])[:, 0]*way
        f[g < 0.] = f[g < 0.][:, ::-1]
        mesh.add(q, np.tile([way, 0., 0.], (len(q), 1)), q[:, 1:]+rng.uniform(0., 1., 2), np.tile(np.array([.320, .240, .150])*np.exp(rng.normal(0., .18)), (len(q), 1)), 'endgrain', f, .9)


def hay(rng):
    """A rick of hay round a pole: combed down by the rake, with wisps all over it."""
    mesh = kit.Mesh()
    n, m = 97, 41
    a, t = np.meshgrid(np.linspace(0., 2.*np.pi, n), np.linspace(0., 1., m), indexing='ij')
    line = [0., .15, .45, .75, .93, 1.], [1.02, 1.20, 1.26, .86, .34, .06], [-.1, .32, 1.02, 1.80, 2.26, 2.36]
    r, z = np.interp(t, line[0], line[1]), np.interp(t, line[0], line[2])
    p = np.stack([r*np.cos(a), r*np.sin(a), z], -1)
    q = p.reshape(-1, 3)+rng.uniform(0., 50., 3)
    comb = np.stack([a.ravel()*1.2, z.ravel()*.16, 0.*a.ravel()], 1)
    d = (.30*(noise(q, .62, 1921)-.5)+.12*(noise(q, .21, 1922)-.5)+.05*(noise(comb*[1., 1., 1.], .035, 1923)-.5)).reshape(a.shape)*np.sin(np.pi*np.clip(t+.12, 0., 1.))
    d[-1] = d[0]
    p = p+np.stack([np.cos(a), np.sin(a), 0.*a+.25], -1)*d[..., None]
    normal = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
    tone = HAY[0]*np.exp(.8*(noise(q, .5, 1924)-.5)+.9*(noise(comb, .05, 1925)-.5))[:, None].reshape(*a.shape, 1)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    w = i*m+j
    mesh.add(p, normal, np.stack([a*1.2, z], -1), tone, 'straw', np.concatenate([np.stack([w, w+m, w+m+1], 1), np.stack([w, w+m+1, w+1], 1)]), .97)
    kit.rods(mesh, [[0., 0., 2.0]], [[.03, .02, 2.75]], .035, [.2, .16, .12], 'bark', 14, rng=rng)
    k = 5200
    u, v = rng.uniform(0., 2.*np.pi, k), rng.uniform(.02, .97, k)**.9
    x, y = u/(2.*np.pi)*(n-1), v*(m-1)
    root = p[np.minimum(x.astype(int), n-2), np.minimum(y.astype(int), m-2)]
    face = normal[np.minimum(x.astype(int), n-2), np.minimum(y.astype(int), m-2)]
    down = unit(-UP+face*(face@UP)[:, None]+rng.normal(0., .34, (k, 3)))
    s = np.linspace(0., 1., 5)
    long = rng.uniform(.10, .30, k)
    q = root[:, None]+down[:, None]*(long[:, None]*s)[..., None]+face[:, None]*(rng.uniform(.004, .05, k)[:, None]*np.sin(np.pi*s*.8)+.004)[..., None]
    ribbons(mesh, q, rng.uniform(.0025, .005, k), HAY[rng.integers(4, size=k)]*np.exp(rng.normal(.10, .22, (k, 1))))
    return mesh


def turves(mesh, at, half, axes, rng):
    """Peat as the spade cuts it: long lumps with torn ends that shrink as they dry."""
    d = np.array(np.meshgrid(np.linspace(-1., 1., 7), np.linspace(0., 2.*np.pi, 13), indexing='ij'))
    t, a = d
    e = .42
    y, z = np.sign(np.cos(a))*abs(np.cos(a))**e, np.sign(np.sin(a))*abs(np.sin(a))**e
    shell = np.stack([t, y, z], -1)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(6), np.arange(12), indexing='ij'))
    w = i*13+j
    f = np.concatenate([np.stack([w, w+1, w+14], 1), np.stack([w, w+14, w+13], 1)])
    for k in range(len(at)):
        shift = rng.uniform(0., 60., 3)
        p = shell*half[k]
        rough = noise(p.reshape(-1, 3)+shift, .05, 1931)-.5+.6*(noise(p.reshape(-1, 3)*[.3, 1., 1.]+shift, .018, 1932)-.5)
        pinch = (1.-.16*abs(t)**5)[..., None]*np.array([0., 1., 1.])+np.array([1., 0., 0.])
        p = p*pinch*(1.+.20*rough.reshape(7, 13)[..., None])
        p[..., 2] += rng.normal(0., .010)*(1.-t*t)
        ends = np.array([[-half[k, 0]*1.02, 0., 0.], [half[k, 0]*1.02, 0., 0.]])
        v = np.concatenate([p.reshape(-1, 3), ends])
        cap = [np.stack([np.full(12, 91+c), 13*(6*c)+np.arange(12), 13*(6*c)+np.arange(12)+1], 1)[:, ::1 if c else -1] for c in (0, 1)]
        g = np.concatenate([f, *cap])
        side = np.cross(v[g[:, 1]]-v[g[:, 0]], v[g[:, 2]]-v[g[:, 0]])
        turned = (side*(v[g].mean(1)*[.2, 1., 1.])).sum(1) < 0.
        turned[len(f):] = (side[len(f):, 0]*v[g[len(f):]].mean(1)[:, 0]) < 0.
        g[turned] = g[turned][:, ::-1]
        side[turned] *= -1.
        n = np.zeros_like(v)
        for c in range(3):
            np.add.at(n, g[:, c], side)
        tone = PEAT[rng.integers(4)]*np.exp(rng.normal(0., .16)+.7*(noise(v+shift, .022, 1933)-.5))[:, None]
        mesh.add(v@axes[k].T+at[k], unit(n)@axes[k].T, v[:, [1, 0]]+rng.uniform(0., 3., 2), tone, 'earth', g, .98)


def peats(rng, long=2.4, high=1.05):
    """A stack of peat: two walls that lean together, built open so that the wind
    goes through, and a heap thrown over them."""
    m = kit.Mesh()
    at, half, axes = [], [], []

    def one(c, a, b, size):
        x = np.array([np.cos(a)*np.cos(b), np.sin(a)*np.cos(b), np.sin(b)])
        y = unit(np.cross(UP, x))
        at.append(c)
        half.append(size)
        axes.append(np.stack([x, y, np.cross(x, y)], 1))
    size = lambda: np.array([rng.uniform(.13, .20), rng.uniform(.050, .078), rng.uniform(.036, .056)])
    rows = int(high/.088)
    for r in range(rows):
        inset = .02*r+.12*(r/rows)**2
        for side in (-1., 1.):
            x = -.5*long+inset+rng.uniform(.03, .10)
            while x < .5*long-inset-.04:
                q = size()
                one(np.array([x+q[1], side*(.42-inset)+rng.normal(0., .022), .045+.088*r+rng.normal(0., .006)]), .5*np.pi+rng.normal(0., .20), rng.normal(0., .07), q)
                x += 2.*q[1]+rng.uniform(.004, .045)
        for side in (-1., 1.):
            one(np.array([side*(.5*long-inset-.05), rng.uniform(-.2, .2), .045+.088*r]), .5*np.pi+rng.normal(0., .25), rng.normal(0., .05), size())
    for _ in range(int(34*long)):
        x = rng.uniform(-.44*long, .44*long)
        one(np.array([x, rng.normal(0., .17), .088*rows+rng.uniform(-.10, .14)*(1.-(2.*x/long)**2)]), rng.uniform(0., 3.14), rng.normal(0., .35), size())
    # crumbs round its foot
    for _ in range(int(16*long)):
        one(np.array([rng.uniform(-.56*long, .56*long), rng.choice([-1., 1.])*rng.uniform(.52, .86), .012]), rng.uniform(0., 3.14), 0., size()*rng.uniform(.18, .42))
    turves(m, np.array(at), np.array(half), np.array(axes), rng)
    return m


def block(rng, long=3.0, deep=2.1, high=.72):
    """The hearth of the kitchen: a block of rubble as high as a table, with slabs
    on it that the fire has reddened and cracked."""
    m = kit.Mesh()
    c = .5*np.array([[-long, -deep], [long, -deep], [long, deep], [-long, deep]])
    for a, b in zip(c, np.roll(c, -1, 0)):
        d = unit(b-a)
        out = np.array([d[1], -d[0]])
        rubble.face(m, rubble.Flat(np.append(a, 0.), np.append(d, 0.), np.append(out, 0.)), float(np.linalg.norm(b-a)), -.12, high-.05, rng, near=9., course=(.09, .20), block=(.14, .44))
    y = -.5*deep
    while y < .5*deep-.05:
        wide = min(rng.uniform(.36, .58), .5*deep-y)
        wide = .5*deep-y if .5*deep-y-wide < .22 else wide
        rubble.heads(m, [-.5*long-.02, y+.5*wide], [.5*long+.02, y+.5*wide], wide-.01, high-.08, rng, thick=(.075, .10), size=(.34, .74))
        y += wide
    # soot and ash, and red where it is hottest
    v, _ = m.arrays()
    r = np.hypot(v[:, 0], v[:, 1])
    hot = smooth((.95-r+.3*(noise(v[:, :3], .2, 1941)-.5))/.4)*smooth((v[:, 2]-high+.10)/.05)
    v[:, 6:9] *= (1.-.60*hot-.30*smooth((v[:, 2]-.25)/.4)*(1.-hot))[:, None]
    v[:, 6] += .030*hot
    return m
