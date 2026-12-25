"""What belongs to a holding in the village: for the plough and the cart, for
spinning, for the geese, and what a man has brought home from the war. The
furniture is in furniture.py, and what every room has is in wares.py."""
import numpy as np

import furniture as made
import kit
import market
import street
import wares
from furniture import IRON, UP, X, Y, board, leg, tube
from kit import Mesh, unit
from weather import noise, smooth

ASH, HAZEL = np.array(made.WOODS['ash']), np.array([.21, .150, .092])
CORD = np.array([.34, .28, .17])
FLEECE = np.array([.52, .47, .37])


def yoke(rng, long=1.18, bows=(True, False)):
    """The yoke of two oxen before a wall at y zero, hung by its middle. A bow
    of hazel goes round each neck. She has one ox left, so one bow is gone."""
    mesh = Mesh()
    s = np.linspace(-1., 1., 41)
    hump = np.exp(-((abs(s)-.52)/.20)**2)
    # hewn by eye from a bent branch
    bend = np.convolve(rng.normal(0., .016, 57), np.hanning(17)/8., 'valid')
    p = np.stack([.5*long*s, 0*s-.075, .055*hump-.02*np.cos(np.pi*s)+bend], 1)
    size = np.interp(abs(s), [0., .20, .52, .85, .97, 1.], [.062, .046, .040, .044, .040, .030])
    colour = kit.paint(made.WOODS['old oak'], rng, 1, .06, .02)[0]
    # worn pale and smooth where it lay on their necks
    tone = colour*(1.+.55*hump[:, None])
    tube(mesh, p, size, tone, 'timber', 14, .62, .82, rng=None)
    for side, there in zip((-1., 1.), bows):
        x = side*.26*long
        if there:
            a = np.linspace(0., np.pi, 19)
            low = np.stack([x+.105*np.cos(a), 0*a-.075, -.26-.115*np.sin(a)], 1)
            bow = np.concatenate([[[x+.105, -.075, .13]], low, [[x-.105, -.075, .13]]])
            tube(mesh, bow, .0115, HAZEL, 'bark', 8, .7, rng=rng)
        for q in (-.105, .105):
            if not there:
                # the holes stand empty
                kit.rods(mesh, [[x+q, -.075, .070]], [[x+q, -.075, .0735]], .0125, [.02, .015, .01], 'plain', 8)
    ring = np.linspace(0., 2*np.pi, 17)
    tube(mesh, np.stack([.030*np.cos(ring), 0*ring-.075, -.115+.036*np.sin(ring)], 1), .0055, IRON, 'iron', 7, .6, caps=False)
    kit.rods(mesh, [[0., -.075, -.082]], [[0., -.075, .066]], .007, IRON, 'iron', 7, .6)
    for x in (-.16, .16):
        kit.rods(mesh, [[x, 0., .058]], [[x, -.15, .072]], .010, ASH*.8, 'timber', 7)
    return mesh


