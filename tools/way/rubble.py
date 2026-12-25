"""What lies loose on the ground of the road and what breaks its edges: chalk
in pieces, the rock where a bank is cut into it, stones of the stream, roots, and
the heather of the moor."""

import functools
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import ConvexHull

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import chalk  # noqa: E402, F401  the look of broken chalk
import kit  # noqa: E402
import path  # noqa: E402
import turf  # noqa: E402, F401  leaves without a map
import way  # noqa: E402
import wood  # noqa: E402
from path import BRIDGE, GAP, SPLASH  # noqa: E402
from weather import noise, smooth  # noqa: E402

# weathered chalk, chalk with earth on it, fresh chalk, and grey flint
CHALK = np.array([[.500, .485, .435], [.360, .325, .255], [.615, .600, .550], [.165, .160, .152]])
# stones of the clay and the sand further down: sandstone, quartz, ironstone
FIELD = np.array([[.30, .245, .175], [.24, .205, .16], [.42, .375, .30], [.19, .115, .072]])
# what water, slime and time make of white chalk
STAINED = np.array([.72, .70, .60])
# how many stones to step on lie in the stream, and how far left of the road
STEPS, STEPS_AT = 8, 2.05
# the steepest ground on which a loose stone stays, about 25 degrees
LEVEL = .46


def lay_stone(mesh, p, tone, sunk, round_, at=(0., 0., 0.), welded=False):
    """A stone out of its corners, with flat faces whose edges have worn. sunk
    is how much of its height is in the earth."""
    hull = ConvexHull(p)
    f, out = hull.simplices, hull.equations[:, :3]
    turned = np.einsum('ij,ij->i', np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]]), out) < 0.
    f = np.where(turned[:, None], f[:, ::-1], f)
    corner = np.zeros_like(p)
    for k in range(3):
        np.add.at(corner, f[:, k], out)
    corner = kit.unit(corner)
    low, high = p[:, 2].min(), p[:, 2].max()
    # nobody sees what lies in the earth
    keep = p[f][:, :, 2].max(1) > low+.8*sunk*(high-low)
    f, out = f[keep], out[keep]
    shift = np.array([*at[:2], at[2]-low-sunk*(high-low)])
    dirty = (.72+.28*np.clip((p[:, 2]-low)/(high-low)*2.2-2.*sunk, 0., 1.))[:, None]
    if welded:
        # On a small one the faces share their corners.
        used, f = np.unique(f, return_inverse=True)
        v = p[used]
        mesh.add(v+shift, corner[used], v[:, :2]+.7*v[:, 2:]+at[0], tone*dirty[used], 'open-chalk', f.reshape(-1, 3), .92)
        return
    v = p[f]
    # the grain is laid on each face from its own side, so that it is not drawn out
    u = kit.unit(np.cross(out, np.where(abs(out[:, 2:]) < .9, [[0., 0., 1.]], [[1., 0., 0.]])))
    w = np.cross(out, u)
    chart = np.stack([(v*u[:, None]).sum(2), (v*w[:, None]).sum(2)], -1)+at[0]
    n = kit.unit(out[:, None]*(1.-round_)+corner[f]*round_)
    mesh.add(v+shift, n, chart, tone*dirty[f], 'open-chalk', np.arange(3*len(f)).reshape(-1, 3), .92)


def lump(rng, size, thick):
    """The corners of a blunt piece of broken chalk that lies on its broad side."""
    k = np.arange(11 if size < .02 else 15)
    z = 1.-2.*(k+.5)/len(k)
    a = 2.39996*k+rng.uniform(0., 6.)
    ball = np.stack([np.sqrt(1.-z*z)*np.cos(a), np.sqrt(1.-z*z)*np.sin(a), z], 1)
    # rather a box than a ball, with corners that are worn
    p = np.sign(ball)*abs(ball)**.62*rng.uniform(.80, 1.06, (len(k), 1))
    # broken off slanting on two sides
    for _ in range(2):
        cut = kit.unit(rng.normal(0., 1., 3)*[1., 1., .5])
        p -= np.maximum(p@cut-rng.uniform(.55, .9), 0.)[:, None]*cut
    p = p*np.array([1., rng.uniform(.62, .95), thick])*size
    t = rng.uniform(0., 2.*np.pi)
    p[:, :2] = p[:, :2]@np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    return p


