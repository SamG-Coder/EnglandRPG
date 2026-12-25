"""The floor of a wood as two surfaces: fallen leaves, and the damp dark earth
where feet and wheels have ground them to crumbs."""
import numpy as np

import grain
import kit

# So much finer than in the village the soil and the turf are drawn near the
# road. From a man's height the blades of the map are else as wide as a finger.
FINER = 2.3
DRIFTS = 10                      # kinds of loose leaves
# How many metres of the road each covers before it comes again, and its texels.
# Of a map of half a metre one sees the seams as scales all over the road.
LEAVES, LOAM = (1.8, 1024), (1.9, 1024)


def normals(high, metres, strength):
    """high is in millimetres."""
    step = 1000.*metres/len(high)
    dx = (np.roll(high, -1, 1)-np.roll(high, 1, 1))/(2.*step)
    dy = (np.roll(high, -1, 0)-np.roll(high, 1, 0))/(2.*step)
    n = np.stack([-strength*dx, -strength*dy, np.ones_like(dx)], -1)
    return n/np.linalg.norm(n, axis=-1, keepdims=True)


def soil(colour, n, rough, metres):
    """A map that the picture is told to treat as it does the soil. Else what
    lies in the shade turns grey, and one sees where the two meet. The corners
    near the road ask for FINER as many metres as they are apart."""
    record, row = grain.packed(colour, n, rough, FINER*metres)
    return record, dict(row, layer='soil')


def litter():
    """The floor under oak, hazel and ash in September: what fell last year has
    gone brown and broken, one piece on the other, with crumbs, twigs and dark
    earth between them. Only a few leaves are whole, and fewer are of this year."""
    rng = np.random.default_rng(1370)
    metres, side = LEAVES
    cloud = lambda low, high: grain.cloud(rng, metres*low, min(metres*high, .49*side), side=side)
    px = side/metres
    high = 1.2*cloud(2.4, 31.)+.5*cloud(47., 400.)
    tone = np.exp(.22*cloud(30., 400.)+.10*cloud(3., 12.))[..., None]*[.070, .050, .033]
    kinds = np.array([[.150, .098, .055], [.176, .118, .066], [.112, .076, .046], [.200, .146, .090],
                      [.086, .061, .041], [.138, .100, .062], [.165, .102, .052]])
    # So much of the ground every layer covers. The crumbs lie deepest.
    count = int(9500*metres**2)
    for k in range(count):
        layer = k/count
        crumb = rng.random() < .62-.42*layer
        kind = int(rng.choice(3, p=[.45, .35, .20]))        # oak, hazel, leaflets of ash
        long = [rng.uniform(.034, .068), rng.uniform(.030, .054), rng.uniform(.026, .046)][kind]
        wide = long*[.48, .78, .32][kind]*rng.uniform(.65, 1.05)
        r = int(np.ceil(.56*long*px))
        cx, cy = rng.integers(0, side, 2)
        g = np.arange(-r, r+1)/px
        x, y = np.meshgrid(g, g)
        a = rng.uniform(0., 2.*np.pi)
        u, v = (x*np.cos(a)+y*np.sin(a))/long+.5, (y*np.cos(a)-x*np.sin(a))/(.5*wide)
        v = v+rng.normal(0., 1.1)*(u-.5)**2
        inside = np.clip(u*(1.-u), 0., 1.)
        shape = {0: 1.75*np.sqrt(inside)*(.86+.15*np.cos(u*2.*np.pi*4.5+rng.uniform(0., 6.))),
                 1: 1.95*np.sqrt(inside)*(1.-.18*u), 2: 1.9*np.sqrt(inside)}[kind]
        # how much of each texel it covers, so that no edge is a stair
        on = np.clip((shape-abs(v))*.5*wide*px+.5, 0., 1.)*(inside > 0.)
        if crumb or rng.random() < .40:
            # part of it has rotted away or lies under others
            for _ in range(2 if crumb else 1):
                b, bite = rng.uniform(0., 2.*np.pi), rng.uniform(4., 9.)
                far = (u-.5)*np.cos(b)+.5*v*np.sin(b)+.018*np.sin(bite*(v-u)*1.7+k)
                on = on*np.clip((rng.uniform(-.12, .10) if crumb else rng.uniform(0., .3))*long*px-far*long*px+.5, 0., 1.)
        i, j = np.where(on > .02)
        if not len(i):
            continue
        on, u, v = on[i, j], u[i, j], v[i, j]
        vein = np.exp(-(v/.07)**2)+.40*np.exp(-(((abs(v)*.8-u) % .16-.08)/.022)**2)
        # It is curled at its edges, and lies on one of them.
        roll, lean = rng.uniform(.5, 3.2)*np.sign(rng.normal()+.5), rng.normal(0., 1.8, 2)
        lift = 1.5+2.2*layer+roll*v*v+lean[0]*(u-.5)+lean[1]*.5*v
        colour = kinds[rng.integers(len(kinds))]*np.exp(rng.normal(0., .16)+.22*(layer-.6))
        if rng.random() < .015:                              # one of this year
            colour = np.array([.172, .140, .070])*np.exp(rng.normal(0., .12))
        spots = np.exp(-.35*np.clip(np.sin(u*rng.uniform(8., 26.)+k)*np.sin(v*rng.uniform(3., 9.)+.7*k), 0., 1.))
        rgb = (colour*(1.+.20*vein*spots-.10*v*v)[:, None])*(spots*np.exp(.07*rng.normal(size=len(i))))[:, None]
        q = (i+cy-r) % side, (j+cx-r) % side
        high[q] += (high[q]*.35+lift-.35*vein-high[q])*on
        tone[q] += (rgb-tone[q])*on[:, None]
    for k in range(int(70*metres**2)):                                  # twigs and stalks
        long, thick = .02+.10*rng.random()**2, rng.uniform(.0006, .0019)
        a, bow = rng.uniform(0., np.pi), rng.normal(0., .10)
        g = np.arange(-int(.56*long*px)-2, int(.56*long*px)+3)/px
        x, y = np.meshgrid(g, g)
        u, v = (x*np.cos(a)+y*np.sin(a))/long, (y*np.cos(a)-x*np.sin(a))/thick
        v = v-4.*bow*long/thick*u*u
        on = np.clip((1.-abs(v))*thick*px+.5, 0., 1.)*(abs(u) < .5)
        i, j = np.where(on > .02)
        on, v = on[i, j], v[i, j]
        q = tuple((c+rng.integers(0, side)) % side for c in (i, j))
        high[q] += (3.6+1000.*thick*np.sqrt(np.clip(1.-v*v, 0., 1.))-high[q])*on
        tone[q] += (np.array([.110, .083, .060])*np.exp(rng.normal(0., .3)-.25*v)[:, None]-tone[q])*on[:, None]
    # What lies deep or beside something higher gets little light.
    from scipy import ndimage
    over = sum(np.maximum(ndimage.gaussian_filter(high, r*px, mode='wrap')-high, 0.) for r in (.0025, .008))
    tone = tone*np.exp(-.30*np.minimum(over, 4.))[..., None]
    return soil(np.clip(tone*2., .004, .9), normals(high, metres, .75), np.clip(.84+.05*cloud(16., 156.), .55, 1.), metres)


