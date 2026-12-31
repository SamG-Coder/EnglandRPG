"""Where the land of a place ends for him, and what lies beyond.

Round the village runs a bank with a dead hedge on it, thorns and hazels growing
through it, as such hedges do. In the east it follows the foot of the steep side of
the dale, in the south it ends at the wet ground by the pond. Where a track goes on
there is a gate, tied with a rope. Beyond stand the grasses of the same meadows,
hedges on the far fields, trees, and houses with smoke."""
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
