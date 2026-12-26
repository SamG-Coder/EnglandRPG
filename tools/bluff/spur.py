"""The lie of the land: a spur with a path on it, the slope round it, the river
below and the wooded ridge on the other side. All of it is a function of place."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city'), str(HERE.parent/'way')]
import kit  # noqa: E402
import view  # noqa: E402
from weather import noise, smooth  # noqa: E402
import descent  # noqa: E402

LEVEL = view.LEVEL
# Round the spur as the photograph shows it, and on to both sides where it does not.
_seen = view.ground(*np.array(view.EDGE, float).T)[:, :2]
RIM = np.concatenate([
    [(-1500., -140.), (-520., -96.), (-220., -70.), (-110., -52.), (-58., -38.), (-34., -26.), (-21., -15.), (-13.5, -6.), (-9.2, -.5), (-7.2, 2.4)],
    _seen,
    [(5.6, 1.6), (7.6, -2.4), (11., -8.), (18., -17.), (33., -29.), (62., -43.), (120., -58.), (240., -78.), (560., -110.), (1500., -170.)]])
# the middle of the path and half its width, from its end at the edge back into the wood
PATH = np.array([(.80, 6.3, 1.80), (.85, 5., 1.68), (.45, 4., 1.34), (.05, 3., .98), (-.22, 2.2, .78), (-.20, 1.4, .72), (-.20, 0., .68), (.15, -2.5, .66), (1.1, -7., .72),
                 (2.4, -13., .75), (1.6, -20., .75), (-1.8, -28., .8), (-6., -37., .8), (-7.5, -48., .8), (-4., -62., .8), (2., -80., .8), (6., -110., .8)])
# the far shore as columns of the photograph and how deep in the picture it lies
FAR = np.array([(-3000., 190.), (-900., 230.), (-300., 285.), (0., 318.), (150., 360.), (300., 470.), (450., 545.), (700., 566.), (1100., 560.), (1360., 566.),
                (1500., 640.), (1650., 830.), (1800., 960.), (2100., 980.), (2600., 900.), (4500., 700.)])
# how the bank runs out into the river: metres outside the rim, and up from the water
BANK = np.array([(28., 2.4), (36., 1.45), (41.5, .52), (44.6, .06), (46.5, -.30), (50., -1.05), (55., -2.05), (64., -3.1), (82., -4.1), (130., -5.)])
# how much light each metre of its water takes, and how much it bends it
TAKES, BENDS = (1.35, 1.15, 1.75), 1.333
BACK = 300.                     # metres from the far shore up to the top of the ridge


def near(p, line):
    """How far points lie from a line of straight pieces, on which side, and
    the piece and the share of it that is nearest."""
    p = np.asarray(p, float)
    best, side, which, share = np.full(len(p), 1e18), np.zeros(len(p)), np.zeros(len(p), int), np.zeros(len(p))
    for k, (a, b) in enumerate(zip(line[:-1, :2], line[1:, :2])):
        d = b-a
        t = np.clip((p-a)@d/(d@d), 0., 1.)
        q = p-a-t[:, None]*d
        r = (q*q).sum(1)
        on = r < best
        best[on], which[on], share[on] = r[on], k, t[on]
        side[on] = (d[0]*q[on, 1]-d[1]*q[on, 0])
    return np.sqrt(best), np.sign(side), which, share


def beyond(x, y):
    """Metres outside the rim of the spur; inside it less than nought."""
    p = np.stack([np.ravel(x), np.ravel(y)], 1).astype(float)
    far, side, *_ = near(p, RIM)
    # The rim goes from left to right, so the slope lies on its left.
    return (far*np.where(side >= 0., 1., -1.)).reshape(np.shape(x))


def path(x, y):
    """How much of the floor is stones: all on the path, nothing in the leaves."""
    p = np.stack([np.ravel(x), np.ravel(y)], 1).astype(float)
    far, _, k, t = near(p, PATH)
    half = PATH[k, 2]*(1.-t)+PATH[k+1, 2]*t
    q = np.column_stack([p, 0.*far])
    ragged = .55*(noise(q, .9, 901)-.5)+.34*(noise(q, .28, 902)-.5)
    return smooth((half-far+ragged+.16)/.42).reshape(np.shape(x))


def column(x, y):
    """In which column of the photograph a far place stands."""
    return .5*view.WIDE+view.FOCAL*np.asarray(x, float)/np.maximum(np.asarray(y, float), 1.)


def ridge(x, y):
    """The land beyond the river, without its trees."""
    c = column(x, y)
    shore = np.interp(c, FAR[:, 0], FAR[:, 1])
    top = np.array(view.RIDGE, float)
    row = np.interp(c, top[:, 0], top[:, 1])
    crest = shore+BACK
    high = view.EYE+view.rays(.5*view.WIDE+0.*row, row)[..., 2]*crest-12.
    t = (np.asarray(y, float)-shore)/BACK
    p = np.stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)], 1).astype(float)
    folds = ((noise(p, 120., 911)-.5)*13.+(noise(p, 45., 912)-.5)*6.).reshape(np.shape(x))
    rise = smooth(np.clip(t, 0., 1.)*.93+.02)
    up = LEVEL+1.2*smooth(t*18.)+(high-LEVEL)*rise+folds*smooth(t*4.)*smooth((1.-t)*3.)
    return np.where(t < 0., LEVEL+np.maximum(t*BACK*.25, -4.), up)


def hill(x, y):
    """The spur, its slope and the bed of the river, as nobody has trodden it."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    p = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
    n = lambda size, salt: (noise(p, size, salt)-.5).reshape(x.shape)
    d = beyond(x, y)
    # On the right the ground begins to fall sooner and more gently.
    right = smooth((x-1.5)/3.5)*smooth((12.-abs(y))/6.)
    steep, bend = .74-.17*right, 1.1+.7*right
    out = np.maximum(d+.35, 0.)
    fall = steep*(np.sqrt(out*out+bend*bend)-bend)
    fall = fall+(n(13., 921)*2.2+n(4.2, 922)*.55)*smooth((d-3.)/9.)
    z = view.lie(0.*x, np.clip(y, -60., 7.2))+.0*x
    # Trees lift the ground round them a little, and rain has moved the rest.
    z = z+n(3.1, 923)*.085*smooth((abs(d)-.4)/2.)+n(.8, 924)*.022+n(20., 925)*.7*smooth((-d-9.)/20.)
    # The path has been trodden and washed a finger deep into the floor.
    z = z-.022*path(x, y)
    z = z-fall
    # Below, the bank runs out flat into the river.
    e = d+2.6*n(15., 926)+.8*n(4., 927)
    foot = LEVEL+(np.interp(e-1.2, *BANK.T)+np.interp(e, *BANK.T)+np.interp(e+1.2, *BANK.T))/3.+.05*n(1.1, 928)
    z = np.maximum(z, foot)+.25*np.exp(-abs(z-foot)/.5)
    deep = y > 150.
    return np.where(deep, ridge(x, np.maximum(y, 150.)), z)


