"""What grows by itself where nobody plants anything: grass in mats as large as a
room, and the weeds of yards, banks and pastures.

Which weeds: seeds from pits and yards of medieval York, see docs/history/york.md.
Their heights and leaves are those of the living plants in September, when most
of them carry seed. Every maker takes random numbers and gives a mesh that stands
on the origin."""
import numpy as np

import kit
from weather import noise

UP = kit.UP
TAU = 2.*np.pi
THROUGH = .32                            # of the light goes through a leaf

# Leaves without a map; cover holds how much light they let through.
if 'blades' not in kit.KIND:
    kit.KIND['blades'] = len(kit.KINDS)
    kit.KINDS.append('blades')


def _add(mesh, q, normal, rgb, faces, rough, through=THROUGH):
    """Many pieces with the same faces: q has pieces, corners, xyz. through says
    how much light passes them, as it does through every leaf."""
    k, n = q.shape[:2]
    f = (np.asarray(faces)[None]+np.arange(k)[:, None, None]*n).reshape(-1, 3)
    mesh.add(q, normal, 0.*q[..., :2], np.clip(rgb, .002, .98), 'blades' if through else 'plain', f, rough, through)


def blades(mesh, root, turn, long, wide, lean, low, high, rough=.90):
    """Blades of grass: each rises, bends over at half its length and ends in a
    point. low and high are the colours at its foot and at its tip."""
    k = len(root)
    if not k:
        return
    d = np.stack([np.cos(turn), np.sin(turn), 0.*turn], 1)
    # it shows its broad side to somewhere else than where it leans
    twist = turn+1.1*np.sin(37.*turn+11.*root[:, 0])
    e = np.stack([-np.sin(twist), np.cos(twist), 0.*turn], 1)
    mid = root+d*(long*lean*.30)[:, None]+UP*(long*.58)[:, None]
    tip = root+d*(long*lean)[:, None]+UP*(long*np.sqrt(np.clip(1.-.62*lean**2, .06, 1.)))[:, None]
    q = np.stack([root, mid-e*(.5*wide)[:, None], mid+e*(.5*wide)[:, None], tip], 1)
    face = kit.unit(np.cross(e, tip-root))
    face = face*np.where(face[:, 2:] < 0., -1., 1.)
    normal = np.repeat(kit.unit(face+.6*UP)[:, None], 4, 1)
    low, high = np.broadcast_to(low, (k, 3)), np.broadcast_to(high, (k, 3))
    rgb = np.stack([low*.80, .45*low+.55*high, .45*low+.55*high, high], 1)
    _add(mesh, q, normal, rgb, [[0, 2, 1], [1, 2, 3]], rough)


# How broad a leaf is from its stalk to its tip.
EGG, LANCE, ROUND, HEART = ((.10, .95, 1., .55, 0.), (.16, .72, 1., .72, 0.), (.12, .80, 1., .86, 0.), (.62, 1., .90, .58, 0.))


def leaf(mesh, root, along, long, wide, tone, droop=.3, form=EGG, fold=.16, wave=.0, rows=5, rough=.86, rng=None):
    """Leaves with a rib: they bend down towards the tip, their halves are folded
    up along it, and their rims may be wavy."""
    k = len(root)
    if not k:
        return
    d = kit.unit(np.broadcast_to(np.asarray(along, float), (k, 3)))
    e = kit.unit(np.cross(UP, d)+1e-6)
    n = np.cross(d, e)
    long, wide, droop = (np.broadcast_to(np.asarray(v, float), k)[:, None, None] for v in (long, wide, droop))
    s = np.linspace(0., 1., rows)
    half = np.interp(s, np.linspace(0., 1., 5), form)
    s, half = s[None, :, None], half[None, :, None]
    mid = root[:, None]+d[:, None]*long*s*(1.-.22*droop*s)-UP*(droop*long*s**2)
    up = half*wide*fold
    if wave and rng is not None:
        up = up+rng.normal(0., wave, (k, rows, 1))*wide*(half > 0.)
    left, right = mid-e[:, None]*.5*half*wide+n[:, None]*up, mid+e[:, None]*.5*half*wide+n[:, None]*up
    # The face of the leaf turns with its bend.
    turned = kit.unit(n[:, None]+d[:, None]*(1.6*droop*s))
    q = np.concatenate([mid[:, :1]*.0+left[:, :-1], mid, right[:, :-1]], 1)
    normal = np.concatenate([kit.unit(turned-e[:, None]*-.30)[:, :-1], turned, kit.unit(turned-e[:, None]*.30)[:, :-1]], 1)
    tone = np.broadcast_to(tone, (k, 3))[:, None]
    rib = np.concatenate([np.full(rows-1, 1.), np.full(rows, 1.16), np.full(rows-1, 1.)])[None, :, None]
    far = np.concatenate([s[0, :-1, 0], s[0, :, 0], s[0, :-1, 0]])[None, :, None]
    a, b = rows-1, 2*rows-1
    f = []
    for i in range(rows-2):
        f += [(i, a+i, a+i+1), (i, a+i+1, i+1), (a+i, b+i, b+i+1), (a+i, b+i+1, a+i+1)]
    f += [(rows-2, a+rows-2, a+rows-1), (a+rows-2, b+rows-2, a+rows-1)]
    _add(mesh, q, normal, tone*rib*(.86+.26*far), f, rough)