def wing(rng, long=.36):
    """The wing of a goose, tied at its end, to sweep the hearth and the meal
    with. It hangs from its tie, its flat side to the wall at y zero."""
    mesh = Mesh()
    for layer, (many, size, lift) in enumerate(((11, 1., 0.), (9, .62, .004), (7, .36, .008))):
        for k, t in enumerate(np.linspace(0., 1., many)):
            far = long*size*(1.-.42*t**1.4)*rng.uniform(.96, 1.03)
            a = -1.42+.88*t
            way = np.array([np.cos(a), 0., np.sin(a)])
            side = np.array([-way[2], 0., way[0]])
            root = np.array([.055*t, -.010-lift-.0007*k, -.03-.012*t])
            n, wide = 9, .021+.010*t
            s = np.linspace(0., 1., n)
            w = wide*np.clip(np.sin(np.pi*np.clip(s*.80+.16, 0., 1.)), .12, 1.)
            mid = root+way*(far*s)[:, None]+side*(.05*far*s**2)[:, None]
            q = np.stack([mid-side*w[:, None]*.35, mid-Y*.0012, mid+side*w[:, None]*.65], 1)
            grey = np.array([.44, .43, .40])*(1.-.55*layer/2.*.6)*rng.uniform(.88, 1.08)
            tone = np.broadcast_to(grey, q.shape)*(1.-.35*s**3)[:, None, None]
            mesh.add(q, np.broadcast_to(-Y+side*.12, q.shape), q[..., ::2], tone, 'plain', made.grid(n, 3), .6)
            mesh.add(q, np.broadcast_to(Y, q.shape), q[..., ::2], tone*.8, 'plain', made.grid(n, 3, True), .6)
            kit.rods(mesh, [mid[0]-Y*.0015], [mid[-2]-Y*.0015], .0011, [.42, .36, .24], 'plain', 4, .5, tip=.3)
    tube(mesh, [[-.004, -.012, .010], [.010, -.013, -.020], [.034, -.014, -.046]], [.007, .013, .010], [.40, .36, .28], 'plain', 8)
    kit.rods(mesh, [[-.004, -.010, .010]], [[0., -.004, .055]], .0016, CORD, 'cord', 5)
    return mesh


def distaff(rng, long=1.02):
    """A stick with washed wool bound on its head, upright from the origin."""
    mesh = Mesh()
    leg(mesh, [0., 0., 0.], [0., 0., long], .011, ASH, rng, swell=.05, tip=.75, around=8)
    n, m = 22, 25
    s, a = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 2*np.pi, m), indexing='ij')
    r = .058*np.sin(np.pi*np.clip(.06+.92*s, 0., 1.))**.62
    at = np.stack([r*np.cos(a), r*np.sin(a), long-.30+.29*s], -1)
    lump = noise(at.reshape(-1, 3)*[1., 1., .35]+rng.uniform(0., 90., 3), .028).reshape(s.shape)
    lump[:, -1] = lump[:, 0]
    q = at+np.stack([np.cos(a), np.sin(a), 0*a], -1)*(.018*(lump-.45))[..., None]*(r/.058)[..., None]
    normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0))+1e-9)
    normal[:, 0] = normal[:, -1] = unit(normal[:, 0]+normal[:, -1])
    mesh.add(q, normal, np.stack([a*.05, s*.3], -1), FLEECE*(.82+.36*lump)[..., None], 'wool', made.grid(n, m, True), .95)
    t = np.linspace(0., 1., 60)
    twist = 2*np.pi*4.5*t
    r = .050*np.sin(np.pi*np.clip(.08+.88*t, 0., 1.))**.6+.007
    tube(mesh, np.stack([r*np.cos(twist), r*np.sin(twist), long-.285+.26*t], 1), .0026, [.235, .062, .038], 'cord', 5)
    return mesh


def spindle(rng):
    """A spindle with its whorl of chalk and the thread that is on it, lying."""
    mesh = Mesh()
    leg(mesh, [-.12, 0., .022], [.12, 0., .012], .0042, ASH, rng, swell=.4, tip=.6, around=7)
    s = np.linspace(0., 1., 15)
    tube(mesh, np.stack([-.045+.10*s, 0*s, .019-.004*s], 1), .006+.0135*np.sin(np.pi*s)**.8, FLEECE*.95, 'cord', 11, .9)
    tube(mesh, [[-.076, 0., .0215], [-.070, 0., .0215], [-.056, 0., .021], [-.050, 0., .0205]], [.012, .0165, .0165, .012],
         [.52, .51, .47], 'plain', 14, .8)
    k = np.linspace(0., 1., 24)
    tube(mesh, np.stack([.05+.16*k, .035*np.sin(5.*k)+.06*k, .0125*(1.-k)+.0022], 1), .0011, FLEECE, 'cord', 4)
    return mesh


