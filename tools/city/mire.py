"""Mud and running water of the streets: the bed of the runnels as one piece
from end to end, the engine's own water in it, and trodden mud with the marks
of hooves, shoes and wheels in which rain still stands.

Mud lies on the paving and thins out over it. No sheet of earth beneath has to
be cut for it, and the stones look out where it ends."""
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

import ground as land
import kit
import setts
import street
import water
from kit import unit
from weather import noise, smooth

WET = np.array([.070, .048, .030])
SLUDGE = np.array([.026, .017, .010])
# what a metre of it takes from the light: foul water, and that by the shambles
FOUL, BLOODY = (17., 23., 36.), (7., 60., 66.)
# metres between two rows of the bed, and where its columns lie
ROW = .20
COLUMNS = np.array([.0, .055, .11, .165, .22, .32, .48, .70, .84])
LIP = -.105                              # of the paving at a runnel, under the fields
# So far a bed goes on past its end and comes to nothing there. The earth has made
# room for it as far as .6 m, see Ground.mesh.
OUT = .80


def line_of(line, step=ROW):
    """Points at even steps along a line, and the way it goes there. Its corners
    are rounded so that the bed does not fold."""
    line = np.asarray(line, float)
    s = np.r_[0., np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
    n = max(4, int(round(s[-1]/step))+1)
    t = np.linspace(0., s[-1], n)
    p = np.stack([np.interp(t, s, line[:, k]) for k in (0, 1)], 1)
    ends = p[[0, -1]].copy()
    p = ndimage.gaussian_filter1d(p, .45/step, axis=0, mode='nearest')
    fade = np.clip(np.minimum(t, s[-1]-t)/1.2, 0., 1.)[:, None]
    straight = np.stack([np.interp(t, s, line[:, k]) for k in (0, 1)], 1)
    p = straight+(p-straight)*fade
    p[[0, -1]] = ends
    d = unit(ndimage.gaussian_filter1d(np.gradient(p, axis=0), .30/step, axis=0, mode='nearest'))
    return t, p, d


def half(p):
    """Half the width of a runnel there."""
    return .150+.062*noise(p, 2.3, 811)


def bed(x, y, gap, lip, land_):
    """The level of the ground at so many metres from the middle of a runnel."""
    p = np.stack([x, y, 0.*x], 1)
    w = half(p)
    u = np.clip(gap/w, 0., 1.)
    # rounded off at its lip, with silt on the bottom and one bank broken down
    dish = -(.098+.024*(noise(p, 1.9, 812)-.5))*(1.-u**2.6)
    silt = .030*(noise(p, .34, 813)-.45)+.014*(noise(p, .11, 814)-.5)+.006*(noise(p, .043, 815)-.5)
    slump = -.030*smooth((noise(p, .9, 816)-.62)/.12)*np.exp(-((gap-w)/.09)**2)
    near = lip+dish+silt*(1.-.45*u)+slump
    # It comes down to the street's own ground without a step.
    last = smooth((.66-gap)/.26)
    away = land_+.0008+last*(.005+.010*(noise(p, .13, 817)-.5))
    return near+(away-near)*smooth((gap-w-.02)/.30)


def runnels(city, lines, inside):
    """The bed of every runnel, what flows in it and the stones along it."""
    g = city.ground
    butchers = cKDTree(np.array([p for p, trade in city.trades if trade == 'butcher']).reshape(-1, 2))
    mesh, sheets = kit.Mesh(), []
    done = []
    for k, line in enumerate(lines):
        s, p, d = line_of(line)
        ok = inside(p) & (g.look('gap', *p.T) < 40.)
        # Two rows more at the ends of a stretch, which have neither water nor stones.
        ok = ndimage.binary_dilation(ndimage.binary_opening(ok, iterations=3), iterations=2)
        if ok.sum() < 8:
            continue
        for a, b in runs(ok):
            stretch(city, mesh, sheets, lines, s[a:b], p[a:b], d[a:b], butchers, done)
        done.append(line)
    if not mesh.count:
        return
    name = f'Runnels {len([q for q in city.patches if q.startswith("Runnels ")])}'
    city.beside(name, mesh)
    water.lend(city, None, f'Runnel water {name[8:]}', sheets)


def runs(ok):
    edge = np.flatnonzero(np.diff(np.r_[False, ok, False].astype(int)))
    return edge.reshape(-1, 2)


def drawn_out(s, p, d):
    """A stretch with some rows more at both ends, straight on, and how far each
    row lies past its end."""
    more = np.arange(1, int(round(OUT/ROW))+1)*ROW
    past = np.r_[more[::-1], 0.*s, more]
    return (np.r_[s[0]-more[::-1], s, s[-1]+more],
            np.concatenate([p[0]-more[::-1, None]*d[0], p, p[-1]+more[:, None]*d[-1]]),
            np.concatenate([np.repeat(d[:1], len(more), 0), d, np.repeat(d[-1:], len(more), 0)]), past)


def stretch(city, mesh, sheets, lines, s, p, d, butchers, done):
    g = city.ground
    short = s, p, d
    s, p, d, past = drawn_out(s, p, d)
    side = np.stack([-d[:, 1], d[:, 0]], 1)
    off = np.concatenate([-COLUMNS[:0:-1], COLUMNS])
    n, m = len(p), len(off)
    at = p[:, None]+side[:, None]*off[None, :, None]
    x, y = at.reshape(-1, 2).T
    gap = np.minimum(land.beside(lines, x, y, 1.2)[0], np.abs(np.tile(off, n)))
    # Past its end the map knows best whether the bed goes on, joins another one
    # or closes.
    gap = np.where(np.repeat(past, m) > 0., .01*g.look('gap', x, y), gap)
    fields = ndimage.gaussian_filter1d(g.fields(*p.T), .8/ROW, mode='nearest')
    lip = np.repeat(fields+LIP, m)
    z = bed(x, y, gap, lip, g.height(x, y))
    # It does not climb a bank at its end. Nor does it hang in the air where the ground
    # falls away, as into the ditch before a gate.
    z = np.where(np.repeat(past, m) > 0., np.minimum(z, lip-LIP+.05), z)
    z = np.minimum(z, g.height(x, y)+.006+.060*(1.-smooth((gap-.36)/.30)))
    shape = np.stack([x, y, z], 1).reshape(n, m, 3)
    normal = np.cross(np.gradient(shape, axis=0), np.gradient(shape, axis=1))
    normal = unit(normal*np.sign(normal[..., 2:]))
    # Its hem goes under the ground, and the light on it knows nothing of that.
    shape[:, np.abs(off) > .8, 2] -= .07
    shape[..., 2] -= .11*smooth((past-.30)/(OUT-.30))[:, None]
    # Its tone is exactly that of the ground there, or a line would show between them.
    ground, cover = g.colour(x, y)
    q = np.stack([x, y, 0.*x], 1)
    foul = smooth((.30-gap)/.20)
    # Both fade towards the ground beside it, so that no line shows between them.
    own = 1.-smooth((gap-.28)/.36)
    speck = np.exp(own*(.55*(noise(q, .07, 821)-.5)+.45*(noise(q, .5, 822)-.5)))[:, None]
    red = np.repeat(butchers.query(p)[0] < 3.8, m)[:, None] if butchers.n else np.zeros((n*m, 1), bool)
    dark = np.where(red, [.036, .012, .008], SLUDGE)
    tone = (ground+(dark-ground)*foul[:, None])*speck
    # The water and the stones end with the runnel.
    s, p, d = short
    side, fields = side[past == 0.], fields[past == 0.]
    index = np.arange(n*m).reshape(n, m)[:-1, :-1].ravel()
    faces = np.concatenate([np.stack([index, index+m, index+m+1], 1), np.stack([index, index+m+1, index+1], 1)])
    mesh.add(shape, normal, np.stack([x, y], 1), tone, 'ground', faces,
             np.minimum(1., (.8+.2*cover)*(1.-.20*foul)*(1.+own*.12*(noise(q, .09, 823)-.5))), cover*(1.-foul))
    sheets.append(surface(lines, s, p, side, fields, butchers, done))
    edging(city, lines, s, p, d, side, fields)


# how many different stones lie along the runnels, and how many in them
EDGES, SUNKEN = 28, 14


def edging(city, lines, s, p, d, side, fields):
    """Long stones set on edge along a runnel, as far as there are any left. Carts
    have broken many out, and the bank has come down there."""
    g = city.ground
    rng = city.lone('edging', *np.round(p[0], 2))
    book = city.own('edge stones')
    long, wide = book.uniform(.13, .40, EDGES), book.uniform(.075, .135, EDGES)
    tall = book.uniform(.13, .19, EDGES)
    steep = np.gradient(fields, s)
    flat = lambda q: np.column_stack([q, 0.*q[:, 0]])
    along = lambda t: np.stack([np.interp(t, s, p[:, k]) for k in (0, 1)], 1)
    for hand in (-1., 1.):
        kinds, at, last = [], [s[2]+rng.uniform(0., .3)], -1
        while at[-1] < s[-3]:
            k = int(rng.integers(EDGES-1))
            last = k+(k >= last >= 0)
            kinds.append(last)
            at.append(at[-1]+long[last]+rng.uniform(.004, .035))
        k = np.array(kinds, int)
        if not len(k):
            continue
        mid = np.array(at[:-1])+.5*long[k]
        i = np.minimum(np.searchsorted(s, mid), len(s)-1)
        q = along(mid)
        q = q+hand*side[i]*(half(flat(q))+.045+.5*wide[k]+rng.normal(0., .012, len(k)))[:, None]
        left = .86-.95*g.look('mud', *q.T)+.9*(noise(flat(q), 1.6, 841)-.5)
        keep = (rng.random(len(k)) < left) & (land.beside(lines, *q.T, 1.)[0] > .16)
        z = np.interp(mid, s, fields)+LIP+rng.normal(.024, .006, len(k))-.5*tall[k]
        turn = np.arctan2(d[i, 1], d[i, 0])+rng.normal(0., .07, len(k))+np.pi*rng.integers(2, size=len(k))
        lean = steep[i][:, None]*d[i]+rng.normal(0., .05, (len(k), 2))
        for n in np.flatnonzero(keep):
            j = k[n]
            name = f'Runnel edge {j:02}'
            city.prototype(name, lambda: setts.kerb(city.own(name), long[j], wide[j], tall[j])).append(
                [*q[n], z[n], turn[n], 1., *lean[n]])
    t = rng.uniform(s[2], s[-3], rng.poisson(1.7*(s[-1]-s[0])))
    if not len(t):
        return
    i = np.searchsorted(s, t)
    off = np.clip(rng.normal(0., .06, len(t)), -.11, .11)
    q = p[i]+side[i]*off[:, None]
    size = rng.uniform(.6, 1.15, len(t))
    z = bed(*q.T, np.abs(off), fields[i]+LIP, g.height(*q.T))+rng.uniform(-.024, .004, len(t))*size
    for n, j in enumerate(rng.integers(SUNKEN, size=len(t))):
        name = f'Runnel stone {j:02}'
        city.prototype(name, lambda: setts.stone(city.own(name), city.own(name, 'size').uniform([.07, .05, .045], [.14, .10, .08]), j % 4 > 0)).append(
            [*q[n], z[n], rng.uniform(0., 6.28), size[n], *rng.normal(0., .12, 2)])


def surface(lines, s, p, side, fields, butchers, done):
    """The water. It is broader than the bed, so that its edge is where banks and
    silt come through it. On dry reaches it lies under the silt."""
    n = len(p)
    q = np.column_stack([p, 0.*s])
    much = .55*noise(q, 5.2, 831)+.45*noise(q, 1.7, 832)
    fall = np.gradient(fields, s)
    steep = ndimage.gaussian_filter1d(np.abs(fall), .8/ROW, mode='nearest')
    # It stands in level places and runs off from the others in a thin film.
    deep = .064*(much-.31)/.32*np.interp(steep, [0., .008, .05], [1.15, .95, .55])
    deep = np.clip(deep, -.03, .058)
    # In every hollow it stands whatever the weather was.
    for k in np.flatnonzero((fields[1:-1] < fields[:-2]) & (fields[1:-1] <= fields[2:]))+1:
        deep = np.maximum(deep, .046*np.exp(-((s-s[k])/1.6)**2))
    if done:
        # Where one runnel joins another the older sheet goes on.
        deep = np.where(land.beside(done, *p.T, 1.)[0] < .24, -.06, deep)
    deep[:3] = deep[-3:] = -.08
    deep = ndimage.gaussian_filter1d(deep, .25/ROW, mode='nearest')
    level = fields+LIP-.100+deep
    off = np.array([-.235, -.12, 0., .12, .235])
    # The bed needs many rows, a level sheet does not.
    few = np.unique(np.r_[np.arange(0, n, 3), n-1])
    p, side, level, deep, n = p[few], side[few], level[few], deep[few], len(few)
    m = len(off)
    at = (p[:, None]+side[:, None]*off[None, :, None]).reshape(-1, 2)
    red = butchers.query(at)[0] < 4.2 if butchers.n else np.zeros(n*m, bool)
    tint = np.where(red[:, None], BLOODY, FOUL)
    # The waves of running water are those of a brook. In so narrow a bed it is
    # as still as a puddle.
    return (at, np.repeat(level, m), water.grid(n, m), tint, None, None,
            np.clip(np.repeat(deep, m)-.10*(np.tile(off, n)/.19)**2, 0., .3))


# marks in the mud

def sunk(x, y, cx, cy, turn, long, wide, deep, kind, rng):
    """One foot set down in it: how far the mud has gone down, and up round it.
    Mud slides and falls back, so that no mark is quite round."""
    c, s = np.cos(turn), np.sin(turn)
    seed = int(rng.integers(1000))
    p = np.column_stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)])
    warp = [(noise(p, size, seed+k).reshape(x.shape)-.5)*much for k, (size, much) in enumerate(((.075, .75), (.075, .75), (.022, .22)))]
    u, v = ((x-cx)*c+(y-cy)*s)/long+warp[0], (-(x-cx)*s+(y-cy)*c)/wide+warp[1]
    if kind == 'shoe':
        # a turnshoe: a broad tread, a narrow waist and a round heel
        waist = 1.-.38*np.exp(-((u+.12)/.30)**2)-.14*np.clip(-u, 0., 1.)
        r = np.hypot(u, v/np.maximum(waist, .3))
        press = 1.-.50*np.exp(-((u+.10)/.24)**2)
    elif kind in ('cow', 'pig'):
        r = np.hypot(u, v*(1.+.35*np.clip(u, 0., 1.)))
        press = 1.-.85*np.exp(-(v/.15)**2)*(u > -.4)
    else:
        # the wall of the hoof goes in deeper than its sole, and the toe deepest
        r = np.hypot(np.where(u < 0., u*(1.+.5*v*v), u), v)
        press = (.55+.45*smooth((r-.35)/.4))*(1.+.35*u)
    r = r+warp[2]
    down = deep*press*(1.-smooth((r-.66)/.42))
    # Most of what is squeezed out comes up behind and on one side.
    way = rng.uniform(0., 6.28)
    share = np.clip(.42+.75*np.cos(np.arctan2(v, u)-way), 0., 1.2)
    return down, .42*deep*np.exp(-((r-1.20)/.24)**2)*share