def shield(mesh, rng, root, along, long, wide, tone, droop, pairs=6):
    """Leaves as large as a hand or a shield, one by one: a rib, side veins that
    run forward to the rim, the leaf puckered up between them, a rim in waves.
    Of leaves that size one sees all that, and a plain one looks cut from paper.
    Every fourth row of corners is a pair of veins."""
    v = np.array([-1., -.80, -.55, -.30, -.075, 0., .075, .30, .55, .80, 1.])
    part = np.concatenate([(np.arange(pairs)[:, None]+[0., .17, .50, .83]).ravel(), [pairs]])
    side = abs(v)
    vein = np.where(part % 1. == 0., 1., 0.)[:, None]*(1.-.35*side)
    vein[[0, -1]] = 0.
    rib = np.where(v == 0., 1., 0.)*(1.-.45*part[:, None]/pairs)
    for k in range(len(root)):
        d = kit.unit(np.asarray(along[k], float))
        e = kit.unit(np.cross(UP, d)+1e-6)
        n = np.cross(d, e)
        s = part[:, None]/pairs
        s = s+.62*side*s*(1.-s)
        half = .5*wide[k]*np.interp(s, [0., .06, .22, .45, .70, .88, 1.], [.34, .80, 1., .93, .66, .34, 0.])
        half = half*(1.+.05*np.sin(TAU*(part[:, None]+rng.random()))+rng.normal(0., .010, (len(part), 1)))
        # The lobes at the stalk reach back past it.
        ahead = s*(1.-.22*droop[k]*s)-.17*side**1.5*np.clip(1.-s/.30, 0., 1.)
        rim = np.clip((side-.5)/.5, 0., 1.)**2*np.clip((1.-s)/.2, 0., 1.)
        pucker = np.sin(np.pi*(part[:, None] % 1.))*np.sin(np.pi*side**.8)
        wave = np.sin(TAU*(s*2.4+rng.random())+1.3*np.sign(v))*rim
        up = .30*half*side+wide[k]*(.030*pucker+.060*wave-.050*rim*(.4+s))+rng.normal(0., .030, half.shape)*half*rim
        p = root[k]+d*(long[k]*ahead)[..., None]-UP*(droop[k]*long[k]*s**2)[..., None]+e*(half*v)[..., None]+n*up[..., None]
        q = kit.unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))+1e-9)
        q = q*np.where(q@n < 0., -1., 1.)[..., None]
        q[-1] = kit.unit(q[-2].mean(0))
        # Pale veins, a darker blade between them, and rims that dry in September.
        dry = np.clip(1.5*np.clip((side-.6)/.4, 0., 1.)**2*(rng.random(half.shape)+.5*rng.random())-.75, 0., .75)
        rgb = tone[k]*np.exp(.55*np.maximum(vein, rib)-.16+.12*pucker+rng.normal(0., .04, half.shape))[..., None]
        rgb = rgb*(1.-dry[..., None])+np.array([.165, .112, .052])*dry[..., None]
        i, j = (x.ravel() for x in np.meshgrid(np.arange(len(part)-1), np.arange(len(v)-1), indexing='ij'))
        c, m = i*len(v)+j, len(v)
        f = np.concatenate([np.stack([c, c+m, c+m+1], 1), np.stack([c, c+m+1, c+1], 1)])
        _add(mesh, p.reshape(1, -1, 3), q.reshape(1, -1, 3), rgb.reshape(1, -1, 3), f, .84)


def leaflets(mesh, root, along, long, wide, tone, droop=.25, rough=.88):
    """Small leaves of two halves that are folded a little along the middle."""
    k = len(root)
    if not k:
        return
    along = kit.unit(along)
    e = kit.unit(np.cross(UP, along)+1e-6)
    n = np.cross(along, e)
    long, wide = np.broadcast_to(long, k)[:, None], np.broadcast_to(wide, k)[:, None]
    mid = root+along*long*.42
    tip = root+along*long-UP*(droop*long)
    q = np.stack([root, mid-e*.5*wide+n*.12*wide, mid+e*.5*wide+n*.12*wide, tip], 1)
    normal = np.repeat(kit.unit(n+.35*UP)[:, None], 4, 1)
    tone = np.broadcast_to(tone, (k, 3))
    _add(mesh, q, normal, np.stack([tone*.80, tone*1.05, tone*1.05, tone*1.12], 1), [[0, 2, 1], [1, 2, 3]], rough)


def stalks(mesh, a, b, thick, tone, rough=.88, taper=.6):
    """Straight pieces of stem with three sides."""
    a, b = np.asarray(a, float).reshape(-1, 3), np.asarray(b, float).reshape(-1, 3)
    k = len(a)
    if not k:
        return
    d = kit.unit(b-a)
    e = kit.unit(np.cross(d, np.where(abs(d[:, 2:]) > .9, [[1., 0., 0.]], [[0., 0., 1.]])))
    g = np.cross(d, e)
    t = np.arange(3)*TAU/3.
    ring = e[:, None]*np.cos(t)[None, :, None]+g[:, None]*np.sin(t)[None, :, None]
    r = np.broadcast_to(thick, k)[:, None, None]
    q = np.concatenate([a[:, None]+ring*r, b[:, None]+ring*r*taper], 1)
    tone = np.broadcast_to(tone, (k, 3))
    _add(mesh, q, np.concatenate([ring, ring], 1), np.repeat(tone[:, None], 6, 1),
         [[0, 1, 4], [0, 4, 3], [1, 2, 5], [1, 5, 4], [2, 0, 3], [2, 3, 5]], rough, 0.)


def bent(rng, foot, high, lean, turn, parts=4):
    """The line of a stem: parts+1 points, more and more aslant."""
    s = np.linspace(0., 1., parts+1)[:, None]
    d = np.array([np.cos(turn), np.sin(turn), 0.])
    p = foot+UP*high*s*(1.-.12*lean*s)+d*high*lean*s**1.7
    p[1:, :2] += rng.normal(0., .010*high, (parts, 2))
    return p


def on(line, s):
    """Points on such a line, s from zero to one."""
    t = np.asarray(s, float)*(len(line)-1)
    i = np.minimum(t.astype(int), len(line)-2)
    return line[i]+(t-i)[:, None]*(line[i+1]-line[i])


