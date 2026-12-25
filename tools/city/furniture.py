"""Furniture for the rooms of York and of the village, no two pieces alike.

Every maker takes random numbers of its own and gives a Mesh that stands on the
floor at zero, its length along x and its front towards negative y. Measures,
woods and wear come from the random numbers within what a joiner of 1368 made.
docs/history/rooms.md says what is known of such things. Cloth, vessels and food
are in wares.py."""
import numpy as np

import kit
import street
from kit import OAK, UP, Mesh, unit
from weather import noise, smooth

X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])
IRON = street.IRON
# colours of worked wood in linear light
WOODS = {'oak': OAK*1.05, 'old oak': [.128, .096, .068], 'smoked': [.078, .058, .042], 'elm': [.215, .148, .092],
         'ash': [.335, .262, .172], 'scrubbed': [.330, .275, .200], 'pine': [.330, .225, .125], 'grey': [.215, .190, .158]}


def wood(name, rng, spread=.10):
    return kit.paint(WOODS[name], rng, 1, spread, .03)[0]


def grid(n, m, turn=False):
    """The faces of a sheet of n by m points."""
    i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
    q = (i*m+j).ravel()
    f = np.concatenate([np.stack([q, q+m, q+m+1], 1), np.stack([q, q+m+1, q+1], 1)])
    return f[:, ::-1] if turn else f


def board(mesh, a, b, wide, thick, rgb, rng, up=UP, worn=.4, soiled=.25, step=.10, soft=.005, cup=.0015, sag=0.,
          dish=0., rough=.78, kind='timber'):
    """A plank from a to b that hands, knives and cloths have been over.

    Its face along up is a grid across the grain, so that it can be polished
    in the middle, dirty at the edges and stained. dish is how deep people have
    sat it hollow, sag how far it has given way between its supports."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = np.linalg.norm(b-a)
    along = unit(b-a)
    top = unit(np.asarray(up, float)-along*(along@np.asarray(up, float)))
    out = np.cross(top, along)
    n = max(3, int(np.ceil(long/step))+1)
    m = max(3, int(np.ceil(wide/.045))+1)
    s = np.linspace(0., 1., n)
    r = np.minimum(soft*(1.+1.6*noise(np.stack([s*long, 0*s, 0*s], 1)+rng.uniform(0., 90., 3), .22)), .42*thick)
    half = .5*wide*(1.+.012*np.sin(s*long*1.7+rng.uniform(0., 6.)))+.0012*rng.normal(0., 1., n)
    e = np.linspace(-1., 1., m)
    # once round it: the face, one edge, the back, the other edge
    x, z, nx, nz = [], [], [], []
    def put(px, pz, qx, qz):
        x.append(px), z.append(pz), nx.append(np.full(n, qx)), nz.append(np.full(n, qz))
    h = .5*thick
    for q in e:
        put(q*(half-r), 0*s+h, 0., 1.)
    c = np.sqrt(.5)
    for side in (1., -1.):
        rows = [(half-r+r*c, h-r+r*c, c, c), (half, h-r, 1., 0.), (half, -h+r, 1., 0.), (half-r+r*c, -h+r-r*c, c, -c),
                (half-r, 0*s-h, 0., -1.)]
        for px, pz, qx, qz in (rows if side > 0. else rows[::-1]):
            put(side*px, pz, side*qx, qz)
    x.append(x[0]), z.append(z[0]), nx.append(nx[0]), nz.append(nz[0])
    x, z, nx, nz = (np.stack(v, 1) for v in (x, z, nx, nz))
    k = x.shape[1]
    face = nz > .5
    middle = np.sin(np.pi*s)[:, None]
    z = z-cup*(1.-(x/(.5*wide))**2)-sag*middle-dish*face*np.clip(1.-(x/(.42*wide))**2, 0., 1.)*middle**.5
    p = a+along*(s*long)[:, None, None]+x[..., None]*out+z[..., None]*top
    look = np.stack([x*9., np.broadcast_to((s*long)[:, None], x.shape), z*9.], -1).reshape(-1, 3)+rng.uniform(0., 90., 3)
    streak, broad, fine = (noise(look*[1., f, 1.], size).reshape(x.shape) for f, size in ((.35, .11), (.8, .5), (1., .07)))
    tilt = rng.normal(0., .02, (n, k, 2))
    tilt[:, -1] = tilt[:, 0]
    normal = unit(nx[..., None]*out+nz[..., None]*top+tilt[..., :1]*along+tilt[..., 1:]*out*face[..., None])
    rubbed = worn*face*smooth(1.25-abs(x)/(.5*wide))*(.55+.9*broad)
    dirt = soiled*np.where(face, smooth((abs(x)/(.5*wide)-.55)/.5)*.7+.6*smooth((fine-.58)/.2), .75)
    tone = np.asarray(rgb)*np.exp(.34*(streak-.5)+.22*(broad-.5))[..., None]
    tone = tone*(1.+.38*rubbed[..., None]*[1., .97, .90])*(1.-.55*dirt)[..., None]
    gloss = np.clip(rough-.30*rubbed+.05*(fine-.5), .30, .95)
    run = np.concatenate([np.zeros((n, 1)), np.hypot(np.diff(x, axis=1), np.diff(z, axis=1)).cumsum(1)], 1)
    uv = np.stack([run, np.broadcast_to((s*long)[:, None], x.shape)], -1)+rng.uniform(0., 5., 2)
    mesh.add(p, normal, uv, tone, kind, grid(n, k, turn=True), gloss)
    # the sawn ends
    for i, sign in ((0, -1.), (n-1, 1.)):
        q = np.concatenate([p[i, :-1].mean(0)[None], p[i]])
        f = np.stack([np.zeros(k-1, int), np.arange(1, k), np.arange(2, k+1)], 1)
        flat = np.stack([(q-a)@out, (q-a)@top], 1)+rng.uniform(0., .3, 2)
        mesh.add(q, np.broadcast_to(sign*along, q.shape), flat, np.asarray(rgb)*rng.uniform(.75, 1.05),
                 'endgrain' if kind == 'timber' else kind, f[:, ::-1] if sign > 0. else f, .88)
    return p[:, 0], p[:, m-1]


def tube(mesh, path, radius, rgb, kind='plain', around=8, rough=.8, squash=1., caps=True, rng=None):
    """A round thing along a bent line: ropes, handles, horns, shoes. radius
    and squash, its height as a share of its width, may change on the way."""
    p = np.asarray(path, float)
    n = len(p)
    radius, squash = np.broadcast_to(radius, n), np.broadcast_to(squash, n)
    along = unit(np.gradient(p, axis=0))
    side = np.cross(along, UP)
    weak = np.linalg.norm(side, axis=1) < .2
    side[weak] = np.cross(along[weak], X)
    for i in range(1, n):
        if side[i]@side[i-1] < 0.:
            side[i] *= -1.
    side = unit(side)
    other = np.cross(side, along)
    a = np.linspace(0., 2*np.pi, around+1)
    q = (p[:, None]+np.cos(a)[None, :, None]*(side*radius[:, None])[:, None]
         + np.sin(a)[None, :, None]*(other*(radius*squash)[:, None])[:, None])
    normal = unit(np.cos(a)[None, :, None]*side[:, None]*squash[:, None, None]+np.sin(a)[None, :, None]*other[:, None])
    run = np.append(0., np.linalg.norm(np.diff(p, axis=0), axis=1).cumsum())
    uv = np.stack(np.broadcast_arrays(a[None]*radius.mean(), run[:, None]), -1)
    tone = np.asarray(rgb, float)
    if rng is not None:
        tone = tone*np.exp(rng.normal(0., .07, (n, 1, 1)))
    elif tone.ndim == 2:
        tone = tone[:, None]
    mesh.add(q, normal, uv, np.broadcast_to(tone, q.shape), kind, grid(n, around+1), rough)
    if caps:
        fan = np.stack([np.zeros(around-1, int), np.arange(1, around), np.arange(2, around+1)], 1)
        for i, sign in ((0, -1.), (n-1, 1.)):
            c = tone[i, 0] if tone.ndim == 3 and len(tone) == n else tone.reshape(-1, 3)[0]
            mesh.add(q[i], np.broadcast_to(sign*along[i], q[i].shape), q[i][:, :2], np.broadcast_to(c, q[i].shape),
                     'endgrain' if kind == 'timber' else kind, fan[:, ::-1] if sign < 0. else fan, rough)


def leg(mesh, a, b, r, rgb, rng, swell=.18, tip=.8, around=9):
    """A shaved leg or rung, thickest where its maker left it."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    t = np.linspace(0., 1., 6)
    p = a+(b-a)*t[:, None]
    p[1:-1] += rng.normal(0., .0022, (4, 3))
    width = r*(1.+swell*np.sin(np.pi*np.clip(t*1.15, 0., 1.)))*(1.+(tip-1.)*t)
    tube(mesh, p, width, np.asarray(rgb)*rng.uniform(.9, 1.1), 'timber', around, .74, rng=rng)