KINDS = {'horse': (.070, .062, .046), 'cow': (.062, .052, .040), 'pig': (.027, .021, .022), 'shoe': (.132, .047, .024)}


def trodden(h, x, y, rng, on, times, kinds):
    """Tracks of single walkers across a piece of mud."""
    names = list(kinds)
    for _ in range(times):
        kind = names[int(rng.choice(len(names), p=np.array(list(kinds.values()))/sum(kinds.values())))]
        long, wide, deep = KINDS[kind]
        way = rng.choice([0., np.pi])+rng.normal(0., .5)
        stride = {'horse': .52, 'cow': .44, 'pig': .20, 'shoe': .36}[kind]
        start = np.array([rng.uniform(x.min(), x.max()), rng.uniform(y.min(), y.max())])
        for k in range(-7, 8):
            c = start+k*stride*np.array([np.cos(way), np.sin(way)])+(-1.)**k*.075*np.array([-np.sin(way), np.cos(way)])
            c = c+rng.normal(0., .018, 2)
            near = np.hypot(x-c[0], y-c[1]) < 2.2*long
            if not near.any() or on[near].max() < .3:
                continue
            i, j = np.where(near)
            box = slice(i.min(), i.max()+1), slice(j.min(), j.max()+1)
            down, up = sunk(x[box], y[box], *c, way+rng.normal(0., .14), long, wide, deep*rng.uniform(.55, 1.15), kind, rng)
            press = down/deep
            # a new foot wipes out what was there
            h[box] = h[box]*(1.-.62*np.clip(press, 0., 1.))+up-down