def shade(rng, tone, k, spread=.14):
    """One tone in k slightly different ones."""
    return np.asarray(tone, float)*np.exp(rng.normal(0., spread, (k, 1))+rng.normal(0., .35*spread, (k, 3)))


# Grass

SIZE = 4.4                               # metres that a mat covers
GREEN = np.array([[.103, .130, .032], [.087, .111, .028], [.119, .136, .038], [.132, .133, .041]])
DRY = np.array([[.262, .213, .098], [.220, .172, .078], [.180, .131, .060], [.300, .255, .130]])


def hues(rng, k, dry):
    """Colours for k tufts, a part of them faded."""
    own = np.where(rng.random((k, 1)) < dry, DRY[rng.integers(4, size=k)], GREEN[rng.integers(4, size=k)])
    return own*np.exp(rng.normal(0., .16, (k, 1)))


def spread(rng, many, size, narrow=1., gather=.36):
    """Places of tufts: gathered here and there, and fewer towards the rim, so
    that two mats have no seam."""
    p = rng.uniform(-.5, .5, (many*5, 2))*size
    rim = np.hypot(p[:, 0], p[:, 1]/narrow)/(.5*size)
    keep = rng.random(len(p)) < np.clip(1.6-1.55*rim, 0., 1.)
    keep &= noise(np.column_stack([p+rng.uniform(0., 90., 2), 0.*p[:, 0]]), .24*size, 5) > gather
    return p[keep][:many]


def tussocks(mesh, rng, p, each, long, dry, apart, wide=(.0045, .0085), stand=1.):
    """One tussock at every place: its blades spread from the middle."""
    big = rng.random(len(p))**1.8
    n = (each*(.55+.9*big)).astype(int)
    k = np.repeat(np.arange(len(p)), n)
    out = rng.uniform(0., TAU, len(k))
    far = np.sqrt(rng.random(len(k)))
    root = np.column_stack([p[k]+np.stack([np.cos(out), np.sin(out)], 1)*(far*apart*(.45+.8*big[k]))[:, None], np.full(len(k), -.014)])
    high = (long[0]+(long[1]-long[0])*big[k])*rng.uniform(.55, 1.2, len(k))
    own = hues(rng, len(p), dry)[k]*np.exp(rng.normal(0., .10, (len(k), 1)))
    faded = np.where(rng.random((len(k), 1)) < .30+.5*dry, .55*own+.45*DRY[rng.integers(4, size=len(k))], own*1.16)
    blades(mesh, root, out+rng.normal(0., .6, len(k)), high, rng.uniform(*wide, len(k)), np.clip(rng.normal(.42, .22, len(k))+.45*far, .05, 1.15)/stand, own*.85, faded)


def bents(mesh, rng, p, many, high, apart=.09):
    """Stems gone to seed, over the grass at some of these places."""
    if not len(p):
        return
    i = rng.integers(len(p), size=many)
    a = np.column_stack([p[i]+rng.normal(0., apart, (many, 2)), 0.*i])
    turn, long = rng.uniform(0., TAU, many), rng.uniform(*high, many)
    lean = rng.uniform(.06, .42, many)
    straw = DRY[rng.integers(4, size=many)]*rng.uniform(.95, 1.25, (many, 1))
    d = np.stack([np.cos(turn), np.sin(turn), 0.*turn], 1)
    blades(mesh, a, turn, long, np.full(many, .0034), lean, straw*.8, straw)
    # The panicle droops from the last fifth of the stem.
    b = a+d*(long*lean*.72)[:, None]+UP*(long*np.sqrt(1.-.62*lean**2)*.84)[:, None]
    for s in (0., .8):
        blades(mesh, b-UP*.03*s, turn+s, rng.uniform(.07, .13, many), rng.uniform(.008, .014, many), rng.uniform(.3, .8, many), straw*.85, straw*1.1)


def short(rng, size=SIZE, many=46):
    """Pasture that the beasts keep down, with tufts that they left."""
    m = kit.Mesh()
    p = spread(rng, many, size)
    tussocks(m, rng, p, 15, (.045, .150), .16, .085)
    q = spread(rng, int(many*4.2), size, gather=.22)
    blades(m, np.column_stack([q, np.full(len(q), -.006)]), rng.uniform(0., TAU, len(q)), rng.uniform(.030, .075, len(q)), rng.uniform(.005, .010, len(q)),
           rng.uniform(.4, 1.05, len(q)), hues(rng, len(q), .12)*.85, hues(rng, len(q), .22)*1.1)
    return m


def close(rng, size=2.3, many=2500):
    """The sward itself where sheep have been: leaf beside leaf, hardly as high as a thumb is
    long, some of it gone yellow, with clover and other low herbs in it."""
    m = kit.Mesh()
    p = rng.uniform(-.5, .5, (many*3, 2))*size
    rim = np.hypot(*p.T)/(.5*size)
    tuft = noise(np.column_stack([p+rng.uniform(0., 90., 2), 0.*rim]), .085, 5)
    p = p[(rng.random(len(p)) < np.clip(1.75-1.6*rim, 0., 1.)) & (tuft+.35*rng.random(len(p)) > .48)][:many]
    patch = noise(np.column_stack([p+rng.uniform(0., 90., 2), 0.*p[:, 0]]), .55, 5)
    dry = np.clip(.18+1.5*(patch-.5), 0., .8)
    own = hues(rng, len(p), .10)*np.exp(rng.normal(0., .12, (len(p), 1)))
    pale = DRY[rng.integers(4, size=len(p))]
    own = np.where(rng.random((len(p), 1)) < dry[:, None], .35*own+.65*pale, own)
    blades(m, np.column_stack([p, np.full(len(p), -.007)]), rng.uniform(0., TAU, len(p)), rng.uniform(.020, .062, len(p)), rng.uniform(.0055, .0105, len(p)),
           rng.uniform(.35, 1.20, len(p)), own*.80, own*1.10)
    n = 130
    q = p[rng.integers(len(p), size=n)]+rng.normal(0., .03, (n, 2))
    turn = rng.uniform(0., TAU, n)
    leaflets(m, np.column_stack([q, rng.uniform(.004, .016, n)]), np.stack([np.cos(turn), np.sin(turn), 0.*turn+.25], 1), rng.uniform(.014, .034, n), rng.uniform(.010, .022, n),
             shade(rng, [.070, .112, .034], n))
    return m