def nails(mesh, at, out, rng, r=.006):
    """Heads of forged nails, a little proud of the wood."""
    for p in np.atleast_2d(at):
        q = np.asarray(p, float)+np.asarray(out, float)*.0015
        kit.rods(mesh, [q-np.asarray(out)*.002], [q+np.asarray(out)*.0016], r*rng.uniform(.8, 1.15), np.array(IRON)*.8,
                 'iron', 7, .6, tip=.6)


def strap(mesh, points, wide, out, rng, thick=.003):
    """A band of iron along a line, laid on the wood."""
    p, out = np.asarray(points, float), np.asarray(out, float)
    kit.beams(mesh, p[:-1], p[1:], wide, thick, np.array(IRON)*rng.uniform(.75, 1.1), rng, up=out, cuts=1, edge=.001,
              wander=.0004, kind='iron', rough=.62)


def stain(mesh, at, r, rgb, rng, rough=.35, points=22, lift=.0009):
    """What has been spilled and has run a little."""
    a = np.linspace(0., 2*np.pi, points, endpoint=False)
    w = rng.uniform(0., 6., 4)
    far = r*(1.+.24*np.sin(2.*a+w[0])+.16*np.sin(3.*a+w[1])+.09*np.sin(7.*a+w[2]))
    p = np.asarray(at, float)+np.stack([far*np.cos(a), .8*far*np.sin(a), np.full(points, lift)], 1)
    kit.flat(mesh, p, rgb, 'plain', rough)


# tables

