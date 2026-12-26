"""Trunks with bark whose plates and furrows are really there, and the young trees
and bushes of TreeGen without their leaves."""
import json
import subprocess
import zlib
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

import kit
import spur
import view
from weather import noise, smooth

TREEGEN = 'D:/TreeGen'
HERE = Path(__file__).parent
BARK = {'Chestnut Oak': 'bark oak', 'Northern Red Oak': 'bark red oak', 'Black Oak': 'bark oak', 'White Oak': 'bark red oak',
        'American Beech': 'bark beech', 'Red Maple': 'bark maple', 'Northern Red Oak limb': 'bark red oak'}
TONE = {'bark oak': (.084, .062, .050), 'bark red oak': (.092, .069, .055), 'bark beech': (.132, .108, .092), 'bark maple': (.112, .088, .073)}
# the trees from whose bark the grain is taken, see maps.py
BARE = {'left': 'bark oak', 'right': 'bark red oak', 'sway': 'bark beech', 'bow': 'bark maple'}
# trees and bushes that stand many times on the slope and in the wood behind
YOUNG = {f'young-{k}': (sp, dict(height=h, radius=r, start=s, seed=700+31*k, trunkNoise=.16)) for k, (sp, h, r, s) in enumerate([
    ('Red Maple', 9.5, .055, .30), ('American Beech', 8.0, .050, .18), ('Red Maple', 11.5, .075, .36), ('Northern Red Oak', 10.5, .080, .30),
    ('American Hornbeam', 6.5, .045, .15), ('Red Maple', 7.0, .036, .22), ('White Oak', 12.0, .110, .32), ('American Beech', 5.2, .026, .10)])}
BRUSH = {f'brush-{k}': (sp, dict(height=h, radius=r, start=.04, seed=1700+17*k, trunkNoise=.2)) for k, (sp, h, r) in enumerate([
    ('American Beech', 2.6, .013), ('Red Maple', 3.1, .015), ('American Hornbeam', 2.1, .012), ('Red Maple', 1.7, .009)])}
# the only green things on the slope
GREEN = {f'cedar-{k}': ('Eastern Redcedar', dict(green=True, height=h, radius=.035, seed=4100+k)) for k, h in enumerate((2.6, 1.9))}


def recipes():
    out = {}
    for s in view.STEMS:
        if s.name in BARE:
            p, r = s.axis()
            out['stem-'+s.name.replace(' ', '-')] = (s.kind, dict(height=s.high, radius=float(max(r[1], .02)), start=s.start, seed=s.seed))
    out.update(YOUNG)
    out.update(BRUSH)
    out.update(GREEN)
    return out


