"""The floor of a wood as two surfaces: fallen leaves, and the damp dark earth
where feet and wheels have ground them to crumbs."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent/'city'))
import grain  # noqa: E402
import kit  # noqa: E402

SIDE = grain.SIDE
LEAVES, LOAM = 1.28, 1.0         # metres to a side


def normals(high, metres, strength):
    """high is in millimetres."""
    step = 1000.*metres/SIDE
    dx = (np.roll(high, -1, 1)-np.roll(high, 1, 1))/(2.*step)
    dy = (np.roll(high, -1, 0)-np.roll(high, 1, 0))/(2.*step)
    n = np.stack([-strength*dx, -strength*dy, np.ones_like(dx)], -1)
    return n/np.linalg.norm(n, axis=-1, keepdims=True)


def litter():
    """Oak, hazel and ash leaves of last year, twigs and earth between them,
    one lying on the other. Those on top are the paler ones."""
    rng = np.random.default_rng(1370)
    high = 1.2*grain.cloud(rng, 3, 40)+.4*grain.cloud(rng, 60, 300)
    tone = np.exp(.16*grain.cloud(rng, 20, 200)+.10*grain.cloud(rng, 2, 12))[..., None]*[.082, .058, .037]
    kinds = np.array([[.175, .108, .052], [.215, .142, .072], [.128, .082, .046], [.245, .180, .105],
                      [.098, .066, .042], [.190, .150, .060]])
    count = 5200
    px = SIDE/LEAVES
    for k in range(count):
        layer = k/count
        kind = int(rng.choice(3, p=[.45, .35, .20]))        # oak, hazel, leaflets of ash
        long = [rng.uniform(.055, .105), rng.uniform(.05, .09), rng.uniform(.04, .07)][kind]
        wide = long*[.50, .82, .34][kind]*rng.uniform(.75, 1.05)
        r = int(np.ceil(.56*long*px))
        cx, cy = rng.integers(0, SIDE, 2)
        g = np.arange(-r, r+1)/px
        x, y = np.meshgrid(g, g)
        a = rng.uniform(0., 2.*np.pi)
        u, v = (x*np.cos(a)+y*np.sin(a))/long+.5, (y*np.cos(a)-x*np.sin(a))/(.5*wide)
        curl = rng.normal(0., .5)
        v = v+curl*.5*(u-.5)**2
        inside = np.clip(u*(1.-u), 0., 1.)
        shape = {0: 1.75*np.sqrt(inside)*(.86+.17*np.cos(u*2.*np.pi*4.5+rng.uniform(0., 6.))),
                 1: 1.95*np.sqrt(inside)*(1.-.18*u), 2: 1.9*np.sqrt(inside)}[kind]
        on = (u > 0.) & (u < 1.) & (abs(v) < shape)
        if rng.random() < .35:
            # part of it has rotted away or lies under others
            on &= (u*np.cos(k)+.5*v*np.sin(k)) < rng.uniform(.2, .7)
        if not on.any():
            continue
        vein = np.exp(-(v/.07)**2)+.45*np.exp(-(((abs(v)*.8-u*1.) % .16-.08)/.022)**2)
        lift = 2.+1.6*layer+rng.uniform(.3, 2.2)*v*v*np.sign(rng.normal())+rng.normal(0., 1.6)*(u-.5)
        colour = kinds[rng.integers(len(kinds))]*np.exp(rng.normal(0., .20)+.32*(layer-.6))
        wet = rng.random() < .3
        colour = colour*(.72 if wet else 1.)
        rgb = colour*(1.+.24*vein-.13*v*v)[..., None]*np.exp(.05*rng.normal(size=on.shape))[..., None]
        i, j = np.where(on)
        q = (i+cy-r) % SIDE, (j+cx-r) % SIDE
        high[q] = high[q]*.35+(lift-.35*vein)[i, j]
        tone[q] = rgb[i, j]
    for k in range(150):                                     # twigs and stalks
        long, thick = rng.uniform(.04, .26), rng.uniform(.0012, .0042)
        a, bow = rng.uniform(0., np.pi), rng.normal(0., .08)
        t = np.linspace(-.5, .5, int(long*px*1.6))
        for w in np.linspace(-1., 1., max(3, int(2.4*thick*px))):
            x = t*long*np.cos(a)-(bow*long*(t*t)*4.+w*thick)*np.sin(a)
            y = t*long*np.sin(a)+(bow*long*(t*t)*4.+w*thick)*np.cos(a)
            q = ((y*px).astype(int)+k*271) % SIDE, ((x*px).astype(int)+k*613) % SIDE
            high[q] = 4.+1000.*thick*np.sqrt(max(1.-w*w, 0.))
            tone[q] = np.array([.105, .078, .056])*np.exp(.3*np.sin(k)-.3*w)
    n = normals(high, LEAVES, .55)
    # what lies deep gets little light
    deep = np.clip((high-high.mean())/high.std(), -1.6, 1.)
    tone = tone*(1.+.13*deep)[..., None]
    return grain.packed(np.clip(tone*1.7, .004, .9), n, np.clip(.80+.05*grain.cloud(rng, 20, 200), .55, 1.), LEAVES)


def loam():
    """Earth of the wood, trodden, with crumbs, threads of bark and small
    stones."""
    rng = np.random.default_rng(1371)
    slow, mid = grain.cloud(rng, 1, 7), grain.cloud(rng, 6, 40)
    fine, grit = grain.cloud(rng, 40, 180), grain.cloud(rng, 160, 500)
    high = 1.9*mid+.75*fine+.32*grit+.9*np.clip(grain.cloud(rng, 24, 70)-.9, 0., 2.)
    tone = np.exp(.16*slow+.13*mid+.10*fine+.07*grit)[..., None]*np.array([.30, .235, .172])
    px = SIDE/LOAM
    for k in range(1500):
        r = float(np.clip(.0032*np.exp(rng.normal(0., .55)), .0016, .017))
        n = int(np.ceil(1.5*r*px))
        cx, cy = rng.integers(0, SIDE, 2)
        g = np.arange(-n, n+1)/px
        x, y = np.meshgrid(g, g)
        a, thin = rng.uniform(0., np.pi), rng.uniform(.55, 1.)
        u, v = (x*np.cos(a)+y*np.sin(a))/r, (y*np.cos(a)-x*np.sin(a))/(r*thin)
        d = u*u+v*v+.25*np.cos(3.*np.arctan2(v, u)+k)
        i, j = np.where(d < 1.)
        q = (i+cy-n) % SIDE, (j+cx-n) % SIDE
        high[q] += 620.*r*np.sqrt(1.-np.clip(d[i, j], 0., 1.))
        stone = rng.random() < .25
        tone[q] = (np.array([.40, .36, .30]) if stone else np.array([.24, .18, .125]))*np.exp(rng.normal(0., .22))
    for k in range(420):                                     # crumbs of leaves and bark
        long, wide = rng.uniform(.006, .034), rng.uniform(.0015, .006)
        n = int(np.ceil(long*px))
        cx, cy = rng.integers(0, SIDE, 2)
        g = np.arange(-n, n+1)/px
        x, y = np.meshgrid(g, g)
        a = rng.uniform(0., np.pi)
        u, v = (x*np.cos(a)+y*np.sin(a))/(.5*long), (y*np.cos(a)-x*np.sin(a))/wide
        i, j = np.where((abs(u) < 1.) & (abs(v) < 1.-.5*abs(u)))
        q = (i+cy-n) % SIDE, (j+cx-n) % SIDE
        high[q] += .7
        tone[q] = np.array([.30, .20, .11])*np.exp(rng.normal(0., .3))
    return grain.packed(np.clip(tone, .004, .9), normals(high, LOAM, .8),
                        np.clip(.86+.05*fine, .6, 1.), LOAM)


for name, make in (('litter', litter), ('loam', loam)):
    if name not in kit.KIND:
        kit.KIND[name] = len(kit.KINDS)
        kit.KINDS.append(name)
    grain.OWN[name] = make
