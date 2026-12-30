"""Water that stands on a road and in the ditch beside it. Nobody says where: it
stands in every hollow that has no way out, as high as the hollow is two thirds
full, and level."""
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from skimage.morphology import reconstruction

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent/'city')]
import kit  # noqa: E402
import surfaces  # noqa: E402, F401
from quick import noise  # noqa: E402
from weather import smooth  # noqa: E402

# the net of the finest earth, which the water has to fit
STEP = .0625
# how much light a metre of it takes: there is clay in it
TAKES = 9., 11., 16.


def hollows(z, full=.66, least=.03, small=12):
    """Which cells are under water, and how high it stands there. small is the
    least number of cells."""
    seed = np.full_like(z, z.max())
    for rim in (np.s_[0], np.s_[-1], np.s_[:, 0], np.s_[:, -1]):
        seed[rim] = z[rim]
    deep = reconstruction(seed, z, method='erosion')-z
    lab, n = ndimage.label(deep > .004)
    level = np.full(z.shape, np.nan)
    if not n:
        return level
    many = np.arange(1, n+1)
    low, most = ndimage.minimum(z, lab, many), ndimage.maximum(deep, lab, many)
    stands = np.where(most > least, low+full*most, -1e9)[np.maximum(lab-1, 0)]
    under = (lab > 0) & (z < stands)
    # a hollow may hold several pools
    parts, n = ndimage.label(under)
    if n:
        size = ndimage.sum(under, parts, np.arange(1, n+1))
        under &= size[np.maximum(parts-1, 0)] >= small
    level[under] = stands[under]
    return level


class Damp:
    """How wet the earth is beside the pools, for the colour of it."""

    def __init__(self, corner, wet):
        self.corner, self.wet = np.asarray(corner, float), wet

    def at(self, x, y):
        i, j = (np.rint((v-c)/STEP).astype(int) for v, c in zip((x, y), self.corner))
        on = (i >= 0) & (j >= 0) & (i < self.wet.shape[0]) & (j < self.wet.shape[1])
        out = np.zeros(len(i))
        out[on] = self.wet[i[on], j[on]]
        return out


def sheet(land, box, where):
    """One sheet for each pool, and how wet the earth is beside them. A sheet
    goes a little under the earth round it, so that the earth draws the shore.
    where says at which points any may stand."""
    x0, x1, y0, y1 = box
    x, y = np.arange(x0, x1, STEP), np.arange(y0, y1, STEP)
    gx, gy = np.meshgrid(x, y, indexing='ij')
    look = land.form(gx.ravel(), gy.ravel())
    z = look['z'].reshape(gx.shape)
    level = hollows(np.where(where(look).reshape(gx.shape), z, np.maximum(z, ndimage.maximum_filter(z, 5))))
    under = np.isfinite(level)
    mesh = kit.Mesh()
    if not under.any():
        return mesh, None
    # two cells on, but not where the land falls away again
    far, near = ndimage.distance_transform_edt(~under, return_indices=True)
    wide = ndimage.binary_dilation(under, np.ones((3, 3)), 2)
    high = level[tuple(near)]
    # Water creeps up the earth by some centimetres.
    damp = smooth((.075-(z-high))/.06)*smooth((.62-far*STEP)/.4)
    wide &= under | (z > high-.002)
    cell = wide[:-1, :-1] & wide[1:, :-1] & wide[1:, 1:] & wide[:-1, 1:] & (under[:-1, :-1] | under[1:, :-1] | under[1:, 1:] | under[:-1, 1:])
    i, j = np.where(cell)
    k = len(y)
    s = i*k+j
    f = np.concatenate([np.stack([s, s+k, s+k+1], 1), np.stack([s, s+k+1, s+1], 1)])
    use, f = np.unique(f, return_inverse=True)
    p = np.stack([gx.ravel()[use], gy.ravel()[use], high.ravel()[use]], 1)
    q = p*[1., 1., 0.]
    n = kit.unit(np.stack([.010*(noise(q, .9, 981)-.5), .010*(noise(q, .9, 982)-.5), np.ones(len(p))], 1))
    deep = np.maximum(p[:, 2]-z.ravel()[use], 0.)
    mesh.add(p, n, p[:, :2], np.tile(TAKES, (len(p), 1)), 'ruffle', f.reshape(-1, 3), .03, np.clip((.30-deep)/.40, 0., 1.))
    return mesh, Damp((x0, y0), ndimage.gaussian_filter(damp, .8))


__all__ = ['Damp', 'hollows', 'sheet']