def table(rng, long=2.2, wide=.74, high=.76, legs='trestle', top='scrubbed', boards=None):
    """Loose boards on trestles that are cleared away at night, or a standing
    table on framed ends. Three legs to a trestle stand on any floor."""
    mesh = Mesh()
    n = boards or int(rng.integers(2, 5))
    cut = np.cumsum(rng.uniform(.75, 1.25, n))
    edge = np.append(0., cut/cut[-1])*wide-.5*wide
    thick = rng.uniform(.030, .040)
    tone = wood(top, rng)
    for i, (l, r) in enumerate(zip(edge[:-1], edge[1:])):
        out = rng.normal(0., .012, 2)
        lift = rng.normal(0., .0012)
        board(mesh, [-.5*long+out[0], .5*(l+r), high-.5*thick+lift], [.5*long+out[1], .5*(l+r), high-.5*thick+lift],
              r-l-.004, thick, tone*rng.uniform(.88, 1.1), rng, worn=.55, soiled=.35, sag=.004*long/2.)
    under = high-thick
    dark = wood('old oak' if top != 'smoked' else 'smoked', rng)
    reach = .34*long
    for s in (-1., 1.):
        x = s*reach
        if legs == 'trestle':
            board(mesh, [x, -.47*wide, under-.035], [x, .47*wide, under-.035], .085, .07, dark, rng, worn=0.)
            for f, e in (((-.13, -.40), (-.02, -.30)), ((.13, -.40), (.02, -.30)), ((-s*.03, .44), (0., .30))):
                leg(mesh, [x+f[0], f[1]*wide, .004], [x+e[0], e[1]*wide, under-.045], .023, dark, rng, tip=.9)
        elif legs == 'frame':
            # a post on a cross foot, with braces to its head
            board(mesh, [x, -.44*wide, .04], [x, .44*wide, .04], .10, .075, dark, rng, up=UP, worn=.3)
            board(mesh, [x, -.44*wide, under-.04], [x, .44*wide, under-.04], .09, .075, dark, rng, worn=0.)
            board(mesh, [x, 0., .07], [x, 0., under-.07], .15, .065, dark, rng, up=X*s, worn=.1)
            for q in (-1., 1.):
                board(mesh, [x, q*.06, under-.27], [x, q*.33*wide, under-.075], .06, .04, dark, rng, up=X*s, worn=0.)
        else:
            # boarded ends cut out to two feet
            for q in (-1., 1.):
                board(mesh, [x, q*.20*wide, .0], [x, q*.20*wide, under], .34*wide, .032, dark, rng, up=X*s, worn=.1)
            board(mesh, [x-s*.03, -.42*wide, under-.03], [x-s*.03, .42*wide, under-.03], .05, .05, dark, rng, worn=0.)
    if legs != 'trestle':
        z = .22 if legs == 'frame' else .28
        board(mesh, [-reach-.10, 0., z], [reach+.10, 0., z], .035, .085, dark, rng, worn=.6)
        for s in (-1., 1.):
            # the wedge that holds it
            kit.boxes(mesh, [[s*(reach+.055), 0., z+.01]], [.008, .03, .035], dark*1.2, rng, bevel=.002, kind='timber')
    return mesh


def stand(rng, high=.46, wide=.40, tone='elm'):
    """A round of wood on three legs, for a candle, a cup or a basin."""
    mesh = Mesh()
    colour = wood(tone, rng)
    disc(mesh, [0., 0., high-.018], .5*wide, .036, colour, rng)
    a = np.arange(3)*2*np.pi/3+rng.uniform(0., 2.)
    for q in a:
        way = np.array([np.cos(q), np.sin(q), 0.])
        leg(mesh, way*.46*wide+UP*.003, way*.24*wide+UP*(high-.03), .017, colour*.85, rng)
    return mesh


def disc(mesh, at, r, thick, rgb, rng, square=0., worn=.5, dish=0.):
    """A slab sawn from a wide plank, round or nearly square."""
    at = np.asarray(at, float)
    around, rings = 30, 6
    a = np.linspace(0., 2*np.pi, around+1)
    far = np.linspace(0., 1., rings)
    out = 1.+square*(np.minimum(1./np.maximum(abs(np.cos(a)), abs(np.sin(a))), 1.32)-1.)+.012*np.sin(3.*a+rng.uniform(0., 6.))
    soft = min(.007, .3*thick)
    x = far[:, None]*(r-soft)*out*np.cos(a)
    y = far[:, None]*(r-soft)*out*np.sin(a)
    z = np.full(x.shape, .5*thick)-dish*np.clip(1.-(far[:, None]/.85)**2, 0., 1.)
    look = np.stack([x, y*8., 0*x], -1).reshape(-1, 3)+rng.uniform(0., 90., 3)
    streak, spot = noise(look*[.5, 1., 1.], .10).reshape(x.shape), noise(look, .16).reshape(x.shape)
    rubbed = worn*smooth(1.2-far)[:, None]
    tone = np.asarray(rgb)*np.exp(.4*(streak-.5))[..., None]*(1.+.35*rubbed*(.6+.8*spot))[..., None]
    tone = tone*(1.-.18*smooth((far[:, None]-.7)/.3)[..., None])
    n = np.broadcast_to(UP, x.shape+(3,))
    uv = np.stack([y, x], -1)+rng.uniform(0., 5., 2)
    turn = grid(rings, around+1)
    mesh.add(at+np.stack([x, y, z], -1), n, uv, tone, 'timber', turn, np.clip(np.broadcast_to(.76-.3*rubbed, x.shape), .35, .9))
    mesh.add(at+np.stack([x, y, 0*z-.5*thick], -1), -n, uv, tone*.7, 'timber', turn[:, ::-1], .85)
    edge = [((r-soft)*out, .5*thick), (r*out, .5*thick-soft), (r*out, -.5*thick+soft), ((r-soft)*out, -.5*thick)]
    p = np.stack([np.stack([f*np.cos(a), f*np.sin(a), np.full(len(a), h)], 1) for f, h in edge])
    side = np.stack([np.cos(a), np.sin(a), 0*a], 1)
    normal = np.stack([unit(side*.7+UP*.7), side, side, unit(side*.7-UP*.7)])
    run = np.stack(np.broadcast_arrays(np.array([0., .01, thick, thick+.01])[:, None], a[None]*r), -1)
    mesh.add(at+p, normal, run, np.broadcast_to(np.asarray(rgb)*.85, p.shape), 'timber', grid(4, around+1, turn=True), .7)


# seats

def form(rng, long=1.8, high=.43, wide=.28, legs='staked', top='elm'):
    """A bench for two or more: a plank on staked legs, or on boarded ends."""
    mesh = Mesh()
    tone = wood(top, rng)
    thick = rng.uniform(.038, .05)
    board(mesh, [-.5*long, 0., high-.5*thick], [.5*long, 0., high-.5*thick], wide, thick, tone, rng, worn=.9, soiled=.3,
          dish=.003, soft=.009, sag=.003)
    under = high-thick
    if legs == 'staked':
        for s in (-1., 1.):
            for t in (-1., 1.):
                leg(mesh, [s*(.5*long-.13+rng.normal(0., .012)), t*.52*wide, .003], [s*(.5*long-.22), t*.27*wide, under+.004],
                    .021, tone*.8, rng, tip=.85)
    else:
        for s in (-1., 1.):
            x = s*(.5*long-.17)
            board(mesh, [x, 0., 0.], [x, 0., under], wide*.92, .032, tone*.85, rng, up=X*s, worn=.2)
        for t in (-1., 1.):
            board(mesh, [-.5*long+.05, t*(.40*wide), under-.045], [.5*long-.05, t*(.40*wide), under-.045], .085, .022,
                  tone*.9, rng, up=Y*t, worn=.2)
    return mesh