def wheels(h, x, y, rng, times):
    """Ruts of carts that did not quite go in each other's tracks."""
    for _ in range(times):
        a = rng.uniform(0., 6.28, 3)
        mid = rng.normal(0., .13)+.045*np.sin(1.1*x+a[0])+.022*np.sin(2.7*x+a[1])
        w, deep = rng.uniform(.036, .050), rng.uniform(.024, .046)
        v = (y-mid)/w
        rough = 1.+.35*(noise(np.column_stack([x.ravel(), y.ravel(), 0.*x.ravel()]), .16, int(rng.integers(1000))).reshape(x.shape)-.5)
        inside = 1.-smooth((np.abs(v)-.75)/.55)
        h[:] = h*(1.-.85*inside)-deep*rough*inside+.017*rough*np.exp(-((np.abs(v)-1.75)/.62)**2)


# half the length and width of each kind of piece
SIZES = {'wheel': (1.75, .62), 'broad': (1.30, .92), 'small': (.72, .52)}


def mire(rng, kind, tone, cell=.021):
    """A piece of trodden mud lying on the street, and the hollows in which water
    stands. Wheel tracks run along x."""
    a, b = SIZES[kind]
    a, b = a*rng.uniform(.9, 1.1), b*rng.uniform(.85, 1.15)
    nx, ny = int(2.44*a/cell), int(2.44*b/cell)
    x, y = np.meshgrid(np.linspace(-1.22*a, 1.22*a, nx), np.linspace(-1.22*b, 1.22*b, ny), indexing='ij')
    p = np.column_stack([x.ravel(), y.ravel(), 0.*x.ravel()])
    seed = int(rng.integers(1, 10**6))
    look = lambda size, k: noise(p, size, seed+k).reshape(x.shape)
    r = np.hypot(x/a, y/b)
    # Its edge runs out in tongues, for feet have carried it off.
    r = r*(1.+.62*(look(.55, 1)-.5)+.34*(look(.19, 2)-.5)+.12*(look(.07, 3)-.5))
    # and nowhere is it cut off by the edge of the piece
    r = r+1.4*smooth((np.maximum(np.abs(x)/a, np.abs(y)/b)/1.22-.84)/.15)
    body = smooth((1.02-r)/.56)
    h = .020*(look(.42, 4)-.5)+.016*(look(.13, 5)-.5)+.006*(look(.05, 6)-.5)
    if kind == 'wheel':
        wheels(h, x, y, rng, int(rng.integers(2, 5)))
    walkers = dict(horse=.34, cow=.16, pig=.08, shoe=.42)
    for old in (2., 1., 0.):
        # What is older has run together again.
        trodden(h, x, y, rng, body, {'wheel': 4, 'broad': 9, 'small': 4}[kind], walkers)
        if old:
            h[:] = ndimage.gaussian_filter(h, .85*old)*(.80 if old > 1. else .9)+.007*(look(.10, int(20+old))-.5)
    hollow = np.zeros_like(h)
    for _ in range({'wheel': 2, 'broad': 2, 'small': 1}[kind]):
        c = np.array([rng.uniform(-.5, .5)*a, rng.uniform(-.36, .36)*b if kind != 'wheel' else rng.normal(0., .06)])
        c = c*(.45 if kind == 'small' else 1.)
        long, wide = rng.uniform(.20, .40), rng.uniform(.12, .23) if kind != 'wheel' else rng.uniform(.08, .13)
        d = np.hypot((x-c[0])/long, (y-c[1])/wide)+.7*(look(.21, 7)-.5)
        hollow = np.maximum(hollow, .034*(1.-smooth((d-.35)/.9)))
    h = ndimage.gaussian_filter(h, .7)
    # Half dry crumbs and grains on it.
    h = h+.0028*(look(.026, 8)-.5)
    thick = .050*body+h*np.minimum(1.6*body, 1.)-hollow*body
    # It never goes below what it lies on, and dips under at its edge.
    thick = np.where(thick < .008*body, .008*body+.25*np.minimum(thick-.008*body, 0.), thick)
    z = thick-.030*(1.-smooth((1.14-r)/.12))
    keep = r < 1.30
    slope = np.gradient(z, x[1, 0]-x[0, 0], y[0, 1]-y[0, 0])
    n = unit(np.stack([-slope[0], -slope[1], np.ones_like(z)], -1))
    level, under = flooded(z, hollow, body)
    # Low places are darker and shine, high ones have begun to dry.
    wet = smooth((level+.018-z)/.022)*smooth((body-.2)/.5)
    dry = smooth((z-.050)/.030)*body
    share = (body**.6)[..., None]*.85
    col = tone+(WET-tone)*share
    col = col*(1.-.38*wet[..., None])*(1.+.55*dry[..., None])*np.exp(.50*(look(.05, 9)-.5)+.5*(look(.3, 10)-.5))[..., None]
    rough = np.clip(.88-.24*wet+.05*dry+.10*(look(.08, 11)-.5), .56, .97)
    q = np.arange(nx*ny).reshape(nx, ny)
    corners = np.stack([q[:-1, :-1], q[1:, :-1], q[1:, 1:], q[:-1, 1:]], -1).reshape(-1, 4)
    corners = corners[keep.ravel()[corners].all(1)]
    ids, back = np.unique(corners, return_inverse=True)
    e = back.reshape(-1, 4)
    mesh = kit.Mesh()
    points = np.stack([x, y, z], -1).reshape(-1, 3)[ids]
    # Its rim lies under the paving all round.
    points[np.bincount(back.ravel(), minlength=len(ids)) < 4, 2] = -.030
    mesh.add(points, n.reshape(-1, 3)[ids], points[:, :2]+rng.uniform(0., 5., 2), col.reshape(-1, 3)[ids], 'ground',
             np.concatenate([e[:, [0, 1, 2]], e[:, [0, 2, 3]]]), rough.ravel()[ids])
    straws(mesh, rng, x, y, z, body, {'wheel': 26, 'broad': 40, 'small': 12}[kind])
    return mesh, sheet(x, y, z, level, under)