def rough(rng, size=SIZE, many=58):
    """Grass that nobody cuts or grazes much: tussocks to the knee and bents."""
    m = kit.Mesh()
    p = spread(rng, many, size, gather=.30)
    tussocks(m, rng, p, 25, (.11, .36), .34, .125, (.005, .0095))
    bents(m, rng, p, int(many*1.5), (.34, .62))
    return m


def straw(rng, size=3.6, many=34):
    """A long patch that has gone to seed and faded."""
    m = kit.Mesh()
    p = spread(rng, many, size, .46, .20)
    tussocks(m, rng, p, 25, (.18, .42), .78, .125, (.005, .0095), 1.15)
    bents(m, rng, p, int(many*3.4), (.42, .78))
    return m


def stubble(rng, size=SIZE):
    """Cut corn in the rows of the reapers, two hands high, with weeds that the
    sickle went over. It runs along x."""
    m = kit.Mesh()
    straw = np.array([.400, .330, .175])
    rows = np.arange(-.5*size+.10, .5*size, .235)
    s = np.concatenate([np.column_stack([np.arange(-.5*size, .5*size, .125), np.full(int(np.ceil(size/.125)), y)]) for y in rows])
    s = s[rng.random(len(s)) < .80]+rng.normal(0., .030, (1, 2))
    k = np.repeat(np.arange(len(s)), 2)
    root = np.column_stack([s[k]+rng.normal(0., .026, (len(k), 2)), np.full(len(k), -.01)])
    blades(m, root, rng.uniform(0., TAU, len(k)), rng.uniform(.10, .21, len(k)), rng.uniform(.006, .011, len(k)), rng.uniform(.0, .30, len(k)),
           shade(rng, straw*.75, len(k)), shade(rng, straw*1.1, len(k)))
    k = 90
    q = rng.uniform(-.5, .5, (k, 2))*size
    turn = rng.uniform(0., TAU, k)
    leaflets(m, np.column_stack([q, np.full(k, .015)]), np.stack([np.cos(turn), np.sin(turn), 0.*turn+.4], 1), rng.uniform(.03, .08, k), rng.uniform(.015, .035, k),
             shade(rng, [.095, .125, .042], k))
    return m


# Weeds

def nettle(rng, stems=15, high=.92, wide=.52):
    """A stand of stinging nettle, waist high, its seed in tassels."""
    m = kit.Mesh()
    for _ in range(stems):
        at = np.append(rng.normal(0., .5*wide, 2), -.02)
        h = high*rng.uniform(.62, 1.10)
        line = bent(rng, at, h, rng.uniform(.02, .20), np.arctan2(at[1], at[0])+rng.normal(0., .6))
        stalks(m, line[:-1], line[1:], np.linspace(.0045, .003, 4), shade(rng, [.150, .135, .062], 4), taper=.85)
        n = int(h/.080)
        s = np.linspace(.22, .985, n)
        p = np.repeat(on(line, s), 2, 0)
        turn = np.repeat(np.arange(n)*.5*np.pi+rng.uniform(0., TAU), 2)+np.tile([0., np.pi], n)+rng.normal(0., .16, 2*n)
        size = np.repeat(np.interp(s, [.2, .45, .85, 1.], [.075, .110, .080, .030]), 2)*rng.uniform(.8, 1.15, 2*n)
        d = np.stack([np.cos(turn), np.sin(turn), rng.uniform(-.05, .35, 2*n)], 1)
        old = np.repeat(s < .42, 2)[:, None] & (rng.random((2*n, 1)) < .5)
        tone = np.where(old, shade(rng, [.230, .205, .070], 2*n), shade(rng, [.078, .122, .036], 2*n))
        leaf(m, p+d*[1., 1., 0.]*.016, d, size, size*.60, tone, .42, EGG, .14, rows=4)
        top = np.flatnonzero(np.repeat(s > .58, 2))
        turn = turn[top]+.8
        d = np.stack([np.cos(turn), np.sin(turn), 0.*turn-.9], 1)
        leaflets(m, p[top], d, rng.uniform(.035, .065, len(top)), .010, shade(rng, [.190, .200, .085], len(top)), .1)
    return m


