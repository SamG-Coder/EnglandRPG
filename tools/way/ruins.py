"""Houses that nobody has lived in since the plague of 1349. The roof has come down, and
neighbours have taken the good timber and some of the stone."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import boulders  # noqa: E402
import cot  # noqa: E402
import cottage  # noqa: E402
import kit  # noqa: E402
from kit import Mesh, unit  # noqa: E402
from weather import noise, smooth  # noqa: E402

CHALK = np.array([.400, .375, .315])


def left(x, y, seed):
    """How high the walls still stand there."""
    p = np.stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)], 1)+seed
    return (.30+1.55*np.clip(noise(p, 2.4, 351)-.33, 0., 1.)+.30*(noise(p, .6, 352)-.5)).reshape(np.shape(x))


def fallen(name, rng):
    """What is left of a house of this kind, from the same corner as cot.shell."""
    spec = (cot.KINDS | cot.BARNS)[name]
    x0, y0, x1, y1 = spec.bounds
    wide, deep = x1-x0, y1-y0
    seed = rng.uniform(0., 90., 3)
    mesh, _ = cottage.cottage(spec, 9., True)
    v, f = mesh.arrays()
    v[:, :2] += np.array([-x0, -y0], 'f4')
    high = left(v[:, 0], v[:, 1], seed)
    kinds = v[:, 12].astype(int)
    wall = np.isin(kinds, [kit.KIND['chalk'], kit.KIND['plaster'], kit.KIND['slate']])
    stays = wall & (v[:, 2] < high)
    keep = stays[f].any(1) & wall[f].all(1)
    f = f[keep]
    # The broken edge runs along the height that is left.
    cut = v[:, 2] > high
    v[cut, 2] = high[cut].astype('f4')
    ids, f = np.unique(f, return_inverse=True)
    m = Mesh()
    v = v[ids]
    green = smooth((v[:, 2]-.1)/.5)*smooth((noise(v[:, :3].astype(float), .4, 353)-.48)/.12)
    v[:, 6:9] = (v[:, 6:9]*(.82-.25*green[:, None])+np.array([.030, .042, .012])*(.55*green)[:, None]).astype('f4')
    m.parts, m.faces, m.count = [v], [f.reshape(-1, 3).astype('u4')], len(v)
    ball, faces = boulders.ball(2)

    def stones(at, size, tone=CHALK):
        for p, s in zip(at, size):
            d = ball*(1.+.55*(noise(ball+rng.uniform(0., 90., 3), .9)-.5)+.25*(noise(ball+rng.uniform(0., 90., 3), .35)-.5))[:, None]
            half = s*np.array([rng.uniform(.9, 1.35), rng.uniform(.7, 1.), rng.uniform(.5, .8)])
            t = rng.uniform(0., 6.28)
            q = d*half
            q = np.column_stack([q[:, 0]*np.cos(t)-q[:, 1]*np.sin(t), q[:, 0]*np.sin(t)+q[:, 1]*np.cos(t), q[:, 2]])
            n = unit(d/half)
            n = np.column_stack([n[:, 0]*np.cos(t)-n[:, 1]*np.sin(t), n[:, 0]*np.sin(t)+n[:, 1]*np.cos(t), n[:, 2]])
            c = tone*rng.uniform(.62, 1.1)*np.exp(.5*(noise(q+p, .05, 354)-.5))[:, None]
            c = c+(np.array([.032, .044, .014])-c)*(.7*smooth((n[:, 2]-.3)/.5)*smooth((noise(q+p, .12, 355)-.47)/.1))[:, None]
            m.add(q+p, n, q[:, :2]+q[:, 2:], c, 'chalk', faces, .92)
    # a crown of loose stones on the walls, and what has rolled off them
    s = np.arange(0., 2.*(wide+deep), .17)
    c = np.array([(0., 0.), (wide, 0.), (wide, deep), (0., deep), (0., 0.)])
    run = np.r_[0., np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
    p = np.stack([np.interp(s, run, c[:, k]) for k in (0, 1)], 1)
    gap = np.zeros(len(p), bool)
    for side, y in (('S', 0.), ('N', deep)):
        for how, a, b, _, _ in spec.holes.get(side, ()):
            if how == 'door':
                gap |= (abs(p[:, 1]-y) < .1) & (p[:, 0] > a-x0-.05) & (p[:, 0] < b-x0+.05)
    p = p[~gap]
    middle = np.array([.5*wide, .5*deep])
    p = p+(middle-p)/np.linalg.norm(middle-p, axis=1)[:, None]*rng.uniform(-.02, .16, len(p))[:, None]
    stones(np.column_stack([p, left(*p.T, seed)-.01]), rng.uniform(.060, .115, len(p)))
    q = p[rng.integers(len(p), size=90)]
    out = q+unit(q-middle)*rng.exponential(.38, len(q))[:, None]*rng.choice([-1., 1.], len(q), p=[.45, .55])[:, None]
    stones(np.column_stack([out, np.full(len(out), -.03)]), rng.uniform(.05, .12, len(out)))
    # rafters that lie across each other, grey, and the rotten straw of the roof under them
    n = 11
    a = np.column_stack([rng.uniform(.8, wide-.8, n), rng.uniform(.5, deep-.5, n), rng.uniform(.04, .22, n)])
    turn = rng.normal(.5*np.pi, .55, n)
    b = a+np.stack([np.cos(turn), np.sin(turn), rng.normal(.06, .07, n)], 1)*rng.uniform(1.4, 2.9, n)[:, None]
    b[:, 1] = np.clip(b[:, 1], .1, deep+.4)
    b[:, 2] = np.maximum(b[:, 2], .05)
    kit.beams(m, a, b, .10, .085, kit.paint([.165, .150, .128], rng, n, .16, .03), rng, cuts=6, edge=.012, hewn=.010, wander=.03)
    g = np.linspace(0., 1., 40)
    x, y = np.meshgrid(.25+(wide-.5)*g, .25+(deep-.5)*g, indexing='ij')
    flat = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)+seed
    z = (-.03+.30*np.clip(noise(flat, 1.3, 356)-.38, 0., 1.)+.08*(noise(flat, .3, 357)-.5)).reshape(x.shape)
    r = np.stack([x, y, z], -1)
    # Straw that has rotted to earth, crumbled daub and chalk, and over most of it moss and grass.
    tone = np.array([.118, .094, .064])*np.exp(.9*(noise(flat, .5, 358)-.5)+.7*(noise(flat, .09, 359)-.5))[:, None]
    lime = smooth((noise(flat, .8, 363)-.56)/.10)[:, None]*smooth((noise(flat, .16, 364)-.42)/.12)[:, None]
    tone = tone+(np.array([.260, .235, .190])-tone)*.55*lime
    rim = np.minimum(np.minimum(x, wide-x), np.minimum(y, deep-y)).ravel()
    moss = smooth((noise(flat, 1.1, 360)+.5*(noise(flat, .22, 365)-.5)+.22*np.exp(-rim/.5)-.40)/.16)[:, None]
    tone = tone+(np.array([.068, .086, .028])*np.exp(.8*(noise(flat, .12, 366)-.5))[:, None]-tone)*.80*moss
    i, j = (k.ravel() for k in np.meshgrid(np.arange(39), np.arange(39), indexing='ij'))
    k = i*40+j
    m.add(r, unit(np.cross(np.gradient(r, axis=0), np.gradient(r, axis=1))), r[..., :2], tone, 'earth',
          np.concatenate([np.stack([k, k+40, k+41], 1), np.stack([k, k+41, k+1], 1)]), .95)
    # Through the doorway the earth goes down to the yard.
    for side, y, way in (('S', 0., -1.), ('N', deep, 1.)):
        for how, a, b, _, _ in spec.holes.get(side, ()):
            if how != 'door':
                continue
            u, t = np.meshgrid(np.linspace(a-x0-.12, b-x0+.12, 9), np.linspace(-.65, 1.05, 14), indexing='ij')
            flat = np.stack([u.ravel(), t.ravel(), 0.*u.ravel()], 1)+seed
            z = np.interp(t, [-.65, -.1, .45, 1.05], [.02, .015, -.07, -.24])+(.05*(noise(flat, .3, 361)-.5)).reshape(u.shape)
            r = np.stack([u, y+way*t, z], -1)
            n = np.cross(np.gradient(r, axis=0), np.gradient(r, axis=1))*(way if way > 0. else -1.)
            tone = np.array([.105, .083, .056])*np.exp(.7*(noise(flat, .25, 362)-.5))[:, None]
            i, j = (k.ravel() for k in np.meshgrid(np.arange(8), np.arange(13), indexing='ij'))
            k = i*14+j
            faces_ = np.concatenate([np.stack([k, k+14, k+15], 1), np.stack([k, k+15, k+1], 1)])
            m.add(r, unit(n*np.sign(n[..., 2:])), r[..., :2], tone, 'earth', faces_ if way > 0. else faces_[:, ::-1], .95)
    return m


def overgrown(spec, rng):
    """What has come up between the walls: kind, place from the corner of the house, and size.
    Nettles like the old dung and the ash, and elder the foot of a wall."""
    x0, y0, x1, y1 = spec.bounds
    wide, deep = x1-x0, y1-y0
    n = int(3.4*wide*deep)
    p = np.stack([rng.uniform(.35, wide-.35, n), rng.uniform(.35, deep-.35, n)], 1)
    flat = np.column_stack([p, 0.*p[:, 0]])+rng.uniform(0., 90., 3)
    rich = noise(flat, 2.1, 367)
    edge = np.minimum(np.minimum(p[:, 0], wide-p[:, 0]), np.minimum(p[:, 1], deep-p[:, 1]))
    out, pick = [], rng.random(n)
    for q, r, e, k in zip(p, rich, edge, pick):
        if r > .54 and k < .50:
            out.append(('Weeds | Nettle', q))
        elif k > .93:
            out.append(('Weeds | '+str(rng.choice(['Dock', 'Mugwort', 'Burdock', 'Thistle'])), q))
        elif k < .34+.3*np.exp(-e/.4):
            out.append(('Sward | Rough tuft', q))
    corner = np.array([rng.choice([.9, wide-.9]), rng.choice([.8, deep-.8])])
    return out, corner


def walls(spec):
    """The walls that are left, as pieces with their corners. One steps over nothing here,
    but the doorway is open."""
    x0, y0, x1, y1 = spec.bounds
    wide, deep = x1-x0, y1-y0
    out = [((-.12, -.12), (.26, -.12), (.26, deep+.12), (-.12, deep+.12)), ((wide-.26, -.12), (wide+.12, -.12), (wide+.12, deep+.12), (wide-.26, deep+.12))]
    for side, y in (('S', 0.), ('N', deep)):
        at = 0.
        for how, a, b, _, _ in sorted(spec.holes.get(side, ()), key=lambda q: q[1]):
            if how == 'door':
                out.append(((at, y-.16), (a-x0-.03, y-.16), (a-x0-.03, y+.16), (at, y+.16)))
                at = b-x0+.03
        out.append(((at, y-.16), (wide, y-.16), (wide, y+.16), (at, y+.16)))
    return out


def chopping(rng):
    """A block of elm with an axe's marks, and chips round it."""
    import furniture
    m = Mesh()
    kit.beams(m, [[0., 0., -.03]], [[.01, 0., .47]], .40, .38, np.array([.19, .155, .110]), rng, up=np.array([1., 0., 0.]), cuts=5, edge=.09, hewn=.012)
    n = 70
    p, t = rng.normal(0., .42, (n, 2)), rng.uniform(0., 6.28, n)
    long = rng.uniform(.02, .055, n)
    d = np.stack([np.cos(t), np.sin(t), rng.normal(0., .12, n)], 1)*long[:, None]
    c = np.column_stack([p, np.full(n, .008)])
    kit.beams(m, c-d, c+d, .022, .006, kit.paint([.40, .30, .185], rng, n, .18, .04), rng, cuts=1, edge=.002)
    for s in (-.34, .36):
        furniture.billet(m, np.array([s, rng.normal(0., .1), .05]), unit([rng.normal(0., .4), 1., 0.]), .05, .42, rng)
    return m
