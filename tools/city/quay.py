"""What lies by the rivers: walls of stone and oak along the staiths, the posts
to which boats are tied, and the boats. docs/history/york.md

Goods came up the Ouse in keels, broad boats with one square sail, of planks that
lap over each other. Smaller boats of the same kind went on the Foss."""
import numpy as np

import kit
import stone
from kit import UP

OAK = np.array([.150, .118, .086])
TAR = np.array([.040, .034, .028])


def wall(rng, a, b, level, bed, thick=.75):
    """A quay from a to b with the water on its right. level is the
    ground behind it from end to end, bed how deep it goes."""
    m = kit.Mesh()
    a, b = np.asarray(a, float), np.asarray(b, float)
    long = float(np.linalg.norm(b-a))
    d = (b-a)/long
    out = np.array([d[1], -d[0]])
    top = lambda s: np.interp(s, np.linspace(0., long, len(level)), level)+.02
    face = np.append(a+out*thick, 0.)
    stone.wall(m, face, np.append(d, 0.), np.append(out, 0.), long, float(max(level))+.02, rng, start=bed, top=top,
               course=(.24, .40), block=(.4, 1.), cell=.4, foul=.3)
    for p, way in ((b, 1.), (a, -1.)):
        q = p+out*thick if way > 0. else p
        u = -out if way > 0. else out
        stone.wall(m, np.append(q, 0.), np.append(u, 0.), np.append(d*way, 0.), thick, float(top(long if way > 0. else 0.)), rng, start=bed,
                   course=(.24, .40), block=(.3, .7), cell=.4)
    # a kerb of long stones that lie across it
    s = 0.
    while s < long-.05:
        w = min(float(rng.uniform(.7, 1.3)), long-s)
        w = long-s if long-s-w < .3 else w
        z = float(top(s+.5*w))
        kit.boxes(m, [[*(a+d*(s+.5*w)+out*(.5*thick+.03)), z+.03]], [[.5*w-.006, .5*thick+.05, .10]],
                  stone.quarried(stone.LIME*.82, rng, 1), rng, np.stack([np.append(d, 0.), np.append(-out, 0.), UP], 1), .02, 'flagstone')
        s += w
    # fenders of oak, and posts to tie a boat to
    for s in np.arange(2.2, long-1., 4.6):
        p = np.append(a+d*s+out*(thick+.09), 0.)
        z = float(top(s))
        kit.beams(m, [p+UP*(bed+.3)], [p+UP*(z-.12)], .24, .2, OAK*rng.uniform(.6, .8), rng, cuts=6, edge=.02, up=np.append(d, 0.))
    for s in np.arange(4.5, long-2., 9.2):
        p = np.append(a+d*s-out*.45, 0.)
        z = float(top(s))
        kit.rods(m, [p+UP*(z-.3)], [p+UP*(z+.78)], .13, OAK*.8, 'timber', 12, .85, .92, rng)
    return m


