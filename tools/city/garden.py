"""What stands in the plots behind the houses of York: beds with what still grows
in them in the middle of September, frames on which cloth is stretched to dry,
and low sheds. One sees them over a fence, from the walls or from a bar, never
from nearer than some metres, and there are thousands of them. So each is one of
a few shapes, and none has more corners than it needs from there."""
import numpy as np

import front
import house
import kit
import roof
from kit import unit
from weather import noise, smooth

CROPS = 'worts', 'leeks', 'beans', 'herbs', 'roots', 'dug'
SHARES = np.array([.27, .19, .13, .12, .14, .15])
SOIL = np.array([.122, .091, .062])
WIDE = 1.15                     # metres across a bed
SHEDS = 16


def crop(r):
    """Which one a number from zero to one stands for."""
    return CROPS[min(int(np.searchsorted(np.cumsum(SHARES), r)), len(CROPS)-1)]


def _grid(mesh, q, tone, kind, rough=.85, both=False, cover=0.):
    """Sheets of the same number of points: q is (many, n, m, 3)."""
    k, n, m = q.shape[:3]
    du, dv = np.gradient(q, axis=1), np.gradient(q, axis=2)
    normal = unit(np.cross(du, dv))
    normal = normal*np.where(normal[..., 2].mean((1, 2)) < 0., -1., 1.)[:, None, None, None]
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    a = i*m+j
    f = np.concatenate([np.stack([a, a+m, a+m+1], 1), np.stack([a, a+m+1, a+1], 1)])
    f = (f[None]+(np.arange(k)*n*m)[:, None, None]).reshape(-1, 3)
    tone = np.broadcast_to(np.asarray(tone, float).reshape((-1, 1, 1, 3) if np.ndim(tone) == 2 else np.shape(tone)), q.shape)
    for way in (1., -1.) if both else (1., ):
        mesh.add((q+way*.0008*normal*both).reshape(-1, 3), (way*normal).reshape(-1, 3), q[..., :2].reshape(-1, 2), tone.reshape(-1, 3), kind, f,
                 rough, cover)


def leaves(mesh, root, turn, long, wide, rise, droop, tone, rng, n=4):
    """A leaf from every root: it goes out along turn, first rises and then
    droops, and is hollow along its middle."""
    k = len(root)
    s = np.linspace(0., 1., n)
    c = np.array([-1., 0., 1.])
    d = np.stack([np.cos(turn), np.sin(turn), 0.*turn], 1)
    e = np.stack([-d[:, 1], d[:, 0], 0.*turn], 1)
    # its blade is broadest beyond the middle
    blade = (np.sin(np.pi*np.clip(.12+.88*s, 0., 1.))**.7+.10)[None, :, None]*c[None, None]*.5*wide[:, None, None]
    out = long[:, None]*s*(1.-.28*droop[:, None]*s)
    up = long[:, None]*(rise[:, None]*s-droop[:, None]*s**2.2)
    q = root[:, None, None]+d[:, None, None]*out[..., None, None]+e[:, None, None]*blade[..., None]
    q = q+kit.UP*(up[..., None]+.30*abs(blade)+rng.normal(0., .010, (k, n, 3))*wide[:, None, None]*6.)[..., None]
    q[..., 2] = np.maximum(q[..., 2], root[:, None, None, 2]+.006)
    shade = np.asarray(tone)[:, None, None]*(1.+.22*(s[None, :, None, None]-.4))*np.where(c == 0., 1.18, 1.)[None, None, :, None]
    _grid(mesh, q, shade, 'plain', .62)