def bow(rng, long=1.84):
    """A war bow of yew without its string, upright from the origin."""
    mesh = Mesh()
    s = np.linspace(0., 1., 25)
    size = .0065+.0115*np.sin(np.pi*np.clip(s, .02, .98))**.75
    p = np.stack([.020*np.sin(np.pi*s)+.003*np.sin(9.*s), .004*np.sin(6.*s+1.), long*s], 1)
    yew = np.array([.27, .140, .062])*np.exp(rng.normal(0., .05, (25, 1)))
    # dark and smooth where he held it
    yew[11:14] *= .55
    tube(mesh, p, size, yew, 'timber', 10, .42)
    for z in (.008, long-.032):
        tube(mesh, [[p[0 if z < 1. else -1, 0], p[0 if z < 1. else -1, 1], z+q] for q in (0., .012, .024)], [.0085, .0095, .0060], [.42, .37, .27], 'plain', 9, .45)
    return mesh


def arrows(rng, many=11):
    """Arrows in a bag of waxed linen, upright from the origin."""
    mesh = Mesh()
    n, m = 14, 21
    s, a = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 2*np.pi, m), indexing='ij')
    r = np.interp(s, [0., .04, .3, .74, .80, .86, 1.], [.030, .046, .050, .046, .036, .046, .055])
    r = r*(1.+.05*np.sin(5*a+4*s)+.07*smooth((s-.6)/.2)*np.sin(9*a+1.))
    q = np.stack([r*np.cos(a), .8*r*np.sin(a), .60*s], -1)
    normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
    normal[:, 0] = normal[:, -1] = unit(normal[:, 0]+normal[:, -1])
    mesh.add(q, normal, np.stack([a*.05, .6*s], -1), np.broadcast_to([.34, .29, .20], q.shape), 'linen', made.grid(n, m, True), .9)
    mesh.add(q-normal*.002, -normal, np.stack([a*.05, .6*s], -1), np.broadcast_to([.12, .10, .07], q.shape), 'linen', made.grid(n, m), .95)
    tube(mesh, np.stack([.038*np.cos(k := np.linspace(0., 2*np.pi, 15)), .031*np.sin(k), 0*k+.483], 1), .0035, CORD, 'cord', 6, caps=False)
    for _ in range(many):
        a, r = rng.uniform(0., 6.28), .030*np.sqrt(rng.random())
        low = np.array([r*np.cos(a), .75*r*np.sin(a), .02])
        top = low+[rng.normal(0., .012), rng.normal(0., .008), rng.uniform(.74, .78)]
        kit.rods(mesh, [low], [top], .0047, ASH*rng.uniform(.9, 1.2), 'timber', 6, .6)
        way = unit(top-low)
        for k in range(3):
            b = a+k*2.094
            out = unit(np.cross(way, [np.cos(b), np.sin(b), 0.]))
            f = top-way*np.array([[.045], [.075], [.205], [.215]])+out*np.array([[.0045], [.016], [.009], [.0045]])
            f = np.concatenate([f, top[None]-way*.215+out*.004, top[None]-way*.045+out*.004])[:4]
            shade = np.array([.42, .41, .38])*rng.uniform(.75, 1.1)
            kit.flat(mesh, f, shade, 'plain', .7)
            kit.flat(mesh, f[::-1], shade, 'plain', .7)
    return mesh