WAY = descent.Way(hill, LEVEL)


def height(x, y):
    z = hill(x, y)
    share, high, _ = WAY.lies(x, y)
    return z+(high-z)*share


def trodden(x, y):
    """How much of the floor is bare on the way down to the river."""
    share, _, far = WAY.lies(x, y)
    p = np.stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)], 1).astype(float)
    return np.where(share > 0., smooth((.50+.45*(noise(p, .7, 971)-.5).reshape(np.shape(x))-far)/.30), 0.)


def shingle(x, y, z=None):
    """How much of the ground is the washed stones of the shore."""
    z = height(x, y) if z is None else z
    p = np.stack([np.ravel(x), np.ravel(y), 0.*np.ravel(x)], 1).astype(float)
    ragged = .5*(noise(p, 2.2, 972)-.5).reshape(np.shape(x))+.3*(noise(p, .6, 973)-.5).reshape(np.shape(x))
    return np.where(np.asarray(y) < 150., smooth((LEVEL+.75+ragged-z)/.35), 0.)


def slope(x, y, step=.12):
    return ((height(x+step, y)-height(x-step, y))/(2.*step), (height(x, y+step)-height(x, y-step))/(2.*step))


def foot(px, py):
    """Where the line of sight through a point of the photograph first meets the
    spur."""
    r = view.rays(px, py)
    d = np.arange(.8, 30., .01)
    q = r[None]*d[:, None]
    under = view.EYE+q[:, 2]-height(q[:, 0], q[:, 1])
    k = int(np.argmax(under < 0.)) if (under < 0.).any() else len(d)-1
    return np.array([q[k, 0], q[k, 1], float(height(q[k, 0], q[k, 1]))])