def settle(rng, long=1.75, high=.43, back=1.18, deep=.40):
    """A seat with a boarded back that keeps the draught from whoever sits by
    the fire. Its back is at positive y."""
    mesh = Mesh()
    tone = wood('old oak', rng)
    thick = .036
    board(mesh, [-.5*long+.03, 0., high-.5*thick], [.5*long-.03, 0., high-.5*thick], deep, thick, tone*1.25, rng, worn=.9,
          dish=.003, soft=.008)
    for s in (-1., 1.):
        x = s*(.5*long-.02)
        board(mesh, [x, .5*deep-.02, 0.], [x, .5*deep+.03, back], .13, .045, tone, rng, up=X*s, worn=.2)
        board(mesh, [x, -.03, 0.], [x, -.03, high+.24], deep-.09, .034, tone*.95, rng, up=X*s, worn=.3)
        # the arm, polished by hands
        board(mesh, [x, -.5*deep+.02, high+.25], [x, .5*deep, high+.262], .075, .034, tone*1.15, rng, worn=1., soft=.01)
    n = max(4, int(long/.24))
    edge = np.linspace(-.5*long+.03, .5*long-.03, n+1)
    for l, r in zip(edge[:-1], edge[1:]):
        x = .5*(l+r)
        board(mesh, [x, .5*deep+.004, high-.10], [x, .5*deep+.044, back-.03], r-l-.004, .018, tone*rng.uniform(.88, 1.12),
              rng, up=-Y, worn=.4)
    board(mesh, [-.5*long-.03, .5*deep+.045, back], [.5*long+.03, .5*deep+.045, back], .075, .05, tone, rng, worn=.6)
    board(mesh, [-.5*long+.02, -.5*deep+.045, high-.095], [.5*long-.02, -.5*deep+.045, high-.095], .11, .024, tone, rng, up=-Y,
          worn=.2)
    return mesh


def stool(rng, high=.40, kind=None, tone=None):
    """Three legs or four in a round, a square or half a log."""
    mesh = Mesh()
    kind = kind or str(rng.choice(['round', 'square', 'log', 'boarded']))
    colour = wood(tone or str(rng.choice(['elm', 'ash', 'oak', 'old oak'])), rng)
    wide = rng.uniform(.29, .35)
    if kind == 'boarded':
        board(mesh, [-.22, 0., high-.014], [.22, 0., high-.014], .25, .028, colour*1.1, rng, worn=.9, dish=.002)
        for s in (-1., 1.):
            board(mesh, [s*.185, 0., 0.], [s*.155, 0., high-.028], .235, .024, colour*.9, rng, up=X*s, worn=.2)
        for t in (-1., 1.):
            board(mesh, [-.2, t*.105, high-.075], [.2, t*.105, high-.075], .085, .018, colour*.95, rng, up=Y*t, worn=.2)
        return mesh
    if kind == 'log':
        board(mesh, [-.21, 0., high-.03], [.21, 0., high-.03], .23, .06, colour, rng, worn=1., dish=.004, soft=.02)
    else:
        disc(mesh, [0., 0., high-.02], .5*wide, .04, colour, rng, square=1. if kind == 'square' else 0., worn=.9, dish=.003)
    many = 3 if kind == 'round' else 4
    a = np.arange(many)*2*np.pi/many+(np.pi/4 if many == 4 else rng.uniform(0., 2.))
    for q in a:
        way = np.array([np.cos(q)*(1.35 if kind == 'log' else 1.), np.sin(q)*(.8 if kind == 'log' else 1.), 0.])
        leg(mesh, way*.17+UP*.002, way*.095+UP*(high-.025), .018, colour*.82, rng, tip=.85)
    return mesh


def chair(rng, high=.44):
    """Four posts with rungs, a seat of plaited straw and spindles behind the
    back. Whoever has one is the master of the room."""
    mesh = Mesh()
    colour = wood('ash', rng)*.8
    w, d = .25, .20
    front, back = high+.03, 1.02
    for s in (-1., 1.):
        for y, h in ((-d, front), (d, back)):
            lean = .06*max(h-high, 0.)
            tube(mesh, [[s*w, y, 0.], [s*w, y, .2], [s*w, y, high], [s*w, y+lean, h-.03], [s*w, y+lean, h], [s*w, y+lean, h+.018],
                        [s*w, y+lean, h+.036]], [.017, .021, .021, .019, .015, .019, .008], colour, 'timber', 10, .6, rng=rng)
    for z in (.12, .26):
        for y in (-d, d):
            leg(mesh, [-w, y, z], [w, y, z], .0115, colour, rng, tip=1.)
        for s in (-1., 1.):
            leg(mesh, [s*w, -d, z+.03], [s*w, d, z+.03], .0115, colour, rng, tip=1.)
    for z in (.60, .78, .95):
        y = d+.06*(z-high)
        leg(mesh, [-w, y, z], [w, y, z], .0125, colour, rng, tip=1.)
    for x in np.linspace(-.16, .16, 5):
        leg(mesh, [x, d+.06*(.61-high), .61], [x, d+.06*(.94-high), .94], .008, colour, rng, swell=.35, tip=1., around=7)
    # straw rope wound from the four sides to the middle
    straw = np.array([.36, .27, .12])
    for i in range(17):
        q = (i+.5)/17.
        z = high-.012-.012*np.sin(np.pi*q)
        x, y = w*(1.-q), d*(1.-q)
        loop = np.array([[-x, -d-.004, z], [-x, -y, z+.004], [-w-.004, -y, z]])
        for sx, sy in ((1., 1.), (-1., 1.), (1., -1.), (-1., -1.)):
            tube(mesh, loop*[sx, sy, 1.], .0085, kit.paint(straw, rng, 1, .16, .04)[0], 'straw', 6, .75, caps=False)
    kit.flat(mesh, [[-w, -d, high-.028], [w, -d, high-.028], [w, d, high-.028], [-w, d, high-.028]], straw*.6, 'straw')
    kit.flat(mesh, [[-w, d, high-.03], [w, d, high-.03], [w, -d, high-.03], [-w, -d, high-.03]], straw*.45, 'straw')
    return mesh