def dock(rng):
    """Broad-leaved dock: long leaves on the ground, spires of seed the colour of rust."""
    m = kit.Mesh()
    k = 11
    turn = np.arange(k)*2.4+rng.normal(0., .3, k)
    long = rng.uniform(.13, .32, k)
    tone = np.where(rng.random((k, 1)) < .22, shade(rng, [.215, .120, .048], k), shade(rng, [.090, .130, .038], k))
    d = np.stack([np.cos(turn), np.sin(turn), rng.uniform(.35, 1.3, k)], 1)
    leaf(m, d*[.012, .012, 0.], d, long*1.15, long*.40, tone, rng.uniform(.45, .95, k), LANCE, .15, .035, 6, rng=rng)
    for _ in range(int(rng.integers(2, 4))):
        h = rng.uniform(.55, .95)
        line = bent(rng, np.append(rng.normal(0., .025, 2), 0.), h, rng.uniform(.03, .22), rng.uniform(0., TAU))
        rust = np.array([.235, .100, .042])*rng.uniform(.8, 1.25)
        stalks(m, line[:-1], line[1:], np.linspace(.0055, .003, 4), rust*.8, taper=.85)
        for side in range(5):                          # whorls of seed on the stem and on its branches
            s0 = .42+.10*side
            a = on(line, [s0])[0]
            turn = side*2.4+rng.uniform(0., 1.)
            b = a+np.array([np.cos(turn)*.35, np.sin(turn)*.35, 1.])*(1.-s0)*h*.62
            stalks(m, a, b, .002, rust*.8)
            n = 11
            p = a+(b-a)*np.linspace(.15, 1., n)[:, None]
            t = rng.uniform(0., TAU, n)
            leaflets(m, p, np.stack([np.cos(t), np.sin(t), 0.*t-.3], 1), rng.uniform(.016, .027, n), .017, shade(rng, rust, n, .22), .2)
        n = 22
        p = on(line, np.linspace(.50, 1., n))
        t = rng.uniform(0., TAU, n)
        leaflets(m, p, np.stack([np.cos(t), np.sin(t), 0.*t-.2], 1), rng.uniform(.018, .030, n), .019, shade(rng, rust, n, .22), .2)
    return m


def thistle(rng, high=.86):
    """Spear thistle: a rosette of last year's leaves, a branched stem, purple
    heads and white down."""
    m = kit.Mesh()

    def spiny(root, d, long, tone):
        """A leaf with lobes: a row of narrow leaflets to both sides of its rib."""
        d = kit.unit(d)
        e = kit.unit(np.cross(UP, d))
        s = np.linspace(.12, .92, 6)
        p = np.repeat(root+d*long*s[:, None]-UP*(.25*long*s**2)[:, None], 2, 0)
        out = np.repeat(np.sin(np.pi*(.12+.80*s)), 2)*long*.30
        side = np.tile([-1., 1.], 6)[:, None]
        leaflets(m, p, e*side+.75*d+UP*.25, out*1.30, out*.50, shade(rng, tone, 12, .08), .1)
        leaf(m, root[None], (d-UP*.02)[None], long, long*.17, np.asarray(tone)*1.12, .22, LANCE, .20, rows=4)
    green = np.array([.112, .142, .062])
    for i in range(8):
        a = i*2.4+rng.normal(0., .2)
        spiny(np.array([0., 0., .015]), np.array([np.cos(a), np.sin(a), rng.uniform(.10, .45)]), rng.uniform(.17, .29), green*rng.uniform(.75, 1.15) if i % 3 else [.230, .190, .095])
    line = bent(rng, np.zeros(3), high, rng.uniform(.02, .14), rng.uniform(0., TAU), 5)
    stalks(m, line[:-1], line[1:], np.linspace(.0085, .0045, 5), green*.95, taper=.85)
    tips = [line[-1]]
    for i in range(6):
        s, a = .40+.095*i, i*2.4+rng.uniform(0., .6)
        p = on(line, [s])[0]
        spiny(p, np.array([np.cos(a), np.sin(a), .55]), .19*(1.25-s), green)
        q = p+np.array([np.cos(a)*.62, np.sin(a)*.62, 1.])*high*(1.02-s)*.62
        stalks(m, p, q, .0036, green)
        tips.append(q)
    for i, p in enumerate(tips):
        ripe = rng.random() < .55
        n = 9
        t = np.arange(n)*TAU/n
        ring = np.stack([np.cos(t), np.sin(t), 0.*t], 1)
        leaflets(m, p+ring*.004, ring*.55+UP, .034, .017, green*.85, -.1)
        n = 16
        t = rng.uniform(0., TAU, n)
        wide = .95 if ripe else .45
        d = np.stack([np.cos(t)*wide, np.sin(t)*wide, 0.*t+1.], 1)
        leaflets(m, np.repeat((p+UP*.022)[None], n, 0), d, .034 if ripe else .028, .0065, shade(rng, [.62, .58, .49] if ripe else [.330, .090, .290], n, .10), 0.)
    return m


def goosefoot(rng, high=.74):
    """Fat hen: a bush of grey-green leaves like a goose's foot, dusted with meal,
    its seed in thick clusters."""
    m = kit.Mesh()
    line = bent(rng, np.zeros(3), high, rng.uniform(.0, .10), rng.uniform(0., TAU), 4)
    stem = np.array([.180, .125, .070])
    stalks(m, line[:-1], line[1:], np.linspace(.0075, .004, 4), stem, taper=.85)
    lines = [(line, high, .30)]
    for i in range(11):
        s, a = .06+.072*i, i*2.4+rng.normal(0., .25)
        p = on(line, [s])[0]
        long = high*(.68-.58*s)
        q = bent(rng, p, long*.84, .62, a, 3)
        stalks(m, q[:-1], q[1:], .0032, stem, taper=.8)
        lines.append((q, long, .10))
    for q, long, first in lines:
        n = max(5, int(long/.030))
        s = np.linspace(first, .97, n)
        t = np.arange(n)*2.4+rng.uniform(0., TAU)
        d = np.stack([np.cos(t), np.sin(t), rng.uniform(.0, .5, n)], 1)
        size = np.interp(s, [0., .4, 1.], [.088, .072, .028])*rng.uniform(.8, 1.2, n)
        leaf(m, on(q, s), d, size, size*.72, shade(rng, [.128, .158, .078], n), .35, HEART, .10, rows=3)
        n = max(8, int(long/.020))
        t = rng.uniform(0., TAU, n)
        d = np.stack([np.cos(t), np.sin(t), 0.*t+1.1], 1)
        leaflets(m, on(q, np.linspace(.50, 1., n)), d, rng.uniform(.018, .036, n), .014, shade(rng, [.250, .255, .150], n), 0.)
    return m


