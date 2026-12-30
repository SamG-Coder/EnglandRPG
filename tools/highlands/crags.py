"""The bare rock at Strone: red sandstone and conglomerate that breaks along its
beds and upright joints. It stands out of the earth where it is too steep for
soil, washed clean and crusted white at the water, with moss and grass on its
ledges."""
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
from path import dice  # noqa: E402
from quick import blots, noise  # noqa: E402
from weather import smooth  # noqa: E402

# Metres to a side of the cubes it is cut from, where one can come close and
# elsewhere, and metres to a side of a piece.
FINE, CELL, CHUNK = .07, .20, 7.
# where one can: middle and reach
CLOSE = ((24., -37.), 24.), ((-12., 88.), 26.), ((-48., 14.), 15.), ((8., -28.), 12.)
# The way the rock splits: along its beds, which dip to the loch, and along two
# sets of joints that stand upright.
BED, ONE = np.array([.34, -.20, .92]), np.array([.80, .60, -.10])
# how large the blocks are, how far they stand out and how soft their edges have become
BLOCKS = ((np.array([2.4, 1.6, 2.9]), .74, .075, 911), (np.array([.95, .62, .50]), .28, .10, 912), (np.array([.36, .26, .18]), .11, .13, 913))
OUT, IN = 1.70, -1.35                     # so far from the smooth land it can stand out and go in


def frame():
    a = BED/np.linalg.norm(BED)
    b = ONE-(ONE@a)*a
    b /= np.linalg.norm(b)
    return np.stack([b, np.cross(a, b), a])


def split(p, size, soft, seed):
    """How far the blocks of one size stand out at some points, from about -1 to 1,
    and how near the next crack is, in shares of a block. There is a block to each
    cell of a net that lies along the beds. Its numbers come from its place, so
    that two pieces of the rock agree."""
    q = p@frame().T/size
    cell = np.floor(q).astype('i8')
    lo = cell.min(0)-1
    shape = cell.max(0)-lo+2
    on = np.zeros(shape, bool)
    on[tuple((cell-lo).T)] = True
    at = np.argwhere(ndimage.binary_dilation(on, np.ones((3, 3, 3), bool)))+lo
    r = np.stack([dice(at[:, 0]*7919+at[:, 2]*104729, at[:, 1], seed+k) for k in range(7)], 1)
    points = at+.5+.88*(r[:, :3]-.5)
    lift, lean = 2.*r[:, 3]-1., 1.1*(r[:, 4:7]-.5)
    far, k = cKDTree(points).query(q, k=3)
    w = np.exp(-(far-far[:, :1])/soft)
    d = lift[k]+((q[:, None]-points[k])*lean[k]).sum(2)
    return np.clip((w*d).sum(1)/w.sum(1), -1.4, 1.4), far[:, 1]-far[:, 0]


def bare(rock, x, y, z, steep):
    """How bare the rock is at a place, from nought to one."""
    p = np.stack([x, y, 0.*x], 1)
    loose = .80*(blots(p, 9.5, 921)-.5)+.40*(blots(p, 3.4, 922)-.5)+.16*(noise(p, .7, 923)-.5)
    # waves have washed the foot of the cliffs, higher up more holds on
    washed = .42*smooth((7.5-z)/4.)*smooth((z+.8)/.8)*smooth((x+52.)/14.)
    return smooth((steep-.88+loose+washed)/.24)


def carved(rock, p):
    """How far a point is from the surface of the rock, less than nought within it,
    and how near a crack."""
    x, y = p[:, 0], p[:, 1]
    z, steep, inside = (rock.at(k, x, y) for k in ('z', 'steep', 'inside'))
    flat = 1./np.sqrt(1.+steep*steep)
    show = bare(rock, x, y, z, steep)*smooth((-inside-.8)/.9)
    warp = np.stack([noise(p, 1.3, 931+k)-.5 for k in range(3)], 1)*.42+np.stack([noise(p, .34, 941+k)-.5 for k in range(3)], 1)*.13
    out, crack = np.zeros(len(p)), np.ones(len(p))
    for size, much, soft, seed in BLOCKS:
        d, gap = split(p+warp, size, soft, seed)
        gap = smooth(gap/(.16 if much > .2 else .13))
        out += much*(.62*d-.34*(1.-gap))
        crack = np.minimum(crack, gap+(0. if much > .2 else .45))
    # Weather has eaten into the faces: hollows, small ledges along the beds, and grain.
    q = p@frame().T
    ledge = .6*noise(q*[.16, .16, 1.], .21, 953)+.4*noise(q*[.22, .22, 1.], .085, 954)
    out += .20*(noise(p, .70, 951)-.5)+.12*(noise(p, .27, 952)-.5)+.055*(noise(p, .115, 955)-.5)+.15*(ledge-.5)
    return (p[:, 2]-z)*flat-(-.70+(.70+.16+out)*smooth(show*1.25)), crack