def down(mesh, at, rng, r=.16):
    """Feathers plucked at midsummer, heaped in a basket at this height."""
    n, m = 15, 29
    s, a = np.meshgrid(np.linspace(0., 1., n), np.linspace(0., 2*np.pi, m), indexing='ij')
    p = np.stack([r*s*np.cos(a), r*s*np.sin(a), .062*(1.-s**2)], -1)
    lump = noise(p.reshape(-1, 3)+rng.uniform(0., 90., 3), .035).reshape(s.shape)
    lump[:, -1] = lump[:, 0]
    p[..., 2] += .036*(lump-.4)
    normal = unit(np.cross(np.gradient(p, axis=0), np.gradient(p, axis=1))+[0., 0., 1e-9])
    normal[0], normal[:, 0] = UP, normal[:, -1]
    mesh.add(p+np.asarray(at, float), normal, p[..., :2], np.array([.60, .58, .53])*(.76+.45*lump)[..., None], 'wool', made.grid(n, m), .97)
    k = 70
    q, a = r*1.1*np.sqrt(rng.random(k)), rng.uniform(0., 6.28, k)
    o = np.asarray(at, float)+np.stack([q*np.cos(a), q*np.sin(a), .064*(1.-np.minimum(q/r, 1.)**2)+.012], 1)
    way = unit(rng.normal(0., 1., (k, 3))*[1., 1., .5])
    side = unit(np.cross(way, UP))
    h = rng.uniform(.012, .026, (k, 1))
    leaf = np.stack([o-way*h, o+side*h*.34, o+way*h, o-side*h*.34], 1)
    kit.flat(mesh, leaf, [.62, .60, .56], 'plain', .8)
    kit.flat(mesh, leaf[:, ::-1], [.56, .54, .50], 'plain', .8)


def eggs(mesh, at, rng, many=5, r=.075):
    """Eggs of geese and hens, on straw in a bowl."""
    for k in range(many):
        a = k*2.4+rng.uniform(0., .5)
        o = np.asarray(at, float)+[r*.62*np.cos(a)*(k > 0), r*.62*np.sin(a)*(k > 0), .022]
        s = np.linspace(-1., 1., 9)
        size = .023*np.sqrt(np.clip(1.-s**2, 0., 1.))*(1.+.13*s)+.0006
        b = rng.uniform(0., 6.28)
        tube(mesh, o+np.outer(s*.031, [np.cos(b), np.sin(b), .1]), size, np.array([.62, .57, .47])*rng.uniform(.8, 1.05), 'plain', 11, .55)


def cross(rng, high=.24):
    """Two peeled sticks bound with straw from the last Palm Sunday, on a nail
    in the wall at y zero."""
    mesh = Mesh()
    leg(mesh, [0., -.012, -high], [.003, -.012, 0.], .0065, HAZEL*1.5, rng, swell=.05, tip=.9, around=7)
    leg(mesh, [-.075, -.021, -.075], [.075, -.021, -.070], .0058, HAZEL*1.5, rng, swell=.05, tip=.9, around=7)
    for s in (-1., 1.):
        t = np.linspace(0., 1., 12)
        tube(mesh, np.stack([s*(-.014+.028*t), -.016-.013*np.sin(np.pi*t), -.088+.032*t], 1), .0022, [.36, .29, .14], 'straw', 5, .8)
    kit.rods(mesh, [[.002, 0., -.006]], [[.002, -.028, -.002]], .0028, IRON, 'iron', 6, .6)
    return mesh


def pail(rng, high=.27, r=.135, water=True):
    """A bucket of staves with a handle of withy."""
    mesh = made.tub(rng, high, r*.86, r, water=[.05, .046, .036] if water else None, ears=True, tone='ash')
    t = np.linspace(0., np.pi, 15)
    tube(mesh, np.stack([(r+.010)*np.cos(t), .05*np.sin(t), high+.055+.05*np.sin(t)*2.], 1), .008, HAZEL, 'bark', 7, .8)
    return mesh


def rake(rng, long=1.62):
    """A hay rake of ash with pegs, upright, its head above."""
    mesh = Mesh()
    leg(mesh, [0., 0., 0.], [0., 0., long], .0145, ASH*.9, rng, swell=.04, tip=.85)
    kit.beams(mesh, [[-.30, 0., long]], [[.30, 0., long+.006]], .036, .030, ASH*.75, rng, cuts=3, edge=.006)
    for x in np.linspace(-.27, .27, 9):
        leg(mesh, [x, 0., long], [x+rng.normal(0., .003), -.085, long+.004], .0065, ASH*1.1, rng, swell=.1, tip=.6, around=6)
    for s in (-1., 1.):
        leg(mesh, [0., 0., long-.24], [s*.15, 0., long-.01], .007, HAZEL, rng, swell=.05, tip=1., around=6)
    return mesh