def chips(rng, many, reach, small, large, few, heap, sunk, lean, dirt=.25, thin=.5, tones=CHALK):
    """Broken chalk as it comes to rest: blunt pieces that lie flat, half sunk in
    the crumbs, the many small ones between the larger. heap is how high they lie in
    the middle, dirt how many of them the earth has stained, thin how much fewer they
    become outwards."""
    mesh = kit.Mesh()
    for i in range(many):
        # half the length of a piece
        size = small*(large/small)**(rng.random()**few)
        r, a = reach*rng.random()**thin, rng.uniform(0., 2.*np.pi)
        p = lump(rng, size, rng.uniform(.38, .72))
        p[:, 2] += p[:, :2]@rng.normal(0., lean, 2)
        tone = tones[rng.choice(4, p=[.55-dirt, dirt, .435, .015])]*np.exp(rng.normal(0., .10))
        # What came down last lies on top, and it is not the smallest.
        rest = heap*(1.-(r/reach)**2)*rng.random()**1.6
        lay_stone(mesh, p, tone, rng.uniform(*sunk), .45, (r*np.cos(a), r*np.sin(a), rest), size < .024)
    return mesh


@functools.cache
def ball(cuts):
    """A round ball of even triangles, whose edges are halved so many times."""
    g = (1.+5.**.5)/2.
    v = kit.unit(np.array([[-1, g, 0], [1, g, 0], [-1, -g, 0], [1, -g, 0], [0, -1, g], [0, 1, g], [0, -1, -g], [0, 1, -g],
                           [g, 0, -1], [g, 0, 1], [-g, 0, -1], [-g, 0, 1]], float))
    f = np.array([[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
                  [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]])
    for _ in range(cuts):
        a, b, c = f.T
        edge = np.sort(np.concatenate([np.stack([a, b], 1), np.stack([b, c], 1), np.stack([c, a], 1)]), 1)
        edge, own = np.unique(edge, axis=0, return_inverse=True)
        ab, bc, ca = own.ravel().reshape(3, -1)+len(v)
        v = np.concatenate([v, kit.unit(v[edge].sum(1))])
        f = np.concatenate([np.stack(q, 1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
    return v, f


def pebble(rng, size, square=.80, cuts=2):
    """A stone that water has worn, its corners and its triangles. The smaller
    square, the more it still has of the block that it was."""
    v, f = ball(cuts)
    p = np.sign(v)*abs(v)**square
    p /= (abs(p)**(2./square)).sum(1, keepdims=True)**(square/2.)
    for wide, high in ((1.3, .13), (2.6, .05)):
        p = p*(1.+high*np.sin(wide*v@rng.normal(0., 1., 3)+rng.uniform(0., 6.)))[:, None]
    # Once it broke on one side, and that side is still flatter.
    side = kit.unit(rng.normal(0., 1., 3)*[1., 1., .6])
    out = p@side-rng.uniform(.55, .85)
    p = p-(.75*np.maximum(out, 0.))[:, None]*side
    t = rng.uniform(0., 2.*np.pi)
    p = p*size
    return p@np.array([[np.cos(t), np.sin(t), 0.], [-np.sin(t), np.cos(t), 0.], [0., 0., 1.]]), f


def lay_pebble(mesh, p, f, tone, sunk, at=(0., 0., 0.)):
    """A round stone, sunk so much of its height into the earth. Its light goes
    on over all its triangles, so that none shows as a flat face."""
    corner = np.zeros_like(p)
    out = np.cross(p[f[:, 1]]-p[f[:, 0]], p[f[:, 2]]-p[f[:, 0]])
    for k in range(3):
        np.add.at(corner, f[:, k], out)
    corner = kit.unit(corner)
    low, high = p[:, 2].min(), p[:, 2].max()
    # nobody sees what lies in the earth
    keep = p[f][:, :, 2].max(1) > low+.8*sunk*(high-low)
    f, axis = f[keep], abs(out[keep]).argmax(1)
    shift = np.array([*at[:2], at[2]-low-sunk*(high-low)])
    dirty = (.72+.28*np.clip((p[:, 2]-low)/(high-low)*2.2-2.*sunk, 0., 1.))[:, None]
    # The grain is laid on it from three sides, so that it is nowhere drawn out.
    for k in range(3):
        own = f[axis == k]
        if len(own):
            used, own = np.unique(own, return_inverse=True)
            mesh.add(p[used]+shift, corner[used], np.delete(p[used], k, 1)+[at[0], at[1]+.37*k], tone*dirty[used], 'open-chalk',
                     own.reshape(-1, 3), .92)


def rolled(rng):
    """Stones in and beside the stream, the size of a nut to that of a loaf."""
    mesh = kit.Mesh()
    for _ in range(rng.integers(16, 30)):
        size = .012*(9.**(rng.random()**2.))
        r, a = .46*np.sqrt(rng.random()), rng.uniform(0., 2.*np.pi)
        # What lies in water for long is stained, chalk too.
        tone = (CHALK[rng.integers(3)]*STAINED if rng.random() < .35 else FIELD[rng.integers(3)])*np.exp(rng.normal(-.1, .18))
        p, f = pebble(rng, size*np.array([1., rng.uniform(.65, .95), rng.uniform(.45, .75)]), cuts=1 if size < .022 else 2)
        lay_pebble(mesh, p, f, tone, rng.uniform(.28, .55), (r*np.cos(a), r*np.sin(a), 0.))
    return mesh


def ploughed(rng):
    """Stones of the clay and the sand, blunt but not round."""
    mesh = kit.Mesh()
    for _ in range(rng.integers(5, 14)):
        size = .008*(4.2**(rng.random()**2.1))
        r, a = .45*np.sqrt(rng.random()), rng.uniform(0., 2.*np.pi)
        tone = FIELD[rng.choice(4, p=[.44, .30, .12, .14])]*np.exp(rng.normal(0., .16))
        p, f = pebble(rng, size*np.array([1., rng.uniform(.6, .95), rng.uniform(.35, .6)]), .62, 1 if size < .014 else 2)
        p[:, 2] += p[:, :2]@rng.normal(0., .15, 2)
        lay_pebble(mesh, p, f, tone, rng.uniform(.3, .6), (r*np.cos(a), r*np.sin(a), 0.))
    return mesh


def step(rng):
    """A flat stone to step on, with its upper side at nought."""
    mesh = kit.Mesh()
    p, f = pebble(rng, np.array([.30, .23, .17])*rng.uniform(.88, 1.12, 3), .72, 3)
    # Feet have worn it flat, and it is as wide at the ground as anywhere.
    flat = .060+.05*p[:, 0]+.04*p[:, 1]
    p[:, 2] = flat-.016*np.logaddexp(0., (flat-p[:, 2])/.016)
    around = np.hypot(*(p[:, :2]/[.30, .23]).T)
    p[:, :2] *= np.where(p[:, 2] < 0., np.clip(1./np.maximum(around, .05), 1., 1.6), 1.)[:, None]**.7
    p[:, 2] -= p[:, 2].max()
    lay_pebble(mesh, p, f, FIELD[1]*rng.uniform(.9, 1.2), 0., (0., 0., p[:, 2].min()))
    return mesh


def fallen(rng):
    """A few stones side by side over which the stream falls, with their tops
    about nought. x runs along the water."""
    mesh = kit.Mesh()
    y = -.17
    while y < .17:
        size = rng.uniform(.040, .085)
        p, f = pebble(rng, np.array([rng.uniform(1., 1.4), 1., rng.uniform(.6, .85)])*size)
        p[:, 2] += p[:, :2]@rng.normal(0., .12, 2)
        tone = (CHALK[0] if rng.random() < .45 else FIELD[rng.integers(2)])*np.exp(rng.normal(-.45, .22))
        lay_pebble(mesh, p, f, tone*[.92, 1., .80], 0., (rng.normal(0., .035), y+size, -p[:, 2].max()+p[:, 2].min()+rng.uniform(-.035, .030)))
        y += size*rng.uniform(1.5, 1.95)
    return mesh


def froth(rng):
    """White water below a fall: bubbles close together, each half a ball."""
    mesh = kit.Mesh()
    a = np.linspace(0., 2.*np.pi, 6, endpoint=False)
    ring = np.stack([np.cos(a), np.sin(a), 0.*a], 1)
    dome = np.concatenate([ring, .72*ring+[0., 0., .62], [[0., 0., .92]]])
    i, j = np.arange(6), (np.arange(6)+1) % 6
    f = np.concatenate([np.stack([i, j, j+6], 1), np.stack([i, j+6, i+6], 1), np.stack([i+6, j+6, 0*i+12], 1)])
    n = 210
    size = .0016*(5.2**(rng.random(n)**2.2))
    x, y = .012+abs(rng.normal(0., .055, n))+.05*rng.random(n)**2, rng.uniform(-.15, .15, n)
    keep = noise(np.stack([x, y, 0.*x], 1)+rng.uniform(0., 90.), .045, 751) > .40
    for r, u, v in zip(size[keep], x[keep], y[keep]):
        p = dome*r*[1., 1., .8]+[u, v, -.0004]
        mesh.add(p, kit.unit(dome+[0., 0., .25]), p[:, :2], np.full((13, 3), .74), 'plain', f, .35)
    return mesh


def roots(rng):
    """Roots that hang out of the top of a bank, towards y, and go in again."""
    mesh = kit.Mesh()
    for _ in range(rng.integers(5, 10)):
        thick = .0025*(5.5**rng.random()**1.6)
        long = rng.uniform(.25, .60)*(1.+20.*thick)
        cuts = 7
        t = np.linspace(0., 1., cuts)
        x = rng.uniform(-.42, .42)+np.cumsum(rng.normal(0., .030, cuts))+rng.normal(0., .20)*t
        # out over the edge, then down close to the face, which falls away below
        y = -.10+long*(.16*np.sqrt(t)+.62*t)+np.cumsum(rng.normal(0., .008, cuts))
        z = .03+.05*np.sin(np.pi*np.minimum(1.6*t, 1.))-long*.78*t**1.25
        line = np.stack([x, y, z], 1)
        d = kit.unit(np.gradient(line, axis=0))
        side = kit.unit(np.cross(d, [0., 0., 1.]))
        up = np.cross(side, d)
        a = np.linspace(0., 2.*np.pi, 4, endpoint=False)
        n = np.cos(a)[None, :, None]*side[:, None]+np.sin(a)[None, :, None]*up[:, None]
        p = line[:, None]+n*(thick*(1.-.65*t))[:, None, None]
        i = np.arange(4)
        f = [q for r in range(cuts-1) for q in (np.stack([r*4+i, r*4+(i+1) % 4, r*4+4+(i+1) % 4], 1),
                                                np.stack([r*4+i, r*4+4+(i+1) % 4, r*4+4+i], 1))]
        tone = np.array([.155, .108, .066])*np.exp(rng.normal(0., .25))
        mesh.add(p.reshape(-1, 3), n.reshape(-1, 3), np.repeat(np.stack([x, t], 1), 4, 0), np.tile(tone, (4*cuts, 1)),
                 'ground', np.concatenate(f)[:, ::-1], .9)
    return mesh


def heather(rng):
    """Ling, a cushion as high as a knee of many thin twigs. By the end of
    September most of its bells have dried, and it is brown with a breath of
    purple."""
    mesh = kit.Mesh()
    lump = rng.uniform(0., 6., 2)

    def dome(r, a):
        return .30*(1.-(r/.36)**2.4)*(1.+.22*np.sin(2.*a+lump[0])+.13*np.sin(5.*a+lump[1])*r/.3)

    def blades(foot, top, wide, low, high, share):
        """Two crossed leaves for each twig, widest at a share of its length."""
        n = len(foot)
        turn = rng.uniform(0., np.pi, n)
        middle = foot+(top-foot)*share
        d = top-foot
        for t in (turn, turn+.5*np.pi):
            side = np.stack([np.cos(t), np.sin(t), 0.*t], 1)*wide
            p = np.stack([foot, middle-side, middle+side, top], 1)
            normal = kit.unit(np.stack([d[:, 0], d[:, 1], abs(d[:, 2])+.12], 1)+rng.normal(0., .10, (n, 3)))
            tone = np.stack([low, .5*(low+high), .5*(low+high), high], 1)
            f = np.array([[0, 1, 3], [0, 3, 2]])
            mesh.add(p.reshape(-1, 3), np.repeat(normal, 4, 0), p[:, :, [0, 2]].reshape(-1, 2), tone.reshape(-1, 3),
                     'blades', (f[None]+4*np.arange(n)[:, None, None]).reshape(-1, 3), .95, .12)

    n = int(rng.integers(380, 460))
    r, a = .34*np.sqrt(rng.random(n)), rng.uniform(0., 2.*np.pi, n)
    long = rng.uniform(.07, .14, n)
    out = np.stack([np.cos(a), np.sin(a), 0.*a], 1)
    top = out*r[:, None]+[0., 0., 1.]*(dome(r, a)*rng.uniform(.82, 1.12, n))[:, None]
    lean = kit.unit(out*(.9*r/.34)[:, None]+[0., 0., 1.]+rng.normal(0., .14, (n, 3)))
    dead = rng.random(n) < .12+.30*rng.random()
    bell = np.array([[.330, .200, .180], [.285, .195, .125], [.235, .170, .100], [.190, .180, .078]])[rng.integers(4, size=n)]
    bell = np.where(dead[:, None], [.260, .220, .165], bell)*np.exp(rng.normal(0., .20, (n, 1)))
    blades(top-lean*long[:, None], top, .0036, .42*bell+[.014, .015, .006], bell, .55)
    # the wood below, that shows at the rim
    k = 46
    r, a = .30*np.sqrt(rng.random(k)), rng.uniform(0., 2.*np.pi, k)
    out = np.stack([np.cos(a), np.sin(a), 0.*a], 1)
    wood_ = np.tile([.110, .080, .055], (k, 1))
    blades(out*(.3*r)[:, None]-[0., 0., .01], out*r[:, None]+[0., 0., .75]*dome(r, a)[:, None], .004, wood_, wood_, .3)
    return mesh


# how many forms there are of each, and what makes one
KINDS = {'Chalk spill': (8, lambda rng: chips(rng, 46, .36, .0045, .025, 2.2, 0., (.42, .62), .08, .30, .85)),
         'Track chalk': (10, lambda rng: chips(rng, 90, .36, .0035, .017, 2.4, 0., (.45, .80), .07, .34)),
         'Track grit': (8, lambda rng: chips(rng, 70, .36, .0028, .013, 2.6, 0., (.45, .80), .07, .34, tones=FIELD*[[.95], [.8], [.72], [1.]])),
         'Field stones': (6, ploughed),
         'Rolled stones': (8, rolled), 'Stepping stone': (4, step), 'Brook stones': (8, fallen), 'Froth': (6, froth), 'Roots': (6, roots), 'Heather': (7, heather)}


def make(name):
    """The piece of that name, the same in every scene."""
    kind, k = name[:-3], int(name[-2:])
    return KINDS[kind][1](np.random.default_rng([1368, 77, sum(map(ord, kind)), k]))


@functools.cache
def singles(name):
    """The single stones of a piece: the middle of each and how high it is. The
    ground it was made for lies at nought."""
    v, f = make(name).arrays()
    p, same = np.unique(v[:, :3].round(5), axis=0, return_inverse=True)
    f = same.ravel()[f]
    ends = f[:, :2].ravel(), f[:, 1:].ravel()
    count, own = connected_components(coo_matrix((np.ones(2*len(f)), ends), (len(p), len(p))), False)
    many = np.bincount(own, minlength=count)
    middle = np.stack([np.bincount(own, p[:, k], count)/many for k in range(2)], 1)
    return middle, ndimage.maximum(p[:, 2], own, np.arange(count))


def sunk(land, name, rows):
    """Lower each piece until none of its stones hangs over a hollow. Where that
    would be too much it does not lie well, and goes."""
    middle, high = singles(name)
    middle = middle[high > .008]
    c, s = np.cos(rows[:, 3:4]), np.sin(rows[:, 3:4])
    x, y = (rows[:, 4:5]*v for v in (c*middle[:, 0]-s*middle[:, 1], s*middle[:, 0]+c*middle[:, 1]))
    ground = land.height(rows[:, :1]+x, rows[:, 1:2]+y)
    gap = np.max(rows[:, 2:3]+rows[:, 5:6]*x+rows[:, 6:7]*y-ground, 1)+.006
    rows = rows.copy()
    rows[:, 2] -= np.maximum(gap, 0.)
    return rows[gap < .075]


def lie(land, stretch=(0., 1e9), widest=22.):
    """Where they lie: name, place, turn, scale and slope of each."""
    found = {}

    def lay(kind, on, x, y, z, i, j, salt, low, high, tilt, turn=None, lift=0.):
        count = KINDS[kind][0]
        which = (wood.dice(i, j, salt)*count).astype(int)
        scale = low+(high-low)*wood.dice(i, j, salt+1)
        turn = 2.*np.pi*wood.dice(i, j, salt+2) if turn is None else turn
        rows = np.stack([x, y, z+lift, turn, scale, *tilt], 1)
        for k in range(count):
            if (q := on & (which == k)).any():
                found.setdefault(f'{kind} {k+1:02}', []).append(rows[q])

    for cell, near, far, salt in ((.46, 0., 9., 401), (.80, 9., widest, 431)):
        x, y, d, s, i, j = wood.squares(cell, near, far, salt, stretch, .5, land)
        look = land.form(x, y)
        dx, dy = land.slope(x, y, .22)
        fall = np.hypot(dx, dy)
        tone, share, _, kind = land.cover(x, y, fall, look)
        z = look['z']
        p = np.stack([x, y, 0.*x], 1)
        patch, chalk, trees = noise(p, 1.5, 441), land.chalky(x, s), land.wooded(x, y)
        bare = np.where(kind == 0, 1.-share, .75*(kind == 2)*(look['bare'] > .3))
        dry = (look['pond'] > 1.1) & (look.get('floor', 0.*x) < .5) & (look['stone'] < .3) & (abs(s-BRIDGE) > 15.)
        r = wood.dice(i, j, salt+2)
        flat = [np.clip(v, -1.1, 1.1) for v in (dx, dy)]

        # Crushed chalk lies on all the bare rock of the road. The wheels push it
        # aside, so most of it lies along them and little in them.
        aside = np.exp(-((look['rut']-.28)/.20)**2)
        off = smooth((.55-look['turf'])/.25)*(fall < .9)*(1.-look['scar'])*(1.-.6*trees)
        want = chalk*off*np.clip(smooth((patch-.18)/.30)*(.62+.45*aside), 0., 1.)
        lay('Track chalk', dry & (r < want), x, y, z, i, j, salt+4, .75, 1.30, flat)
        # a little on the turf beside it, where a wheel has thrown it
        lay('Track chalk', dry & (r > .996) & (look['free'] < 1.) & (look['turf'] > .8) & (chalk > .5), x, y, z, i, j,
            salt+10, .5, .8, flat)
        # On the clay it is small gravel, the most of it between the wheels.
        want = (1.-chalk)*bare*(fall < .75)*(look['free'] < .1)*np.clip(.18+.75*smooth((patch-.30)/.35)-.35*look['rut'], 0., 1.)
        lay('Track grit', dry & (r < .8*want), x, y, z, i, j, salt+16, .75, 1.3, flat)
        stony = (1.-chalk)*bare*(fall < .75)*smooth((patch-.36)/.25)*(look['free'] < 3.)
        # There are more of them by the ford.
        stony = np.maximum(stony, 1.3*bare*(1.-look['rut'])*smooth((19.-abs(s-SPLASH))/6.)*(abs(d) < 7.))
        lay('Field stones', dry & (fall < LEVEL) & (r < .34*stony*(1.-look.get('gravel', 0.*s))), x, y, z, i, j, salt+13, .8, 1.3, flat)

        down = np.arctan2(dx, -dy)
        # Rolled stones in the bed of the stream, most where the road goes
        # through it, and on the shoals of the river.
        b, run = land.stream.near(x, y)
        b = abs(b-land.running(run, 'bend')[0])
        reach = .75+1.5*smooth((7.-land.crossed(x, y))/3.5)
        want = .85*smooth((reach-b)/.7)*(1.-.6*look['rut'])
        want = np.maximum(want, .55*look.get('gravel', 0.*s)*(abs(look['river']) > 11.))
        # On a steep bank none would stay.
        lay('Rolled stones', (r < want) & (look['pond'] > 1.1) & (fall < LEVEL), x, y, z, i, j, salt+28, .75, 1.25, flat)

        # Roots come out below the turf of the steep banks near trees and hedges.
        top = smooth((fall-.42)/.2)*smooth((look['under']-.02)/.05)*smooth((.55-look['under'])/.15)*np.maximum(np.maximum(smooth((trees-.05)/.3), wood.lane(s)), .3*(s < SPLASH))
        r = wood.dice(i, j, salt+3)
        # They hang free only where the side is bare and steep. Turf covers them.
        top *= smooth((fall-.85)/.2)*smooth((.6-look['turf'])/.3)
        lay('Roots', r < .42*top, x, y, z, i, j, salt+25, .7, 1.3, [0.*x, 0.*x], down)
    # A loose handful of lumps at the foot of each scar.
    rows = path.scars()
    rows = rows[(rows[:, 0] > stretch[0]) & (rows[:, 0] < stretch[1])]
    for k, (s0, hand, *_) in enumerate(rows):
        far = np.arange(.5, 6., .04)
        p, d = way.ROAD.at(np.full(len(far), s0))
        x, y = p[:, 0]-hand*far*d[:, 1], p[:, 1]+hand*far*d[:, 0]
        look = land.form(x, y)
        open_ = look['scar'] > .5
        if open_.any():
            at = [max(int(open_.argmax())-3, 0)]
            i, j = np.array([int(s0*20.)]), np.array([k])
            tilt = [np.clip(v, -1., 1.) for v in land.slope(x[at], y[at], .15)]
            lay('Chalk spill', np.array([True]), x[at], y[at], look['z'][at], i, j, 484, .85, 1.15, tilt, lift=-.003)
    # Stones to step on, beside the wheels, for those who go on foot.
    if stretch[0] < SPLASH < stretch[1]:
        k = np.arange(STEPS)
        at = SPLASH+.62*(k-.5*(STEPS-1))
        p, d = way.ROAD.at(at)
        off = STEPS_AT+.24*(wood.dice(k, 0*k, 471)-.5)
        x, y = p[:, 0]-off*d[:, 1], p[:, 1]+off*d[:, 0]
        level = np.interp(land.stream.near(x, y)[1], land.stream.metres, land.brook)
        top = np.maximum(level+.055+.03*wood.dice(k, 0*k, 472), land.height(x, y)+.03)
        lay('Stepping stone', k >= 0, x, y, top, k, 0*k, 473, .85, 1.15, [0.*x, 0.*x])

    # The rows of stones over which it falls, near enough to the road to be seen.
    falls = land.falls['rows']
    falls = falls[(abs(falls-land.cross) < 42.)]
    if len(falls) and stretch[0] < SPLASH < stretch[1]:
        above, = land.running(falls-.12, 'level')
        below, half, bend, skew = land.running(falls+.14, 'level', 'half', 'bend', 'skew')
        for k in range(-3, 4):
            off = .27*k
            on = abs(off) < half+.16
            i, j = np.rint(falls*20.).astype(int), 0*falls.astype(int)+k
            p, d = land.stream.at(falls-skew*off)
            turn = np.arctan2(d[:, 1], d[:, 0])+np.arctan(skew)
            x, y = p[:, 0]-(off+bend)*d[:, 1], p[:, 1]+(off+bend)*d[:, 0]
            lay('Brook stones', on, x, y, above-.012+.03*(wood.dice(i, j, 491)-.5), i, j, 492, .8, 1.25, [0.*x, 0.*x],
                turn+.5*(wood.dice(i, j, 495)-.5))
            x, y = x+.10*d[:, 0], y+.10*d[:, 1]
            lay('Froth', (abs(off) < half-.05) & (above-below > .05) & (wood.dice(i, j, 496) < .8), x, y, below+.004, i, j,
                497, .8, 1.3, [0.*x, 0.*x], turn+.4*(wood.dice(i, j, 499)-.5))
    # Heather has the moor, but for the wheel lines and the stands of bracken.
    x, y, d, s, i, j = wood.squares(.62, 0., 46., 461, stretch, .5, land)
    heath = land.heath(x, y)
    some = np.where(heath > .3)[0]
    x, y, d, i, j, heath = (v[some] for v in (x, y, d, i, j, heath))
    look, p = land.form(x, y), np.stack([x, y, 0.*x], 1)
    want = smooth((heath-.3)/.3)*(1.-.9*smooth(wood.stand(x, y)/.1))
    want *= smooth((noise(p, 4.6, 462)-.33)/.15)*smooth((look['free']-.25)/.7)*(1.-.5*smooth((abs(d)-26.)/14.))
    lay('Heather', (wood.dice(i, j, 463) < .9*want) & (look['wet'] < .5) & (look['pond'] > 1.2), x, y, look['z'], i, j,
        464, .65, 1.3, land.slope(x, y, .3))
    out = {name: np.concatenate(rows) for name, rows in found.items()}
    return {name: sunk(land, name, rows) if name[:-3] in ('Rolled stones', 'Field stones', 'Chalk spill') else rows
            for name, rows in out.items()}
