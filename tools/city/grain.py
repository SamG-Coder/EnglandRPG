"""Surfaces that York makes for itself, in the form of the village's maps."""
import hashlib

import numpy as np

SIDE, METRES = 1024, 1.1


def cloud(rng, low, high, lean=(1., 1.), side=SIDE):
    """Noise without a seam, between two numbers of waves to the side."""
    k = np.fft.fftfreq(side, 1./side)
    x, y = np.meshgrid(k*lean[0], k[:side//2+1]*lean[1], indexing='ij')
    r = np.hypot(x, y)
    keep = np.where((r >= low) & (r <= high), 1./np.maximum(r, 1.), 0.)
    field = np.fft.irfft2(np.fft.rfft2(rng.normal(size=(side, side)))*keep, s=(side, side))
    return field/field.std()


def limestone():
    """Sawn and tooled magnesian limestone, one row of furrows beside the
    other, slantwise as the mason sits. Rows are y, columns are x."""
    rng = np.random.default_rng(1368)
    y, x = np.meshgrid(np.arange(SIDE)/SIDE, np.arange(SIDE)/SIDE, indexing='ij')
    warp, slow = cloud(rng, 2, 14), cloud(rng, 1, 5)
    row = 22*(y-x)+.07*warp
    number = np.floor(row).astype(int) % 22
    start, press = rng.uniform(0., 1., 22)[number], rng.uniform(.6, 1.2, 22)[number]
    furrow = 104*(x+y)+start+.10*cloud(rng, 3, 24)
    tooth = abs((furrow % 1.)-.5)*2.
    edge = np.minimum(row % 1., 1.-row % 1.)
    clear = np.clip(.45+.55*cloud(rng, 3, 12), 0., 1.)*press*np.clip(edge*9., .1, 1.)
    bed = cloud(rng, 5, 90, (.2, 1.))
    fine, grit = cloud(rng, 30, 200), cloud(rng, 150, 480)
    holes = np.clip(cloud(rng, 40, 120)-2.05, 0., 1.)*np.clip(.7+slow, 0., 1.)
    high = .55*tooth*clear+.09*fine+.045*grit+.11*bed-1.8*holes+.35*warp     # millimetres
    step = 1000.*METRES/SIDE
    dx = (np.roll(high, -1, 1)-np.roll(high, 1, 1))/(2.*step)
    dy = (np.roll(high, -1, 0)-np.roll(high, 1, 0))/(2.*step)
    n = np.stack([-1.25*dx, -1.25*dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    tone = np.exp(.065*bed+.045*fine+.04*grit+.05*slow-.13*(1.-tooth)*clear-1.2*holes)*.62
    warm = .025*cloud(rng, 2, 12)+.018*bed
    fleck = np.clip(cloud(rng, 60, 200)-2.7, 0., 1.)[..., None]
    colour = tone[..., None]*(1.+warm[..., None]*np.array([1., .15, -1.3]))
    colour = colour*(1.-fleck*np.array([.25, .5, .75]))
    rough = np.clip(.90-.05*fine*.5+.05*holes, .7, 1.)

    return packed(colour, n, rough, METRES)


def packed(colour, n, rough, metres):
    """Colour in linear light, normals and roughness as one record."""
    def bytes_(v):
        return np.clip(np.rint(v*255.), 0, 255).astype('u1')
    s = np.clip(colour, 0., 1.)
    s = np.where(s < .0031308, 12.92*s, 1.055*np.maximum(s, 1e-6)**(1./2.4)-.055)
    full = np.full((SIDE, SIDE, 1), 255, 'u1')
    planes = [np.concatenate([bytes_(s), full], -1), np.concatenate([bytes_(.5+.5*n), full], -1),
              np.concatenate([full, bytes_(rough)[..., None], full*0, full], -1)]
    record = np.concatenate([np.array([SIDE, SIDE], '<u4')]+[np.ascontiguousarray(p).view('<u4').ravel()
                                                            for p in planes])
    return record, dict(texels=[SIDE, SIDE], metres=[metres, metres],
                        sha256=hashlib.sha256(record.tobytes()).hexdigest())


def render():
    """Lime plaster floated by hand and brushed with limewash in both ways,
    with hair in it."""
    rng = np.random.default_rng(1369)
    metres = 1.7
    slow, mid = cloud(rng, 1, 6), cloud(rng, 5, 22)
    fine, grit = cloud(rng, 40, 170), cloud(rng, 170, 500)
    # where the float was set down and drawn along
    float_ = np.tanh(1.6*cloud(rng, 14, 60, (1., .45)))
    lay = 1./(1.+np.exp(-4.*cloud(rng, 1, 7)))
    flat_, tall = cloud(rng, 20, 330, (1., .10)), cloud(rng, 20, 330, (.10, 1.))
    brush = flat_*lay+tall*(1.-lay)
    bits = np.clip(cloud(rng, 70, 210)-2.6, 0., 1.)
    hair = np.clip(cloud(rng, 30, 420, (1., .16))-2.7, 0., 1.)
    high = .16*brush+.10*fine+.05*grit+.85*mid+.34*float_+.16*np.tanh(3.*cloud(rng, 2, 12))-1.3*bits
    step = 1000.*metres/SIDE
    dx = (np.roll(high, -1, 1)-np.roll(high, 1, 1))/(2.*step)
    dy = (np.roll(high, -1, 0)-np.roll(high, 1, 0))/(2.*step)
    n = np.stack([-1.5*dx, -1.5*dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    tone = .63*np.exp(.035*brush+.022*fine+.02*grit+.040*slow+.022*mid+.034*float_-.55*bits)
    warm = .012+.009*cloud(rng, 2, 14)+.10*bits
    colour = tone[..., None]*(1.+warm[..., None]*np.array([1., .1, -1.2]))
    colour = colour*(1.-hair[..., None]*np.array([.20, .30, .42]))
    return packed(colour, n, np.clip(.93-.03*brush, .75, 1.), metres)


def clay(record):
    """The village's soil without its chips of chalk. York lies on clay and
    river gravel, so what shines there is brown."""
    w, h = int(record[0]), int(record[1])
    out = record.copy()
    c = out[2:2+w*h].view('u1').reshape(-1, 4)
    light = c[:, :3].max(1).astype(float)
    much = np.clip((light-150.)/60., 0., 1.)[:, None]
    keep = 150./np.maximum(light, 150.)
    dull = c[:, :3]*keep[:, None]*np.array([1., .93, .80])
    c[:, :3] = np.rint(c[:, :3]+(dull-c[:, :3])*much*.9)
    return out


OWN = {'limestone': limestone, 'render': render}