def cheeses(rng, many=2):
    """Small cheeses on a rush mat, one of them cut."""
    mesh = Mesh()
    x = 0.
    for _ in range(many):
        r, h = rng.uniform(.058, .072), rng.uniform(.040, .055)
        tone = kit.paint([.50, .39, .185], rng, 1, .12, .03)[0]
        kit.turned(mesh, [x, 0., 0.], [(r*.96, 0.), (r, .008), (r*1.01, .5*h), (r, h-.008), (r*.94, h), (0., h)], tone, 'plain', 26, .75, soft=True, wobble=.02)
        x += .155
    return mesh


# in the barn

def straw_bed(rng, long=1.92, wide=.86, dye=None, state='slept'):
    """Straw on the floor of a barn, kept together by a pole, with a sheet of
    canvas over it. The head is towards negative x, and he gets up on the side
    of negative y. Whoever is tidy lays his blanket together in the morning."""
    mesh = Mesh()
    seed = rng.uniform(0., 90., 3)
    soft = lambda x, y, size: noise(np.stack([x, y, 0*x], -1).reshape(-1, 3)+seed, size).reshape(np.shape(x))

    def level(x, y):
        """How high the straw lies, with the hollow of who sleeps there."""
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        u, v = 2.*x/long, 2.*y/wide
        out = (abs(u)**5+abs(v)**3.4)**.25
        z = .215*np.sqrt(np.clip(1.-out**2.2, 0., 1.))*(1.+.30*(soft(x, y, .30)-.5))
        return z-.050*np.exp(-(u/.62)**2-(v/.46)**2)*(z > .1)+.012*(soft(x, y, .055)-.5)*(z > .02)
    n, m = 58, 34
    u, v = np.sin(np.linspace(-.5*np.pi, .5*np.pi, n)), np.sin(np.linspace(-.5*np.pi, .5*np.pi, m))
    x, y = np.meshgrid(.5*long*u, .5*wide*v, indexing='ij')
    q = np.stack([x, y, level(x, y)], -1)
    tone = np.array([.36, .285, .135])*np.exp(1.1*(soft(x, y, .07)-.5))[..., None]
    normal = unit(np.cross(np.gradient(q, axis=0), np.gradient(q, axis=1)))
    mesh.add(q, normal, np.stack([x, y], -1)*1.4, tone, 'straw', made.grid(n, m), .85)
    # single stalks round the edge, where the canvas does not hold them
    k = 620
    a, r = rng.uniform(0., 2*np.pi, k), rng.uniform(.80, 1.22, k)
    p = np.stack([.5*long*r*np.sign(np.cos(a))*abs(np.cos(a))**.45, .5*wide*r*np.sign(np.sin(a))*abs(np.sin(a))**.6], 1)
    wares.rushes(mesh, p, rng, lambda x, y: np.maximum(level(x, y), 0.), long=(.12, .38))
    # the pole on pegs along the open side
    y = -.5*wide-.045
    leg(mesh, [-.47*long, y, .040], [.49*long, y+.012, .036], .038, made.WOODS['grey'], rng, swell=.05, tip=.8)
    for x in (-.36*long, .40*long):
        leg(mesh, [x, y-.050, 0.], [x+.006, y-.053, .135], .015, HAZEL*.8, rng, tip=.8, around=7)

    def cover(x, y, lift, tone, kind, thick, wave, way):
        """A cloth over the straw, or over the cloth that is there already."""
        fold = wave*wares.folds(x, y, rng, .15, way, bare=.3)+.4*wave*wares.folds(x, y, rng, .07, way+.5, 3., .3)
        q = np.stack([x, y, level(x, y)+lift+fold], -1)
        wares.cloth(mesh, q, wares.aged(x.shape, tone, rng, q), kind, thick, back=3)
        return q
    s, t = np.meshgrid(np.linspace(-.93, .90, 84), np.linspace(-.86, .84, 48), indexing='ij')
    cover(.5*long*(s+.02*np.sin(3.*t+seed[0])), .5*wide*(t+.05*np.sin(4.*s+seed[1])), .010, [.42, .365, .26], 'linen', .002, .014, 1.3)
    dye = wares.DYES[7] if dye is None else dye
    if state == 'slept':
        # thrown back to the wall side when he got up
        s, t = np.meshgrid(np.linspace(0., 1., 78), np.linspace(0., 1., 46), indexing='ij')
        x = .5*long*(-.42+1.30*s+.10*np.sin(4.*t+seed[2]))
        y = .5*wide*(.02+.30*smooth((.35-s)/.35)-.42*smooth((s-.55)/.4)+t*(.92-.30*smooth((.35-s)/.35)+.42*smooth((s-.55)/.4))+.05*np.sin(7.*s))
        p = np.stack([x, 1.7*y, 0*x], -1).reshape(-1, 3)+seed
        heap = (.075*noise(p, .15)+.05*abs(noise(p, .06)-.5)).reshape(x.shape)*np.sin(np.pi*np.clip(t*1.05, 0., 1.))**.6*np.sin(np.pi*np.clip(.03+.95*s, 0., 1.))**.4
        q = np.stack([x, y, level(x, y)+.026+heap], -1)
        wares.cloth(mesh, q, wares.aged(x.shape, dye, rng, q), 'wool', .005, back=3)
    else:
        # rolled up and tied, as he carries it on the road
        t = np.linspace(-1., 1., 23)
        r = .088*(1.+.10*(noise(np.stack([t, 0*t, 0*t], 1)+seed, .3)-.5))*np.interp(abs(t), [0., .30, .36, .42, .96, 1.], [1., .97, .86, .97, 1.04, .94])
        o = np.array([.30*long, .01, float(level(.30*long, .01))+.080])
        tube(mesh, np.stack([o[0]+.030*np.sin(2.*t), o[1]+.33*t, o[2]+0*t], 1), r, dye, 'wool', 20, .95, squash=.86)
        for q in (-.36, .36):
            ring = np.linspace(0., 2*np.pi, 17)
            tube(mesh, np.stack([o[0]+.030*np.sin(2.*q)+.081*np.cos(ring), 0*ring+o[1]+.33*q, o[2]+.070*np.sin(ring)], 1), .0045, CORD, 'cord', 6, caps=False)
        for end in (-1., 1.):
            a = np.linspace(0., 8.*np.pi, 70)
            c = np.stack([o[0]+.030*np.sin(2.*end)+.078*a/a[-1]*np.cos(a), 0*a+o[1]+end*.332, o[2]+.066*a/a[-1]*np.sin(a)], 1)
            tube(mesh, c, .0016, np.asarray(dye)*.35, 'plain', 4, caps=False)
    return mesh


