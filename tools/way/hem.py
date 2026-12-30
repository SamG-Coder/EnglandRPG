"""Where the land of a place ends for him, and what lies beyond.

Round the village runs a bank with a dead hedge on it, thorns and hazels growing
through it, as such hedges do. In the east it follows the foot of the steep side of
the dale, in the south it ends at the wet ground by the pond. Where a track goes on
there is a gate, tied with a rope. Beyond stand the grasses of the same meadows,
hedges on the far fields, trees, sheep, and houses with smoke."""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import kit  # noqa: E402
from kit import unit  # noqa: E402
from weather import noise, smooth  # noqa: E402

LONG = 1.92                      # a piece of dead hedge, see fence.py
THICK = .80                      # so far from its middle one is stopped, on the slope of the bank


def drawn(points, closed=True, step=LONG):
    """Points at even steps along a line with round corners, and the way it goes."""
    p = np.array(points, float)
    q = np.concatenate([p, p[:1]]) if closed else p
    run = np.r_[0., np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    fine = np.arange(0., run[-1], .5)
    line = np.stack([np.interp(fine, run, q[:, k]) for k in (0, 1)], 1)
    from scipy import ndimage
    line = ndimage.gaussian_filter1d(line, 5., axis=0, mode='wrap' if closed else 'nearest')
    # No hedger works along a string.
    d = unit(np.gradient(line, axis=0))
    side = np.stack([-d[:, 1], d[:, 0]], 1)
    line = line+side*(1.7*(noise(np.column_stack([line, 0.*fine]), 23., 401)-.5)+.6*(noise(np.column_stack([line, 0.*fine]), 6., 402)-.5))[:, None]*smooth(
        np.ones(len(line)) if closed else np.minimum(fine, fine[-1]-fine)/6.)[:, None]
    q = np.concatenate([line, line[:1]]) if closed else line
    run = np.r_[0., np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    n = int(round(run[-1]/step))
    s = (np.arange(n)+.5)*run[-1]/n
    at = np.stack([np.interp(s, run, q[:, k]) for k in (0, 1)], 1)
    a, b = (np.stack([np.interp(s+k, run, q[:, i], period=run[-1] if closed else None) for i in (0, 1)], 1) for k in (-.6, .6))
    return at, unit(b-a), run[-1]/n


def beside(line, x, y):
    """Metres from the nearest point of a line of points at small steps."""
    from scipy.spatial import cKDTree
    return cKDTree(line).query(np.stack([np.ravel(x), np.ravel(y)], 1))[0].reshape(np.shape(x))


def inside(polygon, x, y):
    """Which points lie within a closed line."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    within = np.zeros(x.shape, bool)
    for a, b in zip(np.roll(polygon, 1, 0), polygon):
        if a[1] != b[1]:
            within ^= ((a[1] > y) != (b[1] > y)) & (x < a[0]+(y-a[1])/(b[1]-a[1])*(b[0]-a[0]))
    return within


def ewe(rng, how='grazes'):
    """A sheep of the Wolds as one sees it across a dale: small, short in the leg, its
    wool grown since the clip in June, its face and legs bare."""
    from skimage import measure
    n = np.array([76, 46, 58])
    lo, cell = np.array([-.72, -.33, -.02]), .0195
    g = np.stack(np.meshgrid(*(np.arange(k)*cell for k in n), indexing='ij'), -1)+lo
    field = np.full(n, 9.)

    def limb(a, b, r0, r1, flat=(1., 1., 1.), soft=.05):
        nonlocal field
        a, b = np.array(a, float), np.array(b, float)
        d = b-a
        t = np.clip(((g-a)@d)/max(d@d, 1e-9), 0., 1.)
        r = r0+(r1-r0)*t
        far = np.linalg.norm((g-a-t[..., None]*d)/np.array(flat), axis=-1)-r
        h = np.clip(.5+.5*(field-far)/soft, 0., 1.)
        field = field+(far-field)*h-soft*h*(1.-h)
    lies = how == 'lies'
    up = 0. if not lies else -.27
    limb((-.36, 0., .56+up), (.24, 0., .58+up), .165, .155, (1., .95, 1.08))
    limb((-.10, 0., .52+up), (.10, 0., .51+up), .180, .180, (1., 1., .95))
    if how == 'grazes':
        neck, nose = ((.26, 0., .60), (.46, 0., .33)), ((.47, .01, .30), (.55, .02, .10))
    elif how == 'looks':
        neck, nose = ((.26, 0., .62), (.43, .03, .84)), ((.45, .04, .87), (.60, .10, .78))
    else:
        neck, nose = ((.24, 0., .62+up), (.42, .02, .82+up)), ((.44, .03, .85+up), (.59, .06, .76+up))
    limb(*neck, .105, .070)
    wool = field.copy()
    limb(*nose, .058, .030, (1., .85, 1.), .02)
    ear = np.array(nose[0])+[-.03, 0., .03]
    for s in (-1., 1.):
        limb(ear+[0., s*.04, 0.], ear+[-.02, s*.13, .005], .018, .009, soft=.008)
    if not lies:
        for x, s, k in ((-.33, -1., 0), (-.33, 1., 1), (.20, -1., 2), (.20, 1., 3)):
            step = rng.normal(0., .045)
            limb((x, s*.085, .42), (x+.4*step, s*.085, .22), .050, .024, soft=.03)
            limb((x+.4*step, s*.085, .22), (x+step, s*.083, .012), .022, .019, soft=.012)
    v, f, _, _ = measure.marching_cubes(field, 0., spacing=(cell, )*3)
    v = v+lo
    p = np.clip(((v-lo)/cell).round().astype(int), 0, n-1)
    woolly = smooth((.012-abs(wool[tuple(p.T)]))/.010)
    a, b, c = (v[f[:, k]] for k in range(3))
    face = np.cross(b-a, c-a)
    normal = np.zeros_like(v)
    for k in range(3):
        np.add.at(normal, f[:, k], face)
    normal = unit(normal)
    if (normal*(v-[0., 0., .5+up])).sum() < 0.:
        f, normal = f[:, ::-1], -normal
    q = v+rng.uniform(0., 50., 3)
    lock = .55*noise(q, .075, 411)+.45*noise(q, .034, 412)-.5
    v = v+normal*(woolly*(.020+.050*lock))[:, None]
    tone = np.array([.42, .375, .29])*np.exp(.8*lock+.5*(noise(q, .25, 413)-.5))[:, None]
    tone = tone*(1.-.35*smooth((.42+up-v[:, 2])/.2))[:, None]
    bare = np.array([.33, .29, .235])*np.exp(.5*(noise(q, .06, 414)-.5))[:, None]
    m = kit.Mesh()
    m.add(v, unit(normal+.55*(noise(q, .05, 415)-.5)[:, None]), v[:, :2], tone*woolly[:, None]+bare*(1.-woolly)[:, None], 'plain', f, .95)
    return m