def furled(m, a, b, rng, ties=9, thick=.155):
    """A sail rolled round its yard: folds that wind along it, drawn in where it
    is tied, and slack between."""
    kit.rods(m, [a-(b-a)*.035], [b+(b-a)*.03], .055, OAK*1.2, 'timber', 10, .85, .8, rng)
    n, k = 150, 26
    s, t = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 2.*np.pi, k+1), indexing='ij')
    tied = np.linspace(.06, .94, ties)
    near = np.min(abs(s[..., None]-tied), -1)*np.linalg.norm(b-a)
    drawn = np.exp(-(near/.09)**2)
    # Three folds and some smaller ones, as the cloth happened to fall.
    turn = t+2.6*np.sin(5.*s+rng.uniform(0., 6.))
    fold = .5*np.sin(3.*turn)+.3*np.sin(5.*turn+11.*s+1.)+.2*np.sin(9.*turn-23.*s)
    r = thick*(.94+.1*np.sin(9.*s+rng.uniform(0., 6.)))*(1.-.30*drawn)*np.minimum(1., .45+6.*np.minimum(s, 1.-s))+.024*fold*(1.-.45*drawn)
    d = (b-a)/np.linalg.norm(b-a)
    side = np.cross(d, UP)
    side /= np.linalg.norm(side)
    up = np.cross(side, d)
    sag = .055*(1.-drawn)
    p = a+(b-a)*s[..., None]+(r*np.cos(t))[..., None]*side+(r*np.sin(t)-sag)[..., None]*up
    ds, dt = np.gradient(p, axis=0), np.gradient(p, axis=1)
    dt[:, 0] = dt[:, -1] = .5*(p[:, 1]-p[:, -2])
    out = np.cross(dt, ds)
    out /= np.maximum(np.linalg.norm(out, axis=-1, keepdims=True), 1e-9)
    out *= np.sign((out*(np.cos(t)[..., None]*side+np.sin(t)[..., None]*up)).sum(-1).mean())
    tone = np.array([.47, .41, .31])*(.9+.13*fold[..., None])*(1.-.12*drawn[..., None])
    i = np.arange((n-1)*(k+1)).reshape(n-1, k+1)[:, :-1].ravel()
    quad = np.concatenate([np.stack([i, i+1, i+k+2], 1), np.stack([i, i+k+2, i+k+1], 1)])
    q = p.reshape(-1, 3)
    if ((np.cross(q[quad[0, 1]]-q[quad[0, 0]], q[quad[0, 2]]-q[quad[0, 0]]))*out.reshape(-1, 3)[quad[0, 0]]).sum() < 0.:
        quad = quad[:, ::-1]
    uv = np.stack([t*thick, s*np.linalg.norm(b-a)], -1)
    m.add(q[None], out.reshape(1, -1, 3), uv.reshape(1, -1, 2), tone.reshape(1, -1, 3), 'linen', quad[None], .95)
    for x in tied:
        c = a+(b-a)*x
        kit.rods(m, [c-d*.016], [c+d*.016], thick*.76, [.20, .16, .10], 'linen', 14, .95)


