"""What lies on the threshing floors before the gate in the last week of July: corn spread
out to be trodden, the straw and the grain of what is done, stacks of sheaves that wait,
and the forks, shovels and boards of those who work there. They have gone home, for the
sun is low or not yet up. Lengths are in metres, and each thing stands on nought."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/q) for q in ('highlands', 'city', 'way')]
import furniture as made  # noqa: E402
import harvest  # noqa: E402
import kit  # noqa: E402
import wares  # noqa: E402
from harvest import tones, tubes  # noqa: E402
from kit import UP, unit  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

TAU = 2.*np.pi
POLE = np.array([.300, .235, .160])           # wood that hands have rubbed smooth
GRAIN = np.array([.470, .300, .125])


def skin(mesh, top, reach, rng, step=.075, kind='straw', tone=(.430, .300, .125), lower=.05):
    """A sheet over a heap. top gives the height at each place, reach how far it goes."""
    n = int(np.ceil(2.*reach/step))+1
    g = np.linspace(-reach, reach, n)
    x, y = np.meshgrid(g, g, indexing='ij')
    z = top(x, y)
    on = z > -lower
    e = .02
    nx, ny = (top(x-e, y)-top(x+e, y))/(2.*e), (top(x, y-e)-top(x, y+e))/(2.*e)
    p = np.stack([x, y, z], -1)
    q = p.reshape(-1, 3)+rng.uniform(0., 50., 3)
    rgb = np.asarray(tone)*np.exp(.50*(blots(q, .55, 21)-.5)+.50*(noise(q, .09, 22)-.5)+.30*(noise(q, .03, 23)-.5))[:, None]
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(n-1), indexing='ij'))
    keep = on[i, j] & on[i+1, j] & on[i+1, j+1] & on[i, j+1]
    c = (i*n+j)[keep]
    f = np.concatenate([np.stack([c, c+n, c+n+1], 1), np.stack([c, c+n+1, c+1], 1)])
    use, f = np.unique(f, return_inverse=True)
    mesh.add(p.reshape(-1, 3)[use], unit(np.stack([nx, ny, 1.+0.*nx], -1)).reshape(-1, 3)[use], (q[:, :2]*.9)[use], rgb[use], kind, f.reshape(-1, 3), .92)


def stalks(mesh, top, reach, rng, many, long=(.10, .55), thick=(.0015, .0026), up=.05, where=None):
    """Single stalks that lie on such a heap the way they fell, some of them with an end in the air."""
    a, r = rng.uniform(0., TAU, 3*many), reach*np.sqrt(rng.random(3*many))
    c = np.stack([r*np.cos(a), r*np.sin(a)], 1)
    c = c[(top(*c.T) > .008) if where is None else where(*c.T)][:many]
    k = len(c)
    turn, half = rng.uniform(0., TAU, k), .5*rng.uniform(*long, k)
    d = np.stack([np.cos(turn), np.sin(turn)], 1)*half[:, None]
    bend = np.stack([-d[:, 1], d[:, 0]], 1)*rng.normal(0., .22, (k, 1))
    q = [c-d, c+bend, c+d]
    z = [np.maximum(top(*v.T), 0.)+.004+rng.random(k)*w for v, w in zip(q, (up, .6*up, up))]
    path = np.stack([np.column_stack([v, w]) for v, w in zip(q, z)], 1)
    own = tones(rng, k)*rng.uniform(.62, 1.10, (k, 1))
    tubes(mesh, path, rng.uniform(*thick, (k, 1)), own[:, None], 3, end=-1)


def spread(rng, wide=5.6):
    """Corn laid out in a round bed, half trodden: deep at its rim, and in the middle a heap
    that has not been forked out yet."""
    mesh, seed = kit.Mesh(), rng.uniform(0., 90.)

    def top(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x.ravel()+seed, y.ravel(), 0.*x.ravel()], 1)
        r = np.hypot(x, y)
        edge = wide+(.75*(blots(p, 2.2, 31)-.5)+.28*(noise(p, .5, 32)-.5)).reshape(x.shape)
        # Hooves and the board have gone round and round on it, and left rings.
        ring = .030*np.sin(r*5.2+2.*noise(p, 1.3, 33).reshape(x.shape))*smooth((r-1.2)/1.)
        high = .165+.070*(blots(p, 1.1, 34)-.5).reshape(x.shape)+.055*(noise(p, .22, 35)-.5).reshape(x.shape)+ring+.28*np.exp(-(r/1.1)**2)
        return high*smooth((edge-r)/.42)-.03*(r > edge)-.06*smooth((r-edge)/.3)
    skin(mesh, top, wide+1.1, rng)
    stalks(mesh, top, wide+.3, rng, 3800)
    stalks(mesh, lambda x, y: 0.*np.asarray(x, float), wide+1.9, rng, 1500, (.05, .38), up=.012, where=lambda x, y: np.hypot(x, y) > wide-.2)
    # some of it still has its ears
    k = 260
    a, r = rng.uniform(0., TAU, k), wide*np.sqrt(rng.random(k))*.97
    foot = np.stack([r*np.cos(a), r*np.sin(a)], 1)
    b = rng.uniform(0., TAU, k)
    way = np.stack([np.cos(b), np.sin(b), .12+0.*b], 1)
    harvest.ears(mesh, rng, np.column_stack([foot, np.maximum(top(*foot.T), 0.)+.012]), way, tones(rng, k), rng.uniform(.06, .10, k), 10, np.where(rng.random(k) < .5, .07, 0.), three=False)
    return wares.righted(mesh)


def straw(rng, long=2.7, deep=1.7, high=2.05):
    """The heap of straw on the side to which the wind blows, steep where it was forked up."""
    mesh, seed = kit.Mesh(), rng.uniform(0., 90.)

    def top(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x.ravel()+seed, y.ravel(), 0.*x.ravel()], 1)
        bump = lambda size, k: (noise(p, size, k)-.5).reshape(x.shape)
        r = np.sqrt((x/long)**2+(y/deep)**2+.02)*(1.+.24*bump(1.5, 41)+.12*bump(.5, 42))
        body = np.clip(1.-r**1.55, -.4, 1.)
        return high*body*(1.+.30*bump(1.9, 43))+.15*bump(.42, 44)*smooth(body*4.)+.05*bump(.13, 45)*smooth(body*6.)
    skin(mesh, top, long+.5, rng, .062, tone=(.500, .365, .165))
    stalks(mesh, top, long+.4, rng, 3600, (.08, .42), up=.07, where=lambda x, y: top(x, y) > -.02)
    stalks(mesh, lambda x, y: 0.*np.asarray(x, float), long+1.3, rng, 900, (.05, .34), up=.012, where=lambda x, y: top(x, y) < .02)
    return wares.righted(mesh)


def grain(rng, wide=.95, high=.46):
    """Clean corn in a heap as it ran off the shovel."""
    mesh, seed = kit.Mesh(), rng.uniform(0., 90.)

    def top(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        p = np.stack([x.ravel()+seed, y.ravel(), 0.*x.ravel()], 1)
        r = np.hypot(x, 1.12*y)/wide*(1.+.16*(noise(p, .6, 51)-.5)).reshape(x.shape)
        return high*(np.sqrt((1.-r)**2+.006)*np.sign(1.-r)*.5+.5*(1.-r))+.014*(noise(p, .16, 52)-.5).reshape(x.shape)
    skin(mesh, top, wide+.35, rng, .035, 'gravel', GRAIN*1.25)
    # Single grains lie round it and on it.
    k = 900
    a, r = rng.uniform(0., TAU, k), (wide+.45)*np.sqrt(rng.random(k))
    x, y = r*np.cos(a), r*np.sin(a)
    turn = rng.uniform(0., TAU, k)
    axes = np.stack([np.stack([np.cos(turn), np.sin(turn), 0.*turn], 1), np.stack([-np.sin(turn), np.cos(turn), 0.*turn], 1), np.tile(UP, (k, 1))], 2)
    kit.boxes(mesh, np.column_stack([x, y, np.maximum(top(x, y), 0.)+.0015]), np.tile([.0034, .0017, .0016], (k, 1)), GRAIN*np.exp(rng.normal(0., .16, (k, 1)))*1.35, rng, axes, .0009, 'plain', .7)
    return mesh


def fork(rng, long=1.95, prongs=4):
    """A wooden fork for straw: prongs let into a cross piece. It lies along y with them at the far end."""
    mesh = kit.Mesh()
    tone = kit.paint(POLE, rng, 1, .10, .03)[0]
    made.leg(mesh, [0., -.02, 0.], [rng.normal(0., .012), long-.46, .018], .0165, tone, rng, swell=.05, tip=.92, around=12)
    made.leg(mesh, [-.17, long-.46, .018], [.17, long-.46, .018], .020, tone*.9, rng, swell=.10, tip=1., around=12)
    for k in range(prongs):
        x = -.145+.29*k/(prongs-1)
        t = np.linspace(0., 1., 7)
        path = np.stack([x*(1.+.22*t), long-.47+.47*t, .018+.085*np.sin(np.pi*.62*t)], 1)
        made.tube(mesh, path, np.linspace(.0115, .0045, 7), tone*np.exp(rng.normal(0., .06)), 'timber', 9, .7)
    return mesh


def shovel(rng, long=1.62):
    """A shovel cut from one board, with which the corn is thrown into the wind. Along y too."""
    mesh = kit.Mesh()
    tone = kit.paint(POLE*1.08, rng, 1, .10, .03)[0]
    made.leg(mesh, [0., 0., .012], [.006, long-.42, .016], .0165, tone, rng, swell=.04, tip=1.06, around=12)
    n, m = 15, 11
    u, v = np.meshgrid(np.linspace(0., 1., n), np.linspace(-1., 1., m), indexing='ij')
    half = .125*np.minimum(1., (.16+3.2*u))**.5*(1.-.10*u**4)
    x, y = v*half, long-.46+.46*u
    z = .016+.030*v**2*np.minimum(1., 4.*u)+.018*u**2
    for lift, flip in ((.006, 1.), (-.006, -1.)):
        p = np.stack([x, y, z+lift], -1)
        q = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))*-1.
        f = made.grid(n, m)
        w = p.reshape(-1, 3)
        up = np.cross(w[f[40, 1]]-w[f[40, 0]], w[f[40, 2]]-w[f[40, 0]])[2]*flip
        mesh.add(p, np.where(q[..., 2:]*flip < 0., -q, q), np.stack([x, y], -1)+rng.uniform(0., 3., 2), tone*np.exp(.2*(noise(w*9., 1., 7)-.5))[:, None], 'timber', f if up > 0. else f[:, ::-1], .72)
    return mesh


def board(rng, long=1.62, wide=.98):
    """The board that is drawn over the corn: three planks that bend up in front, two bars
    across them, and rows of sharp stones let into the side that lies on the ground. It is
    stood on its end: x is its width, z its length, and the stones look towards -y."""
    mesh = kit.Mesh()
    tone = np.array([.205, .165, .118])
    bend = lambda z: .26*np.maximum(z/long-.72, 0.)**1.6/.28**1.6
    for k in range(3):
        x0, x1 = (-.5+k/3.)*wide+.003, (-.5+(k+1)/3.)*wide-.003
        n, m = 30, 7
        z, x = np.meshgrid(np.linspace(0., long*(1.-.02*rng.random()), n), np.linspace(x0, x1, m), indexing='ij')
        own = kit.paint(tone, rng, 1, .12, .03)[0]
        for side in (-1., 1.):
            y = bend(z)+side*.024
            p = np.stack([x, y, z], -1)+rng.normal(0., .0008, (n, m, 1))*[0., 1., 0.]
            q = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1)))
            q = np.where(q[..., 1:2]*side < 0., -q, q)
            w = p.reshape(-1, 3)
            f = made.grid(n, m)
            f = f[:, ::-1] if np.cross(w[f[3, 1]]-w[f[3, 0]], w[f[3, 2]]-w[f[3, 0]])[1]*side < 0. else f
            mesh.add(p, q, np.stack([x, z], -1)+rng.uniform(0., 4., 2), own*np.exp(.35*(noise(w*[9., 9., 1.3], 1., 8)-.5))[:, None], 'timber', f, .82)
        edge = np.linspace(0., long*.985, n)
        for x in (x0, x1):
            p = np.stack([np.stack([0.*edge+x, bend(edge)+s*.024, edge], 1) for s in (-1., 1.)], 1)
            out = np.array([1. if x == x1 else -1., 0., 0.])
            f = made.grid(n, 2)
            w = p.reshape(-1, 3)
            f = f[:, ::-1] if np.cross(w[f[0, 1]]-w[f[0, 0]], w[f[0, 2]]-w[f[0, 0]])@out < 0. else f
            mesh.add(p, np.broadcast_to(out, p.shape), np.stack([np.repeat(edge, 2), np.tile([0., .05], n)], 1), own*.9, 'timber', f, .85)
    for z in (.34, 1.02):
        kit.beams(mesh, [[-.5*wide-.02, bend(z)+.058, z]], [[.5*wide+.02, bend(z)+.058, z]], .11, .062, kit.paint(tone*1.1, rng, 1, .1, .02), rng, up=(0., 1., 0.), cuts=6, edge=.008, hewn=.003, checks=2.)
    # the stones, a finger long, in rows that do not stand behind each other
    at = []
    for r, z in enumerate(np.arange(.12, long*.80, .082)):
        for x in np.arange(-.44*wide+.04*(r % 2), .45*wide, .088):
            at.append((x+rng.normal(0., .006), bend(z)-.030, z+rng.normal(0., .006)))
    at = np.array(at)
    k = len(at)
    lean = rng.normal(0., .10, k)
    axes = np.stack([np.stack([np.cos(lean), 0.*lean, np.sin(lean)], 1), np.tile([0., 1., 0.], (k, 1)), np.stack([-np.sin(lean), 0.*lean, np.cos(lean)], 1)], 2)
    half = np.stack([rng.uniform(.0035, .0060, k), rng.uniform(.013, .019, k), rng.uniform(.017, .027, k)], 1)
    kinds = np.array([(.40, .37, .33), (.27, .22, .18), (.52, .49, .44), (.33, .24, .16)])
    kit.boxes(mesh, at, half, kinds[rng.integers(4, size=k)]*np.exp(rng.normal(0., .1, (k, 1))), rng, axes, .0032, 'plain', .45)
    return mesh


def stuck(make, lean, deep=.30):
    """A fork that was thrust into the straw with its prongs down: what it was laid along y
    stands up, and leans. Its far end comes to lie so deep below nought."""
    mesh = make
    v, _ = mesh.arrays()
    v = v.copy()
    y, z = v[:, 1].copy(), v[:, 2].copy()
    long = float(y.max())
    v[:, 1], v[:, 2] = -z, long-deep-y
    n = v[:, 3:6].copy()
    v[:, 4], v[:, 5] = -n[:, 2], -n[:, 1]
    # and is turned, not mirrored
    v[:, 0], v[:, 3] = -v[:, 0], -n[:, 0]
    c, s = np.cos(lean), np.sin(lean)
    for a in (0, 3):
        y, z = v[:, a+1].copy(), v[:, a+2].copy()
        v[:, a+1], v[:, a+2] = c*y-s*z, s*y+c*z
    mesh.parts[0] = v.astype('f4')
    return mesh


__all__ = ['spread', 'straw', 'grain', 'fork', 'shovel', 'board', 'stuck']
