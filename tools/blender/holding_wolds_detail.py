"""Measured slopes for the outer Village mesh. All dimensions are metres.

The broad 20 m survey still determines land use. Select additional samples
by the vertical error of the coarser triangles, keeping one static surface
for visibility, bounce rays, shadows and planting.
"""
import numpy as np

from holding_ground import _filter, _smooth
import holding_quarries


def _weights(axis, count):
    """Positive cubic B-spline weights keep relief inside the local range."""
    i = np.floor(axis).astype(int)
    u = axis-i
    v = 1.-u
    weights = (v**3, 4.-6.*u*u+3.*u**3, 4.-6.*v*v+3.*v**3, u**3)
    return [(np.clip(i+k, 0, count-1), w/6.) for k, w in zip(range(-1, 3), weights)]


def _height(grid, x, y):
    cols, rows = _weights(x, grid.shape[1]), _weights(y, grid.shape[0])
    return sum(w*sum(u*grid[j, i] for i, u in cols) for j, w in rows)


def _scarps(grid, pitch, half):
    """Match short, steep changes of grade to the outer 2–5 m mesh.

    Only the two fine source tiers need this. Keep the shared atlas edge
    and the low-gradient sides of the dales at their original bandwidth.
    """
    axis = np.arange(-half, half+1, pitch)
    x, y = axis, axis[:, None]
    gap = np.maximum(np.maximum(-376.-x, x-323.), np.maximum(-534.-y, y-265.))
    dy, dx = np.gradient(grid, pitch)
    grade = _filter(np.hypot(dx, dy), 8)
    weight = _smooth(8., 85., gap)*_smooth(.22, .39, grade)
    return grid+weight*(_filter(grid, 26//(pitch*pitch))-grid)


class Relief:
    """Blend the four checksummed, south-to-north surveys at their overlaps."""

    def __init__(self, terrain, datum):
        if round(100.*datum) != terrain.DATUM_CM:
            raise ValueError("Relief and atlas have different vertical datums")
        grids = terrain.load_detail()
        # Use the same 4 m reference surface for sections in every tier.
        p, _, extent = terrain.TIERS[2]
        reference = _filter((grids[2].astype(float)-terrain.DATUM_CM)*.01, 3)

        def section(grid, x, y):
            return _height(grid, (x+extent)/p, (y+extent)/p)

        restore = holding_quarries.restore(reference, section)

        self.tiers = []
        for desc, cm, passes in zip(terrain.TIERS, grids, (4, 2, 1, 1)):
            z = (cm.astype(float)-terrain.DATUM_CM)*.01
            restore(z, desc[0], desc[2])
            z = _filter(z, passes)
            if desc[0] <= 2:
                z = _scarps(z, desc[0], desc[2])
            self.tiers.append((*desc, z))

    def sample(self, x, y):
        x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
        distance = np.maximum(abs(x), abs(y))
        z = np.empty(x.shape, float)
        lower = -1.
        for pitch, full, half, grid in self.tiers:
            take = (distance > lower) & (distance <= half)
            if take.any():
                a, b = (x[take]+half)/pitch, (y[take]+half)/pitch
                z[take] = _height(grid, a, b)
            lower = half
        if not np.all(distance <= lower):
            raise ValueError("Outside the relief survey")
        for (_, full, half, _), (pitch, _, edge, grid) in zip(self.tiers, self.tiers[1:]):
            overlap = (distance > full) & (distance <= half)
            if overlap.any():
                a, b = (x[overlap]+edge)/pitch, (y[overlap]+edge)/pitch
                weight = _smooth(full, half, distance[overlap])
                z[overlap] += weight*(_height(grid, a, b)-z[overlap])
        return z

    def errors(self, hills, first):
        """Maximum chord error at the four edge midpoints and the diagonal."""
        def mid(v):
            axis = np.empty(2*len(v)-1)
            axis[::2] = v
            axis[1::2] = .5*(v[1:]+v[:-1])
            return axis

        z = self.sample(mid(hills.x), mid(hills.y)[:, None])
        q = z[::2, ::2]
        rim = (hills.index >= 0) & (hills.index < first)
        q[rim] = hills.xyz[hills.index[rim], 2]
        across = abs(z[::2, 1::2]-.5*(q[:, :-1]+q[:, 1:]))
        along = abs(z[1::2, ::2]-.5*(q[:-1]+q[1:]))
        diagonal = abs(z[1::2, 1::2]-.5*(q[:-1, :-1]+q[1:, 1:]))
        error = np.maximum.reduce((across[:-1], across[1:], along[:, :-1], along[:, 1:], diagonal))
        return error, q