# sheets of ground, each finer than the one round it: cell, and the box it fills
SHEETS = [(.05, (-5.6, 5.6, -2.4, 9.2)), (.10, (-13., 13., -13., 62.)), (.25, (-44., 44., -40., 78.)), (1., (-96., 96., -130., 102.)),
          (4., (-320., 320., -360., 132.)), (16., (-1504., 1504., -1216., 144.))]
# The way and the stones of the shore are drawn where the ground is so fine.
FINE = .3


def sheet(level):
    """One of them: corners, triangles, and the middle of every triangle."""
    cell, (x0, x1, y0, y1) = SHEETS[level]
    nx, ny = int(round((x1-x0)/cell)), int(round((y1-y0)/cell))
    x, y = np.meshgrid(x0+cell*np.arange(nx+1), y0+cell*np.arange(ny+1), indexing='ij')
    ids = np.arange(x.size).reshape(x.shape)
    keep = np.ones((nx, ny), bool)
    if level:
        a0, a1, b0, b1 = SHEETS[level-1][1]
        inside = lambda v, lo, hi: (v > lo+.02*cell) & (v < hi-.02*cell)
        # It reaches under the finer one by more than a cell.
        cx, cy = x[:-1, :-1]+.5*cell, y[:-1, :-1]+.5*cell
        keep = ~(inside(cx, a0+1.6*cell, a1-1.6*cell) & inside(cy, b0+1.6*cell, b1-1.6*cell))
    a, b, c, d = ids[:-1, :-1][keep], ids[1:, :-1][keep], ids[1:, 1:][keep], ids[:-1, 1:][keep]
    f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    use, f = np.unique(f, return_inverse=True)
    f = f.reshape(-1, 3)
    x, y = x.ravel()[use], y.ravel()[use]
    z = height(x, y)
    dx, dy = slope(x, y, max(.5*cell, .04))
    if level:
        a0, a1, b0, b1 = SHEETS[level-1][1]
        within = np.minimum(np.minimum(x-a0, a1-x), np.minimum(y-b0, b1-y))
        z = z-np.where(within > -.01*cell, .02+.09*cell, 0.)
    n = kit.unit(np.stack([-dx, -dy, np.ones(len(x))], 1))
    return np.column_stack([x, y, z]), n, f