def piece(rock, lower, columns, zlo, zhi, cell):
    """The rock over a square of the map, cut out of cubes."""
    from skimage.measure import marching_cubes
    # A fine piece goes on a little under its neighbours, which may be coarser.
    more = 2 if cell < CELL else 0
    n = int(round(CHUNK/cell))+1+2*more
    m = int(np.ceil((zhi-zlo)/cell))+1
    lower = np.asarray(lower)-more*cell
    x, y = np.meshgrid(lower[0]+np.arange(n)*cell, lower[1]+np.arange(n)*cell, indexing='ij')
    z = rock.at('z', x.ravel(), y.ravel())
    steep = rock.at('steep', x.ravel(), y.ravel())
    flat = 1./np.sqrt(1.+steep*steep)
    high = zlo+np.arange(m)*cell
    far = (high[None]-z[:, None])*flat[:, None]                      # from the smooth land
    field = np.clip(far, -.5, .5)
    on = columns(x.ravel(), y.ravel())[:, None] & (far < OUT) & (far > IN)
    i, k = np.where(on)
    if len(i):
        p = np.stack([x.ravel()[i], y.ravel()[i], high[k]], 1)
        field[i, k] = carved(rock, p)[0]
    field = field.reshape(n, n, m)
    if not (field.min() < 0. < field.max()):
        return None
    v, f, _, _ = marching_cubes(field, 0., spacing=(cell, )*3, gradient_direction='ascent')
    return v+[lower[0], lower[1], zlo], f