def boat(rng, long=6., wide=1.9, deep=.72, planks=6, mast=0., load=False):
    """A boat of overlapping planks. x goes to its stem, and z = 0 is the water."""
    m = kit.Mesh()
    n = 22
    t = np.linspace(-1., 1., n)
    draught = .34*deep if not load else .5*deep
    # half its width at the rim, and how the rim and the keel rise to the ends
    rim = .5*wide*np.clip(1.-abs(t)**2.7, 0., 1.)**.62
    sheer = deep-draught+.42*deep*abs(t)**2.4
    keel = -draught+.55*deep*abs(t)**6
    x = .5*long*t+.05*long*t*abs(t)
    tone = kit.paint(OAK*(.85 if mast else 1.05), rng, planks, .12, .03)

    def at(k, lap=0.):
        """The line of the kth seam, from the keel up."""
        u = (k+lap)/planks
        y = rim*np.sin(.5*np.pi*min(u, 1.))**.62
        return np.stack([x, y, keel+(sheer-keel)*u**1.45], 1)
    for side in (1., -1.):
        flip = np.array([1., side, 1.])
        for k in range(planks):
            low, high = at(k), at(k+1, .10 if k < planks-1 else 0.)
            for off, inner in ((.012, False), (-.014, True)):
                p, q = low.copy(), high.copy()
                p[:, 1] += off+.012*(not inner)
                q[:, 1] += off
                p, q = p*flip, q*flip
                quad = np.stack([p[:-1], p[1:], q[1:], q[:-1]], 1)
                if (side > 0.) != inner:
                    quad = quad[:, ::-1]
                kit.flat(m, quad, tone[k]*(1. if not inner else 1.25)*(.55 if low[n//2, 2] < .06 and not inner else 1.),
                         'timber', .85)
        r = at(planks)*flip
        kit.beams(m, r[:-1], r[1:], .05, .07, OAK*.8, rng, cuts=2, edge=.008)
        # ribs
        for i in range(3, n-3, 2):
            u = np.linspace(.12, 1., 6)
            y = rim[i]*np.sin(.5*np.pi*u)**.62-.035
            q = np.stack([np.full(6, x[i]), y*side, keel[i]+(sheer[i]-keel[i])*u**1.45], 1)
            kit.beams(m, q[:-1], q[1:], .07, .05, OAK*.9, rng, cuts=2, edge=.008, up=np.array([1., 0., 0.]))
    for s in (-1., 1.):
        i = 0 if s < 0. else n-1
        kit.beams(m, [[x[i], 0., keel[i]-.05]], [[x[i]+s*.12, 0., sheer[i]+.22*deep]], .1, .12, OAK*.7, rng, cuts=4, edge=.015,
                  up=np.array([1., 0., 0.]))
    # a floor, and boards to sit on
    w = rim*np.sin(.5*np.pi*.34)**.62
    z = keel+(sheer-keel)*.34**1.45
    for a, b in ((4, n-5), ):
        for j in range(-3, 4):
            y = j*.13*wide/1.9
            on = np.flatnonzero(w[a:b] > abs(y)+.1)+a
            if len(on) > 3:
                kit.beams(m, [[x[on[0]], y, z[n//2]]], [[x[on[-1]], y, z[n//2]]], .12*wide/1.9, .025, kit.paint(OAK*1.1, rng, 1, .2)[0], rng,
                          cuts=4, edge=.004)
    for i in ((6, 11, 16) if not mast else (4, 17)):
        y = .93*rim[i]
        kit.beams(m, [[x[i], -y, sheer[i]-.16]], [[x[i], y, sheer[i]-.16]], .24, .04, OAK*1.05, rng, cuts=3, edge=.006)
    if mast:
        kit.rods(m, [[.06*long, 0., -.1]], [[.06*long, 0., mast]], .10, OAK*1.25, 'timber', 12, .8, .7, rng)
        # its yard is let down along the boat, with the sail rolled round it
        a, b = np.array([-.33*long, .28, sheer[n//2]+.55]), np.array([.36*long, .20, sheer[n//2]+.72])
        furled(m, a, b, rng)
        for s in (-1., 1.):
            kit.rods(m, [[.06*long, 0., mast-.2]], [[.0, s*.47*wide, sheer[n//2]]], .012, [.13, .11, .08], 'plain', 6, .9)
        kit.rods(m, [[.06*long, 0., mast-.2]], [[x[-1], 0., sheer[-1]+.1]], .012, [.13, .11, .08], 'plain', 6, .9)
    else:
        for s in (-1., 1.):
            kit.rods(m, [[-.3*long, s*.18, sheer[n//2]-.12]], [[.3*long, s*.3, sheer[n//2]-.08]], .022, OAK*1.2, 'timber', 8, .8, .8)
    return m


def field_gate(rng, wide=3.4, swung=0.):
    """A gate of five bars between two posts, swung open by so much of a turn in radians."""
    m = kit.Mesh()
    c, s = np.cos(swung), np.sin(swung)
    hung = lambda x, y, z: [-.5*wide+c*(x+.5*wide)-s*y, s*(x+.5*wide)+c*y, z]
    face = np.array([-s, c, 0.])
    for s in (-1., 1.):
        kit.beams(m, [[s*(.5*wide+.1), 0., -.6]], [[s*(.5*wide+.1), 0., 1.55]], .2, .2, OAK*.95, rng, cuts=5, edge=.02, up=np.array([0., 1., 0.]))
    for z in (.18, .42, .68, .95, 1.24):
        kit.beams(m, [hung(-.5*wide, 0., z)], [hung(.5*wide, 0., z+rng.normal(0., .01))], .035, .10, kit.paint(OAK*1.15, rng, 1, .1)[0], rng, cuts=5, edge=.006,
                  up=UP)
    for a, b in (((-.5*wide+.04, .12), (-.5*wide+.04, 1.36)), ((.5*wide-.04, .12), (.5*wide-.04, 1.34)), ((-.5*wide, .15), (.42*wide, 1.26))):
        kit.beams(m, [hung(a[0], .035, a[1])], [hung(b[0], .035, b[1])], .10, .035, OAK*1.1, rng, cuts=4, edge=.006, up=face)
    return m
