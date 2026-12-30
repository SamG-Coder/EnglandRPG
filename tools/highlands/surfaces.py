"""Maps that only this place has: the ruffled loch, shingle and the grain of a
broken stone. The first and the last come from the scene of the winter wood."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE.parent/'city'), str(HERE.parent/'way')]
import floor  # noqa: E402  (gives the kit its fallen leaves and its loam)
import grain  # noqa: E402
import kit  # noqa: E402

WAVES = (34., 1536)


def ruffle():
    """A long loch under a light wind from the south west: short steep waves with
    smaller ones on them. The slopes are those of real water; what a point of
    the picture cannot show is in its roughness."""
    metres, side = WAVES
    rng = np.random.default_rng(2309)
    k = np.fft.fftfreq(side, metres/side)*2.*np.pi
    kx, ky = np.meshgrid(k, k)
    r = np.hypot(kx, ky)
    r[0, 0] = 1.
    peak = 2.*np.pi/2.2
    wind = np.array([.72, .69])
    toward = np.clip((kx*wind[0]+ky*wind[1])/r, 0., 1.)
    amp = np.sqrt(np.exp(-1.25*(peak/r)**2)*r**-4.*(toward**2.2+.04))*(r < np.pi*side/metres*.8)
    field = np.fft.fft2(rng.normal(size=(side, side)))*amp
    dx, dy = np.fft.ifft2(1j*kx*field).real, np.fft.ifft2(1j*ky*field).real
    size = .15/np.sqrt((dx*dx+dy*dy).mean())
    n = np.stack([-dx*size, -dy*size, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    crest = np.fft.ifft2(field).real
    crest /= crest.std()
    tone = np.array([.42, .40, .37])*np.exp(.10*crest)[..., None]
    record, row = grain.packed(tone, n, np.full((side, side), .50), metres)
    return record, dict(row, layer='water')


def gravel():
    """Small stones washed out of the banks and trodden into grey-brown earth.
    The larger ones are real and lie on it, see shore.py."""
    rng = np.random.default_rng(2307)
    metres, side = 2.1, 1280
    px = side/metres
    cloud = lambda low, high: grain.cloud(rng, metres*low, min(metres*high, .49*side), side=side)
    slow, mid, fine = cloud(.7, 5.), cloud(8., 60.), cloud(90., 330.)
    high = 1.1*mid+.45*fine
    tone = np.exp(.16*slow+.16*mid+.14*fine)[..., None]*np.array([.150, .124, .100])
    kinds = np.array([(.27, .24, .215), (.21, .185, .165), (.33, .305, .275), (.27, .195, .155), (.175, .16, .145), (.38, .355, .33)])
    for k in range(int(5200*metres**2)):
        r = float(np.clip(.0040*np.exp(rng.normal(0., .52)), .0018, .015))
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
        rgb = kinds[rng.integers(len(kinds))]*np.exp(rng.normal(0., .18)+.12*rng.normal(size=len(i)))[:, None]
        tone[q] += (rgb-tone[q])*w[:, None]
    over = sum(np.maximum(ndimage.gaussian_filter(high, s*px, mode='wrap')-high, 0.) for s in (.002, .006))
    tone = tone*np.exp(-.28*np.minimum(over, 4.))[..., None]
    record, row = grain.packed(np.clip(tone, .004, .9), floor.normals(high, metres, .8), np.clip(.87+.04*fine, .6, 1.), metres)
    return record, dict(row, layer='soil')


def crag():
    """The face of a stone from this shore: a coarse sandstone, grain beside grain,
    here and there a small pebble or its hole, a crack like a hair, and old
    lichen as thin as paint."""
    rng = np.random.default_rng(4931)
    side, metres = 1024, .80
    px = side/metres
    grains, pits, slow, mid = (grain.cloud(rng, *q, side=side) for q in ((150., 500.), (34., 154.), (2., 14.), (11., 46.)))
    # grains of every size, or it would look like leather
    rest = sum(w*grain.cloud(rng, *q, side=side) for w, q in ((.55, (20., 90.)), (.45, (70., 260.)), (.40, (240., 500.))))
    high = .22*grains+.55*rest-1.1*np.maximum(pits-.9, 0.)+.8*slow+.5*mid
    tone = .66*np.exp(.08*grains+.13*rest+.10*pits+.13*slow+.09*mid)[..., None]*np.array([1., .985, .965])
    g = np.arange(-60, 61)/px
    x, y = np.meshgrid(g, g)
    for k in range(540):
        r = float(np.clip(.0026*np.exp(rng.normal(0., .5)), .0012, .010))
        cy, cx = rng.integers(0, side, 2)
        a, thin = rng.uniform(0., np.pi), rng.uniform(.5, .95)
        u, v = (x*np.cos(a)+y*np.sin(a))/r, (y*np.cos(a)-x*np.sin(a))/(r*thin)
        ang = np.arctan2(v, u)
        d = np.hypot(u, v)*(1.+.16*np.cos(2.*ang+k)+.11*np.cos(3.*ang+1.7*k)+.07*np.cos(5.*ang+2.9*k))
        on = np.clip((1.-d)*r*px+.5, 0., 1.)
        i, j = np.where(on > .02)
        q = (i+cy-60) % side, (j+cx-60) % side
        out = rng.random() < .3
        dome = 300.*r*np.sqrt(np.clip(1.-d[i, j]**2, 0., 1.))
        high[q] += np.where(out, -.8, .6)*dome*on[i, j]
        shade = np.array([1., .98, .95])*np.exp(rng.normal(.04, .13))*(.80 if out else 1.)
        tone[q] *= 1.+(shade-1.)*on[i, j][:, None]
    crack = abs(mid+.35*pits)
    crack = np.clip(1.-crack/.035, 0., 1.)*np.clip((slow-.55)/.5, 0., 1.)
    high -= 1.6*crack
    tone *= (1.-.35*crack)[..., None]
    crust = np.clip((.55*mid+.30*pits+.55*np.roll(slow, side//3, 0)-1.02)/.16, 0., 1.)
    tone += (np.array([.86, .86, .80])*np.exp(.12*grains)[..., None]-tone)*(.42*crust)[..., None]
    high += .35*crust
    record, row = grain.packed(np.clip(tone, .04, .96), floor.normals(high, metres, .60), np.clip(.88+.04*grains, .6, 1.), metres)
    return record, dict(row, layer='stone')


def register(name, make, metres):
    if name not in kit.KIND:
        kit.KIND[name] = len(kit.KINDS)
        kit.KINDS.append(name)
    grain.OWN[name] = make
    kit.METRES[name] = np.array([metres, metres])


register('ruffle', ruffle, WAVES[0])
register('gravel', gravel, 2.1)
register('crag', crag, .80)