def flooded(z, hollow, body):
    """How high water stands in the hollows, and which cells it covers. It never
    stands higher than where it would run out over the edge of the mud."""
    low = z[hollow > .026]
    if not low.size:
        return 0., np.zeros(z.shape, bool)
    for up in np.arange(.022, .004, -.002):
        level = np.quantile(low, .30)+up
        many, count = ndimage.label(z < level)
        mine = np.unique(many[(hollow > .026) & (many > 0)])
        out = np.unique(many[(body < .62) & (many > 0)])
        mine = np.setdiff1d(mine, out)
        under = np.isin(many, mine)
        if under.sum() > 60:
            return level, under
    return 0., np.zeros(z.shape, bool)


def sheet(x, y, z, level, under):
    """The water in the hollows of a piece of mud, one cell wider than they are."""
    if not under.any():
        return None
    wide = ndimage.binary_dilation(under, iterations=2)
    step = 2
    nx, ny = (q-1 for q in x.shape)
    i, j = np.meshgrid(np.arange(0, nx-step+1, step), np.arange(0, ny-step+1, step), indexing='ij')
    on = np.zeros(i.shape, bool)
    for a in range(step+1):
        for b in range(step+1):
            on |= wide[i+a, j+b]
    i, j = i[on], j[on]
    n = x.shape[1]
    corner = np.stack([i*n+j, (i+step)*n+j, (i+step)*n+j+step, i*n+j+step], 1)
    ids, back = np.unique(corner, return_inverse=True)
    e = back.reshape(-1, 4)
    at = np.column_stack([x.ravel()[ids], y.ravel()[ids]])
    # Its last corners go under the mud where that is lower beyond a brim.
    last = np.bincount(back.ravel(), minlength=len(ids)) < 4
    high = np.where(last, np.minimum(level, z.ravel()[ids]-.001), level)
    return (at, high, np.concatenate([e[:, [0, 1, 2]], e[:, [0, 2, 3]]]), FOUL, None, None,
            np.clip(high-z.ravel()[ids], 0., .3))


