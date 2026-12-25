"""The map of broken chalk, for the loose stones of the road and the brook."""
import sys
from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parent.parent/'city')]
import grain  # noqa: E402
import kit  # noqa: E402

METRES = .82                     # what one side of the map covers


def map_():
    """The skin of broken chalk: shallow scars where chips have come off, pits
    and lichen. It has no direction, so that it can lie on every side
    of a piece."""
    rng = np.random.default_rng(1372)
    side = grain.SIDE
    y, x = np.meshgrid(np.arange(side)/side, np.arange(side)/side, indexing='ij')
    high, scar = np.zeros((side, side)), np.zeros((side, side))
    for count, tilt, weight in ((420, .10, 1.), (2600, .13, .45)):
        at = rng.random((count, 2))
        tree = cKDTree(at, boxsize=1.)
        warp = .0035*(420/count)**.5
        q = np.stack([x+warp*grain.cloud(rng, 6, 60), y+warp*grain.cloud(rng, 6, 60)], -1) % 1.
        d, i = tree.query(q.reshape(-1, 2), k=2, workers=4)
        i, d = i.reshape(side, side, 2), d.reshape(side, side, 2)
        away = (q-at[i[..., 0]]+.5) % 1.-.5
        lean = rng.normal(0., tilt, (count, 2))[i[..., 0]]
        level = rng.normal(0., .9, count)[i[..., 0]]
        edge = np.clip((d[..., 1]-d[..., 0])*side/7., 0., 1.)
        high += weight*(1000.*METRES*(away*lean).sum(-1)*edge+level*edge*.55)
        scar += weight*rng.normal(0., 1., count)[i[..., 0]]
    fine, grit = grain.cloud(rng, 40, 190), grain.cloud(rng, 180, 500)
    pits = np.clip(grain.cloud(rng, 50, 150)-1.9, 0., 1.)
    high = high+.13*fine+.06*grit-1.1*pits+.45*grain.cloud(rng, 4, 24)
    step = 1000.*METRES/side
    dx = (np.roll(high, -1, 1)-np.roll(high, 1, 1))/(2.*step)
    dy = (np.roll(high, -1, 0)-np.roll(high, 1, 0))/(2.*step)
    n = np.stack([-dx, -dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    slow = grain.cloud(rng, 2, 9)
    tone = .60*np.exp(.055*scar+.035*fine+.045*grit+.06*slow-.55*pits)
    warm = .018*slow+.016*grain.cloud(rng, 8, 40)
    colour = tone[..., None]*(1.+warm[..., None]*np.array([.6, .1, -1.4]))
    lichen = np.clip(grain.cloud(rng, 20, 90)-2.1, 0., 1.)[..., None]*np.array([.42, .36, .55])
    record, row = grain.packed(colour*(1.-lichen), n, np.clip(.95-.03*fine, .8, 1.), METRES)
    return record, dict(row, layer='plaster')


if 'open-chalk' not in kit.KIND:
    kit.KIND['open-chalk'] = len(kit.KINDS)
    kit.KINDS.append('open-chalk')
grain.OWN['open-chalk'] = map_