def grow(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    names = recipes()
    # four at a time; each keeps what has not changed
    jobs = []
    for k in range(4):
        part = dict(list(names.items())[k::4])
        file = folder/f'list-{k}.json'
        file.write_text(json.dumps(part))
        jobs.append(subprocess.Popen(['node', str(HERE/'trees.mjs'), TREEGEN, str(folder), str(file)]))
    assert not any(j.wait() for j in jobs)


class Tree:
    """A straight tree of TreeGen: z upwards, with its trunk told from the rest."""

    def __init__(self, file):
        b = Path(file).read_bytes()
        end = 8+int.from_bytes(b[4:8], 'little')
        head = json.loads(b[8:end])
        at, self.maps = end, []
        for t in head['materials'][0]['maps']:
            w, h = t['width'], t['height']
            self.maps.append(np.frombuffer(b, 'u1', 4*w*h, at).reshape(h, w, 4))
            at += 4*w*h
        for m in head['materials'][1:]:
            at += sum(4*t['width']*t['height'] for t in m['maps'])
        part = head['levels'][0]['parts'][0]
        n, i = part['n'], part['i']
        f4 = lambda k, off: np.frombuffer(b, '<f4', k*n, at+off*n).reshape(n, k).astype(float)
        self.p = f4(3, 0)[:, [0, 2, 1]]*[1., -1., 1.]
        self.n = f4(3, 12)[:, [0, 2, 1]]*[1., -1., 1.]
        self.tint, self.uv = f4(3, 24), f4(2, 36)
        self.f = np.frombuffer(b, '<u4', i, at+48*n).reshape(-1, 3).astype(int)
        g = self.f
        _, label = connected_components(coo_matrix((np.ones(2*len(g)), (g[:, :2].ravel(), g[:, 1:].ravel())), (n, n)), False)
        begin = np.r_[0, np.flatnonzero(np.diff(label))+1]
        size = np.diff(np.r_[begin, n])
        self.high = float(self.p[:, 2].max())
        # The trunk: 145 rings of 105 corners, the last of them where it began.
        k = int(np.argmax(size))
        self.stem = self._lines(begin[[k]], size[k], 105)
        # Limbs, branches and twigs are rows of rings too. What is left are the
        # roots, which stem() makes itself.
        self.lines = [self._lines(begin[size == many], many, ring) for many, ring in ((450, 25), (325, 25), (56, 8), (16, 4)) if (size == many).any()]
        mid, rad = self.stem
        self.z, self.mid, self.rad = np.maximum.accumulate(mid[0, :, 2]+1e-6*np.arange(mid.shape[1])), mid[0, :, :2], rad[0]

    def _lines(self, begin, many, ring):
        p = self.p[begin[:, None]+np.arange(many)].reshape(len(begin), many//ring, ring, 3)[:, :, :-1]
        mid = p.mean(2)
        return mid, np.linalg.norm(p-mid[:, :, None], axis=3).mean(2)


def curve(line, count=200):
    """Evenly spaced points on a smooth line through the given ones, with their
    distance from the beginning."""
    from scipy.interpolate import PchipInterpolator
    line = np.asarray(line, float)
    s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(line[:, :3], axis=0), axis=1))]
    q = np.linspace(0., s[-1], count)
    return q, PchipInterpolator(s, line)(q)


def frames(p):
    """Directions along a line and two across it that do not twist."""
    t = kit.unit(np.gradient(p, axis=0))
    u = np.empty_like(t)
    u[0] = np.cross([0., 1., 0.] if abs(t[0, 1]) < .9 else [1., 0., 0.], t[0])
    u[0] /= np.linalg.norm(u[0])
    for k in range(1, len(t)):
        u[k] = u[k-1]-t[k]*(u[k-1]@t[k])
        u[k] /= np.linalg.norm(u[k])
    return t, u, np.cross(t, u)


def crooked(p, much, seed):
    """No twig of an oak is straight. The push depends on the place alone, so
    that what grows from a branch goes with it."""
    q = p.reshape(-1, 3)
    d = 0.
    for size, far in ((1.1, .085), (.36, .036), (.13, .0095)):
        d = d+far*2.*np.stack([noise(q, size, seed+j) for j in (0, 40, 80)], 1)-far
    return p+(d*np.asarray(much).reshape(-1, 1)).reshape(p.shape)


def finer(p, r, step, most=40):
    """The same lines through more points, on smooth curves."""
    from scipy.interpolate import CubicSpline
    k = p.shape[1]
    long = np.linalg.norm(np.diff(p, axis=1), axis=2).sum(1)
    many = int(np.clip(np.ceil(np.percentile(long, 80)/step), k, most))
    t, q = np.linspace(0., 1., k), np.linspace(0., 1., many)
    return CubicSpline(t, p, axis=1)(q), CubicSpline(t, r, axis=1)(q).clip(1e-4)


def calm(p, much=.085):
    """The limbs of the generator fold to and fro. These keep where they begin
    and end and their large bends."""
    from scipy.ndimage import gaussian_filter1d
    k = p.shape[1]
    straight = p[:, :1]+(p[:, -1:]-p[:, :1])*np.linspace(0., 1., k)[None, :, None]
    off = p-straight
    # Turned over at both ends, so that what is smoothed is nothing there.
    odd = np.concatenate([-off[:, :0:-1], off, -off[:, -2::-1]], 1)
    return straight+gaussian_filter1d(odd, much*k, axis=1)[:, k-1:2*k-1]


