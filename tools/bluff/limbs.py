"""The trees of the scene, from the lines that trace.py read.

The trees of the photograph keep their places in it: every limb is laid along
the lines of sight, nearer or farther than its trunk. Whole trees from the sheet
stand free, so their limbs are turned round the wood they grow from. In both,
what grows begins on the middle of what carries it. Nothing floats."""
import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

import kit
import spur
import trace
import trunks
import view
from weather import noise

# Trees round the photographer, where nothing is known but that a wood goes on:
# place, thickness, which tree of the sheet, height, species.
AROUND = [
    (2.55, -3.15, .43, 3, 16., 'Chestnut Oak'), (-2.60, -2.75, .55, 0, 19., 'Chestnut Oak'), (-1.75, -5.6, .37, 1, 17., 'Northern Red Oak'),
    (-3.1, -6.3, .24, 1, 14., 'White Oak'), (4.6, -6.1, .21, 5, 13., 'Black Oak'), (4.7, -3.9, .12, 2, 8., 'American Beech'), (-6.0, -4.1, .10, 1, 8.5, 'American Beech'),
    (-7.9, .55, .42, 4, 16.5, 'Black Oak'), (-9.9, .1, .33, 0, 17., 'Northern Red Oak'), (-6.9, -3.0, .15, 2, 9., 'American Beech'), (-8.8, -6.2, .16, 1, 11., 'American Beech'),
    (-12.6, -7.0, .58, 0, 20., 'Chestnut Oak'), (-12.4, -4.2, .40, 4, 17., 'White Oak'), (5.5, -1.1, .31, 5, 15., 'White Oak'), (6.3, -3.4, .43, 4, 17., 'Northern Red Oak'),
    (8.4, -5.0, .30, 3, 15., 'Black Oak'), (10.4, -9.0, .19, 1, 13., 'White Oak'), (14.5, -13.5, .50, 0, 19., 'Chestnut Oak')]
# Where the oaks have kept a few brown leaves: column, row, reach.
KEPT = ((998, 45, 34), (986, 455, 30), (1392, 262, 44), (1378, 292, 34), (1330, 205, 26), (118, 610, 22), (700, 120, 20))


GAP = .004                      # metres that may lie between two surfaces


def loose(kept, ground):
    """The pieces that hang on nothing. A piece begins on what carries it."""
    a = np.concatenate([p[:-1] for p, _ in kept])
    b = np.concatenate([p[1:] for p, _ in kept])
    ra, rb = np.concatenate([r[:-1] for _, r in kept]), np.concatenate([r[1:] for _, r in kept])
    own = np.concatenate([np.full(len(p)-1, k) for k, (p, _) in enumerate(kept)])
    # points on every piece of a line, close enough to find the nearest one
    many = np.maximum(np.ceil(np.linalg.norm(b-a, axis=1)/.05).astype(int), 1)
    which = np.repeat(np.arange(len(a)), many)
    t = (np.arange(len(which))-np.repeat(np.cumsum(many)-many, many)+.5)/many[which]
    tree = cKDTree(a[which]+(b-a)[which]*t[:, None])
    start = np.array([p[0] for p, _ in kept])
    _, near = tree.query(start, k=24, workers=-1)
    s = which[np.minimum(near, len(which)-1)]
    d = b[s]-a[s]
    u = np.clip(((start[:, None]-a[s])*d).sum(-1)/np.maximum((d*d).sum(-1), 1e-12), 0., 1.)
    far = np.linalg.norm(start[:, None]-a[s]-d*u[..., None], axis=-1)-(ra[s]*(1.-u)+rb[s]*u)
    first = np.array([r[0] for _, r in kept])
    me = np.arange(len(kept))
    on = (far-first[:, None] < GAP) & (own[s] != me[:, None])
    i, j = np.nonzero(on)
    low = np.array([p[p[:, 2].argmin()] for p, _ in kept])
    foot = low[:, 2]-ground(low[:, 0], low[:, 1]) < .02
    _, part = connected_components(coo_matrix((np.ones(len(i)), (i, own[s[i, j]])), (len(kept), len(kept))), False)
    held = np.zeros(part.max()+1, bool)
    held[part[foot]] = True
    return np.flatnonzero(~held[part])