def truss(rng, long=1.15, r=.17):
    """Threshed straw bound twice, lying along x."""
    mesh = Mesh()
    n, m = 15, 25
    s, a = np.meshgrid(np.linspace(-.5, .5, n), np.linspace(0., 2*np.pi, m), indexing='ij')
    waist = 1.-.24*np.exp(-((abs(s)-.21)/.05)**2)+.20*np.clip((abs(s)-.30)/.2, 0., 1.)
    lump = 1.+.10*(noise(np.stack([s*long*.5, np.cos(a)*r, np.sin(a)*r], -1).reshape(-1, 3)+rng.uniform(0., 90., 3), .06).reshape(s.shape)-.5)
    size = r*waist*lump
    size[:, -1] = size[:, 0]
    q = np.stack([long*s, size*np.cos(a), np.maximum(.86*r+.88*size*np.sin(a), .004)], -1)
    normal = unit(np.cross(np.gradient(q, axis=1), np.gradient(q, axis=0)))
    normal[:, 0] = normal[:, -1] = unit(normal[:, 0]+normal[:, -1])
    # the grain of the map runs along the stalks
    mesh.add(q, normal, np.stack([a*r, long*s], -1)*1.3, np.array([.40, .315, .145])*lump[..., None], 'straw', made.grid(n, m, True), .85)
    k = 420
    b, far = rng.uniform(0., 6.28, k), r*1.10*np.sqrt(rng.random(k))
    end = np.where(rng.random(k) < .5, -1., 1.)
    o = np.stack([end*(.5*long-.05), far*np.cos(b), np.maximum(.86*r+.88*far*np.sin(b), .006)], 1)
    way = np.stack([end*rng.uniform(.07, .16, k), rng.normal(0., .018, k), rng.normal(0., .014, k)], 1)
    tip = o+way
    tip[:, 2] = np.maximum(tip[:, 2], .004)
    kit.rods(mesh, o, tip, .0024, kit.paint([.42, .335, .160], rng, k, .2, .05), 'plain', 5, .7)
    for x in (-.21, .21):
        ring = np.linspace(0., 2*np.pi, 21)
        w = r*.80
        tube(mesh, np.stack([0*ring+x*long, w*np.cos(ring), np.maximum(.86*r+.88*w*np.sin(ring), .008)], 1), .011, [.33, .255, .115], 'straw', 7, caps=False)
    return mesh