def bed(rng, what, long):
    """Soil heaped a hand high between two paths, and one crop in rows."""
    mesh = kit.Mesh()
    # Some stand in good earth, some are pale and nearly over.
    hue = np.exp(rng.normal(0., .10)+rng.uniform(-.09, .20)*np.array([1., .45, -.9]))
    nx, ny = max(8, int(round(long/.17))), 9
    x, y = np.meshgrid(np.linspace(-.5, .5, nx), np.linspace(-.5, .5, ny), indexing='ij')
    x, y = x*(long+.30), y*(WIDE+.30)
    p = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
    shift = rng.uniform(0., 90., 3)
    rough = (noise(p+shift, .30)-.5).reshape(x.shape)
    fine = (noise(p+shift, .13)-.5).reshape(x.shape)
    edge = np.minimum(.5*long+.15-abs(x), .5*WIDE+.15-abs(y))+.10*rough
    top = .15*smooth(edge/.24)
    dug = what == 'dug'
    z = -.09+top+smooth(edge/.2)*((.12 if dug else .05)*rough+(.09 if dug else .04)*fine+.06)
    _grid(mesh, np.stack([x, y, z], -1)[None], (SOIL*rng.uniform(.88, 1.12)*np.exp(.7*rough+.5*fine)[..., None])[None], 'earth', .92)
    level = lambda q: np.interp(abs(q[:, 1]), [0., .5*WIDE-.08, .5*WIDE+.15], [.12, .11, -.05])
    if what == 'worts':
        s = np.arange(-.5*long+.22, .5*long-.12, .43)
        q = np.concatenate([np.column_stack([s+o, 0.*s+v]) for o, v in ((0., -.27), (.18, .27))])
        q = (q+rng.normal(0., .035, q.shape))[rng.random(len(q)) > .07]
        size = np.repeat(rng.uniform(.62, 1.15, len(q)), 9)
        root = np.repeat(np.column_stack([q, level(q)]), 9, 0)
        age = np.tile(np.arange(9)/8., len(q))
        turn = np.tile(np.arange(9)*2.4, len(q))+np.repeat(rng.uniform(0., 6., len(q)), 9)
        tone = np.array([.105, .150, .078])*(1.-age[:, None])+np.array([.066, .104, .060])*age[:, None]
        tone = tone*np.exp(rng.normal(0., .10, (len(turn), 1)))
        tone[(age > .8) & (rng.random(len(age)) < .3)] = [.215, .190, .070]
        leaves(mesh, root+kit.UP*(.05+.10*(1.-age))[:, None], turn, size*(.20+.15*age), size*(.13+.09*age), 1.25-.95*age, .35+.35*age, tone*hue, rng)
    elif what == 'leeks':
        s = np.arange(-.5*long+.12, .5*long-.06, .17)
        q = np.concatenate([np.column_stack([s, 0.*s+v]) for v in (-.40, -.13, .13, .40)])
        q = (q+rng.normal(0., .014, q.shape))[rng.random(len(q)) > .06]
        many = 4
        root = np.repeat(np.column_stack([q, level(q)]), many, 0)
        # its leaves stand like a fan
        turn = np.repeat(rng.normal(.5*np.pi, .5, len(q)), many)+np.tile([0., np.pi, 0., np.pi], len(q))+rng.normal(0., .2, len(root))
        long_ = rng.uniform(.26, .42, len(root))
        tone = np.array([.098, .142, .092])*np.exp(rng.normal(0., .12, (len(root), 1)))
        leaves(mesh, root, turn, long_, 0.*long_+.034, np.tile([1.9, 1.9, 1.0, 1.0], len(q)), 0.*long_+.75, tone*hue, rng, 3)
    elif what == 'beans':
        # the stalks are left to dry for seed
        s = np.arange(-.5*long+.10, .5*long-.05, .125)
        q = np.concatenate([np.column_stack([s, 0.*s+v]) for v in (-.30, .28)])
        q = q+rng.normal(0., .025, q.shape)
        a = np.column_stack([q, level(q)-.03])
        b = a+np.column_stack([rng.normal(0., .09, (len(q), 2)), rng.uniform(.72, 1.18, len(q))])
        kit.rods(mesh, a, b, .0065, np.array([.115, .088, .055]), 'plain', 3, rng=rng)
        t = rng.uniform(.18, 1., (len(q), 4))
        root = (a[:, None]+(b-a)[:, None]*t[..., None]).reshape(-1, 3)
        n = len(root)
        tone = np.where(rng.random((n, 1)) < .45, np.array([[.120, .125, .050]]), np.array([[.140, .104, .058]]))*np.exp(rng.normal(0., .16, (n, 1)))
        leaves(mesh, root, rng.uniform(0., 6.28, n), rng.uniform(.09, .16, n), rng.uniform(.05, .08, n), rng.uniform(-.2, .5, n), rng.uniform(.5, 1.1, n),
               tone*hue, rng, 3)
    elif what == 'herbs':
        s = np.arange(-.5*long+.32, .5*long-.2, .56)
        greens = np.array([[.118, .150, .064], [.150, .166, .118], [.082, .128, .058], [.142, .150, .070], [.122, .118, .092]])
        for v in s:
            for w in (-.26, .27):
                c = np.array([v, w])+rng.normal(0., .05, 2)
                r, high, n = rng.uniform(.15, .27), rng.uniform(.16, .42), 34
                g = np.sqrt(rng.random(n))
                a = rng.uniform(0., 6.28, n)
                root = np.column_stack([c[0]+.75*r*g*np.cos(a), c[1]+.75*r*g*np.sin(a), .10+high*np.sqrt(1.-.92*g*g)*rng.uniform(.55, 1., n)])
                tone = greens[int(rng.integers(5))]*np.exp(rng.normal(0., .16, (n, 1)))*(.7+.45*rng.random((n, 1)))
                leaves(mesh, root, a+rng.normal(0., .5, n), rng.uniform(.09, .15, n), rng.uniform(.045, .085, n), rng.uniform(.1, .9, n), rng.uniform(.4, .8, n),
                       tone*hue, rng, 3)
    elif what == 'roots':
        s = np.arange(-.5*long+.14, .5*long-.08, .25)
        q = np.concatenate([np.column_stack([s+.08*k, 0.*s+v]) for k, v in enumerate((-.36, 0., .36))])
        q = (q+rng.normal(0., .025, q.shape))[rng.random(len(q)) > .10]
        root = np.repeat(np.column_stack([q, level(q)]), 5, 0)
        turn = np.tile(np.arange(5)*2.4, len(q))+np.repeat(rng.uniform(0., 6., len(q)), 5)
        n = len(root)
        tone = np.array([.112, .158, .054])*np.exp(rng.normal(0., .13, (n, 1)))
        leaves(mesh, root, turn, rng.uniform(.17, .27, n), rng.uniform(.055, .085, n), rng.uniform(1., 1.6, n), rng.uniform(.7, 1.0, n), tone*hue, rng, 3)
    return mesh


