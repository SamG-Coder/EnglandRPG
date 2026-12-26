"""Surfaces of this scene: gravel, the grain of bark, the ruffled river, and the
bark that comes with the trees."""
import numpy as np
from scipy import ndimage

import floor  # noqa: F401  (gives the kit its fallen leaves and its loam)
import grain
import kit


def gravel():
    """Small stones trodden into grey-brown earth. Its larger stones are real
    ones and lie on it, see loose.py."""
    rng = np.random.default_rng(2207)
    metres, side = 2.1, 1536
    px = side/metres
    cloud = lambda low, high: grain.cloud(rng, metres*low, min(metres*high, .49*side), side=side)
    slow, mid, fine = cloud(.7, 5.), cloud(8., 60.), cloud(90., 330.)
    high = 1.1*mid+.45*fine
    tone = np.exp(.16*slow+.16*mid+.14*fine)[..., None]*np.array([.155, .126, .098])
    greys = np.array([(.27, .25, .22), (.21, .19, .165), (.33, .31, .275), (.24, .205, .165), (.175, .16, .14), (.40, .38, .345)])
    for k in range(int(5200*metres**2)):
        r = float(np.clip(.0036*np.exp(rng.normal(0., .50)), .0018, .013))
        n = int(np.ceil(1.35*r*px))+1
        cy, cx = rng.integers(0, side, 2)
        g = np.arange(-n, n+1)/px
        x, y = np.meshgrid(g, g)
        a, thin = rng.uniform(0., np.pi), rng.uniform(.55, 1.)
        u, v = (x*np.cos(a)+y*np.sin(a))/r, (y*np.cos(a)-x*np.sin(a))/(r*thin)
        ang = np.arctan2(v, u)
        d = np.hypot(u, v)*(1.+.12*np.cos(3.*ang+k)+.07*np.cos(5.*ang+1.7*k))
        on = np.clip((1.-d)*r*thin*px+.5, 0., 1.)
        i, j = np.where(on > .02)
        w, dd = on[i, j], np.clip(d[i, j], 0., 1.)
        q = (i+cy-n) % side, (j+cx-n) % side
        top = high[q].mean()*.4+650.*r*np.minimum(np.sqrt(1.-dd*dd), .72)*rng.uniform(.6, 1.)
        high[q] += (top-high[q])*w
        rgb = greys[rng.integers(len(greys))]*np.exp(rng.normal(0., .18)+.12*rng.normal(size=len(i)))[:, None]
        tone[q] += (rgb-tone[q])*w[:, None]
    over = sum(np.maximum(ndimage.gaussian_filter(high, s*px, mode='wrap')-high, 0.) for s in (.002, .006))
    tone = tone*np.exp(-.28*np.minimum(over, 4.))[..., None]
    record, row = grain.packed(np.clip(tone, .004, .9), floor.normals(high, metres, .8), np.clip(.87+.04*fine, .6, 1.), metres)
    return record, dict(row, layer='soil')


def crust():
    """The fine grain on a plate of old bark: threads along the stem, crumbs and
    dots of lichen. Its plates and furrows are real, see trunks.py."""
    rng = np.random.default_rng(2208)
    metres, side = .30, 1024
    along = grain.cloud(rng, 5., 200., (4.5, 1.), side)
    crumbs, slow, small = grain.cloud(rng, 40., 420., side=side), grain.cloud(rng, 1., 8., side=side), grain.cloud(rng, 14., 60., side=side)
    high = .30*along+.17*crumbs+.20*small
    tone = np.exp(.17*along+.10*crumbs+.12*slow)[..., None]*np.array([.40, .345, .295])
    pale = np.clip((small+.5*slow-1.35)*1.4, 0., 1.)[..., None]*.5
    tone = tone*(1.-pale)+np.array([.50, .51, .45])*pale
    record, row = grain.packed(np.clip(tone, .01, .9), floor.normals(high, metres, .8), np.clip(.90+.03*crumbs, .7, 1.), metres)
    return record, dict(row, layer='bark')


WAVES = (46., 2048)


def ruffle():
    """A broad river under a fresh wind: short steep waves that run to the shore, with
    smaller ones on them. The slopes are those of real water; what a point of
    the picture cannot show is in its roughness."""
    metres, side = WAVES
    rng = np.random.default_rng(2209)
    k = np.fft.fftfreq(side, metres/side)*2.*np.pi
    kx, ky = np.meshgrid(k, k)
    r = np.hypot(kx, ky)
    r[0, 0] = 1.
    # A young wind sea of waves two and a half metres long.
    peak = 2.*np.pi/2.6
    wind = np.array([.50, -.866])
    toward = np.clip((kx*wind[0]+ky*wind[1])/r, 0., 1.)
    amp = np.sqrt(np.exp(-1.25*(peak/r)**2)*r**-4.*(toward**2.5+.03))*(r < np.pi*side/metres*.8)
    field = np.fft.fft2(rng.normal(size=(side, side)))*amp
    dx, dy = np.fft.ifft2(1j*kx*field).real, np.fft.ifft2(1j*ky*field).real
    size = .19/np.sqrt((dx*dx+dy*dy).mean())
    dx, dy = dx*size, dy*size
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    crest = np.fft.ifft2(field).real
    crest /= crest.std()
    tone = np.array([.42, .40, .37])*np.exp(.10*crest)[..., None]
    # Up to two hands wide the ripples are drawn. This is for what is finer.
    record, row = grain.packed(tone, n, np.full((side, side), .50), metres)
    return record, dict(row, layer='water')


def bark_of(tree):
    """The map that belongs to a tree, as it came."""
    colour, normal, orm = tree.maps
    side = colour.shape[0]
    import hashlib
    planes = [np.ascontiguousarray(p).view('<u4').ravel() for p in (colour, normal, orm)]
    record = np.concatenate([np.array([colour.shape[1], side], '<u4')]+planes)
    return record, dict(texels=[colour.shape[1], side], metres=[1., 1.], layer='bark', sha256=hashlib.sha256(record.tobytes()).hexdigest())


def register(name, make, metres):
    if name not in kit.KIND:
        kit.KIND[name] = len(kit.KINDS)
        kit.KINDS.append(name)
    grain.OWN[name] = make
    kit.METRES[name] = metres


register('gravel', gravel, 2.1)
def chip():
    """Grains and small pits on a broken stone."""
    rng = np.random.default_rng(4731)
    side, metres = 512, .064
    grains, pits = grain.cloud(rng, 30., 200., side=side), grain.cloud(rng, 8., 60., side=side)
    tone = .82*np.exp(.16*grains+.10*pits)[..., None]*np.array([1., .99, .97])
    high = .00010*grains-.00022*np.maximum(pits-.6, 0.)
    record, row = grain.packed(np.clip(tone, .05, .98), floor.normals(high, metres, .8), np.clip(.80+.05*grains, .6, 1.), metres)
    return record, dict(row, layer='stone')


register('chip', chip, .064)
register('crust', crust, .30)
register('ruffle', ruffle, WAVES[0])
