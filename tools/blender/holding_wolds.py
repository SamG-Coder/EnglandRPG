"""Complete the sight lines with a shared outer ring of measured hills.

The atlas and its edited walking grid remain the authority for the inner
700 by 800 metre study. Far grass, stubble and woody groups are a trial
of land use on these slopes. They are not mapped medieval parcels.
"""
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
import numpy as np

from holding_ground import Ground, _noise, _smooth, _tint
import holding_outer
from holding_wolds_detail import Relief

_spec = spec_from_file_location('survey_wolds', Path(__file__).resolve().parents[1]/'wolds.py')
terrain = module_from_spec(_spec)
_spec.loader.exec_module(terrain)


def _sample(z, x, y):
    pitch, half, count = (terrain.GRID[k] for k in ('pitch', 'half', 'samples'))
    u, v = (x+half)/pitch, (y+half)/pitch
    i = np.minimum(u.astype(int), count-2)
    j = np.minimum(v.astype(int), count-2)
    a, b = u-i, v-j
    return ((1.-b)*((1.-a)*z[j, i]+a*z[j, i+1])
            +b*((1.-a)*z[j+1, i]+a*z[j+1, i+1]))


def _extend(row):
    # Match every sample along the edge, including the stretched end cells.
    # Taper to 20 m outside the study and avoid a thin last interval.
    lo, hi = row[0], row[-1]
    edge = terrain.GRID['half']
    left = np.linspace(-edge, lo, round((edge+lo)/20)+1)[:-1]
    right = np.linspace(hi, edge, round((edge-hi)/20)+1)[1:]
    return np.r_[left, row, right].astype('f'), len(left), len(left)+len(row)-1


def _finish(x, y, z, slope, hollow):
    # The surviving strip systems and grassy dales suggest broad changes in
    # use. Keep grazing on steep slopes. On the gentler shoulders give a
    # run of harvest a shared hue over many adjacent strips.
    var = _noise(x, y, 91., 36)
    bank = _noise(x, y, 224., 74)
    turn = _noise(x, y, 445., 17)
    ledge = _noise(x + 141.*turn, y + 91.*bank, 690., 13)
    width = 120. + 25.*turn
    strip = np.floor((x-.376*y+92.*np.sin(y/240.)+18.*turn)/width)
    straw = np.clip(.46+.13*np.sin(strip*1.76)+.24*bank+.21*var, 0., 1.)
    boundary = _smooth(-.20, .13, ledge+.23*bank)
    arable = _smooth(.188, .058, slope)*_smooth(-58., -1., z)*boundary
    arable *= _smooth(.4, -.2, hollow)
    dry = np.clip(.48+.36*turn+.21*var+.088*bank-.29*hollow, 0., 1.)
    grass = _tint((.034, .071, .018), (.153, .151, .039), dry)
    harvested = _tint((.142, .086, .029), (.295, .201, .071), straw)
    tint = _tint(grass, harvested, arable)
    tint *= (1.+.085*_noise(x, y, 42., 99))[:, None]
    return np.column_stack((tint, .008+.003*arable, .849-.081*arable)), .945-.30*arable


class Hills:
    """A single connected export mesh with an unmodified inner surface."""
    mesh_name = Ground.mesh_name
    make = Ground.make

    def __init__(self, ground):
        if (ground.easting, ground.northing) != tuple(terrain.GRID['centre']):
            raise ValueError("Hills and village have different datums")
        sx, sy = ground.xyz[:, :2].T
        x = np.unique(sx[sy == sy.min()])
        y = np.unique(sy[sx == sx.min()])
        if (not np.array_equal(x, np.unique(sx[sy == sy.max()])) or
                not np.array_equal(y, np.unique(sy[sx == sx.max()]))):
            raise ValueError("Mismatched village boundary axes")
        self.x, a, b = _extend(x)
        self.y, c, d = _extend(y)
        xx, yy = np.meshgrid(self.x, self.y)
        idx = self.index = np.full(xx.shape, -1, np.int32)
        self.seam = np.flatnonzero((sx == x[0]) | (sx == x[-1]) | (sy == y[0]) | (sy == y[-1]))
        idx[np.searchsorted(self.y, sy[self.seam]), np.searchsorted(self.x, sx[self.seam])] = self.seam
        new = (xx < x[0]) | (xx > x[-1]) | (yy < y[0]) | (yy > y[-1])
        first = len(ground.xyz)
        idx[new] = first+np.arange(new.sum(), dtype=np.int32)
        keep = np.ones((len(self.y)-1, len(self.x)-1), bool)
        keep[c:d, a:b] = False
        bl, br, tl, tr = (arr[keep] for arr in (idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]))
        if min(bl.min(), br.min(), tl.min(), tr.min()) < 0:
            raise ValueError("Open terrain edge")
        f = np.column_stack((bl, br, tr, bl, tr, tl)).reshape(-1, 3)
        self.triangles = np.concatenate([ground.triangles, f]).astype(np.int32, copy=False)
        z = _sample(terrain.load(), xx, yy)-ground.datum
        old = idx >= 0
        shared = old & ~new
        z[shared] = ground.xyz[idx[shared], 2]
        normal_y, normal_x = np.gradient(z, self.y.astype(float), self.x.astype(float))
        slope = np.hypot(normal_y, normal_x)
        concavity = np.gradient(normal_x, self.x, axis=1)+np.gradient(normal_y, self.y, axis=0)
        hollow = np.clip(concavity*121., -1., 1.)
        colour, mat = _finish(xx[new], yy[new], z[new], slope[new], hollow[new])
        self.xyz = np.vstack([ground.xyz, np.column_stack((xx[new], yy[new], z[new])).astype('f')])
        self.surface = np.vstack([ground.surface, colour.astype('f')])
        self.sward = np.r_[ground.sward, mat.astype('f')]
        self.z = z.astype('f')
        self.refined = holding_outer.refine(self, ground, Relief(terrain, ground.datum))
        print('HILLS', len(self.seam), 'shared vertices,',
              len(self.triangles)-len(ground.triangles), 'outer triangles', flush=True)

    def height(self, x, y):
        """Interpolate the exported triangle under a distant tree root."""
        i = np.searchsorted(self.x, x)-1
        j = np.searchsorted(self.y, y)-1
        if np.any((i < 0) | (j < 0) | (i >= len(self.x)-1) | (j >= len(self.y)-1)):
            raise ValueError("Outside the hill grid")
        if np.any(np.minimum.reduce([self.index[j, i], self.index[j+1, i+1],
                                     self.index[j+1, i], self.index[j, i+1]]) < 0):
            raise ValueError("Use the walking surface inside the village")
        a = (x-self.x[i])/(self.x[i+1]-self.x[i])
        b = (y-self.y[j])/(self.y[j+1]-self.y[j])
        base = ((1.-np.maximum(a, b))*self.z[j, i]+np.minimum(a, b)*self.z[j+1, i+1]
                +np.maximum(a-b, 0.)*self.z[j, i+1]+np.maximum(b-a, 0.)*self.z[j+1, i])
        return holding_outer.heights(self, x, y, i, j, base)