def straws(mesh, rng, x, y, z, body, many):
    """Straw trodden into it: thin, bent and half covered."""
    i, j = np.where(body > .55)
    k = rng.integers(len(i), size=many)
    at = np.stack([x[i[k], j[k]], y[i[k], j[k]], z[i[k], j[k]]+.0012], 1)
    turn, long = rng.uniform(0., 6.28, many), rng.uniform(.012, .055, many)
    d = np.stack([np.cos(turn), np.sin(turn)], 1)*long[:, None]
    side = np.stack([-d[:, 1], d[:, 0]], 1)*rng.uniform(-.35, .35, many)[:, None]
    tall = lambda q: ndimage.map_coordinates(z, [(q[:, 0]-x[0, 0])/(x[1, 0]-x[0, 0]), (q[:, 1]-y[0, 0])/(y[0, 1]-y[0, 0])], order=1, mode='nearest')
    ends = [at[:, :2]-d, at[:, :2]+side, at[:, :2]+d]
    a, m, b = (np.column_stack([q, tall(q)+.0016]) for q in ends)
    tone = kit.paint(street.STRAW*.36, rng, many, .35, .05)
    # three short pieces, so that it bends and does not break
    p, q = .5*(a+m)+.12*(m-.5*(a+b)), .5*(m+b)+.12*(m-.5*(a+b))
    for u, v in ((a, p), (p, q), (q, b)):
        kit.rods(mesh, u, v, .0012, tone, 'plain', 5, .85)