# what things are kept in

def chest(rng, long=1.1, deep=.46, high=.52, kind='clamped', tone=None):
    """clamped has wide uprights that are its feet, boarded is six planks and
    nails, bound has straps of iron and a lock."""
    mesh = Mesh()
    colour = wood(tone or ('smoked' if kind == 'bound' else 'old oak'), rng)
    foot, lid = (.10 if kind == 'clamped' else .035), .032
    body = high-lid
    f, l = -.5*deep, .5*long
    if kind == 'clamped':
        wide = rng.uniform(.16, .21)
        for s in (-1., 1.):
            for y, out in ((f, -Y), (-f, Y)):
                board(mesh, [s*(l-.5*wide), y-out[1]*.017, 0.], [s*(l-.5*wide), y-out[1]*.017, body], wide, .034, colour, rng,
                      up=out, worn=.3)
            board(mesh, [s*(l-.03), f+.03, foot+.5*(body-foot)], [s*(l-.03), -f-.03, foot+.5*(body-foot)], body-foot-.01, .024,
                  colour*.92, rng, up=X*s, worn=.2)
        for y, out in ((f+.022, -Y), (-f-.022, Y)):
            board(mesh, [-l+wide, y, foot+.5*(body-foot)], [l-wide, y, foot+.5*(body-foot)], body-foot-.006, .026, colour*1.05,
                  rng, up=out, worn=.3)
        kit.flat(mesh, [[-l+.03, -f-.03, foot+.01], [l-.03, -f-.03, foot+.01], [l-.03, f+.03, foot+.01], [-l+.03, f+.03, foot+.01]],
                 colour*.5, 'timber')
    else:
        for s in (-1., 1.):
            board(mesh, [s*(l-.045), 0., 0.], [s*(l-.045), 0., body], deep-.045, .028, colour*.92, rng, up=X*s, worn=.2)
        for y, out in ((f+.013, -Y), (-f-.013, Y)):
            cut = rng.uniform(.42, .58)*(body-foot)
            for a, b in ((foot, foot+cut), (foot+cut, body)):
                board(mesh, [-l, y, .5*(a+b)], [l, y, .5*(a+b)], b-a-.003, .026, colour*rng.uniform(.93, 1.08), rng, up=out,
                      worn=.3)
            for s in (-1., 1.):
                nails(mesh, [[s*(l-.045), y+out[1]*.013, z] for z in np.linspace(foot+.05, body-.05, 4)], out, rng)
    n = 2
    edge = np.linspace(-.5*deep-.02, .5*deep+.012, n+1)
    for a, b in zip(edge[:-1], edge[1:]):
        board(mesh, [-l-.02, .5*(a+b), high-.5*lid], [l+.02, .5*(a+b), high-.5*lid], b-a-.002, lid, colour*rng.uniform(1., 1.12),
              rng, worn=.7, soiled=.3)
    for s in (-1., 1.):
        board(mesh, [s*(l+.03), -.5*deep-.01, high-.045], [s*(l+.03), .5*deep, high-.045], .045, .028, colour*.9, rng, up=X*s,
              worn=.3)
    front = f-.001
    if kind == 'bound':
        for x in np.linspace(-l+.12, l-.12, max(3, int(long/.28))):
            strap(mesh, [[x, .5*deep+.0135, high+.001], [x, f-.02, high+.001]], .034, UP, rng)
            strap(mesh, [[x, f-.021, high-.01], [x, f-.021, high-lid]], .034, -Y, rng)
            strap(mesh, [[x, front-.002, body-.005], [x, front-.002, foot+.02]], .032, -Y, rng)
            nails(mesh, [[x, front-.003, z] for z in np.linspace(foot+.05, body-.04, 4)], -Y, rng, .007)
            nails(mesh, [[x, y, high+.0025] for y in np.linspace(f+.05, -f-.05, 4)], UP, rng, .007)
    # plate, hasp and staple
    kit.boxes(mesh, [[0., front-.002, body-.10]], [.055, .0022, .065], np.array(IRON)*.9, rng, bevel=.001, kind='iron', rough=.6)
    kit.boxes(mesh, [[.0, front-.0045, body-.115]], [.0045, .0008, .012], [.004, .004, .004], rng, bevel=.0003, kind='plain')
    nails(mesh, [[x, front-.0045, body-.10+z] for x in (-.045, .045) for z in (-.055, .055)], -Y, rng, .004)
    strap(mesh, [[0., f-.023, high-.012], [0., f-.018, body-.055]], .03, -Y, rng, .004)
    return mesh