def along(p, r, step=.02, also=None):
    """Points close by each other on many lines, and how thick they are there, or
    what else is known of the points of the lines."""
    a, b, u, v = p[:, :-1].reshape(-1, 3), p[:, 1:].reshape(-1, 3), r[:, :-1].ravel(), r[:, 1:].ravel()
    many = np.maximum(np.ceil(np.linalg.norm(b-a, axis=1)/step).astype(int), 1)
    i = np.repeat(np.arange(len(a)), many)
    t = ((np.arange(len(i))-np.repeat(np.cumsum(many)-many, many)+.5)/many[i])[:, None]
    if also is not None:
        c, d = also[:, :-1].reshape(-1, 3), also[:, 1:].reshape(-1, 3)
        return c[i]+(d-c)[i]*t
    return a[i]+(b-a)[i]*t, u[i]+(v-u)[i]*t[:, 0]


def tubes(mesh, p, r, tone, kind, around, seed):
    """Many round things along lines with the same number of points."""
    n, k = p.shape[:2]
    t = kit.unit(np.gradient(p, axis=1))
    up = np.where(abs(t[:, :1, 2:]) > .85, [[[1., 0., 0.]]], [[[0., 0., 1.]]])
    u = np.empty_like(t)
    u[:, 0] = kit.unit(np.cross(up[:, 0], t[:, 0]))
    for j in range(1, k):
        u[:, j] = kit.unit(u[:, j-1]-t[:, j]*(u[:, j-1]*t[:, j]).sum(-1, keepdims=True))
    v = np.cross(t, u)
    a = np.linspace(0., 2.*np.pi, around+1)
    ring = np.cos(a)[None, None, :, None]*u[:, :, None]+np.sin(a)[None, None, :, None]*v[:, :, None]
    q = p[:, :, None]+ring*r[:, :, None, None]
    s = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(p, axis=1), axis=2), 1)], 1)
    turns = np.maximum(np.rint(2.*np.pi*r.mean(1)/.5), 1.)*.5                     # the chart closes round the stem
    uv = np.stack(np.broadcast_arrays(a[None, None]/(2.*np.pi)*turns[:, None, None], s[:, :, None]*.8), -1)
    uv = uv+np.random.default_rng(seed).uniform(0., 1., (n, 1, 1, 2))*[0., 1.]
    i, j = (w.ravel() for w in np.meshgrid(np.arange(k-1), np.arange(around), indexing='ij'))
    c = i*(around+1)+j
    f = np.concatenate([np.stack([c, c+1, c+around+2], 1), np.stack([c, c+around+2, c+around+1], 1)])
    shade = np.exp(.5*(noise(p.reshape(-1, 3), 1.3, 3000+seed % 97)-.5)).reshape(n, k, 1, 1)
    # thin wood is younger, smoother and redder than the old
    thin = smooth((.012-r)/.010)[..., None, None]
    rgb = (np.asarray(tone)*(1.-thin)+np.array([.118, .086, .066])*thin)*shade
    mesh.add(q, ring, uv, np.broadcast_to(np.clip(rgb, .004, .6), q.shape), kind, (f[None]+k*(around+1)*np.arange(n)[:, None, None]).reshape(-1, 3), .93)


def spread_over(line, thin, tree):
    """Takes places round the middle of a straight tree to those round a line."""
    s, c = curve(np.column_stack([line, thin]))
    p, r = c[:, :3], c[:, 3]
    t, u, v = frames(p)
    k = s[-1]/tree.z[-1]

    def go(q, turn, wide):
        shape = q.shape
        q = q.reshape(-1, 3)
        at = np.clip(q[:, 2], 0., tree.z[-1])
        own = np.stack([np.interp(at, tree.z, tree.mid[:, j]) for j in (0, 1)], 1)
        e = q[:, :2]-own
        d = np.hypot(e[:, 0], e[:, 1])
        r0, r1 = np.interp(at, tree.z, tree.rad), np.interp(at*k, s, r)
        out = np.where(d < r0, d*r1/r0, r1+(d-r0)*k*wide)/np.maximum(d, 1e-9)
        co, si = np.cos(turn), np.sin(turn)
        x, y = (e[:, 0]*co-e[:, 1]*si)*out, (e[:, 0]*si+e[:, 1]*co)*out
        pick = lambda w: np.stack([np.interp(at*k, s, w[:, j]) for j in range(3)], 1)
        T, U, V = (kit.unit(pick(w)) for w in (t, u, v))
        return (pick(p)+x[:, None]*U+y[:, None]*V+((q[:, 2]-at)*k)[:, None]*T).reshape(shape), d.reshape(shape[:-1])
    return go, k


