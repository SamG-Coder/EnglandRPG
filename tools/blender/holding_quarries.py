"""R. Restore broad hillsides across the later railway and chalk pits.

Cross sections in local metres (north, west shoulder, east shoulder).
These are constraints on surviving ground, not a map of medieval workings.
See docs/engineering/holding/relief.md for bounds, evidence and alternatives.
"""

import numpy as np

from holding_ground import _smooth


_WHARRAM = (
    (555, 194, 338), (602, 172, 313), (648, 115, 295),
    (706, 46, 281), (750, -24, 264), (812, -70, 217),
    (863, -91, 200), (900, -100, 193), (947, -71, 188),
    (997, -45, 168), (1040, -31, 157), (1110, -19, 147),
)
_BURDALE = (
    (-1980, 1260, 1423), (-1910, 1256, 1433), (-1824, 1232, 1444),
    (-1730, 1212, 1484), (-1640, 1210, 1482), (-1548, 1208, 1455),
)
_SOUTH_PORTAL = (
    (-1512, 1060, 1204), (-1432, 1056, 1202), (-1376, 1063, 1196),
    (-1320, 1080, 1196), (-1250, 1088, 1204),
)


def _laplacian(z):
    out = np.zeros_like(z)
    out[1:-1, 1:-1] = (4.*z[1:-1, 1:-1]-z[:-2, 1:-1]-z[2:, 1:-1]
                       -z[1:-1, :-2]-z[1:-1, 2:])
    return out


def _fit_patch(z, inside):
    """Minimum bending energy with modest tension and fixed surroundings.

    Solve (L² + 0.06 L) z = 0 in the missing cells, L the positive
    five-point Laplacian on the 4 m reference grid. Both height and
    changes of slope outside the outline constrain the result. Project
    the conjugate-gradient updates onto the interior only.
    """
    def apply(v):
        slope = _laplacian(v)
        return (_laplacian(slope)+.06*slope)*inside

    residual = -apply(z)
    direction = residual.copy()
    norm = np.sum(residual**2)
    for _ in range(4096):
        if norm < 1.e-10:
            return z
        step = apply(direction)
        alpha = norm/np.sum(direction*step)
        z += alpha*direction
        residual -= alpha*step
        old = norm
        norm = np.sum(residual**2)
        direction = residual+(norm/old)*direction
    raise ValueError("Hillside fit did not converge")


def _limits(controls, y):
    north, left, right = map(np.asarray, zip(*controls))
    return np.interp(y, north, left), np.interp(y, north, right)


def restore(reference, sample):
    """Bridge damaged flanks on a common 4 m surface. Keep the valley floor."""
    fitted = reference.copy()
    axis = (np.arange(len(fitted))-len(fitted)//2)*4.
    for controls in (_WHARRAM, _BURDALE, _SOUTH_PORTAL):
        north, left, right = map(np.asarray, zip(*controls))
        rows = np.flatnonzero((axis > north[0]-24.) & (axis < north[-1]+24.))
        cols = np.flatnonzero((axis > left.min()-24.) & (axis < right.max()+24.))
        x, y = axis[cols][None, :], axis[rows, None]
        west, east = _limits(controls, y)
        inside = (x > west) & (x < east) & (y > north[0]) & (y < north[-1])
        patch = np.ix_(rows, cols)
        fitted[patch] = _fit_patch(fitted[patch], inside)

    def apply(grid, pitch, half):
        for controls in (_WHARRAM, _BURDALE, _SOUTH_PORTAL):
            north, left, right = map(np.asarray, zip(*controls))
            ticks = np.arange(-half, half+1, pitch)
            rows = np.flatnonzero((ticks > north[0]) & (ticks < north[-1]))
            cols = np.flatnonzero((ticks > left.min()) & (ticks < right.max()))
            if not len(rows) or not len(cols):
                continue
            x, y = ticks[cols][None, :], ticks[rows, None]
            west, east = _limits(controls, y)
            distance = np.minimum(np.minimum(x-west, east-x),
                                  np.minimum(y-north[0], north[-1]-y))
            join = _smooth(0., 23., distance)
            patch = np.ix_(rows, cols)
            grid[patch] += join*(sample(fitted, x, y)-grid[patch])
    return apply