def aumbry(rng, long=1.05, deep=.40, high=1.32, tone='old oak'):
    """A cupboard for cups and bread, its doors pierced so that air gets in.
    One door stands ajar."""
    mesh = Mesh()
    colour = wood(tone, rng)
    l, f = .5*long, -.5*deep
    for s in (-1., 1.):
        board(mesh, [s*(l-.014), 0., 0.], [s*(l-.014), 0., high-.03], deep, .028, colour*.95, rng, up=X*s, worn=.3)
    board(mesh, [-l-.03, -.01, high-.015], [l+.03, -.01, high-.015], deep+.06, .030, colour*1.1, rng, worn=.6)
    for z in (.10, .66):
        board(mesh, [-l+.03, .01, z], [l-.03, .01, z], deep-.04, .024, colour*.95, rng, worn=.4)
    n = 4
    e = np.linspace(-l+.028, l-.028, n+1)
    for a, b in zip(e[:-1], e[1:]):
        board(mesh, [.5*(a+b), -f-.012, .05], [.5*(a+b), -f-.012, high-.03], b-a-.004, .016, colour*rng.uniform(.75, .95), rng, up=-Y,
              worn=0., step=.3)
    # the frame of its front, with a fixed board in the middle
    for x, w in ((-l+.055, .11), (0., .10), (l-.055, .11)):
        board(mesh, [x, f, 0.], [x, f, high-.032], w, .026, colour, rng, up=-Y, worn=.35)
    for z, w in ((.075, .11), (.665, .07), (high-.08, .095)):
        for s in (-1., 1.):
            board(mesh, [s*.05, f+.002, z], [s*(l-.11), f+.002, z], w, .022, colour, rng, up=-Y, worn=.3)
    half = l-.11-.05
    ajar = int(rng.integers(4))
    for i, (s, lo, hi) in enumerate(((-1., .13, .63), (1., .13, .63), (-1., .70, high-.13), (1., .70, high-.13))):
        hinge = np.array([s*(l-.11), f-.012, 0.])
        turn = rng.uniform(.5, .8) if i == ajar else rng.uniform(0., .012)
        u = np.array([-s*np.cos(turn), -np.sin(turn), 0.])
        out = np.cross(u, UP)*(-s)
        out = out if out[1] < 0. else -out
        mid = hinge+u*.5*half
        board(mesh, mid+UP*lo, mid+UP*hi, half-.006, .018, colour*1.08, rng, up=out, worn=.45, step=.08)
        # four holes round a fifth, dark within
        c = mid+UP*(.5*(lo+hi)+.02)+out*.0098
        for dx, dz, r in ((0., 0., .013), (.034, 0., .016), (-.034, 0., .016), (0., .034, .016), (0., -.034, .016)):
            a = np.linspace(0., 2*np.pi, 13)[:-1]
            q = c+(dx+r*np.cos(a))[:, None]*u+(dz+r*np.sin(a))[:, None]*UP
            q = q if np.cross(q[1]-q[0], q[2]-q[0])@out > 0. else q[::-1]
            kit.flat(mesh, q, [.008, .006, .005], 'plain', 1.)
        for z in (lo+.07, hi-.07):
            strap(mesh, [hinge+u*.004+UP*z+out*.011, hinge+u*(half*.55)+UP*z+out*.011], .022, out, rng, .003)
        knob = hinge+u*(half-.035)+UP*.5*(lo+hi)+out*.009
        kit.rods(mesh, [knob], [knob+out*.022], .009, colour*.7, 'timber', 8, .5, tip=1.2)
    return mesh


def shelf(rng, long=1.4, deep=.22, tone='old oak'):
    """A plank on two or three brackets against the wall at y zero."""
    mesh = Mesh()
    colour = wood(tone, rng)
    board(mesh, [-.5*long, -.5*deep, -.014], [.5*long, -.5*deep, -.014], deep, .028, colour, rng, worn=.4, sag=.004)
    for x in (np.linspace(-.38*long, .38*long, 3 if long > 1.5 else 2)):
        board(mesh, [x, -.012, -.20], [x, -.012, -.03], .045, .024, colour*.9, rng, up=-Y, worn=0.)
        board(mesh, [x, -.015, -.17], [x, -deep+.03, -.034], .032, .028, colour*.9, rng, up=X, worn=0.)
    return mesh


def pegs(rng, long=1.3, many=5, tone='oak'):
    """A rail with turned-up pegs at the wall. Gives their tips as well."""
    mesh = Mesh()
    colour = wood(tone, rng)
    board(mesh, [-.5*long, -.012, 0.], [.5*long, -.012, 0.], .085, .024, colour, rng, up=-Y, worn=.3)
    x = np.linspace(-.42*long, .42*long, many)+rng.normal(0., .008, many)
    tips = []
    for q in x:
        a, b = np.array([q, -.02, -.004]), np.array([q+rng.normal(0., .004), -.125, .026])
        leg(mesh, a, b, .0095, colour*1.15, rng, swell=.1, tip=.9, around=8)
        tips.append(b+[0., .035, .004])
    return mesh, np.array(tips)


def rail(rng, long=.8, off=.10, tone='ash'):
    """A rod before the wall for towels and wet cloaks."""
    mesh = Mesh()
    colour = wood(tone, rng)
    for s in (-1., 1.):
        board(mesh, [s*(.5*long-.05), 0., -.01], [s*(.5*long-.05), -off-.03, .004], .035, .028, colour*.8, rng, up=UP, worn=.1)
    leg(mesh, [-.5*long, -off, .012], [.5*long, -off, .012], .013, colour, rng, swell=.05, tip=1.)
    return mesh


def screen(rng, long=1.5, high=1.98, tone='old oak'):
    """Upright planks in grooved posts, set up to keep off the draught."""
    mesh = Mesh()
    colour = wood(tone, rng)
    board(mesh, [-.5*long, 0., .05], [.5*long, 0., .05], .11, .10, colour*.85, rng, worn=.4)
    board(mesh, [-.5*long-.03, 0., high-.05], [.5*long+.03, 0., high-.05], .12, .10, colour, rng, worn=.2)
    n = max(3, int(round(long/.30)))
    x = np.linspace(-.5*long+.045, .5*long-.045, n+1)
    for i, q in enumerate(x):
        board(mesh, [q, 0., .09], [q, 0., high-.09], .085 if 0 < i < n else .10, .075, colour*rng.uniform(.93, 1.05), rng, up=-Y,
              worn=.35)
    for a, b in zip(x[:-1], x[1:]):
        board(mesh, [.5*(a+b), .004, .09], [.5*(a+b), .004, high-.09], b-a-.07, .024, colour*rng.uniform(.95, 1.2), rng, up=-Y, worn=.3)
        board(mesh, [.5*(a+b), .012, .09], [.5*(a+b), .012, high-.09], b-a-.07, .012, colour*rng.uniform(.9, 1.1), rng, up=Y, worn=.3)
    return mesh