def grown(mesh, tree, kind, line=None, thin=None, trunk=True, turn=0., wide=1., seed=0, dark=1., crook=1., slim=.62, share=1., limbs=1., fine=1.):
    """Puts a tree of TreeGen into the mesh, along a line if there is one. Its
    branches are made anew, thinner and crooked. Of its limbs and of its twigs
    only a share may stay. Returns the tips."""
    tone = np.array(TONE[kind])*dark
    if line is None:
        line, thin = np.column_stack([tree.mid, tree.z]), tree.rad
    go, k = spread_over(line, thin, tree)
    rng = np.random.default_rng(seed)
    tips = []
    if trunk:
        s, c = curve(np.column_stack([line, thin]), 70)
        q = crooked(c[None, :, :3], np.minimum(s/1.5, 1.)*crook*.55, seed)
        r = c[None, :, 3]
        if s[-1] > 4.:                                  # it widens to its roots
            r = r*(1.+.55*np.exp(-s/.10))
        tubes(mesh, q, r, tone, kind, 14 if c[:, 3].max() > .03 else 9, seed)
    from scipy.spatial import cKDTree
    # Points on everything that stays. What grew from a lost limb goes too.
    # What is left has to begin on the middle of what carries it.
    # The last three say how far it has moved from where the generator had it.
    held = [np.column_stack(along(q, r))] if trunk else [np.column_stack(along(np.asarray(line)[None], np.asarray(thin)[None]))]
    held[0] = np.column_stack([held[0], 0.*held[0][:, :3]])
    for p, r in sorted(tree.lines, key=lambda it: -it[0].shape[1]):
        heavy = p.shape[1] >= 10
        some = limbs if heavy else share
        on = rng.random(len(p)) < some
        p, r = p[on], r[on]
        if not len(p):
            continue
        p, r = finer(p, r, (.075 if heavy else .055)*fine/k, int(40/fine))
        q, d = go(p, turn, wide)
        q = crooked(q, np.minimum(d*k/.5, 1.).ravel()*crook, seed)
        r = np.maximum(r*k*(slim if heavy else slim+.10), .0009)
        r = np.minimum(r, .42*float(np.max(thin)))
        old = np.concatenate(held)
        gap, which = cKDTree(old[:, :3]).query(q[:, 0])
        on = gap < 2.*old[which, 3]+.045
        q, r, which = q[on], r[on], which[on]
        if not len(q):
            continue
        fade = np.exp(-4.*np.linspace(0., 1., q.shape[1]))
        q = q+(old[which, :3]-q[:, 0])[:, None]*fade[None, :, None]
        r = np.minimum(r, np.maximum(old[which, 3], .0009)[:, None])
        # It goes with what carries it, and becomes calmer itself.
        now = calm(q+old[which, None, 4:], .085 if heavy else .13)
        free = np.minimum(np.linspace(0., 4., q.shape[1]), 1.)
        now = crooked(now, np.tile(free, len(now))*crook*.35, seed)
        place, stout = along(q, r)
        held.append(np.column_stack([place, stout, along(q, r, also=now-q)]))
        q = now
        tubes(mesh, q, r, tone, kind, 8 if heavy else 5 if p.shape[1] >= 7 and r.max() > .004 else 3, seed+p.shape[1])
        tips.append(q[:, -1])
    return np.concatenate(tips)