def lay(city, it, inside, near):
    """Mud where the map of the street says so. near says for points how far the
    next door is."""
    g, lower, step = city.ground, it.lower, it.step
    i, j = np.where(it.street)
    at = np.stack([lower[0]+(i+.5)*step, lower[1]+(j+.5)*step], 1)
    ok = inside(at) & (it.gap[i, j] > 62) & (it.rim[i, j] > .7)
    _, side = g.wall_side(*at.T)
    at = at[ok & (side < 19.)]
    if not len(at):
        return
    rng = city.own('mire', step)
    at = at[rng.permutation(len(at))]
    at = at[near(at) > 1.05]
    mud = g.look('mud', *at.T)
    swept = land.kept(*at.T)
    tone = np.median(g.colour(*at[:4000].T)[0], 0)
    lines = it.tracks()
    far, ways = nearest(lines, at)
    taken = np.empty((0, 3))
    rows = {}
    # The great streets were paved and scraped, in the lanes it lay.
    lane = land.beside(land.lanes(hasattr(it, 'whole')), *at.T, 4.)[0] < 3.4
    much = np.where(lane, 1., .48)*(1.-.95*swept)
    a = np.linspace(0., 2.*np.pi, 12, endpoint=False)
    for kind, room, share in (('wheel', 1.55, .62*smooth((mud-.42)/.30)*(np.abs(far-.73) < .16)),
                              ('broad', 1.45, .80*smooth((mud-.50)/.30)),
                              ('small', .95, .55*smooth((mud-.34)/.35))):
        long, wide = SIZES[kind]
        for m in np.flatnonzero(rng.random(len(at)) < share*much):
            q = at[m]
            if len(taken) and (np.hypot(*(taken[:, :2]-q).T) < .5*(taken[:, 2]+room)).any():
                continue
            # None of it may hang over a runnel.
            turn = ways[m] if kind == 'wheel' else rng.uniform(0., 6.28)
            u, v = 1.12*long*np.cos(a), 1.12*wide*np.sin(a)
            rim = np.stack([u*np.cos(turn)-v*np.sin(turn), u*np.sin(turn)+v*np.cos(turn)], 1)
            rim = q+np.concatenate([rim, .5*rim])
            if g.look('gap', *rim.T).min() < 34.:
                continue
            taken = np.vstack([taken, [*q, room]])
            rows.setdefault(kind, []).append((*q, turn))
    for kind, spots in rows.items():
        many = {'wheel': 9, 'broad': 9, 'small': 7}[kind]
        spots = np.array(spots)
        dx, dy = g.slope(*spots[:, :2].T, .6)
        z = g.height(*spots[:, :2].T)
        # Each is flat below. Where the ground falls away under its rim it would stand up
        # like a plate.
        long, wide = SIZES[kind]
        r = np.concatenate([np.stack([long*s*np.cos(a), wide*s*np.sin(a)], 1) for s in (1.05, .7)])
        c, s = np.cos(spots[:, 2:3]), np.sin(spots[:, 2:3])
        u, w = r[:, 0]*c-r[:, 1]*s, r[:, 0]*s+r[:, 1]*c
        under = g.height((spots[:, :1]+u).ravel(), (spots[:, 1:2]+w).ravel()).reshape(u.shape)
        hangs = (z[:, None]+dx[:, None]*u+dy[:, None]*w-under).max(1)
        for k, (x, y, w) in enumerate(spots):
            if np.hypot(dx[k], dy[k]) > .16 or hangs[k] > .035:
                continue
            v = int(rng.integers(many))
            name = f'Mud {kind} {v}'
            turn = w+np.pi*int(rng.integers(2))
            if name not in city.stock:
                mesh, pools = mire(city.own('mire', kind, v), kind, tone)
                city.beside(name, mesh)
                city.patches[name] = []
                if pools:
                    water.lend(city, None, f'{name} water', [pools])
                    city.patches[f'{name} water'] = []
            size = rng.uniform(.88, 1.12)
            row = [x, y, z[k]-.004, turn, size, dx[k], dy[k]]
            city.patches[name].append(row)
            # Water does not stand on a slope.
            if f'{name} water' in city.patches and np.hypot(dx[k], dy[k]) < .035:
                city.patches[f'{name} water'].append(row)
    for name in [q for q in city.patches if q.startswith('Mud ') and not city.patches[q]]:
        # A piece without copies would lie at nought.
        del city.patches[name]
        city.stock.pop(name, None), city.lent.pop(name, None)


def nearest(lines, at, step=.05):
    """The distance to the nearest line and the way it goes there."""
    points, ways = [], []
    for line in lines:
        line = np.asarray(line, float)
        for a, b in zip(line[:-1], line[1:]):
            n = max(2, int(np.hypot(*(b-a))/step)+1)
            points.append(np.linspace(a, b, n))
            ways.append(np.full(n, np.arctan2(*(b-a)[::-1])))
    far, i = cKDTree(np.concatenate(points)).query(at)
    return far, np.concatenate(ways)[i]