def floor_mesh(level):
    """The ground of one sheet: loam and stones on the path, on the way down and
    on the shore, dead leaves beside them. What lies loose on it comes from loose.py."""
    p, n, f = sheet(level)
    cell = SHEETS[level][0]
    mid = p[f].mean(1)
    on = shingle(*mid.T) > .5 if cell < 3. else np.zeros(len(f), bool)
    if cell < FINE:
        on |= (path(mid[:, 0], mid[:, 1]) > .42) | (trodden(mid[:, 0], mid[:, 1]) > .5)
    q = p*[1., 1., 0.]
    slow, small = noise(q, 5., 931), noise(q, .7, 932)
    # Far off nobody walks. There the wood is a carpet of crowns, like the ridge.
    away = smooth((np.hypot(p[:, 0], p[:, 1])-230.)/70.)*smooth(-(beyond(p[:, 0], p[:, 1])+2.)/20.)
    p = p+[0., 0., 1.]*(away*(11.+7.*(noise(q, 1.6*cell+3., 933)-.5)))[:, None]
    mesh = kit.Mesh()
    leaf = np.array([.090, .062, .048])*np.exp(.5*(slow-.5)+.35*(small-.5))[:, None]
    wet = smooth((LEVEL+1.1-p[:, 2])/1.4)
    leaf = leaf*(1.-.55*wet[:, None])
    leaf = leaf*(1.-away[:, None])+away[:, None]*np.array([.030, .0225, .0215])*np.exp(.8*(small-.5))[:, None]
    grit = np.array([.135, .116, .094])*np.exp(.35*(slow-.5)+.4*(small-.5))[:, None]
    if cell < 3.:
        # On the way down it is mostly earth. By the river the stones are washed,
        # dark as far as the waves reach, and brown with weed below them.
        bare = trodden(p[:, 0], p[:, 1])[:, None]
        grit = grit*(1.-.38*bare*[.8, 1., 1.1])
        up = p[:, 2]-LEVEL
        washed = shingle(*p.T)[:, None]
        damp = smooth((.16+.10*(noise(q, 1.7, 934)-.5)-up)/.14)[:, None]
        weed = smooth((-.05-up)/.5)[:, None]
        stone = grit*[1.22, 1.24, 1.26]*(1.-.52*damp)*(1.-.35*weed*[.7, .75, 1.3])
        grit = grit*(1.-washed)+stone*washed
    dim = .75*smooth((np.hypot(p[:, 0], p[:, 1])-45.)/45.)*(1.-away)
    leaf = leaf*(1.-dim[:, None])+dim[:, None]*[.034, .026, .024]
    for own, kind, tone in ((~on, 'litter', leaf), (on, 'gravel', grit)):
        if own.any():
            use, g = np.unique(f[own], return_inverse=True)
            mesh.add(p[use], n[use], p[use, :2], tone[use], kind, g.reshape(-1, 3), .92)
    return mesh


def river_mesh():
    """The water, wide enough to go out of sight on both sides. The wind lies on
    it in streaks, so that some of it is rough and some nearly smooth. One can look
    into it from near by, so it says how deep it is and how much light it takes."""
    angle = np.radians(np.linspace(-108., 108., 865))
    far = np.concatenate([np.arange(18., 34., 4.), np.arange(34., 66., .5), np.arange(66., 90., 2.), np.arange(90., 480., 2.2), np.geomspace(480., 2600., 90)])
    a, r = np.meshgrid(angle, far, indexing='ij')
    x, y = (r*np.sin(a)).ravel(), (r*np.cos(a)).ravel()
    i, j = np.meshgrid(np.arange(len(angle)-1), np.arange(len(far)-1), indexing='ij')
    q = (i*len(far)+j).ravel()
    f = np.concatenate([np.stack([q, q+len(far), q+len(far)+1], 1), np.stack([q, q+len(far)+1, q+1], 1)])
    p = np.column_stack([x, y, np.full(len(x), LEVEL)])
    # the streaks lie along the wind
    s = np.column_stack([(x*.94+y*.34)/5., -x*.34+y*.94, 0.*x])
    gust = noise(s, 34., 941)*.6+noise(s, 11., 942)*.4
    # Groups of higher waves. From here they are the flecks on the water.
    flat = np.column_stack([x, y, 0.*x])
    group = lambda e: .6*noise(flat+[e, 0., 0.], 9., 943)+.4*noise(flat+[e, 0., 0.], 5., 944)
    fleck = 2.*noise(flat, 11., 945)-1.
    sway = np.column_stack([.16*(group(0.)-.5), .30*(group(700.)-.5), np.ones(len(x))])
    sway /= np.linalg.norm(sway, axis=1, keepdims=True)
    mesh = kit.Mesh()
    a, b, c = (p[f[:, k]] for k in range(3))
    turn = np.cross(b-a, c-a)[:, 2] < 0.
    f[turn] = f[turn][:, ::-1]
    deep = np.full(len(x), 9.)
    near = (y < 90.) & (abs(x) < 400.)
    deep[near] = LEVEL-height(x[near], y[near])
    # Nobody sees what lies in the hill.
    f = f[(deep[f] > -1.2).any(1)]
    mesh.add(p, sway, p[:, :2], np.tile(TAKES, (len(p), 1)), 'ruffle', f, .40*np.clip(.62+.95*(gust-.5)+.20*fleck, .30, 1.2), np.clip((.30-deep)/.40, 0., 1.))
    return mesh