CLOTHS = None, [.47, .44, .37], [.36, .30, .22], [.085, .125, .205], [.235, .080, .050]


def tenter(rng, cloth, long=5.):
    """Rails on posts with hooks, between which wet cloth is stretched."""
    mesh = kit.Mesh()
    oak = np.array([.215, .180, .138])
    x = np.array([-.5*long+.06, 0., .5*long-.06])
    kit.beams(mesh, np.stack([x, 0.*x, 0.*x-.35], 1), np.stack([x, 0.*x, 0.*x+1.42], 1), .10, .09, kit.paint(oak, rng, 3), rng,
              up=np.array([0., 1., 0.]), cuts=2, edge=.01)
    for z in (.30, 1.36):
        kit.beams(mesh, [[-.5*long, .06, z]], [[.5*long, .06, z+rng.normal(0., .012)]], .07, .05, kit.paint(oak*.95, rng, 1), rng, cuts=4, edge=.008)
    if cloth is not None:
        u, v = np.meshgrid(np.linspace(-.5*long+.12, .5*long-.12, 25), np.linspace(0., 1., 5), indexing='ij')
        p = np.stack([u.ravel(), v.ravel(), 0.*u.ravel()], 1)
        slack = .05*np.sin(np.pi*v)*(1.+1.2*(noise(p, .9, 5).reshape(u.shape)-.5))
        # Between two hooks its edge gives a little.
        z = .33+1.0*v+.012*np.cos(u*2.*np.pi/.4)*(2.*v-1.)
        _grid(mesh, np.stack([u, .10+slack, z], -1)[None], (np.asarray(cloth)*np.exp(.12*(noise(p, .5, 6)-.5)).reshape(u.shape)[..., None])[None], 'wool', .9,
              both=True)
    return mesh


