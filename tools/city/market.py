"""What stands in the Thursday Market, and the well."""
import numpy as np

import kit
import stone
import street
from kit import OAK, UP, unit
from weather import noise, smooth

TOP = .858                # the upper side of a board on its trestles
X, Y = np.array([1., 0., 0.]), np.array([0., 1., 0.])


def stall(goods, rng):
    """A board on trestles with what is sold there on it. Who buys stands at
    negative y, who sells at positive y."""
    mesh = street.table(rng, 2.4, .8)
    if goods in ('bread', 'cheese', 'cloth', 'candles'):
        spread(mesh, rng)
    globals()[goods](mesh, rng)
    return mesh


CLOTHS = np.array([[.50, .45, .34], [.35, .28, .17], [.27, .215, .13], [.36, .335, .28], [.27, .155, .085]])


def awning(rng, kind, long=2.4):
    """Coarse cloth tied over four poles. It hangs between them. Each stall has
    one of its own."""
    mesh = kit.Mesh()
    p = np.array([(x, y, h+rng.normal(0., .045)) for x in (-.5*long, .5*long) for y, h in ((-.62, 2.02), (.55, 2.35))])
    foot = p*[1., 1., 0.]+np.concatenate([rng.normal(0., .025, (4, 2)), np.full((4, 1), -.05)], 1)
    kit.rods(mesh, foot, p+UP*.06, .024, OAK*1.05, 'bark', 9, rng=rng)
    kit.rods(mesh, p[[0, 1]]-X*.07, p[[2, 3]]+X*.07, .02, OAK*1.05, 'bark', 9, rng=rng)
    n, m = 33, 21
    s, t = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 1., m), indexing='ij')
    lift = p[0, 2]*(1.-s)+p[2, 2]*s
    back = p[1, 2]*(1.-s)+p[3, 2]*s
    a = rng.uniform(0., 6., 6)
    x = (s-.5)*(long+.06)
    y = -.62+1.17*np.clip(t*1.16-.16, 0., 1.)-.02*np.clip(1.-t/.138, 0., 1.)
    sag = np.sin(np.pi*np.clip(t*1.16-.16, 0., 1.))
    z = lift+(back-lift)*np.clip(t*1.16-.16, 0., 1.)+.022
    slack = rng.uniform(.6, 2.)
    z = z-sag*(slack*(.05+.05*np.sin(np.pi*s))+.012*np.sin(9.*s+a[0])+.008*np.sin(17.*s+a[1]))
    hem = np.clip(1.-t/.138, 0., 1.)
    z = z-hem*(.17+.02*np.sin(7.*s+a[2])+.012*np.sin(23.*s+a[3]))
    y = y-hem*(.012+.022*np.sin(19.*s+a[4])+.012*np.sin(41.*s+a[5]))
    q = np.stack([x, y, z], -1)
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
    w = (i*m+j).ravel()
    f = np.concatenate([np.stack([w, w+m, w+m+1], 1), np.stack([w, w+m+1, w+1], 1)])
    tone = kit.paint(CLOTHS[kind], rng, 1, .12, .03)[0]
    # rain and dust have left their edges on it, and one breadth is newer
    old = .84+.16*np.sin(5.*s+a[0])*np.sin(3.*t+a[1])
    seam = rng.uniform(.15, .55)
    old = old*np.where((s > seam) & (s < seam+.29) & (rng.random() < .7), rng.uniform(.72, 1.3), 1.)*(1.-.22*sag)
    # a patch sewn on
    at = rng.uniform(.1, .7, 2)
    old = old*np.where((abs(s-at[0]-.06) < .06) & (abs(t-at[1]-.1) < .10), rng.uniform(.6, 1.25), 1.)
    # The cloth has two sides.
    for side in (1., -1.):
        g = f if side > 0. else f[:, ::-1]
        mesh.add(q+normal*side*.0012, normal*side, np.stack([x, y+z], -1)*3., tone*old[..., None], 'linen', g, .95)
    for k in range(4):
        # cords round the poles
        c = p[k]+UP*np.array([[-.03], [0.], [.03]])
        ring = np.linspace(0., 2*np.pi, 9)
        for o in c:
            r = o+.028*np.stack([np.cos(ring), np.sin(ring), .15*np.sin(ring)], 1)
            kit.rods(mesh, r[:-1], r[1:], .005, [.36, .29, .18], 'cord', 5)
    return mesh


def spread(mesh, rng, long=2.4, wide=.8):
    """A linen cloth over the board that hangs down in front."""
    n, m = 113, 26
    # Where it goes over the edge its points are close together, or else the
    # corner of the board would come through.
    over = np.concatenate([np.linspace(0., wide-.02, m-11), wide+np.array([.004, .016, .028]), np.linspace(wide+.05, wide+.34, 8)])
    s, run = np.meshgrid(np.linspace(-.47, .47, n), over, indexing='ij')
    t = run/(wide+.34)
    flat = np.minimum(run, wide+.012)
    drop = np.maximum(run-wide-.012, 0.)
    a = rng.uniform(0., 6., 5)
    fold = np.clip(drop/.26, 0., 1.)**.8
    way = s+.03*np.sin(5.*s+a[3])+.012*np.sin(9.*drop+a[2])
    pleat = np.tanh(1.6*np.sin(33.*way+a[0]))+.45*np.sin(59.*way+a[1])+.2*np.sin(104.*way+a[4])
    x = s*long*(1.-.015*fold*np.sin(8.*s+a[3]))
    y = .5*wide-flat-fold*(.030+.021*pleat)
    z = TOP+.0085-drop-.01*fold*np.sin(6.*s+a[2])+.0025*np.sin(31.*s+3.*t+a[4])*(drop <= 0.)
    q = np.stack([x, y, z], -1)
    normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
    normal = normal*np.where(normal[..., 2:]-normal[..., 1:2] < 0., -1., 1.)
    i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
    w = (i*m+j).ravel()
    f = np.concatenate([np.stack([w, w+m+1, w+m], 1), np.stack([w, w+1, w+m+1], 1)])
    tone = kit.paint([.60, .55, .44], rng, 1, .08, .02)[0]*(1.-fold*(.12-.05*pleat))[..., None]
    mesh.add(q, normal, np.stack([x, run], -1)*3., tone, 'linen', f, .95)