def loam():
    """Earth of the wood, trodden, with crumbs, threads of bark and small
    stones."""
    rng = np.random.default_rng(1371)
    metres, side = LOAM
    cloud = lambda low, high: grain.cloud(rng, metres*low, min(metres*high, .49*side), side=side)
    slow, mid, fine, grit = cloud(1., 7.), cloud(6., 40.), cloud(40., 180.), cloud(160., 500.)
    high = 1.9*mid+.75*fine+.32*grit+.9*np.clip(cloud(24., 70.)-.9, 0., 2.)
    tone = np.exp(.07*slow+.13*mid+.10*fine+.07*grit)[..., None]*np.array([.30, .235, .172])
    px = side/metres
    for k in range(int(1500*metres**2)):
        r = float(np.clip(.0032*np.exp(rng.normal(0., .55)), .0016, .017))
        n = int(np.ceil(1.5*r*px))
        cx, cy = rng.integers(0, side, 2)
        g = np.arange(-n, n+1)/px
        x, y = np.meshgrid(g, g)
        a, thin = rng.uniform(0., np.pi), rng.uniform(.55, 1.)
        u, v = (x*np.cos(a)+y*np.sin(a))/r, (y*np.cos(a)-x*np.sin(a))/(r*thin)
        d = u*u+v*v+.25*np.cos(3.*np.arctan2(v, u)+k)
        i, j = np.where(d < 1.)
        q = (i+cy-n) % side, (j+cx-n) % side
        high[q] += 620.*r*np.sqrt(1.-np.clip(d[i, j], 0., 1.))
        stone = rng.random() < .25
        tone[q] = (np.array([.40, .36, .30]) if stone else np.array([.24, .18, .125]))*np.exp(rng.normal(0., .22))
    for k in range(int(420*metres**2)):                                  # crumbs of leaves and bark
        long, wide = rng.uniform(.006, .034), rng.uniform(.0015, .006)
        n = int(np.ceil(long*px))
        cx, cy = rng.integers(0, side, 2)
        g = np.arange(-n, n+1)/px
        x, y = np.meshgrid(g, g)
        a = rng.uniform(0., np.pi)
        u, v = (x*np.cos(a)+y*np.sin(a))/(.5*long), (y*np.cos(a)-x*np.sin(a))/wide
        i, j = np.where((abs(u) < 1.) & (abs(v) < 1.-.5*abs(u)))
        q = (i+cy-n) % side, (j+cx-n) % side
        high[q] += .7
        tone[q] = np.array([.30, .20, .11])*np.exp(rng.normal(0., .3))
    return soil(np.clip(tone, .004, .9), normals(high, metres, .8), np.clip(.86+.05*fine, .6, 1.), metres)


