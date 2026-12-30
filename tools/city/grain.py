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


def struck(rng, high, lie, worn, count):
    """The marks of the mason's axe: short grooves side by side, which turn from one patch
    to the next as he moved, and are gone where the weather has been at the stone. In
    millimetres, as is everything here that says how high the surface is."""
    step = 1000.*METRES/SIDE
    at = rng.uniform(0., SIDE, (count, 2))
    i, j = at.astype(int).T
    turn = lie[i, j]+rng.normal(0., .20, count)
    long, wide = rng.uniform(9., 30., count)/step, rng.uniform(1.5, 3.3, count)/step
    deep = rng.uniform(.10, .42, count)*worn[i, j]
    for (y, x), t, l, w, d in zip(at, turn, long, wide, deep):
        if d < .03:
            continue
        r = int(np.ceil(.5*l+w))+1
        u, v = np.meshgrid(np.arange(-r, r+1), np.arange(-r, r+1), indexing='ij')
        u, v = u+int(y)-y, v+int(x)-x
        along, across = u*np.sin(t)+v*np.cos(t), u*np.cos(t)-v*np.sin(t)
        cut = d*np.clip(1.-(across/w)**2, 0., 1.)*np.clip(1.-(2.*along/l)**4, 0., 1.)
        rows, cols = np.ix_((np.arange(-r, r+1)+int(y)) % SIDE, (np.arange(-r, r+1)+int(x)) % SIDE)
        high[rows, cols] = np.minimum(high[rows, cols], -cut)
    return high


def spots(rng, count, small, large):
    """Round patches with ragged rims, from none to one, and which of them it is."""
    step = 1000.*METRES/SIDE
    cover, which = np.zeros((SIDE, SIDE)), np.zeros((SIDE, SIDE), int)
    ragged = cloud(rng, 12, 90)
    for n in range(count):
        y, x = rng.uniform(0., SIDE, 2)
        r = small*(large/small)**(rng.random()**1.7)/step
        k = int(np.ceil(1.5*r))+1
        rows, cols = np.ix_((np.arange(-k, k+1)+int(y)) % SIDE, (np.arange(-k, k+1)+int(x)) % SIDE)
        far = np.hypot(np.arange(-k, k+1)[:, None], np.arange(-k, k+1)[None]*rng.uniform(.75, 1.3))/r+.16*ragged[rows, cols]
        own = np.clip((1.-far)/.22, 0., 1.)
        more = own > cover[rows, cols]
        which[rows, cols] = np.where(more, n, which[rows, cols])
        cover[rows, cols] = np.maximum(cover[rows, cols], own)
    return cover, which


def limestone():
    """Magnesian limestone, dressed with an axe and then a hundred years in the weather:
    cream and honey going grey, pitted, flaked here and there, with pale and yellow
    lichen on it and soot in its hollows. Rows are y, columns are x."""
    rng = np.random.default_rng(1368)
    slow, mid = cloud(rng, 1, 4), cloud(rng, 4, 18)
    fine, grit = cloud(rng, 26, 170), cloud(rng, 160, 490)
    worn = np.clip(.42+.62*cloud(rng, 2, 9), 0., 1.)
    high = struck(rng, np.zeros((SIDE, SIDE)), .8+1.1*cloud(rng, 1, 5), worn, 7000)
    # Flakes have come off with a sharp edge. Below them the stone is rough.
    flaked = np.clip((cloud(rng, 2, 16)+.25*cloud(rng, 20, 90)-1.15)/.16, 0., 1.)
    high = high*(1.-flaked)-flaked*(.9+.30*mid+.24*fine)
    pitted = np.clip(.35+.55*cloud(rng, 1, 6), 0., 1.)
    pits = np.clip((cloud(rng, 34, 130)-1.75)/.5, 0., 1.)*pitted
    hollows = np.clip((cloud(rng, 12, 44)-2.0)/.6, 0., 1.)*pitted
    high = high+.30*mid*.5+.10*fine+.06*grit-1.5*pits-2.6*hollows
    lichen, which = spots(rng, 210, 2.5, 26.)
    kinds = rng.choice(3, 210, p=[.62, .22, .16])[which]
    high += .16*lichen
    step = 1000.*METRES/SIDE
    dx = (np.roll(high, -1, 1)-np.roll(high, 1, 1))/(2.*step)
    dy = (np.roll(high, -1, 0)-np.roll(high, 1, 0))/(2.*step)
    n = np.stack([-1.1*dx, -1.1*dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    low = np.clip(-(high-.30*mid*.5)/1.4, 0., 1.)
    tone = .58*np.exp(.13*slow+.085*mid+.050*fine+.045*grit-.62*low+.10*flaked)
    honey = np.clip(.5+.42*cloud(rng, 1, 9), 0., 1.)[..., None]
    colour = tone[..., None]*(np.array([.985, .985, .945])*(1.-honey)+np.array([1.075, 1.0, .835])*honey)
    crust = np.array([[.80, .795, .73], [.72, .575, .275], [.235, .23, .205]])[kinds]*np.exp(.10*fine+.05*grit)[..., None]
    colour += (crust-colour)*(.62*lichen*np.clip(.75+.25*mid, 0., 1.))[..., None]
    rough = np.clip(.93-.02*fine+.03*low, .8, 1.)
    return packed(colour, n, rough, METRES)


def packed(colour, n, rough, metres):
    """Colour in linear light, normals and roughness as one record."""
    def bytes_(v):
        return np.clip(np.rint(v*255.), 0, 255).astype('u1')
    s = np.clip(colour, 0., 1.)
    s = np.where(s < .0031308, 12.92*s, 1.055*np.maximum(s, 1e-6)**(1./2.4)-.055)
    high, wide = s.shape[:2]
    full = np.full((high, wide, 1), 255, 'u1')
    planes = [np.concatenate([bytes_(s), full], -1), np.concatenate([bytes_(.5+.5*n), full], -1),
              np.concatenate([full, bytes_(rough)[..., None], full*0, full], -1)]
    record = np.concatenate([np.array([wide, high], '<u4')]+[np.ascontiguousarray(p).view('<u4').ravel()
                                                            for p in planes])
    return record, dict(texels=[wide, high], metres=[metres, metres],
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


OWN = {'limestone': limestone, 'render': render}