def basket(mesh, at, rng, high=.16, wide=.17):
    b = street.basket(rng, high, wide)
    v, f = b.arrays()
    v[:, :3] += np.asarray(at, 'f4')
    mesh.join(b)
    return np.asarray(at, float)+UP*high


def heap(rng, count, wide, size, high=.8):
    """Places for round things that lie on each other in a basket or a pile."""
    p = []
    for _ in range(count*30):
        if len(p) == count:
            break
        q = rng.uniform(-1., 1., 2)*wide
        if np.hypot(*q) > wide:
            continue
        z = 0.
        for o in p:
            d = np.hypot(*(o[:2]-q))
            if d < 1.86*size:
                z = max(z, o[2]+np.sqrt(max((1.9*size)**2-d*d, 0.))*high)
        if z < 2.4*size:
            p.append(np.array([*q, z]))
    return np.array(p)


def fruits(mesh, at, rng, count, wide, size, outline, tones, kind='fruit', rough=.55, around=10):
    p = heap(rng, count, wide, size)
    for q in p:
        r = size*rng.uniform(.84, 1.12)
        base = kit.paint(np.array(tones)[rng.integers(len(tones))], rng, 1, .14, .05)[0]
        kit.turned(mesh, at+q, np.array(outline)*r, base, kind, around, rough, rng.uniform(0., 6.), soft=True,
                   wobble=rng.uniform(0., .05))


ROUND = [(0., .06), (.42, .10), (.80, .45), (.98, .95), (.92, 1.40), (.62, 1.72), (.26, 1.80), (0., 1.70)]
PEAR = [(0., .02), (.40, .05), (.82, .45), (.95, .95), (.78, 1.45), (.50, 1.90), (.34, 2.25), (.20, 2.42), (0., 2.45)]
BULB = [(0., 0.), (.30, .02), (.78, .35), (1., .85), (.80, 1.30), (.36, 1.62), (.16, 1.95), (.11, 2.5), (0., 2.55)]


def fruit(mesh, rng):
    red, green, russet = [.30, .05, .03], [.30, .32, .07], [.28, .19, .08]
    rows = [(ROUND, .036, [red, [.34, .16, .05]]), (ROUND, .034, [green, [.36, .33, .10]]),
            (PEAR, .033, [russet, green]), (ROUND, .017, [[.05, .025, .06], [.075, .03, .07]]),
            (ROUND, .009, [[.22, .13, .06], [.26, .17, .09]])]
    x = np.linspace(-.98, .98, 5)+rng.normal(0., .02, 5)
    for i, k in enumerate(rng.permutation(5)):
        shape, size, tones = rows[k]
        top = basket(mesh, (x[i], rng.uniform(-.06, .06), TOP), rng, .15, .185)
        kit.turned(mesh, top-UP*.075, [(0., .02), (.155, 0.)], np.array([.10, .07, .035]), 'osier', 14)
        fruits(mesh, top-UP*(.062+.3*size), rng, {.017: 85, .009: 150}.get(size, 34), .148, size, shape, tones,
               around=8 if size < .02 else 11, rough=.45 if size > .03 else .6)
    for x in (-.55, .5):
        fruits(mesh, np.array([x, -.30, TOP]), rng, 6, .13, .035, ROUND, [red, green])