def lean_to(rng, long=3.0, deep=1.9, wood=True):
    """A roof of boards on four posts, under which wood and tools stay dry. Its
    high side is at positive y."""
    mesh = kit.Mesh()
    oak = np.array([.205, .172, .132])
    x = np.array([-.5*long+.1, .5*long-.1])
    low, high = rng.uniform(1.45, 1.65), rng.uniform(2.05, 2.3)
    foot = np.array([(a, b, -.3) for a in x for b in (-.5*deep+.08, .5*deep-.08)])
    top = foot+np.array([(rng.normal(0., .03), 0., h+.3) for _ in x for h in (low, high)])
    kit.beams(mesh, foot, top, .11, .10, kit.paint(oak, rng, 4), rng, up=np.array([0., 1., 0.]), cuts=2, edge=.01)
    for k, h in ((0, low), (1, high)):
        y = (-1., 1.)[k]*(.5*deep-.08)
        kit.beams(mesh, [[-.5*long-.1, y, h+.03]], [[.5*long+.1, y, h+.03+rng.normal(0., .02)]], .10, .09, kit.paint(oak, rng, 1), rng, cuts=3, edge=.01)
    n = int(long/.21)
    s = (np.arange(n)+.5)*(long+.3)/n-.5*(long+.3)
    lean = (high-low)/(deep-.16)
    a = np.stack([s, 0.*s-.5*deep-.22, low+.10-lean*.30+rng.normal(0., .008, n)], 1)
    b = np.stack([s+rng.normal(0., .012, n), 0.*s+.5*deep+.12, high+.10+lean*.20+rng.normal(0., .008, n)], 1)
    kit.beams(mesh, a, b, (long+.3)/n*1.12, .024, kit.paint(np.array([.225, .200, .170]), rng, n, .16, .02), rng, up=kit.UP, cuts=3, edge=.004, wander=.004)
    if not wood:
        return mesh
    # logs piled below its high side
    m = 26
    q = np.stack([rng.uniform(-.42, .42, m)*long, np.full(m, .22*deep), np.zeros(m)], 1)
    q[:, 2] = .07+.125*(np.arange(m) % 7)
    q[:, 0] = np.linspace(-.40, .40, m//7+1)[np.minimum(np.arange(m)//7, m//7)]*long+rng.normal(0., .04, m)
    kit.rods(mesh, q-[0., .28, 0.], q+[0., .28, 0.], rng.uniform(.05, .075, m), kit.paint(np.array([.200, .150, .100]), rng, m, .2, .03), 'bark', 6, rng=rng)
    return mesh


def washing(rng, long=4.2):
    """Linen on a cord between two posts."""
    mesh = kit.Mesh()
    oak = np.array([.215, .180, .138])
    ends = np.array([[-.5*long, 0., 1.78], [.5*long, 0., 1.72]])
    kit.beams(mesh, ends*[1., 1., 0.]-[0., 0., .35], ends+[[-.06, 0., .06], [.06, 0., .06]], .08, .08, kit.paint(oak, rng, 2), rng,
              up=np.array([0., 1., 0.]), cuts=2, edge=.01)
    s = np.linspace(0., 1., 13)
    hangs = lambda t: 1.75-.06*t-.17*4.*t*(1.-t)
    p = np.stack([(s-.5)*long, 0.*s, hangs(s)], 1)
    kit.rods(mesh, p[:-1], p[1:], .006, [.36, .29, .18], 'cord', 4)
    at = .10
    while at < .82:
        wide, drop = rng.uniform(.55, 1.15), rng.uniform(.65, 1.15)
        u, v = np.meshgrid(np.linspace(0., 1., 9), np.linspace(0., 1., 6), indexing='ij')
        x = (at-.5)*long+u*wide
        fold = .035*np.sin(9.*u+rng.uniform(0., 6.))*(.4+v)
        z = hangs(np.clip(x/long+.5, 0., 1.))-v*drop*(1.+.05*np.sin(4.*u))
        _grid(mesh, np.stack([x, fold+.03*v, z], -1)[None], np.array([.52, .49, .42])*rng.uniform(.75, 1.05), 'linen', .92, both=True)
        at += wide/long+rng.uniform(.03, .10)
    return mesh


RISE = [0., .15, .45, .75, .93, 1.]                  # up the side of a stack, its radius and its height there
ROUND, HIGH = [1.08, 1.25, 1.34, .92, .34, .05], [-.1, .35, 1.10, 1.95, 2.50, 2.62]


def stack(rng):
    """Hay for the winter round a pole, as high as a man can reach with a fork. Rain has
    combed the stalks downwards, and the lowest have been drawn from."""
    mesh = kit.Mesh()
    n, m = 73, 41
    shift = rng.uniform(0., 50., 3)

    def side(a, t):
        """Points of its surface, and the way outwards."""
        r, z = np.interp(t, RISE, ROUND), np.interp(t, RISE, HIGH)
        out = np.stack([np.cos(a), np.sin(a), 0.*a], -1)
        q = out*r[..., None]+z[..., None]*[0., 0., 1.]
        flat = q.reshape(-1, 3)+shift
        bump = (.30*(noise(flat, .62)-.5)+.14*(noise(flat, .23)-.5)+.06*(noise(flat, .085)-.5)).reshape(a.shape)
        # where they have taken from it
        gone = .20*np.exp(-(((a-shift[0]) % (2.*np.pi)-1.1)/.55)**2-((z-.62)/.45)**2)
        return q+out*((bump-gone)*np.sin(np.pi*np.clip(t+.1, 0., 1.)))[..., None], out, bump
    a, t = np.meshgrid(np.linspace(0., 2.*np.pi, n), np.linspace(0., 1., m), indexing='ij')
    q, _, bump = side(a, t)
    q[-1] = q[0]
    tone = np.array([.120, .098, .050])*np.exp(2.2*bump+.5*(noise(q.reshape(-1, 3)+shift, .05)-.5).reshape(a.shape))[..., None]
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    w = i*m+j
    mesh.add(q.reshape(-1, 3), normal.reshape(-1, 3), np.stack([a*1.2, t*3.], -1).reshape(-1, 2), tone.reshape(-1, 3), 'straw',
             np.concatenate([np.stack([w, w+m, w+m+1], 1), np.stack([w, w+m+1, w+1], 1)]), .95)
    kit.rods(mesh, [[0., 0., 2.3]], [[.03, .02, 3.0]], .035, [.2, .16, .12], 'bark', 9, rng=rng)
    # Its skin is made of stalks: most hang down along it, some stick out.
    k = 5200
    u, v = rng.uniform(0., 6.28, k), rng.uniform(0., 1., k)**.85*.97
    root, out, bump = side(u, v)
    down = side(u, np.maximum(v-.035, 0.))[0]-side(u, np.minimum(v+.035, 1.))[0]
    down = unit(down)
    along = np.stack([-out[:, 1], out[:, 0], 0.*u], 1)
    loose = rng.random(k) < .10
    d = unit(down+along*rng.normal(0., np.where(loose, 1.1, .42), k)[:, None]+out*np.where(loose, rng.uniform(.1, .8, k), rng.normal(.03, .07, k))[:, None])
    long = rng.uniform(.11, .34, k)
    p = root+out*rng.uniform(-.004, .022, k)[:, None]
    tone = np.array([.262, .218, .112])*np.exp(rng.normal(0., .24, (k, 1))+1.1*bump[:, None])
    tone = np.where((rng.random(k) < .22)[:, None], tone*[.62, .60, .58], tone)
    kit.rods(mesh, p-d*.5*long[:, None], p+d*.5*long[:, None], rng.uniform(.0018, .0034, k), tone, 'straw', 3, .92)
    # and what has fallen from it
    k = 700
    u, r = rng.uniform(0., 6.28, k), 1.05+rng.exponential(.26, k)
    c, turn, long = np.stack([r*np.cos(u), r*np.sin(u), rng.uniform(.004, .016, k)], 1), rng.uniform(0., 6.28, k), rng.uniform(.08, .26, k)
    d = np.stack([np.cos(turn), np.sin(turn), 0.*turn], 1)*.5*long[:, None]
    kit.rods(mesh, c-d, c+d, .0024, kit.paint([.235, .192, .098], rng, k, .24, .05), 'straw', 3, .92)
    return mesh


def furrow(rng, last=0):
    """Twelve metres of the furrow between two strips, where weeds stay green when
    the corn is cut. Its sides go down into the ground. last is how many of its
    ends run out: the one towards x, or both."""
    from weather import noise
    mesh = kit.Mesh()
    s, u = np.meshgrid(np.linspace(-6., 6., 73), np.array([-1., -.55, 0., .55, 1.]), indexing='ij')
    p = np.column_stack([s.ravel(), u.ravel(), rng.uniform(0., 90.)+0.*u.ravel()])
    ragged = (noise(p*[1., 0., 1.], 1.7, 641)-.5).reshape(s.shape)
    # All of them end alike, so that one goes on where the last one stops.
    free = 1.-(s/6.)**4
    fine = (noise(p*[1., 1.5, 1.], .42, 644)-.5).reshape(s.shape)
    half = .40+(.42*ragged+.34*fine)*free
    # It runs out over some metres, and before that it has gaps.
    out = np.ones(s.shape)
    for way in (1., -1.)[:last]:
        out = np.minimum(out, np.clip((5.2-way*s+3.*ragged+1.6*fine)/4.6, 0., 1.))
    half = half*(.25+.75*out)
    q = np.stack([s, half*u+.34*free*(noise(p*[1., 0., 1.], 4.5, 642)-.5).reshape(s.shape),
                  np.select([abs(u) > .9, abs(u) > .3], [-.16, .035], .06)+.05*fine*free-.16*(1.-out)**1.5], -1)
    n, m = s.shape
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij'))
    k = i*m+j
    f = np.concatenate([np.stack([k, k+m, k+m+1], 1), np.stack([k, k+m+1, k+1], 1)])
    # Between the green stands grass that has long gone dry.
    dry = np.clip(.42+1.9*(noise(p, 1.9, 645)-.5)+1.2*(noise(p, .5, 646)-.5), 0., 1.)[:, None]
    tone = np.array([.112, .120, .046])+(np.array([.220, .182, .090])-[.112, .120, .046])*dry
    tone = tone*np.exp(.6*(noise(p, 1.1, 643)-.5)+rng.normal(0., .07, len(p)))[:, None]
    normal = kit.unit(np.stack([0.*u, .5*u, 0.*u+1.], -1)).reshape(-1, 3)
    mesh.add(q.reshape(-1, 3), normal, q[..., :2].reshape(-1, 2), tone, 'ground', f, 1., 1.)
    return mesh


def stook(rng, pairs=4):
    """Sheaves of wheat that lean against one another in two rows and dry."""
    mesh = kit.Mesh()
    straw = np.array([.470, .362, .172])*rng.uniform(.90, 1.08)
    for k in range(2*pairs):
        side = 1. if k % 2 else -1.
        foot = np.array([(k//2-.5*(pairs-1))*.42+rng.normal(0., .04), side*rng.uniform(.36, .46), -.03])
        top = np.array([foot[0]+rng.normal(0., .05), side*.05, rng.uniform(1.10, 1.26)])
        axis = unit(top-foot)
        u = unit(np.cross(axis, [1., .1, 0.]))
        v = np.cross(axis, u)
        n = 88
        a = 2.399963*np.arange(n)+rng.normal(0., .2, n)
        s = np.linspace(0., 1., 4)
        long = np.linalg.norm(top-foot)*rng.uniform(.9, 1.12, n)
        # tied a little above its middle, and wide at both ends
        r = np.array([.17, .115, .085, .175])*rng.uniform(.75, 1.1, (n, 1))
        out = np.cos(a)[:, None]*u+np.sin(a)[:, None]*v
        q = foot+axis*(long[:, None]*s)[..., None]+out[:, None]*r[..., None]
        across = np.cross(axis, out)
        wide = np.array([.011, .010, .009, .019])[None, :, None]*across[:, None]
        q = np.stack([q-wide, q+wide], 2)
        tone = straw*np.exp(rng.normal(0., .20, (n, 1)))[:, None, None]*np.array([.80, .92, 1.0, 1.16])[None, :, None, None]
        # No straw is lighter than this.
        tone = tone*np.minimum(1., .62/tone.max(-1, keepdims=True))
        _grid(mesh, q, tone, 'plain', .8)
    return mesh


def shed(rng, k):
    """A kitchen, a workshop or a barn of one storey: how wide it is, how deep,
    and the house itself. The last third of them are roofed with boards."""
    boards = k >= SHEDS-SHEDS//3
    wide = rng.uniform(3.4, 7.6)
    f = front.draw(rng, wide, 1, trade=False)
    look = roof.Look(roof.BOARDS if boards else 1)
    h = house.House(wide, rng, 1, int(rng.choice([30, 32, 34, 36, 38, 40])), str(rng.choice(['daub', 'buff', 'ochre'], p=[.55, .30, .15])),
                    jetty=0., ground=rng.uniform(1.95, 2.35), brace=f.brace, every=f.every, fine=False, louvre=rng.random() < .3,
                    parts=f.rows, posts=f.posts, look=look)
    left, right = 0, 500
    for it in h.tiles:
        right -= it.count*it.turned
        it.joined(h.mesh, look, rng, right if it.turned else left)
        left += it.count*(not it.turned)
    return wide, h.deep, h