def ladder(rng, foot, head, wide=.40, tone='grey'):
    """Two poles with rungs from the floor to where one climbs."""
    mesh = Mesh()
    foot, head = np.asarray(foot, float), np.asarray(head, float)
    side = unit(np.cross(head-foot, UP))
    colour = wood(tone, rng)
    long = np.linalg.norm(head-foot)
    for s in (-1., 1.):
        leg(mesh, foot+side*s*.5*wide, head+side*s*.46*wide, .027, colour, rng, swell=.05, tip=.85)
    for t in np.arange(.22, long-.12, .27)/long:
        p = foot+(head-foot)*t
        leg(mesh, p-side*.55*wide, p+side*.55*wide, .0135, colour*1.12, rng, tip=1., around=7)
    return mesh


# beds

def bed(rng, wide=1.0, head=.60, foot=.40, cover=None, state='made', tone=None):
    """A box of planks between four low posts. Its head is towards negative x.
    Who lies in it lies on the line y zero and gets in over the edge at y -.5,
    whatever its width."""
    import wares
    mesh = Mesh()
    colour = wood(tone or str(rng.choice(['oak', 'old oak', 'elm'])), rng)
    x0, x1, y0, y1 = -1.10, .98, -.49, wide-.50
    post = .072
    for x, h in ((x0, head), (x1, foot)):
        for y in (y0+.5*post, y1-.5*post):
            tall = h+rng.uniform(-.012, .012)
            board(mesh, [x, y, 0.], [x, y, tall], post, post, colour*rng.uniform(.92, 1.08), rng, up=X*np.sign(x), worn=.6, soft=.013)
        # one plank, or two where the tree was not wide enough
        low, top = .17, h-.045
        cut = [low, top] if top-low < .27 else [low, low+rng.uniform(.17, .22), top]
        for a, b in zip(cut[:-1], cut[1:]):
            z = .5*(a+b)
            board(mesh, [x, y0+post, z+rng.normal(0., .003)], [x, y1-post, z+rng.normal(0., .004)], b-a-.005, .026, colour*rng.uniform(.88, 1.1), rng,
                  up=X*np.sign(-x), worn=.7, soft=.010)
    for y, out in ((y0+.018, -Y), (y1-.018, Y)):
        board(mesh, [x0+.03, y, .20], [x1-.03, y, .20], .17, .034, colour, rng, up=out, worn=.5)
    ropes = np.linspace(x0+.15, x1-.12, 9)
    kit.rods(mesh, np.stack([ropes, 0*ropes+y0+.03, 0*ropes+.255], 1), np.stack([ropes, 0*ropes+y1-.03, 0*ropes+.255], 1), .006,
             [.36, .29, .18], 'cord', 5)
    seed = rng.uniform(0., 90., 3)

    def level(x, y):
        """The top of the tick with whatever covers it."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        p = np.stack([x, y, 0.*x], -1).reshape(-1, 3)+seed
        lump = .034*(noise(p, .42)-.5)+.012*(noise(p, .13)-.5)
        # straw gives way under who lies there every night
        lain = .026*np.exp(-((x-.02)/.42)**2-(y/.24)**2)+.014*np.exp(-((x+.05)/.95)**2-(y/.27)**2)
        z = .376+lump.reshape(x.shape)-lain
        side = np.minimum(y-y0, y1-y)
        z = z-.060*np.clip(1.-side/.11, 0., 1.)**2.
        return z-.05*np.clip(1.-np.minimum(x-x0-.03, x1-.03-x)/.09, 0., 1.)**2

    wares.tick(mesh, level, (x0+.035, x1-.035), (y0+.028, y1-.028), .235, [.44, .37, .25], rng)
    linen = kit.paint([.56, .52, .43], rng, 1, .06, .02)[0]
    dye = cover if cover is not None else wares.DYES[int(rng.integers(len(wares.DYES)))]
    wares.bedclothes(mesh, level, (x0, x1), (y0, y1), linen, dye, rng, state)
    heads = [0.] if wide < 1.25 else [0., wide-1.02]
    for k, y in enumerate(heads):
        room = min(.40, (.5*(wide-.06)) if len(heads) == 1 else .36)
        wares.pillow(mesh, [x0+.26, y+.0, .355], [.195, room, .085], linen*rng.uniform(.95, 1.06), rng, dent=k == 0, top=.488)
    return mesh


def bed_seat(name, mesh):
    """What the game has to know to lay a man into such a bed, measured on it."""
    v, _ = mesh.arrays()

    def top(x, y, far=.045):
        near = v[np.hypot(v[:, 0]-x, v[:, 1]-y) < far, 2]
        return float(np.percentile(near[near > near.max()-.05], 70))
    apart, ankle = .105, .84
    return dict(id=name, sort='bed', at=[0., -.37, top(0., -.37)], front=[0., -1.], edge=.132, feet=[0., -.73],
                sword=[[.51, -.74], [1.31, -.74]],
                bed=dict(hips=[0., 0., top(0., 0.)], head=[-1., 0.], pillow=top(-.75, 0.),
                         heels=[top(ankle, -apart), top(ankle, apart)]))


# tubs, and what stands about

def tub(rng, high=.42, low=.24, top=.30, hoops=2, ears=True, water=None, tone='oak'):
    """Staves drawn together by split hazel. Two longer ones are its ears."""
    mesh = Mesh()
    n = int(round(2*np.pi*top/.085))
    a = np.arange(n)*2*np.pi/n
    r = np.stack([np.cos(a), np.sin(a), 0*a], 1)
    colour = kit.paint(WOODS[tone], rng, n, .13, .02)
    for i in range(n):
        tall = high+(.09 if ears and i in (0, n//2) else rng.normal(0., .002))
        slope = (top-low)/high
        board(mesh, r[i]*low, r[i]*(low+slope*tall)+UP*tall, 2*np.pi*(.5*(low+top))/n-.001, .018, colour[i], rng, up=r[i], step=.2,
              worn=.2, soft=.002, cup=0.)
    for z in np.linspace(.07, high-.06, hoops):
        s = low+(top-low)*z/high+.0095
        kit.turned(mesh, [0., 0., z-.014], [(s, 0.), (s+.007, .004), (s+.007, .024), (s, .028)], np.array([.17, .12, .075]), 'osier', 30)
    kit.turned(mesh, [0., 0., .035], [(low-.002, 0.), (0., 0.)], np.array(WOODS[tone])*.55, 'timber', 24)
    if water is not None:
        s = low+(top-low)*.82-.01
        kit.turned(mesh, [0., 0., .82*high], [(s, 0.), (0., 0.)], water, 'plain', 24, .05)
    return mesh


def broom(rng, long=1.45):
    """Birch twigs tied to a stick. It leans, so its head is at the origin."""
    mesh = Mesh()
    leg(mesh, [0., 0., .22], [0., 0., long], .013, WOODS['ash'], rng, swell=.05, tip=.9)
    k = 130
    a, r = rng.uniform(0., 2*np.pi, k), np.sqrt(rng.random(k))
    top = np.stack([.022*r*np.cos(a), .022*r*np.sin(a), rng.uniform(.40, .52, k)], 1)
    low = np.stack([.085*r*np.cos(a)+.02, .05*r*np.sin(a), rng.uniform(.0, .06, k)], 1)
    mid = .5*(top+low)+np.stack([.012*np.cos(a), .008*np.sin(a), 0*a], 1)
    tone = kit.paint([.15, .095, .055], rng, k, .25, .05)
    for p, q in ((top, mid), (mid, low)):
        kit.rods(mesh, p, q, .0019, tone, 'bark', 4, .8, tip=.7)
    for z in (.36, .43):
        kit.turned(mesh, [.002, 0., z], [(.030, 0.), (.033, .004), (.033, .012), (.030, .016)], [.30, .23, .13], 'osier', 12)
    return mesh


def leaning(mesh, foot, head):
    """Something made upright, leant with its lower end at foot towards head."""
    v, f = mesh.arrays()
    v = v.copy()
    up = unit(np.asarray(head, float)-np.asarray(foot, float))
    side = unit(np.cross(up, UP) if abs(up[2]) < .999 else X)
    spin = np.stack([np.cross(side, up)*-1., side, up], 1)
    if np.linalg.det(spin) < 0.:
        spin[:, 1] *= -1.
    v[:, :3], v[:, 3:6] = v[:, :3]@spin.T+np.asarray(foot, float), v[:, 3:6]@spin.T
    out = Mesh()
    out.parts, out.faces, out.count = [v.astype('f4')], [f], len(v)
    return out


def billets(rng, long=.62, wide=1.0, high=.55, back=0.):
    """Cleft firewood in a rick, bark and split sides as they fell."""
    mesh = Mesh()
    z = .035
    while z < high:
        x = -.5*wide+rng.uniform(0., .04)
        while x < .5*wide-.03:
            r = rng.uniform(.038, .066)
            at = np.array([x+r, back+rng.normal(0., .035), z+rng.normal(0., .008)])
            way = unit(np.array([rng.normal(0., .05), 1., rng.normal(0., .025)]))
            billet(mesh, at, way, r, long*rng.uniform(.86, 1.08), rng)
            x += 1.86*r
        z += .088
    return mesh


def billet(mesh, at, way, r, long, rng):
    """A quarter or a half of a log: bark on the round, pale wood where split."""
    start = rng.uniform(0., 2*np.pi)
    sweep = rng.choice([np.pi*.55, np.pi, 2*np.pi], p=[.45, .38, .17])
    side = unit(np.cross(way, UP))
    other = np.cross(side, way)
    m = 7 if sweep < 6. else 12
    a = start+np.linspace(0., sweep, m)
    size = r*(1.45 if sweep < 2. else 1.2 if sweep < 6. else 1.)
    knob = 1.+rng.normal(0., .035, m)
    ring = np.stack([size*knob*np.cos(a), size*knob*np.sin(a)], 1)
    centre = np.array([np.cos(start+.5*sweep), np.sin(start+.5*sweep)])*size*(.45 if sweep < 6. else 0.)
    ring = ring-centre
    p = lambda q, t: at+way*t*long+q[..., :1]*side+q[..., 1:]*other
    bark = kit.paint([[.155, .125, .092], [.21, .185, .15], [.115, .085, .058]][int(rng.integers(3))], rng, 1, .16, .03)[0]
    pale = kit.paint([.36, .255, .145], rng, 1, .14, .04)[0]
    lo, hi = p(ring, -.5), p(ring, .5)
    n = np.cos(a)[:, None]*side+np.sin(a)[:, None]*other
    uv = np.stack([np.append(a, a)*size, np.repeat([0., long], m)], 1)+rng.uniform(0., 3., 2)
    q = np.arange(m-1)
    mesh.add(np.concatenate([lo, hi]), np.concatenate([n, n]), uv, np.broadcast_to(bark, (2*m, 3)), 'bark',
             np.concatenate([np.stack([q, q+1, q+1+m], 1), np.stack([q, q+1+m, q+m], 1)]), .92)
    if sweep < 6.:
        c = -centre[None]
        for e, turn in ((ring[:1], 1), (ring[-1:], -1)):
            quad = np.concatenate([p(c, -.5), p(e, -.5), p(e, .5), p(c, .5)])
            if sweep > 3. and turn < 0:
                continue
            if sweep > 3.:
                quad = np.concatenate([p(ring[-1:], -.5), p(ring[:1], -.5), p(ring[:1], .5), p(ring[-1:], .5)])
            kit.flat(mesh, quad[::turn], pale*rng.uniform(.85, 1.1), 'timber', .85)
    for t, sign in ((-.5, -1.), (.5, 1.)):
        end = ring if sweep > 6. else np.concatenate([-centre[None], ring])
        q = p(end, t)
        kit.flat(mesh, q if sign > 0. else q[::-1], pale*.85, 'endgrain', .9)