def bark(a, z, r, seed, cell=(.026, .115)):
    """How far the bark stands out at an angle and a height, from nought in the
    furrows to one on the plates, and a shade for every plate. Deep furrows run
    up the stem, part and meet again. Shallow cracks go across the ridges."""
    from wood import dice
    round_ = 2.*np.pi*r
    many = max(int(round(float(np.median(round_))/cell[0])), 5)
    q = np.stack([np.cos(a)*r, np.sin(a)*r, z], 1)
    long = q*[1., 1., .30]
    x = a/(2.*np.pi)*many+1.5*(noise(long, .085, seed)-.5)+.55*(noise(long, .026, seed+1)-.5)
    y = z/cell[1]+.7*(noise(q, .05, seed+2)-.5)
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    best, second, which = np.full(len(x), 9.), np.full(len(x), 9.), np.zeros(len(x))
    for u in (-1, 0, 1):
        for v in (-1, 0, 1):
            m, k = (i+u) % many, j+v
            cx = i+u+.5+.50*(dice(m, k, seed+5)-.5)
            cy = k+.5+.5*(m % 2)+.6*(dice(m, k, seed+6)-.5)
            # Only the sides of a ridge count, until it ends between two others.
            d = abs(x-cx)+1.1*np.maximum(abs(y-cy)-.46, 0.)
            first = d < best
            second = np.where(first, best, np.minimum(second, d))
            which = np.where(first, dice(m, k, seed+7), which)
            best = np.where(first, d, best)
    edge = smooth((second-best-.05)/.30)
    # across: every plate is broken at its own heights, and aslant
    s = z/(cell[1]*.36)+7.*which+.55*(x-np.floor(x))+.9*(noise(q, .03, seed+8)-.5)
    crack = smooth((abs((s+.5) % 1.-.5)-.035)/.10)
    crack = 1.-(1.-crack)*(dice(np.floor(s+.5).astype(int), (which*997.).astype(int), seed+9) < .72)
    grain, crumbs = noise(q*[1., 1., .35], .006, seed+3)-.5, noise(q, .011, seed+4)-.5
    high = edge*(.86+.30*(which-.5)-.34*(1.-crack)+.16*grain+.20*crumbs)+.12*crumbs*(1.-edge)
    return high, which, edge*(.55+.45*crack)