def roots(mesh, rng):
    # onions in ropes and heaps, leeks in bundles, colewort heads, peas in a bowl
    skin = [[.36, .20, .08], [.42, .28, .13], [.33, .13, .08]]
    fruits(mesh, np.array([-.86, .02, TOP]), rng, 34, .22, .034, BULB, skin, rough=.4)
    top = basket(mesh, (-.36, .06, TOP), rng, .17, .19)
    fruits(mesh, top-UP*.10, rng, 34, .15, .034, BULB, skin, rough=.4)
    for i in range(13):
        a = np.array([.02+.022*(i % 7)-.0*i, -.27+rng.normal(0., .012), TOP+.016+.028*(i//7)])
        leek(mesh, a, unit(np.array([rng.normal(0., .05), 1., .02])), rng)
    for x, y in ((.44, .1), (.70, -.08), (.95, .1), (.70, .24), (1.03, -.2)):
        cabbage(mesh, np.array([x+rng.normal(0., .02), y, TOP]), rng)


def leek(mesh, at, way, rng, long=.52):
    t = np.linspace(0., 1., 7)
    side = unit(np.cross(way, UP))
    for k in range(4):
        bend = rng.normal(0., .05)*(k > 0)
        q = at+long*t[:, None]*way+(bend*t**2)[:, None]*side+(rng.uniform(0., .012)*t)[:, None]*UP
        tone = np.array([.62, .62, .46])*(1.-t[:-1, None])**.7+np.array([.055, .115, .035])*t[:-1, None]**.7
        kit.rods(mesh, q[:-1], q[1:], (.0125-.0028*k)*(1.-.35*t[:-1]), tone, 'plain', 7, .5)
    p = at+rng.normal(0., .008, (14, 3))-way[None]*.025*rng.uniform(.4, 1.2, (14, 1))
    kit.rods(mesh, np.repeat(at[None], 14, 0), p, .0009, [.45, .38, .25], 'plain', 3)


def cabbage(mesh, at, rng, size=.105):
    """A head of colewort, its leaves closed round one another, the outer ones
    let go."""
    turn, centre = rng.uniform(0., 6.), at+UP*size*.86
    n, m = 11, 9
    s, t = np.meshgrid(np.linspace(-1., 1., n), np.linspace(0., 1., m), indexing='ij')
    i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
    w = (i*m+j).ravel()
    f = np.concatenate([np.stack([w, w+m, w+m+1], 1), np.stack([w, w+m+1, w+1], 1)])
    for k in range(13):
        # from the heart outwards
        age = k/12.
        a = turn+k*2.399963
        loose = np.clip((age-.45)/.55, 0., 1.)
        tip = -.25+.75*age+rng.uniform(-.1, .1)
        polar = np.pi*.95+(tip-np.pi*.95)*t
        polar = polar+loose*1.05*t**1.6
        spread = (1.25-.25*age)*np.sin(np.pi*np.clip(t*.80+.14, 0., 1.))**.6
        round_ = a+s*spread/np.maximum(np.sin(np.clip(polar, .35, 2.8)), .45)*.8
        ruffle = (.03+.10*loose)*np.sin(8.*s+2.*k+3.*t)*t*(.3+s*s)+.05*rng.normal()*s
        r = size*(.70+.22*age+loose*.55*t**2+ruffle)
        side = np.stack([np.cos(round_), np.sin(round_), 0.*s], -1)
        q = centre+r[..., None]*(np.sin(polar)[..., None]*side+np.cos(polar)[..., None]*UP)
        q[..., 2] = np.maximum(q[..., 2], at[2]+.004+.01*rng.random())
        normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
        normal *= np.sign(((q-centre)*normal).sum(-1).mean())
        vein = np.exp(-(s/.07)**2)+.55*np.exp(-((abs(s)*1.6-(t*3.) % 1.)/.10)**2)*(abs(s) > .05)
        tone = np.array([.20, .25, .105])*(1.-.0*age)+(np.array([.075, .125, .060])-np.array([.20, .25, .105]))*age
        tone = tone+np.clip(vein*(1.-.5*t), 0., 1.)[..., None]*np.array([.10, .11, .065])
        tone = tone*np.exp(rng.normal(0., .05, s.shape))[..., None]
        for way in (1., -1.):
            mesh.add(q+normal*way*.0006, normal*way, np.stack([s, t], -1)*.05, tone*(1. if way > 0. else 1.15),
                     'plain', f, .6)


def loaf(mesh, at, rng, size, tone):
    """One like those of the bakers in the streets, of about this radius."""
    import stock                                    # which takes the goods of this file itself
    white = tone[0] > .3
    a = rng.uniform(0., 6.)
    one = stock.loaf(rng, white, int(rng.integers(4))).placed([0., 0., 0.], (np.cos(a), np.sin(a)))
    v = one.parts[0]
    v[:, :3] = v[:, :3]*size/(.066 if white else .100)+at
    mesh.join(one)


def bread(mesh, rng):
    brown, white = [.215, .115, .048], [.36, .22, .10]
    for x in np.arange(-1.02, .1, .225):
        for y in (-.24, -.02, .20):
            loaf(mesh, np.array([x+rng.normal(0., .008), y+rng.normal(0., .01), TOP+.006]), rng, .102, brown)
    for x in np.arange(-.92, -.1, .225):
        loaf(mesh, np.array([x, .10+rng.normal(0., .02), TOP+.078]), rng, .098, brown)
    for x in np.arange(.24, .72, .15):
        for y in (-.27, -.12, .03, .18):
            loaf(mesh, np.array([x, y, TOP+.006])+rng.normal(0., .006, 3)*[1., 1., 0.], rng, .066, white)
    top = basket(mesh, (.98, .02, TOP), rng, .17, .2)
    for q in heap(rng, 12, .14, .06, .6):
        loaf(mesh, top-UP*.09+q*[1., 1., .75], rng, .064, white)


def cheese(mesh, rng):
    rind = [[.44, .32, .13], [.50, .40, .20], [.34, .25, .12]]
    line = np.array([(0., 0.), (.95, 0.), (1., .04), (1.02, .24), (1., .44), (.95, .48), (.6, .485), (0., .48)])
    for x, y, r, many in ((-.92, .05, .165, 2), (-.52, .1, .14, 3), (-.16, .12, .12, 2), (-.55, -.22, .09, 1),
                          (-.26, -.18, .1, 2), (-.85, -.26, .085, 1)):
        z = TOP+.006
        for _ in range(many):
            size = r*rng.uniform(.92, 1.04)
            o = np.array([x, y, z])+rng.normal(0., .006, 3)*[1., 1., 0.]
            kit.turned(mesh, o, line*size, kit.paint(rind[rng.integers(3)], rng, 1, .12, .04)[0], 'dough', 26, .75,
                       rng.uniform(0., 6.), soft=True, wobble=.01)
            z += .482*size
    # one that has been cut
    a = np.linspace(.5, 5.2, 24)
    r, h, o = .13, .075, np.array([.14, -.12, TOP+.006])
    ring = np.stack([np.cos(a), np.sin(a), 0.*a], 1)
    kit.turned(mesh, o, [(r, 0.), (r*1.01, h*.5), (r*.98, h)], rind[0], 'dough', 23, .75, a[0], a[-1]-a[0], soft=True)
    kit.flat(mesh, np.concatenate([[o+UP*h], o+ring*r*.98+UP*h]), rind[0], 'dough')
    for q, turn in ((ring[0], 1), (ring[-1], -1)):
        c = np.array([o, o+q*r, o+q*r*.98+UP*h, o+UP*h])
        kit.flat(mesh, c[::turn], [.58, .47, .24], 'plain', .6)
    # butter in crocks and on leaves
    for x, y in ((.46, .12), (.72, .16), (.98, .1)):
        at = np.array([x, y, TOP])
        street.pot(mesh, at, .105, rng, 'pan', 'buff')
        kit.turned(mesh, at+UP*.118, [(0., .012), (.05, .008), (.082, 0.)][::-1], [.62, .50, .20], 'plain', 18, .45, soft=True)
    for x in (.5, .72, .94):
        at = np.array([x, -.2, TOP+.006])
        kit.turned(mesh, at, [(0., 0.), (.11, .002), (.10, .006), (0., .004)], [.10, .15, .05], 'plain', 9, .7,
                   wobble=.12)
        kit.turned(mesh, at+UP*.006, [(.066, 0.), (.07, .02), (.06, .042), (.03, .052), (0., .054)], [.62, .51, .22],
                   'plain', 14, .42, soft=True, wobble=.05)


EGG = [(0., 0.), (.42, .10), (.80, .50), (.96, 1.02), (.88, 1.55), (.56, 2.06), (.22, 2.32), (0., 2.36)]


def eggs(mesh, rng):
    shell = [[.62, .50, .37], [.70, .62, .50], [.52, .37, .24]]
    for x, y in ((-.95, .05), (-.52, .08), (-.08, .02)):
        top = basket(mesh, (x, y, TOP), rng, .15, .19)
        straw(mesh, top-UP*.05, rng, .15, 150)
        fruits(mesh, top-UP*.05, rng, 30, .13, .0215, EGG, shell, 'plain', .5, 10)
    # a shallow box of straw with more of them, and butter beside it
    kit.boxes(mesh, [[.55, .02, TOP+.012]], [.33, .26, .012], OAK, rng, bevel=.003, kind='timber', lay=0)
    for c, h in (([.55, .28, TOP+.05], [.33, .010, .05]), ([.55, -.24, TOP+.05], [.33, .010, .05]),
                 ([.22, .02, TOP+.05], [.010, .26, .05]), ([.88, .02, TOP+.05], [.010, .26, .05])):
        kit.boxes(mesh, [c], h, kit.paint(OAK, rng, 1, .1, .01), rng, bevel=.003, kind='timber', lay=0)
    for x in (.38, .71):
        straw(mesh, np.array([x, .02, TOP+.03]), rng, .17, 170)
        fruits(mesh, np.array([x, .02, TOP+.035]), rng, 34, .15, .0215, EGG, shell, 'plain', .5, 10)
    street.pot(mesh, np.array([1.05, .1, TOP]), .09, rng, 'jar', 'buff')


def one_fish(mesh, at, way, rng, long, back, belly):
    """A fish that lies on its side, with its head at the front."""
    n, m = 12, 12
    t = np.linspace(0., 1., n)
    high = long*.115*np.interp(t, [0., .06, .22, .45, .8, .93, 1.], [.12, .55, .95, 1., .42, .28, .30])
    thick = .52*high
    thick[-1] = .004*long
    a = np.linspace(0., 2.*np.pi, m+1)
    bow = rng.normal(0., .05)
    x = (t-.5)[:, None]*long+0.*a
    y = high[:, None]*np.cos(a)+(bow*long*(t-.5)**2*4.)[:, None]
    z = thick[:, None]*np.sin(a)+thick.max()*.96
    n_ = kit.unit(np.stack([np.repeat(-np.gradient(high, long/(n-1))[:, None], m+1, 1), np.cos(a)*np.ones((n, 1))*.6,
                            np.sin(a)*np.ones((n, 1))], -1))
    d = np.array([np.cos(way), np.sin(way), 0.])
    e = np.array([-d[1], d[0], 0.])
    turn = lambda v: v[..., :1]*d+v[..., 1:2]*e+v[..., 2:]*UP
    s = np.clip(.5+.75*np.cos(a), 0., 1.)[None, :, None]
    tone = (np.array(belly)*(1.-s)+np.array(back)*s)*np.exp(rng.normal(0., .06, (n, m+1, 1)))
    eye = (abs(t[:, None]-.09) < .05) & (abs(np.cos(a)-.15) < .3)[None]
    tone = np.where(eye[..., None], .02, tone)
    i, j = (v.ravel() for v in np.meshgrid(np.arange(n-1), np.arange(m), indexing='ij'))
    w = i*(m+1)+j
    mesh.add((np.asarray(at)+turn(np.stack([x, y, z], -1))).reshape(-1, 3), turn(n_).reshape(-1, 3), np.stack([x, y], -1).reshape(-1, 2),
             tone.reshape(-1, 3), 'plain', np.concatenate([np.stack([w, w+m+1, w+m+2], 1), np.stack([w, w+m+2, w+1], 1)]), .34)
    # the tail
    q = np.array([[.49, .0, 0.], [.60, .075, .002], [.575, 0., .001], [.60, -.075, .002]])*long
    q[:, 1] += bow*long
    q[:, 2] += thick.max()*.9
    p = np.asarray(at)+turn(q)
    for k in (1, -1):
        kit.flat(mesh, p[::k], np.array(back)*.8, 'plain', .5)


def fish(mesh, rng):
    """Herring and larger ones on wet rushes. Sea fish was sold on Foss Bridge."""
    kit.boxes(mesh, [[0., 0., TOP+.006]], [1.14, .36, .004], [.05, .055, .035], rng, bevel=.002, kind='timber', lay=0)
    for x in np.linspace(-.95, .95, 7):
        straw(mesh, np.array([x, rng.uniform(-.1, .1), TOP+.012]), rng, .24, 70)
    silver, blue = [.42, .43, .42], [.055, .075, .085]
    for x in np.arange(-1.04, -.12, .064):
        for y in (-.2, .1):
            one_fish(mesh, [x+rng.normal(0., .008), y+rng.normal(0., .012), TOP+.014], 1.57+rng.normal(0., .10), rng, rng.uniform(.23, .28), blue, silver)
    for x in np.arange(-1., -.2, .075):
        one_fish(mesh, [x, -.05+rng.normal(0., .02), TOP+.044], 1.57+rng.normal(0., .3), rng, rng.uniform(.23, .27), blue, silver)
    for x, y, long in ((.14, 0., .60), (.32, .02, .66), (.52, -.01, .56)):
        one_fish(mesh, [x, y, TOP+.014], 1.57+rng.normal(0., .07), rng, long, [.13, .11, .06], [.45, .42, .34])
    for x, y in ((.80, -.18), (.84, -.02), (.80, .15), (.86, .28)):
        one_fish(mesh, [x, y, TOP+.014], rng.normal(0., .1), rng, rng.uniform(.38, .46), [.07, .08, .035], [.36, .34, .22])


def corn(mesh, rng):
    """Wheat, barley and oats in open bowls to be looked at, a measure, and the
    sacks from which they come."""
    for x, tone in ((-.85, [.40, .27, .11]), (-.42, [.44, .34, .17]), (.02, [.42, .37, .24])):
        o = np.array([x, .02, TOP+.004])
        kit.turned(mesh, o, [(.09, 0.), (.17, .05), (.195, .10), (.18, .10), (.15, .055)], OAK*1.1, 'timber', 24, .7, rng.uniform(0., 6.), wobble=.02)
        kit.turned(mesh, o+UP*.06, [(.165, 0.), (.12, .035), (.05, .062), (0., .066)], tone, 'plain', 20, .9, soft=True, wobble=.05)
    o = np.array([.55, 0., TOP+.004])
    kit.turned(mesh, o, [(.16, 0.), (.165, .02), (.165, .19), (.15, .19), (.148, .12)], OAK, 'timber', 24, .8)
    kit.turned(mesh, o+UP*.11, [(.147, 0.), (.08, .03), (0., .038)], [.40, .27, .11], 'plain', 18, .9, soft=True)
    for x, y in ((-.92, .68), (-.30, .70), (.33, .68), (.98, .66), (.92, -.02)):
        street.sack(mesh, np.array([x, y, 0. if y > .5 else TOP]), rng, rng.uniform(.25, .30))


def straw(mesh, at, rng, wide, count):
    a, r = rng.uniform(0., 6.28, count), wide*np.sqrt(rng.random(count))
    p = at+np.stack([r*np.cos(a), r*np.sin(a), rng.uniform(-.01, .02, count)], 1)
    yaw, half = rng.uniform(0., 6.28, count), rng.uniform(.02, .06, count)
    d = np.stack([np.cos(yaw)*half, np.sin(yaw)*half, rng.normal(0., .15, count)*half], 1)
    kit.rods(mesh, p-d, p+d, .0014, kit.paint(street.STRAW*1.1, rng, count, .2, .04), 'plain', 4, .7)


def lying(mesh, at, rng, long, radius, way):
    """A cask on its side, the tapped end turned to where way points."""
    v, f = street.cask(rng, long, radius).arrays()
    way = np.asarray(way, float)
    spin = np.stack([np.cross(way, UP), -UP, -way], 1).astype('f4')
    w = v.copy()
    w[:, :3] = (v[:, :3]-np.array([0., 0., .5*long], 'f4'))@spin.T+np.asarray(at, 'f4')
    w[:, 3:6] = v[:, 3:6]@spin.T
    mesh.parts.append(w), mesh.faces.append(f+mesh.count)
    mesh.count += len(w)


def ale(mesh, rng):
    for x, y in ((-.72, .06), (.55, .1)):
        lying(mesh, [x, y, TOP+.20], rng, .46, .165, (0., -1., 0.))
        for s in (-.13, .13):
            kit.boxes(mesh, [[x-.11, y+s, TOP+.03], [x+.11, y+s, TOP+.03]], [.035, .03, .032], OAK, rng, bevel=.004,
                      kind='timber')
        kit.rods(mesh, [[x, y-.22, TOP+.09]], [[x, y-.31, TOP+.082]], .011, OAK*1.1, 'timber', 8)
        kit.rods(mesh, [[x, y-.285, TOP+.06]], [[x, y-.285, TOP+.125]], .007, OAK*1.1, 'timber', 7)
    for x, y, r, k in ((-.18, -.2, .075, 'jug'), (.02, .1, .08, 'jug'), (.2, -.12, .07, 'jug'), (.98, -.2, .075, 'jug')):
        street.pot(mesh, np.array([x, y, TOP]), r, rng, k)
    for x, y in ((-.42, -.24), (-.33, -.10), (-.05, -.27), (.36, -.27), (.30, .2), (.86, -.06)):
        bowl(mesh, np.array([x, y, TOP]), rng, .05, 1.5)


def bowl(mesh, at, rng, size, tall=.62):
    line = np.array([(.42, 0.), (.50, .02), (.80, .34), (.97, .72), (1., .96), (.96, 1.), (.90, .94), (.72, .42),
                     (.40, .14), (0., .10)])*[1., tall]
    one = kit.Mesh()
    kit.turned(one, at, line*size, kit.paint(OAK*[1.5, 1.35, 1.1], rng, 1, .16, .03)[0], 'timber', 20, .7,
               rng.uniform(0., 6.), soft=True, wobble=.015)
    # it is cut across the tree, so the grain lies flat in its sides
    v, _ = one.arrays()
    v[:, 10:12] = v[:, [11, 10]]
    mesh.join(one)


def pots(mesh, rng):
    x = -1.08
    while x < 1.05:
        size = rng.uniform(.075, .125)
        x += size
        street.pot(mesh, np.array([x, rng.uniform(.10, .22), TOP]), size, rng)
        x += size+.02
    x = -1.08
    while x < 1.05:
        size = rng.uniform(.055, .085)
        x += size
        street.pot(mesh, np.array([x, rng.uniform(-.27, -.16), TOP]), size, rng)
        x += size+.025
    for x, y in ((-.9, -.72), (-.55, -.66), (.75, -.70), (1.02, -.64)):
        street.pot(mesh, np.array([x, y+.24, 0.]), rng.uniform(.13, .17), rng, 'jar')


def baskets(mesh, rng):
    for x, wide, high in ((-.96, .19, .2), (-.52, .17, .17), (-.12, .15, .13)):
        for k in range(int(rng.integers(1, 3))):
            basket(mesh, (x, .08, TOP+k*.055), rng, high, wide)
    for x, y, n in ((.24, .12, 5), (.52, .14, 4), (.38, -.16, 3), (.70, -.14, 5), (.84, .14, 4)):
        size = rng.uniform(.095, .125)
        for k in range(n):
            bowl(mesh, np.array([x, y, TOP+k*size*.2]), rng, size)
    for x, y in ((1.06, .12), (1.06, -.18)):
        pail(mesh, np.array([x, y, TOP]), rng, .2, .1)
    for x in (-.95, -.45, .55):
        basket(mesh, (x, -.36, 0.), rng, .34, .21)


def meat(mesh, rng):
    """Joints on the bare board, with a block, a knife and hooks above."""
    red, fat = np.array([.150, .034, .026]), np.array([.47, .37, .255])
    rail = np.array([[-1.15, .44, 1.92], [1.15, .44, 1.92]])
    kit.rods(mesh, rail[:1], rail[1:], .022, OAK, 'bark', 9, rng=rng)
    for x, long, r in ((-.88, .58, .11), (.16, .62, .12), (.98, .5, .095)):
        leg(mesh, np.array([x, .44, 1.86]), long, r, rng, red, fat)
    for x, long, r in ((-.42, .72, .17), (.60, .66, .155)):
        flank(mesh, np.array([x, .44, 1.86]), long, r, rng, red, fat)
    for x, y, r in ((-.85, -.05, .10), (-.52, .02, .085), (-.2, -.1, .095), (.05, .08, .075), (.82, .0, .1)):
        joint(mesh, np.array([x, y, TOP]), r, rng, red, fat)
    kit.boxes(mesh, [[.44, -.02, TOP+.05]], [.19, .17, .05], OAK*[1.3, 1.1, .95], rng, bevel=.012, kind='endgrain')
    kit.boxes(mesh, [[.44, -.05, TOP+.104]], [.13, .026, .0018], [.16, .155, .15], rng, bevel=.0008, kind='iron',
              rough=.4)
    kit.rods(mesh, [[.31, -.045, TOP+.106]], [[.19, -.03, TOP+.112]], .013, OAK*.8, 'timber', 8)


def flesh(mesh, q, normal, mark, red, fat, rng, uv, closed=False):
    """A skin of meat over a grid of points. mark is one where it is red."""
    n, m = mark.shape
    mark = np.clip(mark+rng.normal(0., .02, mark.shape), 0., 1.)[..., None]
    tone = (red*mark+fat*(1.-mark))*np.exp(rng.normal(0., .02, (n, m)))[..., None]
    i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
    w = (i*m+j).ravel()
    mesh.add(q, normal, uv, tone, 'plain',
             np.concatenate([np.stack([w, w+m+1, w+1], 1), np.stack([w, w+m, w+m+1], 1)])[:, ::-1], .5)


def hook(mesh, at):
    h = np.linspace(0., 1., 9)
    p = at+np.stack([.02*np.sin(h*6.), 0.*h, .05-.17*h], 1)
    kit.rods(mesh, p[:-1], p[1:], .0045, street.IRON, 'iron', 6, .5)


def leg(mesh, at, long, r, rng, red, fat):
    """A leg that hangs by its shank."""
    n, m = 30, 33
    a = np.linspace(0., 2*np.pi, m)
    t = np.linspace(0., 1., n)[:, None]
    wide = r*np.interp(t, [0., .05, .16, .28, .42, .60, .78, .92, .98, 1.],
                       [.20, .24, .22, .36, .62, .90, 1., .86, .55, .03])
    turn = rng.uniform(0., 6.)
    bulge = 1.+.10*np.cos(a-turn)*np.sin(np.pi*t)+.05*np.sin(2.*a+4.*t+turn)
    p = np.stack([wide*np.cos(a)*bulge, .72*wide*np.sin(a)*bulge, np.repeat(-.10-long*t, m, 1)], -1)
    p[..., 0] += .16*r*np.sin(np.pi*t)*np.cos(turn)
    q = at+p
    normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
    normal *= np.sign((normal*(p*[1., 1., 0.])).sum(-1).mean())
    look = np.stack([a[None]*r*1.2+0.*t, np.repeat(t*long*.45, m, 1), 0.*(a+t)+turn], -1).reshape(-1, 3)
    grain = noise(look, .075, 91).reshape(n, m)*.7+noise(look*[1., 2.2, 1.], .022, 92).reshape(n, m)*.3
    lean = smooth((grain-.46+.20*np.cos(a-turn)*(t > .3))/.14)
    lean = np.where(t > .95, 1., lean*smooth((t-.16)/.1))
    flesh(mesh, q, normal, lean, red, fat, rng, np.stack([np.repeat(a[None], n, 0)*r, np.repeat(t*long, m, 1)], -1))
    kit.turned(mesh, q[0].mean(0)-UP*.004, [(.0, .0), (.022, .004), (.026, .016), (.014, .028), (0., .03)],
               [.55, .48, .37], 'plain', 10, .5)
    hook(mesh, at)


def flank(mesh, at, long, wide, rng, red, fat):
    """A side split along the back, its ribs to the buyers."""
    n, m = 104, 31
    t, s = np.linspace(0., 1., n)[:, None], np.linspace(-1., 1., m)
    reach = wide*np.interp(t, [0., .08, .25, .7, .92, 1.], [.35, .62, .85, 1., .92, .55])
    waves = .012*np.sin(3.*s+rng.uniform(0., 6.))
    bones = np.cos(2.*np.pi*(t*long+.05*s*s)/.046)
    # soft edges, or its colour would change in steps from corner to corner
    inside = smooth((t-.09)/.07)*smooth((.84-t)/.08)*smooth((.93-abs(s))/.2)
    x = reach*s+.02*np.sin(4.*t+rng.uniform(0., 6.))
    y = -.10*wide/.17*(1.-s*s)*np.sin(np.pi*np.clip(t*1.1, 0., 1.))+waves
    z = np.repeat(-.10-long*t, m, 1)+.03*s
    for face in (-1., 1.):
        off = .017*face*np.sqrt(np.clip(1.02-s*s, 0., 1.))
        relief = .004*bones*inside if face < 0. else 0.
        q = at+np.stack([x, -y+off+face*relief, z], -1)
        normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
        normal *= np.sign(normal[..., 1].mean())*face
        look = np.stack([x, z*.5, 0.*z+at[0]+face], -1).reshape(-1, 3)
        grain = noise(look, .06, 93).reshape(n, m)
        between = smooth((.45-bones)/.7)
        mark = inside*(.12+.80*between)+(1.-inside)*smooth((grain-.40)/.2)*.9
        if face > 0.:
            mark = .75*smooth((grain-.52)/.16)
        i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
        w = (i*m+j).ravel()
        f = np.concatenate([np.stack([w, w+m+1, w+1], 1), np.stack([w, w+m, w+m+1], 1)])
        tone = red*mark[..., None]+fat*(1.-mark[..., None])
        tone = tone*np.exp(.22*(noise(look+rng.uniform(0., 9., 3), .035, 96).reshape(n, m)-.5))[..., None]
        mesh.add(q, normal, np.stack([x, z], -1), tone, 'plain', f, .5)
    hook(mesh, at)


def joint(mesh, at, r, rng, red, fat):
    """A piece cut from it, the bone in its face."""
    m = 26
    a = np.linspace(0., 2*np.pi, m)
    turn = rng.uniform(0., 6., 3)
    red = red*rng.uniform(.8, 1.15)
    shape = 1.+.17*np.cos(a-turn[0])+.10*np.cos(2.*a-turn[1])+.05*np.cos(3.*a-turn[2])
    out = np.array([.86, 1., 1.03, 1., .95, .90, .86, .55, .25, .02])[:, None]*r*shape
    up = np.array([0., .10, .32, .56, .70, .76, .775, .785, .79, .79])[:, None]*r*(1.+.16*np.cos(a-turn[1]))
    q = at+np.stack([out*np.cos(a), .8*out*np.sin(a), up], -1)
    normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
    normal *= np.sign((normal*(q-at-UP*.3*r)).sum(-1).mean())
    look = q.reshape(-1, 3)
    shift = rng.uniform(0., 9., 3)
    grain = .6*noise(look+shift, .030, 94).reshape(q.shape[:2])+.4*noise(look+shift, .012, 95).reshape(q.shape[:2])
    mark = np.repeat(np.array([.42, .34, .30, .28, .22, .15, .95, 1., 1., 1.])[:, None], m, 1)
    mark = np.where(mark > .8, 1.-.75*smooth((grain-.60)/.08), mark*2.4*smooth((grain-.30)/.40))
    flesh(mesh, q, normal, mark, red, fat, rng, np.stack([a*r+0.*out, up], -1))
    bone = at+np.array([.25*r*np.cos(turn[0]), .2*r*np.sin(turn[0]), .755*r])
    kit.turned(mesh, bone, [(.19*r, 0.), (.17*r, .05*r), (.10*r, .055*r), (0., .045*r)], [.58, .51, .40], 'plain', 12,
               .5)


def candles(mesh, rng):
    tallow = [.66, .58, .42]
    for x in (-.95, -.62, -.29):
        for k in range(13):
            o = np.array([x+.021*(k % 7)-.06, -.22, TOP+.018+.019*(k//7)])
            kit.rods(mesh, [o], [o+Y*rng.uniform(.25, .27)], rng.uniform(.0085, .0105), kit.paint(tallow, rng, 1, .06, .02),
                     'plain', 9, .4)
            kit.rods(mesh, [o+Y*.26], [o+Y*.285], .0014, [.5, .45, .35], 'cord', 4)
    # more of them hang by their wicks from a rod
    kit.rods(mesh, [[-1.05, .42, 1.5]], [[.15, .42, 1.5]], .011, OAK, 'bark', 8, rng=rng)
    kit.rods(mesh, [[-1.05, .42, TOP]], [[-1.05, .42, 1.53]], .014, OAK, 'bark', 8, rng=rng)
    kit.rods(mesh, [[.15, .42, TOP]], [[.15, .42, 1.53]], .014, OAK, 'bark', 8, rng=rng)
    for x in np.arange(-1., .12, .042):
        o = np.array([x+rng.normal(0., .004), .42, 1.485])
        kit.rods(mesh, [o], [o-UP*.03], .0014, [.5, .45, .35], 'cord', 4)
        kit.rods(mesh, [o-UP*.03], [o-UP*rng.uniform(.27, .30)], .0095, kit.paint(tallow, rng, 1, .06, .02), 'plain', 9,
                 .4, tip=1.12)
    # rushes in sheaves, and coils of cord
    for x in (.36, .52):
        p = np.stack([x+rng.normal(0., .030, 90), np.full(90, -.30), TOP+.035+rng.normal(0., .013, 90)], 1)
        kit.rods(mesh, p, p+np.stack([rng.normal(0., .012, 90), np.full(90, .60), rng.normal(0., .005, 90)], 1), .0023,
                 kit.paint([.33, .31, .14], rng, 90, .14, .04), 'plain', 4, .7)
    for x, y in ((.80, .12), (1.0, -.12), (.8, -.16)):
        a = np.linspace(0., 2*np.pi*7, 7*18)
        r = .075+.007*np.sin(a*.37)+rng.normal(0., .001, len(a))
        q = np.stack([x+r*np.cos(a), y+r*np.sin(a), TOP+.012+.0065*a/(2*np.pi)], 1)
        kit.rods(mesh, q[:-1], q[1:], .0058, kit.paint([.40, .33, .20], rng, 1, .12, .03), 'cord', 5)


DYES = [[.055, .085, .155], [.24, .055, .035], [.075, .095, .050], [.21, .155, .085], [.30, .265, .20], [.115, .10, .085],
        [.30, .19, .05]]


def cloth(mesh, rng):
    """Whole cloths in folds, one laid open over the edge of the board."""
    x = -1.0
    dyes = [d for _ in range(4) for d in rng.permutation(len(DYES))]
    for wide, many in ((.34, 3), (.30, 4), (.36, 2)):
        z = TOP+.008
        for _ in range(many):
            high = rng.uniform(.055, .085)
            folded(mesh, np.array([x+.5*wide, .13, z]), wide*rng.uniform(.94, 1.), .40, high, DYES[dyes.pop()], rng)
            z += high+.003
        x += wide+.05
    hanging(mesh, x+.02, x+.52, DYES[dyes.pop()], rng)
    x += .60
    while x < 1.05:
        r = rng.uniform(.045, .06)
        tone = kit.paint(DYES[dyes.pop()], rng, 1, .1, .03)[0]
        roll(mesh, np.array([x+r, -.30, TOP+.008+r]), r, .62, tone, rng)
        x += 2*r+.012
    # what is better hangs behind, over the rail of the awning
    for a in (-1.05, -.35, .4):
        drape(mesh, a, a+.58, kit.paint(DYES[dyes.pop()], rng, 1, .1, .03)[0], rng)


def folded(mesh, at, wide, deep, high, dye, rng):
    """One cloth laid in layers. Each layer rounds at the front."""
    layers = max(3, int(round(high/.015)))
    each = high/layers
    tone = kit.paint(dye, rng, 1, .10, .03)[0]
    a = np.linspace(-.5*np.pi, .5*np.pi, 5)
    for i in range(layers):
        d = .5*deep+rng.normal(0., .006)
        y = np.concatenate([[.5*deep], -d-.5*each*np.cos(a), [.5*deep]])
        z = np.concatenate([[0.], .5*each*(1.+np.sin(a)), [each]])
        n = np.concatenate([[[0., -1.]], np.stack([-np.cos(a), np.sin(a)], 1), [[0., 1.]]])
        s = np.linspace(-.5*wide, .5*wide, 7)
        wave = rng.normal(0., .0014, (7, len(y)))
        p = np.stack([np.repeat(s[:, None], len(y), 1), np.repeat(y[None], 7, 0),
                      np.repeat(z[None], 7, 0)+wave+i*each], -1)
        q, m = np.meshgrid(np.arange(6), np.arange(len(y)-1), indexing='ij')
        w = (q*len(y)+m).ravel()
        nn = np.stack([0.*p[..., 0], np.repeat(n[None, :, 0], 7, 0), np.repeat(n[None, :, 1], 7, 0)], -1)
        mesh.add(at+p, nn, np.stack([p[..., 0], p[..., 1]+p[..., 2]], -1),
                 np.broadcast_to(tone*rng.uniform(.93, 1.05), p.shape), 'wool',
                 np.concatenate([np.stack([w, w+len(y), w+len(y)+1], 1), np.stack([w, w+len(y)+1, w+1], 1)]), .95)
        for e in (-1., 1.):
            c = at+np.array([[e*.5*wide, -d, i*each+.001], [e*.5*wide, .5*deep, i*each+.001],
                             [e*.5*wide, .5*deep, (i+1)*each-.002], [e*.5*wide, -d, (i+1)*each-.002]])
            kit.flat(mesh, c if e > 0. else c[::-1], tone*.7, 'wool')


def sheet(mesh, q, tone, kind='wool', both=False):
    """A cloth from a grid of points."""
    n, m = q.shape[:2]
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    i, j = np.meshgrid(np.arange(n-1), np.arange(m-1), indexing='ij')
    w = (i*m+j).ravel()
    f = np.concatenate([np.stack([w, w+m, w+m+1], 1), np.stack([w, w+m+1, w+1], 1)])
    run = np.stack([np.linalg.norm(np.diff(q, axis=0, prepend=q[:1]), axis=2).cumsum(0),
                    np.linalg.norm(np.diff(q, axis=1, prepend=q[:, :1]), axis=2).cumsum(1)], -1)
    for side in (1., -1.) if both else (1.,):
        mesh.add(q+normal*side*.0012, normal*side, run, np.broadcast_to(tone, q.shape), kind,
                 f if side > 0. else f[:, ::-1], .95)


def hanging(mesh, a, b, dye, rng):
    s, t = np.meshgrid(np.linspace(a, b, 23), np.linspace(0., 1., 25), indexing='ij')
    run = t*1.25
    flat = np.minimum(run, .80)
    drop = np.maximum(run-.80, 0.)
    fold = np.clip(drop/.12, 0., 1.)
    w = rng.uniform(0., 6., 3)
    y = .40-flat-fold*(.05+.02*np.sin(24.*s+w[0])+.010*np.sin(47.*s+w[1]))
    z = TOP+.012-drop+.004*np.sin(19.*s+9.*t+w[2])*(1.-fold)
    # rows go along x, so that the outside looks up and to the street
    q = np.stack([s, y, z], -1)[:, ::-1]
    sheet(mesh, q, kit.paint(dye, rng, 1, .08, .03)[0], both=True)


def drape(mesh, a, b, tone, rng):
    """A cloth over the back rail, seen from the front."""
    s, t = np.meshgrid(np.linspace(a, b, 21), np.linspace(0., 1., 22), indexing='ij')
    w = rng.uniform(0., 6., 3)
    y = .50-t*(.012+.026*np.sin(26.*s+w[0])+.012*np.sin(53.*s+w[1]))
    z = 2.22-t*(1.02+.02*np.sin(7.*s+w[2]))
    sheet(mesh, np.stack([s, y, z], -1)[:, ::-1], tone, both=True)


def roll(mesh, at, r, long, tone, rng):
    kit.rods(mesh, [at], [at+Y*long], r, tone, 'wool', 18, .95)
    a = np.linspace(0., 2*np.pi*4, 60)
    q = at-Y*.002+np.stack([a/(8*np.pi)*r*np.cos(a), 0.*a, a/(8*np.pi)*r*np.sin(a)], 1)
    kit.rods(mesh, q[:-1], q[1:], .0016, tone*.45, 'plain', 4, 1.)


def well(rng):
    """A curb of worn stones, two posts and a windlass with its bucket."""
    mesh = kit.Mesh()
    n = 11
    for i, z in enumerate((-.12, .2, .48)):
        high = .32 if i == 0 else .28 if i == 1 else .2
        a = (np.arange(n)+.5*(i % 2))*2*np.pi/n
        r = np.stack([np.cos(a), np.sin(a), 0*a], 1)
        axes = np.stack([np.cross(UP, r), r, np.broadcast_to(UP, r.shape)], 2)
        kit.boxes(mesh, r*.66+UP*(z+.5*high), [.66*np.pi/n+.05, .14, .5*high-.004],
                  kit.paint(stone.LIME*.8, rng, n, .1, .015), rng, axes, .03)
    kit.turned(mesh, (0., 0., -.1), [(0., 0.), (.54, 0.)], [.012, .013, .012], 'plain', 20, .2)
    for s in (-1., 1.):
        kit.beams(mesh, [[s*.74, 0., -.1]], [[s*.74, 0., 1.72]], .13, .13, OAK, rng, cuts=4)
    kit.beams(mesh, [[-.92, 0., 1.75]], [[.92, 0., 1.75]], .13, .12, OAK, rng, cuts=4)
    kit.rods(mesh, [[-.86, 0., 1.28]], [[.86, 0., 1.28]], .065, OAK*1.1, 'timber', 12, rng=rng)
    for s in (-1., 1.):
        kit.rods(mesh, [[s*.86, 0., 1.28]], [[s*.86, .2, 1.1]], .018, street.IRON, 'iron', 8, .6)
        kit.rods(mesh, [[s*.86, .2, 1.1]], [[s*1.02, .2, 1.1]], .02, OAK, 'timber', 8)
    for x in np.linspace(-.16, .16, 9):
        a = np.linspace(0., 2*np.pi, 13)
        q = np.stack([np.full(13, x)+.02*a/(2*np.pi), .078*np.cos(a), 1.28+.078*np.sin(a)], 1)
        kit.rods(mesh, q[:-1], q[1:], .011, [.33, .27, .17], 'cord', 6)
    kit.rods(mesh, [[.16, -.078, 1.28]], [[.16, -.078, .98]], .011, [.33, .27, .17], 'cord', 6)
    pail(mesh, (.16, -.078, .60), rng)
    return mesh


def pail(mesh, at, rng, high=.26, wide=.14):
    at = np.asarray(at, float)
    n = 12
    a = (np.arange(n)+.5)*2*np.pi/n
    r = np.stack([np.cos(a), np.sin(a), 0*a], 1)
    kit.beams(mesh, at+r*wide*.86, at+r*wide+UP*high, 2*np.pi*wide/n-.002, .016,
              kit.paint(OAK*1.1, rng, n, .12, .01), rng, up=r, cuts=1, edge=.003, wander=0.)
    for z in (.03, high-.05):
        s = wide*(.86+.14*z/high)+.009
        kit.turned(mesh, at+UP*z, [(s, 0.), (s+.004, .002), (s+.004, .024), (s, .026)], OAK*.85, 'osier', 24)
    kit.turned(mesh, at+UP*.02, [(0., 0.), (wide*.86, 0.)], OAK*.6, 'timber', 16)
    t = np.linspace(0., np.pi, 11)
    q = at+np.stack([wide*np.cos(t), 0*t, high-.01+.13*np.sin(t)], 1)
    kit.rods(mesh, q[:-1], q[1:], .006, street.IRON, 'iron', 6, .6)