def bed_mesh():
    """The bottom of the river farther out than the ground goes, so that nobody
    who swims looks through it."""
    p = np.array([(-420., 138., LEVEL-5.2), (420., 138., LEVEL-5.2), (420., 262., LEVEL-5.2), (-420., 262., LEVEL-5.2)])
    mesh = kit.Mesh()
    mesh.add(p, np.tile([0., 0., 1.], (4, 1)), p[:, :2], np.tile([.07, .06, .045], (4, 1)), 'plain', np.array([[0, 1, 2], [0, 2, 3]]), 1.)
    return mesh


def ridge_mesh(step=2.1):
    """The other side of the river: a wood without leaves, crown beside crown."""
    angle = np.arange(-1.50, 1.50, .0024)
    out = np.arange(-26., BACK+46., step)
    a, t = np.meshgrid(angle, out, indexing='ij')
    c = .5*view.WIDE+view.FOCAL*np.tan(a)
    y = np.interp(c, view_columns(), FAR[:, 1])+t
    x = y*np.tan(a)
    keep = abs(x) < 2600.
    shape = x.shape
    x, y = x.ravel(), y.ravel()
    ground = height(x, y)
    p = np.stack([x, y, 0.*x], 1)
    cell = 7.
    i, j = np.floor(x/cell).astype(int), np.floor(y/cell).astype(int)
    from wood import dice
    top, tint = np.zeros(len(x)), np.zeros(len(x))
    for u in (-1, 0, 1):
        for v in (-1, 0, 1):
            k, m = i+u, j+v
            r = np.hypot(x-(k+.5+.7*(dice(k, m, 7)-.5))*cell, y-(m+.5+.7*(dice(k, m, 8)-.5))*cell)/(cell*(.5+.38*dice(k, m, 9)))
            h = (8.+7.*dice(k, m, 11))*np.sqrt(np.clip(1.-r**2.4, 0., 1.))
            own = h > top
            top[own], tint[own] = h[own], dice(k, m, 12)[own]
    t = t.ravel()
    z = ground+top*smooth((t-3.)/9.)+1.5*(noise(p, 1.7, 951)-.5)*(t > 6.)
    z3 = np.stack([x, y, z], 1).reshape(*shape, 3)
    n = kit.unit(np.cross(np.gradient(z3, axis=0), np.gradient(z3, axis=1)).reshape(-1, 3))
    n = np.where(n[:, 2:] < 0., -n, n)
    tone = np.array([.0260, .0195, .0205])*np.exp(.9*(tint-.5)+.6*(noise(p, 60., 952)-.5)+.5*(noise(p, 2.4, 953)-.5))[:, None]
    ids = np.arange(len(x)).reshape(shape)
    ok = keep[:-1, :-1] & keep[1:, 1:]
    a, b, c, d = ids[:-1, :-1][ok], ids[1:, :-1][ok], ids[1:, 1:][ok], ids[:-1, 1:][ok]
    f = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    q = z3.reshape(-1, 3)
    turn = np.cross(q[f[:, 1]]-q[f[:, 0]], q[f[:, 2]]-q[f[:, 0]])[:, 2] < 0.
    f[turn] = f[turn][:, ::-1]
    use, f = np.unique(f, return_inverse=True)
    mesh = kit.Mesh()
    mesh.add(q[use], n[use], q[use, :2], tone[use], 'plain', f.reshape(-1, 3), 1.)
    return mesh


def view_columns():
    return FAR[:, 0]