def block(rng, high=.40, r=.17, tone='bark'):
    """A length of a trunk, to sit on or to set something on."""
    mesh = Mesh()
    wobble = .03
    kit.turned(mesh, [0., 0., 0.], [(r*1.06, 0.), (r, .10), (r*.97, high-.012), (r*.94, high)], [.150, .118, .085], tone, 24, .9, wobble=wobble)
    kit.turned(mesh, [0., 0., high], [(r*.95, 0.), (0., 0.)], [.33, .24, .15], 'endgrain', 24, .85, wobble=wobble)
    return mesh


def tally_cord(rng, long=.55, many=23):
    """A cord from the origin down with a knot for each cart, in bunches of
    five as he counts them."""
    mesh = Mesh()
    t = np.linspace(0., 1., 40)
    p = np.stack([.012*np.sin(9.*t)*t, -.006-.004*np.sin(5.*t), -long*t], 1)
    tube(mesh, p, .0024, CORD, 'cord', 6, .9)
    for k in range(many):
        s = (.06+.0175*k+.022*(k//5))/long
        at = np.array([np.interp(s, t, p[:, c]) for c in range(3)])
        kit.turned(mesh, at-UP*.005, [(0., 0.), (.0050, .002), (.0058, .005), (.0046, .009), (0., .0105)], CORD*rng.uniform(.75, 1.05), 'cord', 8, .9, soft=True)
    kit.rods(mesh, [[0., .01, .004]], [[0., -.018, .002]], .0030, IRON, 'iron', 6, .6)
    return mesh


def perch(rng, long=1.15, high=1.52):
    """A pole in two forked posts. On it a man hangs his mail at night, and by
    day it dries his shirt."""
    mesh = Mesh()
    for s in (-1., 1.):
        x = s*.5*long
        leg(mesh, [x, 0., 0.], [x-.01*s, 0., high], .027, HAZEL*.85, rng, swell=.06, tip=.85)
        for t in (-1., 1.):
            leg(mesh, [x-.01*s, t*.004, high-.03], [x-.01*s, t*.060, high+.085], .015, HAZEL*.85, rng, tip=.75, around=7)
            # feet let into the post and wedged
            leg(mesh, [x, t*.21, .006], [x, t*.01, .30], .015, HAZEL*.8, rng, tip=.9, around=7)
    leg(mesh, [-.5*long-.13, 0., high+.030], [.5*long+.11, 0., high+.034], .019, ASH*.8, rng, swell=.04, tip=.85)
    return mesh


def larder(rng, drop=.62):
    """Bread and cheese in a basket on a cord from the origin, where neither
    rats nor hens get at them."""
    mesh = Mesh()
    r, z = .155, -drop
    mesh.join(street.basket(rng, .15, r).placed([0., 0., z], (1., 0.)))
    a = np.arange(3)*2*np.pi/3+rng.uniform(0., 2.)
    rim = np.stack([r*np.cos(a), r*np.sin(a), np.full(3, z+.155)], 1)
    kit.rods(mesh, rim, np.array([[.004*np.cos(q), .004*np.sin(q), z+.40] for q in a]), .0042, CORD, 'cord', 6)
    kit.rods(mesh, [[0., 0., z+.39]], [[0., 0., 0.]], .0050, CORD, 'cord', 6)
    market.loaf(mesh, np.array([-.03, .02, z+.055]), rng, .098, np.array([.20, .105, .045]))
    mesh.join(cheeses(rng, 1).placed([.075, -.035, z+.085], (.8, .6)))
    return mesh


def flail(rng, long=1.28):
    """A staff and its swingel, joined by a thong of eel skin, upright."""
    mesh = Mesh()
    leg(mesh, [0., 0., 0.], [0., 0., long], .0140, ASH, rng, swell=.05, tip=.95)
    tube(mesh, [[0., 0., long-.05], [0., -.010, long+.028], [.012, -.022, long+.030], [.022, -.026, long-.04]], .006, [.10, .065, .04], 'hide', 7, .7)
    leg(mesh, [.022, -.030, long-.02], [.040, -.034, long-.80], .0185, HAZEL*.9, rng, swell=.12, tip=1.05)
    return mesh


def sickle(rng):
    """The blade for the reaping, hung on a nail at the origin by its curve."""
    mesh = Mesh()
    a = np.linspace(.12*np.pi, 1.22*np.pi, 22)
    r = .150
    p = np.stack([r*np.cos(a), 0*a-.018, r*np.sin(a)-r], 1)
    inner = p*[1., 1., 1.]
    c = np.array([0., -.018, -r])
    wide = np.interp(np.linspace(0., 1., 22), [0., .15, .7, 1.], [.002, .016, .021, .012])
    inner = c+(p-c)*(1.-wide/r)[:, None]
    steel = np.array([.23, .225, .215])
    for side in (-1., 1.):
        q = np.stack([p+Y*side*.0016, inner+Y*side*.0003], 1)
        mesh.add(q, np.broadcast_to(Y*side, q.shape), q[..., ::2], np.stack([np.broadcast_to(steel*.6, p.shape), np.broadcast_to(steel*1.25, p.shape)], 1),
                 'iron', made.grid(22, 2, side > 0.), .42)
    end = p[-1]
    way = unit(np.array([.55, 0., -1.]))
    leg(mesh, end, end+way*.135, .0125, ASH, rng, swell=.25, tip=1.1, around=9)
    kit.rods(mesh, [[0., 0., -.004]], [[0., -.045, .002]], .0030, IRON, 'iron', 6, .6)
    return mesh


def spade(rng, long=1.02):
    """A wooden spade with an iron shoe, upright, its blade above."""
    mesh = Mesh()
    leg(mesh, [0., 0., 0.], [0., 0., long], .0165, ASH*.8, rng, swell=.04, tip=1.05)
    board(mesh, [0., 0., long-.04], [0., 0., long+.25], .165, .020, ASH*.6, rng, up=-Y, worn=.6)
    kit.beams(mesh, [[0., 0., long+.17]], [[0., 0., long+.285]], .176, .024, np.array(IRON)*1.1, rng, up=-Y, cuts=2, edge=.004, kind='iron', rough=.55)
    leg(mesh, [-.065, 0., .012], [.065, 0., .012], .0135, ASH*.8, rng, tip=1., around=8)
    return mesh