def mugwort(rng, high=1.12):
    """Mugwort: a bush of red stems, leaves in narrow lobes, dark above and pale
    below, and plumes of small brown heads."""
    m = kit.Mesh()
    for _ in range(int(rng.integers(5, 7))):
        h = high*rng.uniform(.60, 1.05)
        line = bent(rng, np.append(rng.normal(0., .07, 2), 0.), h, rng.uniform(.03, .28), rng.uniform(0., TAU), 5)
        stem = np.array([.190, .085, .060])
        stalks(m, line[:-1], line[1:], np.linspace(.0055, .0030, 5), stem, taper=.88)
        n = 13
        s = np.linspace(.06, .78, n)
        size = np.interp(s, [.05, .4, .8], [.090, .125, .070])*h
        for j in (-.62, 0., .62):                  # three lobes to a leaf
            t = np.arange(n)*2.4+j
            d = np.stack([np.cos(t), np.sin(t), 0.*t+.42], 1)
            tone = np.where(rng.random((n, 1)) < .14, shade(rng, [.225, .245, .170], n), shade(rng, [.088, .124, .046], n))
            leaflets(m, on(line, s), d, size*(1.15 if j == 0. else .85), size*.26, tone, .34)
        for i in range(8):
            s0, a = .50+.060*i, i*2.4+rng.uniform(0., .5)
            p = on(line, [min(s0, 1.)])[0]
            q = p+np.array([np.cos(a)*.42, np.sin(a)*.42, 1.])*(1.10-s0)*h*.60
            k = 13
            t = rng.uniform(0., TAU, k)
            leaflets(m, p+(q-p)*np.linspace(.05, 1., k)[:, None], np.stack([np.cos(t), np.sin(t), 0.*t+.6], 1), rng.uniform(.018, .034, k), .013,
                     shade(rng, [.262, .222, .130], k), .1)
    return m


def mayweed(rng, wide=.34):
    """Stinking mayweed: low, with leaves like threads and white daisies."""
    m = kit.Mesh()
    k = 150
    a, r = rng.uniform(0., TAU, k), wide*np.sqrt(rng.random(k))
    root = np.column_stack([r*np.cos(a), r*np.sin(a), rng.uniform(.0, .10, k)])
    blades(m, root, rng.uniform(0., TAU, k), rng.uniform(.05, .12, k), rng.uniform(.004, .009, k), rng.uniform(.3, .95, k),
           shade(rng, [.092, .125, .042], k), shade(rng, [.125, .160, .058], k))
    n = 17
    a, r = rng.uniform(0., TAU, n), wide*np.sqrt(rng.random(n))
    p = np.column_stack([r*np.cos(a), r*np.sin(a), rng.uniform(.13, .27, n)])
    stalks(m, p*[.86, .86, 0.], p, .0014, [.090, .110, .045])
    t = np.arange(8)*TAU/8.
    for q in p:
        tilt = kit.unit(np.append(rng.normal(0., .28, 2), 1.))
        e = kit.unit(np.cross(tilt, [1., .2, 0.]))
        ring = e*np.cos(t)[:, None]+np.cross(tilt, e)*np.sin(t)[:, None]
        size = rng.uniform(.010, .014)
        leaflets(m, q+ring*.003, ring-UP*.15, size, size*.62, [.72, .72, .66], .15)
        c = np.concatenate([[q+tilt*.006], q+ring[::2]*.0045+tilt*.002])
        _add(m, c[None], np.repeat(tilt[None, None], 5, 1), np.tile([.52, .34, .030], (1, 5, 1)), [[0, 1, 2], [0, 2, 3], [0, 3, 4], [0, 4, 1]], .8, 0.)
    return m


def ragwort(rng, high=.72):
    """Ragwort, which nothing that grazes will touch: a few stems with torn dark leaves and
    flat heads of yellow flowers."""
    m = kit.Mesh()
    n = int(rng.integers(3, 7))
    a = rng.uniform(0., TAU, n)
    foot = np.stack([.05*np.cos(a), .05*np.sin(a), 0.*a], 1)
    top = foot+np.stack([.16*np.cos(a), .16*np.sin(a), high*rng.uniform(.62, 1.05, n)], 1)*rng.uniform(.8, 1.1, (n, 1))
    stalks(m, foot, top, .0042, [.115, .098, .058])
    for p, q in zip(foot, top):
        k = 16
        t = np.sort(rng.uniform(.06, .86, k))
        turn = np.arange(k)*2.4+rng.uniform(0., TAU)
        way = np.stack([np.cos(turn), np.sin(turn), np.full(k, .30)], 1)
        at = p+(q-p)*t[:, None]
        for side in (-.7, 0., .7):
            c, s = np.cos(side), np.sin(side)
            w = np.column_stack([way[:, 0]*c-way[:, 1]*s, way[:, 0]*s+way[:, 1]*c, way[:, 2]])
            leaflets(m, at+w*.012, w, rng.uniform(.05, .10, k)*(1.15-.6*t), .016, shade(rng, [.052, .078, .030], k))
        k = 34
        r, b = .115*np.sqrt(rng.random(k)), rng.uniform(0., TAU, k)
        head = q+np.column_stack([r*np.cos(b), r*np.sin(b), .055+.03*rng.random(k)-1.6*r**2])
        stalks(m, np.broadcast_to(q-UP*.03, head.shape), head, .0013, [.105, .115, .045])
        for spin in np.arange(4)*TAU/4.:
            d = np.column_stack([np.cos(b+spin), np.sin(b+spin), 0.*b+.12])
            leaflets(m, head, d, rng.uniform(.009, .013, k), .0075, shade(rng, [.62, .43, .035], k), .1)
    return m


