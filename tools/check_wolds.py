"""Verify the surveyed outer ring and the actual shared edge of the village."""
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent/'blender'))
from holding_ground import Ground
from holding_wolds import Hills, terrain


def _banks(h, outer):
    """Check all the transitions between split and unsplit cells."""
    x, y = h.xyz[:, :2].T
    a, b = outer.ravel(), outer[:, [1, 2, 0]].ravel()
    # The outer square is open at its far limit. The village supplies
    # the other winding at the inner rim, verified separately below.
    shared = np.zeros(len(x), bool)
    shared[h.seam] = True
    ends = (((abs(x[a]) == 4000.) & (x[a] == x[b])) |
            ((abs(y[a]) == 4000.) & (y[a] == y[b])) |
            (shared[a] & shared[b] & ((x[a] == x[b]) | (y[a] == y[b]))))
    a, b = a[~ends].astype(np.int64), b[~ends].astype(np.int64)
    forward = np.unique(a*len(x)+b)
    reverse = np.unique(b*len(x)+a)
    assert len(forward) == len(a) and np.array_equal(forward, reverse)
    # Nothing touches even the first coarse ring of triangles. A shared
    # vertex here changes the exported normals inside the original study.
    offset, count, faces = h.refined
    nodes = np.unique(faces)
    rim_x, rim_y = h.xyz[h.seam, :2].max(axis=0)
    assert (np.maximum(x[nodes]-rim_x, y[nodes]-rim_y) >= 19.).all()
    n = len(x)-int(h.index.max())-1
    assert 0 < n < 160000 and len(outer) == 397710+2*n
    assert count.sum() == len(faces) and np.array_equal(offset >= 0, count > 0)
    # The only height term beyond the coarse triangle planes is the
    # shallow relief of the ridges and the grass at their ends.
    px, py = x[nodes].astype(float), y[nodes].astype(float)
    i, j = np.searchsorted(h.x, px)-1, np.searchsorted(h.y, py)-1
    u = (px-h.x[i])/(h.x[i+1]-h.x[i])
    v = (py-h.y[j])/(h.y[j+1]-h.y[j])
    survey = ((1.-np.maximum(u, v))*h.z[j, i]+np.minimum(u, v)*h.z[j+1, i+1]
              +np.maximum(u-v, 0.)*h.z[j, i+1]+np.maximum(v-u, 0.)*h.z[j+1, i])
    dz = h.xyz[nodes, 2]-survey
    assert dz.min() < -.04 < .04 < dz.max() and np.max(abs(dz)) < .18
    print(f'{n} added vertices, {len(forward)//2} paired edges, '
          f'relief {dz.min():.4f} to {dz.max():.4f} m')


def check():
    g = Ground()
    old = g.xyz.copy()
    surface = g.surface.copy()
    h = Hills(g)
    grid = terrain.load()
    if not (grid.shape == (401, 401) and round(grid[200, 200]*100.) == 15197
            and abs(terrain.GRID['centre'][0]-Ground.easting) < .001
            and abs(terrain.GRID['centre'][1]-Ground.northing) < .001):
        raise AssertionError('terrain datum changed')
    assert np.array_equal(h.xyz[:len(old)], old)
    assert np.array_equal(h.surface[:len(old)], surface)
    assert np.array_equal(h.sward[:len(old)], g.sward)
    assert np.array_equal(h.triangles[:len(g.triangles)], g.triangles)
    assert h.xyz.shape[0] == h.surface.shape[0] == len(h.sward)
    assert np.isfinite(h.xyz).all() and np.isfinite(h.surface).all()
    assert np.all((0. <= h.sward) & (h.sward <= 1.))
    outer = h.triangles[len(g.triangles):]
    _banks(h, outer)
    xyz = h.xyz[outer].astype(float)
    normal = np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0])
    assert normal[:, 2].min() > 0.
    # A single shared vertex index on both sides of the join. Every cut
    # edge must appear exactly twice and in opposite winding directions.
    marked = np.zeros(len(h.xyz), bool)
    marked[h.seam] = True
    joined = []
    for faces in (g.triangles, outer):
        band = faces[marked[faces].sum(axis=1) >= 2]
        i, j = band.ravel(), np.roll(band, -1, axis=1).ravel()
        edge = (marked[i] & marked[j])
        joined.append([(int(a), int(b)) for a, b in zip(i[edge], j[edge])
                       if h.xyz[a, 0] == h.xyz[b, 0] or h.xyz[a, 1] == h.xyz[b, 1]])
    assert len(joined[0]) == len(joined[1]) == len(h.seam) == 372
    assert sorted(joined[0]) == sorted((b, a) for a, b in joined[1])
    area = normal[:, 2].sum()*.5
    assert abs(area-(8000**2-699*799)) < 1.e-5
    centre = xyz.mean(axis=1)
    error = np.max(abs(h.height(*centre[:, :2].T)-centre[:, 2]))
    assert error < 1.e-5
    print(f'{len(h.seam)} shared edges, {len(outer)} triangles, {area:.3f} square metres, '
          f'worst centre error {error:.6g} metres')


if __name__ == '__main__':
    check()
