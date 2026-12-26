"""The dam below the pool of the Foss. The king's mills by the castle needed the
pool, and it drowned the fields above it. Where exactly the dam stood in 1368 and
how it was made is not known. This one is made of what such dams were made of
later: two walls of oak boards on piles, clay and stones between them, and an
opening through which the water that nobody needs runs off.

In its own axes x goes along the dam, y against the stream, and z is measured
from the water of the pool."""
import numpy as np

import kit
from weather import noise, smooth

OAK = np.array([.150, .124, .092])
WET = np.array([.085, .076, .052])
CLAY = np.array([.150, .122, .086])
FRONT, BACK, TOP = 1.55, -1.70, .46     # both faces, and how high it stands over the pool
GAP = 2.2, 5.4                          # the opening


def boards(mesh, rng, a, b, y, low, high, out):
    """Boards one above the other from a to b, with ends that do not meet in one line."""
    z = low
    while z < high-.08:
        wide = min(rng.uniform(.24, .34), high-z)
        x = a
        while x < b-.05:
            long = min(rng.uniform(2.6, 4.2), b-x)
            long = b-x if b-x-long < .7 else long
            wet = float(smooth((.25-z-wide)/.6)) if out > 0. else float(smooth((-.9-z)/.8))
            tone = (OAK+(WET-OAK)*wet)*np.exp(rng.normal(0., .10))
            kit.boxes(mesh, [[x+.5*long, y+rng.normal(0., .008), z+.5*wide]], [[.5*long-.006, .032, .5*wide-.006]], tone[None], rng, bevel=.007, kind='timber')
            x += long
        z += wide


def make(rng, long, deep):
    """long is the way from bank to bank, deep how far the bed lies below the pool
    above the dam and below it."""
    mesh = kit.Mesh()
    a, b = -.5*long, .5*long
    for y, bed, out in ((FRONT, -deep[0], 1.), (BACK, -deep[1], -1.)):
        crest = -.10 if out > 0. else -1.95
        for lo, hi, top in ((a, GAP[0], TOP), GAP+(crest, ), (GAP[1], b, TOP)):
            boards(mesh, rng, lo, hi, y, bed-.2, top, out)
        # piles before the boards, no two of them the same
        x = np.concatenate([np.arange(a+.6, GAP[0]-.5, 1.55), [GAP[0], GAP[1]], np.arange(GAP[1]+1.4, b-.3, 1.55)])
        x = x+np.where(np.isin(x, GAP), 0., rng.normal(0., .10, len(x)))
        for at in x:
            high = TOP+rng.uniform(.10, .55)
            kit.beams(mesh, [[at, y+out*.17, bed-.6]], [[at+rng.normal(0., .05), y+out*(.17+rng.normal(0., .03)), high]], .26*rng.uniform(.85, 1.1), .25,
                      kit.paint(OAK*.92, rng, 1), rng, up=np.array([0., 1., 0.]), cuts=3, edge=.03)
        # a beam along them holds them together
        for lo, hi in ((a, GAP[0]), (GAP[1], b)):
            kit.beams(mesh, [[lo, y+out*.36, TOP-.22]], [[hi, y+out*.36, TOP-.18]], .16, .22, kit.paint(OAK, rng, 1), rng, cuts=5, edge=.015)
    # clay and stones between the boards, trodden down along the middle
    for lo, hi in ((a, GAP[0]), (GAP[1], b)):
        x, y = np.meshgrid(np.linspace(lo, hi, int((hi-lo)/.3)+2), np.linspace(BACK+.03, FRONT-.03, 10), indexing='ij')
        p = np.stack([x.ravel(), y.ravel(), 0.*x.ravel()], 1)
        rough, fine = (noise(p, 1.3, 701)-.5).reshape(x.shape), (noise(p, .34, 702)-.5).reshape(x.shape)
        z = TOP-.10+.13*rough+.07*fine-.05*np.exp(-(y/.45)**2)
        n = kit.unit(np.stack([-np.gradient(z, axis=0)/np.gradient(x, axis=0), -np.gradient(z, axis=1)/np.gradient(y, axis=1), 1.+0.*z], -1))
        i, j = (q.ravel() for q in np.meshgrid(np.arange(x.shape[0]-1), np.arange(x.shape[1]-1), indexing='ij'))
        k = i*x.shape[1]+j
        f = np.concatenate([np.stack([k, k+x.shape[1], k+x.shape[1]+1], 1), np.stack([k, k+x.shape[1]+1, k+1], 1)])
        green = np.clip(.9*smooth((rough+.6*fine-.02)/.12)*smooth((abs(y)-.35)/.4), 0., 1.)
        tone = CLAY*np.exp(.5*rough+.5*fine)[..., None]
        tone = tone+(np.array([.108, .117, .044])-tone)*green[..., None]
        mesh.add(np.stack([x, y, z], -1).reshape(-1, 3), n.reshape(-1, 3), np.stack([x, y], -1).reshape(-1, 2), tone.reshape(-1, 3), 'earth', f, .92)
    # the cheeks of the opening and the boards over which the water runs
    for x, s in ((GAP[0], -1.), (GAP[1], 1.)):
        z = -2.6
        while z < TOP:
            kit.boxes(mesh, [[x+s*.03, .5*(FRONT+BACK), z+.15]], [[.032, .5*(FRONT-BACK), .144]], (WET if z < 0. else OAK)[None]*np.exp(rng.normal(0., .1)), rng,
                      bevel=.007, kind='timber')
            z += .30
    p, q = np.array([FRONT, -.12]), np.array([BACK-.7, -2.02])
    d = (q-p)/np.hypot(*(q-p))
    axes = np.stack([[1., 0., 0.], [0., d[0], d[1]], np.cross([1., 0., 0.], [0., d[0], d[1]])], 1)
    for x in np.arange(GAP[0]+.16, GAP[1], .32):
        kit.boxes(mesh, [[x, *(.5*(p+q)-[0., .05])]], [[.155, .5*np.hypot(*(q-p)), .03]], WET[None]*np.exp(rng.normal(0., .12)), rng, axes, .006, 'timber')
    # two planks to walk over it
    for y in (-.28, .06):
        kit.beams(mesh, [[GAP[0]-.6, y, TOP+.05]], [[GAP[1]+.5, y+rng.normal(0., .05), TOP+.06]], .29, .06, kit.paint(OAK*1.15, rng, 1), rng, cuts=4, edge=.008)
    return mesh