def stem(mesh, line, thin, seed, relief, kind='crust', fine=5.2, step=.0042, flare=.35, broken=False, tone=None, cell=(.025, .19)):
    """A trunk along a line, with bark that is really furrowed. Above the metres
    called fine its rings lie further apart."""
    s, c = curve(np.column_stack([line, thin]), 400)
    long = s[-1]
    z = np.concatenate([np.arange(0., min(fine, long), step), np.arange(min(fine, long), long, 3.5*step), [long]])
    p = np.stack([np.interp(z, s, c[:, j]) for j in range(3)], 1)
    r = np.interp(z, s, c[:, 3])
    t, u, v = frames(p)
    around = int(np.clip(2.*np.pi*r[len(r)//8]/step, 20, 340))
    a = np.linspace(0., 2.*np.pi, around, endpoint=False)
    A, Z = np.meshgrid(a, z)
    R = np.broadcast_to(r[:, None], A.shape)
    rng = np.random.default_rng(seed)
    toes, phase = rng.integers(4, 7), rng.uniform(0., 6.)
    foot = max(.95*float(np.median(r[:max(len(r)//8, 1)])), .07)
    root = (np.exp(-Z/foot)+.32*np.exp(-Z/(3.2*foot)))*flare*(1.+.50*np.cos(toes*A+phase)+.28*np.cos((toes-2)*A+2.*phase))
    slow = np.stack([np.cos(A)*R, np.sin(A)*R, Z*.4], -1).reshape(-1, 3)
    swell = 1.+.055*(noise(slow, .22, seed+11)-.5).reshape(A.shape)
    high, which, edge = (q.reshape(A.shape) for q in bark(A.ravel(), Z.ravel(), R.ravel(), seed % 5003, cell))
    out = R*(swell+root)+relief*(high-.75)
    q = p[:, None]+out[..., None]*(np.cos(A)[..., None]*u[:, None]+np.sin(A)[..., None]*v[:, None])
    if broken:
        # torn off aslant, with splinters of different length round a hollow
        w = np.cumsum(rng.normal(0., 1., around))
        w = w-np.linspace(0., w[-1], around)
        teeth = np.abs(np.sin(5.5*a+phase+.35*w))*.55+np.abs(np.sin(13.*a+w))*.30+.25*rng.random(around)
        torn = long-r[-1]*(2.3+1.9*np.cos(a-phase)-1.5*teeth*(1.2+.5*np.cos(a-phase)))-.004
        over = np.clip((Z-torn)/(.9*r[-1]), 0., 1.)[..., None]
        # what is above the tear folds inwards and down into the hollow
        lip = np.stack([np.interp(torn, z, p[:, k]) for k in range(3)], 1)
        side = np.cos(A)[..., None]*u[:, None]+np.sin(A)[..., None]*v[:, None]
        inner = lip[None]+side*(.86*R*(1.-over[..., 0]))[..., None]-t[:, None]*(over**1.5*r[-1]*1.3)
        q = np.where((Z > torn)[..., None], inner, q)
    n = np.cross(np.roll(q, -1, 1)-np.roll(q, 1, 1), np.gradient(q, axis=0))
    size = np.linalg.norm(n, axis=-1, keepdims=True)
    # Where splinters fold into a line they have no side of their own.
    n = np.where(size > 1e-10, n/np.maximum(size, 1e-10), np.cos(A)[..., None]*u[:, None]+np.sin(A)[..., None]*v[:, None])
    if np.mean((n*(q-p[:, None])).sum(-1)) < 0.:
        n = -n
    base = np.array(TONE['bark oak'] if tone is None else tone)
    q3 = q.reshape(-1, 3)
    shade = (.40+.68*edge)*np.exp(.35*(which-.5))*np.exp(.30*(noise(q3, .5, seed+12)-.5).reshape(A.shape))
    # A little green and grey grows on it near the ground.
    moss = smooth((noise(q3, .12, seed+13).reshape(A.shape)-.50)/.25)*np.exp(-Z/.9)*.30*edge
    rgb = base*shade[..., None]*(1.-moss[..., None])+np.array([.085, .095, .050])*moss[..., None]
    if broken:
        rgb = np.where((Z > torn-.02)[..., None], np.array([.24, .185, .125])*(.7+.5*which[..., None]), rgb)
    m, k = len(z), around
    i, j = np.meshgrid(np.arange(m-1), np.arange(k), indexing='ij')
    i, j = i.ravel(), j.ravel()
    e, g, h, o = i*k+j, i*k+(j+1) % k, (i+1)*k+(j+1) % k, (i+1)*k+j
    f = np.concatenate([np.stack([e, g, h], 1), np.stack([e, h, o], 1)])
    face = np.cross(q3[f[:, 1]]-q3[f[:, 0]], q3[f[:, 2]]-q3[f[:, 0]])
    turn = (face*n.reshape(-1, 3)[f[:, 0]]).sum(1) < 0.
    f[turn] = f[turn][:, ::-1]
    # The chart of the fine grain goes round without a seam that one could see.
    size = kit.METRES[kind]
    turns = max(int(round(2.*np.pi*float(np.median(r))/size)), 1)
    chart = np.stack([A/(2.*np.pi)*turns*size, Z], -1).reshape(-1, 2)
    # a second column where it closes
    last = np.arange(m)*k
    extra = len(q3)+np.arange(m)
    close = j == k-1
    both = np.r_[close, close]
    for col in range(3):
        on = both & (f[:, col] % k == 0)
        f[on, col] = extra[f[on, col]//k]
    q3 = np.concatenate([q3, q3[last]])
    n3 = np.concatenate([n.reshape(-1, 3), n.reshape(-1, 3)[last]])
    rgb = np.concatenate([rgb.reshape(-1, 3), rgb.reshape(-1, 3)[last]])
    chart = np.concatenate([chart, chart[last]+[turns*size, 0.]])
    mesh.add(q3, n3, chart, np.clip(rgb, .004, .6), kind, f, .95)


def lone(folder, name, sp, dark=1.):
    """A tree or bush that stands many times, as it grew."""
    mesh = kit.Mesh()
    tree = Tree(folder/f'{name}.treegen')
    small = tree.high < 4.
    grown(mesh, tree, BARK.get(sp, 'bark maple'), seed=zlib.crc32(name.encode()) % 997, dark=dark, crook=.5 if small else .9, share=.50 if small else .45, fine=.5)
    v = mesh.parts
    for part in v:
        part[:, 2] -= .06
    return mesh