def plantain(rng, wide=.42, many=7):
    """Waybread and knotgrass, flat on the ground where feet and hooves go."""
    m = kit.Mesh()
    for _ in range(many):
        at = np.append(rng.normal(0., .5*wide, 2), .004)
        k = int(rng.integers(5, 8))
        turn = np.arange(k)*TAU/k+rng.normal(0., .2, k)
        long = rng.uniform(.055, .105)*rng.uniform(.8, 1.15, k)
        d = np.stack([np.cos(turn), np.sin(turn), rng.uniform(.05, .35, k)], 1)
        leaf(m, at+d*[1., 1., 0.]*.008, d, long, long*.62, shade(rng, [.110, .145, .046], k), .16, ROUND, .12, rows=4)
        k = int(rng.integers(1, 5))
        a = np.repeat(at[None], k, 0)
        b = a+np.column_stack([rng.normal(0., .025, (k, 2)), rng.uniform(.08, .17, k)])
        stalks(m, a, b, .0014, [.100, .105, .045])
        stalks(m, a+(b-a)*.38, b, .0034, shade(rng, [.185, .150, .080], k), taper=.45)
    k = 170
    a, r = rng.uniform(0., TAU, k), wide*np.sqrt(rng.random(k))
    t = a+rng.normal(0., .6, k)
    leaflets(m, np.column_stack([r*np.cos(a), r*np.sin(a), rng.uniform(.004, .022, k)]), np.stack([np.cos(t), np.sin(t), 0.*t+.25], 1),
             rng.uniform(.012, .024, k), .008, shade(rng, [.108, .138, .060], k), .1)
    return m


def henbane(rng, high=.56):
    """Henbane, on old middens: pale clammy leaves and seed vessels in two rows."""
    m = kit.Mesh()
    k = 8
    turn = np.arange(k)*2.4
    long = rng.uniform(.13, .22, k)
    d = np.stack([np.cos(turn), np.sin(turn), rng.uniform(.3, .9, k)], 1)
    leaf(m, d*[.01, .01, 0.], d, long, long*.55, shade(rng, [.145, .165, .078], k), rng.uniform(.4, .8, k), EGG, .12, .05, 5, rng=rng)
    for _ in range(3):
        h = high*rng.uniform(.7, 1.1)
        line = bent(rng, np.zeros(3), h, rng.uniform(.15, .45), rng.uniform(0., TAU), 5)
        stalks(m, line[:-1], line[1:], np.linspace(.0070, .004, 5), [.125, .125, .065], taper=.88)
        n = 13
        s = np.linspace(.25, 1., n)
        t = np.where(np.arange(n) % 2, 0., np.pi)+rng.normal(0., .3, n)+rng.uniform(0., TAU)
        d = np.stack([np.cos(t), np.sin(t), 0.*t+.35], 1)
        p = on(line, s)
        leaf(m, p, d, np.linspace(.110, .048, n), np.linspace(.056, .024, n), shade(rng, [.150, .172, .080], n), .35, EGG, .14, rows=4)
        for a in (0., 2.1, 4.2):
            e = np.stack([np.cos(t+a), np.sin(t+a), 0.*t+1.6], 1)
            leaflets(m, p+UP*.004, e, .024, .017, shade(rng, [.270, .235, .130], n), 0.)
    return m


def burdock(rng):
    """Burdock: leaves as large as a shield on the ground, burs on a stiff stem."""
    m = kit.Mesh()
    k = 7
    turn = np.arange(k)*2.4+rng.normal(0., .2, k)
    long = rng.uniform(.26, .46, k)
    d = np.stack([np.cos(turn), np.sin(turn), rng.uniform(.45, 1.1, k)], 1)
    a, tone = d*[.02, .02, 0.], shade(rng, [.098, .132, .050], k)
    b = a+kit.unit(d)*(long*.42)[:, None]
    stalks(m, a, b, .0055, [.150, .120, .070], taper=.8)
    shield(m, rng, b, d*[1., 1., .35], long, long*.82, tone, rng.uniform(.35, .7, k))
    h = rng.uniform(.85, 1.25)
    line = bent(rng, np.zeros(3), h, rng.uniform(.02, .12), rng.uniform(0., TAU), 5)
    stem = np.array([.130, .070, .045])
    stalks(m, line[:-1], line[1:], np.linspace(.0105, .005, 5), stem, taper=.88)
    for i in range(8):
        s0, a = .32+.085*i, i*2.4
        p = on(line, [min(s0, .99)])[0]
        q = p+np.array([np.cos(a)*.95, np.sin(a)*.95, .75])*h*(1.08-s0)*.45
        stalks(m, p, q, .0036, stem)
        size = np.array([.24*(1.15-s0)])
        shield(m, rng, p[None], np.array([[np.cos(a), np.sin(a), .35]]), size, size*.62, np.array([[.098, .130, .050]]), np.array([.55]), 3)
        for b in p+(q-p)*np.array([.55, .80, 1.])[:, None]:
            n = 10
            d = kit.unit(rng.normal(0., 1., (n, 3))+[0., 0., .25])
            leaflets(m, np.repeat(b[None], n, 0), d, .017, .011, shade(rng, [.215, .155, .085], n), 0.)
    return m