def sheet(land):
    """All of it as one mesh."""
    rock = land.rock
    lo, hi = rock.LOWER+2., rock.UPPER-2.
    # where there is any, on a coarse net
    n = np.round((hi-lo)/.5).astype(int)
    x, y = (v.ravel() for v in np.meshgrid(*(a+(np.arange(k)+.5)*.5 for a, k in zip(lo, n)), indexing='ij'))
    z, steep, inside = (rock.at(k, x, y) for k in ('z', 'steep', 'inside'))
    on = (bare(rock, x, y, z, steep) > .02) & (inside < -.7) & (rock.at('share', x, y) > .6) & (z > -1.1)
    on = ndimage.binary_dilation(on.reshape(n), np.ones((3, 3), bool))

    def columns(a, b):
        i, j = np.floor((a-lo[0])/.5).astype(int), np.floor((b-lo[1])/.5).astype(int)
        good = (i >= 0) & (i < n[0]) & (j >= 0) & (j < n[1])
        return good & on[np.clip(i, 0, n[0]-1), np.clip(j, 0, n[1]-1)]
    jobs = []
    step = int(round(CHUNK/CELL))*CELL
    for a in np.arange(lo[0], hi[0], step):
        for b in np.arange(lo[1], hi[1], step):
            own = (x >= a-.6) & (x < a+step+.6) & (y >= b-.6) & (y < b+step+.6) & on.ravel()
            if own.any():
                foot = -5.+np.floor((z[own].min()-2.2+5.)/CELL)*CELL
                close = any(np.hypot(a+.5*step-q[0], b+.5*step-q[1]) < reach for q, reach in CLOSE)
                jobs.append(((a, b), foot, float(z[own].max())+3.2, FINE if close else CELL))
    with ThreadPoolExecutor(4) as pool:
        made = [q for q in pool.map(lambda job: piece(rock, job[0], columns, *job[1:]), jobs) if q is not None]
    count = np.cumsum([0]+[len(v) for v, _ in made])
    v, f = np.concatenate([q for q, _ in made]), np.concatenate([q+k for (_, q), k in zip(made, count)])
    # the pieces have the points of their edges in common
    _, first, back = np.unique(np.round(v*4000.).astype('i8'), axis=0, return_index=True, return_inverse=True)
    v, f = v[first], back.ravel()[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    # what lies deep in the earth is left out
    deep = (v[:, 2]-rock.at('z', v[:, 0], v[:, 1]))/np.sqrt(1.+rock.at('steep', v[:, 0], v[:, 1])**2)
    f = f[(deep[f] > -.34).any(1) & columns(*v[f].mean(1)[:, :2].T)]
    side = np.cross(v[f[:, 1]]-v[f[:, 0]], v[f[:, 2]]-v[f[:, 0]])
    turned = np.zeros_like(v)
    for k in range(3):
        np.add.at(turned, f[:, k], side)
    turned = kit.unit(turned)
    # The map is laid on each side from where that side looks.
    # A few turns of smoothing first, or every other triangle would have its own.
    broad = turned
    for _ in range(4):
        mean = broad[f].mean(1)
        broad = np.zeros_like(v)
        for k in range(3):
            np.add.at(broad, f[:, k], mean)
        broad = kit.unit(broad)
    axis = abs(broad[f].mean(1)).argmax(1)
    key, f = np.unique((f*3+axis[:, None]).ravel(), return_inverse=True)
    v, turned, axis = v[key//3], turned[key//3], key % 3
    uv = np.take_along_axis(v, np.array([[1, 2], [0, 2], [0, 1]])[axis], 1)
    order = np.lexsort((v[:, 1]//6., v[:, 0]//6.))
    crack = np.empty(len(v))
    for own in np.array_split(order, max(1, len(v)//60000)):
        crack[own] = carved(rock, v[own])[1]
    # grain that the cubes are too large for
    e = .02
    grain_ = np.stack([noise(v+e*np.eye(3)[k], .075, 981)-noise(v-e*np.eye(3)[k], .075, 981) for k in range(3)], 1)/(2.*e)*.016
    normal = kit.unit(turned-grain_+(grain_*turned).sum(1, keepdims=True)*turned)
    mesh = kit.Mesh()
    mesh.add(v, normal, uv, coat(v, turned, crack), 'crag', f.reshape(-1, 3), .9)
    print('rock', len(v), 'corners', flush=True)
    return mesh


def coat(v, n, crack):
    """Its colours: buff to red from bed to bed, grey where it has stood in the
    weather, crusts, lichen, moss, and dark where the waves keep it wet."""
    q = v@frame().T
    bed = np.stack([q[:, 0]*.06, q[:, 1]*.06, q[:, 2]], 1)
    layer = .6*noise(bed, .85, 961)+.4*noise(bed, .27, 962)
    red, buff, plum = np.array([.255, .158, .118]), np.array([.330, .268, .212]), np.array([.176, .140, .128])
    a, b = smooth((layer-.30)/.35)[:, None], smooth((layer-.62)/.2)[:, None]
    tone = plum+(red-plum)*a
    tone = tone+(buff-tone)*b
    grey = smooth((.55*blots(v, 2.4, 963)+.45*noise(v, .5, 964)-.40)/.22)[:, None]
    tone += (np.array([.196, .180, .162])-tone)*(.60*grey)
    tone *= np.exp(.55*(noise(v, .21, 965)-.5)+.45*(noise(v, .07, 966)-.5))[:, None]
    # white crusts above the waves, and small ones everywhere
    high = v[:, 2]
    crust = smooth((.5*noise(v, .55, 967)+.5*noise(v, .16, 968)-.66+.24*smooth((3.4-high)/1.8)*smooth((high-.5)/.6))/.12)[:, None]
    tone += (np.array([.430, .405, .365])-tone)*(.48*crust)
    spot = smooth((noise(v, .10, 969)-.80)/.06)[:, None]*smooth((noise(v, 1.4, 970)-.45)/.2)[:, None]
    tone += (np.array([.42, .31, .10])-tone)*(.5*spot)
    # Water runs down the same joints again and again.
    run = np.column_stack([v[:, 0], v[:, 1], .10*v[:, 2]])
    tone *= (1.-.42*smooth((noise(run, .42, 971)-.60)/.12)*(1.-.7*crust[:, 0]))[:, None]
    tone *= (.42+.58*crack)[:, None]
    moss = smooth((n[:, 2]-.42+.9*(noise(v, .5, 972)-.5)+.6*(noise(v, .13, 973)-.5))/.35)*smooth((high-1.6)/1.5)*(.4+.6*(1.-crack))
    moss = np.maximum(moss, .8*smooth((.62-crack)/.3)*smooth((high-2.)/2.)*smooth((noise(v, .8, 974)-.35)/.3))[:, None]
    tone += (np.array([.066, .078, .026])*np.exp(.9*(noise(v, .05, 975)-.5))[:, None]-tone)*(.88*moss)
    wet = smooth((.62+.35*(noise(v, .6, 976)-.5)-high)/.35)[:, None]
    tone *= 1.-.62*wet
    return np.clip(tone, .012, .85)