def tidy(p, w):
    """A line of pixels without its steps and curls. Its two ends stay."""
    if len(p) < 5:
        return p, w
    straight = p[0]+(p[-1]-p[0])*np.linspace(0., 1., len(p))[:, None]
    off = p-straight
    # Turned over at both ends, so that what is smoothed is nothing there.
    odd = np.concatenate([-off[:0:-1], off, -off[-2::-1]])
    off = gaussian_filter1d(odd, min(5.+.045*len(p), 14.)+.6*float(w[0] if len(p) > 80 else 0.), axis=0)[len(p)-1:2*len(p)-1]
    return straight+off, gaussian_filter1d(w, 4., mode='nearest')


def curls(q):
    """Has the way through the dark wandered instead of following wood?"""
    p = q['p']
    long = float(np.hypot(*np.diff(p, axis=0).T).sum())
    return np.hypot(*(p[-1]-p[0])) < .58*long


def dressed(lines):
    """What ends goes on into the longest limb that grows out of its end, and
    every line knows its children."""
    lines = [dict(q, p=q['p'].copy(), w=q['w'].copy(), of=[]) for q in lines]
    for k, q in enumerate(lines):
        if q['parent'] >= 0:
            lines[q['parent']]['of'].append(k)

    def course(p):
        d = p[-1]-p[0]
        return d/max(float(np.hypot(*d)), 1e-6)
    todo = [k for k, q in enumerate(lines) if q['parent'] < 0]
    while todo:
        k = todo.pop()
        q = lines[k]
        while not q.get('broken'):
            n = len(q['p'])
            ahead = course(q['p'][-40:]) if n > 6 else np.array([-1., 0.])
            heirs = [j for j in q['of'] if lines[j]['at'] >= n-max(6, min(n//5, 32)) and course(lines[j]['p'][:60])@ahead > (.55 if n > 6 else -1.)]
            if not heirs:
                break
            heir = max(heirs, key=lambda j: len(lines[j]['p'])*float(np.mean(lines[j]['w'][:60])))
            h, cut = lines[heir], min(lines[heir]['at'], n-1)
            q['of'].remove(heir)
            for j in q['of']:
                lines[j]['at'] = min(lines[j]['at'], cut)
            for j in h['of']:
                lines[j]['at'] += cut
            q['of'] += h['of']
            if n == 1:
                q['w'] = h['w'][:1]
            q['p'] = np.concatenate([q['p'][:cut+1], h['p'][1:]])
            # It gets thin slowly, whatever the narrow line in the picture says.
            slow = q['w'][cut]*np.exp(-np.arange(1, len(h['w']))/max(14.*q['w'][cut], 60.))
            q['w'] = np.concatenate([q['w'][:cut+1], np.minimum(np.maximum(h['w'][1:], slow), q['w'][cut])])
        p, n, keep = q['p'], len(q['p']), []
        for j in q['of']:
            c = lines[j]
            m = len(c['p'])
            c['parent'] = k
            if curls(c) and m < 170:
                continue
            # What is short is thin too: a limb as thick as it is long was never there.
            most = min(m/15., .62*float(q['w'][min(c['at'], n-1)]) if m < 260 else 1e9)
            c['w'] = c['w']*min(1., max(most, 1.)/max(float(c['w'][:12].max()), 1e-6))
            keep.append(j)
        q['of'] = keep
        q['p'], q['w'] = tidy(p, q['w'])
        todo += keep
    return lines


def turned(m, axis, angle):
    k = np.array([[0., -axis[2], axis[1]], [axis[2], 0., -axis[0]], [-axis[1], axis[0], 0.]])
    return (np.eye(3)+np.sin(angle)*k+(1.-np.cos(angle))*k@k)@m


class Wood:
    """Collects lines with their thickness and makes round wood of them."""

    def __init__(self):
        self.lines = []                             # points, radii, species, seed
        self.fine = []                              # where a leaf may still hang

    def add(self, p, r, sp):
        self.lines.append((p, np.maximum(r, .0011), sp))

    def twigs(self, rng, share=1., long=.17):
        """The last twigs, finer than the picture could show them."""
        more = []
        for p, r, sp in self.lines:
            if r[-1] > .012 or len(p) < 3:
                continue
            s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            many = rng.poisson(share*s[-1]/.15)
            if not many:
                continue
            at = np.append(s[-1]*(.12+.88*rng.random(many)), s[-1])
            q = np.stack([np.interp(at, s, p[:, k]) for k in range(3)], 1)
            back = np.maximum(at-.03, 0.)
            t = kit.unit(q-np.stack([np.interp(back, s, p[:, k]) for k in range(3)], 1)+1e-9)
            thick = np.interp(at, s, r)
            for a, d, w in zip(q, t, thick):
                if w > .010:
                    continue
                far = long*rng.uniform(.35, 1.7)
                go = kit.unit(d+rng.normal(0., .50, 3)+[0., 0., .22])
                bend = kit.unit(go+rng.normal(0., .30, 3)+[0., 0., .12])
                line = np.array([a, a+go*.45*far, a+go*.45*far+bend*.55*far])
                more.append((line, np.array([min(.85*w, .0030), .0021, .0013]), sp))
                if far > .16:                       # and one more on it
                    side = kit.unit(go+rng.normal(0., .75, 3))
                    more.append((np.array([line[1], line[1]+side*.22*far, line[1]+side*.22*far+bend*.24*far]), np.array([.0019, .0015, .0011]), sp))
        self.lines += more

    def mesh(self, mesh, coarse=1., carried=(), ground=lambda x, y: 0.*x):
        """All of it that hangs on something, lines with as many points together."""
        counts = np.array([2, 3, 4, 5, 6, 8, 11, 15, 21, 30, 44, 64, 90, 128])
        groups, ready = {}, []
        for p, r, sp in self.lines:
            s = np.r_[0., np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            if s[-1] < .004:
                continue
            # One can come so near to any tree that its limbs must not have corners.
            stout = coarse > 1.2 and float(r[0]) > .011
            step = np.clip(3.2*float(np.mean(r)), .03, .16)*(.62 if stout else coarse)
            n = int(counts[min(np.searchsorted(counts, s[-1]/step+1.), len(counts)-1)])
            q = np.linspace(0., s[-1], n)
            thick = float(r[0])
            around = 14 if thick > .06 else 10 if thick > .025 else 7 if thick > .010 else 5 if thick > .004 else 3
            if coarse > 1.2 and not stout:
                around = max(3, around-3)
            if stout and len(p) > 8:
                soft = gaussian_filter1d(p, 3., axis=0, mode='nearest')
                p = p+(soft-p)*np.minimum(1., np.minimum(s, s[-1]-s)/.3)[:, None]
            ready.append(((trunks.BARK[sp], n, around), np.column_stack([np.interp(q, s, p[:, k]) for k in range(3)]+[np.interp(q, s, r)])))
        gone = set(loose([(a[:, :3], a[:, 3]) for _, a in ready]+list(carried), ground))
        for k, (kind, a) in enumerate(ready):
            if k not in gone:
                groups.setdefault(kind, []).append(a)
        for number, ((kind, n, around), many) in enumerate(sorted(groups.items())):
            a = np.array(many)
            trunks.tubes(mesh, a[..., :3], a[..., 3], np.array(trunks.TONE[kind])*.92, kind, around, 11+number)


def free(wood, lines, root, start, m, scale, rng, sp, stout=1., spread=.75, first=True, hangs=1.):
    """A line of the sheet with all that grows from it, set down in the open.
    m takes the two directions of the sheet to those of the scene."""
    q = lines[root]
    flat = np.column_stack([q['p'][:, 1], -q['p'][:, 0]])
    p = start+(flat-flat[0])@m.T*scale
    r = .5*q['w']*scale
    r = r*(1.+(stout-1.)*np.sqrt(np.clip(r/max(r[0], 1e-6), 0., 1.)))
    # as nothing in a picture shows how it winds in depth
    s = np.linspace(0., 1., len(p))
    long = float(np.linalg.norm(np.diff(p, axis=0), axis=1).sum())
    out = np.cross(m[:, 0], m[:, 1])
    p = p+out*(np.sin(s*rng.uniform(2., 5.))*rng.normal(0., .05)*long*s)[:, None]
    if hangs < 1.:
        # Turned to the side, what stood upright on the sheet would hang down.
        fall = np.diff(p[:, 2])
        p[1:, 2] = p[0, 2]+np.cumsum(np.where(fall < 0., hangs*fall, fall))
    r[-max(len(r)//4, 1):] *= np.linspace(1., .5, max(len(r)//4, 1))
    done = [(p, r, first)]
    for c in q['of']:
        at = min(lines[c]['at'], len(p)-1)
        a, b = max(at-6, 0), min(at+6, len(p)-1)
        axis = kit.unit(p[b]-p[a]+1e-12)
        angle = rng.uniform(0., 2.*np.pi) if first else rng.normal(0., spread)
        grown = free(wood, lines, c, p[at], turned(m, axis, angle), scale, rng, sp, stout, spread, False, hangs)
        q_, r_, _ = grown[0]
        if r_[0] > .3*r[at]:                        # a stout one swells out of the wood below
            low = max(at-int(3.*r_[0]/max(float(np.linalg.norm(axis))*scale, 1e-6)), 0)
            grown[0] = np.vstack([p[low], .5*(p[low]+p[at])+.25*(q_[min(6, len(q_)-1)]-p[at]), q_[1:]]), np.r_[.25*r_[0], .72*r_[0], r_[1:]], False
        done += grown
    if first:
        for a, b, trunk in done:
            if not trunk:
                wood.add(a, b, sp)
    return done


class Forms:
    """The whole trees of the sheet."""

    def __init__(self, file):
        self.lines = dressed(trace.unpacked(file, 'sheet'))
        self.roots = [k for k, q in enumerate(self.lines) if q['parent'] < 0]
        for k in self.roots:                        # lobes of the roots are made with the bark
            q = self.lines[k]
            q['of'] = [c for c in q['of'] if q['p'][0, 0]-self.lines[c]['p'][:, 0].min() > 120. and (len(self.lines[c]['p']) > 130 or self.lines[c]['of'])]
        self.limbs = [c for k in self.roots for c in self.lines[k]['of'] if len(self.lines[c]['p']) > 150 and self.lines[c]['w'][0] > 5.]

    def tree(self, wood, k, place, high, thick, seed, sp, hangs=1.):
        """Returns its trunk; the rest is in the wood."""
        rng = np.random.default_rng(seed)
        root = self.roots[k]
        q = self.lines[root]
        scale = high/float(q['p'][0, 0]-min(self.lines[j]['p'][:, 0].min() for j in range(len(self.lines)) if self.lines[j]['tree'] == q['tree']))
        a = rng.uniform(0., 2.*np.pi)
        m = np.array([[np.cos(a), 0.], [np.sin(a), 0.], [0., 1.]])
        own = float(np.median(q['w'][:80]))*scale
        p, r, _ = free(wood, self.lines, root, np.asarray(place, float), m, scale, rng, sp, thick/own, hangs=hangs)[0]
        return p, r

    def graft(self, wood, at, toward, r, rng, sp, most=5.):
        """A limb of the sheet goes on where the picture ends."""
        c = self.limbs[rng.integers(len(self.limbs))]
        q = self.lines[c]
        scale = min(2.*r/float(np.median(q['w'][:20])), most/len(q['p']))
        k = min(40, len(q['p'])-1)
        t = kit.unit(np.array([q['p'][k, 1]-q['p'][0, 1], q['p'][0, 0]-q['p'][k, 0]]))
        toward = kit.unit(toward)
        side = kit.unit(np.cross(toward, kit.unit(rng.normal(size=3))))
        # t goes to toward, what stands across it on the sheet to side
        m = np.outer(toward, t)+np.outer(side, [-t[1], t[0]])
        for p, w, _ in free(wood, self.lines, c, np.asarray(at, float), m, scale, rng, sp, first=False):
            wood.add(p, w, sp)


def sight(p, depth):
    return view.at_depth(p[:, 1], p[:, 0], depth)


def rooted(p, r):
    """Down to the ground, wherever the picture hid the foot."""
    g = float(spur.height(p[0, 0], p[0, 1]))
    d = kit.unit(p[min(8, len(p)-1)]-p[0]+[0., 0., 1e-6])
    if p[0, 2] < g+.10:
        return np.vstack([p[0]-d*.30, p]), np.r_[r[0]*1.02, r]
    drop = p[0, 2]-g+.28
    many = max(int(drop/.35), 2)
    down = np.linspace(1., 0., many, endpoint=False)[:, None]
    foot = p[0]-[0., 0., 1.]*down*drop-(d*[1., 1., 0.])*np.sin(down*1.5)*.10*drop
    return np.vstack([foot, p]), np.r_[r[0]*(1.+.10*down[:, 0]*drop**.5), r]


def of_photo(file, forms):
    """Trunks near the eye, with the size and shape of their bark, and the wood
    that they carry."""
    lines = trace.unpacked(file, 'photo')
    for k, s in enumerate(view.STEMS):
        lines[k]['broken'] = s.broken
    lines = dressed(lines)
    wood, near, rng = Wood(), [], np.random.default_rng(20261226)
    edge = lambda x: float(np.interp(x, *np.array(view.EDGE, float).T))
    kinds = list(trunks.BARK)[:6]
    put = [None]*len(lines)
    top = min(float(q['p'][:, 0].min()) for q in lines)
    order = [k for k, q in enumerate(lines) if q['parent'] < 0]
    for k in order:                                 # a mother before her children
        order += lines[k]['of']
        q = lines[k]
        p, w = q['p'], q['w']
        if q['parent'] < 0:
            if k < len(view.STEMS):
                s = view.STEMS[k]
                depth = float(view.ground(*s.line[0, :2])[1]) if s.depth is None else s.depth
                sp, slope = s.kind, 0.
            else:
                s = None
                if not q['of'] and len(p) < 25:
                    continue
                w = np.minimum(w, 13.)
                x = float(p[0, 1])
                depth = max(float(view.ground(x, edge(x))[1])+.5+5.5*rng.random()**1.5, min(.055*view.FOCAL/float(w[0]), 15.))
                sp, slope = kinds[2+rng.integers(4)], rng.normal(0., .10)
            start, turn = depth, 0.
        else:
            mother = put[q['parent']]
            if mother is None:                      # a foot that is no tree
                continue
            at = min(q['at'], len(mother['d'])-1)
            start, sp, s = float(mother['d'][at]), mother['sp'], None
            slope = float(np.clip(.45*mother['slope']+rng.normal(0., .60), -1.3, 1.3))
            turn = rng.uniform(1.5, 4.)
            # Before the dark ridge and the glitter nobody can tell how thick a twig is.
            low = np.clip((p[:, 0]-560.)/60., 0., 1.)
            w = np.maximum(w*(1.-low)+np.minimum(w, 4.2)*low, .95)
        # Along the line of sight it may go nearer or farther: nobody can tell.
        ray = np.linalg.norm(view.rays(p[:, 1], p[:, 0]), axis=1)
        step = np.linalg.norm(np.diff(sight(p, np.full(len(p), start)), axis=0), axis=1)
        s_ = np.r_[0., np.cumsum(step)]
        if q['parent'] < 0:
            much = np.clip(p[0, 0]-p[:, 0]-(p[0, 0]+30. if k < len(view.STEMS) else 0.), 0., None)
            d = start+rng.normal(0., .10)*much*start/view.FOCAL/ray+slope*s_/ray
        else:
            d = start+(slope*s_+.10*s_*np.sin(turn*s_))/ray
        d = np.maximum(d, .75)
        P = sight(p, d)
        if q['parent'] >= 0:
            P = P+(mother['p'][at]-P[0])*np.exp(-np.arange(len(P))/25.)[:, None]
        r = .5*w*d/view.FOCAL/np.sqrt(1.+((p[:, 1]-.5*view.WIDE)/view.FOCAL)**2)
        tail = max(len(r)//4, 1)
        put[k] = dict(p=P, d=d, sp=sp, slope=slope, pixels=p)
        cut = p[-1, 1] < 14. or p[-1, 1] > view.WIDE-14. or p[-1, 0] < top+45.
        broken = s is not None and s.broken
        if (cut or p[-1, 0] < 0.) and r[-1] > (.0035 if cut else .010) and not broken:
            forms.graft(wood, P[-1], P[-1]-P[max(len(P)-25, 0)]+[0., 0., .10], float(r[-1]), rng, sp)
        else:
            r = r.copy()
            if not broken and len(p) > 60 and r[-1] > .004:
                # Where the picture loses the top it still branches.
                t = P[-1]-P[max(len(P)-40, 0)]
                for much in (.80, .60, .50):
                    forms.graft(wood, P[-1], kit.unit(t)+rng.normal(0., .30, 3), much*float(r[-1]), rng, sp, 1.8)
                tail = max(len(r)//20, 1)
            r[-tail:] *= np.linspace(1., .45, tail)
        if q['parent'] >= 0 and r[0] > .0035 and p[:, 0].min() < 640. and s_[-1] > .5:
            # The finest wood of a crown is a mesh that no picture shows whole.
            for at in np.flatnonzero(rng.random(len(P)) < np.gradient(s_)/.62):
                if at > .15*len(P) and r[at] > .0022:
                    t = kit.unit(P[min(at+8, len(P)-1)]-P[max(at-8, 0)])
                    forms.graft(wood, P[at], t+rng.normal(0., .60, 3)+[0., 0., .25], min(.7*float(r[at]), .007), rng, sp, 1.1)
        if q['parent'] >= 0:
            wood.add(P, r, sp)
            for x, y, reach in KEPT:
                on = np.hypot(p[:, 1]-x, p[:, 0]-y) < reach
                if on.any() and r[on].min() < .012:
                    wood.fine += [(a, sp) for a in P[on][::14]]
            continue
        if s is not None and s.broken and P[0, 2] > 1.:
            # A broken stem high up comes out of the trunk beside it.
            others = np.concatenate([q[1] for q in near])
            root, thin = np.vstack([others[np.linalg.norm(others-P[0]+[0., 0., .12], axis=1).argmin()], P]), np.r_[r[0], r]
        else:
            root, thin = rooted(P, r)
        near.append((s, root, thin, sp, k))
        # Limbs to and from the eye. Above the photograph, so it stays as it is.
        if s is not None and not s.broken and thin[1] > .055:
            high = np.flatnonzero(p[:, 0] < -90.)
            for j in high[len(high)//8:len(high)*4//5:max(len(high)//7, 1)]:
                toward = np.array([rng.normal(0., .7), rng.choice([-1., 1.]), rng.uniform(.5, 1.1)])
                forms.graft(wood, P[j], toward, min(.45*float(r[j]), .05), rng, sp, 4.)
    return near, wood


def bark(mesh, s, line, thin, sp, seed, near=True):
    """A trunk with bark, as finely as its distance asks. Returns what it stands on."""
    pick = np.unique(np.r_[np.arange(0, len(line), 14), len(line)-1])
    line, thin = line[pick], np.maximum(thin[pick], .004)
    size = float(np.median(thin[:max(len(thin)//5, 2)]))
    rough = (s.relief if s is not None and s.relief else .0022) if near else .0065 if size > .14 else .0035
    fine = 3.6 if not near else 4.4 if rough > .0065 else 3.2 if rough > .0035 else 2.4
    close = np.hypot(line[0][0], line[0][1]) < 6.6
    step = (.0042 if size > .15 else .0056 if size > .08 else .0065)*((1.25 if close else 2.2) if not near else 1. if s is not None and line[0][1] < 8.2 else 2.)
    cell = (.025, .19) if size > .12 else (.017, .12) if size > .06 else (.012, .08)
    kind = trunks.BARK[sp]
    broken = s is not None and s.broken
    name = s.name if s is not None else ''
    flare = (.0 if line[0][2] > 1. else .3) if broken else .85 if name == 'left' or not near and size > .2 else .60 if name in ('right', 'middle') or not near else .42
    trunks.stem(mesh, line, thin, seed, rough, fine=fine, step=step, flare=flare, broken=broken, tone=np.array(trunks.TONE[kind]), cell=cell)
    return line, thin-rough


def everything(file):
    """Two meshes and where he cannot walk through: trunks with bark, the rest."""
    forms = Forms(file)
    near, wood = of_photo(file, forms)
    trunk, rest, stops, feet = kit.Mesh(), kit.Mesh(), [], []
    for s, line, thin, sp, k in near:
        if thin[1] > .022 or s is not None:
            feet.append(bark(trunk, s, line, thin, sp, 500+k if s is None else s.seed))
        else:
            wood.add(line, thin, sp)
        if thin[1] > .03 and line[0, 2] < spur.height(line[0, 0], line[0, 1])+.5:
            stops.append((line[0, 0], line[0, 1], float(thin[1])+.02))
    for k, (x, y, thick, form, high, sp) in enumerate(AROUND):
        line, thin = rooted(*forms.tree(wood, form, (x, y, float(spur.height(x, y))), high, thick, 900+k, sp))
        feet.append(bark(trunk, None, line, thin, sp, 940+k, near=False))
        stops.append((x, y, .5*thick+.03))
    wood.twigs(np.random.default_rng(77), 1.1, .24)
    wood.mesh(rest, 1., feet, spur.height)
    return trunk, rest, stops, wood.fine, forms


def far_tree(forms, k):
    """One that stands many times in the wood behind."""
    wood, mesh, rng = Wood(), kit.Mesh(), np.random.default_rng(3100+k)
    sp = ('Chestnut Oak', 'Northern Red Oak', 'White Oak', 'Black Oak')[k % 4]
    high = rng.uniform(14.5, 19.)
    line, thin = forms.tree(wood, k % 6, (0., 0., 0.), high, high*rng.uniform(.017, .025), 3200+k, sp, .3)
    line, thin = np.vstack([[0., 0., -.35], line]), np.r_[thin[0], thin]
    foot = 1.+.75*np.exp(-np.maximum(line[:, 2], 0.)/.28)
    wood.add(line, thin*foot, sp)
    wood.twigs(rng, .45)
    wood.mesh(mesh, 1.5)
    return mesh