def mallow(rng):
    """Common mallow by a wall: round leaves, a few purple flowers."""
    m = kit.Mesh()
    for i in range(7):
        line = bent(rng, np.zeros(3), rng.uniform(.28, .55), rng.uniform(.55, 1.05), i*TAU/7.+rng.normal(0., .3), 4)
        stalks(m, line[:-1], line[1:], .0036, [.095, .105, .045], taper=.85)
        n = 9
        s = np.linspace(.18, .98, n)
        t = np.arange(n)*2.4
        d = np.stack([np.cos(t), np.sin(t), 0.*t+.5], 1)
        p = on(line, s)+d*.035
        size = np.linspace(.085, .035, n)
        for j in (-.75, 0., .75):                  # the lobes of a round leaf
            e = np.stack([np.cos(t+j), np.sin(t+j), 0.*t+.15], 1)
            leaflets(m, p, e, size*.62, size*.55, shade(rng, [.094, .136, .044], n, .08), .2)
        for q in p[4::2]:
            t5 = np.arange(5)*TAU/5.
            leaflets(m, np.repeat((q+UP*.02)[None], 5, 0), np.stack([np.cos(t5), np.sin(t5), 0.*t5+.45], 1), .021, .014, [.330, .115, .300], .1)
    return m


def low(rng, wide=.46):
    """Clover, dandelion, daisy and self-heal, bitten short in the turf."""
    m = kit.Mesh()
    k = 95
    a, r = rng.uniform(0., TAU, k), wide*np.sqrt(rng.random(k))
    p = np.column_stack([r*np.cos(a), r*np.sin(a), rng.uniform(.018, .055, k)])
    tone = shade(rng, [.090, .138, .042], k)
    t0 = rng.uniform(0., TAU, k)
    for j in range(3):
        t = t0+j*TAU/3.
        leaflets(m, p, np.stack([np.cos(t), np.sin(t), 0.*t+.1], 1), rng.uniform(.011, .018, k), .012, tone, .1)
    for _ in range(3):
        at = np.append(rng.normal(0., .5*wide, 2), .006)
        n = 9
        t = np.arange(n)*TAU/n+rng.normal(0., .15, n)
        leaf(m, np.repeat(at[None], n, 0), np.stack([np.cos(t), np.sin(t), 0.*t+.22], 1), rng.uniform(.06, .11, n), .020, shade(rng, [.100, .142, .042], n), .15, LANCE, .15, rows=4)
    n = 9
    a, r = rng.uniform(0., TAU, n), wide*np.sqrt(rng.random(n))
    q = np.column_stack([r*np.cos(a), r*np.sin(a), rng.uniform(.045, .085, n)])
    stalks(m, q*[1., 1., 0.], q, .0012, [.090, .115, .045])
    for c in q:
        d = kit.unit(rng.normal(0., 1., (7, 3))+[0., 0., .6])
        leaflets(m, np.repeat(c[None], 7, 0), d, .009, .006, shade(rng, [.56, .52, .47], 7, .06), 0.)
    return m


def dung(rng):
    """What a cow left some days ago."""
    m = kit.Mesh()
    n = 15
    t = np.arange(n)*TAU/n
    r = .125*np.exp(rng.normal(0., .10, n))
    rows = [np.column_stack([r*np.cos(t)*s, r*np.sin(t)*s, np.full(n, z)+rng.normal(0., .002, n)]) for s, z in ((1.05, -.006), (.93, .022), (.60, .032), (.28, .020))]
    q = np.concatenate([*rows, [[0., 0., .022]]])
    f = [(i*n+a, i*n+(a+1) % n, (i+1)*n+(a+1) % n) for i in range(3) for a in range(n)]+[(i*n+a, (i+1)*n+(a+1) % n, (i+1)*n+a) for i in range(3) for a in range(n)]
    f += [(3*n+a, 3*n+(a+1) % n, 4*n) for a in range(n)]
    normal = kit.unit(np.column_stack([q[:, :2]*2.2, np.full(len(q), .5)]))
    _add(m, q[None], normal[None], (np.array([.078, .062, .036])*np.exp(rng.normal(0., .10, (len(q), 1))))[None], f, .93, 0.)
    return m


# Each with its maker, how many of them there are, and the sizes of its copies.
KINDS = {
    'Nettle': (nettle, 3, (.70, 1.15)), 'Dock': (dock, 2, (.75, 1.15)), 'Thistle': (thistle, 3, (.65, 1.15)), 'Fat hen': (goosefoot, 2, (.55, 1.15)),
    'Mugwort': (mugwort, 2, (.70, 1.05)), 'Mayweed': (mayweed, 2, (.75, 1.25)), 'Waybread': (plantain, 2, (.80, 1.30)), 'Henbane': (henbane, 1, (.75, 1.10)),
    'Burdock': (burdock, 1, (.75, 1.10)), 'Mallow': (mallow, 1, (.80, 1.15)), 'Clover': (low, 2, (.80, 1.40)), 'Dung': (dung, 2, (.75, 1.20)),
    'Ragwort': (ragwort, 2, (.60, 1.10)),
}

# Turf in pieces: maker, how many, how wide, and the sizes of its copies.
MATS = {
    'Short': (short, 3, SIZE, (.90, 1.15)), 'Rough': (rough, 3, SIZE, (.90, 1.15)), 'Straw': (straw, 2, 3.6, (.80, 1.40)), 'Stubble': (stubble, 2, SIZE, (1., 1.)),
    'Close': (close, 5, 2.3, (.92, 1.12)), 'Short tuft': (lambda rng: short(rng, 1.9, 13), 2, 1.9, (.85, 1.20)), 'Rough tuft': (lambda rng: rough(rng, 1.7, 13), 3, 1.7, (.70, 1.15)),
}


def make(name):
    """The piece of that name, as 'Weeds | Nettle 02', the same in every scene."""
    group, kind = name[:-3].split(' | ')
    maker = (KINDS if group == 'Weeds' else MATS)[kind][0]
    mesh = maker(np.random.default_rng([1368, 97, sum(map(ord, kind)), int(name[-2:])]))
    # The tip of a leaf that hangs down that far lies on the ground instead.
    v = mesh.arrays()[0]
    low = v[:, 2] < -.035
    v[low, 2] = .004+.012*np.abs(np.sin(37.*v[low, 0]+23.*v[low, 1]))
    return mesh