def drift(rng):
    """Loose leaves on a spot as wide as an arm is long. Each is folded along
    its middle and curled, and lies on others or on its edge."""
    n = int(rng.integers(70, 120))
    at = rng.normal(0., .21, (n, 2))*[1., rng.uniform(.6, 1.)]
    long = rng.uniform(.045, .095, n)
    wide = long*rng.choice([.27, .40, .20], n)*rng.uniform(.8, 1.1, n)
    a = rng.uniform(0., 2.*np.pi, n)
    fold, curl = rng.uniform(.15, .8, n), rng.normal(.10, .16, n)
    tilt, roll = rng.normal(0., .22, n), rng.normal(0., .28, n)
    u = np.array([-.5, -.16, -.16, -.16, .2, .2, .2, .52])
    v = np.array([0., -1., 0., 1., -.86, 0., .86, 0.])
    x, y = u[None]*long[:, None], v[None]*wide[:, None]
    z = abs(v)[None]*(fold*wide)[:, None]+(u*u*4.)[None]*(curl*long)[:, None]+x*tilt[:, None]+y*roll[:, None]
    z = z-z.min(1, keepdims=True)*.8+.002+.012*rng.random(n)[:, None]
    p = np.stack([at[:, :1]+x*np.cos(a)[:, None]-y*np.sin(a)[:, None],
                  at[:, 1:]+x*np.sin(a)[:, None]+y*np.cos(a)[:, None], z], -1)
    f = np.array([[0, 1, 2], [0, 2, 3], [1, 4, 5], [1, 5, 2], [2, 5, 6], [2, 6, 3], [4, 7, 5], [5, 7, 6]])
    face = np.cross(p[:, f[:, 1]]-p[:, f[:, 0]], p[:, f[:, 2]]-p[:, f[:, 0]])
    face *= np.where(face[..., 2:] < 0., -1., 1.)
    normal = np.zeros_like(p)
    for k in range(3):
        for t in range(len(f)):
            normal[:, f[t, k]] += face[:, t]
    normal = kit.unit(normal)
    tones = np.array([[.27, .175, .088], [.33, .23, .125], [.20, .13, .073], [.37, .285, .165], [.29, .24, .085], [.16, .11, .07]])
    tone = tones[rng.integers(len(tones), size=n)]*np.exp(rng.normal(0., .20, (n, 1)))
    tone = tone[:, None]*(1.-.22*(abs(v) < .1))[None, :, None]
    mesh = kit.Mesh()
    # they borrow the grain of the earth, so that the picture takes them for it
    chart = FINER*np.stack([x, y], -1)+rng.random((n, 1, 2))
    mesh.add(p.reshape(-1, 3), normal.reshape(-1, 3), chart.reshape(-1, 2), tone.reshape(-1, 3), 'loam',
             (f[None]+8*np.arange(n)[:, None, None]).reshape(-1, 3), .82)
    return mesh


for name, make in (('litter', litter), ('loam', loam)):
    if name not in kit.KIND:
        kit.KIND[name] = len(kit.KINDS)
        kit.KINDS.append(name)
    grain.OWN[name] = make
